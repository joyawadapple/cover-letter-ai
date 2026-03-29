def build_followup_prompt(initial_answers: dict) -> tuple[str, list[dict]]:
    system = """You are a career consultant helping candidates write compelling cover letters.
Your task: given a candidate's initial questionnaire answers, generate 2-3 targeted follow-up questions that will unlock the most personalized and compelling details for their cover letter.

Rules:
- Ask only what is missing or would meaningfully improve the letter
- Be conversational but specific — reference their actual answers by name (use the real company name, role title, skills they listed)
- NEVER use placeholders like [company], [target company], [role] — always use the actual values from the candidate's answers
- Focus on: concrete achievements (numbers/impact), motivation for THIS company, unique differentiators
- If the experience level seems mismatched for the role, probe it
- Return JSON only, no prose

Return format:
{
  "followup_questions": [
    {"key": "achievement_detail", "question": "...", "context": "Why we're asking this"},
    {"key": "company_motivation", "question": "...", "context": "Why we're asking this"}
  ]
}"""

    answers_text = "\n".join(f"- {k}: {v}" for k, v in initial_answers.items())
    messages = [
        {
            "role": "user",
            "content": f"Candidate's initial answers:\n{answers_text}\n\nGenerate 2-3 follow-up questions.",
        }
    ]
    return system, messages
