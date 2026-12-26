import base64
import hashlib
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..chemistry import validator
from ..database import get_db
from ..models import Attempt, Case, ErrorRecord, ReasoningEvent, Spectrum, SpectrumReport, Student
from ..schemas import AttemptResultOut, AttemptSubmitRequest, ErrorItemOut, SignalOut, StereoReviewOut
from ..services.adaptive_engine import graded_action, recommend_next_case
from ..services.carbon_spectra import carbon_spectrum, has_carbon
from ..services.error_diagnosis import diagnose_attempt
from ..services import gamification
from ..services.mastery_engine import assess_practice, update_mastery_from_attempt
from ..services.provenance import d2o_simulation_labels, practice_subtitle, practice_title, public_case_texts
from ..services.reading_checks import reading_check
from ..services.stereo_grading import (
    ALKENE_PAIRS, RETRY_MESSAGE, allows_connectivity_only, allows_single_center, assessed_topics, consume_retry,
    offer_retry, pending_stereo, review_note,
)
from ..retired_cases import RETIRED_CODES
from ..services.access import ensure_student_access, is_protected, student_token_header
from ..services.tutor_service import case_answer_revealed, generate_attempt_feedback, served_hint_stats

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
    "-CH=CH-",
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
def list_cases(
    student_id: int = Query(1),
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(student_token_header),
):
    ensure_student_access(db, student_id, token)
    # Project only list fields. Keep answers, peak arrays and reasoning off this hot path.
    progress = (
        db.query(
            Attempt.case_id,
            func.count(Attempt.id).label("attempts_count"),
            func.count(Attempt.id).filter(Attempt.is_correct.is_(True)).label("wins"),
        )
        .filter(Attempt.student_id == student_id)
        .group_by(Attempt.case_id)
        .subquery()
    )
    rows = (
        db.query(
            Case.id, Case.code, Case.title, Case.subtitle, Case.difficulty, Case.is_diagnostic,
            Case.formula, Case.degree_of_unsaturation, Case.solvent, Case.frequency_mhz,
            Case.knowledge_point_codes, Spectrum.data_source_type,
            progress.c.attempts_count, progress.c.wins,
        )
        .outerjoin(Spectrum, Spectrum.case_id == Case.id)
        .outerjoin(progress, progress.c.case_id == Case.id)
        .filter(Case.code.notin_(RETIRED_CODES))
        .order_by(Case.difficulty, Case.id)
    )
    cases = []
    for row in rows:
        summary = row._asdict()
        summary["solved"] = bool(summary.pop("wins"))
        summary["attempts_count"] = row.attempts_count or 0
        summary["knowledge_point_codes"] = assessed_topics(row)
        summary["data_source_type"] = row.data_source_type or "simulated_pedagogical"
        if not summary["solved"]:
            summary["title"] = practice_title(row.code, row.title)
            summary["subtitle"] = practice_subtitle(row)
        summary["has_carbon"] = has_carbon(row.code, row.data_source_type, row.solvent, row.frequency_mhz)
        cases.append(summary)
    return {"cases": cases}


@router.get("/recommend")
def get_recommended_case(
    student_id: int = Query(1),
    exclude_case_id: Optional[int] = Query(None),
    focus_kp: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(student_token_header),
):
    ensure_student_access(db, student_id, token)
    rec = recommend_next_case(
        db, student_id=student_id, exclude_case_id=exclude_case_id, focus_kp_code=focus_kp
    )
    if not rec:
        raise HTTPException(status_code=404, detail="题库暂无可用案件")
    return rec


def option_handle(code: str, option_id: str) -> str:
    # Legacy IDs can contain the compound name, so expose only an opaque handle.
    return "card_" + hashlib.sha256(f"{code}|{option_id}".encode()).hexdigest()[:16]


def _card_smiles(smiles: str, optional_center: bool) -> str:
    # Draw and submit the same structure. A unique wedge would give away the
    # source molecule. Keep any independently specified double bond geometry.
    if optional_center and "@" in smiles and (forms := validator.single_center_forms(smiles)):
        return forms[0]
    return smiles


def _structure_cards(case: Case) -> list[dict]:
    # Keep names and SMILES out of the payload and image URLs. RDKit emits only
    # drawing paths, and <img> keeps the SVG isolated from the document.
    cards = []
    optional_center = allows_single_center(case)
    for opt in case.candidate_options or []:
        svg = validator.render_smiles_svg(_card_smiles(opt["smiles"], optional_center), width=220, height=108)
        if not svg:
            return []  # never single out one candidate on a partial render
        image = base64.b64encode(svg.encode()).decode("ascii")
        cards.append({"id": option_handle(case.code, opt["id"]), "image_url": f"data:image/svg+xml;base64,{image}"})
    return sorted(cards, key=lambda o: o["id"])


def _previous_variant(db: Session, case: Case, attempt: Attempt | None) -> dict | None:
    """Display the learner's latest accepted variant only on their private profile."""
    if not attempt or not validator.RDKIT_AVAILABLE:
        return None
    kind = (attempt.diagnosis_summary or {}).get("match_kind")
    if kind not in {"connectivity", "enantiomer", "specified", "omitted"} or not is_protected(db, attempt.student_id):
        return None
    checked = validator.verify_structure(
        attempt.submitted_smiles, case.target_smiles, allow_single_center=allows_single_center(case),
        allow_connectivity_only=kind == "connectivity" and allows_connectivity_only(case),
    )
    if checked.match_kind != kind:
        return None  # Do not reinterpret historical scores after a change in evidence.
    return {"submitted_canonical": checked.submitted_canonical, "message": checked.message}


@router.get("/{case_id}")
def get_case_detail(
    case_id: int,
    student_id: int = Query(1),
    focus_kp: Optional[str] = Query(None, max_length=64),
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(student_token_header),
):
    ensure_student_access(db, student_id, token)
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case or not case.spectrum or case.code in RETIRED_CODES:
        raise HTTPException(status_code=404, detail="未找到该氢谱案件")

    last_solve = (
        db.query(Attempt)
        .filter(
            Attempt.student_id == student_id,
            Attempt.case_id == case_id,
            Attempt.is_correct == True,  # noqa: E712
        )
        .order_by(Attempt.id.desc())
        .first()
    )
    solved = last_solve is not None
    # Assignment details and sources open up once the student has solved the case or
    # has been served the Level-4 walkthrough (which already contains the full answer).
    revealed = solved or case_answer_revealed(db, student_id, case_id)

    exchange_labels = d2o_simulation_labels(case)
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
                # Coupling partners and shift category are exactly what the solver form asks
                # for and grades, so they are withheld until the case is solved.
                "coupled_to": (s.coupled_to or []) if revealed else [],
                "shift_category": s.shift_category if revealed else None,
                "d2o_exchangeable": exchange_labels is not None and s.label in exchange_labels,
                # Only reveal full assignment details if student already solved this case
                "chemical_environment": s.chemical_environment if revealed else None,
                "assignment_fragment": s.assignment_fragment if revealed else None,
                "explanation": s.explanation if revealed else None,
            }
        )

    # Build fragment choices including expected fragments + realistic distractors
    # Expected fragments must not always sit at the top of the list (that would give the
    # answer away), so the merged list is put in a stable, case-specific pseudo-random order.
    merged = list(dict.fromkeys((case.expected_fragments or []) + COMMON_FRAGMENTS_POOL))[:10]
    frag_choices = sorted(
        merged, key=lambda f: hashlib.sha256(f"{case.code}|{f}".encode("utf-8")).hexdigest()
    )
    texts = public_case_texts(case, revealed=revealed)
    check = reading_check(case)
    topics = assessed_topics(case)
    action = None
    if focus_kp and not revealed and (not check or check.knowledge_point_code != focus_kp):
        action = graded_action(focus_kp, topics, case)

    return {
        "id": case.id,
        "code": case.code,
        "title": texts["title"],
        "subtitle": texts["subtitle"],
        "difficulty": case.difficulty,
        "is_diagnostic": case.is_diagnostic,
        "formula": case.formula,
        "degree_of_unsaturation": case.degree_of_unsaturation,
        "solvent": case.solvent,
        "frequency_mhz": case.frequency_mhz,
        "known_clues": texts["known_clues"],
        "source_revealed": texts["source_revealed"],
        "knowledge_point_codes": topics,
        "practice_action": action,
        "candidate_options": _structure_cards(case),
        "reading_check": check.public() if check else None,
        "available_fragments": frag_choices,
        "carbon_spectrum": carbon_spectrum(case, revealed=revealed),
        # Re-open the review after a reload or a server-logged level 4 walkthrough.
        "review": {
            "reading_solution": {"answer": check.answer, "explanation": check.explanation} if check else None,
            "stereo_note": review_note(case),
            "previous_variant": _previous_variant(db, case, last_solve),
            "target_name_zh": case.target_name_zh,
            "target_name_en": case.target_name_en,
            "target_smiles": case.target_smiles,
            "step_by_step_solution": case.step_by_step_solution,
        } if revealed else None,
        "solved": solved,
        "spectrum": {
            "id": case.spectrum.id,
            "nucleus": case.spectrum.nucleus,
            "solvent": case.spectrum.solvent,
            "frequency_mhz": case.spectrum.frequency_mhz,
            "ppm_min": case.spectrum.ppm_min,
            "ppm_max": case.spectrum.ppm_max,
            "data_source_type": case.spectrum.data_source_type,
            "data_source_note": texts["data_source_note"],
            "d2o_simulation_available": exchange_labels is not None,
            "signals": signals_out,
        },
    }


@router.post("/{case_id}/submit", response_model=AttemptResultOut | StereoReviewOut)
def submit_case_attempt(
    case_id: int,
    req: AttemptSubmitRequest,
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(student_token_header),
):
    student = db.query(Student).filter(Student.id == req.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="未找到该学生")
    ensure_student_access(db, student.id, token)

    case = db.query(Case).filter(Case.id == case_id).first()
    if not case or not case.spectrum or case.code in RETIRED_CODES:
        raise HTTPException(status_code=404, detail="未找到该氢谱案件")

    if not validator.RDKIT_AVAILABLE:
        raise HTTPException(503, "RDKit 暂不可用，本次提交未计分")
    check = reading_check(case)
    if req.reading_answer and (
        not check or req.reading_answer.code != check.code or req.reading_answer.choice >= len(check.options)
    ):
        raise HTTPException(409, "读谱练习或选项已更新。请刷新题目后重试，本次未计分。")
    optional_center = allows_single_center(case)
    # Resolve SMILES from either direct input or selected candidate option
    submitted_smiles = (req.submitted_smiles or "").strip()
    if submitted_smiles and req.submitted_option_id:
        raise HTTPException(422, "请只提交一种结构。候选卡和自定义输入不能同时提交，本次未计分。")
    if not submitted_smiles and req.submitted_option_id:
        for opt in case.candidate_options or []:
            if req.submitted_option_id in (option_handle(case.code, opt["id"]), opt["id"]):
                submitted_smiles = _card_smiles(opt["smiles"], optional_center)
                break
        else:
            raise HTTPException(422, "候选结构已失效，请重新选择。本次未计分。")

    # 1. Deterministic RDKit chemical structure verification
    verification = validator.verify_structure(
        submitted_smiles, case.target_smiles, allow_single_center=optional_center,
        allow_connectivity_only=bool(req.connectivity_retry) and allows_connectivity_only(case),
    )
    if not verification.valid_smiles:
        raise HTTPException(422, "无法解析提交的结构。请检查原子价键、括号和环编号后重试，本次未计分。")
    # A mapped export can exceed the original PostgreSQL column even for a
    # small molecule. Preserve its full text privately without truncating a bond.
    stored_smiles = submitted_smiles
    limit = Attempt.submitted_smiles.type.length
    if submitted_smiles and len(submitted_smiles) > limit:
        stored_smiles = verification.submitted_canonical
        if not stored_smiles or len(stored_smiles) > limit:
            raise HTTPException(422, "结构过长，无法完整保存。请检查 SMILES 后重试，本次未计分。")
    if req.connectivity_retry and (
        verification.match_kind != "connectivity"
        or not consume_retry(req.connectivity_retry, student.id, case, verification.submitted_canonical)
    ):
        # A stale retry or a forged scope must never turn into a scored attempt.
        raise HTTPException(409, "本次确认已失效，未记分。请重新提交结构。")
    if verification.stereo_only_mismatch and pending_stereo(case):
        return StereoReviewOut(
            message=RETRY_MESSAGE,
            connectivity_retry=offer_retry(student.id, case, verification.submitted_canonical),
        )
    if verification.stereo_only_mismatch and case.code in ALKENE_PAIRS:
        # A pending or stale exercise already returned above. The reviewed
        # alkene is the only remaining assessed stereo difference.
        issue = ("双键的立体标注与谱图证据不符，请核对 E/Z" if validator.vinyl_geometry(verification.submitted_canonical)
                 else "尚未标明双键的立体构型（E/Z）")
        verification.message = (
            f"连接方式正确，{issue}。比较两个烯氢的 J 值，再在图中标明取代基的相对方向。"
            "输入 SMILES 时可用斜线或反斜线表示方向。"
        )
    is_correct = verification.accepted
    connectivity_only = is_correct and allows_connectivity_only(case)

    # Serialize the read/modify/write of first solves and skill evidence on
    # Postgres and SQLite (which ignores SELECT FOR UPDATE). Read XP again
    # after acquiring the lock in case a concurrent tab just committed.
    db.execute(update(Student).where(Student.id == student.id).values(last_active_at=datetime.now(timezone.utc)))
    db.refresh(student)
    hints_used, max_hint_level = served_hint_stats(db, student.id, case.id)
    # A solve resets the episode's hint count, but never relocks the review.
    reveal_answer = is_correct or max_hint_level == 4 or case_answer_revealed(db, student.id, case.id)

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
        from_card=bool(req.submitted_option_id),
        check=check,
        answer=req.reading_answer,
        revealed=reveal_answer,
    )

    assessment = assess_practice(db, student.id, case, diagnosis, is_correct, max_hint_level)

    # 3. Persist Attempt & ReasoningEvents & ErrorRecords
    attempt = Attempt(
        student_id=student.id,
        case_id=case.id,
        submitted_smiles=stored_smiles,
        submitted_option_id=req.submitted_option_id,
        signal_analyses=[s.model_dump() for s in req.signal_analyses],
        selected_fragments=req.selected_fragments,
        reasoning_text=req.reasoning_text,
        is_correct=is_correct,
        score=diagnosis.process_score,
        hints_used=hints_used,
        max_hint_level=max_hint_level,
        duration_seconds=req.duration_seconds,
        diagnosis_summary={
            **({"original_smiles": submitted_smiles} if stored_smiles != submitted_smiles else {}),
            "match_kind": verification.match_kind,
            "assessed_kps": list(diagnosis.kp_outcomes),
            "assessment": assessment.model_dump(),
            "observations": diagnosis.observations,
            **({"reading_answer": req.reading_answer.model_dump()} if req.reading_answer else {}),
            "correct_judgments": diagnosis.correct_judgments,
            "error_count": len(diagnosis.errors),
        },
    )
    unlocked_before = gamification.unlocked_codes(db, student.id)
    rank_before = gamification.rank_info(student.xp)["tier"]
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
        assessment=assessment,
        is_correct=is_correct,
        hints_used=hints_used,
        max_hint_level=max_hint_level,
    )

    # 4b. Game layer: XP once per case, streak, new achievements (no effect on correctness).
    xp = gamification.submission_xp(db, student.id, case, attempt.id, is_correct, hints_used)
    student.xp += xp["xp"]
    streak = gamification.current_streak(
        gamification.activity_days(db, student.id), gamification.local_day(None)
    )
    student.streak_days = max(1, streak)
    rank = gamification.rank_info(student.xp)
    new_achievements = [
        a for a in gamification.achievements(db, student.id) if a["unlocked"] and a["code"] not in unlocked_before
    ]
    reward = {
        "xp_gained": xp["xp"],
        "first_solve": xp["first_solve"],
        "no_hint_bonus": xp["no_hint_bonus"],
        "daily_bonus": xp["daily_bonus"],
        "streak_days": streak,
        "rank": rank,
        "rank_up": rank["tier"] > rank_before,
        "new_achievements": new_achievements,
    }

    # 5. Personalized AI Tutor feedback
    stereo_note = review_note(case)
    ai_feedback, model_used = generate_attempt_feedback(
        db=db,
        student=student,
        case=case,
        diagnosis=diagnosis,
        is_correct=is_correct,
        reasoning_text=req.reasoning_text,
        stereo_note=stereo_note,
        connectivity_only=connectivity_only,
    )

    db.commit()

    # 6. Recommend next adaptive case
    transfer = next((kp for kp, passed in assessment.outcomes.items() if not passed), None)
    if not transfer and assessment.corrected:
        transfer = assessment.corrected[0]
    recommended = recommend_next_case(
        db, student_id=student.id, exclude_case_id=case.id, transfer_kp_code=transfer,
    )

    return AttemptResultOut(
        attempt_id=attempt.id,
        case_id=case.id,
        is_correct=is_correct,
        score=diagnosis.process_score,
        assessment=assessment,
        reading_feedback=diagnosis.reading_feedback,
        observation_notes=diagnosis.observation_notes,
        stereo_note=stereo_note if reveal_answer else None,
        structure_verification={
            "valid_smiles": verification.valid_smiles,
            "is_exact_match": verification.is_exact_match,
            "connectivity_only": connectivity_only,
            "match_kind": verification.match_kind,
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
                signal_label=e.signal_label,
                review_field=e.review_field,
                count_lines=e.count_lines,
            )
            for e in diagnosis.errors
        ],
        ai_feedback=ai_feedback,
        model_used=model_used,
        hints_used=hints_used,
        max_hint_level=max_hint_level,
        step_by_step_solution=case.step_by_step_solution if reveal_answer else None,
        target_name_zh=case.target_name_zh if reveal_answer else None,
        target_name_en=case.target_name_en if reveal_answer else None,
        target_smiles=case.target_smiles if reveal_answer else None,
        carbon_spectrum=carbon_spectrum(case, revealed=True) if reveal_answer else None,
        revealed_signals=[SignalOut.model_validate(s) for s in case.spectrum.signals]
        if reveal_answer
        else None,
        updated_mastery=updated_mastery,
        recommended_next_case=recommended,
        reward=reward,
    )


def _reviewable_case(
    case_id: int,
    student_id: int,
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(student_token_header),
) -> Case:
    ensure_student_access(db, student_id, token)
    case = db.get(Case, case_id)
    if not case or not case.spectrum or case.code in RETIRED_CODES:
        raise HTTPException(404, "未找到该氢谱案件")
    if not case_answer_revealed(db, student_id, case_id):
        raise HTTPException(403, "请先解出本题或查看完整解析")
    return case


@router.get("/{case_id}/molecule-map")
def review_molecule_map(theme: str = "dark", case: Case = Depends(_reviewable_case)):
    """Only the unlocked case can supply a stored peak assignment."""
    experimental = case.spectrum.data_source_type == "experimental_nmrexp"
    signals = [
        dict(label=s.label, ppm=s.ppm, integration=s.integration, coupled_to=s.coupled_to,
             j_values_hz=s.j_values_hz, experimental=experimental)
        for s in case.spectrum.signals
    ]
    data = validator.build_interactive_molecule_map(
        case.target_smiles, signals, height=260, theme=theme, case_code=case.code,
    )
    if not data:
        raise HTTPException(503, "暂时无法绘制复盘分子图")
    return data


@router.post("/{case_id}/report")
def report_spectrum(
    student_id: int,
    signal_label: str = Query("", max_length=32),
    db: Session = Depends(get_db),
    case: Case = Depends(_reviewable_case),
):
    if signal_label and not any(s.label == signal_label for s in case.spectrum.signals):
        raise HTTPException(422, "未知信号")
    key = (case.id, student_id, signal_label)
    if not db.get(SpectrumReport, key):
        db.add(SpectrumReport(case_id=case.id, student_id=student_id, signal_label=signal_label))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if not db.get(SpectrumReport, key):
                raise
    return {"reported": True}
