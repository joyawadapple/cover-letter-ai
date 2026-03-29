import asyncio
import json
import re
from typing import Any, AsyncIterator

import anthropic
import structlog

from core.config import settings

log = structlog.get_logger()


def _retry(max_attempts: int = 3, base_delay: float = 1.0):
    """Decorator: retry on transient Anthropic errors with exponential backoff."""
    def decorator(fn):
        async def wrapper(*args, **kwargs):
            for attempt in range(max_attempts):
                try:
                    return await fn(*args, **kwargs)
                except (
                    anthropic.RateLimitError,
                    anthropic.APITimeoutError,
                    anthropic.APIConnectionError,
                    anthropic.InternalServerError,
                ) as exc:
                    if attempt == max_attempts - 1:
                        raise
                    delay = base_delay * (2 ** attempt)
                    log.warning("claude_retry", attempt=attempt + 1, error=str(exc), delay=delay)
                    await asyncio.sleep(delay)
        return wrapper
    return decorator


class ClaudeClient:
    def __init__(self):
        self._client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
        self.model_fast = settings.model_fast
        self.model_quality = settings.model_quality
        self._last_usage: dict[str, int] = {}

    @_retry()
    async def complete(
        self,
        system: str,
        messages: list[dict],
        model: str | None = None,
        max_tokens: int = 2048,
    ) -> str:
        model = model or self.model_fast
        async with asyncio.timeout(settings.claude_timeout_seconds):
            response = await self._client.messages.create(
                model=model,
                system=system,
                messages=messages,
                max_tokens=max_tokens,
            )
        self._last_usage = {
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
        }
        return response.content[0].text

    @_retry()
    async def complete_json(
        self,
        system: str,
        messages: list[dict],
        model: str | None = None,
        max_tokens: int = 2048,
    ) -> dict[str, Any]:
        text = await self.complete(system, messages, model=model, max_tokens=max_tokens)
        return self.safe_parse_json(text)

    async def stream(
        self,
        system: str,
        messages: list[dict],
        max_tokens: int = 2000,
    ) -> AsyncIterator[str]:
        """Yields text chunks from a streaming claude-sonnet response."""
        async with asyncio.timeout(settings.claude_timeout_seconds):
            async with self._client.messages.stream(
                model=self.model_quality,
                system=system,
                messages=messages,
                max_tokens=max_tokens,
            ) as stream:
                input_tokens = 0
                output_tokens = 0
                async for text in stream.text_stream:
                    yield text
                final = await stream.get_final_message()
                input_tokens = final.usage.input_tokens
                output_tokens = final.usage.output_tokens
                self._last_usage = {
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                }

    @staticmethod
    def safe_parse_json(text: str) -> dict[str, Any]:
        """Strip markdown fences and parse JSON; return {} on failure."""
        text = text.strip()
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            # Model may have added trailing text after the JSON object — extract it
            match = re.search(r"\{.*\}", text, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group())
                except json.JSONDecodeError:
                    pass
            log.warning("json_parse_failed", text_preview=text[:200])
            return {}

    @property
    def last_usage(self) -> dict[str, int]:
        return self._last_usage.copy()
