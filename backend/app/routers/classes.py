"""Classes and the teacher overview.

A teacher creates a class and receives two codes: the join code (give it to students)
and the teacher key (keep it; it opens this overview).  The overview only covers
students who joined with the code, and only aggregates: no free-text reasoning and no
tutor conversations are shown.

With the teacher key the teacher can also (2026-12-18): stop or reopen joining, replace
the teacher key, and issue a new recovery code to a member whose profile is protected
(the student lost theirs).  The last one hands the profile to whoever holds the teacher
key, which is the trust a student gives by joining the class; removed members are out
of reach.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session, load_only

from ..database import get_db
from ..models import (
    Attempt,
    Case,
    Classroom,
    ClassroomMember,
    ErrorRecord,
    KnowledgePoint,
    MasteryRecord,
    Student,
    StudentCredential,
)
from ..retired_cases import RETIRED_CODES
from ..services import gamification, ratelimit
from ..services.access import (
    classroom_for_key,
    hash_secret,
    new_join_code,
    new_student_token,
    new_teacher_key,
    teacher_key_header,
)
from ..services.provenance import practice_title

router = APIRouter(prefix="/classes", tags=["classes"])

ACTIVITY_DAYS = 14


class ClassCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=60)


class TeacherLoginRequest(BaseModel):
    teacher_key: str = Field(..., min_length=8, max_length=64)


class ClassUpdateRequest(BaseModel):
    joining_open: bool


def _room_out(room: Classroom, db: Session, members: int | None = None) -> dict:
    if members is None:
        members = db.query(ClassroomMember).filter(ClassroomMember.classroom_id == room.id).count()
    return {
        "id": room.id,
        "name": room.name,
        "join_code": room.join_code,
        "created_at": room.created_at,
        "joining_open": bool(room.joining_open),
        "member_count": members,
    }


def _room_for_teacher(db: Session, classroom_id: int, teacher_key: Optional[str]) -> Classroom:
    room = classroom_for_key(db, teacher_key)
    if room is None or room.id != classroom_id:
        raise HTTPException(status_code=403, detail="教师密钥不正确")
    return room


@router.post("")
def create_class(req: ClassCreateRequest, db: Session = Depends(get_db)):
    name = req.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="请输入班级名称")
    key = new_teacher_key()
    room = Classroom(name=name, join_code=new_join_code(db), teacher_key_hash=hash_secret(key))
    db.add(room)
    db.commit()
    db.refresh(room)
    out = _room_out(room, db)
    out["teacher_key"] = key  # shown once; only the hash is stored
    return out


@router.post("/teacher-login")
def teacher_login(req: TeacherLoginRequest, request: Request, db: Session = Depends(get_db)):
    ratelimit.check(request, "teacher_key")
    room = classroom_for_key(db, req.teacher_key)
    if room is None:
        ratelimit.record_failure(request, "teacher_key")
        raise HTTPException(status_code=404, detail="教师密钥无效")
    return _room_out(room, db)


@router.patch("/{classroom_id}")
def update_class(
    classroom_id: int,
    req: ClassUpdateRequest,
    db: Session = Depends(get_db),
    teacher_key: Optional[str] = Depends(teacher_key_header),
):
    room = _room_for_teacher(db, classroom_id, teacher_key)
    room.joining_open = req.joining_open
    db.commit()
    db.refresh(room)
    return _room_out(room, db)


@router.post("/{classroom_id}/rotate-key")
def rotate_teacher_key(
    classroom_id: int,
    db: Session = Depends(get_db),
    teacher_key: Optional[str] = Depends(teacher_key_header),
):
    """Replace the teacher key; the old one stops working at once."""
    room = _room_for_teacher(db, classroom_id, teacher_key)
    key = new_teacher_key()
    room.teacher_key_hash = hash_secret(key)
    db.commit()
    out = _room_out(room, db)
    out["teacher_key"] = key
    return out


@router.post("/{classroom_id}/members/{student_id}/reset-code")
def reset_member_code(
    classroom_id: int,
    student_id: int,
    db: Session = Depends(get_db),
    teacher_key: Optional[str] = Depends(teacher_key_header),
):
    """Issue a new recovery code to a member who lost theirs; the old code stops working."""
    _room_for_teacher(db, classroom_id, teacher_key)
    member = (
        db.query(ClassroomMember)
        .filter(ClassroomMember.classroom_id == classroom_id, ClassroomMember.student_id == student_id)
        .first()
    )
    if member is None:
        raise HTTPException(status_code=404, detail="该学生不在这个班级")
    cred = db.query(StudentCredential).filter(StudentCredential.student_id == student_id).first()
    if cred is None:
        raise HTTPException(status_code=400, detail="该学生的档案没有加密，不需要恢复码")
    token = new_student_token()
    cred.token_hash = hash_secret(token)
    db.commit()
    return {"student_id": student_id, "access_token": token}


@router.delete("/{classroom_id}/members/{student_id}")
def remove_member(
    classroom_id: int,
    student_id: int,
    db: Session = Depends(get_db),
    teacher_key: Optional[str] = Depends(teacher_key_header),
):
    _room_for_teacher(db, classroom_id, teacher_key)
    db.query(ClassroomMember).filter(
        ClassroomMember.classroom_id == classroom_id, ClassroomMember.student_id == student_id
    ).delete()
    db.commit()
    return {"status": "removed"}


@router.get("/{classroom_id}/overview")
def class_overview(
    classroom_id: int,
    db: Session = Depends(get_db),
    teacher_key: Optional[str] = Depends(teacher_key_header),
):
    room = _room_for_teacher(db, classroom_id, teacher_key)
    rows = (
        db.query(ClassroomMember, Student)
        .join(Student, Student.id == ClassroomMember.student_id)
        .filter(ClassroomMember.classroom_id == room.id)
        .order_by(ClassroomMember.joined_at.asc())
        .all()
    )
    member_ids = db.query(ClassroomMember.student_id).filter(ClassroomMember.classroom_id == room.id)
    kps = db.query(KnowledgePoint).order_by(KnowledgePoint.order_index.asc()).all()
    kp_by_id = {kp.id: kp for kp in kps}

    # The class summary needs no private structure, reasoning or analysis payloads.
    attempts = (
        db.query(Attempt)
        .options(load_only(Attempt.student_id, Attempt.case_id, Attempt.is_correct, Attempt.hints_used, Attempt.created_at))
        .filter(Attempt.student_id.in_(member_ids))
        .all()
    ) if rows else []
    mastery = (
        db.query(MasteryRecord)
        .options(load_only(MasteryRecord.student_id, MasteryRecord.knowledge_point_id,
                           MasteryRecord.status, MasteryRecord.mastery_score))
        .filter(MasteryRecord.student_id.in_(member_ids))
        .all()
    ) if rows else []
    errors = (
        db.query(ErrorRecord.knowledge_point_code, ErrorRecord.severity, func.count(ErrorRecord.id))
        .filter(ErrorRecord.student_id.in_(member_ids))
        .group_by(ErrorRecord.knowledge_point_code, ErrorRecord.severity)
        .all()
    ) if rows else []
    protected_ids = (
        {sid for (sid,) in db.query(StudentCredential.student_id).filter(StudentCredential.student_id.in_(member_ids))}
        if rows else set()
    )

    by_student: dict[int, list[Attempt]] = defaultdict(list)
    for a in attempts:
        by_student[a.student_id].append(a)
    mastery_by_student: dict[int, list[MasteryRecord]] = defaultdict(list)
    for m in mastery:
        mastery_by_student[m.student_id].append(m)

    today = gamification.local_day(None)
    students_out = []
    for member, s in rows:
        atts = by_student.get(s.id, [])
        solved = {a.case_id for a in atts if a.is_correct}
        recs = mastery_by_student.get(s.id, [])
        assessed = [m for m in recs if m.status != "unassessed"]
        weakest = sorted(assessed, key=lambda m: m.mastery_score)[:3]
        days = {gamification.local_day(a.created_at) for a in atts}
        last = max((a.created_at for a in atts), default=None)
        students_out.append(
            {
                "id": s.id,
                "display_name": s.display_name,
                "joined_at": member.joined_at,
                "diagnostic_completed": s.diagnostic_completed,
                "protected": s.id in protected_ids,
                "xp": s.xp,
                "rank_title": gamification.rank_info(s.xp)["title"],
                "streak_days": gamification.current_streak(days, today),
                "attempts": len(atts),
                "solved_cases": len(solved),
                "accuracy": round(sum(1 for a in atts if a.is_correct) / len(atts), 3) if atts else None,
                "hint_rate": round(sum(1 for a in atts if a.hints_used > 0) / len(atts), 3) if atts else None,
                "avg_mastery": round(sum(m.mastery_score for m in recs) / len(recs), 3) if recs else None,
                "weakest": [
                    {"code": kp_by_id[m.knowledge_point_id].code, "name_zh": kp_by_id[m.knowledge_point_id].name_zh,
                     "score": round(m.mastery_score, 3)}
                    for m in weakest
                    if m.knowledge_point_id in kp_by_id
                ],
                "last_attempt_at": last,
            }
        )

    # Knowledge points across the class
    err_by_kp = Counter()
    recurring_by_kp = Counter()
    for code, severity, count in errors:
        err_by_kp[code] += count
        if severity == "recurring_gap":
            recurring_by_kp[code] += count
    kp_out = []
    for kp in kps:
        recs = [m for m in mastery if m.knowledge_point_id == kp.id]
        assessed = [m for m in recs if m.status != "unassessed"]
        kp_out.append(
            {
                "code": kp.code,
                "name_zh": kp.name_zh,
                "level": kp.level,
                "avg_mastery": round(sum(m.mastery_score for m in assessed) / len(assessed), 3) if assessed else None,
                "assessed_students": len(assessed),
                "weak_students": sum(1 for m in assessed if m.status == "weak"),
                "errors": err_by_kp.get(kp.code, 0),
                "recurring_errors": recurring_by_kp.get(kp.code, 0),
            }
        )

    # Cases the class struggles with: most wrong attempts first
    case_stats: dict[int, dict] = {}
    for a in attempts:
        st = case_stats.setdefault(a.case_id, {"attempts": 0, "wrong": 0, "solvers": set(), "tried": set()})
        st["attempts"] += 1
        st["tried"].add(a.student_id)
        if a.is_correct:
            st["solvers"].add(a.student_id)
        else:
            st["wrong"] += 1
    case_map = {
        c.id: c for c in db.query(Case.id, Case.code, Case.title, Case.difficulty)
        .filter(Case.id.in_(list(case_stats)), Case.code.notin_(RETIRED_CODES))
    } if case_stats else {}
    hard = sorted(
        (cid for cid in case_stats if case_stats[cid]["wrong"] > 0 and cid in case_map),
        key=lambda cid: (-case_stats[cid]["wrong"], case_map[cid].code),
    )[:8]
    hard_out = [
        {
            "case_id": cid,
            "code": case_map[cid].code,
            "title": practice_title(case_map[cid].code, case_map[cid].title),
            "difficulty": case_map[cid].difficulty,
            "attempts": case_stats[cid]["attempts"],
            "wrong": case_stats[cid]["wrong"],
            "students_tried": len(case_stats[cid]["tried"]),
            "students_solved": len(case_stats[cid]["solvers"]),
        }
        for cid in hard
    ]

    # Attempts per day (Beijing time), last two weeks
    per_day = Counter(gamification.local_day(a.created_at) for a in attempts)
    activity = [
        {"date": (today - timedelta(days=i)).isoformat(), "attempts": per_day.get(today - timedelta(days=i), 0)}
        for i in range(ACTIVITY_DAYS - 1, -1, -1)
    ]

    return {
        "classroom": _room_out(room, db, len(rows)),
        "summary": {
            "students": len(rows),
            "active_7d": sum(
                1 for s in students_out
                if s["last_attempt_at"] is not None
                and (today - gamification.local_day(s["last_attempt_at"])).days < 7
            ),
            "diagnosed": sum(1 for s in students_out if s["diagnostic_completed"]),
            "attempts": len(attempts),
            "solved_total": sum(s["solved_cases"] for s in students_out),
        },
        "students": students_out,
        "knowledge_points": kp_out,
        "hard_cases": hard_out,
        "activity": activity,
    }
