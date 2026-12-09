"""Health check router confirming FastAPI and Phase 1-6 module readiness."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter

from backend.config import settings
from backend.schemas import HealthResponse
from backend.services.engine import get_module_readiness, get_supported_periods

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Confirm the backend server is live and all core Python modules are wired."""
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        timestamp_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        modules_ready=get_module_readiness(),
        supported_periods=get_supported_periods(),
    )
