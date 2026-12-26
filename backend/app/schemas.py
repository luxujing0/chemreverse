from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, field_validator

# Request size bounds (storage and LLM prompt cost).
MAX_REASONING_CHARS = 4000
MAX_CHAT_CHARS = 2000
MAX_EVENTS = 500


class SignalOut(BaseModel):
    id: int
    label: str
    ppm: float
    integration: int
    multiplicity: str
    multiplicity_zh: str
    j_values_hz: list[float]
    coupled_to: list[str]
    shift_category: str
    # Pedagogical fields optionally revealed after submission
    chemical_environment: Optional[str] = None
    assignment_fragment: Optional[str] = None
    explanation: Optional[str] = None

    model_config = {"from_attributes": True}


class SpectrumOut(BaseModel):
    id: int
    nucleus: str
    solvent: str
    frequency_mhz: Optional[int]
    ppm_min: float
    ppm_max: float
    data_source_type: str
    data_source_note: str
    signals: list[SignalOut]

    model_config = {"from_attributes": True}


class CandidateOption(BaseModel):
    id: str
    image_url: str


class CaseSummaryOut(BaseModel):
    id: int
    code: str
    title: str
    subtitle: str
    difficulty: int
    is_diagnostic: bool
    formula: str
    degree_of_unsaturation: float
    solvent: str
    frequency_mhz: Optional[int]
    knowledge_point_codes: list[str]

    model_config = {"from_attributes": True}


class CaseDetailOut(CaseSummaryOut):
    known_clues: list[str]
    candidate_options: list[CandidateOption]
    spectrum: SpectrumOut
    available_fragments: list[str] = Field(default_factory=list)


class KnowledgePointOut(BaseModel):
    id: int
    code: str
    name_zh: str
    name_en: str
    level: int
    order_index: int
    description: str
    prerequisites: list[str]
    key_concepts: list[str]

    model_config = {"from_attributes": True}


class MasteryItemOut(BaseModel):
    knowledge_point: KnowledgePointOut
    mastery_score: float
    confidence: float
    status: str
    attempts_count: int
    correct_count: int
    recent_error_streak: int
    hint_dependency: float
    last_practiced_at: Optional[datetime] = None
    next_review_at: Optional[datetime] = None
    prerequisites_met: bool = True


class StudentOut(BaseModel):
    id: int
    username: str
    display_name: str
    major: str
    diagnostic_completed: bool
    current_level: int
    xp: int
    streak_days: int
    last_active_at: datetime

    model_config = {"from_attributes": True}


class SignalAnalysisInput(BaseModel):
    signal_label: str
    shift_category: Optional[str] = None
    integration_guess: Optional[int] = None
    multiplicity_guess: Optional[str] = None
    coupled_to_guess: list[str] = Field(default_factory=list)
    # Legacy clients send [] even when a learner skipped this field.
    no_resolved_partner: bool = Field(default=False, strict=True)


class ReadingAnswer(BaseModel):
    code: str = Field(min_length=1, max_length=48)
    choice: int = Field(strict=True, ge=0)


class AttemptSubmitRequest(BaseModel):
    student_id: int = 1
    submitted_smiles: Optional[str] = Field(default=None, max_length=500)
    submitted_option_id: Optional[str] = Field(default=None, max_length=64)
    connectivity_retry: Optional[str] = Field(default=None, min_length=32, max_length=32)
    reading_answer: Optional[ReadingAnswer] = None
    signal_analyses: list[SignalAnalysisInput] = Field(default_factory=list, max_length=100)
    selected_fragments: list[str] = Field(default_factory=list)
    reasoning_text: str = ""
    # Accepted for backward compatibility but ignored: hint usage is counted server-side
    # from the hints actually served (tutor_service.served_hint_stats).
    hints_used: int = Field(default=0, ge=0, le=100)
    max_hint_level: int = Field(default=0, ge=0, le=4)
    duration_seconds: int = Field(default=0, ge=0)
    events: list[dict[str, Any]] = Field(default_factory=list)

    @field_validator("signal_analyses")
    @classmethod
    def _one_answer_per_peak(cls, notes: list[SignalAnalysisInput]) -> list[SignalAnalysisInput]:
        if len({note.signal_label for note in notes}) != len(notes):
            raise ValueError("同一峰组只能提交一份笔记")
        if any(note.no_resolved_partner and note.coupled_to_guess for note in notes):
            raise ValueError("已选择偶合伙伴时，不能同时选择未分辨出偶合伙伴")
        return notes

    # Oversized payloads are trimmed rather than rejected so a long session never loses
    # the student's submission; the trimmed size still bounds storage and prompt cost.
    @field_validator("reasoning_text")
    @classmethod
    def _trim_reasoning(cls, v: str) -> str:
        return (v or "")[:MAX_REASONING_CHARS]

    @field_validator("events")
    @classmethod
    def _trim_events(cls, v: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return (v or [])[-MAX_EVENTS:]


ReviewField = Literal["shift_category", "integration_guess", "multiplicity_guess", "coupled_to_guess", "reading_answer"]


class ErrorItemOut(BaseModel):
    knowledge_point_code: str
    error_type: str
    severity: str
    detail: str
    signal_label: Optional[str] = None
    review_field: Optional[ReviewField] = None
    count_lines: bool = False


class PracticeAssessment(BaseModel):
    kind: Literal["first", "assisted", "retry", "correction", "walkthrough", "review"]
    outcomes: dict[str, bool]
    counted: list[str]
    corrected: list[str]


class ReadingFeedback(BaseModel):
    code: str
    choice: int
    passed: bool
    message: str
    count_lines: bool


class StereoReviewOut(BaseModel):
    status: Literal["stereo_review"] = "stereo_review"
    message: str
    connectivity_retry: Optional[str] = None


class AttemptResultOut(BaseModel):
    attempt_id: int
    case_id: int
    is_correct: bool
    score: float
    assessment: PracticeAssessment
    observation_notes: list[str]
    reading_feedback: Optional[ReadingFeedback] = None
    structure_verification: dict[str, Any]
    stereo_note: Optional[str] = None
    correct_judgments: list[str]
    errors: list[ErrorItemOut]
    ai_feedback: str
    model_used: str
    step_by_step_solution: Optional[list[str]] = None
    target_name_zh: Optional[str] = None
    target_name_en: Optional[str] = None
    target_smiles: Optional[str] = None
    revealed_signals: Optional[list[SignalOut]] = None
    carbon_spectrum: Optional[dict[str, Any]] = None
    updated_mastery: list[dict[str, Any]]
    recommended_next_case: Optional[dict[str, Any]] = None
    hints_used: int = 0  # server-counted
    max_hint_level: int = 0  # server-counted
    reward: Optional[dict[str, Any]] = None  # game layer (services/gamification.py)


class HintRequest(BaseModel):
    student_id: int = 1
    case_id: int
    hint_level: int = Field(..., ge=1, le=4)
    current_analysis: dict[str, Any] = Field(default_factory=dict)
    reasoning_text: str = ""

    @field_validator("reasoning_text")
    @classmethod
    def _trim_reasoning(cls, v: str) -> str:
        return (v or "")[:MAX_REASONING_CHARS]


class TutorChatRequest(BaseModel):
    student_id: int = 1
    case_id: Optional[int] = None
    message: str = Field(..., min_length=1, max_length=MAX_CHAT_CHARS)
    current_analysis: dict[str, Any] = Field(default_factory=dict)


class TutorMessageOut(BaseModel):
    id: int
    role: str
    message_type: str
    hint_level: Optional[int] = None
    content: str
    model_used: str
    created_at: datetime

    model_config = {"from_attributes": True}


class DiagnosticAnswerItem(BaseModel):
    question_id: str
    selected_option: str


class DiagnosticSubmitRequest(BaseModel):
    student_id: int = 1
    answers: list[DiagnosticAnswerItem]
