"""Unit tests for StepMetrics and SessionMetrics."""

import time

import pytest

from core.metrics_tracker import SessionMetrics, StepMetrics


class TestStepMetrics:
    def test_finish_calculates_positive_duration(self):
        step = StepMetrics(step="research")
        time.sleep(0.01)
        step.finish(tokens_in=100, tokens_out=50)
        assert step.duration_ms is not None
        assert step.duration_ms >= 10

    def test_finish_stores_token_counts(self):
        step = StepMetrics(step="distillation")
        step.finish(tokens_in=200, tokens_out=400)
        assert step.tokens_in == 200
        assert step.tokens_out == 400

    def test_custom_fields_stored_via_kwargs(self):
        step = StepMetrics(step="generation")
        step.finish(tokens_in=0, tokens_out=0, word_count=420, tps=38.5)
        assert step.custom["word_count"] == 420
        assert step.custom["tps"] == 38.5

    def test_to_dict_contains_core_fields(self):
        step = StepMetrics(step="evaluation")
        step.finish(tokens_in=50, tokens_out=100)
        d = step.to_dict()
        assert d["step"] == "evaluation"
        assert "duration_ms" in d
        assert d["tokens_in"] == 50
        assert d["tokens_out"] == 100

    def test_to_dict_includes_custom_fields(self):
        step = StepMetrics(step="gen")
        step.finish(tokens_in=0, tokens_out=0, confidence=0.85)
        assert step.to_dict()["confidence"] == 0.85

    def test_duration_rounded_in_to_dict(self):
        step = StepMetrics(step="test")
        step.finish()
        d = step.to_dict()
        # duration_ms should be a number (int or float) after rounding
        assert isinstance(d["duration_ms"], (int, float))

    def test_unfinished_step_duration_is_zero(self):
        step = StepMetrics(step="pending")
        d = step.to_dict()
        assert d["duration_ms"] == 0.0


class TestSessionMetrics:
    def test_start_step_appends_and_returns(self):
        m = SessionMetrics(session_id="abc")
        step = m.start_step("research")
        assert step.step == "research"
        assert len(m.steps) == 1
        assert m.steps[0] is step

    def test_multiple_steps_ordered(self):
        m = SessionMetrics(session_id="abc")
        m.start_step("research")
        m.start_step("generation")
        m.start_step("evaluation")
        names = [s.step for s in m.steps]
        assert names == ["research", "generation", "evaluation"]

    def test_total_tokens_aggregated_across_steps(self):
        m = SessionMetrics(session_id="abc")
        m.start_step("s1").finish(tokens_in=100, tokens_out=50)
        m.start_step("s2").finish(tokens_in=200, tokens_out=100)
        assert m.total_tokens_in == 300
        assert m.total_tokens_out == 150

    def test_total_tokens_zero_for_empty(self):
        m = SessionMetrics(session_id="abc")
        assert m.total_tokens_in == 0
        assert m.total_tokens_out == 0

    def test_total_duration_increases_over_time(self):
        m = SessionMetrics(session_id="abc")
        d1 = m.total_duration_ms
        time.sleep(0.01)
        d2 = m.total_duration_ms
        assert d2 > d1

    def test_current_step_returns_last(self):
        m = SessionMetrics(session_id="abc")
        m.start_step("first")
        last = m.start_step("last")
        assert m.current_step() is last

    def test_current_step_none_when_empty(self):
        m = SessionMetrics(session_id="abc")
        assert m.current_step() is None

    def test_to_dict_serializable(self):
        m = SessionMetrics(session_id="xyz")
        m.start_step("research").finish(tokens_in=100, tokens_out=0)
        d = m.to_dict()
        assert d["session_id"] == "xyz"
        assert isinstance(d["total_duration_ms"], float)
        assert isinstance(d["total_tokens_in"], int)
        assert isinstance(d["steps"], list)
        assert len(d["steps"]) == 1

    def test_to_dict_includes_research_fields(self):
        m = SessionMetrics(session_id="abc")
        m.search_queries = 3
        m.results_found = 12
        m.results_used = 8
        m.avg_relevance_score = 0.72
        d = m.to_dict()
        assert d["search_queries"] == 3
        assert d["results_found"] == 12
        assert d["results_used"] == 8
