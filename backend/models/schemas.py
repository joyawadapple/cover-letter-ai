from typing import Any
from pydantic import BaseModel, Field, field_validator


# ─── Session ────────────────────────────────────────────────────────────────

class SessionCreateResponse(BaseModel):
    session_id: str


# ─── Questionnaire ──────────────────────────────────────────────────────────

class Question(BaseModel):
    key: str
    label: str
    placeholder: str = ""
    required: bool = True
    input_type: str = "text"  # text | textarea | number


class QuestionnaireResponse(BaseModel):
    phase: str  # "initial"
    questions: list[Question]


class SubmitAnswersRequest(BaseModel):
    phase: str  # "initial" | "followup"
    answers: dict[str, str]

    @field_validator("answers")
    @classmethod
    def validate_answer_lengths(cls, v: dict[str, str]) -> dict[str, str]:
        for key, value in v.items():
            if len(value) > 2000:
                raise ValueError(f"Answer '{key}' exceeds 2000 characters ({len(value)} chars)")
        return v


class FollowUpQuestion(BaseModel):
    key: str
    question: str
    context: str = ""  # why this question is being asked


class SubmitAnswersResponse(BaseModel):
    phase: str  # "followup" | "ready"
    followup_questions: list[FollowUpQuestion] = []
    message: str = ""


# ─── Research ───────────────────────────────────────────────────────────────

class ResearchResult(BaseModel):
    url: str
    title: str
    snippet: str
    source_type: str  # "search" | "website"
    relevance_score: float = 0.0


class CompanyProfile(BaseModel):
    company_description: str = ""
    industry: str = ""
    products_services: list[str] = []
    culture_signals: list[str] = []
    role_signals: list[str] = []
    confidence: float = 0.0
    sources_used: int = 0
    sources_rejected: int = 0
    rejection_reasons: list[str] = []

    @field_validator("confidence")
    @classmethod
    def clamp_confidence(cls, v: float) -> float:
        return max(0.0, min(1.0, v))


# ─── Quality ────────────────────────────────────────────────────────────────

class QualityScores(BaseModel):
    personalization_score: float
    personalization_note: str = ""
    relevance_score: float
    relevance_note: str = ""
    authenticity_score: float
    authenticity_note: str = ""
    overall_score: float
    suggestions: list[str] = Field(default_factory=list, max_length=5)

    @field_validator("personalization_score", "relevance_score", "authenticity_score", "overall_score")
    @classmethod
    def clamp_score(cls, v: float) -> float:
        return max(0.0, min(10.0, v))


# ─── Pipeline run / result ──────────────────────────────────────────────────

class RunPipelineRequest(BaseModel):
    tone: str = Field(default="professional", pattern="^(professional|confident|conversational)$")


class RegenerateRequest(BaseModel):
    tone: str = Field(default="professional", pattern="^(professional|confident|conversational)$")


class StepMetricsSummary(BaseModel):
    step: str
    duration_ms: float
    tokens_in: int
    tokens_out: int
    extra: dict[str, Any] = {}


class PipelineResult(BaseModel):
    session_id: str
    cover_letter: str
    quality: QualityScores | None
    company_profile: CompanyProfile
    metrics: dict[str, Any]


# ─── Health ─────────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status: str
    active_sessions: int


class MetricsResponse(BaseModel):
    total_sessions: int
    active_sessions: int
    all_session_metrics: list[dict[str, Any]]
