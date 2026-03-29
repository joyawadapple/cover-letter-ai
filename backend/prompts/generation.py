from models.schemas import CompanyProfile


_TONE_INSTRUCTIONS = {
    "professional": "Clear and grounded. First-person, active voice. Measured confidence without being stiff. Reads like a thoughtful senior person wrote it, not a template.",
    "confident": "Direct and self-assured. Short punchy sentences. States value without hedging. Reads like someone who knows their worth and doesn't need to oversell.",
    "conversational": "Warm and natural. Slightly informal, like writing to a smart colleague. Shows real personality. No corporate speak.",
}


def build_generation_prompt(
    initial_answers: dict,
    followup_answers: dict,
    company_profile: CompanyProfile,
    tone: str = "professional",
) -> tuple[str, list[dict]]:
    tone_desc = _TONE_INSTRUCTIONS.get(tone, _TONE_INSTRUCTIONS["professional"])

    # Build candidate section
    name = initial_answers.get("full_name", "The candidate")
    job_title = initial_answers.get("job_title", "this position")
    company = initial_answers.get("company_name", "the company")
    years_exp = initial_answers.get("years_experience", "")
    skills = initial_answers.get("top_skills", "")
    achievement = initial_answers.get("key_achievement", "")
    followup_text = "\n".join(f"- {k}: {v}" for k, v in followup_answers.items()) if followup_answers else "None"

    # Build signature contact line from whatever was provided
    contact_parts = []
    if initial_answers.get("email", "").strip():
        contact_parts.append(initial_answers["email"].strip())
    if initial_answers.get("linkedin_url", "").strip():
        contact_parts.append(initial_answers["linkedin_url"].strip())
    signature_contact = " | ".join(contact_parts) if contact_parts else ""

    # Build company intelligence section
    confidence_note = ""
    if company_profile.confidence < 0.4:
        confidence_note = "\n⚠️  Limited public information was found about this company. Focus on role fit and transferable skills rather than company-specific references."
    elif company_profile.confidence < 0.65:
        confidence_note = "\n📌 Moderate confidence in company info — reference it but don't over-index on it."

    culture_line = ", ".join(company_profile.culture_signals) if company_profile.culture_signals else "not available"
    products_line = ", ".join(company_profile.products_services) if company_profile.products_services else "not available"
    role_signals_line = ", ".join(company_profile.role_signals) if company_profile.role_signals else "not available"

    system = f"""You are a ghostwriter helping a real person write their own cover letter in their own voice.

## Your Task
Write a cover letter as if the candidate sat down and wrote it themselves — natural, unpolished in a human way, direct. It should read like a person, not a document.

## Tone
{tone_desc}

## Letter Structure
1. **Opening** (2-3 sentences): Get straight to the point — why this role, why now. No grand declarations. Something a real person would actually say.
2. **Experience paragraph** (4-5 sentences): Tell what they did and what came of it. Specific numbers where possible. Give enough detail that the reader understands the scope and complexity of the work.
3. **Skills + value paragraph** (4-5 sentences): Connect their background to what the role needs — plainly, without overselling. Show how past experience translates directly. Expand on a second relevant skill or project.
4. **Why this company** (3-4 sentences): A real reason grounded in the company intelligence below. Not vague admiration. Reference something specific about what they build or how they work. Connect it to what the candidate cares about.
5. **Closing** (2-3 sentences): Simple and direct. Leave the door open.

## Constraints
- Length: 480-620 words. Do not cut paragraphs short — fully develop each point.
- Do NOT use hyphens (—, -, –) anywhere in the letter
- Do NOT use: "I am a passionate...", "I am excited to...", "I believe I would be a great fit", "intersection of", "demands engineers who"
- Do NOT use em-dashes or long dramatic constructions — write shorter, cleaner sentences instead
- DO write like a person talking: varied sentence length, occasional informality, no buzzword stacking
- DO use: specific details, concrete results, genuine motivation grounded in company intelligence
- Signature format: **{name}**{f" | {signature_contact}" if signature_contact else ""} — use exactly this, nothing else on that line
- Do NOT invent or guess any contact details not provided{confidence_note}

---

## Candidate Profile
Name: {name}
Applying for: {job_title} at {company}
Years of experience: {years_exp}
Top skills: {skills}
Key achievement: {achievement}

Additional context from follow-up:
{followup_text}

---

## Company Intelligence (confidence: {company_profile.confidence:.0%})
Description: {company_profile.company_description or "not available"}
Industry: {company_profile.industry or "not available"}
Products/Services: {products_line}
Culture signals: {culture_line}
Role signals: {role_signals_line}
"""

    messages = [
        {
            "role": "user",
            "content": f"Write the cover letter for {name} applying to {job_title} at {company}.",
        }
    ]
    return system, messages
