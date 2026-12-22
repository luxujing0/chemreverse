"""
Chemical structure validation and 2D skeletal SVG rendering using RDKit.
LLMs never decide whether a molecular structure is chemically correct.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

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
    is_exact_match: bool
    formula_match: bool
    submitted_canonical: Optional[str]
    target_canonical: Optional[str]
    submitted_formula: Optional[str]
    target_formula: Optional[str]
    validator_engine: str
    message: str


def canonicalize_smiles(smiles: str) -> Optional[str]:
    if not smiles or not smiles.strip():
        return None
    if RDKIT_AVAILABLE:
        mol = Chem.MolFromSmiles(smiles.strip())
        if mol is None:
            return None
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
        score = 7.3
        for nbr in atom.GetNeighbors():
            nsym = nbr.GetSymbol()
            if nsym in ("O", "N", "S"):
                score += 0.35
            elif any(
                b.GetBondTypeAsDouble() == 2.0 and b.GetOtherAtom(nbr).GetSymbol() == "O"
                for b in nbr.GetBonds()
            ):
                score += 0.45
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


def build_interactive_molecule_map(
    smiles: str,
    signals: list[dict],
    width: int = 440,
    height: int = 280,
    theme: str = "dark",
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

        # Pass 2: for remaining signals (e.g. overlapping multiplets or split diastereotopic peaks),
        # assign remaining unused groups by closest estimated ppm
        for sig in sorted_signals:
            lbl = str(sig.get("label", ""))
            if lbl in signal_atom_map:
                continue
            sig_ppm = float(sig.get("ppm", 0.0))
            remaining = [
                (abs(h_groups[gi]["est_ppm"] - sig_ppm), gi)
                for gi in range(len(h_groups))
                if gi not in used_group_indices
            ]
            if remaining:
                remaining.sort()
                gi = remaining[0][1]
                used_group_indices.add(gi)
                signal_atom_map[lbl] = list(h_groups[gi]["atom_indices"])
            elif h_groups:
                # Fallback: pick closest group even if shared (e.g. diastereotopic CH2)
                closest = min(h_groups, key=lambda g: abs(g["est_ppm"] - sig_ppm))
                signal_atom_map[lbl] = list(closest["atom_indices"])
            else:
                signal_atom_map[lbl] = []

        # Populate atom -> signal_label (for click-to-select)
        for lbl, idxs in signal_atom_map.items():
            for idx in idxs:
                if idx in atom_coords and atom_coords[idx]["signal_label"] is None:
                    atom_coords[idx]["signal_label"] = lbl

        # Build coupled_atom_map from signal.coupled_to (with topological 3-bond H-bearing fallback)
        coupled_atom_map: dict[str, list[int]] = {}
        for sig in sorted_signals:
            lbl = str(sig.get("label", ""))
            partners = sig.get("coupled_to") or []
            coupled_idxs: set[int] = set()
            for p_lbl in partners:
                for idx in signal_atom_map.get(str(p_lbl), []):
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
            "coupled_atom_map": coupled_atom_map,
        }
    except Exception:
        return None


def verify_structure(submitted_smiles: Optional[str], target_smiles: str) -> StructureVerificationResult:
    target_canon = canonicalize_smiles(target_smiles)
    target_formula = get_molecular_formula(target_smiles)

    if not submitted_smiles or not submitted_smiles.strip():
        return StructureVerificationResult(
            valid_smiles=False,
            is_exact_match=False,
            formula_match=False,
            submitted_canonical=None,
            target_canonical=target_canon,
            submitted_formula=None,
            target_formula=target_formula,
            validator_engine="rdkit" if RDKIT_AVAILABLE else "string_fallback",
            message="未提供有效的分子结构（SMILES）。",
        )

    sub_canon = canonicalize_smiles(submitted_smiles)
    if sub_canon is None:
        return StructureVerificationResult(
            valid_smiles=False,
            is_exact_match=False,
            formula_match=False,
            submitted_canonical=None,
            target_canonical=target_canon,
            submitted_formula=None,
            target_formula=target_formula,
            validator_engine="rdkit" if RDKIT_AVAILABLE else "string_fallback",
            message=f"输入的 SMILES ({submitted_smiles}) 无法通过化学结构解析，请检查价键或选择候选分子。",
        )

    sub_formula = get_molecular_formula(submitted_smiles)
    is_exact = sub_canon == target_canon
    formula_match = (sub_formula == target_formula) if (sub_formula and target_formula) else is_exact

    if is_exact:
        msg = f"结构验证通过（{sub_formula or ''}，规范 SMILES 匹配）。"
    elif formula_match:
        msg = f"分子式一致（{sub_formula}），但连接方式/官能团位置与目标结构不同（同分异构体差异）。"
    else:
        msg = f"分子式不匹配：提交结构为 {sub_formula or '未知'}，目标分子式为 {target_formula or '未知'}。"

    return StructureVerificationResult(
        valid_smiles=True,
        is_exact_match=is_exact,
        formula_match=formula_match,
        submitted_canonical=sub_canon,
        target_canonical=target_canon,
        submitted_formula=sub_formula,
        target_formula=target_formula,
        validator_engine="rdkit" if RDKIT_AVAILABLE else "string_fallback",
        message=msg,
    )
