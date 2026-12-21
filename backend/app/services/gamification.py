"""
Light game layer on top of the learning record: ranks from XP, a day streak, a daily
challenge case and achievements.

Everything here is derived from rows that already exist (students.xp, attempts, cases),
so no schema change is needed and the numbers can always be recomputed.  None of it
touches chemistry: correctness still comes only from the RDKit validator.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from ..models import Attempt, Case, Student
from ..retired_cases import RETIRED_CODES
from .provenance import redact_source_ids

# Students are in China: days roll over at Beijing midnight, not UTC midnight.
LOCAL_TZ = timezone(timedelta(hours=8))

# XP for one submission.  A case pays its main reward once, so repeating a solved case or
# spamming wrong answers cannot climb the ranks.
XP_FIRST_SOLVE = 45
XP_NO_HINT_BONUS = 15
XP_DAILY_BONUS = 30
XP_REPEAT_SOLVE = 5
XP_WRONG = 10

RANKS: list[tuple[int, str]] = [
    (0, "氢原子学徒"),
    (200, "位移侦察员"),
    (600, "裂分解码者"),
    (1200, "偶合常数猎手"),
    (2500, "谱图侦探"),
    (5000, "氢语大师"),
]


def local_day(ts: datetime | None) -> date:
    if ts is None:
        return datetime.now(LOCAL_TZ).date()
    if ts.tzinfo is None:  # stored naive UTC (SQLite)
        ts = ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(LOCAL_TZ).date()


def rank_info(xp: int) -> dict:
    idx = max(i for i, (lo, _) in enumerate(RANKS) if xp >= lo)
    lo, title = RANKS[idx]
    if idx + 1 < len(RANKS):
        hi, next_title = RANKS[idx + 1]
        progress = (xp - lo) / (hi - lo)
    else:
        hi, next_title, progress = None, None, 1.0
    return {
        "tier": idx + 1,
        "title": title,
        "xp": xp,
        "tier_min_xp": lo,
        "next_title": next_title,
        "next_xp": hi,
        "progress": round(progress, 3),
    }


def _runs(days: set[date]) -> tuple[int, int]:
    """(longest run of consecutive days, run ending on the latest day)."""
    if not days:
        return 0, 0
    ordered = sorted(days)
    best = cur = 1
    for prev, d in zip(ordered, ordered[1:]):
        cur = cur + 1 if d - prev == timedelta(days=1) else 1
        best = max(best, cur)
    return best, cur


def current_streak(days: set[date], today: date) -> int:
    """Consecutive active days ending today, or yesterday (today not played yet)."""
    if not days or max(days) < today - timedelta(days=1):
        return 0
    return _runs(days)[1]


def daily_case(db: Session, day: date) -> Case | None:
    """Same case for everyone on a given day; rotates through the active non-diagnostic cases."""
    cases = (
        db.query(Case)
        .filter(Case.is_diagnostic == False, Case.code.notin_(RETIRED_CODES))  # noqa: E712
        .order_by(Case.code.asc())
        .all()
    )
    cases = [c for c in cases if c.spectrum is not None]
    if not cases:
        return None
    idx = int(hashlib.sha256(f"chemreverse-daily-{day.isoformat()}".encode()).hexdigest(), 16)
    return cases[idx % len(cases)]


@dataclass(frozen=True)
class Achievement:
    code: str
    icon: str
    name: str
    description: str
    target: int = 1


ACHIEVEMENTS: list[Achievement] = [
    Achievement("first_solve", "🧪", "初见氢谱", "第一次解出一张谱图"),
    Achievement("no_hint", "🕵️", "独立侦探", "不看任何提示解出一题"),
    Achievement("sketcher", "✍️", "手绘大师", "不选候选卡片、手绘结构解出一题"),
    Achievement("persistent", "💪", "百折不挠", "在同一题答错两次以上后最终解出"),
    Achievement("daily", "📅", "每日一谱", "当天解出每日挑战题"),
    Achievement("experimental_5", "🔬", "真实世界", "解出 5 张真实实验谱", 5),
    Achievement("solved_10", "🎯", "十题达人", "累计解出 10 道不同的题", 10),
    Achievement("solved_50", "🏆", "半百谱图", "累计解出 50 道不同的题", 50),
    Achievement("all_levels", "🧗", "全难度通关", "Level 1–5 每个难度都至少解出一题", 5),
    Achievement("streak_3", "🔥", "三日不辍", "连续 3 天解谱", 3),
    Achievement("streak_7", "🌋", "一周坚持", "连续 7 天解谱", 7),
]


def _progress(db: Session, student_id: int) -> dict[str, int]:
    attempts = (
        db.query(Attempt)
        .filter(Attempt.student_id == student_id)
        .order_by(Attempt.created_at.asc(), Attempt.id.asc())
        .all()
    )
    cases = {c.id: c for c in db.query(Case).filter(Case.id.in_({a.case_id for a in attempts})).all()}
    solved: set[int] = set()
    wrong_before: dict[int, int] = {}
    p = {a.code: 0 for a in ACHIEVEMENTS}
    days: set[date] = set()
    daily_cache: dict[date, int | None] = {}
    for a in attempts:
        day = local_day(a.created_at)
        days.add(day)
        if not a.is_correct:
            wrong_before[a.case_id] = wrong_before.get(a.case_id, 0) + 1
            continue
        solved.add(a.case_id)
        if a.hints_used == 0:
            p["no_hint"] = 1
        if not a.submitted_option_id:
            p["sketcher"] = 1
        if wrong_before.get(a.case_id, 0) >= 2:
            p["persistent"] = 1
        if day not in daily_cache:
            dc = daily_case(db, day)
            daily_cache[day] = dc.id if dc else None
        if daily_cache[day] == a.case_id:
            p["daily"] = 1
    solved_cases = [cases[i] for i in solved if i in cases]
    p["first_solve"] = min(1, len(solved_cases))
    p["solved_10"] = len(solved_cases)
    p["solved_50"] = len(solved_cases)
    p["experimental_5"] = sum(
        1 for c in solved_cases if c.spectrum and c.spectrum.data_source_type == "experimental_nmrexp"
    )
    p["all_levels"] = len({c.difficulty for c in solved_cases} & {1, 2, 3, 4, 5})
    longest = _runs(days)[0]
    p["streak_3"] = longest
    p["streak_7"] = longest
    return p


def achievements(db: Session, student_id: int) -> list[dict]:
    p = _progress(db, student_id)
    return [
        {
            "code": a.code,
            "icon": a.icon,
            "name": a.name,
            "description": a.description,
            "progress": min(p[a.code], a.target),
            "target": a.target,
            "unlocked": p[a.code] >= a.target,
        }
        for a in ACHIEVEMENTS
    ]


def unlocked_codes(db: Session, student_id: int) -> set[str]:
    return {a["code"] for a in achievements(db, student_id) if a["unlocked"]}


def activity_days(db: Session, student_id: int) -> set[date]:
    rows = db.query(Attempt.created_at).filter(Attempt.student_id == student_id).all()
    return {local_day(ts) for (ts,) in rows}


def daily_challenge(db: Session, student_id: int) -> dict | None:
    today = local_day(None)
    case = daily_case(db, today)
    if case is None:
        return None
    solved_today = any(
        local_day(a.created_at) == today
        for a in db.query(Attempt)
        .filter(Attempt.student_id == student_id, Attempt.case_id == case.id, Attempt.is_correct == True)  # noqa: E712
        .all()
    )
    return {
        "date": today.isoformat(),
        "case_id": case.id,
        "case_code": case.code,
        "title": redact_source_ids(case.title),
        "difficulty": case.difficulty,
        "bonus_xp": XP_DAILY_BONUS,
        "solved_today": solved_today,
    }


def summary(db: Session, student: Student) -> dict:
    return {
        "rank": rank_info(student.xp),
        "streak_days": current_streak(activity_days(db, student.id), local_day(None)),
        "achievements": achievements(db, student.id),
        "daily_challenge": daily_challenge(db, student.id),
    }


def submission_xp(
    db: Session, student_id: int, case: Case, attempt_id: int, is_correct: bool, hints_used: int
) -> dict:
    """XP for the attempt just flushed (attempt_id), judged against the student's earlier attempts."""
    if not is_correct:
        return {"xp": XP_WRONG, "first_solve": False, "no_hint_bonus": 0, "daily_bonus": 0}
    solved_before = (
        db.query(Attempt)
        .filter(
            Attempt.student_id == student_id,
            Attempt.case_id == case.id,
            Attempt.is_correct == True,  # noqa: E712
            Attempt.id != attempt_id,
        )
        .count()
        > 0
    )
    if solved_before:
        return {"xp": XP_REPEAT_SOLVE, "first_solve": False, "no_hint_bonus": 0, "daily_bonus": 0}
    dc = daily_case(db, local_day(None))
    no_hint = XP_NO_HINT_BONUS if hints_used == 0 else 0
    daily = XP_DAILY_BONUS if dc is not None and dc.id == case.id else 0
    return {"xp": XP_FIRST_SOLVE + no_hint + daily, "first_solve": True, "no_hint_bonus": no_hint, "daily_bonus": daily}
