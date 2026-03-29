def build_distillation_prompt(
    results: list[dict],
    company_name: str,
    job_title: str,
) -> tuple[str, list[dict]]:
    system = """You are a research analyst distilling web search results into a clean company profile for use in a cover letter.

Your task:
1. Score each search result for relevance to a job application (0.0 = completely irrelevant, 1.0 = highly relevant)
2. Extract a structured company profile from the relevant results
3. Filter out: job aggregator spam, unrelated news, SEO fluff, duplicate info

Relevance criteria:
- HIGH (>0.7): company description, mission/values, products, culture, team info, engineering blog posts
- MEDIUM (0.4-0.7): industry news about the company, press releases, LinkedIn info
- LOW (<0.4): generic industry articles, unrelated mentions, competitor sites, job listing aggregators

Handle conflicting info: prefer official sources (company website) over third-party
Handle missing info: leave fields empty rather than hallucinating

Return JSON only:
{
  "scored_results": [
    {"index": 0, "relevance": 0.9, "reason": "Official about page"},
    {"index": 1, "relevance": 0.2, "reason": "Unrelated job aggregator"}
  ],
  "company_profile": {
    "company_description": "...",
    "industry": "...",
    "products_services": ["...", "..."],
    "culture_signals": ["...", "..."],
    "role_signals": ["...", "..."],
    "confidence": 0.85,
    "sources_used": 3,
    "sources_rejected": 2,
    "rejection_reasons": ["..."]
  }
}"""

    results_text = "\n\n".join(
        f"[{i}] {r.get('source_type','search').upper()} — {r.get('title','')}\nURL: {r.get('url','')}\n{r.get('snippet','')}"
        for i, r in enumerate(results)
    )

    messages = [
        {
            "role": "user",
            "content": (
                f"Company: {company_name}\nRole: {job_title}\n\n"
                f"Search results to analyze:\n\n{results_text}\n\n"
                "Distill into company profile."
            ),
        }
    ]
    return system, messages
