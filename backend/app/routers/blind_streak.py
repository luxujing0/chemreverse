"""Server-scored blind challenge. Never return case identifiers, candidates or assignments."""
import json
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from ..chemistry import validator
from ..database import get_db
from ..models import BlindStreak, Case, Student
from ..retired_cases import RETIRED_CODES
from ..services.access import ensure_student_access, student_token_header

# Use the audited exclusions in addition to the runtime stereochemistry guard.
_AUDIT = Path(__file__).resolve().parents[1] / "data" / "answer_audit.json"
_EXCLUDED = RETIRED_CODES.union(json.loads(_AUDIT.read_text(encoding="utf-8"))["blind_excluded_codes"])

router = APIRouter(prefix="/students/{student_id}/blind-streak", tags=["blind-streak"])


class Answer(BaseModel):
    round_id: str = Field(min_length=32, max_length=32)
    smiles: str = Field(min_length=1, max_length=512)


def _run(student_id: int, db: Session = Depends(get_db), token: Optional[str] = Depends(student_token_header)):
    ensure_student_access(db, student_id, token)
    if db.get(Student, student_id) is None:
        raise HTTPException(404, "未找到该学生")
    return db.get(BlindStreak, student_id)


def _pool(db):
    # Absolute configuration cannot be inferred from an achiral 1H spectrum.
    return db.query(Case).filter(
        Case.difficulty >= 4, Case.code.notin_(_EXCLUDED),
        ~Case.target_smiles.contains("@"), Case.frequency_mhz > 0,
        Case.solvent != "未注明", Case.spectrum.has(),
    )


def _question(case, round_id):
    spectrum = case.spectrum
    experimental = spectrum.data_source_type == "experimental_nmrexp"
    note = "NMRexp 文献实验数据 · 重绘谱图" if experimental else "教学模拟谱"
    return {
        "round_id": round_id, "difficulty": case.difficulty, "formula": case.formula,
        "spectrum": {
            "id": 0, "nucleus": spectrum.nucleus, "solvent": spectrum.solvent,
            "frequency_mhz": spectrum.frequency_mhz, "ppm_min": spectrum.ppm_min,
            "ppm_max": spectrum.ppm_max, "data_source_type": spectrum.data_source_type,
            "data_source_note": note,
            "signals": [
                {
                    "id": i, "label": s.label, "ppm": s.ppm, "integration": s.integration,
                    "multiplicity": s.multiplicity, "multiplicity_zh": s.multiplicity_zh,
                    "j_values_hz": s.j_values_hz or [], "coupled_to": [], "shift_category": None,
                    # No inferred exchange sites or assignment text in the challenge.
                    "d2o_exchangeable": False,
                }
                for i, s in enumerate(spectrum.signals)
            ],
        },
    }


def _summary(db, student_id, run, case):
    top = db.query(BlindStreak.student_id, BlindStreak.best).filter(BlindStreak.best > 0).order_by(
        BlindStreak.best.desc(), BlindStreak.student_id
    ).limit(10)
    return {
        "current": run.current if run else 0, "best": run.best if run else 0,
        "leaderboard": [{"mine": sid == student_id, "best": best} for sid, best in top],
        "question": _question(case, run.round_id) if case else None,
    }


@router.get("")
def status(student_id: int, db: Session = Depends(get_db), run=Depends(_run)):
    case = _pool(db).filter_by(id=run.case_id).first() if run and run.case_id else None
    return _summary(db, student_id, run, case)


@router.post("/start")
def start(student_id: int, db: Session = Depends(get_db), run=Depends(_run)):
    if not validator.RDKIT_AVAILABLE:
        raise HTTPException(503, "RDKit 暂不可用，无法开始挑战")
    case = _pool(db).filter_by(id=run.case_id).first() if run and run.case_id else None
    if not case:
        case = _pool(db).order_by(func.random()).first()
        if not case:
            raise HTTPException(404, "暂无高难度题目")
        if run is None:
            run = BlindStreak(student_id=student_id)
            db.add(run)
        run.case_id = case.id
        try:
            db.flush()
        except (IntegrityError, StaleDataError):
            db.rollback()
            raise HTTPException(409, "挑战状态已变更，请刷新")
    result = _summary(db, student_id, run, case)
    db.commit()
    return result


@router.post("/answer")
def answer(student_id: int, body: Answer, db: Session = Depends(get_db), run=Depends(_run)):
    if not run or not run.case_id or body.round_id != run.round_id:
        raise HTTPException(409, "本题已结束，请刷新")
    case = _pool(db).filter_by(id=run.case_id).first()
    if not case:
        raise HTTPException(409, "本题已下架，请刷新后继续")
    if not validator.RDKIT_AVAILABLE:
        raise HTTPException(503, "RDKit 暂不可用，本轮保留")
    verification = validator.verify_structure(body.smiles, case.target_smiles)
    if not verification.valid_smiles:
        raise HTTPException(422, "无法解析结构，请检查价键后重新提交")
    correct = verification.is_exact_match
    run.current = run.current + 1 if correct else 0
    run.best = max(run.best, run.current)
    next_case = _pool(db).filter(Case.id != case.id).order_by(func.random()).first() if correct else None
    run.case_id = next_case.id if next_case else None
    try:
        db.flush()
    except StaleDataError:
        db.rollback()
        raise HTTPException(409, "本题已结束，请刷新")
    result = _summary(db, student_id, run, next_case)
    result["correct"] = correct
    db.commit()
    return result
