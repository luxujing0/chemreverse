from collections import Counter
import uuid
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Attempt, Case, ErrorRecord, KnowledgePoint, MasteryRecord, Student, TutorConversation
from ..services.adaptive_engine import (
    check_prerequisites_met,
    get_mastery_map,
    recommend_next_case,
)
from ..services import gamification
from ..services.micro_lessons import get_micro_lesson
from ..retired_cases import RETIRED_CODES
from ..services.provenance import redact_source_ids

router = APIRouter(prefix="/students", tags=["students"])


class StudentCreateRequest(BaseModel):
    display_name: str = Field(..., min_length=1, max_length=60)
    major: str = Field(default="化学专业 / 有机波谱解析", max_length=100)


@router.post("")
def create_student(req: StudentCreateRequest, db: Session = Depends(get_db)):
    name = req.display_name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="请输入有效的昵称")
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

    db.commit()
    db.refresh(student)
    return {
        "id": student.id,
        "username": student.username,
        "display_name": student.display_name,
        "major": student.major,
        "diagnostic_completed": student.diagnostic_completed,
        "current_level": student.current_level,
        "xp": student.xp,
    }


@router.get("")
def list_students(db: Session = Depends(get_db)):
    students = db.query(Student).order_by(Student.id.asc()).all()
    return {
        "students": [
            {
                "id": s.id,
                "username": s.username,
                "display_name": s.display_name,
                "major": s.major,
                "diagnostic_completed": s.diagnostic_completed,
                "current_level": s.current_level,
                "xp": s.xp,
            }
            for s in students
        ]
    }


@router.post("/{student_id}/reset")
def reset_student_progress(student_id: int, db: Session = Depends(get_db)):
    student = _get_student_or_404(db, student_id)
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


@router.get("/{student_id}/dashboard")
def get_dashboard(student_id: int, db: Session = Depends(get_db)):
    student = _get_student_or_404(db, student_id)
    mastery_list = _build_mastery_list(db, student_id)
    attempts = (
        db.query(Attempt)
        .filter(Attempt.student_id == student_id)
        .order_by(Attempt.created_at.desc())
        .all()
    )
    solved_case_ids = {a.case_id for a in attempts if a.is_correct}
    total_cases = db.query(Case).filter(Case.code.notin_(RETIRED_CODES)).count()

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

    # Recent attempts with case info
    case_map = {c.id: c for c in db.query(Case).all()}
    recent_attempts = [
        {
            "id": a.id,
            "case_id": a.case_id,
            "case_code": case_map[a.case_id].code if a.case_id in case_map else "",
            "case_title": redact_source_ids(case_map[a.case_id].title) if a.case_id in case_map else "",
            "is_correct": a.is_correct,
            "score": a.score,
            "hints_used": a.hints_used,
            "created_at": a.created_at,
        }
        for a in attempts[:6]
    ]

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
            "solved_cases": len(solved_case_ids),
            "total_cases": total_cases,
            "total_attempts": len(attempts),
            "mastered_kps": sum(1 for m in mastery_list if m["status"] in ("proficient", "mastered")),
            "total_kps": len(mastery_list),
        },
        "mastery": mastery_list,
        "weak_spots": weak_spots[:4],
        "recommended_next_case": recommended,
        "recent_attempts": recent_attempts,
    }


@router.get("/{student_id}/game")
def get_game_summary(student_id: int, db: Session = Depends(get_db)):
    """Rank, day streak, daily challenge and achievements (all derived from attempts)."""
    student = _get_student_or_404(db, student_id)
    return gamification.summary(db, student)


@router.get("/{student_id}/learning-path")
def get_learning_path(student_id: int, db: Session = Depends(get_db)):
    _get_student_or_404(db, student_id)
    mastery_list = _build_mastery_list(db, student_id)
    all_cases = (
        db.query(Case)
        .filter(Case.code.notin_(RETIRED_CODES))
        .order_by(Case.difficulty.asc(), Case.id.asc())
        .all()
    )
    solved_ids = {
        a.case_id
        for a in db.query(Attempt)
        .filter(Attempt.student_id == student_id, Attempt.is_correct == True)  # noqa: E712
        .all()
    }

    for item in mastery_list:
        code = item["knowledge_point"]["code"]
        related = [
            {
                "id": c.id,
                "code": c.code,
                "title": redact_source_ids(c.title),
                "difficulty": c.difficulty,
                "formula": c.formula,
                "solved": c.id in solved_ids,
            }
            for c in all_cases
            if code in (c.knowledge_point_codes or [])
        ]
        item["related_cases"] = related

    return {"items": mastery_list}


@router.get("/{student_id}/profile")
def get_profile_analytics(student_id: int, db: Session = Depends(get_db)):
    student = _get_student_or_404(db, student_id)
    mastery_list = _build_mastery_list(db, student_id)
    errors = (
        db.query(ErrorRecord)
        .filter(ErrorRecord.student_id == student_id)
        .order_by(ErrorRecord.created_at.desc())
        .all()
    )
    attempts = (
        db.query(Attempt)
        .filter(Attempt.student_id == student_id)
        .order_by(Attempt.created_at.desc())
        .all()
    )

    err_type_counts = Counter(e.error_type for e in errors)
    recurring_gaps = [
        {
            "knowledge_point_code": e.knowledge_point_code,
            "error_type": e.error_type,
            "detail": e.detail,
            "created_at": e.created_at,
        }
        for e in errors
        if e.severity == "recurring_gap"
    ][:8]

    # Actionable next-stage advice
    weak_kps = [m["knowledge_point"]["name_zh"] for m in mastery_list if m["mastery_score"] < 0.5]
    strong_kps = [m["knowledge_point"]["name_zh"] for m in mastery_list if m["mastery_score"] >= 0.7]
    if not student.diagnostic_completed:
        advice = "建议先完成 4 题初始能力诊断，系统将据此绘制你的个人 ¹H NMR 知识画像并定制训练顺序。"
    elif weak_kps:
        advice = f"当前首要突破点为：{', '.join(weak_kps[:3])}。建议优先攻克前置基础题，避免过度依赖第 3-4 级提示，通过独立分析位移与偶合关系提升真实掌握度。"
    else:
        advice = f"你在 {', '.join(strong_kps[:3]) or '核心知识点'} 上表现扎实，建议进入 Level 4–5 综合结构推断案件，检验完整解谱迁移能力。"

    case_map = {c.id: c for c in db.query(Case).all()}
    attempt_history = [
        {
            "id": a.id,
            "case_id": a.case_id,
            "case_code": case_map[a.case_id].code if a.case_id in case_map else "",
            "case_title": redact_source_ids(case_map[a.case_id].title) if a.case_id in case_map else "",
            "is_correct": a.is_correct,
            "score": a.score,
            "hints_used": a.hints_used,
            "max_hint_level": a.max_hint_level,
            "created_at": a.created_at,
        }
        for a in attempts[:20]
    ]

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
        "error_breakdown": dict(err_type_counts),
        "recurring_gaps": recurring_gaps,
        "total_errors": len(errors),
        "attempt_history": attempt_history,
        "learning_advice": advice,
    }


@router.get("/{student_id}/error-notebook")
def get_error_notebook(student_id: int, db: Session = Depends(get_db)):
    _get_student_or_404(db, student_id)
    errors = (
        db.query(ErrorRecord)
        .filter(ErrorRecord.student_id == student_id)
        .order_by(ErrorRecord.created_at.desc())
        .all()
    )
    kp_map = {kp.code: kp for kp in db.query(KnowledgePoint).all()}
    case_map = {c.id: c for c in db.query(Case).all()}

    grouped: dict[str, dict] = {}
    for err in errors:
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
        c = case_map.get(err.case_id)
        if len(g["items"]) < 8:
            g["items"].append(
                {
                    "id": err.id,
                    "case_id": err.case_id,
                    "case_code": c.code if c else "",
                    "case_title": redact_source_ids(c.title) if c else "",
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
