"""
Shared test fixtures for backend.

FakeClaudeClient is a lightweight test double that lets tests configure
exact responses without hitting the Anthropic API. Services are injected
into FastAPI routers after the lifespan runs so the real ClaudeClient
(created during startup) is replaced with the fake.
"""

import os

# Must be set before any local imports so pydantic-settings can resolve it.
os.environ.setdefault("ANTHROPIC_API_KEY", "test-sk-ant-fake-key-12345")
os.environ.setdefault("SEARCH_PROVIDER", "tavily")

from typing import AsyncIterator

import pytest
from fastapi.testclient import TestClient

from core.session_manager import SessionManager
from main import app
from routers import health, pipeline, questionnaire, sessions


# ─── Test double ─────────────────────────────────────────────────────────────

class FakeClaudeClient:
    """
    Controllable test double for ClaudeClient.

    Usage:
        fake.complete_response = "some text"
        fake.set_json({"key": "val"})                   # single response
        fake.set_json({"a": 1}, {"b": 2}, {"c": 3})    # one per call
        fake.set_stream(["token1 ", "token2 "])         # single stream
        fake.set_stream(["short "] * 50, ["word "] * 400)  # retry scenario
    """

    def __init__(self):
        self.model_fast = "claude-haiku-test"
        self.model_quality = "claude-sonnet-test"
        self._last_usage = {"input_tokens": 100, "output_tokens": 50}

        self.complete_response: str = ""

        # JSON responses: one per call, last entry reused when exhausted
        self._json_responses: list[dict] = [{}]
        self._json_call_idx: int = 0

        # Stream responses: one list of tokens per call, last reused
        self._stream_responses: list[list[str]] = [[]]
        self._stream_call_idx: int = 0

    def set_json(self, *responses: dict) -> None:
        self._json_responses = list(responses)
        self._json_call_idx = 0

    def set_stream(self, *token_lists: list[str]) -> None:
        self._stream_responses = list(token_lists)
        self._stream_call_idx = 0

    async def complete(self, system, messages, model=None, max_tokens=2048) -> str:
        return self.complete_response

    async def complete_json(self, system, messages, model=None, max_tokens=2048) -> dict:
        idx = min(self._json_call_idx, len(self._json_responses) - 1)
        resp = self._json_responses[idx]
        self._json_call_idx += 1
        return resp

    async def stream(self, system, messages, max_tokens=2000) -> AsyncIterator[str]:
        idx = min(self._stream_call_idx, len(self._stream_responses) - 1)
        tokens = self._stream_responses[idx]
        self._stream_call_idx += 1
        for token in tokens:
            yield token

    @property
    def last_usage(self) -> dict:
        return self._last_usage.copy()

    @staticmethod
    def safe_parse_json(text: str) -> dict:
        from core.claude_client import ClaudeClient
        return ClaudeClient.safe_parse_json(text)


# ─── Reusable emit helper ────────────────────────────────────────────────────

async def noop_emit(event_type: str, data: dict) -> None:
    """Discards all events — for agent unit tests that don't check SSE output."""
    pass


async def collecting_emit(events: list) -> callable:
    """Returns an emit function that appends (type, data) to `events`."""
    async def _emit(event_type: str, data: dict) -> None:
        events.append((event_type, data))
    return _emit


# ─── Fixtures ────────────────────────────────────────────────────────────────

@pytest.fixture
def fake_claude() -> FakeClaudeClient:
    return FakeClaudeClient()


@pytest.fixture
def test_sm() -> SessionManager:
    """Fresh SessionManager per test, isolated from the global singleton."""
    return SessionManager()


@pytest.fixture
def client(fake_claude: FakeClaudeClient, test_sm: SessionManager):
    """
    Synchronous TestClient with fake services.

    The FastAPI lifespan creates a real ClaudeClient during startup.
    We override all router-level service references immediately after
    the lifespan completes so every request in the test uses fakes.
    """
    with TestClient(app, raise_server_exceptions=True) as c:
        sessions.set_services(test_sm)
        questionnaire.set_services(test_sm, fake_claude)
        pipeline.set_services(test_sm, fake_claude)
        health.set_services(test_sm)
        yield c


@pytest.fixture
def session_id(client) -> str:
    resp = client.post("/sessions")
    assert resp.status_code == 200
    return resp.json()["session_id"]


VALID_INITIAL_ANSWERS = {
    "full_name": "Jane Doe",
    "company_name": "Acme Corp",
    "job_title": "Software Engineer",
    "years_experience": "5",
    "top_skills": "Python, FastAPI, AWS",
    "key_achievement": "Led migration to microservices cutting latency by 40%",
}

FOLLOWUP_QUESTION_RESPONSE = {
    "followup_questions": [
        {"key": "q1", "question": "What draws you to this specific role?", "context": "motivation"},
    ]
}


@pytest.fixture
def ready_session(client, session_id, fake_claude) -> str:
    """Session with questionnaire complete — ready to run pipeline."""
    fake_claude.set_json(FOLLOWUP_QUESTION_RESPONSE)
    client.post(
        f"/questionnaire/{session_id}/submit",
        json={"phase": "initial", "answers": VALID_INITIAL_ANSWERS},
    )
    client.post(
        f"/questionnaire/{session_id}/submit",
        json={"phase": "followup", "answers": {"q1": "I love distributed systems"}},
    )
    return session_id
