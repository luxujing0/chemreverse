from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.types import TypeDecorator

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    display_name = Column(String(120), nullable=False)
    major = Column(String(120), default="化学专业 / Chemistry")
    diagnostic_completed = Column(Boolean, default=False, nullable=False)
    current_level = Column(Integer, default=1, nullable=False)
    xp = Column(Integer, default=0, nullable=False)
    streak_days = Column(Integer, default=1, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    last_active_at = Column(DateTime, default=utcnow, nullable=False)

    attempts = relationship("Attempt", back_populates="student", cascade="all, delete-orphan")
    mastery_records = relationship("MasteryRecord", back_populates="student", cascade="all, delete-orphan")
    error_records = relationship("ErrorRecord", back_populates="student", cascade="all, delete-orphan")
    conversations = relationship("TutorConversation", back_populates="student", cascade="all, delete-orphan")


class BlindStreak(Base):
    __tablename__ = "blind_streaks"

    student_id = Column(Integer, ForeignKey("students.id"), primary_key=True)
    case_id = Column(Integer, ForeignKey("cases.id"), nullable=True)
    current = Column(Integer, nullable=False, default=0)
    best = Column(Integer, nullable=False, default=0)
    # A round can only be scored once, including simultaneous submissions on SQLite.
    round_id = Column(String(32), nullable=False)
    __mapper_args__ = {"version_id_col": round_id, "version_id_generator": lambda _: uuid4().hex}


class KnowledgePoint(Base):
    __tablename__ = "knowledge_points"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(64), unique=True, nullable=False, index=True)
    name_zh = Column(String(120), nullable=False)
    name_en = Column(String(120), nullable=False)
    level = Column(Integer, nullable=False)  # 1..5
    order_index = Column(Integer, nullable=False)
    description = Column(Text, nullable=False)
    prerequisites = Column(JSON, default=list, nullable=False)  # list of KP codes
    key_concepts = Column(JSON, default=list, nullable=False)

    mastery_records = relationship("MasteryRecord", back_populates="knowledge_point")


class SpectrometerMHz(TypeDecorator):
    """The deployed INTEGER NOT NULL columns reserve 0 for an unreported frequency.

    Keep that storage detail out of source records, Python and public JSON. Only
    the spectrum viewer chooses a reference field for drawing a missing value.
    """
    impl = Integer
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return 0 if value is None else value

    def process_result_value(self, value, dialect):
        return value or None


class Case(Base):
    __tablename__ = "cases"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(64), unique=True, nullable=False, index=True)
    title = Column(String(200), nullable=False)
    subtitle = Column(String(300), nullable=False)
    difficulty = Column(Integer, nullable=False)  # 1..5
    is_diagnostic = Column(Boolean, default=False, nullable=False)
    formula = Column(String(64), nullable=False)
    degree_of_unsaturation = Column(Float, nullable=False)
    solvent = Column(String(32), default="未注明", nullable=False)
    frequency_mhz = Column(SpectrometerMHz, nullable=False)
    known_clues = Column(JSON, default=list, nullable=False)
    knowledge_point_codes = Column(JSON, default=list, nullable=False)  # list of KP codes
    # Verified canonical structure & pedagogical metadata
    target_name_zh = Column(String(120), nullable=False)
    target_name_en = Column(String(120), nullable=False)
    target_smiles = Column(String(256), nullable=False)
    candidate_options = Column(JSON, default=list, nullable=False)  # [{id, name_zh, name_en, smiles, formula}]
    expected_fragments = Column(JSON, default=list, nullable=False)  # key structural fragments
    step_by_step_solution = Column(JSON, default=list, nullable=False)  # ordered reasoning steps
    hints = Column(JSON, default=dict, nullable=False)  # {"1": "...", "2": "...", "3": "...", "4": "..."}
    created_at = Column(DateTime, default=utcnow, nullable=False)

    spectrum = relationship("Spectrum", back_populates="case", uselist=False, cascade="all, delete-orphan")
    attempts = relationship("Attempt", back_populates="case")


class Spectrum(Base):
    __tablename__ = "spectra"

    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(Integer, ForeignKey("cases.id"), unique=True, nullable=False)
    nucleus = Column(String(16), default="1H", nullable=False)
    solvent = Column(String(32), default="未注明", nullable=False)
    frequency_mhz = Column(SpectrometerMHz, nullable=False)
    ppm_min = Column(Float, default=0.0, nullable=False)
    ppm_max = Column(Float, default=10.5, nullable=False)
    # Explicit data provenance
    data_source_type = Column(String(64), default="simulated_pedagogical", nullable=False)
    data_source_note = Column(Text, nullable=False)

    case = relationship("Case", back_populates="spectrum")
    signals = relationship(
        "Signal",
        back_populates="spectrum",
        cascade="all, delete-orphan",
        order_by="Signal.ppm.desc()",
    )


class Signal(Base):
    __tablename__ = "signals"

    id = Column(Integer, primary_key=True, index=True)
    spectrum_id = Column(Integer, ForeignKey("spectra.id"), nullable=False)
    label = Column(String(16), nullable=False)  # e.g. "H-a", "H-b"
    ppm = Column(Float, nullable=False)
    integration = Column(Integer, nullable=False)  # relative H count
    multiplicity = Column(String(16), nullable=False)  # s, d, t, q, sept, m, dd, br s
    multiplicity_zh = Column(String(64), nullable=False)
    j_values_hz = Column(JSON, default=list, nullable=False)  # list of floats, e.g. [7.1]
    coupled_to = Column(JSON, default=list, nullable=False)  # list of signal labels
    chemical_environment = Column(String(200), nullable=False)
    assignment_fragment = Column(String(120), nullable=False)
    shift_category = Column(String(64), nullable=False)  # e.g. "aliphatic", "alpha_oxygen", "aromatic", "aldehyde"
    explanation = Column(Text, nullable=False)

    spectrum = relationship("Spectrum", back_populates="signals")


class Attempt(Base):
    __tablename__ = "attempts"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    case_id = Column(Integer, ForeignKey("cases.id"), nullable=False, index=True)
    submitted_smiles = Column(String(256), nullable=True)
    submitted_option_id = Column(String(64), nullable=True)
    signal_analyses = Column(JSON, default=dict, nullable=False)  # user's per-signal analysis
    selected_fragments = Column(JSON, default=list, nullable=False)
    reasoning_text = Column(Text, default="", nullable=False)
    is_correct = Column(Boolean, default=False, nullable=False)
    score = Column(Float, default=0.0, nullable=False)  # 0..100
    hints_used = Column(Integer, default=0, nullable=False)
    max_hint_level = Column(Integer, default=0, nullable=False)
    duration_seconds = Column(Integer, default=0, nullable=False)
    diagnosis_summary = Column(JSON, default=dict, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    student = relationship("Student", back_populates="attempts")
    case = relationship("Case", back_populates="attempts")
    reasoning_events = relationship("ReasoningEvent", back_populates="attempt", cascade="all, delete-orphan")
    error_records = relationship("ErrorRecord", back_populates="attempt", cascade="all, delete-orphan")


class ReasoningEvent(Base):
    __tablename__ = "reasoning_events"

    id = Column(Integer, primary_key=True, index=True)
    attempt_id = Column(Integer, ForeignKey("attempts.id"), nullable=False, index=True)
    event_type = Column(String(64), nullable=False)  # signal_select, zoom, edit_analysis, hint_request, submit
    payload = Column(JSON, default=dict, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    attempt = relationship("Attempt", back_populates="reasoning_events")


class ErrorRecord(Base):
    __tablename__ = "error_records"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    attempt_id = Column(Integer, ForeignKey("attempts.id"), nullable=False, index=True)
    case_id = Column(Integer, ForeignKey("cases.id"), nullable=False, index=True)
    knowledge_point_code = Column(String(64), nullable=False, index=True)
    error_type = Column(String(64), nullable=False)  # shift_error, integration_error, multiplicity_error, coupling_error, equivalence_error, fragment_error, structure_error, concept_error
    severity = Column(String(32), default="slip", nullable=False)  # slip | recurring_gap
    detail = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    student = relationship("Student", back_populates="error_records")
    attempt = relationship("Attempt", back_populates="error_records")


class MasteryRecord(Base):
    __tablename__ = "mastery_records"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    knowledge_point_id = Column(Integer, ForeignKey("knowledge_points.id"), nullable=False, index=True)
    mastery_score = Column(Float, default=0.35, nullable=False)  # 0.0 .. 1.0
    confidence = Column(Float, default=0.2, nullable=False)  # 0.0 .. 1.0
    status = Column(String(32), default="unassessed", nullable=False)  # unassessed | weak | developing | proficient | mastered
    attempts_count = Column(Integer, default=0, nullable=False)
    correct_count = Column(Integer, default=0, nullable=False)
    recent_error_streak = Column(Integer, default=0, nullable=False)
    hint_dependency = Column(Float, default=0.0, nullable=False)  # 0.0 .. 1.0
    last_practiced_at = Column(DateTime, nullable=True)
    next_review_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=utcnow, nullable=False)

    student = relationship("Student", back_populates="mastery_records")
    knowledge_point = relationship("KnowledgePoint", back_populates="mastery_records")


class TutorConversation(Base):
    __tablename__ = "tutor_conversations"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    case_id = Column(Integer, ForeignKey("cases.id"), nullable=True, index=True)
    role = Column(String(16), nullable=False)  # student | tutor
    message_type = Column(String(32), default="chat", nullable=False)  # chat | hint | diagnosis | explanation
    hint_level = Column(Integer, nullable=True)  # 1..4 if hint
    content = Column(Text, nullable=False)
    model_used = Column(String(64), default="rule_fallback", nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    student = relationship("Student", back_populates="conversations")


# --- Accounts and classes (2026-12-17) -------------------------------------------------
# New tables only: Base.metadata.create_all adds them to an existing database without a
# migration, and no column of an existing table changes.


class StudentCredential(Base):
    """A profile with a credential can only be used with its access token (recovery code).

    Profiles without one (the demo personas and profiles created before this table
    existed) stay open as before.  Only a SHA-256 hash of the token is stored.
    """

    __tablename__ = "student_credentials"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    token_hash = Column(String(64), unique=True, nullable=False, index=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class Classroom(Base):
    __tablename__ = "classrooms"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(80), nullable=False)
    join_code = Column(String(16), unique=True, nullable=False, index=True)
    teacher_key_hash = Column(String(64), unique=True, nullable=False, index=True)
    # The teacher can stop new students joining once the class is complete.
    joining_open = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    members = relationship("ClassroomMember", back_populates="classroom", cascade="all, delete-orphan")


class ClassroomMember(Base):
    __tablename__ = "classroom_members"
    __table_args__ = (UniqueConstraint("classroom_id", "student_id", name="uq_classroom_student"),)

    id = Column(Integer, primary_key=True, index=True)
    classroom_id = Column(Integer, ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    joined_at = Column(DateTime, default=utcnow, nullable=False)

    classroom = relationship("Classroom", back_populates="members")


class SpectrumReport(Base):
    """One vote per learner and case, optionally scoped to a signal."""
    __tablename__ = "spectrum_reports"

    case_id = Column(Integer, ForeignKey("cases.id", ondelete="CASCADE"), primary_key=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), primary_key=True)
    signal_label = Column(String(32), primary_key=True, default="")
    created_at = Column(DateTime, default=utcnow, nullable=False)
