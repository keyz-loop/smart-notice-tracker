from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.models.core_models import PublicSource

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class MonitoringJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Shared monitoring job record for a PublicSource (supports retries and dedup)."""

    __tablename__ = "monitoring_jobs"
    __table_args__ = (
        Index("ix_mon_jobs_status_sched", "status", "scheduled_for"),
        Index("ix_mon_jobs_source", "source_id", "created_at"),
    )

    source_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("public_sources.id", ondelete="CASCADE"), nullable=False
    )
    trigger_type: Mapped[str] = mapped_column(String(32), default="scheduled", nullable=False)  # scheduled | manual | baseline | retry
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)  # pending | running | completed | failed | cancelled
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    worker_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    result_state: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    attempts: Mapped[list[MonitoringAttempt]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )


class MonitoringAttempt(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Immutable audit record of each HTTP/extraction attempt."""

    __tablename__ = "monitoring_attempts"
    __table_args__ = (Index("ix_mon_attempts_source_created", "source_id", "created_at"),)

    job_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("monitoring_jobs.id", ondelete="SET NULL"), nullable=True
    )
    source_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("public_sources.id", ondelete="CASCADE"), nullable=False
    )
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    outcome: Mapped[str] = mapped_column(String(64), nullable=False)
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    content_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    bytes_fetched: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    notices_extracted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    new_notices_found: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_notices_found: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    deadlines_changed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    documents_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    used_browser_render: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    not_modified_304: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    job: Mapped[MonitoringJob | None] = relationship(back_populates="attempts")


class SourceSnapshot(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Normalized snapshot of extracted notices for baseline and diff comparisons."""

    __tablename__ = "source_snapshots"
    __table_args__ = (Index("ix_snapshots_source_created", "source_id", "created_at"),)

    source_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("public_sources.id", ondelete="CASCADE"), nullable=False
    )
    content_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    is_baseline: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    page_title: Mapped[str | None] = mapped_column(String(512), nullable=True)
    item_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    items_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    raw_text_excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)

    source: Mapped["PublicSource"] = relationship("PublicSource", back_populates="snapshots")  # type: ignore[name-defined]


class Notice(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Canonical public notice belonging to a shared PublicSource."""

    __tablename__ = "notices"
    __table_args__ = (
        UniqueConstraint("source_id", "fingerprint", name="uq_notice_source_fingerprint"),
        Index("ix_notices_source_detected", "source_id", "detected_at"),
        Index("ix_notices_deadline", "application_deadline"),
    )

    source_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("public_sources.id", ondelete="CASCADE"), nullable=False
    )
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(1024), nullable=False)
    normalized_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    category: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    organization: Mapped[str | None] = mapped_column(String(255), nullable=True)
    publication_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    application_start_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    application_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    exam_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_baseline_item: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    current_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    latest_content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    raw_content: Mapped[str] = mapped_column(Text, default="", nullable=False)
    change_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    has_ocr_uncertainty: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    confidence_level: Mapped[str] = mapped_column(String(32), default="confirmed", nullable=False)  # confirmed | uncertain | partial
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    district: Mapped[str | None] = mapped_column(String(100), nullable=True)

    source: Mapped["PublicSource"] = relationship("PublicSource", back_populates="notices")  # type: ignore[name-defined]
    versions: Mapped[list[NoticeVersion]] = relationship(
        back_populates="notice", cascade="all, delete-orphan", order_by="NoticeVersion.version_number.desc()"
    )
    documents: Mapped[list[Document]] = relationship(
        back_populates="notice", cascade="all, delete-orphan"
    )
    extracted_facts: Mapped[list[ExtractedFact]] = relationship(
        back_populates="notice", cascade="all, delete-orphan"
    )
    summaries: Mapped[list[AISummary]] = relationship(
        back_populates="notice", cascade="all, delete-orphan"
    )


class NoticeVersion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Historical snapshot of a notice for accurate diffing and extension tracking."""

    __tablename__ = "notice_versions"
    __table_args__ = (
        UniqueConstraint("notice_id", "version_number", name="uq_notice_version_num"),
    )

    notice_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("notices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(1024), nullable=False)
    raw_content: Mapped[str] = mapped_column(Text, default="", nullable=False)
    source_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    extracted_deadline_iso: Mapped[str | None] = mapped_column(String(40), nullable=True)
    change_type: Mapped[str] = mapped_column(String(48), default="initial", nullable=False)  # initial | content_updated | deadline_changed | document_updated
    diff_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    notice: Mapped[Notice] = relationship(back_populates="versions")


class Document(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Public PDF or downloadable document linked to a Notice."""

    __tablename__ = "documents"
    __table_args__ = (
        UniqueConstraint("notice_id", "url", name="uq_document_notice_url"),
        Index("ix_documents_sha256", "sha256_hash"),
    )

    notice_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("notices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    url: Mapped[str] = mapped_column(String(1024), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), default="document.pdf", nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), default="application/pdf", nullable=False)
    sha256_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    local_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    page_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    extraction_method: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)  # pypdf | ocr | failed | pending
    ocr_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    text_uncertain: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    extraction_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    extracted_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    pages_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    current_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    notice: Mapped[Notice] = relationship(back_populates="documents")
    versions: Mapped[list[DocumentVersion]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


class DocumentVersion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Version tracking for changed PDF documents."""

    __tablename__ = "document_versions"
    __table_args__ = (
        UniqueConstraint("document_id", "version_number", name="uq_doc_version_num"),
    )

    document_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    extraction_method: Mapped[str] = mapped_column(String(32), default="pypdf", nullable=False)
    extracted_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    document: Mapped[Document] = relationship(back_populates="versions")


class ExtractedFact(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Structured fact extracted from a notice or PDF with page-level reference."""

    __tablename__ = "extracted_facts"
    __table_args__ = (Index("ix_facts_notice_key", "notice_id", "fact_key"),)

    notice_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("notices.id", ondelete="CASCADE"), nullable=False
    )
    fact_key: Mapped[str] = mapped_column(String(64), nullable=False)
    fact_label: Mapped[str] = mapped_column(String(128), nullable=False)
    fact_value: Mapped[str] = mapped_column(Text, nullable=False)
    source_reference: Mapped[str | None] = mapped_column(String(512), nullable=True)
    document_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    confidence: Mapped[str] = mapped_column(String(32), default="confirmed", nullable=False)  # confirmed | uncertain | not_found
    is_user_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    notice: Mapped[Notice] = relationship(back_populates="extracted_facts")


class AISummary(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Cached multilingual AI (or deterministic non-AI fallback) notice summary."""

    __tablename__ = "ai_summaries"
    __table_args__ = (
        UniqueConstraint(
            "notice_id", "content_hash", "language", name="uq_ai_summary_cache"
        ),
    )

    notice_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("notices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    language: Mapped[str] = mapped_column(String(10), nullable=False)
    provider: Mapped[str] = mapped_column(String(64), default="fallback_extractive", nullable=False)
    model_name: Mapped[str] = mapped_column(String(128), default="deterministic-v1", nullable=False)
    simple_summary: Mapped[str] = mapped_column(Text, nullable=False)
    who_is_it_for: Mapped[str] = mapped_column(Text, nullable=False)
    important_dates: Mapped[list[dict[str, str]]] = mapped_column(JSON, default=list, nullable=False)
    action_steps: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    required_documents: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    source_references: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    confidence_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_ai_generated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    notice: Mapped[Notice] = relationship(back_populates="summaries")
