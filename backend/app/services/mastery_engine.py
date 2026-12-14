"""
Interpretable multi-factor Mastery Estimation Engine.
Mastery is NOT raw accuracy; it integrates:
- Correctness & process score
- Repeated error streaks vs isolated slips
- Hint dependency penalty (especially Level 3-4 hints)
- Cross-case evidence confidence
- Spaced-repetition review scheduling
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from ..models import KnowledgePoint, MasteryRecord, Student
from .error_diagnosis import DiagnosisResult


def _status_from_score(score: float, attempts: int) -> str:
    if attempts == 0:
        return "unassessed"
    if score < 0.45:
        return "weak"
    if score < 0.70:
        return "developing"
    if score < 0.85:
        return "proficient"
    return "mastered"


def _review_interval_days(status: str) -> int:
    return {
        "unassessed": 1,
        "weak": 1,
        "developing": 3,
        "proficient": 7,
        "mastered": 14,
    }.get(status, 3)


def update_mastery_from_attempt(
    db: Session,
    student: Student,
    diagnosis: DiagnosisResult,
    is_correct: bool,
    hints_used: int,
    max_hint_level: int,
) -> list[dict]:
    now = datetime.now(timezone.utc)
    updated_summary: list[dict] = []

    kp_map = {
        kp.code: kp
        for kp in db.query(KnowledgePoint)
        .filter(KnowledgePoint.code.in_(list(diagnosis.kp_outcomes.keys())))
        .all()
    }

    # Hint penalty factor: Level 1-2 light penalty, Level 3-4 heavy penalty
    hint_penalty = 0.0
    if max_hint_level >= 4:
        hint_penalty = 0.14
    elif max_hint_level == 3:
        hint_penalty = 0.09
    elif max_hint_level == 2:
        hint_penalty = 0.04
    elif hints_used > 0:
        hint_penalty = 0.02

    error_by_kp = {}
    for err in diagnosis.errors:
        error_by_kp.setdefault(err.knowledge_point_code, []).append(err)

    for kp_code, passed in diagnosis.kp_outcomes.items():
        kp = kp_map.get(kp_code)
        if not kp:
            continue

        record = (
            db.query(MasteryRecord)
            .filter(
                MasteryRecord.student_id == student.id,
                MasteryRecord.knowledge_point_id == kp.id,
            )
            .first()
        )
        if not record:
            record = MasteryRecord(
                student_id=student.id,
                knowledge_point_id=kp.id,
                mastery_score=0.35,
                confidence=0.15,
                status="unassessed",
            )
            db.add(record)
            db.flush()

        old_score = record.mastery_score
        record.attempts_count += 1

        # Update hint dependency EMA
        hint_signal = min(1.0, (hints_used * 0.25) + (max_hint_level * 0.15))
        record.hint_dependency = round(0.7 * record.hint_dependency + 0.3 * hint_signal, 3)

        if passed and is_correct:
            record.correct_count += 1
            record.recent_error_streak = 0
            # Independent solve yields strong gain; heavy hint usage yields modest gain
            base_gain = 0.18 * (1.0 - record.mastery_score * 0.45)
            delta = max(0.03, base_gain - hint_penalty)
            record.mastery_score = min(0.98, round(record.mastery_score + delta, 3))
        elif passed and not is_correct:
            # Sub-skill was right even though final structure failed
            delta = max(0.01, 0.05 - hint_penalty * 0.5)
            record.mastery_score = min(0.95, round(record.mastery_score + delta, 3))
        else:
            record.recent_error_streak += 1
            kp_errors = error_by_kp.get(kp_code, [])
            has_recurring = any(e.severity == "recurring_gap" for e in kp_errors)
            # Recurring knowledge gap drops mastery more than an isolated slip
            base_drop = 0.14 if has_recurring else 0.08
            streak_extra = min(0.08, (record.recent_error_streak - 1) * 0.03)
            record.mastery_score = max(0.08, round(record.mastery_score - base_drop - streak_extra, 3))

        record.confidence = min(0.95, round(record.confidence + 0.12, 3))
        record.status = _status_from_score(record.mastery_score, record.attempts_count)
        record.last_practiced_at = now
        record.next_review_at = now + timedelta(days=_review_interval_days(record.status))
        record.updated_at = now

        updated_summary.append(
            {
                "code": kp.code,
                "name_zh": kp.name_zh,
                "old_score": round(old_score, 3),
                "new_score": record.mastery_score,
                "delta": round(record.mastery_score - old_score, 3),
                "status": record.status,
            }
        )

    # Update student XP & level based on overall mastery
    all_records = (
        db.query(MasteryRecord).filter(MasteryRecord.student_id == student.id).all()
    )
    avg_mastery = (
        sum(r.mastery_score for r in all_records) / len(all_records)
        if all_records
        else 0.35
    )
    student.current_level = max(1, min(5, int(avg_mastery * 5) + 1))
    student.xp += 45 if is_correct else 15
    student.last_active_at = now

    return updated_summary


def update_mastery_from_diagnostic(
    db: Session, student: Student, results: list[dict]
) -> list[dict]:
    """Initialize mastery portrait from the 4-question diagnostic."""
    now = datetime.now(timezone.utc)
    kp_map = {kp.code: kp for kp in db.query(KnowledgePoint).all()}
    updated = []

    for item in results:
        kp = kp_map.get(item["knowledge_point_code"])
        if not kp:
            continue
        record = (
            db.query(MasteryRecord)
            .filter(
                MasteryRecord.student_id == student.id,
                MasteryRecord.knowledge_point_id == kp.id,
            )
            .first()
        )
        if not record:
            continue
        record.attempts_count += 1
        if item["is_correct"]:
            record.correct_count += 1
            record.mastery_score = 0.72
            record.recent_error_streak = 0
        else:
            record.mastery_score = 0.25
            record.recent_error_streak = 1
        record.confidence = 0.45
        record.status = _status_from_score(record.mastery_score, record.attempts_count)
        record.last_practiced_at = now
        record.next_review_at = now + timedelta(days=_review_interval_days(record.status))
        record.updated_at = now
        updated.append(
            {
                "code": kp.code,
                "name_zh": kp.name_zh,
                "mastery_score": record.mastery_score,
                "status": record.status,
            }
        )

    student.diagnostic_completed = True
    student.xp += 30
    student.last_active_at = now
    return updated
