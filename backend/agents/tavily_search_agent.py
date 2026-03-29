import asyncio
from urllib.parse import urlparse

import structlog
from tavily import AsyncTavilyClient

from models.schemas import ResearchResult

log = structlog.get_logger()


def _domain(url: str) -> str:
    try:
        return urlparse(url).netloc.lower().removeprefix("www.")
    except Exception:
        return url

_MAX_RESULTS_PER_QUERY = 7
_SEARCH_DELAY = 0.5   # Tavily doesn't rate-limit like DDG — short delay is enough
_SNIPPET_MAX_CHARS = 500
_SEARCH_TIMEOUT = 10.0  # seconds per Tavily API call


def _to_result(item: dict) -> ResearchResult:
    snippet = (item.get("content") or "").strip()
    return ResearchResult(
        url=item.get("url", ""),
        title=item.get("title", ""),
        snippet=snippet[:_SNIPPET_MAX_CHARS],
        source_type="search",
    )


async def run_tavily_search(
    api_key: str,
    company_name: str,
    job_title: str,
    company_url: str | None,
    emit,
) -> list[ResearchResult]:
    client = AsyncTavilyClient(api_key=api_key)
    all_results: list[ResearchResult] = []

    queries = [
        (f"{company_name} company overview mission values products services", "overview"),
        (f"{company_name} {job_title} engineering team culture", "culture/role"),
        (f"{company_name} news funding product launch 2024 2025", "recent news"),
    ]

    for query, label in queries:
        await emit("log", {"level": "info", "message": f"Searching [{label}]: {query}"})
        try:
            response = await asyncio.wait_for(
                client.search(
                    query,
                    max_results=_MAX_RESULTS_PER_QUERY,
                    search_depth="basic",
                    include_answer=False,
                ),
                timeout=_SEARCH_TIMEOUT,
            )
            results = [_to_result(r) for r in response.get("results", []) if r.get("content")]
            all_results.extend(results)
            domains = list({_domain(r.url) for r in results})[:4]
            await emit("log", {"level": "ok" if results else "warn", "message": f"{label}: {len(results)} results — {', '.join(domains) if domains else 'none'}"})
        except Exception as exc:
            log.warning("tavily_search_failed", query=query, error=str(exc))
            await emit("log", {"level": "warn", "message": f"Search failed [{label}]: {exc}"})

        await asyncio.sleep(_SEARCH_DELAY)

    # Company URL — Tavily can fetch and extract a URL directly (cleaner than httpx+BS4)
    if company_url:
        url = company_url if company_url.startswith(("http://", "https://")) else f"https://{company_url}"
        parsed = urlparse(url)
        if not parsed.netloc or " " in parsed.netloc or "." not in parsed.netloc:
            await emit("log", {"level": "warn", "message": f"'{company_url}' doesn't look like a valid URL — skipping website fetch"})
            company_url = None
        else:
            await emit("log", {"level": "info", "message": f"Fetching company website via Tavily: {url}"})
            try:
                response = await asyncio.wait_for(
                    client.extract(urls=[url]),
                    timeout=_SEARCH_TIMEOUT,
                )
                extracted = (response.get("results") or [{}])[0]
                content = (extracted.get("raw_content") or "").strip()
                if content:
                    domain = urlparse(url).netloc
                    all_results.insert(0, ResearchResult(
                        url=url,
                        title=domain,
                        snippet=content[:_SNIPPET_MAX_CHARS],
                        source_type="website",
                    ))
                    await emit("log", {"level": "ok", "message": "Company website extracted"})
                else:
                    await emit("log", {"level": "warn", "message": "Company website returned no content"})
            except Exception as exc:
                log.warning("tavily_extract_failed", url=url, error=str(exc))
                await emit("log", {"level": "warn", "message": f"Could not fetch company website: {exc}"})

    if not all_results:
        await emit("log", {"level": "warn", "message": "No results — letter will be written without company context"})

    await emit("log", {"level": "info", "message": f"Total raw results: {len(all_results)}"})
    return all_results
