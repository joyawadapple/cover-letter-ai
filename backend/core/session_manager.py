import asyncio
import uuid
from dataclasses import dataclass, field
from typing import Any

import structlog
from fastapi import HTTPException

from core.metrics_tracker import SessionMetrics

log = structlog.get_logger()


@dataclass
class SessionState:
    session_id: str
    # Questionnaire data
    initial_answers: dict[str, Any] = field(default_factory=dict)
    followup_questions: list[str] = field(default_factory=list)
    followup_answers: dict[str, str] = field(default_factory=dict)
    questionnaire_complete: bool = False
    # Research data
    research_results: list[dict] = field(default_factory=list)
    company_profile: dict[str, Any] = field(default_factory=dict)
    # Generation
    cover_letter: str = ""
    tone: str = "professional"
    # Quality
    quality_scores: dict[str, Any] = field(default_factory=dict)
    # Status
    pipeline_status: str = "idle"  # idle | running | complete | error
    error_message: str | None = None


@dataclass
class PipelineSession:
    session_id: str
    state: SessionState
    event_queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    pipeline_task: asyncio.Task | None = None
    metrics: SessionMetrics = field(default_factory=lambda: SessionMetrics(session_id=""))

    def __post_init__(self):
        self.metrics = SessionMetrics(session_id=self.session_id)


class SessionManager:
    def __init__(self):
        self._sessions: dict[str, PipelineSession] = {}

    def create(self) -> PipelineSession:
        session_id = str(uuid.uuid4())
        state = SessionState(session_id=session_id)
        session = PipelineSession(session_id=session_id, state=state)
        self._sessions[session_id] = session
        log.info("session_created", session_id=session_id)
        return session

    def get(self, session_id: str) -> PipelineSession | None:
        return self._sessions.get(session_id)

    def require(self, session_id: str) -> PipelineSession:
        session = self.get(session_id)
        if session is None:
            raise HTTPException(status_code=404, detail=f"Session not found: {session_id}")
        return session

    async def emit(self, session_id: str, event_type: str, data: dict[str, Any]):
        session = self.get(session_id)
        if session:
            await session.event_queue.put({"type": event_type, **data})

    def all_metrics(self) -> list[dict]:
        return [s.metrics.to_dict() for s in self._sessions.values()]

    def active_count(self) -> int:
        return sum(
            1 for s in self._sessions.values()
            if s.state.pipeline_status == "running"
        )


session_manager = SessionManager()
