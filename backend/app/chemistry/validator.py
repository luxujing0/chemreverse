"""
Chemical structure validation and 2D skeletal SVG rendering using RDKit.
LLMs never decide whether a molecular structure is chemically correct.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Literal, Optional

from .peak_assignment import fit_experimental_peaks, reviewed_assignment

try:
    from rdkit import Chem
    from rdkit.Chem import AllChem, rdMolDescriptors
    from rdkit.Chem.Draw import rdMolDraw2D

    RDKIT_AVAILABLE = True
except ImportError:
    Chem = None
    AllChem = None
    rdMolDescriptors = None
    rdMolDraw2D = None
    RDKIT_AVAILABLE = False


@dataclass
class StructureVerificationResult:
    valid_smiles: bool
    match_kind: Literal["exact", "enantiomer", "omitted", "specified", "connectivity", "none"]
    formula_match: bool
    submitted_canonical: Optional[str]
    target_canonical: Optional[str]
    submitted_formula: Optional[str]
    target_formula: Optional[str]
    validator_engine: str
    message: str
    stereo_only_mismatch: bool = False

    @property
    def is_exact_match(self) -> bool:
        return self.match_kind == "exact"

    @property
    def accepted(self) -> bool:
        return self.match_kind != "none"


def canonicalize_smiles(smiles: str, *, connectivity_only: bool = False) -> Optional[str]:
    """Use molecular identity for grading. The connectivity form is only for diagnosis and redaction."""
    if not smiles or not smiles.strip():
        return None
    if RDKIT_AVAILABLE:
        mol = Chem.MolFromSmiles(smiles.strip())
        if mol is None:
            return None
        if ":" in smiles:
            # Editors may export atom map numbers, which can even make two
            # equivalent ligands appear different during stereo perception.
            for atom in mol.GetAtoms():
                atom.SetAtomMapNum(0)
            Chem.AssignStereochemistry(mol, cleanIt=True, force=True)
        if connectivity_only:
            Chem.RemoveStereochemistry(mol)
            # A directional explicit H can now be folded into N-H. Keep isotopes.
            mol = Chem.RemoveHs(mol)
        return Chem.MolToSmiles(mol, canonical=True)
    return smiles.strip()


def get_molecular_formula(smiles: str) -> Optional[str]:
    if not smiles or not smiles.strip():
        return None
    if RDKIT_AVAILABLE:
        mol = Chem.MolFromSmiles(smiles.strip())
        if mol is None:
            return None
        return rdMolDescriptors.CalcMolFormula(mol)
    return None


def calculate_ihd(smiles: str) -> Optional[float]:
    """Calculate Index of Hydrogen Deficiency (Degree of Unsaturation) from SMILES."""
    if not RDKIT_AVAILABLE or not smiles or not smiles.strip():
        return None
    mol = Chem.MolFromSmiles(smiles.strip())
    if mol is None:
        return None
    mol_h = Chem.AddHs(mol)
    counts = {"C": 0, "H": 0, "N": 0, "X": 0}
    for atom in mol_h.GetAtoms():
        sym = atom.GetSymbol()
        if sym == "C":
            counts["C"] += 1
        elif sym == "H":
            counts["H"] += 1
        elif sym == "N":
            counts["N"] += 1
        elif sym in ("F", "Cl", "Br", "I"):
            counts["X"] += 1
    ihd = (2 * counts["C"] + 2 + counts["N"] - counts["H"] - counts["X"]) / 2.0
    return round(ihd, 1)


def editable_mol_block(smiles: str) -> Optional[str]:
    """Give the sketcher coordinates and stereobonds for the learner's own input."""
    if not RDKIT_AVAILABLE:
        return None
    try:
        mol = Chem.MolFromSmiles(smiles)
        if mol is None or mol.GetNumAtoms() > 999:
            return None
        return Chem.MolToMolBlock(mol)
    except (ValueError, RuntimeError):
        # A failed drawing export should never invalidate the SMILES or its grade.
        return None


def render_smiles_svg(smiles: str, width: int = 240, height: int = 150) -> Optional[str]:
    """Render a dark-theme laboratory-grade 2D skeletal SVG using RDKit."""
    if not RDKIT_AVAILABLE or not smiles or not smiles.strip():
        return None
    mol = Chem.MolFromSmiles(smiles.strip())
    if mol is None:
        return None
    try:
        AllChem.Compute2DCoords(mol)
        drawer = rdMolDraw2D.MolDraw2DSVG(width, height)
        opts = drawer.drawOptions()
        opts.clearBackground = False
        opts.bondLineWidth = 2.0
        opts.padding = 0.14
        # High-contrast dark-lab atom palette
        opts.setAtomPalette(
            {
                6: (0.88, 0.92, 0.96),   # C: slate-100
                1: (0.78, 0.84, 0.90),   # H: slate-300
                8: (0.98, 0.44, 0.52),   # O: rose-400
                7: (0.38, 0.72, 0.98),   # N: sky-400
                17: (0.30, 0.86, 0.62),  # Cl: emerald-400
                35: (0.98, 0.68, 0.28),  # Br: amber-400
                9: (0.55, 0.92, 0.45),   # F: lime-400
                16: (0.96, 0.85, 0.30),  # S: yellow-300
            }
        )
        drawer.DrawMolecule(mol)
        drawer.FinishDrawing()
        svg = drawer.GetDrawingText()
        # Make SVG responsive inside containers
        return svg
    except Exception:
        return None


def _estimate_atom_shift_score(atom) -> float:
    """Rough deterministic ¹H chemical shift heuristic (ppm) for matching RDKit H-groups to signals."""
    sym = atom.GetSymbol()
    if sym == "O":
        # Check carboxylic acid -COOH vs phenol vs alcohol
        for nbr in atom.GetNeighbors():
            if nbr.GetSymbol() == "C":
                if any(b.GetBondTypeAsDouble() == 2.0 and b.GetOtherAtom(nbr).GetSymbol() == "O" for b in nbr.GetBonds()):
                    return 11.5
                if nbr.GetIsAromatic():
                    return 6.8
        return 3.5
    if sym == "N":
        if atom.GetIsAromatic():
            return 10.5  # pyrrolic NH
        for nbr in atom.GetNeighbors():
            if nbr.GetSymbol() == "C" and any(
                b.GetBondTypeAsDouble() == 2.0 and b.GetOtherAtom(nbr).GetSymbol() == "O"
                for b in nbr.GetBonds()
            ):
                return 7.5
        return 3.0
    if sym == "S":
        return 2.0

    # Carbon-bound H
    # Aldehyde C(=O)H
    has_double_o = any(
        b.GetBondTypeAsDouble() == 2.0 and b.GetOtherAtom(atom).GetSymbol() == "O"
        for b in atom.GetBonds()
    )
    if has_double_o:
        return 9.8

    if atom.GetIsAromatic():
        # Relative shifts for ring CH. Pyridine-like N deshields alpha/para
        # positions, whereas electron-rich five-membered rings shield beta CH.
        score = 7.25
        mol = atom.GetOwningMol()
        for ring in mol.GetRingInfo().AtomRings():
            if atom.GetIdx() not in ring:
                continue
            for pos, idx in enumerate(ring):
                delta = abs(pos - ring.index(atom.GetIdx()))
                distance = min(delta, len(ring) - delta)
                site = mol.GetAtomWithIdx(idx)
                if not site.GetIsAromatic():
                    continue
                if site.GetSymbol() == "N" and site.GetDegree() == 2 and not site.GetTotalNumHs():
                    score += {1: 1.1, 2: 0.08, 3: 0.45}.get(distance, 0)
                elif len(ring) == 5 and site.GetSymbol() in ("O", "N", "S"):
                    score += {"O": 0.2, "N": -0.35, "S": 0.1}[site.GetSymbol()] if distance == 1 else (
                        -0.2 if site.GetSymbol() == "S" else -0.85
                    )
                elif distance in (1, 3):
                    for sub in site.GetNeighbors():
                        if sub.GetIdx() in ring or sub.GetIsAromatic():
                            continue
                        if sub.GetSymbol() == "N" and sub.GetFormalCharge() > 0:
                            score += 0.8
                        elif sub.GetSymbol() in ("O", "N"):
                            score -= 0.45
                        elif any(b.GetBondTypeAsDouble() >= 2 and b.GetOtherAtom(sub).GetSymbol() in ("O", "N")
                                 for b in sub.GetBonds()):
                            score += 0.6 if distance == 1 else 0.25
        return score

    # Alkene / alkyne
    hyb = str(atom.GetHybridization())
    if "SP2" in hyb:
        return 5.8
    if "SP" == hyb:
        return 2.6

    # sp3 C-H
    score = 1.15
    num_h = atom.GetTotalNumHs()
    if num_h == 2:
        score += 0.25
    elif num_h == 1:
        score += 0.50

    for nbr in atom.GetNeighbors():
        nsym = nbr.GetSymbol()
        if nsym == "O":
            # Ester -O-CH2- is further downfield than ether/alcohol
            is_ester_o = any(
                other.GetIdx() != atom.GetIdx()
                and any(
                    b.GetBondTypeAsDouble() == 2.0 and b.GetOtherAtom(other).GetSymbol() == "O"
                    for b in other.GetBonds()
                )
                for other in nbr.GetNeighbors()
            )
            score += 2.9 if is_ester_o else 2.4
        elif nsym in ("F", "Cl", "Br", "I"):
            score += 2.3
        elif nsym == "N":
            # Nitro group -NO2 is strongly deshielding
            has_o_nbr = any(o.GetSymbol() == "O" for o in nbr.GetNeighbors())
            score += 3.0 if has_o_nbr else 1.7
        elif nsym == "S":
            score += 1.4
        elif nsym == "C":
            if nbr.GetIsAromatic():
                score += 1.35
            elif any(
                b.GetBondTypeAsDouble() == 2.0 and b.GetOtherAtom(nbr).GetSymbol() == "O"
                for b in nbr.GetBonds()
            ):
                score += 1.15
            elif any(
                b.GetBondTypeAsDouble() >= 2.0 for b in nbr.GetBonds()
            ):
                score += 0.75
    return score


def plausible_hh_pair(mol, i: int, j: int, js: list[float], other_js: list[float]) -> bool:
    """Heavy-atom distances 0/1/2 correspond to ²J/³J/⁴J between protons."""
    distance = Chem.GetDistanceMatrix(mol)[i, j]
    if distance > 2 or (i == j and mol.GetAtomWithIdx(i).GetTotalNumHs() != 2):
        return False
    return any(
        min(a, b) > 0 and abs(a - b) <= 0.35 + 1e-9 and (distance < 2 or max(a, b) <= 3)
        for a in js for b in other_js
    )


def _teaching_assignment(mol, signals, estimates, ranks):
    """Fit small teaching spectra jointly so a 1H peak cannot steal part of a 5H overlap."""
    # CH2 protons can have different shifts. Keep every methyl together, even
    # where two methyls have different shifts (e.g. restricted amide rotation).
    if not signals or len(signals) > 7 or len(estimates) > 8 or mol.GetNumAtoms() > 32:
        return None
    counts = {i: mol.GetAtomWithIdx(i).GetTotalNumHs() for i in estimates}
    split = sorted(s["integration"] for s in signals) != sorted(counts.values())
    units = []
    for i, n in counts.items():
        units.extend([(i, 1), (i, 1)] if split and n == 2 else [(i, n)])
    if len(units) > 8:
        return None  # Bound the exact search; use the general assignment otherwise.

    dist = Chem.GetDistanceMatrix(mol)
    labels = {s["label"] for s in signals}
    pairs = {tuple(sorted((s["label"], p))) for s in signals for p in (s.get("coupled_to") or [])
             if p in labels and s["label"] != p}
    small_j = {s["label"] for s in signals if any(0 < j <= 3 for j in (s.get("j_values_hz") or []))}
    # A textbook approximate multiplet may omit a small J on one side.
    limits = {(a, b): 2 if a in small_j or b in small_j else 1 for a, b in pairs}
    # Lower terminal vinyl shifts distinguish CH2=CH from its internal CH.
    shifts = dict(estimates)
    for idx in shifts:
        atom = mol.GetAtomWithIdx(idx)
        if atom.GetHybridization() == Chem.HybridizationType.SP2 and atom.GetTotalNumHs() == 2:
            shifts[idx] = 5.2

    # Enumerate the possible peak integrals once; each bit represents one
    # indivisible unit. A complete assignment uses each unit exactly once.
    candidates = {}
    for mask in range(1, 1 << len(units)):
        group = [unit for i, unit in enumerate(units) if mask & (1 << i)]
        total = sum(n for _, n in group)
        indices = sorted({i for i, _ in group})
        rank_count = len({ranks[i] for i in indices})
        candidates.setdefault(total, []).append((mask, indices, rank_count, group))

    best = None
    best_score = None
    assigned = {}

    def search(pos, remaining, rank_count, shift_error):
        nonlocal best, best_score
        if pos == len(signals):
            if remaining:
                return
            # Preserve symmetry and avoid impossible paths. Prefer shorter
            # paths only when shifts cannot distinguish two assignments.
            invalid = long_paths = 0
            for (a, b), limit in limits.items():
                distance = min(dist[i, j] for i in assigned[a] for j in assigned[b])
                invalid += int(distance > limit)
                long_paths += int(distance == 2)
            score = (rank_count, invalid, round(shift_error, 6), long_paths)
            if best_score is None or score < best_score:
                best, best_score = assigned.copy(), score
            return
        sig = signals[pos]
        for mask, indices, count, group in candidates.get(sig["integration"], []):
            if mask & remaining == mask:
                assigned[sig["label"]] = indices
                error = sum(n * (shifts[i] - sig["ppm"]) ** 2 for i, n in group)
                search(pos + 1, remaining ^ mask, rank_count + count, shift_error + error)

    search(0, (1 << len(units)) - 1, 0, 0.0)
    return best


def build_interactive_molecule_map(
    smiles: str,
    signals: list[dict],
    width: int = 440,
    height: int = 280,
    theme: str = "dark",
    *,
    case_code: Optional[str] = None,
) -> Optional[dict]:
    """
    Render a 2D RDKit SVG and return exact pixel coordinates for H-bearing atoms,
    mapped deterministically to the case's ¹H NMR signals and their coupling partners.
    """
    if not RDKIT_AVAILABLE or not smiles or not smiles.strip():
        return None
    mol = Chem.MolFromSmiles(smiles.strip())
    if mol is None:
        return None
    try:
        AllChem.Compute2DCoords(mol)
        drawer = rdMolDraw2D.MolDraw2DSVG(width, height)
        opts = drawer.drawOptions()
        opts.clearBackground = False
        opts.bondLineWidth = 2.2
        opts.padding = 0.16
        if theme == "light":
            opts.setAtomPalette(
                {
                    6: (0.12, 0.16, 0.24),
                    1: (0.25, 0.30, 0.38),
                    8: (0.85, 0.15, 0.28),
                    7: (0.10, 0.42, 0.85),
                    17: (0.06, 0.58, 0.38),
                    35: (0.78, 0.40, 0.05),
                    9: (0.20, 0.62, 0.15),
                    16: (0.68, 0.52, 0.04),
                }
            )
        else:
            opts.setAtomPalette(
                {
                    6: (0.88, 0.92, 0.96),
                    1: (0.78, 0.84, 0.90),
                    8: (0.98, 0.44, 0.52),
                    7: (0.38, 0.72, 0.98),
                    17: (0.30, 0.86, 0.62),
                    35: (0.98, 0.68, 0.28),
                    9: (0.55, 0.92, 0.45),
                    16: (0.96, 0.85, 0.30),
                }
            )
        drawer.DrawMolecule(mol)
        drawer.FinishDrawing()
        svg = drawer.GetDrawingText()

        # Group symmetry-equivalent H-bearing heavy atoms
        ranks = list(Chem.CanonicalRankAtoms(mol, breakTies=False))
        groups_by_rank: dict[int, list[int]] = {}
        atom_coords: dict[int, dict] = {}
        for atom in mol.GetAtoms():
            idx = atom.GetIdx()
            pt = drawer.GetDrawCoords(idx)
            num_h = atom.GetTotalNumHs()
            atom_coords[idx] = {
                "atom_idx": idx,
                "symbol": atom.GetSymbol(),
                "x": round(float(pt.x), 2),
                "y": round(float(pt.y), 2),
                "num_h": num_h,
                "signal_label": None,
            }
            if num_h > 0:
                groups_by_rank.setdefault(ranks[idx], []).append(idx)

        h_groups = []
        for rank, idxs in groups_by_rank.items():
            rep = mol.GetAtomWithIdx(idxs[0])
            total_h = sum(mol.GetAtomWithIdx(i).GetTotalNumHs() for i in idxs)
            h_groups.append(
                {
                    "rank": rank,
                    "atom_indices": idxs,
                    "total_h": total_h,
                    "est_ppm": _estimate_atom_shift_score(rep),
                }
            )
        # Sort downfield -> upfield (high ppm first)
        h_groups.sort(key=lambda g: g["est_ppm"], reverse=True)

        # Sort signals downfield -> upfield
        sorted_signals = sorted(signals, key=lambda s: float(s.get("ppm", 0.0)), reverse=True)
        signal_atom_map: dict[str, list[int]] = {}
        used_group_indices: set[int] = set()

        # Pass 1: exact integration match with closest estimated ppm
        for sig in sorted_signals:
            lbl = str(sig.get("label", ""))
            sig_int = int(round(float(sig.get("integration", 0))))
            sig_ppm = float(sig.get("ppm", 0.0))
            best_gi = None
            best_cost = 1e9
            for gi, grp in enumerate(h_groups):
                if gi in used_group_indices:
                    continue
                if grp["total_h"] == sig_int:
                    cost = abs(grp["est_ppm"] - sig_ppm)
                    if cost < best_cost:
                        best_cost = cost
                        best_gi = gi
            if best_gi is not None:
                used_group_indices.add(best_gi)
                signal_atom_map[lbl] = list(h_groups[best_gi]["atom_indices"])

        # Allocate remaining protons once, including overlapping peaks and
        # diastereotopic CH2. Never reuse an already exhausted CH or CH3.
        remaining = {
            idx: mol.GetAtomWithIdx(idx).GetTotalNumHs()
            for gi, group in enumerate(h_groups) if gi not in used_group_indices
            for idx in group["atom_indices"]
        }
        estimates = {i: g["est_ppm"] for g in h_groups for i in g["atom_indices"]}
        pending = [s for s in sorted_signals if str(s.get("label", "")) not in signal_atom_map]
        for sig in sorted(pending, key=lambda s: int(s.get("integration", 0))):
            need = int(sig.get("integration", 0))
            ppm = float(sig.get("ppm", 0))
            indices = []
            for idx in sorted(remaining, key=lambda i: abs(estimates[i] - ppm)):
                count = remaining[idx]
                if not count or (count == 3 and need < 3):
                    continue
                indices.append(idx)
                take = min(count, need)
                remaining[idx] -= take
                need -= take
                if not need:
                    break
            signal_atom_map[str(sig.get("label", ""))] = indices if not need else []

        reviewed = reviewed_assignment(case_code, smiles, sorted_signals)
        if reviewed:
            signal_atom_map = reviewed["atoms"]
        elif any(s.get("experimental") for s in sorted_signals):
            signal_atom_map = fit_experimental_peaks(mol, sorted_signals, estimates, ranks) or signal_atom_map
        else:
            signal_atom_map = _teaching_assignment(mol, sorted_signals, estimates, ranks) or signal_atom_map

        # Populate atom -> signal_label (for click-to-select)
        for lbl, idxs in signal_atom_map.items():
            for idx in idxs:
                if idx in atom_coords and atom_coords[idx]["signal_label"] is None:
                    atom_coords[idx]["signal_label"] = lbl

        # Symmetry-equivalent atoms can be on opposite sides of the ring.
        # Draw individual paths, never the Cartesian product of two groups.
        by_label = {s["label"]: s for s in sorted_signals}
        coupling_edges = {}
        coupled_atom_map: dict[str, list[int]] = {}
        for sig in sorted_signals:
            lbl = str(sig.get("label", ""))
            partners = dict.fromkeys(sig.get("coupled_to") or [])
            edges = []
            coupling_edges[lbl] = edges
            coupled_idxs: set[int] = set()
            for p_lbl in partners:
                for idx in signal_atom_map.get(str(p_lbl), []):
                    for src in signal_atom_map.get(lbl, []):
                        if idx == src:
                            continue
                        # Adjacent teaching partners are specified explicitly,
                        # even when one side is unresolved. All experimental
                        # paths and all ⁴J links need a matching small-enough J.
                        experimental = sig.get("experimental") or by_label[p_lbl].get("experimental")
                        adjacent = mol.GetBondBetweenAtoms(src, idx) is not None
                        if (experimental or not adjacent) and not plausible_hh_pair(
                            mol, src, idx, sig.get("j_values_hz") or [],
                            by_label[p_lbl].get("j_values_hz") or [],
                        ):
                            continue
                        edges.append([src, idx])
                        coupled_idxs.add(idx)
            # Also exclude self atoms
            self_set = set(signal_atom_map.get(lbl, []))
            coupled_idxs -= self_set
            coupled_atom_map[lbl] = sorted(coupled_idxs)

        return {
            "svg": svg,
            "width": width,
            "height": height,
            "atoms": [a for a in atom_coords.values() if a["num_h"] > 0],
            "signal_atom_map": signal_atom_map,
            "assignment_note": reviewed["basis"] if reviewed else None,
            "coupled_atom_map": coupled_atom_map,
            "coupling_edges": coupling_edges,
        }
    except Exception:
        return None


@lru_cache(maxsize=64)
def vinyl_geometry(smiles: str) -> str | None:
    """A vicinal proton pair can support E/Z only on a single resolved CH=CH."""
    mol = Chem.MolFromSmiles(smiles) if RDKIT_AVAILABLE else None
    if not mol:
        return None
    sites = [s for s in Chem.FindPotentialStereo(mol) if s.type == Chem.StereoType.Bond_Double]
    if len(sites) != 1:
        return None
    bond = mol.GetBondWithIdx(sites[0].centeredOn)
    if any(a.GetAtomicNum() != 6 or a.GetTotalNumHs() != 1
           for a in (bond.GetBeginAtom(), bond.GetEndAtom())):
        return None
    return {Chem.BondStereo.STEREOE: "E", Chem.BondStereo.STEREOZ: "Z"}.get(bond.GetStereo())


@lru_cache(maxsize=512)
def single_center_forms(target_smiles: str) -> tuple[str, ...]:
    """Return the unlabelled form and the pair, changing only one tetrahedral site.

    Enumerate on the reference, never on an arbitrary student molecule. Keeping
    isomeric SMILES preserves alkene and imine geometry, isotopes and charges.
    """
    mol = Chem.MolFromSmiles(target_smiles) if RDKIT_AVAILABLE else None
    if not mol or mol.GetStereoGroups() or len(Chem.GetMolFrags(mol)) != 1:
        return ()
    centers = []
    for site in Chem.FindPotentialStereo(mol):
        if site.type == Chem.StereoType.Atom_Tetrahedral:
            centers.append(site.centeredOn)
        elif site.type != Chem.StereoType.Bond_Double or site.specified != Chem.StereoSpecified.Specified:
            return ()
    if len(centers) != 1:
        return ()
    atom = mol.GetAtomWithIdx(centers[0])
    forms = []
    for tag in (Chem.ChiralType.CHI_UNSPECIFIED, Chem.ChiralType.CHI_TETRAHEDRAL_CW,
                Chem.ChiralType.CHI_TETRAHEDRAL_CCW):
        atom.SetChiralTag(tag)
        # A potential center on a symmetric ring can disappear on re-parsing.
        form = canonicalize_smiles(Chem.MolToSmiles(mol, isomericSmiles=True))
        if not form or form in forms:
            return ()
        forms.append(form)
    return tuple(forms)


def verify_structure(
    submitted_smiles: Optional[str], target_smiles: str, *,
    allow_single_center: bool = False, allow_connectivity_only: bool = False,
) -> StructureVerificationResult:
    if not RDKIT_AVAILABLE:
        raise RuntimeError("RDKit is required for structure verification")
    target_canon = canonicalize_smiles(target_smiles)
    target_formula = get_molecular_formula(target_smiles)

    if not submitted_smiles or not submitted_smiles.strip():
        return StructureVerificationResult(
            valid_smiles=False,
            match_kind="none",
            formula_match=False,
            submitted_canonical=None,
            target_canonical=target_canon,
            submitted_formula=None,
            target_formula=target_formula,
            validator_engine="rdkit",
            message="未提供有效的分子结构（SMILES）。",
        )

    sub_canon = canonicalize_smiles(submitted_smiles)
    if sub_canon is None:
        return StructureVerificationResult(
            valid_smiles=False,
            match_kind="none",
            formula_match=False,
            submitted_canonical=None,
            target_canonical=target_canon,
            submitted_formula=None,
            target_formula=target_formula,
            validator_engine="rdkit",
            message=f"输入的 SMILES ({submitted_smiles}) 无法通过化学结构解析，请检查价键或选择候选分子。",
        )

    sub_formula = get_molecular_formula(submitted_smiles)
    formula_match = sub_formula == target_formula
    stereo_only_mismatch = False
    match_kind = "none"
    forms = single_center_forms(target_canon) if allow_single_center and formula_match and target_canon else ()

    if sub_canon == target_canon:
        match_kind = "exact"
        msg = f"结构验证通过（{sub_formula or ''}，规范 SMILES 匹配）。"
    elif sub_canon in forms and target_canon in forms:
        if sub_canon == forms[0]:
            match_kind = "omitted"
            msg = "连接方式正确，本题允许省略该手性中心的绝对构型。"
        elif target_canon == forms[0]:
            match_kind = "specified"
            msg = "连接方式正确。你标出了一种可能的构型，本题不要求指定 R/S。"
        else:
            match_kind = "enantiomer"
            msg = "你提交的是参考结构的对映体，本题两种绝对构型都判对。"
    elif formula_match:
        submitted = canonicalize_smiles(sub_canon, connectivity_only=True)
        if submitted and submitted == canonicalize_smiles(target_canon, connectivity_only=True):
            if allow_connectivity_only:
                match_kind = "connectivity"
                msg = "连接方式正确。你和参考图的立体标注不同，本次只评连接方式，未判定构型。"
            else:
                stereo_only_mismatch = True
                msg = (f"分子式（{sub_formula}）和连接方式一致，立体化学标注与参考结构不同。"
                       + ("请核对双键的 E/Z 构型及标注。" if forms else "请核对构型或是否需要标注。"))
        else:
            msg = f"分子式一致（{sub_formula}），但连接方式/官能团位置与目标结构不同（同分异构体差异）。"
    else:
        msg = f"分子式不匹配：提交结构为 {sub_formula or '未知'}，目标分子式为 {target_formula or '未知'}。"

    return StructureVerificationResult(
        valid_smiles=True,
        match_kind=match_kind,
        stereo_only_mismatch=stereo_only_mismatch,
        formula_match=formula_match,
        submitted_canonical=sub_canon,
        target_canonical=target_canon,
        submitted_formula=sub_formula,
        target_formula=target_formula,
        validator_engine="rdkit",
        message=msg,
    )
