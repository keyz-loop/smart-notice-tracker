from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import desc, func, select, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.session import get_db
from app.models.core_models import PublicSource
from app.models.engagement_models import ServiceAnnouncement
from app.models.monitoring_models import Notice
from app.monitoring.pdf_processor import is_tesseract_available
from app.schemas.common import ApiResponse

router = APIRouter(tags=["Service Health"])


@router.get("/health")
def health() -> dict:
    return {"ok": True, "service": "smart-notice-tracker-api", "version": "1.0.0"}


@router.get("/ready")
def ready(db: Session = Depends(get_db)) -> dict:
    db.execute(text("SELECT 1"))
    return {"ok": True, "database": "connected"}


@router.get("/api/v1/status", response_model=ApiResponse[dict])
def public_status(db: Session = Depends(get_db)) -> ApiResponse[dict]:
    """Public service status & active announcements for website and mobile app."""
    settings = get_settings()
    sources_ok = db.execute(
        select(func.count(PublicSource.id)).where(
            PublicSource.is_enabled.is_(True),
            PublicSource.is_catalog_verified.is_(True),
        )
    ).scalar_one()
    sources_degraded = db.execute(
        select(func.count(PublicSource.id)).where(
            PublicSource.is_enabled.is_(True),
            PublicSource.consecutive_failures > 0,
        )
    ).scalar_one()
    notices_total = db.execute(select(func.count(Notice.id))).scalar_one()
    announcements = list(
        db.execute(
            select(ServiceAnnouncement)
            .where(ServiceAnnouncement.is_active.is_(True))
            .order_by(desc(ServiceAnnouncement.created_at))
            .limit(5)
        )
        .scalars()
        .all()
    )
    return ApiResponse(
        data={
            "status": "degraded" if sources_degraded >= max(3, sources_ok // 2 + 1) else "operational",
            "verified_sources": sources_ok,
            "sources_with_recent_errors": sources_degraded,
            "notices_indexed": notices_total,
            "ai_provider": settings.ai_provider,
            "ocr_available": is_tesseract_available(),
            "fcm_configured": settings.fcm_enabled,
            "announcements": [
                {
                    "id": a.id,
                    "title": a.title,
                    "title_hi": a.title_hi,
                    "body": a.body,
                    "severity": a.severity,
                    "created_at": a.created_at.isoformat(),
                }
                for a in announcements
            ],
        }
    )
