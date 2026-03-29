import structlog

from core.claude_client import ClaudeClient
from models.schemas import CompanyProfile, ResearchResult
from prompts.distillation import build_distillation_prompt

log = structlog.get_logger()

_RELEVANCE_THRESHOLD = 0.5


async def distill_context(
    claude: ClaudeClient,
    results: list[ResearchResult],
    company_name: str,
    job_title: str,
    emit,
) -> CompanyProfile:
    if not results:
        await emit("log", {"level": "warn", "message": "No research results to distill — using empty company profile"})
        return CompanyProfile(confidence=0.0)

    await emit("log", {"level": "info", "message": f"Distilling {len(results)} results with relevance scoring..."})
    website_count = sum(1 for r in results if r.source_type == "website")
    search_count = len(results) - website_count
    await emit("log", {"level": "info", "message": f"Sources: {website_count} website, {search_count} search results"})

    results_dicts = [r.model_dump() for r in results]
    system, messages = build_distillation_prompt(results_dicts, company_name, job_title)

    await emit("log", {"level": "info", "message": "Sending to Claude for relevance scoring and profile extraction..."})
    raw = await claude.complete_json(system, messages)

    if not raw:
        await emit("log", {"level": "warn", "message": "Distillation returned empty — using fallback profile"})
        return CompanyProfile(confidence=0.0)

    # Update relevance scores on original results
    scored = raw.get("scored_results", [])
    used = 0
    rejected = 0
    relevance_scores = []

    for item in scored:
        idx = item.get("index", -1)
        score = max(0.0, min(1.0, float(item.get("relevance", 0.0))))
        if 0 <= idx < len(results):
            results[idx].relevance_score = score
            if score >= _RELEVANCE_THRESHOLD:
                used += 1
                relevance_scores.append(score)
            else:
                rejected += 1

    avg_relevance = sum(relevance_scores) / len(relevance_scores) if relevance_scores else 0.0

    profile_data = raw.get("company_profile", {})
    profile = CompanyProfile(
        company_description=profile_data.get("company_description", ""),
        industry=profile_data.get("industry", ""),
        products_services=profile_data.get("products_services", []),
        culture_signals=profile_data.get("culture_signals", []),
        role_signals=profile_data.get("role_signals", []),
        confidence=float(profile_data.get("confidence", 0.5)),
        sources_used=used,
        sources_rejected=rejected,
        rejection_reasons=profile_data.get("rejection_reasons", []),
    )

    await emit("log", {
        "level": "ok",
        "message": (
            f"Distilled: {used} sources used, {rejected} rejected "
            f"(confidence: {profile.confidence:.0%}, avg relevance: {avg_relevance:.2f})"
        ),
    })
    if profile.products_services:
        await emit("log", {"level": "info", "message": f"Products/services found: {', '.join(profile.products_services[:3])}"})
    if profile.culture_signals:
        await emit("log", {"level": "info", "message": f"Culture signals: {', '.join(profile.culture_signals[:3])}"})
    if profile.role_signals:
        await emit("log", {"level": "info", "message": f"Role signals: {', '.join(profile.role_signals[:3])}"})
    if profile.industry:
        await emit("log", {"level": "info", "message": f"Industry: {profile.industry}"})

    if profile.confidence < 0.4:
        await emit("log", {
            "level": "warn",
            "message": "Low confidence in company data — letter will focus on role fit over company-specific details",
        })

    if not profile.company_description and not profile.products_services:
        await emit("log", {
            "level": "warn",
            "message": "Company profile is empty — no useful context was found. Letter will focus on role fit.",
        })

    return profile
