from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_installation
from app.database.base import utc_now
from app.database.session import get_db
from app.models.core_models import Installation
from app.models.engagement_models import NotificationEvent
from app.schemas.common import ApiResponse, FCMTokenRequest

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.post("/token", response_model=ApiResponse[dict])
def register_fcm_token(
    payload: FCMTokenRequest,
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    inst.fcm_token = payload.fcm_token.strip()
    inst.fcm_token_updated_at = utc_now()
    db.commit()
    return ApiResponse(
        message="Push notification token registered.",
        data={"registered": True},
    )


@router.get("/inbox", response_model=ApiResponse[dict])
def list_inbox(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    stmt = select(NotificationEvent).where(NotificationEvent.installation_id == inst.id)
    if unread_only:
        stmt = stmt.where(NotificationEvent.is_read.is_(False))
    items = list(
        db.execute(stmt.order_by(desc(NotificationEvent.created_at)).limit(limit)).scalars().all()
    )
    unread_count = db.execute(
        select(func.count(NotificationEvent.id)).where(
            NotificationEvent.installation_id == inst.id,
            NotificationEvent.is_read.is_(False),
        )
    ).scalar_one()

    return ApiResponse(
        data={
            "unread_count": unread_count,
            "items": [
                {
                    "id": e.id,
                    "event_type": e.event_type,
                    "title": e.title,
                    "body": e.body,
                    "deep_link": e.deep_link,
                    "tracker_id": e.tracker_id,
                    "notice_id": e.notice_id,
                    "priority": e.priority,
                    "is_read": e.is_read,
                    "created_at": e.created_at.isoformat(),
                    "payload": e.payload_json,
                }
                for e in items
            ],
        }
    )


@router.post("/{event_id}/read", response_model=ApiResponse[dict])
def mark_read(
    event_id: str,
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    ev = db.execute(
        select(NotificationEvent).where(
            NotificationEvent.id == event_id, NotificationEvent.installation_id == inst.id
        )
    ).scalar_one_or_none()
    if not ev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    ev.is_read = True
    ev.read_at = utc_now()
    db.commit()
    return ApiResponse(data={"id": ev.id, "is_read": True})


@router.post("/read-all", response_model=ApiResponse[dict])
def mark_all_read(
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    rows = list(
        db.execute(
            select(NotificationEvent).where(
                NotificationEvent.installation_id == inst.id,
                NotificationEvent.is_read.is_(False),
            )
        )
        .scalars()
        .all()
    )
    now = utc_now()
    for ev in rows:
        ev.is_read = True
        ev.read_at = now
    db.commit()
    return ApiResponse(data={"marked_read": len(rows)})
