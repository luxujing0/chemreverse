"""
Deterministic RDKit generator of constitutional-isomer distractors.

Strategies (1) "substituent migration": detach a terminal substituent subtree from
the heavy atom it hangs on and re-attach it to another carbon that still
carries a hydrogen. The donor gains one H and the acceptor loses one, so the
molecular formula is conserved by construction (and re-checked with RDKit).
This yields ring positional isomers (o/m/p), chain positional isomers and
branching isomers that cannot be eliminated by counting atoms.
(2) "ring atom swap": exchange two different atoms of one ring (e.g. move a
pyridine N or a lactone O), again formula-neutral.
(3) "double-bond shift": move a non-aromatic C=C by one position.

Every candidate must:
- sanitize in RDKit and have exactly the target's molecular formula,
- differ from the target's canonical SMILES (stereo ignored),
- avoid obviously unstable motifs (gem-heteroatoms, enols/enamines,
  heteroatom-heteroatom single bonds that the target does not contain).

No LLM is involved; ordering is deterministic (Morgan similarity, then SMILES).
"""
from __future__ import annotations

from typing import Iterable, Optional

try:
    from rdkit import Chem, DataStructs, RDLogger
    from rdkit.Chem import rdFingerprintGenerator, rdMolDescriptors

    RDLogger.DisableLog("rdApp.*")
    _FPGEN = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)
    RDKIT_AVAILABLE = True
except ImportError:  # pragma: no cover - RDKit is a hard requirement in production
    RDKIT_AVAILABLE = False

HETERO = {"O", "N", "S", "F", "Cl", "Br", "I", "P", "Si", "B", "Se"}


def _flat_canonical(mol) -> Optional[str]:
    try:
        m = Chem.Mol(mol)
        Chem.RemoveStereochemistry(m)
        return Chem.MolToSmiles(m, canonical=True)
    except Exception:
        return None


def flat_canonical_smiles(smiles: str) -> Optional[str]:
    if not RDKIT_AVAILABLE:
        return None
    mol = Chem.MolFromSmiles(smiles)
    return _flat_canonical(mol) if mol is not None else None


def _hetero_hetero_single_bonds(mol) -> int:
    n = 0
    for b in mol.GetBonds():
        a1, a2 = b.GetBeginAtom(), b.GetEndAtom()
        if a1.GetSymbol() in HETERO and a2.GetSymbol() in HETERO and b.GetBondType() == Chem.BondType.SINGLE:
            n += 1
    return n


def _gem_hetero_carbons(mol) -> int:
    """sp3 carbons carrying >= 2 single-bonded heteroatoms (acetal / hemiacetal / CX2 type)."""
    n = 0
    for atom in mol.GetAtoms():
        if atom.GetSymbol() != "C" or atom.GetHybridization() != Chem.HybridizationType.SP3:
            continue
        k = sum(1 for nb in atom.GetNeighbors() if nb.GetSymbol() in HETERO)
        if k >= 2:
            n += 1
    return n


# Motifs that cannot be isolated as ordinary compounds. A candidate containing more of
# them than the target is dropped outright (not even kept for the relaxed tier).
_UNSTABLE_SMARTS = [
    Chem.MolFromSmarts(s)
    for s in (
        "[CX3;H1,H2]=[SX1]",  # thioaldehyde
        "[CX3;!$(C(=N)[N,O,S])]=[NX2H1]",  # N-unsubstituted aldimine / ketimine (hydrolyses)
        "C=C=O",  # ketene
        "C#C[OX2H1,NX3H1,NX3H2]",  # ynol / ynamine
    )
] if RDKIT_AVAILABLE else []


def _unstable_motifs(mol) -> int:
    return sum(len(mol.GetSubstructMatches(p)) for p in _UNSTABLE_SMARTS)


def _is_reasonable(mol, target_hh: int, target_gem: int) -> bool:
    """Reject motifs a textbook distractor should not contain."""
    if _hetero_hetero_single_bonds(mol) > target_hh:
        return False
    # No new hemiacetal / hemithioacetal / hemiaminal / alpha-halo ether centres
    if _gem_hetero_carbons(mol) > target_gem:
        return False
    for atom in mol.GetAtoms():
        if atom.GetSymbol() != "C" or atom.GetIsAromatic():
            continue
        hetero_single = [
            n for n in atom.GetNeighbors()
            if n.GetSymbol() in ("O", "N", "S")
            and mol.GetBondBetweenAtoms(atom.GetIdx(), n.GetIdx()).GetBondType() == Chem.BondType.SINGLE
            and n.GetTotalNumHs() > 0
        ]
        has_double_c = any(
            b.GetBondType() == Chem.BondType.DOUBLE and b.GetOtherAtom(atom).GetSymbol() == "C"
            for b in atom.GetBonds()
        )
        # Enol / enamine (X-H on a C=C carbon): tautomerises, not a fair option
        if hetero_single and has_double_c:
            return False
        # Gem-diol / hemiaminal-type carbon with two X-H groups
        if len(hetero_single) >= 2:
            return False
    return True


def _branch_atoms(mol, root: int, blocked: int) -> Optional[set[int]]:
    """Atoms of the subtree hanging on `root` away from `blocked`; None if it closes a ring."""
    seen = {root}
    stack = [root]
    while stack:
        cur = stack.pop()
        for nb in mol.GetAtomWithIdx(cur).GetNeighbors():
            j = nb.GetIdx()
            if cur == root and j == blocked:
                continue
            if j == blocked:
                return None
            if j not in seen:
                seen.add(j)
                stack.append(j)
    return seen


def _migrations(mol) -> Iterable:
    """Yield molecules produced by moving one substituent to another C-H position."""
    n_heavy = mol.GetNumAtoms()
    for bond in mol.GetBonds():
        if bond.IsInRing() or bond.GetBondType() != Chem.BondType.SINGLE:
            continue
        for anchor, root in (
            (bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()),
            (bond.GetEndAtomIdx(), bond.GetBeginAtomIdx()),
        ):
            branch = _branch_atoms(mol, root, anchor)
            if branch is None or len(branch) > n_heavy // 2 + 1:
                continue
            for acceptor in mol.GetAtoms():
                k = acceptor.GetIdx()
                if k == anchor or k in branch:
                    continue
                if acceptor.GetSymbol() != "C" or acceptor.GetTotalNumHs() == 0:
                    continue
                rw = Chem.RWMol(mol)
                rw.RemoveBond(anchor, root)
                rw.AddBond(k, root, Chem.BondType.SINGLE)
                for idx in (anchor, k):
                    a = rw.GetAtomWithIdx(idx)
                    a.SetNoImplicit(False)
                    a.SetNumExplicitHs(0)
                try:
                    new = rw.GetMol()
                    Chem.SanitizeMol(new)
                except Exception:
                    continue
                if len(Chem.GetMolFrags(new)) != 1:
                    continue
                yield new


def _ring_atom_swaps(mol) -> Iterable:
    """Swap two different ring atoms of one ring (e.g. move a pyridine N): formula-neutral."""
    ri = mol.GetRingInfo()
    seen_pairs = set()
    for ring in ri.AtomRings():
        for a in range(len(ring)):
            for b in range(a + 1, len(ring)):
                i, j = ring[a], ring[b]
                ai, aj = mol.GetAtomWithIdx(i), mol.GetAtomWithIdx(j)
                if ai.GetSymbol() == aj.GetSymbol() or (i, j) in seen_pairs:
                    continue
                if ai.GetFormalCharge() or aj.GetFormalCharge():
                    continue
                seen_pairs.add((i, j))
                rw = Chem.RWMol(mol)
                Chem.Kekulize(rw, clearAromaticFlags=True)
                zi, zj = ai.GetAtomicNum(), aj.GetAtomicNum()
                for idx, z in ((i, zj), (j, zi)):
                    at = rw.GetAtomWithIdx(idx)
                    at.SetAtomicNum(z)
                    at.SetNoImplicit(False)
                    at.SetNumExplicitHs(0)
                try:
                    new = rw.GetMol()
                    Chem.SanitizeMol(new)
                except Exception:
                    continue
                yield new


def _double_bond_shifts(mol) -> Iterable:
    """Shift a non-aromatic C=C by one position (A=B-C -> A-B=C): formula-neutral."""
    for bond in mol.GetBonds():
        if bond.GetBondType() != Chem.BondType.DOUBLE or bond.GetIsAromatic():
            continue
        a, b = bond.GetBeginAtom(), bond.GetEndAtom()
        if a.GetSymbol() != "C" or b.GetSymbol() != "C":
            continue
        for x, y in ((a, b), (b, a)):
            for c in y.GetNeighbors():
                if c.GetIdx() == x.GetIdx() or c.GetSymbol() != "C" or c.GetTotalNumHs() == 0:
                    continue
                bc = mol.GetBondBetweenAtoms(y.GetIdx(), c.GetIdx())
                if bc.GetBondType() != Chem.BondType.SINGLE or bc.GetIsAromatic():
                    continue
                rw = Chem.RWMol(mol)
                rw.GetBondBetweenAtoms(x.GetIdx(), y.GetIdx()).SetBondType(Chem.BondType.SINGLE)
                rw.GetBondBetweenAtoms(y.GetIdx(), c.GetIdx()).SetBondType(Chem.BondType.DOUBLE)
                for idx in (x.GetIdx(), c.GetIdx()):
                    at = rw.GetAtomWithIdx(idx)
                    at.SetNoImplicit(False)
                    at.SetNumExplicitHs(0)
                try:
                    new = rw.GetMol()
                    Chem.SanitizeMol(new)
                except Exception:
                    continue
                yield new


def _neighbours(mol) -> list:
    return list(_migrations(mol)) + list(_ring_atom_swaps(mol)) + list(_double_bond_shifts(mol))


def generate_isomer_distractors(
    target_smiles: str,
    n: int = 3,
    bank_smiles: Iterable[str] = (),
    max_pool: int = 400,
) -> list[str]:
    """Return up to `n` canonical SMILES of same-formula isomers, most similar first."""
    if not RDKIT_AVAILABLE:
        return []
    target = Chem.MolFromSmiles(target_smiles)
    if target is None:
        return []
    flat_target = Chem.Mol(target)
    Chem.RemoveStereochemistry(flat_target)
    target_formula = rdMolDescriptors.CalcMolFormula(flat_target)
    target_canon = _flat_canonical(flat_target)
    target_hh = _hetero_hetero_single_bonds(flat_target)
    target_gem = _gem_hetero_carbons(flat_target)
    target_unstable = _unstable_motifs(flat_target)
    target_fp = _FPGEN.GetFingerprint(flat_target)

    pool: dict[str, object] = {}
    relaxed: dict[str, object] = {}

    def consider(mol) -> None:
        canon = _flat_canonical(mol)
        if not canon or canon == target_canon or canon in pool:
            return
        if rdMolDescriptors.CalcMolFormula(mol) != target_formula:
            return
        if _unstable_motifs(mol) > target_unstable:
            return
        if _is_reasonable(mol, target_hh, target_gem):
            pool[canon] = mol
        else:
            relaxed.setdefault(canon, mol)

    # Real molecules from the question bank with the same formula come first in the pool.
    for smi in bank_smiles:
        m = Chem.MolFromSmiles(smi)
        if m is not None:
            consider(m)

    first_gen = _neighbours(flat_target)
    for m in first_gen:
        consider(m)
        if len(pool) >= max_pool:
            break
    # Second generation only when the first is too thin (small / rigid / symmetric molecules)
    if len(pool) < n * 2:
        for m1 in first_gen[:120]:
            for m2 in _neighbours(m1):
                consider(m2)
            if len(pool) >= max_pool:
                break
    # Last resort: same-formula isomers that break a stability heuristic are still far
    # better distractors than wrong-formula molecules, but always rank after strict ones.
    strict_keys = set(pool)
    strict_count = len(pool)
    if strict_count < n:
        for canon, mol in relaxed.items():
            pool.setdefault(canon, mol)

    def sim(item: tuple[str, object]) -> tuple[int, float, str]:
        fp = _FPGEN.GetFingerprint(item[1])
        tier = 1 if item[0] in relaxed and item[0] not in strict_keys else 0
        return (tier, -DataStructs.TanimotoSimilarity(target_fp, fp), item[0])

    ranked = sorted(pool.items(), key=sim)
    # Keep the most confusable options but avoid near-duplicate distractors
    chosen: list[tuple[str, object]] = []
    for canon, mol in ranked:
        fp = _FPGEN.GetFingerprint(mol)
        if any(DataStructs.TanimotoSimilarity(fp, _FPGEN.GetFingerprint(m)) > 0.95 for _, m in chosen):
            continue
        chosen.append((canon, mol))
        if len(chosen) >= n:
            break
    if len(chosen) < n:
        for canon, mol in ranked:
            if all(canon != c for c, _ in chosen):
                chosen.append((canon, mol))
            if len(chosen) >= n:
                break
    return [c for c, _ in chosen]
