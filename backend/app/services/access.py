"""Lightweight access control without passwords.

* A student profile created from now on gets an access token (shown to the student as a
  recovery code).  The browser sends it as ``X-Student-Token``; any endpoint that reads or
  writes that student's data checks it.  Profiles without a credential stay open, as
  before, so the shared demo personas and existing profiles keep working.
* A class has a public join code (students type it to join) and a secret teacher key
  (``X-Teacher-Key``) that opens the class overview.

Only SHA-256 hashes of tokens and teacher keys are stored.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Optional

from fastapi import Header, HTTPException
from sqlalchemy.orm import Session

from ..models import Classroom, Student, StudentCredential

# Shared demo personas seeded for every deployment; they cannot be locked by anyone.
DEMO_USERNAMES = {"demo_student", "student_a", "student_b"}

# Join codes avoid look-alike characters (0/O, 1/I/L).
_JOIN_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def hash_secret(secret: str) -> str:
    return hashlib.sha256(secret.strip().encode("utf-8")).hexdigest()


def new_student_token() -> str:
    # Grouped for reading aloud / copying: CR-xxxx-xxxx-xxxx-xxxx (80 bits).
    raw = "".join(secrets.choice(_JOIN_ALPHABET) for _ in range(16))
    return "CR-" + "-".join(raw[i : i + 4] for i in range(0, 16, 4))


def new_teacher_key() -> str:
    return "T-" + secrets.token_urlsafe(18)


def new_join_code(db: Session) -> str:
    while True:
        code = "".join(secrets.choice(_JOIN_ALPHABET) for _ in range(6))
        if not db.query(Classroom).filter(Classroom.join_code == code).first():
            return code


def normalize_join_code(code: str) -> str:
    return "".join(ch for ch in (code or "").upper() if ch.isalnum())


def student_token_header(x_student_token: Optional[str] = Header(default=None)) -> Optional[str]:
    return x_student_token


def teacher_key_header(x_teacher_key: Optional[str] = Header(default=None)) -> Optional[str]:
    return x_teacher_key


def is_protected(db: Session, student_id: int) -> bool:
    return db.query(StudentCredential).filter(StudentCredential.student_id == student_id).first() is not None


def ensure_student_access(db: Session, student_id: int, token: Optional[str]) -> None:
    """Raise 403 when the profile is protected and ``token`` is not its token."""
    cred = db.query(StudentCredential).filter(StudentCredential.student_id == student_id).first()
    if cred is None:
        return
    if not token or not hmac.compare_digest(cred.token_hash, hash_secret(token)):
        raise HTTPException(status_code=403, detail="该学习档案已加密保护：请在本设备用恢复码登录后再访问")


def student_for_token(db: Session, token: str) -> Optional[Student]:
    cred = db.query(StudentCredential).filter(StudentCredential.token_hash == hash_secret(token)).first()
    if cred is None:
        return None
    return db.query(Student).filter(Student.id == cred.student_id).first()


def classroom_for_key(db: Session, teacher_key: Optional[str]) -> Optional[Classroom]:
    if not teacher_key:
        return None
    return db.query(Classroom).filter(Classroom.teacher_key_hash == hash_secret(teacher_key)).first()
