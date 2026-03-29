import asyncio
import time

import structlog
from anthropic import APIConnectionError, APITimeoutError, InternalServerError, RateLimitError

from core.claude_client import ClaudeClient
from models.schemas import CompanyProfile
from prompts.generation import build_generation_prompt

log = structlog.get_logger()

_WORD_COUNT_MIN = 450
_WORD_COUNT_MAX = 650
_RETRY_THRESHOLD = _WORD_COUNT_MIN  # retry once if below the minimum
_STREAM_RETRYABLE = (RateLimitError, APITimeoutError, APIConnectionError, InternalServerError)
_STREAM_MAX_RETRIES = 2


async def _stream_once(
    claude: ClaudeClient,
    system: str,
    messages: list[dict],
    emit,
) -> tuple[str, int, float]:
    for attempt in range(1, _STREAM_MAX_RETRIES + 1):
        full_letter = ""
        token_count = 0
        start_time = time.time()
        try:
            async for token in claude.stream(system, messages, max_tokens=2000):
                full_letter += token
                token_count += 1
                await emit("letter_token", {"token": token})
            elapsed = time.time() - start_time
            return full_letter, token_count, elapsed
        except _STREAM_RETRYABLE as exc:
            if attempt < _STREAM_MAX_RETRIES:
                log.warning("stream_transient_error_retrying", attempt=attempt, error=str(exc))
                await emit("log", {
                    "level": "warn",
                    "message": f"Streaming interrupted ({exc.__class__.__name__}) — retrying...",
                })
                if token_count > 0:
                    await emit("letter_reset", {})
                await asyncio.sleep(2 ** attempt)
            else:
                raise
    raise RuntimeError("stream retry loop exhausted")  # unreachable


def _post_process(text: str) -> str:
    return text.replace("—", " ").replace("–", "-")


async def generate_cover_letter(
    claude: ClaudeClient,
    initial_answers: dict,
    followup_answers: dict,
    company_profile: CompanyProfile,
    tone: str,
    emit,
) -> tuple[str, dict]:
    system, messages = build_generation_prompt(
        initial_answers, followup_answers, company_profile, tone
    )

    await emit("log", {"level": "info", "message": f"Generating cover letter (tone: {tone})..."})

    full_letter, token_count, elapsed = await _stream_once(claude, system, messages, emit)
    full_letter = _post_process(full_letter)
    word_count = len(full_letter.split())

    if word_count < _RETRY_THRESHOLD:
        log.warning("generation_output_too_short", word_count=word_count, retrying=True)
        await emit("log", {
            "level": "warn",
            "message": f"Generated letter too short ({word_count} words) — retrying once...",
        })
        await emit("letter_reset", {})
        full_letter, token_count, elapsed = await _stream_once(claude, system, messages, emit)
        full_letter = _post_process(full_letter)
        word_count = len(full_letter.split())

    if not (_WORD_COUNT_MIN <= word_count <= _WORD_COUNT_MAX):
        log.warning("generation_word_count_out_of_range", word_count=word_count,
                    expected_min=_WORD_COUNT_MIN, expected_max=_WORD_COUNT_MAX)
        await emit("log", {
            "level": "warn",
            "message": f"Cover letter word count ({word_count}) is outside the expected {_WORD_COUNT_MIN}–{_WORD_COUNT_MAX} range",
        })

    tps = token_count / elapsed if elapsed > 0 else 0
    await emit("log", {
        "level": "ok",
        "message": f"Cover letter generated: {word_count} words, {token_count} tokens ({tps:.1f} tok/s)",
    })

    usage = claude.last_usage
    return full_letter, {"word_count": word_count, "tps": round(tps, 1), **usage}
