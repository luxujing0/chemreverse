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

from ..models import Attempt, Case, ErrorRecord, KnowledgePoint, MasteryRecord, Student
from ..schemas import PracticeAssessment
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


def assess_practice(
    db: Session, student_id: int, case: Case, diagnosis: DiagnosisResult, is_correct: bool, max_hint_level: int
) -> PracticeAssessment:
    """One observation per case and skill. Keep feedback on later tries, without reweighting it."""
    outcomes = diagnosis.kp_outcomes
    previous = db.query(Attempt.id, Attempt.is_correct, Attempt.diagnosis_summary).filter(
        Attempt.student_id == student_id, Attempt.case_id == case.id,
    ).order_by(Attempt.id).all()
    if any(a.is_correct for a in previous):
        kind = "review"
    elif max_hint_level >= 4:
        kind = "walkthrough"
    elif previous:
        kind = "correction" if is_correct else "retry"
    else:
        kind = "assisted" if max_hint_level else "first"

    counted = []
    corrected = []
    if kind not in {"walkthrough", "review"}:
        seen = set()
        legacy_ids = []
        for row in previous:
            summary = row.diagnosis_summary or {}
            if "assessed_kps" in summary:
                seen.update(summary["assessed_kps"])
            else:
                # Legacy grading used all topic tags plus any off-topic errors.
                seen.update(case.knowledge_point_codes or [])
                legacy_ids.append(row.id)
        if legacy_ids:
            seen.update(code for code, in db.query(ErrorRecord.knowledge_point_code).filter(
                ErrorRecord.attempt_id.in_(legacy_ids), ErrorRecord.student_id == student_id,
            ))
        counted = [kp for kp in outcomes if kp not in seen]

    # A learner can also repair a note in a review. Acknowledge it without
    # granting new credit or certifying it as an independent observation.
    latest: dict[str, dict[str, bool]] = {}
    for row in previous:
        for kp, items in (row.diagnosis_summary or {}).get("observations", {}).items():
            latest.setdefault(kp, {}).update(items)
    for kp, items in diagnosis.observations.items():
        # Answering a different question or deleting an error is not a correction.
        outstanding = {key for key, passed in latest.get(kp, {}).items() if not passed}
        if outstanding and outcomes[kp] and outstanding <= items.keys():
            corrected.append(kp)
    return PracticeAssessment(kind=kind, outcomes=outcomes, counted=counted, corrected=corrected)


def update_mastery_from_attempt(
    db: Session,
    student: Student,
    diagnosis: DiagnosisResult,
    assessment: PracticeAssessment,
    is_correct: bool,
    hints_used: int,
    max_hint_level: int,
) -> list[dict]:
    now = datetime.now(timezone.utc)
    updated_summary: list[dict] = []
    if not assessment.counted:
        return []

    kp_map = {
        kp.code: kp
        for kp in db.query(KnowledgePoint)
        .filter(KnowledgePoint.code.in_(assessment.counted))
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

    for kp_code in assessment.counted:
        passed = assessment.outcomes[kp_code]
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

        if passed:
            record.correct_count += 1
            record.recent_error_streak = 0
            base_gain = 0.18 * (1.0 - record.mastery_score * 0.45)
            # A correct sub-skill counts even when the whole structure needs work.
            delta = (max(0.03, base_gain - hint_penalty) if is_correct
                     else max(0.01, 0.05 - hint_penalty * 0.5))
            record.mastery_score = min(0.98, round(record.mastery_score + delta, 3))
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
    # XP for case attempts is awarded in services/gamification.submission_xp.

    return updated_summary


def update_mastery_from_diagnostic(
    db: Session, student: Student, results: list[dict]
) -> list[dict]:
    """
    Initialize mastery portrait from the 6-question graded diagnostic with
    Global Prior Ability Propagation so strong students (e.g. 5/6 or 6/6)
    immediately skip introductory Level 1-2 cases and start at Level 4-5.
    """
    now = datetime.now(timezone.utc)
    all_kps = db.query(KnowledgePoint).order_by(KnowledgePoint.order_index.asc()).all()
    kp_map = {kp.code: kp for kp in all_kps}

    total_q = max(len(results), 1)
    correct_q = sum(1 for item in results if item.get("is_correct"))
    ratio = correct_q / total_q

    # 1. Determine overall starting tier & prior mastery for untested KPs
    if ratio >= 0.99:
        # 6/6: Advanced tier -> skip L1-L3, push straight into L5 capstone/experimental
        target_level = 5
        prior_by_level = {1: 0.90, 2: 0.88, 3: 0.85, 4: 0.78, 5: 0.56}
    elif ratio >= 0.80:
        # 5/6: Upper-intermediate -> skip L1-L2, focus on the missed topic or L4-L5
        target_level = 4
        prior_by_level = {1: 0.84, 2: 0.80, 3: 0.74, 4: 0.55, 5: 0.45}
    elif ratio >= 0.50:
        # 3/6 - 4/6: Intermediate -> L3 core splitting/coupling/exchangeable
        target_level = 3
        prior_by_level = {1: 0.70, 2: 0.65, 3: 0.48, 4: 0.35, 5: 0.25}
    else:
        # 0/6 - 2/6: Foundation -> L1-L2 basics
        target_level = 1
        prior_by_level = {1: 0.32, 2: 0.30, 3: 0.25, 4: 0.20, 5: 0.15}

    tested_outcomes = {item["knowledge_point_code"]: bool(item["is_correct"]) for item in results}
    updated = []

    for kp in all_kps:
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

        if kp.code in tested_outcomes:
            passed = tested_outcomes[kp.code]
            record.attempts_count += 1
            if passed:
                record.correct_count += 1
                # Strong overall score boosts confidence on passed items
                record.mastery_score = 0.86 if ratio >= 0.80 else 0.74
                record.recent_error_streak = 0
            else:
                record.mastery_score = 0.30
                record.recent_error_streak = 1
            record.confidence = 0.55
            record.status = _status_from_score(record.mastery_score, record.attempts_count)
        else:
            # Propagate prior ability to untested KPs so high scorers aren't pulled back to L2
            prior = prior_by_level.get(kp.level, 0.35)
            record.mastery_score = prior
            record.confidence = 0.35 if ratio >= 0.50 else 0.20
            record.status = _status_from_score(prior, 1 if ratio >= 0.50 else 0)
            record.recent_error_streak = 0

        record.last_practiced_at = now
        record.next_review_at = now + timedelta(days=_review_interval_days(record.status))
        record.updated_at = now

        if kp.code in tested_outcomes:
            updated.append(
                {
                    "code": kp.code,
                    "name_zh": kp.name_zh,
                    "mastery_score": record.mastery_score,
                    "status": record.status,
                }
            )

    student.diagnostic_completed = True
    student.current_level = target_level
    student.xp += 30 + correct_q * 10
    student.last_active_at = now
    return updated
