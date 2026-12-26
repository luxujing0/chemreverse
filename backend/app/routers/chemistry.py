from typing import Any, Optional
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from ..chemistry.validator import (
    RDKIT_AVAILABLE,
    build_interactive_molecule_map,
    calculate_ihd,
    canonicalize_smiles,
    editable_mol_block,
    get_molecular_formula,
    render_smiles_svg,
)
from ..services.nmrexp_parser import validate_nmrexp_entry

router = APIRouter(prefix="/chemistry", tags=["chemistry"])


class NmrExpParseRequest(BaseModel):
    smiles: str
    nmr_text: Optional[str] = None
    structured_peaks: Optional[list[dict[str, Any]]] = None
    solvent: Optional[str] = None
    frequency_mhz: Optional[float] = Field(default=None, gt=0, allow_inf_nan=False)
    source_id: str = "NMRexp"


@router.post("/parse-nmrexp")
def parse_nmrexp_endpoint(req: NmrExpParseRequest):
    return validate_nmrexp_entry(
        smiles=req.smiles,
        nmr_text=req.nmr_text,
        structured_peaks=req.structured_peaks,
        solvent=req.solvent,
        frequency_mhz=req.frequency_mhz,
        source_id=req.source_id,
    )


@router.get("/svg")
def get_smiles_svg(
    smiles: str = Query(..., min_length=1),
    w: int = Query(220, ge=80, le=600),
    h: int = Query(130, ge=60, le=400),
):
    svg = render_smiles_svg(smiles, width=w, height=h)
    if not svg:
        raise HTTPException(status_code=400, detail="无法渲染该 SMILES 结构图")
    return Response(
        content=svg,
        media_type="image/svg+xml",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.get("/inspect")
def inspect_smiles(smiles: str = Query(..., min_length=1)):
    canon = canonicalize_smiles(smiles)
    if not canon:
        return {
            "valid": False,
            "rdkit_available": RDKIT_AVAILABLE,
            "canonical_smiles": None,
            "mol_block": None,
            "formula": None,
            "ihd": None,
            "svg": None,
            "message": "SMILES 语法无法解析，请检查括号、环编号或原子价键。",
        }
    formula = get_molecular_formula(canon)
    ihd = calculate_ihd(canon)
    svg = render_smiles_svg(canon, width=260, height=150)
    return {
        "valid": True,
        "rdkit_available": RDKIT_AVAILABLE,
        "canonical_smiles": canon,
        "mol_block": editable_mol_block(canon),
        "formula": formula,
        "ihd": ihd,
        "svg": svg,
        "message": f"合法分子结构：{formula}（IHD = {ihd}）",
    }


class MoleculeMapRequest(BaseModel):
    smiles: str
    signals: list[dict[str, Any]] = []
    width: int = 440
    height: int = 280
    theme: str = "dark"


@router.post("/molecule-map")
def get_interactive_molecule_map(req: MoleculeMapRequest):
    w = max(200, min(720, req.width))
    h = max(160, min(520, req.height))
    theme = "light" if req.theme == "light" else "dark"
    data = build_interactive_molecule_map(
        smiles=req.smiles,
        signals=req.signals,
        width=w,
        height=h,
        theme=theme,
    )
    if not data:
        raise HTTPException(status_code=400, detail="无法生成可交互分子原子坐标图")
    return data
