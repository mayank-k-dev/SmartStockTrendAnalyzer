"""Report generation and download router delegating to Phase 6 ReportGenerator."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Request, Response

from backend.config import settings
from backend.schemas import ReportRequest, ReportResponse
from backend.services.workflows import build_report_output

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.post("/generate", response_model=ReportResponse)
def generate_analytical_report(
    payload: ReportRequest,
    request: Request,
) -> ReportResponse:
    """Generate a Markdown or plain-text report from Python analytics results."""
    db_path = Path(getattr(request.app.state, "db_path", settings.db_path))
    data_dir = Path(getattr(request.app.state, "data_dir", settings.data_dir))
    result = build_report_output(payload, db_path=db_path, data_dir=data_dir)
    return ReportResponse(**result)


@router.post("/download")
def download_analytical_report(
    payload: ReportRequest,
    request: Request,
) -> Response:
    """Generate and return a Markdown or plain-text analytical report file download."""
    db_path = Path(getattr(request.app.state, "db_path", settings.db_path))
    data_dir = Path(getattr(request.app.state, "data_dir", settings.data_dir))
    result = build_report_output(payload, db_path=db_path, data_dir=data_dir)
    return Response(
        content=result["content"].encode("utf-8"),
        media_type=result["content_type"],
        headers={
            "Content-Disposition": f'attachment; filename="{result["filename"]}"'
        },
    )
