from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_optional_installation
from app.database.session import get_db
from app.models.core_models import Installation
from app.models.engagement_models import FeedbackReport
from app.schemas.common import ApiResponse, FeedbackCreateRequest

router = APIRouter(prefix="/feedback", tags=["Feedback & Reports"])


@router.post("", response_model=ApiResponse[dict], status_code=status.HTTP_201_CREATED)
def submit_feedback(
    payload: FeedbackCreateRequest,
    inst: Installation | None = Depends(get_optional_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    allowed_types = {"general_feedback", "error_report", "broken_source", "incorrect_summary"}
    rtype = payload.report_type if payload.report_type in allowed_types else "general_feedback"
    report = FeedbackReport(
        installation_id=inst.id if inst else None,
        source_id=payload.source_id,
        notice_id=payload.notice_id,
        report_type=rtype,
        subject=payload.subject.strip(),
        message=payload.message.strip(),
        contact_email=payload.contact_email.strip() if payload.contact_email else None,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return ApiResponse(
        message="Thank you! Your report has been recorded.",
        data={"id": report.id, "status": report.status},
    )
