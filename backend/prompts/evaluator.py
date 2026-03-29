def build_evaluator_prompt(
    cover_letter: str,
    company_profile: dict,
    candidate_answers: dict,
) -> tuple[str, list[dict]]:
    system = """You are a senior talent acquisition expert evaluating a cover letter.

Score the letter on 3 dimensions (0-10 each):

1. **personalization_score**: Does it reference specific company details (products, culture, mission)?
   - 9-10: Multiple specific, accurate company references woven naturally
   - 7-8: 1-2 specific references
   - 5-6: Generic company name mentions only
   - <5: Could be for any company

2. **relevance_score**: Does it address what the role actually needs?
   - 9-10: Skills/experience directly map to role requirements with evidence
   - 7-8: Good alignment but some gaps
   - 5-6: Mentions skills but loosely connected
   - <5: Misaligned with role

3. **authenticity_score**: Does it feel like this specific candidate, not a template?
   - 9-10: Unique voice, specific achievement with impact, genuine motivation
   - 7-8: Mostly specific but some generic phrases
   - 5-6: Partially specific but relies on templates
   - <5: Feels generic/AI-generated

Return JSON only:
{
  "personalization_score": 8,
  "personalization_note": "Mentions Claude and Constitutional AI mission naturally",
  "relevance_score": 9,
  "relevance_note": "Python + LLM experience directly addresses AI Engineering requirements",
  "authenticity_score": 7,
  "authenticity_note": "Achievement is specific but missing quantified impact",
  "overall_score": 8.1,
  "suggestions": [
    "Add a metric to the achievement (e.g., reduced latency by 40%)",
    "Reference a specific recent company milestone or product launch"
  ]
}"""

    company_text = f"""Company: {company_profile.get('company_description', '')}
Products: {', '.join(company_profile.get('products_services', []))}
Culture: {', '.join(company_profile.get('culture_signals', []))}"""

    candidate_text = "\n".join(f"- {k}: {v}" for k, v in candidate_answers.items())

    messages = [
        {
            "role": "user",
            "content": (
                f"## Cover Letter\n{cover_letter}\n\n"
                f"## Company Context\n{company_text}\n\n"
                f"## Candidate Profile\n{candidate_text}\n\n"
                "Evaluate and score this cover letter."
            ),
        }
    ]
    return system, messages
