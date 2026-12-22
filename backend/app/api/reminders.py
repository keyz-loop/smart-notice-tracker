from __future__ import annotations

from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_installation
from app.database.session import get_db
from app.models.core_models import Installation
from app.models.engagement_models import Reminder
from app.schemas.common import ApiResponse, ReminderCreateRequest, ReminderUpdateRequest

router = APIRouter(prefix="/reminders", tags=["Calendar & Reminders"])


def _serialize(r: Reminder) -> dict:
    return {
        "id": r.id,
        "notice_id": r.notice_id,
        "title": r.title,
        "event_type": r.event_type,
        "event_date": r.event_date.isoformat(),
        "offset_days": r.offset_days or [7, 3, 1, 0],
        "is_user_confirmed": r.is_user_confirmed,
        "is_completed": r.is_completed,
        "notes": r.notes,
        "source_url": r.source_url,
    }


@router.get("", response_model=ApiResponse[list[dict]])
def list_reminders(
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[list[dict]]:
    rows = list(
        db.execute(
            select(Reminder)
            .where(Reminder.installation_id == inst.id)
            .order_by(Reminder.event_date.asc())
        )
        .scalars()
        .all()
    )
    return ApiResponse(data=[_serialize(r) for r in rows])


@router.post("", response_model=ApiResponse[dict], status_code=status.HTTP_201_CREATED)
def create_reminder(
    payload: ReminderCreateRequest,
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    ev_dt = payload.event_date
    if ev_dt.tzinfo is None:
        ev_dt = ev_dt.replace(tzinfo=timezone.utc)
    offsets = sorted({d for d in payload.offset_days if d in {0, 1, 3, 7, 14}}, reverse=True) or [7, 3, 1, 0]
    rem = Reminder(
        installation_id=inst.id,
        notice_id=payload.notice_id,
        title=payload.title.strip(),
        event_type=payload.event_type,
        event_date=ev_dt,
        offset_days=offsets,
        is_user_confirmed=payload.is_user_confirmed,
        notes=payload.notes,
        source_url=payload.source_url,
    )
    db.add(rem)
    db.commit()
    db.refresh(rem)
    return ApiResponse(message="Reminder saved.", data=_serialize(rem))


@router.patch("/{reminder_id}", response_model=ApiResponse[dict])
def update_reminder(
    reminder_id: str,
    payload: ReminderUpdateRequest,
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    rem = db.execute(
        select(Reminder).where(Reminder.id == reminder_id, Reminder.installation_id == inst.id)
    ).scalar_one_or_none()
    if not rem:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        if k == "event_date" and v is not None and v.tzinfo is None:
            v = v.replace(tzinfo=timezone.utc)
        setattr(rem, k, v)
    db.commit()
    db.refresh(rem)
    return ApiResponse(message="Reminder updated.", data=_serialize(rem))


@router.delete("/{reminder_id}", response_model=ApiResponse[dict])
def delete_reminder(
    reminder_id: str,
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    rem = db.execute(
        select(Reminder).where(Reminder.id == reminder_id, Reminder.installation_id == inst.id)
    ).scalar_one_or_none()
    if not rem:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found.")
    db.delete(rem)
    db.commit()
    return ApiResponse(message="Reminder deleted.", data={"deleted_id": reminder_id})


@router.get("/{reminder_id}/ics")
def export_reminder_ics(
    reminder_id: str,
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> Response:
    """Export standard iCalendar (.ics) event for phone calendar import."""
    rem = db.execute(
        select(Reminder).where(Reminder.id == reminder_id, Reminder.installation_id == inst.id)
    ).scalar_one_or_none()
    if not rem:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found.")
    dt_str = rem.event_date.strftime("%Y%m%d")
    desc = (rem.notes or "Verify final date on the official public notice.").replace("\n", "\\n")
    if rem.source_url:
        desc += f"\\nSource: {rem.source_url}"
    ics = (
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Smart Notice Tracker//EN\r\n"
        "BEGIN:VEVENT\r\n"
        f"UID:{rem.id}@smartnoticetracker\r\n"
        f"DTSTART;VALUE=DATE:{dt_str}\r\n"
        f"SUMMARY:{rem.title}\r\n"
        f"DESCRIPTION:{desc}\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    return Response(
        content=ics,
        media_type="text/calendar",
        headers={"Content-Disposition": f'attachment; filename="reminder-{rem.id[:8]}.ics"'},
    )
