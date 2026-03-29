# AI Cover Letter Coauthor

A multi-step AI system that writes personalised cover letters. It researches the target company, distils relevant context, and streams the generated letter live — with full pipeline observability including real-time logs, metrics, and quality scores.

## Architecture

```
Questionnaire → Web Research → Context Distillation → Cover Letter (streamed) → Quality Evaluation
```

### Tech Stack

| Layer | Stack |
|-------|-------|
| Backend | Python 3.11+, FastAPI, `sse-starlette` |
| AI | Anthropic Claude (haiku for fast steps, sonnet for generation) |
| Web Search | Tavily API (default) or Claude native web search |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS |
| Streaming | Server-Sent Events (SSE) |

### Pipeline Steps

1. **Questionnaire** — Static core questions + 2–3 AI-generated follow-up questions tailored to the candidate's answers (claude-haiku)
2. **Research** — Company web search via Tavily or Claude, with optional direct website fetch
3. **Distillation** — Scores each result for relevance (0–1), filters noise, extracts a structured `CompanyProfile` (claude-haiku). Skipped when using Claude search (combined in one call).
4. **Generation** — Writes the cover letter with streaming token output (claude-sonnet). Retries automatically if the output is too short.
5. **Evaluation** — Scores the letter on Personalization, Relevance, and Authenticity (claude-haiku). Failure returns default scores and never blocks delivery of the letter.

### Search Providers

Set `SEARCH_PROVIDER` in `.env`:

| Value | Description |
|-------|-------------|
| `tavily` | Default. Reliable free tier, structured results, no rate limits |
| `claude` | Claude native web search. Best quality, ~$0.03/run |

### Key Design Decisions

- **`asyncio.Queue` per session** — decouples the background pipeline task from the SSE reader; no locking needed
- **haiku for fast steps, sonnet for generation** — optimal cost/quality tradeoff
- **Distillation before generation** — prevents raw noisy web content from polluting the generation prompt
- **Regenerate reuses research** — the expensive I/O step is cached in session state; tone changes only re-run generation + evaluation
- **Graceful degradation** — evaluation failure returns default 5.0 scores; if Tavily returns no results, the pipeline falls back to Claude web search before generating
- **Word count retry** — if the generated letter is under 450 words, one automatic retry is triggered; transient API errors (rate limit, timeout, connection drop) also trigger an automatic retry with backoff
- **SSE over WebSockets** — unidirectional streaming is sufficient; simpler setup, no handshake overhead

---

## Setup

### Prerequisites

- Python 3.11+
- Node.js 18+
- An [Anthropic API key](https://console.anthropic.com/)
- A [Tavily API key](https://tavily.com/) (free tier) — or set `SEARCH_PROVIDER=claude` to skip Tavily

### Backend

```bash
cd backend
cp .env.example .env
# Edit .env: set ANTHROPIC_API_KEY and TAVILY_API_KEY

python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt

uvicorn main:app --reload
```

API runs at `http://localhost:8000`. Docs at `http://localhost:8000/docs`.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at `http://localhost:5173`.

---

## Configuration

All options live in `backend/.env`:

```bash
ANTHROPIC_API_KEY=sk-ant-...
TAVILY_API_KEY=tvly-...           # required unless SEARCH_PROVIDER=claude
SEARCH_PROVIDER=tavily            # "tavily" | "claude"
MODEL_FAST=claude-haiku-4-5-20251001
MODEL_QUALITY=claude-sonnet-4-6
LOG_LEVEL=INFO
ALLOWED_ORIGINS=http://localhost:5173
```

---

## API Reference

| Method | Path | Description |
|--------|------|-------------|
| POST | `/sessions` | Create a new session |
| GET | `/questionnaire/{id}` | Get initial questions |
| POST | `/questionnaire/{id}/submit` | Submit answers (phase: `initial` → `followup` → `ready`) |
| POST | `/pipeline/{id}/run` | Start the full pipeline (async, returns 202) |
| GET | `/pipeline/{id}/stream` | SSE stream of real-time pipeline events |
| GET | `/pipeline/{id}/result` | Full result + metrics after completion |
| POST | `/pipeline/{id}/regenerate` | Re-run generation only, reuse cached research |
| GET | `/health` | Health check |
| GET | `/metrics` | Aggregated metrics across all sessions |

### SSE Event Types

```jsonc
{"type": "step_start",     "step": "research",   "message": "..."}
{"type": "log",            "level": "info|warn|ok|error", "message": "..."}
{"type": "step_complete",  "step": "...",         "duration_ms": 1240}
{"type": "metrics_update", "step": "...",         "tokens_in": 450, "tokens_out": 120}
{"type": "letter_token",   "token": "Dear "}
{"type": "letter_reset"}
{"type": "context_result", "profile": {...}}
{"type": "quality_result", "personalization": 8, "relevance": 9, "authenticity": 7, "overall": 8.1}
{"type": "complete",       "total_tokens": 4200, "total_duration_ms": 12300}
{"type": "error",          "step": "...",         "message": "..."}
{"type": "ping"}
```

---

## Testing

```bash
# Install test dependencies
cd backend && pip install -r requirements-dev.txt
cd frontend && npm install

# Run everything
make test

# Backend only
make test-unit          # fast, no network (~4s)
make test-integration   # HTTP contract tests
make test-e2e           # full async pipeline
make test-cov           # with HTML coverage report

# Frontend only
make test-frontend
make test-frontend-watch
```

**174 backend tests · 36 frontend tests · 0 network calls in CI**

All external dependencies (Tavily, Anthropic) are stubbed in tests via `FakeClaudeClient` and `run_tavily_search` patches.

---

## What I'd improve with more time

- **Context ranking** — embed search results and rank by cosine similarity to the job description before distillation
- **Streaming questionnaire** — generate follow-up questions progressively as partial answers arrive
- **Session persistence** — store sessions in Redis for multi-instance deployments
- **Job URL parsing** — accept a job posting URL and extract requirements automatically
- **Letter history** — let candidates compare multiple generated letters side-by-side
- **Production deployment** — containerise with Docker, deploy behind nginx on Render or Fly.io
