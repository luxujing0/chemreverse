from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Case, Student, TutorConversation
from ..retired_cases import RETIRED_CODES
from ..schemas import HintRequest, TutorChatRequest, TutorMessageOut
from ..services.access import ensure_student_access, student_token_header
from ..services.spoiler_guard import SAFE_GUIDANCE, guard_reply
from ..services.tutor_service import chat_with_tutor, generate_progressive_hint, revealed_case_ids

router = APIRouter(prefix="/tutor", tags=["tutor"])


def _active_case(db: Session, case_id: int) -> Case:
    case = db.get(Case, case_id)
    if not case or case.code in RETIRED_CODES:
        raise HTTPException(status_code=404, detail="未找到该案件")
    return case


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
    case = _active_case(db, req.case_id)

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

    case = _active_case(db, req.case_id) if req.case_id is not None else None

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
    messages = q.order_by(TutorConversation.created_at.desc(), TutorConversation.id.desc()).limit(limit).all()
    messages.reverse()
    # A level can have been read before the first message in this window.
    saved_hints = []
    if case_id is not None:
        latest = q.with_entities(func.max(TutorConversation.id)).filter(
            TutorConversation.role == "tutor", TutorConversation.message_type == "hint",
            TutorConversation.hint_level.between(1, 4),
        ).group_by(TutorConversation.hint_level)
        saved_hints = q.filter(TutorConversation.id.in_(latest)).order_by(TutorConversation.hint_level).all()
    # Older hints may still contain the answer. Recheck only response objects:
    # preserve the student's text and the original stored conversation.
    case_ids = {m.case_id for m in messages + saved_hints if m.role == "tutor" and m.case_id is not None}
    revealed = revealed_case_ids(db, student_id, case_ids)
    cases = {}
    if case_ids:
        targets = db.query(Case.id, Case.target_smiles, Case.target_name_zh, Case.target_name_en)
        cases = {c.id: c for c in targets.filter(Case.id.in_(case_ids))}
    def public_message(message):
        dto = TutorMessageOut.model_validate(message)
        early_hint = message.message_type == "hint" and message.hint_level != 4
        if message.role == "tutor" and message.case_id in cases and (early_hint or message.case_id not in revealed):
            dto.content, dto.model_used = guard_reply(
                dto.content, cases[message.case_id], SAFE_GUIDANCE, dto.model_used
            )
        return dto

    return {"messages": [public_message(m) for m in messages],
            "saved_hints": [public_message(m) for m in saved_hints]}
