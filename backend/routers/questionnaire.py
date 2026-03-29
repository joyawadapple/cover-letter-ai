from fastapi import APIRouter, HTTPException

from agents.questionnaire_agent import INITIAL_QUESTIONS, generate_followup_questions
from core.claude_client import ClaudeClient
from core.session_manager import SessionManager
from models.schemas import (
    Question,
    QuestionnaireResponse,
    SubmitAnswersRequest,
    SubmitAnswersResponse,
)

router = APIRouter(prefix="/questionnaire", tags=["questionnaire"])

_session_manager: SessionManager | None = None
_claude: ClaudeClient | None = None

_REQUIRED_INITIAL_FIELDS = {"company_name", "job_title", "key_achievement"}


def set_services(session_manager: SessionManager, claude: ClaudeClient):
    global _session_manager, _claude
    _session_manager = session_manager
    _claude = claude


@router.get("/{session_id}", response_model=QuestionnaireResponse)
async def get_questionnaire(session_id: str):
    _session_manager.require(session_id)
    return QuestionnaireResponse(
        phase="initial",
        questions=[Question(**q) for q in INITIAL_QUESTIONS],
    )


@router.post("/{session_id}/submit", response_model=SubmitAnswersResponse)
async def submit_answers(session_id: str, body: SubmitAnswersRequest):
    session = _session_manager.require(session_id)

    if body.phase == "initial":
        missing = [f for f in _REQUIRED_INITIAL_FIELDS if not body.answers.get(f, "").strip()]
        if missing:
            raise HTTPException(
                status_code=422,
                detail=f"Required fields missing or empty: {', '.join(sorted(missing))}",
            )

        years_raw = body.answers.get("years_experience", "0").strip()
        try:
            years = int(float(years_raw))
            if years < 0:
                raise ValueError
            body.answers["years_experience"] = str(max(years, 0))
        except ValueError:
            raise HTTPException(status_code=422, detail="years_experience must be a non-negative number")

        session.state.initial_answers = body.answers

        # Generate AI follow-up questions
        followups = await generate_followup_questions(_claude, body.answers)
        session.state.followup_questions = [q.question for q in followups]

        return SubmitAnswersResponse(
            phase="followup",
            followup_questions=followups,
            message="Please answer these follow-up questions to personalise your letter.",
        )

    elif body.phase == "followup":
        session.state.followup_answers = body.answers
        session.state.questionnaire_complete = True
        return SubmitAnswersResponse(
            phase="ready",
            message="Great! Your profile is complete. Ready to generate your cover letter.",
        )

    raise HTTPException(status_code=400, detail=f"Unknown phase: {body.phase}")
