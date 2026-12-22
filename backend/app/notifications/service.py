from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.base import utc_now
from app.models.core_models import Installation, TrackerSubscription, UserPreference
from app.models.engagement_models import (
    NotificationDeliveryAttempt,
    NotificationEvent,
    Reminder,
)

IMPORTANT_EVENT_TYPES = {
    "deadline_changed",
    "deadline_approaching",
    "exam_approaching",
    "source_unavailable",
    "source_recovered",
}


def _is_within_quiet_hours(pref: UserPreference | None, now_dt: datetime) -> bool:
    if not pref or not pref.quiet_hours_enabled:
        return False
    try:
        sh, sm = map(int, pref.quiet_hours_start.split(":"))
        eh, em = map(int, pref.quiet_hours_end.split(":"))
    except ValueError:
        return False

    cur = now_dt.hour * 60 + now_dt.minute
    start = sh * 60 + sm
    end = eh * 60 + em
    if start < end:
        return start <= cur < end
    return cur >= start or cur < end


def _get_fcm_access_token() -> str | None:
    """Obtain OAuth2 token for FCM HTTP v1 using google-auth if configured."""
    settings = get_settings()
    if not settings.fcm_enabled or not settings.fcm_service_account_json_path:
        return None
    try:
        from google.auth.transport.requests import Request  # type: ignore
        from google.oauth2 import service_account  # type: ignore

        creds = service_account.Credentials.from_service_account_file(
            settings.fcm_service_account_json_path,
            scopes=["https://www.googleapis.com/auth/firebase.messaging"],
        )
        creds.refresh(Request())
        return creds.token
    except Exception:
        return None


async def send_fcm_push(
    token: str, title: str, body: str, deep_link: str, data: dict[str, Any]
) -> tuple[bool, str | None, str | None]:
    settings = get_settings()
    if not settings.fcm_enabled or not settings.fcm_project_id:
        return False, None, "fcm_not_configured"
    access_token = _get_fcm_access_token()
    if not access_token:
        return False, None, "fcm_auth_unavailable"

    url = f"https://fcm.googleapis.com/v1/projects/{settings.fcm_project_id}/messages:send"
    str_data = {k: str(v) for k, v in data.items() if v is not None}
    str_data["deep_link"] = deep_link
    payload = {
        "message": {
            "token": token,
            "notification": {"title": title, "body": body[:240]},
            "data": str_data,
            "android": {"priority": "HIGH"},
        }
    }
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {access_token}"},
                json=payload,
            )
            if resp.status_code == 200:
                return True, resp.json().get("name"), None
            return False, None, f"fcm_http_{resp.status_code}: {resp.text[:200]}"
    except Exception as exc:
        return False, None, f"fcm_error: {exc}"


async def create_and_deliver_notification(
    db: Session,
    *,
    installation: Installation,
    event_type: str,
    title: str,
    body: str,
    dedup_key: str,
    deep_link: str = "/notices",
    tracker_id: str | None = None,
    notice_id: str | None = None,
    priority: str = "normal",
    payload: dict[str, Any] | None = None,
) -> NotificationEvent | None:
    """Create a deduplicated in-app notification and attempt FCM push if enabled."""
    existing = db.execute(
        select(NotificationEvent).where(
            NotificationEvent.installation_id == installation.id,
            NotificationEvent.dedup_key == dedup_key[:191],
        )
    ).scalar_one_or_none()
    if existing:
        return None  # Duplicate prevented

    pref = db.execute(
        select(UserPreference).where(UserPreference.installation_id == installation.id)
    ).scalar_one_or_none()

    # Always store in-app inbox event so user sees it even if push fails or is suppressed
    event = NotificationEvent(
        installation_id=installation.id,
        tracker_id=tracker_id,
        notice_id=notice_id,
        event_type=event_type,
        title=title[:255],
        body=body,
        deep_link=deep_link,
        dedup_key=dedup_key[:191],
        priority=priority,
        payload_json=payload or {},
    )
    db.add(event)
    db.flush()

    now = utc_now()
    db.add(
        NotificationDeliveryAttempt(
            event_id=event.id,
            channel="in_app",
            status="stored",
            attempted_at=now,
        )
    )

    # Decide whether push should fire
    mode = pref.notification_mode if pref else "all"
    should_push = True
    skip_reason = None
    if mode == "important" and event_type not in IMPORTANT_EVENT_TYPES:
        should_push = False
        skip_reason = "skipped_mode_important_only"
    elif mode == "daily_summary" and event_type not in {"deadline_approaching", "exam_approaching"}:
        should_push = False
        skip_reason = "skipped_daily_summary"
    elif _is_within_quiet_hours(pref, now) and priority != "high":
        should_push = False
        skip_reason = "skipped_quiet_hours"
    elif not installation.fcm_token:
        should_push = False
        skip_reason = "skipped_no_token"

    if not should_push:
        db.add(
            NotificationDeliveryAttempt(
                event_id=event.id,
                channel="fcm",
                status=skip_reason or "skipped_no_token",
                attempted_at=now,
            )
        )
    else:
        ok, msg_id, err = await send_fcm_push(
            installation.fcm_token or "",
            title=title,
            body=body,
            deep_link=deep_link,
            data={"event_id": event.id, "event_type": event_type, "notice_id": notice_id or ""},
        )
        db.add(
            NotificationDeliveryAttempt(
                event_id=event.id,
                channel="fcm",
                status="sent" if ok else "failed",
                provider_message_id=msg_id,
                error_message=err,
                attempted_at=now,
            )
        )

    db.commit()
    db.refresh(event)
    return event


def _matches_keywords(text: str, keywords: list[str]) -> bool:
    if not keywords:
        return True
    lower = text.lower()
    return any(k.strip().lower() in lower for k in keywords if k.strip())


async def notify_source_subscribers(
    db: Session,
    *,
    source_id: str,
    event_type: str,
    title: str,
    body: str,
    dedup_suffix: str,
    notice_id: str | None = None,
    match_text: str = "",
    priority: str = "normal",
    payload: dict[str, Any] | None = None,
) -> int:
    """Fan out one detected change to every active subscribed installation without duplicate monitoring."""
    subs = list(
        db.execute(
            select(TrackerSubscription).where(
                TrackerSubscription.source_id == source_id,
                TrackerSubscription.is_active.is_(True),
            )
        )
        .scalars()
        .all()
    )
    sent_count = 0
    for sub in subs:
        if event_type == "new_notice" and not sub.notify_on_new:
            continue
        if event_type in {"updated_notice", "content_updated", "document_updated"} and not sub.notify_on_update:
            continue
        if event_type == "deadline_changed" and not sub.notify_on_deadline_change:
            continue
        if event_type in {"source_unavailable", "source_recovered"} and not sub.notify_on_error:
            continue
        if match_text and sub.keywords_filter and not _matches_keywords(match_text, sub.keywords_filter):
            continue

        inst = db.get(Installation, sub.installation_id)
        if not inst or not inst.is_active:
            continue

        deep_link = f"/notices/{notice_id}" if notice_id else f"/trackers/{sub.tracker_id}"
        ev = await create_and_deliver_notification(
            db,
            installation=inst,
            event_type=event_type,
            title=title,
            body=body,
            dedup_key=f"{event_type}:{sub.tracker_id}:{dedup_suffix}",
            deep_link=deep_link,
            tracker_id=sub.tracker_id,
            notice_id=notice_id,
            priority=priority,
            payload=payload,
        )
        if ev is not None:
            sent_count += 1
    return sent_count


async def dispatch_due_deadline_reminders(db: Session) -> int:
    """Check approaching reminder dates (7, 3, 1, 0 days before) and emit deduplicated alerts."""
    now = utc_now()
    reminders = list(
        db.execute(
            select(Reminder).where(
                Reminder.is_completed.is_(False),
                Reminder.event_date >= now - timedelta(days=1),
                Reminder.event_date <= now + timedelta(days=8),
            )
        )
        .scalars()
        .all()
    )
    created = 0
    for rem in reminders:
        ev_date = rem.event_date
        if ev_date.tzinfo is None:
            ev_date = ev_date.replace(tzinfo=timezone.utc)
        days_left = (ev_date.date() - now.date()).days
        if days_left not in (rem.offset_days or [7, 3, 1, 0]):
            continue
        inst = db.get(Installation, rem.installation_id)
        if not inst or not inst.is_active:
            continue
        pref = db.execute(
            select(UserPreference).where(UserPreference.installation_id == inst.id)
        ).scalar_one_or_none()
        if pref and not pref.deadline_reminders_enabled:
            continue
        when_label = "Today" if days_left == 0 else f"In {days_left} day(s)"
        ev_type = "exam_approaching" if rem.event_type == "exam_date" else "deadline_approaching"
        ev = await create_and_deliver_notification(
            db,
            installation=inst,
            event_type=ev_type,
            title=f"{when_label}: {rem.title}",
            body=f"Reminder for {rem.title} on {ev_date.strftime('%d %B %Y')}.",
            dedup_key=f"reminder:{rem.id}:{days_left}",
            deep_link=f"/notices/{rem.notice_id}" if rem.notice_id else "/calendar",
            notice_id=rem.notice_id,
            priority="high" if days_left <= 1 else "normal",
        )
        if ev:
            created += 1
    return created
