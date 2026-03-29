"""
End-to-end tests for the full pipeline flow.

Uses httpx.AsyncClient so we can await asyncio.sleep() and let
background pipeline tasks fully complete before asserting results.

run_tavily_search is patched to return instantly (no real Tavily API calls).
The FakeClaudeClient from conftest handles all Claude calls,
so the entire pipeline completes in well under a second.
"""

import asyncio
import os
from unittest.mock import patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

os.environ.setdefault("ANTHROPIC_API_KEY", "test-sk-ant-fake-key-12345")
os.environ.setdefault("SEARCH_PROVIDER", "tavily")

from main import app
from models.schemas import ResearchResult
from routers import health, pipeline, questionnaire, sessions

# ─── Tavily stub ─────────────────────────────────────────────────────────────
# Returns one pre-built result so distillation has something to work with.

STUB_SEARCH_RESULTS = [
    ResearchResult(
        url="https://acme.com",
        title="Acme Corp — Developer Tools",
        snippet="Acme builds CI/CD and IDE plugins for developer teams worldwide.",
        source_type="website",
        relevance_score=0.9,
    )
]

async def _fake_run_tavily_search(*args, **kwargs):
    return STUB_SEARCH_RESULTS


VALID_INITIAL = {
    "full_name": "Jane Doe",
    "company_name": "Acme Corp",
    "job_title": "Software Engineer",
    "years_experience": "5",
    "top_skills": "Python, FastAPI, AWS",
    "key_achievement": "Led microservices migration reducing latency by 40%",
}

FOLLOWUP_RESPONSE = {
    "followup_questions": [
        {"key": "q1", "question": "What draws you to this role?", "context": "motivation"},
    ]
}

DISTILLATION_RESPONSE = {
    "scored_results": [{"index": 0, "relevance": 0.85}],
    "company_profile": {
        "company_description": "Acme builds developer tools",
        "industry": "Technology",
        "products_services": ["IDE plugins", "CI/CD platform"],
        "culture_signals": ["remote-first", "fast-paced"],
        "role_signals": ["Python", "distributed systems"],
        "confidence": 0.8,
        "rejection_reasons": [],
    },
}

EVALUATION_RESPONSE = {
    "personalization_score": 8,
    "personalization_note": "References company products",
    "relevance_score": 7,
    "relevance_note": "Matches role requirements",
    "authenticity_score": 9,
    "authenticity_note": "Natural voice",
    "overall_score": 8,
    "suggestions": ["Add a specific metric", "Mention their CI/CD platform"],
}

LETTER_TOKENS = [
    f"word{i} " for i in range(520)  # 520 words, within valid range [450, 650]
]


@pytest_asyncio.fixture
async def async_client(fake_claude, test_sm):
    """
    Async client with injected fakes.
    run_tavily_search is patched so tests never hit the real Tavily API.
    """
    with patch("routers.pipeline.run_tavily_search", side_effect=_fake_run_tavily_search):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            sessions.set_services(test_sm)
            questionnaire.set_services(test_sm, fake_claude)
            pipeline.set_services(test_sm, fake_claude)
            health.set_services(test_sm)
            yield client


@pytest.mark.asyncio
async def test_full_pipeline_happy_path(async_client, fake_claude, test_sm):
    """
    Full pipeline: session → questionnaire → run → result.

    Verifies the complete flow completes successfully with a letter
    and quality scores when Claude returns valid responses.
    """
    # Step 1: Create session
    resp = await async_client.post("/sessions")
    assert resp.status_code == 200
    session_id = resp.json()["session_id"]

    # Step 2: Submit initial questionnaire
    fake_claude.set_json(FOLLOWUP_RESPONSE)
    resp = await async_client.post(
        f"/questionnaire/{session_id}/submit",
        json={"phase": "initial", "answers": VALID_INITIAL},
    )
    assert resp.status_code == 200
    assert resp.json()["phase"] == "followup"

    # Step 3: Submit follow-up answers
    resp = await async_client.post(
        f"/questionnaire/{session_id}/submit",
        json={"phase": "followup", "answers": {"q1": "I love distributed systems"}},
    )
    assert resp.status_code == 200
    assert resp.json()["phase"] == "ready"

    # Step 4: Configure pipeline responses
    # Pipeline calls complete_json for: distillation, evaluation (2 total)
    # Generation calls stream()
    fake_claude.set_json(DISTILLATION_RESPONSE, EVALUATION_RESPONSE)
    fake_claude.set_stream(LETTER_TOKENS)

    # Step 5: Run pipeline
    resp = await async_client.post(
        f"/pipeline/{session_id}/run", json={"tone": "professional"}
    )
    assert resp.status_code == 202

    # Step 6: Wait for background task to complete
    await asyncio.sleep(0.5)

    # Step 7: Get result
    resp = await async_client.get(f"/pipeline/{session_id}/result")
    assert resp.status_code == 200

    data = resp.json()
    assert data["session_id"] == session_id
    assert len(data["cover_letter"]) > 0
    assert data["quality"]["overall_score"] == 8.0


@pytest.mark.asyncio
async def test_pipeline_sets_complete_status(async_client, fake_claude, test_sm):
    """Pipeline task must flip status to 'complete' when done."""
    resp = await async_client.post("/sessions")
    session_id = resp.json()["session_id"]

    fake_claude.set_json(FOLLOWUP_RESPONSE)
    await async_client.post(
        f"/questionnaire/{session_id}/submit",
        json={"phase": "initial", "answers": VALID_INITIAL},
    )
    await async_client.post(
        f"/questionnaire/{session_id}/submit",
        json={"phase": "followup", "answers": {"q1": "Motivated"}},
    )

    fake_claude.set_json(DISTILLATION_RESPONSE, EVALUATION_RESPONSE)
    fake_claude.set_stream(LETTER_TOKENS)

    await async_client.post(f"/pipeline/{session_id}/run", json={"tone": "professional"})
    await asyncio.sleep(0.5)

    session = test_sm.require(session_id)
    assert session.state.pipeline_status == "complete"


@pytest.mark.asyncio
async def test_evaluation_failure_does_not_kill_pipeline(async_client, fake_claude, test_sm):
    """
    If evaluation returns {}, the pipeline must still complete and
    deliver the letter with default scores (all 5.0), not raise an error.
    """
    resp = await async_client.post("/sessions")
    session_id = resp.json()["session_id"]

    fake_claude.set_json(FOLLOWUP_RESPONSE)
    await async_client.post(
        f"/questionnaire/{session_id}/submit",
        json={"phase": "initial", "answers": VALID_INITIAL},
    )
    await async_client.post(
        f"/questionnaire/{session_id}/submit",
        json={"phase": "followup", "answers": {"q1": "Motivated"}},
    )

    # Distillation succeeds, evaluation returns empty (simulates parse failure)
    fake_claude.set_json(DISTILLATION_RESPONSE, {})
    fake_claude.set_stream(LETTER_TOKENS)

    await async_client.post(f"/pipeline/{session_id}/run", json={"tone": "professional"})
    await asyncio.sleep(0.5)

    resp = await async_client.get(f"/pipeline/{session_id}/result")
    assert resp.status_code == 200
    data = resp.json()
    # Letter was still generated
    assert len(data["cover_letter"]) > 0


@pytest.mark.asyncio
async def test_regenerate_reuses_research(async_client, fake_claude, test_sm):
    """
    Regenerate must skip the research/distillation step and only
    re-run generation + evaluation.
    """
    resp = await async_client.post("/sessions")
    session_id = resp.json()["session_id"]

    fake_claude.set_json(FOLLOWUP_RESPONSE)
    await async_client.post(
        f"/questionnaire/{session_id}/submit",
        json={"phase": "initial", "answers": VALID_INITIAL},
    )
    await async_client.post(
        f"/questionnaire/{session_id}/submit",
        json={"phase": "followup", "answers": {"q1": "Motivated"}},
    )

    # First run
    fake_claude.set_json(DISTILLATION_RESPONSE, EVALUATION_RESPONSE)
    fake_claude.set_stream(LETTER_TOKENS)
    await async_client.post(f"/pipeline/{session_id}/run", json={"tone": "professional"})
    await asyncio.sleep(0.5)

    # Regenerate — should only call generation + evaluation (no distillation)
    fake_claude.set_json(EVALUATION_RESPONSE)  # only evaluation
    fake_claude.set_stream(LETTER_TOKENS)

    resp = await async_client.post(
        f"/pipeline/{session_id}/regenerate", json={"tone": "confident"}
    )
    assert resp.status_code == 202
    await asyncio.sleep(0.5)

    resp = await async_client.get(f"/pipeline/{session_id}/result")
    assert resp.status_code == 200
    assert len(resp.json()["cover_letter"]) > 0


@pytest.mark.asyncio
async def test_pipeline_events_emitted_to_queue(async_client, fake_claude, test_sm):
    """
    After pipeline completion, the session's event queue should contain
    the complete and quality_result events.
    """
    resp = await async_client.post("/sessions")
    session_id = resp.json()["session_id"]

    fake_claude.set_json(FOLLOWUP_RESPONSE)
    await async_client.post(
        f"/questionnaire/{session_id}/submit",
        json={"phase": "initial", "answers": VALID_INITIAL},
    )
    await async_client.post(
        f"/questionnaire/{session_id}/submit",
        json={"phase": "followup", "answers": {"q1": "Motivated"}},
    )

    fake_claude.set_json(DISTILLATION_RESPONSE, EVALUATION_RESPONSE)
    fake_claude.set_stream(LETTER_TOKENS)

    await async_client.post(f"/pipeline/{session_id}/run", json={"tone": "professional"})
    await asyncio.sleep(0.5)

    # Drain the event queue and collect event types
    session = test_sm.require(session_id)
    event_types = []
    while not session.event_queue.empty():
        event = session.event_queue.get_nowait()
        event_types.append(event.get("type"))

    assert "complete" in event_types
    assert "quality_result" in event_types
    # Letter tokens emitted
    assert "letter_token" in event_types
