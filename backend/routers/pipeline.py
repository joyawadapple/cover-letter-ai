import asyncio
import json

import structlog
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from sse_starlette.sse import EventSourceResponse

from agents.claude_search_agent import run_claude_search
from agents.distillation_agent import distill_context
from agents.evaluator_agent import evaluate_letter
from agents.generation_agent import generate_cover_letter
from agents.tavily_search_agent import run_tavily_search
from core.claude_client import ClaudeClient
from core.config import settings
from core.session_manager import SessionManager
from models.schemas import (
    PipelineResult,
    RegenerateRequest,
    RunPipelineRequest,
)

log = structlog.get_logger()
router = APIRouter(prefix="/pipeline", tags=["pipeline"])

_session_manager: SessionManager | None = None
_claude: ClaudeClient | None = None


def set_services(session_manager: SessionManager, claude: ClaudeClient):
    global _session_manager, _claude
    _session_manager = session_manager
    _claude = claude


# ─── Pipeline orchestrator ──────────────────────────────────────────────────

async def _run_pipeline(session_id: str, tone: str, reuse_research: bool = False):
    session = _session_manager.get(session_id)
    if not session:
        return

    state = session.state
    metrics = session.metrics
    state.pipeline_status = "running"

    async def emit(event_type: str, data: dict):
        await _session_manager.emit(session_id, event_type, data)

    try:
        # ── Step: Research + Distillation ────────────────────────────────────
        if not reuse_research:
            company_name = state.initial_answers.get("company_name", "")
            job_title = state.initial_answers.get("job_title", "")
            company_url = state.initial_answers.get("company_url") or None

            if settings.search_provider == "claude":
                # ── Claude web search (combined research + distillation) ──────
                await emit("log", {"level": "info", "message": "Search provider: Claude web search"})
                await emit("step_start", {"step": "research", "message": "Searching the web with Claude..."})
                step_m = metrics.start_step("research")

                company_profile = await run_claude_search(
                    _claude, company_name, job_title, company_url, emit
                )
                state.research_results = []
                state.company_profile = company_profile.model_dump()
                metrics.results_found = company_profile.sources_used

                usage = _claude.last_usage
                step_m.finish(tokens_in=usage.get("input_tokens", 0), tokens_out=usage.get("output_tokens", 0))
                await emit("step_complete", {
                    "step": "research",
                    "duration_ms": step_m.duration_ms,
                    "metadata": {"results_found": company_profile.sources_used},
                })
                await emit("metrics_update", {
                    "step": "research",
                    "tokens_in": usage.get("input_tokens", 0),
                    "tokens_out": usage.get("output_tokens", 0),
                    "latency_ms": step_m.duration_ms,
                })

                # Distillation is done inside Claude search — emit instant complete
                await emit("step_start", {"step": "distillation", "message": "Context distilled by Claude search"})
                step_m_d = metrics.start_step("distillation")
                step_m_d.finish(tokens_in=0, tokens_out=0)
                await emit("step_complete", {
                    "step": "distillation",
                    "duration_ms": step_m_d.duration_ms,
                    "metadata": {
                        "sources_used": company_profile.sources_used,
                        "confidence": company_profile.confidence,
                    },
                })
                await emit("metrics_update", {
                    "step": "distillation",
                    "tokens_in": 0,
                    "tokens_out": 0,
                    "latency_ms": step_m_d.duration_ms,
                    "confidence": round(company_profile.confidence, 2),
                })

            else:
                # ── Tavily search ─────────────────────────────────────────────
                await emit("log", {"level": "info", "message": "Search provider: Tavily"})
                await emit("step_start", {"step": "research", "message": "Gathering company intelligence..."})
                step_m = metrics.start_step("research")
                raw_results = await run_tavily_search(
                    settings.tavily_api_key, company_name, job_title, company_url, emit
                )

            # ── Shared: finish research step + run distillation ───────────────
            state.research_results = [r.model_dump() for r in raw_results]
            metrics.results_found = len(raw_results)

            step_m.finish(tokens_in=0, tokens_out=0, results_found=len(raw_results))
            await emit("step_complete", {
                "step": "research",
                "duration_ms": step_m.duration_ms,
                "metadata": {"results_found": len(raw_results)},
            })
            await emit("metrics_update", {
                "step": "research",
                "tokens_in": 0,
                "tokens_out": 0,
                "latency_ms": step_m.duration_ms,
                "results_found": len(raw_results),
            })

            await emit("step_start", {"step": "distillation", "message": "Scoring and distilling company context..."})
            step_m = metrics.start_step("distillation")

            from models.schemas import ResearchResult
            results_objs = [ResearchResult(**r) for r in state.research_results]
            if results_objs:
                company_profile = await distill_context(
                    _claude, results_objs, company_name, job_title, emit,
                )
            else:
                await emit("log", {"level": "warn", "message": "No Tavily results — falling back to Claude web search for company context"})
                try:
                    company_profile = await run_claude_search(_claude, company_name, job_title, company_url, emit)
                except Exception as fallback_exc:
                    log.warning("claude_search_fallback_failed", error=str(fallback_exc))
                    from models.schemas import CompanyProfile
                    company_profile = CompanyProfile()
            state.company_profile = company_profile.model_dump()
            metrics.results_used = company_profile.sources_used
            metrics.avg_relevance_score = (
                company_profile.sources_used / max(len(results_objs), 1)
            )

            usage = _claude.last_usage
            step_m.finish(
                tokens_in=usage.get("input_tokens", 0),
                tokens_out=usage.get("output_tokens", 0),
                confidence=company_profile.confidence,
            )
            await emit("step_complete", {
                "step": "distillation",
                "duration_ms": step_m.duration_ms,
                "metadata": {
                    "sources_used": company_profile.sources_used,
                    "confidence": company_profile.confidence,
                },
            })
            await emit("metrics_update", {
                "step": "distillation",
                "tokens_in": usage.get("input_tokens", 0),
                "tokens_out": usage.get("output_tokens", 0),
                "latency_ms": step_m.duration_ms,
                "confidence": round(company_profile.confidence, 2),
            })

            # ── context_result emitted for both providers ─────────────────────
            await emit("context_result", {
                "confidence": round(company_profile.confidence, 2),
                "sources_used": company_profile.sources_used,
                "sources_rejected": company_profile.sources_rejected,
                "rejection_reasons": company_profile.rejection_reasons,
                "products_services": company_profile.products_services,
                "culture_signals": company_profile.culture_signals,
                "role_signals": company_profile.role_signals,
                "company_description": company_profile.company_description,
                "industry": company_profile.industry,
            })

        # ── Step: Generation ─────────────────────────────────────────────────
        await emit("step_start", {"step": "generation", "message": "Writing your cover letter..."})
        step_m = metrics.start_step("generation")

        from models.schemas import CompanyProfile
        profile_obj = CompanyProfile(**state.company_profile) if state.company_profile else CompanyProfile()

        letter, gen_meta = await generate_cover_letter(
            _claude,
            state.initial_answers,
            state.followup_answers,
            profile_obj,
            tone,
            emit,
        )
        state.cover_letter = letter
        state.tone = tone
        metrics.letter_word_count = gen_meta["word_count"]
        metrics.streaming_tps = gen_meta["tps"]

        step_m.finish(
            tokens_in=gen_meta.get("input_tokens", 0),
            tokens_out=gen_meta.get("output_tokens", 0),
            word_count=gen_meta["word_count"],
        )
        await emit("step_complete", {
            "step": "generation",
            "duration_ms": step_m.duration_ms,
            "metadata": {"word_count": gen_meta["word_count"]},
        })
        await emit("metrics_update", {
            "step": "generation",
            "tokens_in": gen_meta.get("input_tokens", 0),
            "tokens_out": gen_meta.get("output_tokens", 0),
            "latency_ms": step_m.duration_ms,
            "word_count": gen_meta["word_count"],
            "tps": gen_meta["tps"],
        })

        # ── Step: Evaluation ─────────────────────────────────────────────────
        await emit("step_start", {"step": "evaluation", "message": "Evaluating cover letter quality..."})
        step_m = metrics.start_step("evaluation")

        all_answers = {**state.initial_answers, **state.followup_answers}
        try:
            quality = await evaluate_letter(
                _claude,
                state.cover_letter,
                state.company_profile,
                all_answers,
                emit,
            )
        except Exception as eval_exc:
            log.warning("evaluation_failed_using_defaults", session_id=session_id, error=str(eval_exc))
            await emit("log", {
                "level": "warn",
                "message": "Quality evaluation failed — cover letter saved, using default scores",
            })
            from models.schemas import QualityScores
            quality = QualityScores(
                personalization_score=5.0,
                relevance_score=5.0,
                authenticity_score=5.0,
                overall_score=5.0,
            )

        state.quality_scores = quality.model_dump()
        metrics.quality_overall = quality.overall_score

        usage = _claude.last_usage
        step_m.finish(
            tokens_in=usage.get("input_tokens", 0),
            tokens_out=usage.get("output_tokens", 0),
        )
        await emit("step_complete", {
            "step": "evaluation",
            "duration_ms": step_m.duration_ms,
            "metadata": {"overall_score": quality.overall_score},
        })
        await emit("metrics_update", {
            "step": "evaluation",
            "tokens_in": usage.get("input_tokens", 0),
            "tokens_out": usage.get("output_tokens", 0),
            "latency_ms": step_m.duration_ms,
        })

        # ── Complete ─────────────────────────────────────────────────────────
        await emit("quality_result", {
            "personalization": quality.personalization_score,
            "personalization_note": quality.personalization_note,
            "relevance": quality.relevance_score,
            "relevance_note": quality.relevance_note,
            "authenticity": quality.authenticity_score,
            "authenticity_note": quality.authenticity_note,
            "overall": quality.overall_score,
            "suggestions": quality.suggestions,
        })
        await emit("complete", {
            "total_tokens": metrics.total_tokens_in + metrics.total_tokens_out,
            "total_duration_ms": round(metrics.total_duration_ms, 1),
            "word_count": metrics.letter_word_count,
        })
        state.pipeline_status = "complete"

    except asyncio.CancelledError:
        log.info("pipeline_cancelled", session_id=session_id)
        state.pipeline_status = "idle"
    except Exception as exc:
        log.exception("pipeline_error", session_id=session_id, error=str(exc))
        state.pipeline_status = "error"
        state.error_message = str(exc)
        await emit("error", {"step": "pipeline", "message": str(exc)})
        await emit("complete", {"error": True})


# ─── Endpoints ───────────────────────────────────────────────────────────────

@router.post("/{session_id}/run", status_code=202)
async def run_pipeline(session_id: str, body: RunPipelineRequest):
    session = _session_manager.require(session_id)

    if not session.state.questionnaire_complete:
        raise HTTPException(status_code=400, detail="Questionnaire not complete")

    if settings.search_provider == "tavily" and not settings.tavily_api_key:
        raise HTTPException(
            status_code=400,
            detail="TAVILY_API_KEY is not configured. Set it in backend/.env or switch SEARCH_PROVIDER to 'claude'.",
        )

    if session.state.pipeline_status == "running":
        raise HTTPException(status_code=409, detail="Pipeline already running")

    # Reset letter + quality (not research) for clean run
    session.state.cover_letter = ""
    session.state.quality_scores = {}

    task = asyncio.create_task(_run_pipeline(session_id, body.tone, reuse_research=False))
    session.pipeline_task = task
    return {"status": "started", "session_id": session_id}


@router.get("/{session_id}/stream")
async def stream_pipeline(session_id: str):
    session = _session_manager.require(session_id)

    async def event_generator():
        while True:
            try:
                event = await asyncio.wait_for(
                    session.event_queue.get(),
                    timeout=25.0,
                )
                yield {"data": json.dumps(event)}
                if event.get("type") in ("complete", "error"):
                    break
            except asyncio.TimeoutError:
                yield {"data": json.dumps({"type": "ping"})}
            except asyncio.CancelledError:
                break

    return EventSourceResponse(event_generator())


@router.get("/{session_id}/result", response_model=PipelineResult)
async def get_result(session_id: str):
    session = _session_manager.require(session_id)

    if session.state.pipeline_status not in ("complete", "error"):
        raise HTTPException(status_code=202, detail="Pipeline not complete yet")

    from models.schemas import CompanyProfile, QualityScores
    return PipelineResult(
        session_id=session_id,
        cover_letter=session.state.cover_letter,
        quality=QualityScores(**session.state.quality_scores) if session.state.quality_scores else None,
        company_profile=CompanyProfile(**session.state.company_profile) if session.state.company_profile else CompanyProfile(),
        metrics=session.metrics.to_dict(),
    )


@router.post("/{session_id}/regenerate", status_code=202)
async def regenerate(session_id: str, body: RegenerateRequest):
    session = _session_manager.require(session_id)

    if session.state.pipeline_status == "running":
        raise HTTPException(status_code=409, detail="Pipeline already running")

    if not session.state.research_results and not session.state.company_profile:
        raise HTTPException(status_code=400, detail="No research data to reuse — run the full pipeline first")

    # Reset only generation outputs
    session.state.cover_letter = ""
    session.state.quality_scores = {}
    session.state.pipeline_status = "idle"
    # Clear old SSE queue
    while not session.event_queue.empty():
        session.event_queue.get_nowait()

    task = asyncio.create_task(_run_pipeline(session_id, body.tone, reuse_research=True))
    session.pipeline_task = task
    return {"status": "regenerating", "session_id": session_id, "tone": body.tone}
