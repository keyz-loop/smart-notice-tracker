from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import timedelta, timezone
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.service import get_or_generate_summary
from app.config import get_settings
from app.core.security import sha256_text
from app.database.base import utc_now
from app.models.core_models import PublicSource, Tracker
from app.models.monitoring_models import (
    Document,
    DocumentVersion,
    ExtractedFact,
    MonitoringAttempt,
    MonitoringJob,
    Notice,
    NoticeVersion,
    SourceSnapshot,
)
from app.monitoring.differ import compare_snapshot_items
from app.monitoring.extractor import ExtractedNoticeItem, extract_notices, parse_date_safe
from app.monitoring.fact_extractor import extract_structured_facts
from app.monitoring.fetcher import fetch_public_url
from app.monitoring.pdf_processor import extract_pdf_bytes
from app.notifications.service import notify_source_subscribers

logger = logging.getLogger(__name__)


@dataclass
class CheckSummary:
    source_id: str
    state: str  # new_notices_found | no_new_notices | baseline_established | website_unavailable | page_extraction_failed | unsupported_website | document_processing_failed
    ok: bool
    notices_extracted: int = 0
    new_notices: int = 0
    updated_notices: int = 0
    deadlines_changed: int = 0
    documents_processed: int = 0
    notifications_sent: int = 0
    error_message: str | None = None


def _compute_backoff_minutes(consecutive_failures: int, base_interval: int) -> int:
    # Exponential retry delays capped at source interval
    schedule = [5, 15, 30, 60, 120]
    idx = min(max(consecutive_failures - 1, 0), len(schedule) - 1)
    return min(schedule[idx], max(base_interval, 30))


async def _process_notice_documents(
    db: Session,
    notice: Notice,
    doc_urls: list[str],
    *,
    allow_private: bool | None = None,
) -> tuple[int, bool, list[dict]]:
    """Download, deduplicate, extract (pypdf + OCR fallback), and version linked PDFs."""
    settings = get_settings()
    processed = 0
    any_uncertain = False
    combined_pages: list[dict] = []

    for doc_url in doc_urls[:3]:
        parsed = urlparse(doc_url)
        filename = (parsed.path.rsplit("/", 1)[-1] or "document.pdf")[:250]
        if not filename.lower().endswith(".pdf"):
            continue

        fetch = await fetch_public_url(
            doc_url,
            allow_private=allow_private,
            respect_robots=False if allow_private else settings.respect_robots_txt,
            rate_limit_seconds=0.0 if allow_private else 1.0,
        )
        doc = db.execute(
            select(Document).where(Document.notice_id == notice.id, Document.url == doc_url)
        ).scalar_one_or_none()
        if not doc:
            doc = Document(notice_id=notice.id, url=doc_url, filename=filename)
            db.add(doc)
            db.flush()

        if not fetch.ok or not fetch.content_bytes:
            doc.extraction_method = "failed"
            doc.extraction_error = fetch.error_message or "PDF download failed."
            continue

        save_path = settings.storage_path / "pdfs" / f"{doc.id}.pdf"
        res = extract_pdf_bytes(fetch.content_bytes, save_to=save_path)
        processed += 1

        # Deduplicate unchanged document versions by SHA-256
        is_new_version = doc.sha256_hash is None or doc.sha256_hash != res.sha256_hash
        if doc.sha256_hash and is_new_version:
            doc.current_version += 1
        doc.sha256_hash = res.sha256_hash
        doc.file_size_bytes = res.file_size_bytes
        doc.local_path = str(save_path)
        doc.page_count = res.page_count
        doc.extraction_method = res.method
        doc.ocr_used = res.ocr_used
        doc.text_uncertain = res.text_uncertain
        doc.extraction_error = res.error_message
        doc.extracted_text = res.extracted_text
        doc.pages_json = res.pages

        if res.text_uncertain:
            any_uncertain = True
        combined_pages.extend(res.pages)

        if is_new_version:
            db.add(
                DocumentVersion(
                    document_id=doc.id,
                    version_number=doc.current_version,
                    sha256_hash=res.sha256_hash,
                    file_size_bytes=res.file_size_bytes,
                    page_count=res.page_count,
                    extraction_method=res.method,
                    extracted_text=res.extracted_text[:20000],
                    detected_at=utc_now(),
                )
            )

    return processed, any_uncertain, combined_pages


def _persist_facts_and_dates(
    db: Session,
    notice: Notice,
    source: PublicSource,
    pdf_pages: list[dict],
    extra_text: str = "",
) -> None:
    fields, parsed_dates = extract_structured_facts(
        title=notice.title,
        content=f"{notice.raw_content}\n{extra_text}".strip(),
        source_url=notice.normalized_url,
        default_organization=source.institution or source.name,
        pdf_pages=pdf_pages or None,
        ocr_uncertain=notice.has_ocr_uncertainty,
    )
    # Replace old extracted facts for this notice cleanly
    old_facts = list(
        db.execute(select(ExtractedFact).where(ExtractedFact.notice_id == notice.id)).scalars().all()
    )
    for old in old_facts:
        db.delete(old)
    db.flush()

    for f in fields:
        db.add(
            ExtractedFact(
                notice_id=notice.id,
                fact_key=f.key,
                fact_label=f.label,
                fact_value=f.value,
                source_reference=f.source_reference,
                page_number=f.page_number,
                confidence=f.confidence,
            )
        )

    if parsed_dates.get("organization"):
        notice.organization = parsed_dates["organization"]
    for col in ("publication_date", "application_start_date", "application_deadline", "exam_date"):
        val = parsed_dates.get(col)
        if val is not None:
            setattr(notice, col, val.replace(tzinfo=timezone.utc) if val.tzinfo is None else val)

    notice.confidence_level = "uncertain" if notice.has_ocr_uncertainty else "confirmed"


def _create_or_update_notice(
    db: Session,
    source: PublicSource,
    item: ExtractedNoticeItem,
    *,
    is_baseline: bool,
    change_type: str,
    change_summary: str | None = None,
    diff_details: dict | None = None,
    deadline_override_iso: str | None = None,
) -> Notice:
    existing = db.execute(
        select(Notice).where(Notice.source_id == source.id, Notice.fingerprint == item.fingerprint)
    ).scalar_one_or_none()
    now = utc_now()
    pub_dt = parse_date_safe(item.published_date_iso)
    dl_dt = parse_date_safe(deadline_override_iso or item.deadline_iso)
    if pub_dt and pub_dt.tzinfo is None:
        pub_dt = pub_dt.replace(tzinfo=timezone.utc)
    if dl_dt and dl_dt.tzinfo is None:
        dl_dt = dl_dt.replace(tzinfo=timezone.utc)

    if existing is None:
        notice = Notice(
            source_id=source.id,
            fingerprint=item.fingerprint,
            title=item.title,
            normalized_url=item.url,
            category=source.category,
            organization=source.institution or source.name,
            publication_date=pub_dt,
            application_deadline=dl_dt,
            detected_at=now,
            is_baseline_item=is_baseline,
            current_version=1,
            latest_content_hash=item.content_hash,
            raw_content=item.content,
            change_summary=change_summary,
            state=source.state,
            district=source.district,
        )
        db.add(notice)
        db.flush()
        db.add(
            NoticeVersion(
                notice_id=notice.id,
                version_number=1,
                content_hash=item.content_hash,
                title=item.title,
                raw_content=item.content,
                source_url=item.url,
                extracted_deadline_iso=dl_dt.date().isoformat() if dl_dt else None,
                change_type="initial",
                diff_json={"kind": "initial", "is_baseline": is_baseline},
                detected_at=now,
            )
        )
        return notice

    # Update existing notice with new version
    existing.current_version += 1
    existing.title = item.title
    existing.normalized_url = item.url
    existing.raw_content = item.content
    existing.latest_content_hash = item.content_hash
    existing.change_summary = change_summary
    if dl_dt:
        existing.application_deadline = dl_dt
    existing.detected_at = now
    db.add(
        NoticeVersion(
            notice_id=existing.id,
            version_number=existing.current_version,
            content_hash=item.content_hash,
            title=item.title,
            raw_content=item.content,
            source_url=item.url,
            extracted_deadline_iso=dl_dt.date().isoformat() if dl_dt else None,
            change_type=change_type,
            diff_json=diff_details or {},
            detected_at=now,
        )
    )
    return existing


def _update_tracker_labels_for_source(db: Session, source: PublicSource, label: str) -> None:
    trackers = list(
        db.execute(
            select(Tracker).where(
                Tracker.source_id == source.id,
                Tracker.is_deleted.is_(False),
                Tracker.is_paused.is_(False),
            )
        )
        .scalars()
        .all()
    )
    now = utc_now()
    for t in trackers:
        t.user_status_label = label
        if label == "new_notice_found":
            t.last_new_notice_at = now


async def run_source_check(
    db: Session,
    source: PublicSource,
    *,
    trigger_type: str = "scheduled",
    job: MonitoringJob | None = None,
    allow_private: bool | None = None,
    rate_limit_seconds: float | None = None,
    generate_summaries: bool = True,
) -> CheckSummary:
    """Execute one shared monitoring check for a PublicSource with strict status separation."""
    now = utc_now()
    source.last_attempted_check_at = now
    was_failing = source.consecutive_failures > 0

    fetch_url = source.feed_url or source.url
    fetch = await fetch_public_url(
        fetch_url,
        etag=source.last_etag if trigger_type == "scheduled" else None,
        last_modified=source.last_modified_header if trigger_type == "scheduled" else None,
        requires_js=source.requires_js,
        allow_private=allow_private,
        rate_limit_seconds=rate_limit_seconds,
    )

    attempt = MonitoringAttempt(
        job_id=job.id if job else None,
        source_id=source.id,
        attempt_number=(job.attempt_count + 1) if job else 1,
        outcome="pending",
        http_status=fetch.http_status,
        content_type=fetch.content_type,
        bytes_fetched=len(fetch.content_bytes),
        duration_ms=fetch.duration_ms,
        error_code=fetch.error_code,
        error_detail=fetch.error_message,
        used_browser_render=fetch.used_browser_render,
        not_modified_304=(fetch.status_state == "not_modified"),
    )

    if not fetch.ok:
        source.consecutive_failures += 1
        source.last_status = fetch.status_state
        source.last_error_code = fetch.error_code
        source.last_error_message = fetch.error_message
        if fetch.error_code == "robots_disallowed":
            source.robots_disallowed = True
        backoff = _compute_backoff_minutes(source.consecutive_failures, source.check_interval_minutes)
        source.next_check_at = now + timedelta(minutes=backoff)
        attempt.outcome = fetch.status_state
        db.add(attempt)
        _update_tracker_labels_for_source(db, source, "retrying" if fetch.status_state == "website_unavailable" else "check_failed")
        db.commit()

        # Alert subscribers only after 2 consecutive failures to avoid transient noise
        sent = 0
        if source.consecutive_failures == 2:
            sent = await notify_source_subscribers(
                db,
                source_id=source.id,
                event_type="source_unavailable",
                title=f"Unable to check: {source.name}",
                body=fetch.error_message or "Website temporarily unavailable. We will retry automatically.",
                dedup_suffix=f"fail:{now.strftime('%Y-%m-%d')}",
                priority="normal",
            )
        return CheckSummary(
            source_id=source.id,
            state=fetch.status_state,
            ok=False,
            notifications_sent=sent,
            error_message=fetch.error_message,
        )

    # HTTP 304 Not Modified — genuine successful check with zero new notices
    if fetch.status_state == "not_modified":
        source.last_successful_check_at = now
        source.last_status = "no_new_notices"
        source.last_error_code = None
        source.last_error_message = None
        source.consecutive_failures = 0
        source.next_check_at = now + timedelta(minutes=source.check_interval_minutes)
        attempt.outcome = "no_new_notices"
        db.add(attempt)
        _update_tracker_labels_for_source(db, source, "active")
        db.commit()
        return CheckSummary(source_id=source.id, state="no_new_notices", ok=True)

    # Extract notices from RSS / JSON / HTML
    extraction = extract_notices(
        raw_text=fetch.text,
        content_type=fetch.content_type,
        source_url=fetch.final_url,
        source_type_hint=source.source_type,
        css_selector=source.css_selector,
    )
    if not extraction.ok:
        source.consecutive_failures += 1
        source.last_status = "page_extraction_failed"
        source.last_error_code = "extraction_failed"
        source.last_error_message = extraction.error_message
        backoff = _compute_backoff_minutes(source.consecutive_failures, source.check_interval_minutes)
        source.next_check_at = now + timedelta(minutes=backoff)
        attempt.outcome = "page_extraction_failed"
        attempt.error_detail = extraction.error_message
        db.add(attempt)
        _update_tracker_labels_for_source(db, source, "check_failed")
        db.commit()
        return CheckSummary(
            source_id=source.id,
            state="page_extraction_failed",
            ok=False,
            error_message=extraction.error_message,
        )

    source.detected_page_title = extraction.page_title
    source.last_etag = fetch.etag
    source.last_modified_header = fetch.last_modified
    source.last_successful_check_at = now
    source.last_error_code = None
    source.last_error_message = None
    source.consecutive_failures = 0
    source.next_check_at = now + timedelta(minutes=source.check_interval_minutes)
    attempt.notices_extracted = len(extraction.items)

    serialized_items = [i.to_dict() for i in extraction.items]
    snapshot_hash = sha256_text("|".join(sorted(i.content_hash for i in extraction.items)))

    # First successful check -> establish baseline without flooding old notifications!
    if not source.baseline_established:
        source.baseline_established = True
        source.detected_notices_count = len(extraction.items)
        source.last_status = "baseline_established"
        db.add(
            SourceSnapshot(
                source_id=source.id,
                content_hash=snapshot_hash,
                is_baseline=True,
                page_title=extraction.page_title,
                item_count=len(extraction.items),
                items_json=serialized_items,
                raw_text_excerpt=extraction.raw_text_excerpt,
            )
        )
        # Store initial baseline notices (no push flood!)
        docs_processed = 0
        for item in extraction.items[:25]:
            notice = _create_or_update_notice(db, source, item, is_baseline=True, change_type="initial")
            dp, uncertain, pages = await _process_notice_documents(
                db, notice, item.document_urls, allow_private=allow_private
            )
            docs_processed += dp
            if uncertain:
                notice.has_ocr_uncertainty = True
            extra_txt = " ".join(p.get("text", "") for p in pages)
            _persist_facts_and_dates(db, notice, source, pages, extra_text=extra_txt)

        attempt.outcome = "baseline_established"
        attempt.documents_processed = docs_processed
        db.add(attempt)
        _update_tracker_labels_for_source(db, source, "active")
        db.commit()
        return CheckSummary(
            source_id=source.id,
            state="baseline_established",
            ok=True,
            notices_extracted=len(extraction.items),
            documents_processed=docs_processed,
        )

    # Subsequent check -> diff against latest snapshot
    prev_snapshot = db.execute(
        select(SourceSnapshot)
        .where(SourceSnapshot.source_id == source.id)
        .order_by(SourceSnapshot.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    prev_items = prev_snapshot.items_json if prev_snapshot else []
    changes = compare_snapshot_items(prev_items, extraction.items)

    # Persist snapshot when changed or baseline missing
    if prev_snapshot is None or prev_snapshot.content_hash != snapshot_hash:
        db.add(
            SourceSnapshot(
                source_id=source.id,
                content_hash=snapshot_hash,
                is_baseline=False,
                page_title=extraction.page_title,
                item_count=len(extraction.items),
                items_json=serialized_items,
                raw_text_excerpt=extraction.raw_text_excerpt,
            )
        )

    source.detected_notices_count = len(extraction.items)

    new_cnt = 0
    upd_cnt = 0
    dl_cnt = 0
    docs_cnt = 0
    notifs_sent = 0

    for ch in changes:
        notice = _create_or_update_notice(
            db,
            source,
            ch.item,
            is_baseline=False,
            change_type=ch.change_type,
            change_summary=ch.summary,
            diff_details=ch.diff_details,
            deadline_override_iso=ch.new_deadline_iso,
        )
        dp, uncertain, pages = await _process_notice_documents(
            db, notice, ch.item.document_urls, allow_private=allow_private
        )
        docs_cnt += dp
        if uncertain:
            notice.has_ocr_uncertainty = True
        extra_txt = " ".join(p.get("text", "") for p in pages)
        _persist_facts_and_dates(db, notice, source, pages, extra_text=extra_txt)
        db.commit()

        # AI summary failure MUST NEVER block notification delivery
        if generate_summaries:
            try:
                await get_or_generate_summary(db, notice, language="hi")
            except Exception as exc:
                logger.warning("Summary generation failed for notice %s: %s", notice.id, exc)

        ev_type = "new_notice"
        notif_title = f"New notice: {notice.title[:90]}"
        priority = "normal"
        if ch.change_type == "deadline_changed":
            dl_cnt += 1
            ev_type = "deadline_changed"
            notif_title = f"Deadline changed: {notice.title[:80]}"
            priority = "high"
        elif ch.change_type in {"content_updated", "document_updated"}:
            upd_cnt += 1
            ev_type = "updated_notice"
            notif_title = f"Updated notice: {notice.title[:85]}"
        else:
            new_cnt += 1

        notifs_sent += await notify_source_subscribers(
            db,
            source_id=source.id,
            event_type=ev_type,
            title=notif_title,
            body=ch.summary,
            dedup_suffix=f"{notice.id}:v{notice.current_version}",
            notice_id=notice.id,
            match_text=f"{notice.title} {notice.raw_content}",
            priority=priority,
            payload={"change_type": ch.change_type, "extension_days": ch.extension_days},
        )

    if was_failing:
        notifs_sent += await notify_source_subscribers(
            db,
            source_id=source.id,
            event_type="source_recovered",
            title=f"Recovered: {source.name}",
            body="Monitoring is working again on this website.",
            dedup_suffix=f"recovered:{now.strftime('%Y-%m-%d-%H')}",
            priority="low",
        )

    final_state = "new_notices_found" if changes else "no_new_notices"
    source.last_status = final_state
    attempt.outcome = final_state
    attempt.new_notices_found = new_cnt
    attempt.updated_notices_found = upd_cnt
    attempt.deadlines_changed = dl_cnt
    attempt.documents_processed = docs_cnt
    db.add(attempt)
    _update_tracker_labels_for_source(
        db, source, "new_notice_found" if changes else "active"
    )
    db.commit()

    return CheckSummary(
        source_id=source.id,
        state=final_state,
        ok=True,
        notices_extracted=len(extraction.items),
        new_notices=new_cnt,
        updated_notices=upd_cnt,
        deadlines_changed=dl_cnt,
        documents_processed=docs_cnt,
        notifications_sent=notifs_sent,
    )


async def enqueue_or_run_due_sources(db: Session, *, limit: int = 25) -> list[CheckSummary]:
    """Run all enabled sources with active subscribers that are due for checking."""
    now = utc_now()
    sources = list(
        db.execute(
            select(PublicSource)
            .where(
                PublicSource.is_enabled.is_(True),
                PublicSource.is_supported.is_(True),
            )
            .limit(limit * 2)
        )
        .scalars()
        .all()
    )
    results: list[CheckSummary] = []
    for src in sources:
        if len(results) >= limit:
            break
        # Only poll sources that actually have at least one active, non-paused tracker
        has_active_tracker = db.execute(
            select(Tracker.id).where(
                Tracker.source_id == src.id,
                Tracker.is_paused.is_(False),
                Tracker.is_deleted.is_(False),
            )
        ).first()
        if not has_active_tracker:
            continue
        if src.next_check_at is not None:
            nxt = src.next_check_at
            if nxt.tzinfo is None:
                nxt = nxt.replace(tzinfo=timezone.utc)
            if nxt > now:
                continue

        job = MonitoringJob(
            source_id=src.id,
            trigger_type="scheduled",
            status="running",
            scheduled_for=now,
            started_at=now,
            attempt_count=1,
            idempotency_key=f"sched:{src.id}:{now.strftime('%Y%m%d%H%M')}",
        )
        db.add(job)
        db.commit()

        summary = await run_source_check(db, src, trigger_type="scheduled", job=job)
        job.status = "completed" if summary.ok else "failed"
        job.result_state = summary.state
        job.error_message = summary.error_message
        job.finished_at = utc_now()
        db.commit()
        results.append(summary)

    return results
