from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Case, Student, TutorConversation
from ..schemas import HintRequest, TutorChatRequest, TutorMessageOut
from ..services.access import ensure_student_access, student_token_header
from ..services.tutor_service import chat_with_tutor, generate_progressive_hint

router = APIRouter(prefix="/tutor", tags=["tutor"])


@router.post("/hint", response_model=TutorMessageOut)
def request_hint(
    req: HintRequest,
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(student_token_header),
):
    student = db.query(Student).filter(Student.id == req.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="未找到该学生")
    ensure_student_access(db, student.id, token)
    case = db.query(Case).filter(Case.id == req.case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="未找到该案件")

    msg = generate_progressive_hint(
        db=db,
        student=student,
        case=case,
        hint_level=req.hint_level,
        current_analysis=req.current_analysis,
        reasoning_text=req.reasoning_text,
    )
    db.commit()
    db.refresh(msg)
    return msg


@router.post("/chat")
def tutor_chat(
    req: TutorChatRequest,
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(student_token_header),
):
    student = db.query(Student).filter(Student.id == req.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="未找到该学生")
    ensure_student_access(db, student.id, token)

    case = None
    if req.case_id is not None:
        case = db.query(Case).filter(Case.id == req.case_id).first()

    user_msg, reply_msg = chat_with_tutor(
        db=db,
        student=student,
        message=req.message,
        case=case,
        current_analysis=req.current_analysis,
    )
    db.commit()
    db.refresh(user_msg)
    db.refresh(reply_msg)
    return {
        "user_message": TutorMessageOut.model_validate(user_msg),
        "tutor_reply": TutorMessageOut.model_validate(reply_msg),
    }


@router.get("/history")
def get_tutor_history(
    student_id: int = Query(1),
    case_id: Optional[int] = Query(None),
    limit: int = Query(40, ge=1, le=100),
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(student_token_header),
):
    ensure_student_access(db, student_id, token)
    q = db.query(TutorConversation).filter(TutorConversation.student_id == student_id)
    if case_id is not None:
        q = q.filter(TutorConversation.case_id == case_id)
    messages = q.order_by(TutorConversation.created_at.asc()).limit(limit).all()
    return {"messages": [TutorMessageOut.model_validate(m) for m in messages]}
