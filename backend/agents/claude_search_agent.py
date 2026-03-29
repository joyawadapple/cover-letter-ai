import asyncio
import json
import re

import structlog

from core.claude_client import ClaudeClient
from core.config import settings
from models.schemas import CompanyProfile

log = structlog.get_logger()

_WEB_SEARCH_TOOL = {
    "type": "web_search_20250305",
    "name": "web_search",
    "max_uses": 3,
}

_SYSTEM = """You are a research analyst building a company profile for a job application cover letter.

Search the web for accurate, current information about the company and role.
Make 2-3 targeted searches — company overview, culture/engineering team, and recent news if relevant.

After searching, return ONLY a JSON object (no prose, no markdown fences):
{
  "company_description": "2-3 sentence summary of what the company does",
  "industry": "e.g. Healthcare AI, Fintech, Developer Tools",
  "products_services": ["product or service 1", "product or service 2"],
  "culture_signals": ["signal about culture, values, or ways of working"],
  "role_signals": ["what this role requires or values based on what you found"],
  "confidence": 0.85,
  "sources_used": 3,
  "sources_rejected": 0,
  "rejection_reasons": []
}

confidence: 0.8-1.0 if you found solid info, 0.4-0.7 if moderate, 0.0-0.4 if very little found.
If the company is obscure or private and you found nothing useful, return low confidence with empty arrays rather than guessing."""


async def run_claude_search(
    claude: ClaudeClient,
    company_name: str,
    job_title: str,
    company_url: str | None,
    emit,
) -> CompanyProfile:
    await emit("log", {"level": "info", "message": f"Claude web search: researching {company_name}..."})

    url_hint = f" Their website is {company_url}." if company_url else ""
    user_content = (
        f"Research '{company_name}' for a candidate applying to '{job_title}'.{url_hint}\n"
        "Find: what the company does, their products/services, engineering culture, and anything relevant to this role."
    )

    try:
        async with asyncio.timeout(settings.claude_timeout_seconds):
            response = await claude._client.messages.create(
                model=settings.model_fast,
                max_tokens=1024,
                system=_SYSTEM,
                messages=[{"role": "user", "content": user_content}],
                tools=[_WEB_SEARCH_TOOL],
            )
    except Exception as exc:
        log.warning("claude_search_failed", error=str(exc))
        await emit("log", {"level": "warn", "message": f"Claude search failed: {exc}"})
        return CompanyProfile(confidence=0.0)

    # Count how many searches were made and log them
    searches_made = 0
    for block in response.content:
        if block.type == "server_tool_use" and block.name == "web_search":
            query = block.input.get("query", "")
            searches_made += 1
            await emit("log", {"level": "info", "message": f"Search {searches_made}: {query}"})

    web_search_requests = 0
    if hasattr(response.usage, "server_tool_use"):
        usage = response.usage.server_tool_use
        web_search_requests = getattr(usage, "web_search_requests", 0) if hasattr(usage, "web_search_requests") else usage.get("web_search_requests", 0) if isinstance(usage, dict) else 0

    await emit("log", {"level": "info", "message": f"Searches performed: {web_search_requests or searches_made}"})

    # Extract the JSON from the final text block
    raw_text = ""
    for block in reversed(response.content):
        if block.type == "text" and block.text.strip():
            raw_text = block.text.strip()
            break

    profile_data = _parse_profile(raw_text)

    if not profile_data:
        await emit("log", {"level": "warn", "message": "Could not parse Claude search response — using empty profile"})
        return CompanyProfile(confidence=0.0)

    profile = CompanyProfile(
        company_description=profile_data.get("company_description", ""),
        industry=profile_data.get("industry", ""),
        products_services=profile_data.get("products_services", []),
        culture_signals=profile_data.get("culture_signals", []),
        role_signals=profile_data.get("role_signals", []),
        confidence=float(profile_data.get("confidence", 0.5)),
        sources_used=int(profile_data.get("sources_used", searches_made)),
        sources_rejected=int(profile_data.get("sources_rejected", 0)),
        rejection_reasons=profile_data.get("rejection_reasons", []),
    )

    await emit("log", {
        "level": "ok",
        "message": f"Research complete: confidence {profile.confidence:.0%}, {profile.sources_used} sources used",
    })

    return profile


def _parse_profile(text: str) -> dict:
    text = text.strip()
    # Strip markdown fences if present
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
    log.warning("claude_search_json_parse_failed", text_preview=text[:200])
    return {}
