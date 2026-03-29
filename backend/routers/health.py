from fastapi import APIRouter

from core.session_manager import SessionManager
from models.schemas import HealthResponse, MetricsResponse

router = APIRouter(tags=["health"])

_session_manager: SessionManager | None = None


def set_services(session_manager: SessionManager):
    global _session_manager
    _session_manager = session_manager


@router.get("/health", response_model=HealthResponse)
async def health():
    return HealthResponse(
        status="ok",
        active_sessions=_session_manager.active_count(),
    )


@router.get("/metrics", response_model=MetricsResponse)
async def metrics():
    all_metrics = _session_manager.all_metrics()
    return MetricsResponse(
        total_sessions=len(all_metrics),
        active_sessions=_session_manager.active_count(),
        all_session_metrics=all_metrics,
    )
