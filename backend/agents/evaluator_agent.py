import structlog

from core.claude_client import ClaudeClient
from models.schemas import QualityScores
from prompts.evaluator import build_evaluator_prompt

log = structlog.get_logger()


def _safe_float(value, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


async def evaluate_letter(
    claude: ClaudeClient,
    cover_letter: str,
    company_profile: dict,
    candidate_answers: dict,
    emit,
) -> QualityScores:
    word_count = len(cover_letter.split())
    await emit("log", {"level": "info", "message": f"Evaluating letter ({word_count} words) across 3 dimensions..."})

    system, messages = build_evaluator_prompt(cover_letter, company_profile, candidate_answers)
    raw = await claude.complete_json(system, messages)

    if not raw:
        await emit("log", {"level": "warn", "message": "Quality evaluation failed — using default scores"})
        return QualityScores(
            personalization_score=5.0,
            relevance_score=5.0,
            authenticity_score=5.0,
            overall_score=5.0,
        )

    scores = QualityScores(
        personalization_score=_safe_float(raw.get("personalization_score"), 5.0),
        personalization_note=raw.get("personalization_note", ""),
        relevance_score=_safe_float(raw.get("relevance_score"), 5.0),
        relevance_note=raw.get("relevance_note", ""),
        authenticity_score=_safe_float(raw.get("authenticity_score"), 5.0),
        authenticity_note=raw.get("authenticity_note", ""),
        overall_score=_safe_float(raw.get("overall_score"), 5.0),
        suggestions=raw.get("suggestions", []) if isinstance(raw.get("suggestions"), list) else [],
    )

    await emit("log", {
        "level": "ok",
        "message": (
            f"Quality scores — Personalization: {scores.personalization_score}/10, "
            f"Relevance: {scores.relevance_score}/10, "
            f"Authenticity: {scores.authenticity_score}/10 "
            f"(Overall: {scores.overall_score:.1f}/10)"
        ),
    })
    if scores.suggestions:
        await emit("log", {"level": "info", "message": f"Top suggestion: {scores.suggestions[0]}"})

    return scores
