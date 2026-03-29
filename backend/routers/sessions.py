from fastapi import APIRouter

from core.session_manager import SessionManager
from models.schemas import SessionCreateResponse

router = APIRouter(prefix="/sessions", tags=["sessions"])

_session_manager: SessionManager | None = None


def set_services(session_manager: SessionManager):
    global _session_manager
    _session_manager = session_manager


@router.post("", response_model=SessionCreateResponse)
async def create_session():
    session = _session_manager.create()
    return SessionCreateResponse(session_id=session.session_id)
