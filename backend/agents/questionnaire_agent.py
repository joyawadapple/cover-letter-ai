import structlog

from core.claude_client import ClaudeClient
from models.schemas import FollowUpQuestion
from prompts.questionnaire import build_followup_prompt

log = structlog.get_logger()

INITIAL_QUESTIONS = [
    {
        "key": "full_name",
        "label": "Your full name",
        "placeholder": "Jane Smith",
        "required": True,
        "input_type": "text",
    },
    {
        "key": "job_title",
        "label": "Job title you're applying for",
        "placeholder": "Senior AI Engineer",
        "required": True,
        "input_type": "text",
    },
    {
        "key": "company_name",
        "label": "Company name",
        "placeholder": "Anthropic",
        "required": True,
        "input_type": "text",
    },
    {
        "key": "company_url",
        "label": "Company website (optional)",
        "placeholder": "https://anthropic.com",
        "required": False,
        "input_type": "text",
    },
    {
        "key": "email",
        "label": "Your email address (optional)",
        "placeholder": "jane@example.com",
        "required": False,
        "input_type": "text",
    },
    {
        "key": "linkedin_url",
        "label": "LinkedIn URL (optional)",
        "placeholder": "linkedin.com/in/janesmith",
        "required": False,
        "input_type": "text",
    },
    {
        "key": "years_experience",
        "label": "Years of relevant experience",
        "placeholder": "5",
        "required": True,
        "input_type": "number",
    },
    {
        "key": "top_skills",
        "label": "Your top 3 skills for this role",
        "placeholder": "Python, LLM fine-tuning, FastAPI",
        "required": True,
        "input_type": "text",
    },
    {
        "key": "key_achievement",
        "label": "Your proudest professional achievement",
        "placeholder": "Built an RAG pipeline that reduced support ticket resolution time by 40%",
        "required": True,
        "input_type": "textarea",
    },
]


_FALLBACK_QUESTIONS = [
    FollowUpQuestion(
        key="motivation",
        question="What specifically draws you to this company and role?",
        context="motivation",
    ),
    FollowUpQuestion(
        key="relevant_project",
        question="Describe a project most relevant to this position and your impact on it.",
        context="experience",
    ),
    FollowUpQuestion(
        key="work_style",
        question="How would you describe your working style and what environment helps you do your best work?",
        context="culture fit",
    ),
]


async def generate_followup_questions(
    claude: ClaudeClient,
    initial_answers: dict,
) -> list[FollowUpQuestion]:
    system, messages = build_followup_prompt(initial_answers)
    result = await claude.complete_json(system, messages)

    questions = []
    for item in result.get("followup_questions", []):
        if isinstance(item, dict) and "question" in item:
            questions.append(
                FollowUpQuestion(
                    key=item.get("key", f"followup_{len(questions)}"),
                    question=item["question"],
                    context=item.get("context", ""),
                )
            )
    questions = questions[:3]  # cap at 3
    if not questions:
        log.warning("followup_questions_empty_using_fallback")
        return _FALLBACK_QUESTIONS
    log.info("followup_questions_generated", count=len(questions))
    return questions
