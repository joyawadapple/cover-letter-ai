import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class StepMetrics:
    step: str
    start_ms: float = field(default_factory=lambda: time.time() * 1000)
    end_ms: float | None = None
    duration_ms: float | None = None
    tokens_in: int = 0
    tokens_out: int = 0
    custom: dict[str, Any] = field(default_factory=dict)

    def finish(self, tokens_in: int = 0, tokens_out: int = 0, **custom):
        self.end_ms = time.time() * 1000
        self.duration_ms = self.end_ms - self.start_ms
        self.tokens_in = tokens_in
        self.tokens_out = tokens_out
        self.custom.update(custom)

    def to_dict(self) -> dict:
        return {
            "step": self.step,
            "duration_ms": round(self.duration_ms or 0, 1),
            "tokens_in": self.tokens_in,
            "tokens_out": self.tokens_out,
            **self.custom,
        }


@dataclass
class SessionMetrics:
    session_id: str
    steps: list[StepMetrics] = field(default_factory=list)
    session_start_ms: float = field(default_factory=lambda: time.time() * 1000)

    # Research
    search_queries: int = 0
    results_found: int = 0
    results_used: int = 0
    avg_relevance_score: float = 0.0

    # Generation
    letter_word_count: int = 0
    streaming_tps: float = 0.0

    # Quality
    quality_overall: float | None = None

    def start_step(self, step: str) -> StepMetrics:
        m = StepMetrics(step=step)
        self.steps.append(m)
        return m

    def current_step(self) -> StepMetrics | None:
        return self.steps[-1] if self.steps else None

    @property
    def total_tokens_in(self) -> int:
        return sum(s.tokens_in for s in self.steps)

    @property
    def total_tokens_out(self) -> int:
        return sum(s.tokens_out for s in self.steps)

    @property
    def total_duration_ms(self) -> float:
        return (time.time() * 1000) - self.session_start_ms

    def to_dict(self) -> dict:
        return {
            "session_id": self.session_id,
            "total_duration_ms": round(self.total_duration_ms, 1),
            "total_tokens_in": self.total_tokens_in,
            "total_tokens_out": self.total_tokens_out,
            "steps": [s.to_dict() for s in self.steps],
            "search_queries": self.search_queries,
            "results_found": self.results_found,
            "results_used": self.results_used,
            "avg_relevance_score": round(self.avg_relevance_score, 2),
            "letter_word_count": self.letter_word_count,
            "streaming_tps": round(self.streaming_tps, 1),
            "quality_overall": self.quality_overall,
        }
