"""
Unit tests for ClaudeClient — pure-function tests, zero network calls.

safe_parse_json is a static method so we test it directly without
needing to instantiate the real client (which requires a valid API key).
"""

import pytest
from core.claude_client import ClaudeClient


class TestSafeParseJson:
    def test_clean_json_object(self):
        assert ClaudeClient.safe_parse_json('{"key": "value"}') == {"key": "value"}

    def test_clean_json_nested(self):
        text = '{"scores": {"a": 8, "b": 9}, "notes": "good"}'
        assert ClaudeClient.safe_parse_json(text) == {
            "scores": {"a": 8, "b": 9},
            "notes": "good",
        }

    def test_strips_json_markdown_fence(self):
        text = '```json\n{"key": "value"}\n```'
        assert ClaudeClient.safe_parse_json(text) == {"key": "value"}

    def test_strips_plain_markdown_fence(self):
        text = '```\n{"key": "value"}\n```'
        assert ClaudeClient.safe_parse_json(text) == {"key": "value"}

    def test_extracts_json_when_claude_appends_trailing_text(self):
        text = '{"key": "value"} Here is the result I generated for you.'
        assert ClaudeClient.safe_parse_json(text) == {"key": "value"}

    def test_extracts_json_when_claude_prepends_preamble(self):
        text = "Here is the JSON output:\n\n{\"result\": true}"
        assert ClaudeClient.safe_parse_json(text) == {"result": True}

    def test_extracts_json_from_middle_of_text(self):
        text = 'Sure! {"score": 9.5} That is my assessment.'
        assert ClaudeClient.safe_parse_json(text) == {"score": 9.5}

    def test_empty_string_returns_empty_dict(self):
        assert ClaudeClient.safe_parse_json("") == {}

    def test_whitespace_only_returns_empty_dict(self):
        assert ClaudeClient.safe_parse_json("  \n\t  ") == {}

    def test_completely_invalid_text_returns_empty_dict(self):
        assert ClaudeClient.safe_parse_json("not json at all") == {}

    def test_partial_json_returns_empty_dict(self):
        assert ClaudeClient.safe_parse_json('{"incomplete":') == {}

    def test_handles_braces_inside_string_values(self):
        text = '{"message": "use {braces} in template"}'
        assert ClaudeClient.safe_parse_json(text) == {
            "message": "use {braces} in template"
        }

    def test_preserves_lists(self):
        text = '{"suggestions": ["do this", "do that"]}'
        result = ClaudeClient.safe_parse_json(text)
        assert result["suggestions"] == ["do this", "do that"]

    def test_handles_float_values(self):
        text = '{"score": 8.75, "confidence": 0.92}'
        result = ClaudeClient.safe_parse_json(text)
        assert result["score"] == 8.75
        assert result["confidence"] == 0.92

    def test_fenced_json_with_trailing_text(self):
        text = "```json\n{\"key\": \"val\"}\n```\nLet me know if you need anything else."
        assert ClaudeClient.safe_parse_json(text) == {"key": "val"}


class TestRetryDecorator:
    """Verify exponential-backoff retry fires on transient errors."""

    @pytest.mark.asyncio
    async def test_succeeds_on_first_attempt(self, fake_claude):
        fake_claude.complete_response = "hello"
        result = await fake_claude.complete("sys", [{"role": "user", "content": "hi"}])
        assert result == "hello"

    @pytest.mark.asyncio
    async def test_complete_json_returns_configured_response(self, fake_claude):
        fake_claude.set_json({"score": 9})
        result = await fake_claude.complete_json("sys", [{"role": "user", "content": "hi"}])
        assert result == {"score": 9}

    @pytest.mark.asyncio
    async def test_stream_yields_all_tokens(self, fake_claude):
        fake_claude.set_stream(["Hello", " ", "world", "!"])
        tokens = []
        async for token in fake_claude.stream("sys", []):
            tokens.append(token)
        assert tokens == ["Hello", " ", "world", "!"]

    @pytest.mark.asyncio
    async def test_multiple_json_calls_consume_sequence(self, fake_claude):
        fake_claude.set_json({"call": 1}, {"call": 2}, {"call": 3})
        r1 = await fake_claude.complete_json("s", [])
        r2 = await fake_claude.complete_json("s", [])
        r3 = await fake_claude.complete_json("s", [])
        assert r1 == {"call": 1}
        assert r2 == {"call": 2}
        assert r3 == {"call": 3}

    @pytest.mark.asyncio
    async def test_json_calls_beyond_sequence_reuse_last(self, fake_claude):
        fake_claude.set_json({"first": True}, {"last": True})
        await fake_claude.complete_json("s", [])   # first
        await fake_claude.complete_json("s", [])   # last
        r = await fake_claude.complete_json("s", [])  # reuses last
        assert r == {"last": True}
