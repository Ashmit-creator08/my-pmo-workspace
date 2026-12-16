from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from app.core.security import AuthenticatedUser, get_current_user
from app.models.reports import (
    ReportCommentaryUpdate,
    ReportDownloadResponse,
    ReportGenerateRequest,
    ReportListResponse,
    ReportOut,
)
from app.services import report_service

router = APIRouter(prefix="/reports", tags=["reports"])


@router.post("/generate", response_model=ReportOut, status_code=201)
def generate_report(
    payload: ReportGenerateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> ReportOut:
    return report_service.generate_report(user, payload)


@router.get("", response_model=ReportListResponse)
def list_reports(
    project_id: UUID | None = Query(default=None),
    report_type: str | None = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
) -> ReportListResponse:
    items = report_service.list_reports(
        user,
        project_id=project_id,
        report_type=report_type,
    )
    return ReportListResponse(items=items, total=len(items))


@router.get("/{report_id}", response_model=ReportOut)
def get_report(
    report_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> ReportOut:
    return report_service.get_report(user, report_id)


@router.patch("/{report_id}/commentary", response_model=ReportOut)
def update_commentary(
    report_id: UUID,
    payload: ReportCommentaryUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
) -> ReportOut:
    return report_service.update_commentary(user, report_id, payload)


@router.get("/{report_id}/download-url", response_model=ReportDownloadResponse)
def download_url(
    report_id: UUID,
    expires_in: int = Query(default=3600, ge=60, le=86_400),
    user: AuthenticatedUser = Depends(get_current_user),
) -> ReportDownloadResponse:
    url = report_service.create_signed_download_url(
        user,
        report_id,
        expires_in=expires_in,
    )
    return ReportDownloadResponse(
        report_id=report_id,
        url=url,
        expires_in=expires_in,
    )


@router.get("/{report_id}/pdf")
def download_pdf(
    report_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> Response:
    """Direct PDF bytes for local/testing when signed URLs are inconvenient."""
    data = report_service.download_pdf_bytes(user, report_id)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="report-{report_id}.pdf"',
        },
    )
