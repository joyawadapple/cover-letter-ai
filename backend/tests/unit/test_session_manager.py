"""Unit tests for SessionManager, SessionState, and PipelineSession."""

import asyncio
import pytest
from fastapi import HTTPException

from core.session_manager import SessionManager


class TestSessionCreation:
    def test_create_returns_pipeline_session(self):
        sm = SessionManager()
        session = sm.create()
        assert session.session_id is not None
        assert len(session.session_id) == 36  # UUID format

    def test_two_sessions_have_different_ids(self):
        sm = SessionManager()
        s1 = sm.create()
        s2 = sm.create()
        assert s1.session_id != s2.session_id

    def test_created_session_is_retrievable(self):
        sm = SessionManager()
        session = sm.create()
        assert sm.get(session.session_id) is session

    def test_initial_state_defaults(self):
        sm = SessionManager()
        session = sm.create()
        assert session.state.pipeline_status == "idle"
        assert session.state.questionnaire_complete is False
        assert session.state.cover_letter == ""
        assert session.state.initial_answers == {}
        assert session.state.followup_answers == {}
        assert session.state.research_results == []
        assert session.state.error_message is None


class TestGetAndRequire:
    def test_get_existing_session(self):
        sm = SessionManager()
        session = sm.create()
        assert sm.get(session.session_id) is session

    def test_get_nonexistent_returns_none(self):
        sm = SessionManager()
        assert sm.get("does-not-exist") is None

    def test_require_existing_returns_session(self):
        sm = SessionManager()
        session = sm.create()
        assert sm.require(session.session_id) is session

    def test_require_nonexistent_raises_404(self):
        sm = SessionManager()
        with pytest.raises(HTTPException) as exc:
            sm.require("does-not-exist")
        assert exc.value.status_code == 404

    def test_require_error_detail_contains_session_id(self):
        sm = SessionManager()
        with pytest.raises(HTTPException) as exc:
            sm.require("missing-id-123")
        assert "missing-id-123" in exc.value.detail


class TestActiveCount:
    def test_no_running_sessions(self):
        sm = SessionManager()
        sm.create()
        sm.create()
        assert sm.active_count() == 0

    def test_counts_only_running_status(self):
        sm = SessionManager()
        s1 = sm.create()
        s2 = sm.create()
        s3 = sm.create()
        s4 = sm.create()
        s1.state.pipeline_status = "running"
        s2.state.pipeline_status = "running"
        s3.state.pipeline_status = "complete"
        s4.state.pipeline_status = "idle"
        assert sm.active_count() == 2

    def test_empty_manager_returns_zero(self):
        assert SessionManager().active_count() == 0


class TestEmit:
    @pytest.mark.asyncio
    async def test_emit_puts_event_in_session_queue(self):
        sm = SessionManager()
        session = sm.create()
        await sm.emit(session.session_id, "log", {"level": "info", "message": "hello"})
        event = await asyncio.wait_for(session.event_queue.get(), timeout=1.0)
        assert event["type"] == "log"
        assert event["message"] == "hello"
        assert event["level"] == "info"

    @pytest.mark.asyncio
    async def test_emit_to_nonexistent_session_is_noop(self):
        sm = SessionManager()
        # Should not raise
        await sm.emit("nonexistent-id", "log", {"message": "test"})

    @pytest.mark.asyncio
    async def test_emit_multiple_events_ordered(self):
        sm = SessionManager()
        session = sm.create()
        for i in range(3):
            await sm.emit(session.session_id, "log", {"seq": i})
        for expected_seq in range(3):
            event = session.event_queue.get_nowait()
            assert event["seq"] == expected_seq


class TestAllMetrics:
    def test_returns_list_of_metric_dicts(self):
        sm = SessionManager()
        sm.create()
        sm.create()
        metrics = sm.all_metrics()
        assert len(metrics) == 2
        for m in metrics:
            assert "session_id" in m
            assert "total_duration_ms" in m
