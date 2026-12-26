from typing import Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    Attempt,
    BlindStreak,
    Case,
    Classroom,
    ClassroomMember,
    ErrorRecord,
    KnowledgePoint,
    MasteryRecord,
    Student,
    StudentCredential,
    TutorConversation,
)
from ..services.adaptive_engine import (
    check_prerequisites_met,
    get_mastery_map,
    recommend_next_case,
)
from ..services import gamification, ratelimit
from ..services.micro_lessons import get_micro_lesson
from ..retired_cases import RETIRED_CODES
from ..services.provenance import practice_title
from ..services.stereo_grading import assessed_topics, discard_retries
from ..services.access import (
    DEMO_USERNAMES,
    ensure_student_access,
    hash_secret,
    new_student_token,
    normalize_join_code,
    student_for_token,
    student_token_header,
)

router = APIRouter(prefix="/students", tags=["students"])


class StudentCreateRequest(BaseModel):
    display_name: str = Field(..., min_length=1, max_length=60)
    major: str = Field(default="化学专业 / 有机波谱解析", max_length=100)
    join_code: Optional[str] = Field(default=None, max_length=16)


class StudentLoginRequest(BaseModel):
    access_token: str = Field(..., min_length=8, max_length=64)


class JoinClassRequest(BaseModel):
    join_code: str = Field(..., min_length=4, max_length=16)


def _student_brief(s: Student) -> dict:
    return {
        "id": s.id,
        "username": s.username,
        "display_name": s.display_name,
        "major": s.major,
        "diagnostic_completed": s.diagnostic_completed,
        "current_level": s.current_level,
        "xp": s.xp,
    }


def _classroom_by_join_code(db: Session, code: str, request: Request) -> Classroom:
    ratelimit.check(request, "join_code")
    room = db.query(Classroom).filter(Classroom.join_code == normalize_join_code(code)).first()
    if not room:
        ratelimit.record_failure(request, "join_code")
        raise HTTPException(status_code=404, detail="班级码不存在，请向老师核对")
    if not room.joining_open:
        raise HTTPException(status_code=403, detail="该班级已停止加入新成员，请联系老师")
    return room


def _join(db: Session, room: Classroom, student_id: int) -> None:
    exists = (
        db.query(ClassroomMember)
        .filter(ClassroomMember.classroom_id == room.id, ClassroomMember.student_id == student_id)
        .first()
    )
    if not exists:
        db.add(ClassroomMember(classroom_id=room.id, student_id=student_id))


@router.post("")
def create_student(req: StudentCreateRequest, request: Request, db: Session = Depends(get_db)):
    name = req.display_name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="请输入有效的昵称")
    # Check the class code before creating anything, so a typo does not leave an orphan profile.
    room = _classroom_by_join_code(db, req.join_code, request) if (req.join_code or "").strip() else None
    username = f"stu_{uuid.uuid4().hex[:8]}"
    student = Student(
        username=username,
        display_name=name,
        major=(req.major or "化学专业 / 有机波谱解析").strip(),
        diagnostic_completed=False,
        current_level=1,
        xp=0,
        streak_days=1,
    )
    db.add(student)
    db.flush()

    for kp in db.query(KnowledgePoint).all():
        db.add(
            MasteryRecord(
                student_id=student.id,
                knowledge_point_id=kp.id,
                mastery_score=0.35,
                confidence=0.15,
                status="unassessed",
            )
        )

    # New profiles are protected from the start: the token is returned once and only its
    # hash is kept.
    token = new_student_token()
    db.add(StudentCredential(student_id=student.id, token_hash=hash_secret(token)))
    if room is not None:
        _join(db, room, student.id)

    db.commit()
    db.refresh(student)
    out = _student_brief(student)
    out["access_token"] = token
    out["classroom"] = {"id": room.id, "name": room.name} if room else None
    return out


@router.get("")
def list_students(db: Session = Depends(get_db)):
    """Open profiles only (demo personas and unprotected older profiles).

    Protected profiles are not listed: the browser that owns one keeps it locally, and
    another device signs in with the recovery code.
    """
    protected = db.query(StudentCredential.student_id)
    students = (
        db.query(Student)
        .filter(Student.id.notin_(protected))
        .order_by(Student.id.asc())
        .all()
    )
    return {"students": [_student_brief(s) for s in students]}


@router.post("/login")
def login_with_recovery_code(req: StudentLoginRequest, request: Request, db: Session = Depends(get_db)):
    ratelimit.check(request, "recovery_code")
    student = student_for_token(db, req.access_token)
    if student is None:
        ratelimit.record_failure(request, "recovery_code")
        raise HTTPException(status_code=404, detail="恢复码无效，请检查是否输入完整")
    return _student_brief(student)


@router.post("/{student_id}/protect")
def protect_profile(student_id: int, db: Session = Depends(get_db)):
    """Give an open (older) profile a recovery code. Demo personas stay shared."""
    student = _get_student_or_404(db, student_id)
    if student.username in DEMO_USERNAMES:
        raise HTTPException(status_code=400, detail="演示档案供所有人体验，不能加密；请新建你自己的档案")
    if db.query(StudentCredential).filter(StudentCredential.student_id == student_id).first():
        raise HTTPException(status_code=409, detail="该档案已经加密保护")
    token = new_student_token()
    db.add(StudentCredential(student_id=student_id, token_hash=hash_secret(token)))
    db.commit()
    return {"student_id": student_id, "access_token": token}


@router.get("/{student_id}/classes")
def list_my_classes(
    student_id: int,
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(student_token_header),
):
    ensure_student_access(db, student_id, token)
    _get_student_or_404(db, student_id)
    rows = (
        db.query(ClassroomMember, Classroom)
        .join(Classroom, Classroom.id == ClassroomMember.classroom_id)
        .filter(ClassroomMember.student_id == student_id)
        .order_by(ClassroomMember.joined_at.asc())
        .all()
    )
    protected = db.query(StudentCredential).filter(StudentCredential.student_id == student_id).first() is not None
    return {
        "protected": protected,
        "classes": [{"id": c.id, "name": c.name, "joined_at": m.joined_at} for m, c in rows],
    }


@router.post("/{student_id}/classes")
def join_class(
    student_id: int,
    req: JoinClassRequest,
    request: Request,
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(student_token_header),
):
    ensure_student_access(db, student_id, token)
    student = _get_student_or_404(db, student_id)
    if student.username in DEMO_USERNAMES:
        raise HTTPException(status_code=400, detail="演示档案不能加入班级；请新建你自己的档案")
    room = _classroom_by_join_code(db, req.join_code, request)
    _join(db, room, student_id)
    db.commit()
    return {"id": room.id, "name": room.name}


@router.delete("/{student_id}/classes/{classroom_id}")
def leave_class(
    student_id: int,
    classroom_id: int,
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(student_token_header),
):
    ensure_student_access(db, student_id, token)
    db.query(ClassroomMember).filter(
        ClassroomMember.student_id == student_id, ClassroomMember.classroom_id == classroom_id
    ).delete()
    db.commit()
    return {"status": "left"}


@router.post("/{student_id}/reset")
def reset_student_progress(
    student_id: int,
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(student_token_header),
):
    ensure_student_access(db, student_id, token)
    student = _get_student_or_404(db, student_id)
    db.query(BlindStreak).filter_by(student_id=student.id).delete()
    db.query(ErrorRecord).filter(ErrorRecord.student_id == student.id).delete()
    db.query(Attempt).filter(Attempt.student_id == student.id).delete()
    db.query(TutorConversation).filter(TutorConversation.student_id == student.id).delete()

    for rec in db.query(MasteryRecord).filter(MasteryRecord.student_id == student.id).all():
        rec.mastery_score = 0.35
        rec.confidence = 0.15
        rec.status = "unassessed"
        rec.attempts_count = 0
        rec.correct_count = 0
        rec.recent_error_streak = 0
        rec.hint_dependency = 0.0
        rec.last_practiced_at = None
        rec.next_review_at = None

    student.diagnostic_completed = False
    student.current_level = 1
    student.xp = 0
    db.commit()
    discard_retries(student_id)
    return {"status": "reset_ok", "student_id": student.id}


def _get_student_or_404(db: Session, student_id: int) -> Student:
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="未找到该学生档案")
    return student


def _build_mastery_list(db: Session, student_id: int) -> list[dict]:
    all_kps = db.query(KnowledgePoint).order_by(KnowledgePoint.order_index.asc()).all()
    mastery_map = get_mastery_map(db, student_id)
    result = []
    for kp in all_kps:
        rec = mastery_map.get(kp.code)
        result.append(
            {
                "knowledge_point": {
                    "id": kp.id,
                    "code": kp.code,
                    "name_zh": kp.name_zh,
                    "name_en": kp.name_en,
                    "level": kp.level,
                    "order_index": kp.order_index,
                    "description": kp.description,
                    "prerequisites": kp.prerequisites or [],
                    "key_concepts": kp.key_concepts or [],
                },
                "mastery_score": rec.mastery_score if rec else 0.35,
                "confidence": rec.confidence if rec else 0.15,
                "status": rec.status if rec else "unassessed",
                "attempts_count": rec.attempts_count if rec else 0,
                "correct_count": rec.correct_count if rec else 0,
                "recent_error_streak": rec.recent_error_streak if rec else 0,
                "hint_dependency": rec.hint_dependency if rec else 0.0,
                "last_practiced_at": rec.last_practiced_at if rec else None,
                "next_review_at": rec.next_review_at if rec else None,
                "prerequisites_met": check_prerequisites_met(kp, mastery_map),
            }
        )
    return result


def _recent_attempts(db: Session, student_id: int, limit: int, *, include_hint_level: bool = False) -> list[dict]:
    def public_assessment(saved) -> dict:
        # Legacy attempts have no evidence snapshot. Never infer one from their score.
        if not isinstance(saved, dict) or not isinstance(saved.get("counted"), list):
            return {}
        kind = saved.get("kind")
        if kind not in ("first", "assisted", "retry", "correction", "walkthrough", "review"):
            return {}
        return {"assessment": {"kind": kind, "count": len(saved["counted"])}}

    # Keep withdrawn attempts in history but never reveal the paper identifier.
    rows = (
        db.query(Attempt.id, Attempt.case_id, Attempt.is_correct, Attempt.score, Attempt.hints_used,
                 Attempt.max_hint_level, Attempt.created_at, Case.code, Case.title,
                 Attempt.diagnosis_summary["assessment"].label("assessment"))
        .outerjoin(Case, Case.id == Attempt.case_id)
        .filter(Attempt.student_id == student_id)
        .order_by(Attempt.created_at.desc(), Attempt.id.desc())
        .limit(limit)
    )
    return [
        {
            "id": a.id,
            "case_id": a.case_id,
            "case_code": a.code or "",
            "case_title": practice_title(a.code, a.title) or "",
            "retired": a.code is None or a.code in RETIRED_CODES,
            "is_correct": a.is_correct,
            "score": a.score,
            "hints_used": a.hints_used,
            **public_assessment(a.assessment),
            **({"max_hint_level": a.max_hint_level} if include_hint_level else {}),
            "created_at": a.created_at,
        }
        for a in rows
    ]


@router.get("/{student_id}/dashboard")
def get_dashboard(
    student_id: int,
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(student_token_header),
):
    ensure_student_access(db, student_id, token)
    student = _get_student_or_404(db, student_id)
    mastery_list = _build_mastery_list(db, student_id)
    total_attempts, solved_cases = (
        db.query(
            func.count(Attempt.id),
            func.count(Attempt.case_id.distinct()).filter(Attempt.is_correct, Case.code.notin_(RETIRED_CODES)),
        )
        .join(Case, Case.id == Attempt.case_id)
        .filter(Attempt.student_id == student_id)
        .one()
    )
    total_cases = db.query(func.count(Case.id)).filter(Case.code.notin_(RETIRED_CODES)).scalar()

    avg_mastery = (
        round(sum(m["mastery_score"] for m in mastery_list) / len(mastery_list), 3)
        if mastery_list
        else 0.0
    )
    weak_spots = [
        m
        for m in mastery_list
        if m["status"] in ("weak", "unassessed") or m["recent_error_streak"] > 0
    ]
    weak_spots.sort(key=lambda x: (x["mastery_score"], -x["recent_error_streak"]))

    recommended = recommend_next_case(db, student_id)
    game = gamification.summary(db, student)

    return {
        "student": {
            "id": student.id,
            "username": student.username,
            "display_name": student.display_name,
            "major": student.major,
            "diagnostic_completed": student.diagnostic_completed,
            "current_level": student.current_level,
            "xp": student.xp,
            "streak_days": game["streak_days"],
            "last_active_at": student.last_active_at,
        },
        "game": game,
        "stats": {
            "avg_mastery": avg_mastery,
            "solved_cases": solved_cases,
            "total_cases": total_cases,
            "total_attempts": total_attempts,
            "mastered_kps": sum(1 for m in mastery_list if m["status"] in ("proficient", "mastered")),
            "total_kps": len(mastery_list),
        },
        "mastery": mastery_list,
        "weak_spots": weak_spots[:4],
        "recommended_next_case": recommended,
        "recent_attempts": _recent_attempts(db, student_id, 6),
    }


@router.get("/{student_id}/game")
def get_game_summary(
    student_id: int,
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(student_token_header),
):
    ensure_student_access(db, student_id, token)
    """Rank, day streak, daily challenge and achievements (all derived from attempts)."""
    student = _get_student_or_404(db, student_id)
    return gamification.summary(db, student)


@router.get("/{student_id}/learning-path")
def get_learning_path(
    student_id: int,
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(student_token_header),
):
    ensure_student_access(db, student_id, token)
    _get_student_or_404(db, student_id)
    mastery_list = _build_mastery_list(db, student_id)
    all_cases = (
        db.query(Case.id, Case.code, Case.title, Case.difficulty, Case.formula, Case.knowledge_point_codes)
        .filter(Case.code.notin_(RETIRED_CODES))
        .order_by(Case.difficulty.asc(), Case.id.asc())
        .all()
    )
    solved_ids = {
        a.case_id
        for a in db.query(Attempt.case_id)
        .filter(Attempt.student_id == student_id, Attempt.is_correct == True)  # noqa: E712
        .all()
    }

    topics = {c.id: assessed_topics(c) for c in all_cases}
    for item in mastery_list:
        code = item["knowledge_point"]["code"]
        related = [
            {
                "id": c.id,
                "code": c.code,
                "title": practice_title(c.code, c.title),
                "difficulty": c.difficulty,
                "formula": c.formula,
                "solved": c.id in solved_ids,
            }
            for c in all_cases
            if code in topics[c.id]
        ]
        item["related_cases"] = related

    return {"items": mastery_list}


@router.get("/{student_id}/profile")
def get_profile_analytics(
    student_id: int,
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(student_token_header),
):
    ensure_student_access(db, student_id, token)
    student = _get_student_or_404(db, student_id)
    mastery_list = _build_mastery_list(db, student_id)
    err_type_counts = dict(
        db.query(ErrorRecord.error_type, func.count(ErrorRecord.id))
        .filter(ErrorRecord.student_id == student_id)
        .group_by(ErrorRecord.error_type)
        .all()
    )
    recurring_gaps = [
        {
            "knowledge_point_code": e.knowledge_point_code,
            "error_type": e.error_type,
            "detail": e.detail,
            "created_at": e.created_at,
        }
        for e in db.query(ErrorRecord)
        .filter(ErrorRecord.student_id == student_id, ErrorRecord.severity == "recurring_gap")
        .order_by(ErrorRecord.created_at.desc(), ErrorRecord.id.desc())
        .limit(8)
    ]

    # Actionable next-stage advice
    weak_kps = [m["knowledge_point"]["name_zh"] for m in mastery_list if m["mastery_score"] < 0.5]
    strong_kps = [m["knowledge_point"]["name_zh"] for m in mastery_list if m["mastery_score"] >= 0.7]
    if not student.diagnostic_completed:
        advice = "建议先完成 6 题初始能力诊断，系统将据此绘制你的个人 ¹H NMR 知识画像并定制训练顺序。"
    elif weak_kps:
        advice = f"当前首要突破点为：{', '.join(weak_kps[:3])}。建议优先攻克前置基础题，避免过度依赖第 3-4 级提示，通过独立分析位移与偶合关系提升真实掌握度。"
    else:
        advice = f"你在 {', '.join(strong_kps[:3]) or '核心知识点'} 上表现扎实，建议进入 Level 4–5 综合结构推断案件，检验完整解谱迁移能力。"

    return {
        "student": {
            "id": student.id,
            "username": student.username,
            "display_name": student.display_name,
            "major": student.major,
            "diagnostic_completed": student.diagnostic_completed,
            "current_level": student.current_level,
            "xp": student.xp,
            "streak_days": gamification.current_streak(gamification.activity_days(db, student.id), gamification.local_day(None)),
        },
        "mastery": mastery_list,
        "error_breakdown": err_type_counts,
        "recurring_gaps": recurring_gaps,
        "total_errors": sum(err_type_counts.values()),
        "attempt_history": _recent_attempts(db, student_id, 20, include_hint_level=True),
        "learning_advice": advice,
    }


@router.get("/{student_id}/error-notebook")
def get_error_notebook(
    student_id: int,
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(student_token_header),
):
    ensure_student_access(db, student_id, token)
    _get_student_or_404(db, student_id)
    errors = (
        db.query(ErrorRecord, Case.code, Case.title)
        .outerjoin(Case, Case.id == ErrorRecord.case_id)
        .filter(ErrorRecord.student_id == student_id)
        .order_by(ErrorRecord.created_at.desc(), ErrorRecord.id.desc())
        .all()
    )
    kp_map = {kp.code: kp for kp in db.query(KnowledgePoint).all()}

    grouped: dict[str, dict] = {}
    for err, case_code, case_title in errors:
        code = err.knowledge_point_code
        if code not in grouped:
            kp = kp_map.get(code)
            grouped[code] = {
                "knowledge_point_code": code,
                "knowledge_point_name_zh": kp.name_zh if kp else code,
                "knowledge_point_name_en": kp.name_en if kp else "",
                "total_count": 0,
                "recurring_count": 0,
                "items": [],
                "micro_lesson": get_micro_lesson(code),
            }
        g = grouped[code]
        g["total_count"] += 1
        if err.severity == "recurring_gap":
            g["recurring_count"] += 1
        if len(g["items"]) < 8:
            g["items"].append(
                {
                    "id": err.id,
                    "case_id": err.case_id,
                    "case_code": case_code or "",
                    "case_title": practice_title(case_code, case_title) or "",
                    "retired": case_code is None or case_code in RETIRED_CODES,
                    "error_type": err.error_type,
                    "severity": err.severity,
                    "detail": err.detail,
                    "created_at": err.created_at,
                }
            )

    groups = sorted(
        grouped.values(),
        key=lambda x: (-x["recurring_count"], -x["total_count"]),
    )
    return {"groups": groups, "total_errors": len(errors)}


@router.get("/micro-lesson/{kp_code}")
def fetch_micro_lesson(kp_code: str):
    return get_micro_lesson(kp_code)
