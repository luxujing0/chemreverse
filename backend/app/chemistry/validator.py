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
