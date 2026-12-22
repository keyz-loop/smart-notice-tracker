from __future__ import annotations

from datetime import datetime
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    ok: bool = True
    message: str = "OK"
    data: T


class PaginatedMeta(BaseModel):
    page: int
    page_size: int
    total: int
    has_more: bool


class PaginatedResponse(BaseModel, Generic[T]):
    ok: bool = True
    items: list[T]
    meta: PaginatedMeta


# --- Installations & Preferences ---
class InstallationRegisterRequest(BaseModel):
    device_platform: str = Field(default="android", max_length=32)
    app_version: str = Field(default="1.0.0", max_length=32)
    language: str = Field(default="hi", max_length=10)


class InstallationRegisterResponse(BaseModel):
    installation_id: str
    install_token: str
    language: str
    onboarding_completed: bool


class PreferencesUpdateRequest(BaseModel):
    language: str | None = Field(default=None, max_length=10)
    onboarding_completed: bool | None = None
    guided_mode: bool | None = None
    theme_mode: str | None = Field(default=None, max_length=16)
    font_scale: str | None = Field(default=None, max_length=16)
    reduced_motion: bool | None = None
    notification_mode: str | None = Field(default=None, max_length=32)
    quiet_hours_enabled: bool | None = None
    quiet_hours_start: str | None = Field(default=None, max_length=5)
    quiet_hours_end: str | None = Field(default=None, max_length=5)
    deadline_reminders_enabled: bool | None = None
    sound_enabled: bool | None = None
    vibration_enabled: bool | None = None
    low_data_mode: bool | None = None
    download_pdf_wifi_only: bool | None = None
    matching_enabled: bool | None = None
    state: str | None = Field(default=None, max_length=100)
    district: str | None = Field(default=None, max_length=100)
    education_level: str | None = Field(default=None, max_length=100)
    preferred_categories: list[str] | None = None
    interested_organizations: list[str] | None = None
    keywords: list[str] | None = None
    age_range: str | None = Field(default=None, max_length=32)


class PreferencesResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    language: str
    onboarding_completed: bool
    guided_mode: bool
    theme_mode: str
    font_scale: str
    reduced_motion: bool
    notification_mode: str
    quiet_hours_enabled: bool
    quiet_hours_start: str
    quiet_hours_end: str
    deadline_reminders_enabled: bool
    sound_enabled: bool
    vibration_enabled: bool
    low_data_mode: bool
    download_pdf_wifi_only: bool
    matching_enabled: bool
    state: str | None
    district: str | None
    education_level: str | None
    preferred_categories: list[str]
    interested_organizations: list[str]
    keywords: list[str]
    age_range: str | None


class RecoveryRestoreRequest(BaseModel):
    recovery_code: str = Field(..., min_length=6, max_length=32)


class FCMTokenRequest(BaseModel):
    fcm_token: str = Field(..., min_length=10, max_length=512)


# --- Sources ---
class SourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    url: str
    name: str
    name_hi: str | None
    description: str | None
    category: str
    country: str
    state: str | None
    district: str | None
    institution: str | None
    source_type: str
    is_catalog_verified: bool
    is_catalog_listed: bool
    is_enabled: bool
    is_supported: bool
    verification_note: str | None
    last_status: str
    last_error_message: str | None
    last_successful_check_at: datetime | None
    last_attempted_check_at: datetime | None
    next_check_at: datetime | None
    detected_page_title: str | None
    detected_notices_count: int


class SourcePreviewRequest(BaseModel):
    url: str = Field(..., min_length=8, max_length=1024)


class SourcePreviewItem(BaseModel):
    title: str
    url: str
    published_date_iso: str | None = None
    deadline_iso: str | None = None
    has_pdf: bool = False


class SourcePreviewResponse(BaseModel):
    supported: bool
    url: str
    page_title: str | None = None
    source_type: str = "html"
    item_count: int = 0
    pdf_count: int = 0
    preview_items: list[SourcePreviewItem] = Field(default_factory=list)
    existing_source_id: str | None = None
    error_code: str | None = None
    user_message: str


# --- Trackers ---
class TrackerCreateRequest(BaseModel):
    source_id: str | None = None
    url: str | None = None
    name: str | None = Field(default=None, max_length=255)
    category: str = Field(default="government_jobs", max_length=64)
    keywords: list[str] = Field(default_factory=list)
    update_types: list[str] = Field(
        default_factory=lambda: ["new_notice", "updated_notice", "deadline_changed", "new_pdf"]
    )
    check_interval_minutes: int = Field(default=120, ge=30, le=1440)
    notification_preference: str = Field(default="all", max_length=32)
    created_via: str = Field(default="catalog", max_length=32)


class TrackerUpdateRequest(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    url: str | None = None
    keywords: list[str] | None = None
    update_types: list[str] | None = None
    check_interval_minutes: int | None = Field(default=None, ge=30, le=1440)
    notification_preference: str | None = Field(default=None, max_length=32)


class TrackerResponse(BaseModel):
    id: str
    source_id: str
    name: str
    source_name: str
    source_url: str
    category: str
    keywords: list[str]
    update_types: list[str]
    check_interval_minutes: int
    notification_preference: str
    is_paused: bool
    status_code: str
    status_label_hi: str
    status_label_en: str
    status_label_bho: str
    last_successful_check_at: datetime | None
    last_attempted_check_at: datetime | None
    next_check_at: datetime | None
    detected_notices_count: int
    recent_error: str | None
    share_code: str
    created_via: str
    created_at: datetime


# --- AI / Voice ---
class VoiceParseRequest(BaseModel):
    text: str = Field(..., min_length=2, max_length=500)
    language: str = Field(default="hi", max_length=10)


class NoticeAskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=500)
    language: str = Field(default="hi", max_length=10)


# --- Reminders ---
class ReminderCreateRequest(BaseModel):
    notice_id: str | None = None
    title: str = Field(..., min_length=2, max_length=255)
    event_type: str = Field(default="application_deadline", max_length=48)
    event_date: datetime
    offset_days: list[int] = Field(default_factory=lambda: [7, 3, 1, 0])
    is_user_confirmed: bool = True
    notes: str | None = None
    source_url: str | None = None


class ReminderUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    event_date: datetime | None = None
    offset_days: list[int] | None = None
    is_user_confirmed: bool | None = None
    is_completed: bool | None = None
    notes: str | None = None


# --- Feedback ---
class FeedbackCreateRequest(BaseModel):
    report_type: str = Field(default="general_feedback", max_length=48)
    subject: str = Field(..., min_length=2, max_length=255)
    message: str = Field(..., min_length=4, max_length=3000)
    source_id: str | None = None
    notice_id: str | None = None
    contact_email: str | None = Field(default=None, max_length=255)


# --- Admin ---
class AdminSourceCreateRequest(BaseModel):
    url: str = Field(..., min_length=8, max_length=1024)
    feed_url: str | None = None
    name: str = Field(..., min_length=2, max_length=255)
    name_hi: str | None = None
    description: str | None = None
    category: str = Field(..., max_length=64)
    country: str = "India"
    state: str | None = None
    district: str | None = None
    institution: str | None = None
    source_type: str = "html"
    css_selector: str | None = None
    requires_js: bool = False
    is_catalog_verified: bool = True
    is_catalog_listed: bool = True
    is_enabled: bool = True
    is_supported: bool = True
    check_interval_minutes: int = Field(default=120, ge=30, le=1440)
    verification_note: str | None = None


class AdminSourceUpdateRequest(BaseModel):
    name: str | None = None
    name_hi: str | None = None
    description: str | None = None
    category: str | None = None
    state: str | None = None
    district: str | None = None
    institution: str | None = None
    source_type: str | None = None
    feed_url: str | None = None
    css_selector: str | None = None
    requires_js: bool | None = None
    is_catalog_verified: bool | None = None
    is_catalog_listed: bool | None = None
    is_enabled: bool | None = None
    is_supported: bool | None = None
    check_interval_minutes: int | None = Field(default=None, ge=30, le=1440)
    verification_note: str | None = None


class AdminFeedbackUpdateRequest(BaseModel):
    status: str = Field(..., max_length=32)
    admin_notes: str | None = None


class AdminAnnouncementCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    title_hi: str | None = None
    body: str = Field(..., min_length=4, max_length=2000)
    severity: str = Field(default="info", max_length=24)
    is_active: bool = True


class SavedNoticeNoteRequest(BaseModel):
    note: str | None = Field(default=None, max_length=500)


class AnyDict(BaseModel):
    model_config = ConfigDict(extra="allow")
    data: dict[str, Any] = Field(default_factory=dict)
