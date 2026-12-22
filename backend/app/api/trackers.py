from __future__ import annotations

import base64
import io

import qrcode
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_installation
from app.config import get_settings
from app.core.security import (
    canonicalize_url,
    generate_share_code,
    url_hash,
    validate_public_url,
)
from app.database.base import utc_now
from app.database.session import get_db
from app.models.core_models import (
    Installation,
    PublicSource,
    Tracker,
    TrackerSubscription,
)
from app.monitoring.engine import run_source_check
from app.schemas.common import (
    ApiResponse,
    TrackerCreateRequest,
    TrackerResponse,
    TrackerUpdateRequest,
)

router = APIRouter(prefix="/trackers", tags=["Trackers"])

STATUS_LABELS: dict[str, tuple[str, str, str]] = {
    "active": ("चालू है", "Active", "चालू बा"),
    "paused": ("रुका हुआ", "Paused", "रुकल बा"),
    "new_notice_found": ("नई सूचना मिली", "New notice found", "नया सूचना मिलल"),
    "check_failed": ("वेबसाइट चेक नहीं हो सकी", "Could not check website", "वेबसाइट चेक ना हो सकल"),
    "retrying": ("दोबारा कोशिश होगी", "Will retry soon", "फेर से कोशिश होई"),
}


def _resolve_status_code(tracker: Tracker) -> str:
    if tracker.is_paused:
        return "paused"
    src_status = tracker.source.last_status
    if src_status in {"website_unavailable"}:
        return "retrying"
    if src_status in {"unsupported_website", "page_extraction_failed", "document_processing_failed"}:
        return "check_failed"
    if tracker.user_status_label == "new_notice_found" or src_status == "new_notices_found":
        return "new_notice_found"
    return "active"


def _serialize_tracker(t: Tracker) -> TrackerResponse:
    code = _resolve_status_code(t)
    hi, en, bho = STATUS_LABELS.get(code, STATUS_LABELS["active"])
    return TrackerResponse(
        id=t.id,
        source_id=t.source_id,
        name=t.name,
        source_name=t.source.name,
        source_url=t.source.url,
        category=t.category,
        keywords=t.keywords or [],
        update_types=t.update_types or [],
        check_interval_minutes=t.check_interval_minutes,
        notification_preference=t.notification_preference,
        is_paused=t.is_paused,
        status_code=code,
        status_label_hi=hi,
        status_label_en=en,
        status_label_bho=bho,
        last_successful_check_at=t.source.last_successful_check_at,
        last_attempted_check_at=t.source.last_attempted_check_at,
        next_check_at=t.source.next_check_at,
        detected_notices_count=t.source.detected_notices_count,
        recent_error=t.source.last_error_message,
        share_code=t.share_code,
        created_via=t.created_via,
        created_at=t.created_at,
    )


def _get_owned_tracker(db: Session, inst: Installation, tracker_id: str, include_deleted: bool = False) -> Tracker:
    stmt = select(Tracker).where(Tracker.id == tracker_id, Tracker.installation_id == inst.id)
    if not include_deleted:
        stmt = stmt.where(Tracker.is_deleted.is_(False))
    t = db.execute(stmt).scalar_one_or_none()
    if not t:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tracker not found.")
    return t


def _get_or_create_source_for_url(
    db: Session, url: str, category: str, name: str | None, interval: int
) -> PublicSource:
    valid, err = validate_public_url(url)
    if not valid:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err or "Invalid URL.")
    canon = canonicalize_url(url)
    h = url_hash(canon)
    existing = db.execute(
        select(PublicSource).where(PublicSource.canonical_url_hash == h)
    ).scalar_one_or_none()
    if existing:
        return existing

    src = PublicSource(
        url=canon,
        canonical_url_hash=h,
        name=(name or canon)[:250],
        category=category,
        check_interval_minutes=interval,
        is_catalog_verified=False,
        is_catalog_listed=False,
        is_supported=True,
        is_enabled=True,
    )
    db.add(src)
    db.flush()
    return src


@router.get("", response_model=ApiResponse[list[TrackerResponse]])
def list_trackers(
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[list[TrackerResponse]]:
    trackers = list(
        db.execute(
            select(Tracker)
            .where(Tracker.installation_id == inst.id, Tracker.is_deleted.is_(False))
            .order_by(Tracker.created_at.desc())
        )
        .scalars()
        .all()
    )
    return ApiResponse(data=[_serialize_tracker(t) for t in trackers])


@router.post("", response_model=ApiResponse[TrackerResponse], status_code=status.HTTP_201_CREATED)
async def create_tracker(
    payload: TrackerCreateRequest,
    run_baseline: bool = True,
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[TrackerResponse]:
    """Create a tracker referencing a shared PublicSource and optionally establish baseline immediately."""
    settings = get_settings()
    interval = max(
        settings.min_check_interval_minutes,
        min(payload.check_interval_minutes, settings.max_check_interval_minutes),
    )

    if payload.source_id:
        source = db.get(PublicSource, payload.source_id)
        if not source or not source.is_enabled:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Selected public source was not found or is disabled.",
            )
    elif payload.url:
        source = _get_or_create_source_for_url(
            db, payload.url, payload.category, payload.name, interval
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide either source_id or a valid public website url.",
        )

    tracker_name = (payload.name or source.name)[:250]
    tracker = Tracker(
        installation_id=inst.id,
        source_id=source.id,
        name=tracker_name,
        category=payload.category or source.category,
        keywords=[k.strip() for k in payload.keywords if k.strip()],
        update_types=payload.update_types,
        check_interval_minutes=interval,
        notification_preference=payload.notification_preference,
        share_code=generate_share_code(),
        created_via=payload.created_via,
        user_status_label="active",
    )
    db.add(tracker)
    db.flush()

    update_set = set(payload.update_types)
    sub = TrackerSubscription(
        installation_id=inst.id,
        source_id=source.id,
        tracker_id=tracker.id,
        is_active=True,
        notify_on_new="new_notice" in update_set,
        notify_on_update=("updated_notice" in update_set or "new_pdf" in update_set),
        notify_on_deadline_change="deadline_changed" in update_set,
        keywords_filter=tracker.keywords,
    )
    db.add(sub)
    db.commit()

    # Initial baseline check if source hasn't been checked yet
    if run_baseline and not source.baseline_established:
        await run_source_check(db, source, trigger_type="baseline", generate_summaries=False)

    db.refresh(tracker)
    return ApiResponse(
        message="Tracker created successfully.",
        data=_serialize_tracker(tracker),
    )


@router.get("/shared/{share_code}", response_model=ApiResponse[dict])
def get_shared_tracker_config(
    share_code: str,
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    """Return ONLY public tracker configuration for confirmation — never private user identifiers."""
    tracker = db.execute(
        select(Tracker).where(
            Tracker.share_code == share_code.strip().upper(),
            Tracker.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if not tracker:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shared tracker link not found.")
    return ApiResponse(
        data={
            "share_code": tracker.share_code,
            "name": tracker.name,
            "source_id": tracker.source_id,
            "source_name": tracker.source.name,
            "source_url": tracker.source.url,
            "category": tracker.category,
            "keywords": tracker.keywords or [],
            "update_types": tracker.update_types or [],
            "check_interval_minutes": tracker.check_interval_minutes,
        }
    )


@router.get("/{tracker_id}", response_model=ApiResponse[TrackerResponse])
def get_tracker(
    tracker_id: str,
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[TrackerResponse]:
    t = _get_owned_tracker(db, inst, tracker_id)
    t.last_viewed_at = utc_now()
    db.commit()
    return ApiResponse(data=_serialize_tracker(t))


@router.patch("/{tracker_id}", response_model=ApiResponse[TrackerResponse])
def update_tracker(
    tracker_id: str,
    payload: TrackerUpdateRequest,
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[TrackerResponse]:
    t = _get_owned_tracker(db, inst, tracker_id)
    if payload.name is not None:
        t.name = payload.name.strip()[:250] or t.name
    if payload.url is not None:
        new_source = _get_or_create_source_for_url(
            db, payload.url, t.category, t.name, t.check_interval_minutes
        )
        t.source_id = new_source.id
        if t.subscription:
            t.subscription.source_id = new_source.id
    if payload.keywords is not None:
        cleaned = [k.strip() for k in payload.keywords if k.strip()]
        t.keywords = cleaned
        if t.subscription:
            t.subscription.keywords_filter = cleaned
    if payload.update_types is not None:
        t.update_types = payload.update_types
        if t.subscription:
            u = set(payload.update_types)
            t.subscription.notify_on_new = "new_notice" in u
            t.subscription.notify_on_update = "updated_notice" in u or "new_pdf" in u
            t.subscription.notify_on_deadline_change = "deadline_changed" in u
    if payload.check_interval_minutes is not None:
        settings = get_settings()
        t.check_interval_minutes = max(
            settings.min_check_interval_minutes,
            min(payload.check_interval_minutes, settings.max_check_interval_minutes),
        )
    if payload.notification_preference is not None:
        t.notification_preference = payload.notification_preference
    db.commit()
    db.refresh(t)
    return ApiResponse(message="Tracker updated.", data=_serialize_tracker(t))


@router.post("/{tracker_id}/pause", response_model=ApiResponse[TrackerResponse])
def pause_tracker(
    tracker_id: str,
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[TrackerResponse]:
    t = _get_owned_tracker(db, inst, tracker_id)
    t.is_paused = True
    t.user_status_label = "paused"
    if t.subscription:
        t.subscription.is_active = False
    db.commit()
    db.refresh(t)
    return ApiResponse(message="Tracker paused.", data=_serialize_tracker(t))


@router.post("/{tracker_id}/resume", response_model=ApiResponse[TrackerResponse])
def resume_tracker(
    tracker_id: str,
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[TrackerResponse]:
    t = _get_owned_tracker(db, inst, tracker_id)
    t.is_paused = False
    t.user_status_label = "active"
    if t.subscription:
        t.subscription.is_active = True
    db.commit()
    db.refresh(t)
    return ApiResponse(message="Tracker resumed.", data=_serialize_tracker(t))


@router.post("/{tracker_id}/check-now", response_model=ApiResponse[dict])
async def check_tracker_now(
    tracker_id: str,
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    """Trigger an immediate check on the tracker's shared source."""
    t = _get_owned_tracker(db, inst, tracker_id)
    summary = await run_source_check(db, t.source, trigger_type="manual")
    db.refresh(t)
    return ApiResponse(
        message="Check completed." if summary.ok else (summary.error_message or "Website could not be checked."),
        data={
            "tracker": _serialize_tracker(t).model_dump(),
            "check_state": summary.state,
            "ok": summary.ok,
            "new_notices": summary.new_notices,
            "updated_notices": summary.updated_notices,
            "deadlines_changed": summary.deadlines_changed,
            "documents_processed": summary.documents_processed,
            "error_message": summary.error_message,
        },
    )


@router.get("/{tracker_id}/share", response_model=ApiResponse[dict])
def share_tracker(
    tracker_id: str,
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    """Generate a shareable public link and base64 QR code PNG (no private data included)."""
    t = _get_owned_tracker(db, inst, tracker_id)
    settings = get_settings()
    share_url = f"{settings.website_base_url.rstrip('/')}/share/{t.share_code}"
    qr = qrcode.QRCode(version=1, box_size=6, border=2)
    qr.add_data(share_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0D3B66", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    qr_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return ApiResponse(
        data={
            "share_code": t.share_code,
            "share_url": share_url,
            "qr_png_base64": f"data:image/png;base64,{qr_b64}",
            "share_text": f"Track {t.name} ({t.source.url}) on Smart Notice Tracker: {share_url}",
        }
    )


@router.delete("/{tracker_id}", response_model=ApiResponse[dict])
def delete_tracker(
    tracker_id: str,
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    """Soft-delete tracker so Undo works safely."""
    t = _get_owned_tracker(db, inst, tracker_id)
    t.is_deleted = True
    t.deleted_at = utc_now()
    if t.subscription:
        t.subscription.is_active = False
    db.commit()
    return ApiResponse(
        message="Tracker deleted. You can undo this action.",
        data={"deleted_tracker_id": t.id, "can_undo": True},
    )


@router.post("/{tracker_id}/restore", response_model=ApiResponse[TrackerResponse])
def restore_tracker(
    tracker_id: str,
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[TrackerResponse]:
    """Undo a soft-deleted tracker."""
    t = _get_owned_tracker(db, inst, tracker_id, include_deleted=True)
    t.is_deleted = False
    t.deleted_at = None
    if t.subscription:
        t.subscription.is_active = not t.is_paused
    db.commit()
    db.refresh(t)
    return ApiResponse(message="Tracker restored.", data=_serialize_tracker(t))
