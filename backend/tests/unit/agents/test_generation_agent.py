"""
Unit tests for generation_agent.

_post_process is pure — tested directly.
generate_cover_letter is tested via FakeClaudeClient to verify:
  - token streaming
  - em-dash post-processing
  - word-count retry (< 300 words → letter_reset → second stream)
  - word-count out-of-range warning
"""

import pytest

from agents.generation_agent import _post_process
from models.schemas import CompanyProfile


# ─── _post_process ────────────────────────────────────────────────────────────

class TestPostProcess:
    def test_em_dash_replaced_with_space(self):
        assert _post_process("high—impact") == "high impact"

    def test_en_dash_replaced_with_hyphen(self):
        assert _post_process("2020–2023") == "2020-2023"

    def test_multiple_em_dashes(self):
        assert _post_process("A—B—C") == "A B C"

    def test_mixed_dashes(self):
        result = _post_process("fast—reliable–scalable")
        assert "—" not in result
        assert "–" not in result

    def test_clean_text_unchanged(self):
        text = "The quick brown fox jumps over the lazy dog."
        assert _post_process(text) == text

    def test_empty_string(self):
        assert _post_process("") == ""


# ─── generate_cover_letter ────────────────────────────────────────────────────

@pytest.fixture
def company_profile():
    return CompanyProfile(company_description="AI startup", confidence=0.8)


@pytest.fixture
def candidate_answers():
    return {
        "full_name": "Jane Doe",
        "job_title": "Engineer",
        "company_name": "Acme Corp",
        "years_experience": "5",
        "top_skills": "Python",
        "key_achievement": "Built something great",
    }


def _word_tokens(count: int) -> list[str]:
    """Return a token list that produces exactly `count` words when joined."""
    return [f"word{i} " for i in range(count)]

# Thresholds mirroring generation_agent constants — update here when they change.
_THRESHOLD = 450   # _RETRY_THRESHOLD == _WORD_COUNT_MIN
_VALID = 520       # safely inside [450, 650]


class TestGenerateCoverLetter:
    @pytest.mark.asyncio
    async def test_streams_tokens_as_events(self, fake_claude, company_profile, candidate_answers):
        tokens = _word_tokens(_VALID)
        fake_claude.set_stream(tokens)

        events = []
        async def emit(event_type, data):
            events.append((event_type, data))

        from agents.generation_agent import generate_cover_letter
        letter, meta = await generate_cover_letter(
            fake_claude, candidate_answers, {}, company_profile, "professional", emit
        )

        token_events = [e for e in events if e[0] == "letter_token"]
        assert len(token_events) == len(tokens)
        assert "word_count" in meta

    @pytest.mark.asyncio
    async def test_em_dashes_stripped_from_output(self, fake_claude, company_profile, candidate_answers):
        # Inject em-dashes into the stream; they should be gone after post-processing
        tokens = ["strong—impact "] * 5 + _word_tokens(_VALID)
        fake_claude.set_stream(tokens)

        async def noop(event_type, data): pass

        from agents.generation_agent import generate_cover_letter
        letter, _ = await generate_cover_letter(
            fake_claude, candidate_answers, {}, company_profile, "professional", noop
        )

        assert "—" not in letter

    @pytest.mark.asyncio
    async def test_short_letter_triggers_letter_reset_and_retry(
        self, fake_claude, company_profile, candidate_answers
    ):
        short = _word_tokens(50)      # 50 words — below _RETRY_THRESHOLD (450)
        full = _word_tokens(_VALID)   # within valid range
        fake_claude.set_stream(short, full)

        events = []
        async def emit(event_type, data):
            events.append((event_type, data))

        from agents.generation_agent import generate_cover_letter
        letter, meta = await generate_cover_letter(
            fake_claude, candidate_answers, {}, company_profile, "professional", emit
        )

        event_types = [e[0] for e in events]
        assert "letter_reset" in event_types
        assert fake_claude._stream_call_idx == 2  # both streams consumed
        assert meta["word_count"] == _VALID

    @pytest.mark.asyncio
    async def test_above_threshold_no_retry(self, fake_claude, company_profile, candidate_answers):
        tokens = _word_tokens(_VALID)
        fake_claude.set_stream(tokens)

        events = []
        async def emit(event_type, data):
            events.append((event_type, data))

        from agents.generation_agent import generate_cover_letter
        await generate_cover_letter(
            fake_claude, candidate_answers, {}, company_profile, "professional", emit
        )

        event_types = [e[0] for e in events]
        assert "letter_reset" not in event_types
        assert fake_claude._stream_call_idx == 1  # only one stream consumed

    @pytest.mark.asyncio
    async def test_out_of_range_word_count_emits_warning(
        self, fake_claude, company_profile, candidate_answers
    ):
        # Use a count above threshold (450) but outside the valid range to verify warning.
        # With threshold == min, any sub-min letter retries, so use a count above max instead.
        tokens = _word_tokens(700)   # above _WORD_COUNT_MAX (650) → out-of-range warning
        fake_claude.set_stream(tokens)

        events = []
        async def emit(event_type, data):
            events.append((event_type, data))

        from agents.generation_agent import generate_cover_letter
        await generate_cover_letter(
            fake_claude, candidate_answers, {}, company_profile, "professional", emit
        )

        warn_events = [e for e in events if e[0] == "log" and e[1].get("level") == "warn"]
        assert any("word count" in e[1].get("message", "").lower() for e in warn_events)

    @pytest.mark.asyncio
    async def test_metadata_includes_usage_fields(self, fake_claude, company_profile, candidate_answers):
        fake_claude.set_stream(_word_tokens(400))
        fake_claude._last_usage = {"input_tokens": 150, "output_tokens": 300}

        async def noop(event_type, data): pass

        from agents.generation_agent import generate_cover_letter
        _, meta = await generate_cover_letter(
            fake_claude, candidate_answers, {}, company_profile, "professional", noop
        )

        assert "input_tokens" in meta
        assert "output_tokens" in meta
        assert meta["input_tokens"] == 150
        assert meta["output_tokens"] == 300
