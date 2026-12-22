from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.models.engagement_models import Reminder, SavedNotice
    from app.models.monitoring_models import Notice, SourceSnapshot

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Installation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Anonymous device installation identity (no mandatory login)."""

    __tablename__ = "installations"

    install_token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    device_platform: Mapped[str] = mapped_column(String(32), default="android")
    app_version: Mapped[str] = mapped_column(String(32), default="1.0.0")
    fcm_token: Mapped[str | None] = mapped_column(String(512), nullable=True)
    fcm_token_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    preferences: Mapped[UserPreference | None] = relationship(
        back_populates="installation", uselist=False, cascade="all, delete-orphan"
    )
    trackers: Mapped[list[Tracker]] = relationship(
        back_populates="installation", cascade="all, delete-orphan"
    )
    subscriptions: Mapped[list[TrackerSubscription]] = relationship(
        back_populates="installation", cascade="all, delete-orphan"
    )
    saved_notices: Mapped[list[SavedNotice]] = relationship(
        back_populates="installation", cascade="all, delete-orphan"
    )
    reminders: Mapped[list[Reminder]] = relationship(
        back_populates="installation", cascade="all, delete-orphan"
    )
    recovery_records: Mapped[list[RecoveryRecord]] = relationship(
        back_populates="installation", cascade="all, delete-orphan"
    )


class UserPreference(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Language, accessibility, notification, offline, and matching preferences."""

    __tablename__ = "user_preferences"

    installation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("installations.id", ondelete="CASCADE"), unique=True, index=True
    )
    language: Mapped[str] = mapped_column(String(10), default="hi", nullable=False)
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    guided_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    theme_mode: Mapped[str] = mapped_column(String(16), default="system", nullable=False)
    font_scale: Mapped[str] = mapped_column(String(16), default="normal", nullable=False)
    reduced_motion: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Notification prefs
    notification_mode: Mapped[str] = mapped_column(String(32), default="all", nullable=False)
    quiet_hours_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    quiet_hours_start: Mapped[str] = mapped_column(String(5), default="22:00", nullable=False)
    quiet_hours_end: Mapped[str] = mapped_column(String(5), default="07:00", nullable=False)
    deadline_reminders_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sound_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    vibration_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Offline / Low-data prefs
    low_data_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    download_pdf_wifi_only: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Smart eligibility matching profile (optional, no sensitive IDs)
    matching_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    district: Mapped[str | None] = mapped_column(String(100), nullable=True)
    education_level: Mapped[str | None] = mapped_column(String(100), nullable=True)
    preferred_categories: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    interested_organizations: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    keywords: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    age_range: Mapped[str | None] = mapped_column(String(32), nullable=True)

    installation: Mapped[Installation] = relationship(back_populates="preferences")


class PublicSource(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Shared public website source — monitored once across all subscribing users."""

    __tablename__ = "public_sources"
    __table_args__ = (
        Index("ix_public_sources_cat_state", "category", "state"),
        Index("ix_public_sources_status_next", "is_enabled", "next_check_at"),
    )

    url: Mapped[str] = mapped_column(String(1024), unique=True, index=True, nullable=False)
    canonical_url_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    name_hi: Mapped[str | None] = mapped_column(String(255), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    country: Mapped[str] = mapped_column(String(64), default="India", nullable=False)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    district: Mapped[str | None] = mapped_column(String(100), nullable=True)
    institution: Mapped[str | None] = mapped_column(String(200), nullable=True)

    # Source capabilities and policy
    source_type: Mapped[str] = mapped_column(String(32), default="html", nullable=False)  # html | rss | json_api
    feed_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    css_selector: Mapped[str | None] = mapped_column(String(512), nullable=True)
    requires_js: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_catalog_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_catalog_listed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_supported: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    verification_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Shared scheduling & health state
    check_interval_minutes: Mapped[int] = mapped_column(Integer, default=120, nullable=False)
    last_status: Mapped[str] = mapped_column(
        String(48), default="waiting_for_next_check", nullable=False
    )
    last_error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    baseline_established: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_attempted_check_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_successful_check_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_check_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_etag: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_modified_header: Mapped[str | None] = mapped_column(String(255), nullable=True)
    robots_disallowed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    detected_page_title: Mapped[str | None] = mapped_column(String(512), nullable=True)
    detected_notices_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    trackers: Mapped[list[Tracker]] = relationship(back_populates="source")
    snapshots: Mapped[list[SourceSnapshot]] = relationship(
        back_populates="source", cascade="all, delete-orphan"
    )
    notices: Mapped[list[Notice]] = relationship(back_populates="source", cascade="all, delete-orphan")


class Tracker(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A user-configured tracker referencing a shared PublicSource."""

    __tablename__ = "trackers"
    __table_args__ = (
        Index("ix_trackers_install_status", "installation_id", "is_paused"),
        Index("ix_trackers_source_id", "source_id"),
    )

    installation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("installations.id", ondelete="CASCADE"), nullable=False
    )
    source_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("public_sources.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    keywords: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    update_types: Mapped[list[str]] = mapped_column(
        JSON, default=lambda: ["new_notice", "updated_notice", "deadline_changed", "new_pdf"], nullable=False
    )
    check_interval_minutes: Mapped[int] = mapped_column(Integer, default=120, nullable=False)
    notification_preference: Mapped[str] = mapped_column(String(32), default="all", nullable=False)
    is_paused: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    share_code: Mapped[str] = mapped_column(String(24), unique=True, index=True, nullable=False)
    created_via: Mapped[str] = mapped_column(String(32), default="catalog", nullable=False)  # voice | link | catalog | shared
    user_status_label: Mapped[str] = mapped_column(String(48), default="active", nullable=False)
    last_new_notice_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_viewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    installation: Mapped[Installation] = relationship(back_populates="trackers")
    source: Mapped[PublicSource] = relationship(back_populates="trackers")
    subscription: Mapped[TrackerSubscription | None] = relationship(
        back_populates="tracker", uselist=False, cascade="all, delete-orphan"
    )


class TrackerSubscription(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Deduplicated subscription link tying an installation + tracker to a shared source."""

    __tablename__ = "tracker_subscriptions"
    __table_args__ = (
        UniqueConstraint("tracker_id", name="uq_subscription_tracker"),
        Index("ix_sub_source_active", "source_id", "is_active"),
    )

    installation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("installations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("public_sources.id", ondelete="CASCADE"), nullable=False
    )
    tracker_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("trackers.id", ondelete="CASCADE"), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_on_new: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_on_update: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_on_deadline_change: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_on_error: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    keywords_filter: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    installation: Mapped[Installation] = relationship(back_populates="subscriptions")
    tracker: Mapped[Tracker] = relationship(back_populates="subscription")


class RecoveryRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """User-controlled recovery code hash for restoring an anonymous installation."""

    __tablename__ = "recovery_records"

    installation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("installations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recovery_code_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    label: Mapped[str] = mapped_column(String(100), default="default", nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    installation: Mapped[Installation] = relationship(back_populates="recovery_records")
