from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.security import canonicalize_url, url_hash, validate_public_url
from app.database.session import get_db
from app.models.core_models import Installation, PublicSource, Tracker
from app.models.engagement_models import (
    AdminAuditEvent,
    FeedbackReport,
    NotificationDeliveryAttempt,
    NotificationEvent,
    ServiceAnnouncement,
)
from app.models.monitoring_models import AISummary, MonitoringAttempt, MonitoringJob, Notice
from app.monitoring.engine import run_source_check
from app.schemas.common import (
    AdminAnnouncementCreateRequest,
    AdminFeedbackUpdateRequest,
    AdminSourceCreateRequest,
    AdminSourceUpdateRequest,
    ApiResponse,
    SourceResponse,
)

router = APIRouter(prefix="/admin", tags=["Admin Dashboard"])


def _audit(
    db: Session,
    actor: str,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    details: dict | None = None,
    ip: str | None = None,
) -> None:
    db.add(
        AdminAuditEvent(
            actor=actor,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details_json=details or {},
            ip_address=ip,
        )
    )


@router.get("/overview", response_model=ApiResponse[dict])
def admin_overview(
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    active_installs = db.execute(
        select(func.count(Installation.id)).where(Installation.is_active.is_(True))
    ).scalar_one()
    active_trackers = db.execute(
        select(func.count(Tracker.id)).where(
            Tracker.is_deleted.is_(False), Tracker.is_paused.is_(False)
        )
    ).scalar_one()
    total_sources = db.execute(select(func.count(PublicSource.id))).scalar_one()
    verified_sources = db.execute(
        select(func.count(PublicSource.id)).where(
            PublicSource.is_catalog_verified.is_(True), PublicSource.is_catalog_listed.is_(True)
        )
    ).scalar_one()
    successful_checks = db.execute(
        select(func.count(MonitoringAttempt.id)).where(
            MonitoringAttempt.outcome.in_(["no_new_notices", "new_notices_found", "baseline_established"])
        )
    ).scalar_one()
    failed_checks = db.execute(
        select(func.count(MonitoringAttempt.id)).where(
            MonitoringAttempt.outcome.in_(
                ["website_unavailable", "unsupported_website", "page_extraction_failed", "document_processing_failed"]
            )
        )
    ).scalar_one()
    pending_jobs = db.execute(
        select(func.count(MonitoringJob.id)).where(MonitoringJob.status.in_(["pending", "running"]))
    ).scalar_one()
    total_notices = db.execute(select(func.count(Notice.id))).scalar_one()
    new_notices = db.execute(
        select(func.count(Notice.id)).where(Notice.is_baseline_item.is_(False))
    ).scalar_one()
    notif_total = db.execute(select(func.count(NotificationEvent.id))).scalar_one()
    fcm_sent = db.execute(
        select(func.count(NotificationDeliveryAttempt.id)).where(
            NotificationDeliveryAttempt.channel == "fcm",
            NotificationDeliveryAttempt.status == "sent",
        )
    ).scalar_one()
    fcm_failed = db.execute(
        select(func.count(NotificationDeliveryAttempt.id)).where(
            NotificationDeliveryAttempt.channel == "fcm",
            NotificationDeliveryAttempt.status == "failed",
        )
    ).scalar_one()
    ai_summaries = db.execute(select(func.count(AISummary.id))).scalar_one()
    ai_cost = float(
        db.execute(select(func.coalesce(func.sum(AISummary.estimated_cost_usd), 0.0))).scalar_one()
    )
    ai_in_tokens = int(
        db.execute(select(func.coalesce(func.sum(AISummary.input_tokens), 0))).scalar_one()
    )
    ai_out_tokens = int(
        db.execute(select(func.coalesce(func.sum(AISummary.output_tokens), 0))).scalar_one()
    )
    open_reports = db.execute(
        select(func.count(FeedbackReport.id)).where(FeedbackReport.status == "open")
    ).scalar_one()

    # Honest illustrative infrastructure cost estimate (clearly labeled)
    est_infra_monthly_usd = 0.0
    if active_trackers > 200:
        est_infra_monthly_usd = 12.0
    elif active_trackers > 0:
        est_infra_monthly_usd = 5.0

    return ApiResponse(
        data={
            "active_installations": active_installs,
            "active_trackers": active_trackers,
            "total_sources": total_sources,
            "verified_catalog_sources": verified_sources,
            "successful_checks": successful_checks,
            "failed_checks": failed_checks,
            "pending_jobs": pending_jobs,
            "total_notices": total_notices,
            "new_notices_detected": new_notices,
            "notifications_created": notif_total,
            "fcm_sent": fcm_sent,
            "fcm_failed": fcm_failed,
            "ai_summaries_cached": ai_summaries,
            "ai_input_tokens": ai_in_tokens,
            "ai_output_tokens": ai_out_tokens,
            "ai_estimated_cost_usd": round(ai_cost, 4),
            "estimated_infra_monthly_usd": est_infra_monthly_usd,
            "estimated_infra_note": "Illustrative low-cost tier estimate (free pilot to starter cloud); not live cloud billing.",
            "open_feedback_reports": open_reports,
        }
    )


@router.get("/sources", response_model=ApiResponse[list[SourceResponse]])
def admin_list_sources(
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[list[SourceResponse]]:
    rows = list(db.execute(select(PublicSource).order_by(PublicSource.name.asc())).scalars().all())
    return ApiResponse(data=[SourceResponse.model_validate(s) for s in rows])


@router.post("/sources", response_model=ApiResponse[SourceResponse], status_code=status.HTTP_201_CREATED)
def admin_create_source(
    payload: AdminSourceCreateRequest,
    request: Request,
    admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[SourceResponse]:
    valid, err = validate_public_url(payload.url)
    if not valid:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err or "Invalid URL.")
    canon = canonicalize_url(payload.url)
    h = url_hash(canon)
    if db.execute(select(PublicSource).where(PublicSource.canonical_url_hash == h)).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Source URL already exists.")
    src = PublicSource(
        url=canon,
        canonical_url_hash=h,
        **payload.model_dump(exclude={"url"}),
    )
    db.add(src)
    db.flush()
    _audit(db, admin, "create_source", "public_source", src.id, {"url": canon}, request.client.host if request.client else None)
    db.commit()
    db.refresh(src)
    return ApiResponse(message="Source added.", data=SourceResponse.model_validate(src))


@router.patch("/sources/{source_id}", response_model=ApiResponse[SourceResponse])
def admin_update_source(
    source_id: str,
    payload: AdminSourceUpdateRequest,
    request: Request,
    admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[SourceResponse]:
    src = db.get(PublicSource, source_id)
    if not src:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source not found.")
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(src, k, v)
    _audit(db, admin, "update_source", "public_source", src.id, updates, request.client.host if request.client else None)
    db.commit()
    db.refresh(src)
    return ApiResponse(message="Source updated.", data=SourceResponse.model_validate(src))


@router.post("/sources/{source_id}/check-now", response_model=ApiResponse[dict])
async def admin_check_source_now(
    source_id: str,
    request: Request,
    admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    src = db.get(PublicSource, source_id)
    if not src:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source not found.")
    res = await run_source_check(db, src, trigger_type="manual")
    _audit(db, admin, "manual_check_source", "public_source", src.id, {"state": res.state}, request.client.host if request.client else None)
    db.commit()
    return ApiResponse(
        data={
            "source_id": res.source_id,
            "state": res.state,
            "ok": res.ok,
            "new_notices": res.new_notices,
            "error_message": res.error_message,
        }
    )


@router.get("/jobs", response_model=ApiResponse[list[dict]])
def admin_list_jobs(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[list[dict]]:
    stmt = select(MonitoringJob).order_by(desc(MonitoringJob.created_at)).limit(limit)
    if status_filter:
        stmt = stmt.where(MonitoringJob.status == status_filter)
    jobs = list(db.execute(stmt).scalars().all())
    return ApiResponse(
        data=[
            {
                "id": j.id,
                "source_id": j.source_id,
                "trigger_type": j.trigger_type,
                "status": j.status,
                "result_state": j.result_state,
                "attempt_count": j.attempt_count,
                "error_message": j.error_message,
                "scheduled_for": j.scheduled_for.isoformat(),
                "finished_at": j.finished_at.isoformat() if j.finished_at else None,
            }
            for j in jobs
        ]
    )


@router.get("/feedback", response_model=ApiResponse[list[dict]])
def admin_list_feedback(
    status_filter: str | None = Query(default=None, alias="status"),
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[list[dict]]:
    stmt = select(FeedbackReport).order_by(desc(FeedbackReport.created_at)).limit(100)
    if status_filter:
        stmt = stmt.where(FeedbackReport.status == status_filter)
    rows = list(db.execute(stmt).scalars().all())
    return ApiResponse(
        data=[
            {
                "id": r.id,
                "report_type": r.report_type,
                "subject": r.subject,
                "message": r.message,
                "status": r.status,
                "source_id": r.source_id,
                "notice_id": r.notice_id,
                "admin_notes": r.admin_notes,
                "contact_email": r.contact_email,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    )


@router.patch("/feedback/{report_id}", response_model=ApiResponse[dict])
def admin_update_feedback(
    report_id: str,
    payload: AdminFeedbackUpdateRequest,
    request: Request,
    admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    report = db.get(FeedbackReport, report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feedback report not found.")
    report.status = payload.status
    report.admin_notes = payload.admin_notes
    _audit(db, admin, "update_feedback", "feedback_report", report.id, {"status": payload.status}, request.client.host if request.client else None)
    db.commit()
    return ApiResponse(message="Feedback updated.", data={"id": report.id, "status": report.status})


@router.post("/announcements", response_model=ApiResponse[dict], status_code=status.HTTP_201_CREATED)
def admin_create_announcement(
    payload: AdminAnnouncementCreateRequest,
    request: Request,
    admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    ann = ServiceAnnouncement(**payload.model_dump())
    db.add(ann)
    db.flush()
    _audit(db, admin, "create_announcement", "service_announcement", ann.id, {"title": ann.title}, request.client.host if request.client else None)
    db.commit()
    db.refresh(ann)
    return ApiResponse(
        message="Announcement published.",
        data={"id": ann.id, "title": ann.title, "severity": ann.severity, "is_active": ann.is_active},
    )


@router.get("/audit", response_model=ApiResponse[list[dict]])
def admin_list_audit_events(
    limit: int = Query(default=50, ge=1, le=200),
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[list[dict]]:
    rows = list(
        db.execute(select(AdminAuditEvent).order_by(desc(AdminAuditEvent.created_at)).limit(limit))
        .scalars()
        .all()
    )
    return ApiResponse(
        data=[
            {
                "id": e.id,
                "actor": e.actor,
                "action": e.action,
                "entity_type": e.entity_type,
                "entity_id": e.entity_id,
                "details": e.details_json,
                "created_at": e.created_at.isoformat(),
            }
            for e in rows
        ]
    )
