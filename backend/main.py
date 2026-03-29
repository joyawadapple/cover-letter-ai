import logging
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core.claude_client import ClaudeClient
from core.config import settings
from core.session_manager import session_manager
from routers import health, pipeline, questionnaire, sessions

# ─── Logging setup ───────────────────────────────────────────────────────────

logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))
structlog.configure(
    processors=[
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.dev.ConsoleRenderer(colors=True),
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
)
log = structlog.get_logger()


# ─── Lifespan ────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("startup", model_fast=settings.model_fast, model_quality=settings.model_quality)

    claude = ClaudeClient()

    # Inject services into routers
    sessions.set_services(session_manager)
    questionnaire.set_services(session_manager, claude)
    pipeline.set_services(session_manager, claude)
    health.set_services(session_manager)

    log.info("ready")
    yield
    log.info("shutdown")


# ─── App ─────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="AI Cover Letter Coauthor",
    description="Multi-step AI pipeline for personalized cover letters",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(sessions.router)
app.include_router(questionnaire.router)
app.include_router(pipeline.router)
app.include_router(health.router)


@app.get("/")
async def root():
    return {"name": "AI Cover Letter Coauthor", "version": "1.0.0", "docs": "/docs"}
