from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Student
from ..schemas import DiagnosticSubmitRequest
from ..seed_data import DIAGNOSTIC_QUESTIONS
from ..services.access import ensure_student_access, student_token_header
from ..services.adaptive_engine import recommend_next_case
from ..services.mastery_engine import update_mastery_from_diagnostic

router = APIRouter(prefix="/diagnostic", tags=["diagnostic"])


@router.get("/questions")
def get_diagnostic_questions():
    # Do not expose correct_option in GET response
    return {
        "questions": [
            {
                "id": q["id"],
                "knowledge_point_code": q["knowledge_point_code"],
                "title": q["title"],
                "prompt": q["prompt"],
                "options": q["options"],
            }
            for q in DIAGNOSTIC_QUESTIONS
        ]
    }


@router.post("/submit")
def submit_diagnostic(
    req: DiagnosticSubmitRequest,
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(student_token_header),
):
    student = db.query(Student).filter(Student.id == req.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="未找到该学生")
    ensure_student_access(db, student.id, token)

    q_map = {q["id"]: q for q in DIAGNOSTIC_QUESTIONS}
    results = []
    correct_total = 0

    for ans in req.answers:
        q = q_map.get(ans.question_id)
        if not q:
            continue
        is_correct = ans.selected_option == q["correct_option"]
        if is_correct:
            correct_total += 1
        results.append(
            {
                "question_id": q["id"],
                "knowledge_point_code": q["knowledge_point_code"],
                "title": q["title"],
                "selected_option": ans.selected_option,
                "correct_option": q["correct_option"],
                "is_correct": is_correct,
                "explanation": q["explanation"],
            }
        )

    updated_mastery = update_mastery_from_diagnostic(db, student, results)
    db.commit()

    recommended = recommend_next_case(db, student.id)
    return {
        "correct_count": correct_total,
        "total_questions": len(DIAGNOSTIC_QUESTIONS),
        "results": results,
        "updated_mastery": updated_mastery,
        "recommended_next_case": recommended,
    }
