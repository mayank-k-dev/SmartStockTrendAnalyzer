"""CSV upload preview, validation/analytics, and CSV export router."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, Form, Request, Response, UploadFile

from backend.config import settings
from backend.schemas import CsvExportRequest, CsvPreviewResponse, SingleAnalysisResponse
from backend.services.engine import parse_uploaded_csv_bytes
from backend.services.workflows import analyze_uploaded_csv, build_csv_export

router = APIRouter(prefix="/csv", tags=["CSV"])


@router.post("/preview", response_model=CsvPreviewResponse)
async def preview_csv_upload(
    file: UploadFile = File(...),
) -> CsvPreviewResponse:
    """Validate uploaded historical stock CSV structure without fabricating prices."""
    file_bytes = await file.read()
    _, preview_meta = parse_uploaded_csv_bytes(file_bytes, file.filename or "")
    return CsvPreviewResponse(**preview_meta)


@router.post("/analyze", response_model=SingleAnalysisResponse)
async def analyze_csv_upload(
    request: Request,
    file: UploadFile = File(...),
    symbol: Optional[str] = Form(default=None),
    save_to_sqlite: bool = Form(default=False),
) -> SingleAnalysisResponse:
    """Preprocess and run Phase 2 analytics on an uploaded historical CSV file."""
    db_path = Path(getattr(request.app.state, "db_path", settings.db_path))
    file_bytes = await file.read()
    result = analyze_uploaded_csv(
        file_bytes=file_bytes,
        filename=file.filename or "",
        symbol_override=symbol,
        save_to_sqlite=save_to_sqlite,
        db_path=db_path,
    )
    return SingleAnalysisResponse(**result)


@router.post("/export")
def export_results_to_csv(
    payload: CsvExportRequest,
    request: Request,
) -> Response:
    """Export single-stock analytics, comparison summary, or portfolio breakdown as CSV."""
    db_path = Path(getattr(request.app.state, "db_path", settings.db_path))
    data_dir = Path(getattr(request.app.state, "data_dir", settings.data_dir))
    csv_bytes, filename = build_csv_export(payload, db_path=db_path, data_dir=data_dir)
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
