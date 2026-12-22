from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.models.core_models import Installation

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class NotificationEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Deduplicated notification event for an anonymous installation (in-app inbox + push)."""

    __tablename__ = "notification_events"
    __table_args__ = (
        UniqueConstraint("installation_id", "dedup_key", name="uq_notification_dedup"),
        Index("ix_notif_install_created", "installation_id", "created_at"),
    )

    installation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("installations.id", ondelete="CASCADE"), nullable=False
    )
    tracker_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("trackers.id", ondelete="SET NULL"), nullable=True
    )
    notice_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("notices.id", ondelete="SET NULL"), nullable=True
    )
    event_type: Mapped[str] = mapped_column(
        String(48), nullable=False
    )  # new_notice | updated_notice | deadline_changed | deadline_approaching | exam_approaching | source_unavailable | source_recovered | announcement
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    deep_link: Mapped[str] = mapped_column(String(255), default="/notices", nullable=False)
    dedup_key: Mapped[str] = mapped_column(String(191), nullable=False)
    priority: Mapped[str] = mapped_column(String(16), default="normal", nullable=False)  # high | normal | low
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    deliveries: Mapped[list[NotificationDeliveryAttempt]] = relationship(
        back_populates="event", cascade="all, delete-orphan"
    )


class NotificationDeliveryAttempt(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Push delivery tracking (FCM / in_app_only / suppressed_quiet_hours)."""

    __tablename__ = "notification_delivery_attempts"

    event_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("notification_events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    channel: Mapped[str] = mapped_column(String(32), default="in_app", nullable=False)  # fcm | in_app
    status: Mapped[str] = mapped_column(String(32), default="stored", nullable=False)  # sent | stored | failed | skipped_quiet_hours | skipped_no_token
    provider_message_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    event: Mapped[NotificationEvent] = relationship(back_populates="deliveries")


class SavedNotice(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Offline/bookmarked notice for an installation."""

    __tablename__ = "saved_notices"
    __table_args__ = (
        UniqueConstraint("installation_id", "notice_id", name="uq_saved_notice"),
    )

    installation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("installations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    notice_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("notices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    installation: Mapped["Installation"] = relationship("Installation", back_populates="saved_notices")  # type: ignore[name-defined]


class Reminder(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Deadline / exam / interview / custom reminder with configurable offsets."""

    __tablename__ = "reminders"
    __table_args__ = (Index("ix_reminders_install_date", "installation_id", "event_date"),)

    installation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("installations.id", ondelete="CASCADE"), nullable=False
    )
    notice_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("notices.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    event_type: Mapped[str] = mapped_column(String(48), default="application_deadline", nullable=False)
    event_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    offset_days: Mapped[list[int]] = mapped_column(
        JSON, default=lambda: [7, 3, 1, 0], nullable=False
    )
    is_user_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    installation: Mapped["Installation"] = relationship("Installation", back_populates="reminders")  # type: ignore[name-defined]


class FeedbackReport(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """User-submitted bug reports, broken source reports, or notice summary corrections."""

    __tablename__ = "feedback_reports"
    __table_args__ = (Index("ix_feedback_status_type", "status", "report_type"),)

    installation_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("installations.id", ondelete="SET NULL"), nullable=True
    )
    source_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("public_sources.id", ondelete="SET NULL"), nullable=True
    )
    notice_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("notices.id", ondelete="SET NULL"), nullable=True
    )
    report_type: Mapped[str] = mapped_column(
        String(48), default="general_feedback", nullable=False
    )  # general_feedback | error_report | broken_source | incorrect_summary
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False)  # open | reviewing | resolved | dismissed
    admin_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(255), nullable=True)


class ServiceAnnouncement(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Admin-published public service announcements."""

    __tablename__ = "service_announcements"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    title_hi: Mapped[str | None] = mapped_column(String(255), nullable=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(24), default="info", nullable=False)  # info | warning | outage
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AdminAuditEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Immutable log of all administrative actions."""

    __tablename__ = "admin_audit_events"

    actor: Mapped[str] = mapped_column(String(128), default="admin_api_key", nullable=False)
    action: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
