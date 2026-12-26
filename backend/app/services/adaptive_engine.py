"""
Adaptive Question Engine for ChemReverse.
Selects the next ¹H NMR case based on:
1. Knowledge point prerequisites (never jumps to Level 5 before Level 1-2 basics)
2. Weak / recurring-error knowledge points first
3. Spaced repetition review when proficient KPs come due
4. Verification on unseen cases after a student improves
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session, joinedload

from ..models import Attempt, Case, KnowledgePoint, MasteryRecord, Student
from ..retired_cases import RETIRED_CODES
from .provenance import public_case_texts
from .stereo_grading import assessed_topics


PREREQ_THRESHOLD = 0.50
# How many recent attempts are remembered for anti-repetition
RECENT_WINDOW = 8
# How many of the most recent attempts make the same knowledge point "fatigued"
KP_FATIGUE_WINDOW = 4


def _stable_jitter(*parts: object) -> float:
    """Deterministic tie-breaker in [0, 1) that changes as the student's history grows."""
    import hashlib

    h = hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()
    return int(h[:8], 16) / 0xFFFFFFFF


def get_mastery_map(db: Session, student_id: int) -> dict[str, MasteryRecord]:
    rows = (
        db.query(MasteryRecord, KnowledgePoint)
        .join(KnowledgePoint, MasteryRecord.knowledge_point_id == KnowledgePoint.id)
        .filter(MasteryRecord.student_id == student_id)
        .all()
    )
    return {kp.code: rec for rec, kp in rows}


def check_prerequisites_met(kp: KnowledgePoint, mastery_map: dict[str, MasteryRecord]) -> bool:
    for pre_code in kp.prerequisites or []:
        rec = mastery_map.get(pre_code)
        if not rec or rec.mastery_score < PREREQ_THRESHOLD:
            return False
    return True


def recommend_next_case(
    db: Session,
    student_id: int,
    exclude_case_id: Optional[int] = None,
    focus_kp_code: Optional[str] = None,
) -> Optional[dict]:
    now = datetime.now(timezone.utc)
    all_kps = db.query(KnowledgePoint).order_by(KnowledgePoint.order_index.asc()).all()
    kp_by_code = {kp.code: kp for kp in all_kps}
    mastery_map = get_mastery_map(db, student_id)
    all_cases = (
        db.query(Case.id, Case.code, Case.difficulty, Case.knowledge_point_codes)
        .filter(Case.code.notin_(RETIRED_CODES))
        .order_by(Case.difficulty.asc(), Case.id.asc())
        .all()
    )
    if not all_cases:
        return None
    topics = {c.id: assessed_topics(c) for c in all_cases}

    attempts = (
        db.query(Attempt.case_id, Attempt.is_correct)
        .filter(Attempt.student_id == student_id)
        .order_by(Attempt.created_at.desc(), Attempt.id.desc())
        .all()
    )
    solved_case_ids = {a.case_id for a in attempts if a.is_correct}
    attempt_counts: dict[int, int] = {}
    for a in attempts:
        attempt_counts[a.case_id] = attempt_counts.get(a.case_id, 0) + 1
    # rank 0 = most recent; only the first occurrence of each case counts
    recency_rank: dict[int, int] = {}
    for a in attempts[:RECENT_WINDOW]:
        recency_rank.setdefault(a.case_id, len(recency_rank))
    last_attempt = attempts[0] if attempts else None

    # 1. Determine target knowledge point
    target_kp: Optional[KnowledgePoint] = None
    reason_mode = "weak_spot"

    if focus_kp_code and focus_kp_code in kp_by_code:
        target_kp = kp_by_code[focus_kp_code]
        reason_mode = "user_selected"
    else:
        # Check due spaced-repetition reviews first (only if mastered/proficient and due)
        due_reviews = []
        for kp in all_kps:
            rec = mastery_map.get(kp.code)
            if (
                rec
                and rec.status in ("proficient", "mastered")
                and rec.next_review_at is not None
            ):
                next_rev = rec.next_review_at
                if next_rev.tzinfo is None:
                    next_rev = next_rev.replace(tzinfo=timezone.utc)
                if next_rev <= now:
                    due_reviews.append((kp, rec))

        if due_reviews:
            target_kp = due_reviews[0][0]
            reason_mode = "spaced_review"
        else:
            # Find unlocked KPs sorted by weakness & error streak
            recent_kp_hits: dict[str, int] = {}
            if attempts:
                recent_ids = [a.case_id for a in attempts[:KP_FATIGUE_WINDOW]]
                for c in all_cases:
                    if c.id in recent_ids:
                        for code in topics[c.id]:
                            recent_kp_hits[code] = recent_kp_hits.get(code, 0) + recent_ids.count(c.id)
            unlocked_candidates = []
            for kp in all_kps:
                rec = mastery_map.get(kp.code)
                score = rec.mastery_score if rec else 0.35
                streak = rec.recent_error_streak if rec else 0
                if check_prerequisites_met(kp, mastery_map) and score < 0.85:
                    # Lower priority_val = more urgent
                    # Mild fatigue term rotates between weak KPs instead of drilling one forever
                    fatigue = recent_kp_hits.get(kp.code, 0) * 0.05
                    priority_val = score - (min(streak, 3) * 0.12) + (kp.level * 0.04) + fatigue
                    unlocked_candidates.append((priority_val, kp, rec))

            if unlocked_candidates:
                unlocked_candidates.sort(key=lambda x: x[0])
                target_kp = unlocked_candidates[0][1]
                rec = unlocked_candidates[0][2]
                if rec and (rec.status == "weak" or rec.recent_error_streak > 0):
                    reason_mode = "weak_spot"
                else:
                    reason_mode = "progression"
            else:
                # All mastered -> pick highest level challenge or review
                target_kp = all_kps[-1] if all_kps else None
                reason_mode = "mastery_challenge"

    student = db.get(Student, student_id)
    student_level = student.current_level if student else 1

    # 2. Score each candidate case for target_kp
    best_case = None
    best_score = -1e9

    desired_difficulty = (
        max(target_kp.level, student_level - 1) if target_kp else student_level
    )

    # Smooth difficulty transitions: move at most one level away from the last case,
    # never step up right after a wrong answer, and step down after two misses in a row.
    lo: Optional[int] = None
    hi: Optional[int] = None
    if last_attempt is not None:
        last_case = next((c for c in all_cases if c.id == last_attempt.case_id), None)
        if last_case is not None:
            wrong_streak = 0
            for a in attempts:
                if a.is_correct:
                    break
                wrong_streak += 1
            d = last_case.difficulty
            if last_attempt.is_correct:
                lo, hi = d - 1, d + 1
            elif wrong_streak >= 2:
                # Two misses in a row: step down one level to rebuild confidence
                lo, hi = max(1, d - 2), max(1, d - 1)
            else:
                lo, hi = d - 1, d
            # Floor relief: if every case inside the window was among the last 4 attempts
            # (the L1 bank only has two cases), widen the window by one level instead of
            # ping-ponging between the same items.
            fresh_in_window = [
                c for c in all_cases
                if lo <= c.difficulty <= hi
                and recency_rank.get(c.id, 99) >= 4
                and c.id != exclude_case_id
            ]
            if not fresh_in_window:
                hi += 1
            desired_difficulty = min(max(desired_difficulty, lo), hi)

    n_attempts = len(attempts)
    candidates = [c for c in all_cases if c.id != exclude_case_id] or all_cases
    if target_kp and reason_mode in {"user_selected", "spaced_review"}:
        # A named drill or due review must be able to update that mastery record.
        candidates = [c for c in candidates if target_kp.code in topics[c.id]] or candidates
    for c in candidates:

        s = 0.0
        if target_kp and target_kp.code in topics[c.id]:
            s += 40.0
        # Prefer never-seen cases (genuine transfer), then unsolved retries, then solved ones
        tries = attempt_counts.get(c.id, 0)
        if tries == 0:
            s += 30.0
        elif c.id not in solved_case_ids:
            s += max(0.0, 12.0 - 6.0 * tries)
        else:
            s -= 12.0
        # Anti-repetition: the more recent the attempt, the larger the penalty
        if c.id in recency_rank:
            s -= 70.0 - 6.0 * recency_rank[c.id]
        # Align difficulty with both target KP level and student's calibrated ability tier
        diff_gap = abs(c.difficulty - desired_difficulty)
        s -= diff_gap * 10.0
        if lo is not None and hi is not None:
            # Each level outside the allowed window costs more than a KP match gains;
            # going harder than allowed is penalised most (no step-up after a miss).
            s -= 40.0 * max(lo - c.difficulty, 0) + 60.0 * max(c.difficulty - hi, 0)
        # Strongly discourage pushing L1-L2 introductory cases to L4-L5 students unless targeting an L1-L2 weak KP
        # (suspended while the student is missing questions, so step-down can happen)
        struggling = last_attempt is not None and not last_attempt.is_correct
        if (
            not struggling
            and student_level >= 4
            and c.difficulty <= 2
            and (not target_kp or target_kp.level >= 3)
        ):
            s -= 35.0
        # Bonus if all KPs in the case have their prerequisites met
        prereq_ok = all(
            check_prerequisites_met(kp_by_code[code], mastery_map)
            for code in topics[c.id]
            if code in kp_by_code
        )
        if prereq_ok:
            s += 10.0
        # Deterministic tie-break that rotates among equally good cases
        s += _stable_jitter(student_id, n_attempts, c.id) * 3.0

        if s > best_score:
            best_score = s
            best_case = c

    if not best_case:
        best_case = all_cases[0]

    rec = mastery_map.get(target_kp.code) if target_kp else None
    mastery_pct = int(round((rec.mastery_score if rec else 0.35) * 100))
    if target_kp is None:
        reason_mode = "general"

    kp_name = target_kp.name_zh if target_kp else ""
    reason_map = {
        "weak_spot": f"检测到你在【{kp_name}】目前掌握度为 {mastery_pct}%，存在薄弱环节或近期错误。系统为你优先安排难度 Level {best_case.difficulty} 的针对性训练以巩固核心概念。",
        "spaced_review": f"【{kp_name}】已到达间隔复习节点，推荐通过本案例检验长期记忆与迁移能力。",
        "progression": f"前置知识点已达标，下一步建议攻克【{kp_name}】（当前 {mastery_pct}%），循序渐进提升至 Level {best_case.difficulty}。",
        "user_selected": f"已按你的选择锁定知识点【{kp_name}】，推荐最具针对性的训练案例。",
        "mastery_challenge": f"基础与进阶知识点均已掌握良好，推荐高阶综合解析案例检验完整结构推断能力。",
    }

    # Load full public-text inputs for the selected case only, not the entire bank.
    selected = db.query(Case).options(joinedload(Case.spectrum)).filter(Case.id == best_case.id).one()
    texts = public_case_texts(selected, revealed=selected.id in solved_case_ids)
    return {
        "case_id": selected.id,
        "case_code": selected.code,
        "title": texts["title"],
        "subtitle": texts["subtitle"],
        "difficulty": best_case.difficulty,
        "formula": selected.formula,
        "target_knowledge_point": {
            "code": target_kp.code,
            "name_zh": target_kp.name_zh,
            "name_en": target_kp.name_en,
            "mastery_score": rec.mastery_score if rec else 0.35,
        }
        if target_kp
        else None,
        "reason_mode": reason_mode,
        "reason": reason_map.get(reason_mode, "根据你的当前知识画像智能推荐。"),
    }
