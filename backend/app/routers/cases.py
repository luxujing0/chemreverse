from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..chemistry.validator import verify_structure
from ..database import get_db
from ..models import Attempt, Case, ErrorRecord, ReasoningEvent, Student
from ..schemas import AttemptResultOut, AttemptSubmitRequest, ErrorItemOut, SignalOut
from ..services.adaptive_engine import recommend_next_case
from ..services.error_diagnosis import diagnose_attempt
from ..services.mastery_engine import update_mastery_from_attempt
from ..services.tutor_service import generate_attempt_feedback

router = APIRouter(prefix="/cases", tags=["cases"])

COMMON_FRAGMENTS_POOL = [
    "-CH3",
    "-CH2CH3",
    "-CH(CH3)2",
    "-C(CH3)3",
    "-OCH3",
    "-OCH2CH3",
    "-OH",
    "-COOH",
    "-NH2",
    "-C#CH",
    "CH3-C(=O)-",
    "-C(=O)-",
    "-CHO",
    "H-C(=O)O-",
    "H-C(=O)N-",
    "-N(CH3)2",
    "-CH2CH2CH3",
    "2-furyl",
    "trans-CH=CH-",
    "-CH=CH2",
    "epoxide-ring",
    "mono-C6H5-",
    "para-C6H4-",
    "ortho-C6H4-",
    "meta-C6H4-",
    "4-pyridyl",
    "Ar-CH2CH3",
]


@router.get("")
def list_cases(student_id: int = Query(1), db: Session = Depends(get_db)):
    cases = db.query(Case).order_by(Case.difficulty.asc(), Case.id.asc()).all()
    attempts = db.query(Attempt).filter(Attempt.student_id == student_id).all()
    solved_ids = {a.case_id for a in attempts if a.is_correct}
    attempt_counts = {}
    for a in attempts:
        attempt_counts[a.case_id] = attempt_counts.get(a.case_id, 0) + 1

    return {
        "cases": [
            {
                "id": c.id,
                "code": c.code,
                "title": c.title,
                "subtitle": c.subtitle,
                "difficulty": c.difficulty,
                "is_diagnostic": c.is_diagnostic,
                "formula": c.formula,
                "degree_of_unsaturation": c.degree_of_unsaturation,
                "solvent": c.solvent,
                "frequency_mhz": c.frequency_mhz,
                "knowledge_point_codes": c.knowledge_point_codes or [],
                "data_source_type": c.spectrum.data_source_type if c.spectrum else "simulated_pedagogical",
                "solved": c.id in solved_ids,
                "attempts_count": attempt_counts.get(c.id, 0),
            }
            for c in cases
        ]
    }


@router.get("/recommend")
def get_recommended_case(
    student_id: int = Query(1),
    exclude_case_id: Optional[int] = Query(None),
    focus_kp: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    rec = recommend_next_case(
        db, student_id=student_id, exclude_case_id=exclude_case_id, focus_kp_code=focus_kp
    )
    if not rec:
        raise HTTPException(status_code=404, detail="题库暂无可用案件")
    return rec


@router.get("/{case_id}")
def get_case_detail(
    case_id: int,
    student_id: int = Query(1),
    db: Session = Depends(get_db),
):
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case or not case.spectrum:
        raise HTTPException(status_code=404, detail="未找到该氢谱案件")

    solved = (
        db.query(Attempt)
        .filter(
            Attempt.student_id == student_id,
            Attempt.case_id == case_id,
            Attempt.is_correct == True,  # noqa: E712
        )
        .first()
        is not None
    )

    signals_out = []
    for s in case.spectrum.signals:
        signals_out.append(
            {
                "id": s.id,
                "label": s.label,
                "ppm": s.ppm,
                "integration": s.integration,
                "multiplicity": s.multiplicity,
                "multiplicity_zh": s.multiplicity_zh,
                "j_values_hz": s.j_values_hz or [],
                "coupled_to": s.coupled_to or [],
                "shift_category": s.shift_category,
                # Only reveal full assignment details if student already solved this case
                "chemical_environment": s.chemical_environment if solved else None,
                "assignment_fragment": s.assignment_fragment if solved else None,
                "explanation": s.explanation if solved else None,
            }
        )

    # Build fragment choices including expected fragments + realistic distractors
    frag_choices = list(dict.fromkeys((case.expected_fragments or []) + COMMON_FRAGMENTS_POOL))[:10]

    return {
        "id": case.id,
        "code": case.code,
        "title": case.title,
        "subtitle": case.subtitle,
        "difficulty": case.difficulty,
        "is_diagnostic": case.is_diagnostic,
        "formula": case.formula,
        "degree_of_unsaturation": case.degree_of_unsaturation,
        "solvent": case.solvent,
        "frequency_mhz": case.frequency_mhz,
        "known_clues": case.known_clues or [],
        "knowledge_point_codes": case.knowledge_point_codes or [],
        "candidate_options": case.candidate_options or [],
        "available_fragments": frag_choices,
        "solved": solved,
        "spectrum": {
            "id": case.spectrum.id,
            "nucleus": case.spectrum.nucleus,
            "solvent": case.spectrum.solvent,
            "frequency_mhz": case.spectrum.frequency_mhz,
            "ppm_min": case.spectrum.ppm_min,
            "ppm_max": case.spectrum.ppm_max,
            "data_source_type": case.spectrum.data_source_type,
            "data_source_note": case.spectrum.data_source_note,
            "signals": signals_out,
        },
    }


@router.post("/{case_id}/submit", response_model=AttemptResultOut)
def submit_case_attempt(
    case_id: int,
    req: AttemptSubmitRequest,
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(Student.id == req.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="未找到该学生")

    case = db.query(Case).filter(Case.id == case_id).first()
    if not case or not case.spectrum:
        raise HTTPException(status_code=404, detail="未找到该氢谱案件")

    # Resolve SMILES from either direct input or selected candidate option
    submitted_smiles = req.submitted_smiles
    if not submitted_smiles and req.submitted_option_id:
        for opt in case.candidate_options or []:
            if opt.get("id") == req.submitted_option_id:
                submitted_smiles = opt.get("smiles")
                break

    # 1. Deterministic RDKit chemical structure verification
    verification = verify_structure(submitted_smiles, case.target_smiles)

    # 2. Process-level error diagnosis
    diagnosis = diagnose_attempt(
        db=db,
        student_id=student.id,
        case=case,
        signals=case.spectrum.signals,
        signal_analyses=req.signal_analyses,
        selected_fragments=req.selected_fragments,
        reasoning_text=req.reasoning_text,
        verification=verification,
    )

    is_correct = verification.is_exact_match

    # 3. Persist Attempt & ReasoningEvents & ErrorRecords
    attempt = Attempt(
        student_id=student.id,
        case_id=case.id,
        submitted_smiles=submitted_smiles,
        submitted_option_id=req.submitted_option_id,
        signal_analyses=[s.model_dump() for s in req.signal_analyses],
        selected_fragments=req.selected_fragments,
        reasoning_text=req.reasoning_text,
        is_correct=is_correct,
        score=diagnosis.process_score,
        hints_used=req.hints_used,
        max_hint_level=req.max_hint_level,
        duration_seconds=req.duration_seconds,
        diagnosis_summary={
            "correct_judgments": diagnosis.correct_judgments,
            "error_count": len(diagnosis.errors),
        },
    )
    db.add(attempt)
    db.flush()

    for ev in req.events:
        db.add(
            ReasoningEvent(
                attempt_id=attempt.id,
                event_type=str(ev.get("event_type", "interaction")),
                payload=ev.get("payload", {}),
            )
        )

    for err in diagnosis.errors:
        db.add(
            ErrorRecord(
                student_id=student.id,
                attempt_id=attempt.id,
                case_id=case.id,
                knowledge_point_code=err.knowledge_point_code,
                error_type=err.error_type,
                severity=err.severity,
                detail=err.detail,
            )
        )

    # 4. Update student mastery profile
    updated_mastery = update_mastery_from_attempt(
        db=db,
        student=student,
        diagnosis=diagnosis,
        is_correct=is_correct,
        hints_used=req.hints_used,
        max_hint_level=req.max_hint_level,
    )

    # 5. Personalized AI Tutor feedback
    ai_feedback, model_used = generate_attempt_feedback(
        db=db,
        student=student,
        case=case,
        diagnosis=diagnosis,
        is_correct=is_correct,
        reasoning_text=req.reasoning_text,
    )

    db.commit()

    # 6. Recommend next adaptive case
    recommended = recommend_next_case(db, student_id=student.id, exclude_case_id=case.id)

    # Only reveal full solution & target answer if solved (or student reached hint 4)
    reveal_answer = is_correct or req.max_hint_level >= 4

    return AttemptResultOut(
        attempt_id=attempt.id,
        case_id=case.id,
        is_correct=is_correct,
        score=diagnosis.process_score,
        structure_verification={
            "valid_smiles": verification.valid_smiles,
            "is_exact_match": verification.is_exact_match,
            "formula_match": verification.formula_match,
            "submitted_canonical": verification.submitted_canonical,
            "submitted_formula": verification.submitted_formula,
            "target_formula": verification.target_formula,
            "validator_engine": verification.validator_engine,
            "message": verification.message,
        },
        correct_judgments=diagnosis.correct_judgments,
        errors=[
            ErrorItemOut(
                knowledge_point_code=e.knowledge_point_code,
                error_type=e.error_type,
                severity=e.severity,
                detail=e.detail,
            )
            for e in diagnosis.errors
        ],
        ai_feedback=ai_feedback,
        model_used=model_used,
        step_by_step_solution=case.step_by_step_solution if reveal_answer else None,
        target_name_zh=case.target_name_zh if reveal_answer else None,
        target_name_en=case.target_name_en if reveal_answer else None,
        target_smiles=case.target_smiles if reveal_answer else None,
        revealed_signals=[SignalOut.model_validate(s) for s in case.spectrum.signals]
        if reveal_answer
        else None,
        updated_mastery=updated_mastery,
        recommended_next_case=recommended,
    )
