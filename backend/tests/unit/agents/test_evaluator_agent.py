"""
Unit tests for evaluator_agent.

Tests cover:
  - _safe_float: converts any value to float with a default fallback
  - evaluate_letter: score extraction, default-on-empty, clamping, coercion
"""

import pytest

from agents.evaluator_agent import _safe_float


SAMPLE_LETTER = "Dear Hiring Manager,\n\n" + "I am excited to apply. " * 50


# ─── _safe_float ──────────────────────────────────────────────────────────────

class TestSafeFloat:
    def test_valid_float_string(self):
        assert _safe_float("8.5", 5.0) == 8.5

    def test_valid_integer_string(self):
        assert _safe_float("7", 5.0) == 7.0

    def test_valid_int(self):
        assert _safe_float(9, 5.0) == 9.0

    def test_valid_float(self):
        assert _safe_float(7.3, 5.0) == 7.3

    def test_zero_is_valid_not_default(self):
        assert _safe_float(0, 5.0) == 0.0

    def test_none_returns_default(self):
        assert _safe_float(None, 5.0) == 5.0

    def test_non_numeric_string_returns_default(self):
        assert _safe_float("N/A", 5.0) == 5.0

    def test_empty_string_returns_default(self):
        assert _safe_float("", 5.0) == 5.0

    def test_text_label_returns_default(self):
        assert _safe_float("high", 5.0) == 5.0

    def test_list_returns_default(self):
        assert _safe_float([8, 9], 5.0) == 5.0

    def test_custom_default_used(self):
        assert _safe_float("bad", 3.0) == 3.0

    def test_custom_default_zero(self):
        assert _safe_float("bad", 0.0) == 0.0


# ─── evaluate_letter ──────────────────────────────────────────────────────────

async def _noop_emit(event_type, data):
    pass


class TestEvaluateLetter:
    @pytest.mark.asyncio
    async def test_valid_response_builds_scores(self, fake_claude):
        fake_claude.set_json({
            "personalization_score": 8,
            "personalization_note": "Mentions company values",
            "relevance_score": 7,
            "relevance_note": "Relevant experience",
            "authenticity_score": 9,
            "authenticity_note": "Natural voice",
            "overall_score": 8,
            "suggestions": ["Add metrics", "Be more specific"],
        })

        from agents.evaluator_agent import evaluate_letter
        scores = await evaluate_letter(fake_claude, SAMPLE_LETTER, {}, {}, _noop_emit)

        assert scores.personalization_score == 8.0
        assert scores.relevance_score == 7.0
        assert scores.authenticity_score == 9.0
        assert scores.overall_score == 8.0
        assert scores.personalization_note == "Mentions company values"
        assert len(scores.suggestions) == 2

    @pytest.mark.asyncio
    async def test_empty_llm_response_returns_all_fives(self, fake_claude):
        fake_claude.set_json({})

        from agents.evaluator_agent import evaluate_letter
        scores = await evaluate_letter(fake_claude, SAMPLE_LETTER, {}, {}, _noop_emit)

        assert scores.personalization_score == 5.0
        assert scores.relevance_score == 5.0
        assert scores.authenticity_score == 5.0
        assert scores.overall_score == 5.0

    @pytest.mark.asyncio
    async def test_non_numeric_scores_default_to_five(self, fake_claude):
        fake_claude.set_json({
            "personalization_score": "N/A",
            "relevance_score": "high",
            "authenticity_score": None,
            "overall_score": "good",
        })

        from agents.evaluator_agent import evaluate_letter
        scores = await evaluate_letter(fake_claude, SAMPLE_LETTER, {}, {}, _noop_emit)

        assert scores.personalization_score == 5.0
        assert scores.relevance_score == 5.0
        assert scores.authenticity_score == 5.0
        assert scores.overall_score == 5.0

    @pytest.mark.asyncio
    async def test_scores_above_ten_clamped_by_schema(self, fake_claude):
        fake_claude.set_json({
            "personalization_score": 15,
            "relevance_score": 100,
            "authenticity_score": -3,
            "overall_score": 11,
        })

        from agents.evaluator_agent import evaluate_letter
        scores = await evaluate_letter(fake_claude, SAMPLE_LETTER, {}, {}, _noop_emit)

        assert scores.personalization_score == 10.0
        assert scores.relevance_score == 10.0
        assert scores.authenticity_score == 0.0
        assert scores.overall_score == 10.0

    @pytest.mark.asyncio
    async def test_suggestions_as_string_coerced_to_empty_list(self, fake_claude):
        fake_claude.set_json({
            "personalization_score": 7,
            "relevance_score": 7,
            "authenticity_score": 7,
            "overall_score": 7,
            "suggestions": "Use more concrete examples",  # wrong type
        })

        from agents.evaluator_agent import evaluate_letter
        scores = await evaluate_letter(fake_claude, SAMPLE_LETTER, {}, {}, _noop_emit)

        assert scores.suggestions == []

    @pytest.mark.asyncio
    async def test_partial_response_fills_missing_with_defaults(self, fake_claude):
        # Only some scores provided
        fake_claude.set_json({
            "personalization_score": 9,
            "overall_score": 8,
            # relevance and authenticity missing
        })

        from agents.evaluator_agent import evaluate_letter
        scores = await evaluate_letter(fake_claude, SAMPLE_LETTER, {}, {}, _noop_emit)

        assert scores.personalization_score == 9.0
        assert scores.relevance_score == 5.0    # default
        assert scores.authenticity_score == 5.0  # default
        assert scores.overall_score == 8.0

    @pytest.mark.asyncio
    async def test_emits_log_events(self, fake_claude):
        fake_claude.set_json({
            "personalization_score": 8,
            "relevance_score": 8,
            "authenticity_score": 8,
            "overall_score": 8,
        })

        events = []
        async def emit(event_type, data):
            events.append((event_type, data))

        from agents.evaluator_agent import evaluate_letter
        await evaluate_letter(fake_claude, SAMPLE_LETTER, {}, {}, emit)

        log_events = [e for e in events if e[0] == "log"]
        assert len(log_events) >= 1
        # Should have an "ok" level event with scores
        ok_events = [e for e in log_events if e[1].get("level") == "ok"]
        assert len(ok_events) >= 1
