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
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ..models import Attempt, Case, KnowledgePoint, MasteryRecord, Spectrum, Student, TutorConversation
from ..retired_cases import RETIRED_CODES
from .provenance import public_case_texts
from .reading_checks import reading_case_codes, reading_check
from .stereo_grading import ALKENE_PAIRS, STEREO_KP, assessed_topics, pending_stereo


PREREQ_THRESHOLD = 0.50
# How many recent attempts are remembered for anti-repetition
RECENT_WINDOW = 8
# How many of the most recent attempts make the same knowledge point "fatigued"
KP_FATIGUE_WINDOW = 4
# These skills have no separate graded peak note, fragment choice or structure check.
READING_ONLY = {"chemical_equivalence", "coupling_constant", "exchangeable_protons", "aromatic_substitution"}


def graded_action(topic: str, topics: list[str], detail: Case | None) -> str | None:
    """A concrete alternative to a reading check, following diagnose_attempt's scoring rules."""
    if topic not in topics:
        return None
    if topic == "integration":
        return "在逐峰笔记中填写积分氢数，再提交结构。"
    if topic == "multiplicity":
        return "在逐峰笔记中填写能明确辨认的裂分类型，再提交结构。"
    if topic == "full_structure_elucidation":
        return "请手绘结构或输入 SMILES，选择候选卡不能检验完整结构推断。"
    # On dual-tagged cases hand-drawn structures assess full elucidation instead.
    if topic == "integrated_analysis" and "full_structure_elucidation" not in topics:
        return "请先核对分子式，再手绘结构或输入 SMILES。"
    if not detail or not detail.spectrum or not detail.spectrum.signals:
        return None
    if topic == STEREO_KP and detail.code in ALKENE_PAIRS and not pending_stereo(detail):
        return "结合两个烯氢的偶合常数判断 E/Z，手绘结构或输入 SMILES 时标明构型。"
    if topic == "fragment_recognition" and detail.expected_fragments and not detail.code.startswith("ADV-"):
        return "在辅助解谱工具箱中选出结构片段，再提交结构。"
    if detail.spectrum.data_source_type == "simulated_pedagogical":
        if topic == "chemical_shift":
            return "在逐峰笔记中选择化学位移环境，再提交结构。"
        if topic == "spin_coupling" and any(s.coupled_to for s in detail.spectrum.signals):
            return "在逐峰笔记中选择自旋偶合对象，再提交结构。"
    return None


def _stable_jitter(*parts: object) -> float:
    """Deterministic tie-breaker in [0, 1) that changes as the student's history grows."""
    import hashlib

    h = hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()
    return int(h[:8], 16) / 0xFFFFFFFF


def _knowledge_profile(db: Session, student_id: int) -> tuple[list[KnowledgePoint], dict[str, MasteryRecord]]:
    rows = (
        db.query(KnowledgePoint, MasteryRecord)
        .outerjoin(KnowledgePoint.mastery_records.and_(MasteryRecord.student_id == student_id))
        .order_by(KnowledgePoint.order_index.asc())
        .all()
    )
    return [kp for kp, _ in rows], {kp.code: rec for kp, rec in rows if rec is not None}


def get_mastery_map(db: Session, student_id: int) -> dict[str, MasteryRecord]:
    return _knowledge_profile(db, student_id)[1]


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
    *,
    transfer_kp_code: Optional[str] = None,
) -> Optional[dict]:
    now = datetime.now(timezone.utc)
    all_kps, mastery_map = _knowledge_profile(db, student_id)
    kp_by_code = {kp.code: kp for kp in all_kps}
    walkthroughs = select(TutorConversation.case_id).where(
        TutorConversation.student_id == student_id, TutorConversation.case_id.isnot(None),
        TutorConversation.role == "tutor", TutorConversation.message_type == "hint", TutorConversation.hint_level == 4,
    )
    all_cases = (
        db.query(Case.id, Case.code, Case.difficulty, Case.knowledge_point_codes,
                 Case.id.in_(walkthroughs).label("walkthrough"))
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
    last_case = None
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
    # Only fetch spectra for authored checks and the small sets needing evidence validation.
    transfer = kp_by_code.get(transfer_kp_code) if reason_mode != "user_selected" else None
    codes = reading_case_codes(target_kp.code) if target_kp else set()
    if transfer:
        codes.update(reading_case_codes(transfer.code))
    fresh = [
        c for c in candidates if c.id not in attempt_counts
        and not c.walkthrough and c.id != exclude_case_id
        and (lo is None or lo <= c.difficulty <= hi)
    ]
    named = reason_mode in {"user_selected", "spaced_review"}
    if named and target_kp.code == STEREO_KP:
        codes.update(ALKENE_PAIRS)
    if named and target_kp.code in {"spin_coupling", "chemical_shift", "fragment_recognition"}:
        codes.update(c.code for c in fresh if target_kp.code in topics[c.id] and not c.code.startswith("ADV-"))
    shortlist = [c.id for c in fresh if c.code in codes]
    details = {}
    if shortlist:
        reviewed = db.query(Case).options(joinedload(Case.spectrum).joinedload(Spectrum.signals)).filter(
            Case.id.in_(shortlist),
        ).all()
        details = {c.id: c for c in reviewed}
    practice = {c.id: check for c in details.values() if (check := reading_check(c))}
    if transfer:
        current = last_case or next((c for c in all_cases if c.id == exclude_case_id), None)
        level = current.difficulty if current else student_level
        nearby = [
            c for c in fresh if c.id in practice and practice[c.id].knowledge_point_code == transfer.code
            and (lo is not None or abs(c.difficulty - level) <= 1)
        ]
        if nearby:
            target_kp, reason_mode = transfer, "transfer"
            gap = min(abs(c.difficulty - level) for c in nearby)
            candidates = [c for c in nearby if abs(c.difficulty - level) == gap]
    fallback_reason = None
    actions = {}
    if target_kp and reason_mode != "transfer" and (named or target_kp.code in READING_ONLY):
        matching = [
            c for c in fresh if c.id in practice and practice[c.id].knowledge_point_code == target_kp.code
            and (named or lo is not None or abs(c.difficulty - desired_difficulty) <= 1)
        ]
        if not matching and target_kp.code not in READING_ONLY:
            for c in fresh:
                action = graded_action(target_kp.code, topics[c.id], details.get(c.id))
                if action:
                    matching.append(c)
                    actions[c.id] = action
        if matching:
            candidates = matching
        else:
            fallback_reason = f"当前难度暂无可独立检验【{target_kp.name_zh}】的新题，先做一道综合练习。"
            target_kp = None
            if named and fresh:
                candidates = fresh
    for c in candidates:

        s = 0.0
        if c.walkthrough:
            s -= 4.0
        if target_kp and target_kp.code in topics[c.id]:
            s += 40.0
            if c.id in practice and practice[c.id].knowledge_point_code == target_kp.code:
                s += 3.0  # Prefer a direct observation over a topic tag when otherwise tied.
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
        "spaced_review": f"【{kp_name}】已到复习时间，试着回忆判断这类信号的步骤。",
        "progression": f"前置知识点已达标，下一步建议攻克【{kp_name}】（当前 {mastery_pct}%），循序渐进提升至 Level {best_case.difficulty}。",
        "user_selected": f"你选择了【{kp_name}】，建议结合这张谱图复习相关概念。",
        "mastery_challenge": f"基础与进阶知识点均已掌握良好，推荐高阶综合解析案例检验完整结构推断能力。",
    }

    if reason_mode == "transfer":
        label = practice[best_case.id].signal_label
        reason_map["transfer"] = f"换一张谱练习【{kp_name}】。先定位 {label}，独立回答这组峰的读谱小题，再提交结构。"
    elif best_case.id in actions:
        reason_map[reason_mode] += actions[best_case.id]
    elif reason_mode in {"user_selected", "spaced_review"}:
        check = practice[best_case.id]
        reason_map[reason_mode] += f"先定位 {check.signal_label}，独立回答对应的读谱小题。"
    selected = db.get(Case, best_case.id, options=[joinedload(Case.spectrum)])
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
        "reason": fallback_reason or reason_map.get(reason_mode, "根据你的当前知识画像智能推荐。"),
    }
