"""
Unit tests for distillation_agent.

Tests cover:
  - Empty results → zero-confidence fallback profile
  - Empty LLM response → fallback profile
  - Source used/rejected counting
  - Relevance score clamping to [0, 1]
  - Out-of-bounds index in scored_results is silently ignored
  - Profile fields extracted from LLM response
  - Low-confidence warning emitted
"""

import pytest

from models.schemas import ResearchResult


def _make_result(
    url: str = "https://acme.com",
    title: str = "Acme",
    snippet: str = "Acme Corp is a leading tech firm",
    source_type: str = "search",
) -> ResearchResult:
    return ResearchResult(url=url, title=title, snippet=snippet, source_type=source_type)


async def _noop_emit(event_type, data):
    pass


class TestDistillContextEmptyInput:
    @pytest.mark.asyncio
    async def test_empty_results_returns_zero_confidence(self, fake_claude):
        from agents.distillation_agent import distill_context

        profile = await distill_context(fake_claude, [], "Acme", "Engineer", _noop_emit)

        assert profile.confidence == 0.0
        assert profile.sources_used == 0
        assert profile.company_description == ""

    @pytest.mark.asyncio
    async def test_empty_results_emits_warning(self, fake_claude):
        from agents.distillation_agent import distill_context

        events = []
        async def emit(event_type, data):
            events.append((event_type, data))

        await distill_context(fake_claude, [], "Acme", "Engineer", emit)

        warn_logs = [
            e for e in events
            if e[0] == "log" and e[1].get("level") == "warn"
        ]
        assert len(warn_logs) >= 1

    @pytest.mark.asyncio
    async def test_empty_llm_response_returns_fallback(self, fake_claude):
        from agents.distillation_agent import distill_context

        fake_claude.set_json({})
        results = [_make_result()]

        profile = await distill_context(fake_claude, results, "Acme", "Engineer", _noop_emit)

        assert profile.confidence == 0.0


class TestSourceCounting:
    @pytest.mark.asyncio
    async def test_used_and_rejected_counted_by_threshold(self, fake_claude):
        from agents.distillation_agent import distill_context

        results = [_make_result(url=f"https://site{i}.com") for i in range(4)]
        fake_claude.set_json({
            "scored_results": [
                {"index": 0, "relevance": 0.9},  # used  (>= 0.5)
                {"index": 1, "relevance": 0.7},  # used
                {"index": 2, "relevance": 0.3},  # rejected (< 0.5)
                {"index": 3, "relevance": 0.1},  # rejected
            ],
            "company_profile": {"company_description": "Tech", "confidence": 0.8},
        })

        profile = await distill_context(fake_claude, results, "Acme", "Engineer", _noop_emit)

        assert profile.sources_used == 2
        assert profile.sources_rejected == 2

    @pytest.mark.asyncio
    async def test_exactly_at_threshold_counts_as_used(self, fake_claude):
        from agents.distillation_agent import distill_context

        results = [_make_result()]
        fake_claude.set_json({
            "scored_results": [{"index": 0, "relevance": 0.5}],  # exactly at threshold
            "company_profile": {"confidence": 0.6},
        })

        profile = await distill_context(fake_claude, results, "Acme", "Engineer", _noop_emit)
        assert profile.sources_used == 1
        assert profile.sources_rejected == 0


class TestRelevanceClamping:
    @pytest.mark.asyncio
    async def test_relevance_above_one_clamped(self, fake_claude):
        from agents.distillation_agent import distill_context

        results = [_make_result()]
        fake_claude.set_json({
            "scored_results": [{"index": 0, "relevance": 2.5}],
            "company_profile": {"confidence": 0.5},
        })

        await distill_context(fake_claude, results, "Acme", "Engineer", _noop_emit)

        assert results[0].relevance_score == 1.0  # clamped

    @pytest.mark.asyncio
    async def test_negative_relevance_clamped_to_zero(self, fake_claude):
        from agents.distillation_agent import distill_context

        results = [_make_result()]
        fake_claude.set_json({
            "scored_results": [{"index": 0, "relevance": -0.5}],
            "company_profile": {"confidence": 0.5},
        })

        await distill_context(fake_claude, results, "Acme", "Engineer", _noop_emit)

        assert results[0].relevance_score == 0.0


class TestOutOfBoundsIndex:
    @pytest.mark.asyncio
    async def test_out_of_bounds_index_silently_ignored(self, fake_claude):
        from agents.distillation_agent import distill_context

        results = [_make_result()]  # only index 0 exists
        fake_claude.set_json({
            "scored_results": [
                {"index": 0, "relevance": 0.8},
                {"index": 99, "relevance": 0.9},   # out of bounds
                {"index": -1, "relevance": 0.5},   # negative
            ],
            "company_profile": {"confidence": 0.7},
        })

        profile = await distill_context(fake_claude, results, "Acme", "Engineer", _noop_emit)

        assert profile.sources_used == 1  # only valid index 0 counted


class TestProfileExtraction:
    @pytest.mark.asyncio
    async def test_profile_fields_extracted_from_llm_response(self, fake_claude):
        from agents.distillation_agent import distill_context

        results = [_make_result()]
        fake_claude.set_json({
            "scored_results": [{"index": 0, "relevance": 0.9}],
            "company_profile": {
                "company_description": "AI-powered analytics platform",
                "industry": "Technology",
                "products_services": ["CRM", "Analytics", "AI tools"],
                "culture_signals": ["remote-first", "collaborative", "fast-paced"],
                "role_signals": ["Python", "FastAPI", "Distributed systems"],
                "confidence": 0.85,
                "rejection_reasons": [],
            },
        })

        profile = await distill_context(fake_claude, results, "Acme", "Engineer", _noop_emit)

        assert profile.company_description == "AI-powered analytics platform"
        assert profile.industry == "Technology"
        assert "CRM" in profile.products_services
        assert "remote-first" in profile.culture_signals
        assert "Python" in profile.role_signals
        assert profile.confidence == 0.85

    @pytest.mark.asyncio
    async def test_low_confidence_emits_warning(self, fake_claude):
        from agents.distillation_agent import distill_context

        results = [_make_result()]
        fake_claude.set_json({
            "scored_results": [{"index": 0, "relevance": 0.6}],
            "company_profile": {"confidence": 0.2},  # below 0.4 threshold
        })

        events = []
        async def emit(event_type, data):
            events.append((event_type, data))

        await distill_context(fake_claude, results, "Acme", "Engineer", emit)

        warn_logs = [
            e for e in events
            if e[0] == "log" and e[1].get("level") == "warn"
            and "confidence" in e[1].get("message", "").lower()
        ]
        assert len(warn_logs) >= 1

    @pytest.mark.asyncio
    async def test_confidence_clamped_by_schema(self, fake_claude):
        from agents.distillation_agent import distill_context

        results = [_make_result()]
        fake_claude.set_json({
            "scored_results": [{"index": 0, "relevance": 0.9}],
            "company_profile": {"confidence": 1.5},  # over 1.0
        })

        profile = await distill_context(fake_claude, results, "Acme", "Engineer", _noop_emit)

        assert profile.confidence == 1.0  # clamped by schema validator
