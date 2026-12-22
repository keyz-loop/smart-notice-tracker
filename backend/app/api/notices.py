from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_installation, get_optional_installation
from app.database.session import get_db
from app.models.core_models import Installation, Tracker, UserPreference
from app.models.engagement_models import SavedNotice
from app.models.monitoring_models import (
    AISummary,
    Document,
    ExtractedFact,
    Notice,
    NoticeVersion,
)
from app.schemas.common import ApiResponse, PaginatedMeta, PaginatedResponse, SavedNoticeNoteRequest
from app.services.matching_service import compute_notice_match

router = APIRouter(prefix="/notices", tags=["Notices"])


def _serialize_notice_card(
    n: Notice, pref: UserPreference | None, saved_ids: set[str]
) -> dict:
    match = compute_notice_match(n, pref)
    return {
        "id": n.id,
        "source_id": n.source_id,
        "source_name": n.source.name,
        "title": n.title,
        "url": n.normalized_url,
        "category": n.category,
        "organization": n.organization,
        "publication_date": n.publication_date.isoformat() if n.publication_date else None,
        "application_deadline": n.application_deadline.isoformat() if n.application_deadline else None,
        "exam_date": n.exam_date.isoformat() if n.exam_date else None,
        "detected_at": n.detected_at.isoformat(),
        "current_version": n.current_version,
        "has_changes": n.current_version > 1,
        "change_summary": n.change_summary,
        "is_baseline_item": n.is_baseline_item,
        "is_saved": n.id in saved_ids,
        "has_ocr_uncertainty": n.has_ocr_uncertainty,
        "confidence_level": n.confidence_level,
        "document_count": len(n.documents),
        "match": {
            "score": match.score,
            "code": match.code,
            "label_hi": match.label_hi,
            "label_en": match.label_en,
            "label_bho": match.label_bho,
            "reasons": match.reasons,
        },
    }


@router.get("", response_model=PaginatedResponse[dict])
def list_notices(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    category: str | None = Query(default=None),
    tracker_id: str | None = Query(default=None),
    source_id: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=120),
    only_tracked: bool = Query(default=False),
    only_new: bool = Query(default=False),
    only_saved: bool = Query(default=False),
    sort_by_match: bool = Query(default=True),
    inst: Installation | None = Depends(get_optional_installation),
    db: Session = Depends(get_db),
) -> PaginatedResponse[dict]:
    pref = None
    saved_ids: set[str] = set()
    stmt = select(Notice)

    if inst:
        pref = db.execute(
            select(UserPreference).where(UserPreference.installation_id == inst.id)
        ).scalar_one_or_none()
        saved_ids = set(
            db.execute(
                select(SavedNotice.notice_id).where(SavedNotice.installation_id == inst.id)
            )
            .scalars()
            .all()
        )
        if only_saved:
            if not saved_ids:
                return PaginatedResponse(
                    items=[],
                    meta=PaginatedMeta(page=page, page_size=page_size, total=0, has_more=False),
                )
            stmt = stmt.where(Notice.id.in_(saved_ids))
        if only_tracked:
            tracked_source_ids = list(
                db.execute(
                    select(Tracker.source_id).where(
                        Tracker.installation_id == inst.id,
                        Tracker.is_deleted.is_(False),
                    )
                )
                .scalars()
                .all()
            )
            if not tracked_source_ids:
                return PaginatedResponse(
                    items=[],
                    meta=PaginatedMeta(page=page, page_size=page_size, total=0, has_more=False),
                )
            stmt = stmt.where(Notice.source_id.in_(tracked_source_ids))
        if tracker_id:
            tracker = db.execute(
                select(Tracker).where(
                    Tracker.id == tracker_id,
                    Tracker.installation_id == inst.id,
                )
            ).scalar_one_or_none()
            if not tracker:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tracker not found.")
            stmt = stmt.where(Notice.source_id == tracker.source_id)

    if source_id:
        stmt = stmt.where(Notice.source_id == source_id)
    if category:
        stmt = stmt.where(Notice.category == category)
    if only_new:
        stmt = stmt.where(Notice.is_baseline_item.is_(False))
    if q:
        pat = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Notice.title.ilike(pat),
                Notice.raw_content.ilike(pat),
                Notice.organization.ilike(pat),
            )
        )

    all_notices = list(db.execute(stmt.order_by(desc(Notice.detected_at))).scalars().all())
    serialized = [_serialize_notice_card(n, pref, saved_ids) for n in all_notices]

    if sort_by_match and pref and pref.matching_enabled:
        serialized.sort(key=lambda x: (x["match"]["score"], x["detected_at"]), reverse=True)

    total = len(serialized)
    start = (page - 1) * page_size
    end = start + page_size
    return PaginatedResponse(
        items=serialized[start:end],
        meta=PaginatedMeta(
            page=page,
            page_size=page_size,
            total=total,
            has_more=end < total,
        ),
    )


@router.get("/{notice_id}", response_model=ApiResponse[dict])
def get_notice_detail(
    notice_id: str,
    language: str = Query(default="hi"),
    inst: Installation | None = Depends(get_optional_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    notice = db.get(Notice, notice_id)
    if not notice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notice not found.")

    pref = None
    saved_ids: set[str] = set()
    if inst:
        pref = db.execute(
            select(UserPreference).where(UserPreference.installation_id == inst.id)
        ).scalar_one_or_none()
        is_saved = db.execute(
            select(SavedNotice.id).where(
                SavedNotice.installation_id == inst.id, SavedNotice.notice_id == notice.id
            )
        ).first()
        if is_saved:
            saved_ids.add(notice.id)

    facts = list(
        db.execute(select(ExtractedFact).where(ExtractedFact.notice_id == notice.id)).scalars().all()
    )
    docs = list(
        db.execute(select(Document).where(Document.notice_id == notice.id)).scalars().all()
    )
    lang = language.lower().split("-")[0]
    summary = db.execute(
        select(AISummary).where(
            AISummary.notice_id == notice.id,
            AISummary.content_hash == notice.latest_content_hash,
            AISummary.language == lang,
        )
    ).scalar_one_or_none()

    card = _serialize_notice_card(notice, pref, saved_ids)
    card.update(
        {
            "raw_content": notice.raw_content,
            "application_start_date": notice.application_start_date.isoformat() if notice.application_start_date else None,
            "facts": [
                {
                    "key": f.fact_key,
                    "label": f.fact_label,
                    "value": f.fact_value,
                    "source_reference": f.source_reference,
                    "page_number": f.page_number,
                    "confidence": f.confidence,
                }
                for f in facts
            ],
            "documents": [
                {
                    "id": d.id,
                    "filename": d.filename,
                    "url": d.url,
                    "page_count": d.page_count,
                    "file_size_bytes": d.file_size_bytes,
                    "extraction_method": d.extraction_method,
                    "ocr_used": d.ocr_used,
                    "text_uncertain": d.text_uncertain,
                    "extraction_error": d.extraction_error,
                    "current_version": d.current_version,
                    "download_available": bool(d.local_path and Path(d.local_path).exists()),
                }
                for d in docs
            ],
            "summary": (
                {
                    "language": summary.language,
                    "provider": summary.provider,
                    "model_name": summary.model_name,
                    "is_ai_generated": summary.is_ai_generated,
                    "simple_summary": summary.simple_summary,
                    "who_is_it_for": summary.who_is_it_for,
                    "important_dates": summary.important_dates,
                    "action_steps": summary.action_steps,
                    "required_documents": summary.required_documents,
                    "source_references": summary.source_references,
                    "confidence_notes": summary.confidence_notes,
                }
                if summary
                else None
            ),
        }
    )
    return ApiResponse(data=card)


@router.get("/{notice_id}/versions", response_model=ApiResponse[dict])
def get_notice_versions_and_diff(
    notice_id: str,
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    """Return full version history and structured comparison between latest two versions."""
    notice = db.get(Notice, notice_id)
    if not notice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notice not found.")
    versions = list(
        db.execute(
            select(NoticeVersion)
            .where(NoticeVersion.notice_id == notice.id)
            .order_by(NoticeVersion.version_number.desc())
        )
        .scalars()
        .all()
    )
    latest_diff = None
    if len(versions) >= 2:
        newest, previous = versions[0], versions[1]
        latest_diff = {
            "change_type": newest.change_type,
            "previous_version": previous.version_number,
            "new_version": newest.version_number,
            "previous_deadline": previous.extracted_deadline_iso,
            "new_deadline": newest.extracted_deadline_iso,
            "previous_title": previous.title,
            "new_title": newest.title,
            "detected_at": newest.detected_at.isoformat(),
            "change_summary": notice.change_summary,
            "source_url": newest.source_url,
            "diff_details": newest.diff_json,
        }
    return ApiResponse(
        data={
            "notice_id": notice.id,
            "current_version": notice.current_version,
            "latest_comparison": latest_diff,
            "versions": [
                {
                    "version_number": v.version_number,
                    "title": v.title,
                    "change_type": v.change_type,
                    "extracted_deadline_iso": v.extracted_deadline_iso,
                    "source_url": v.source_url,
                    "detected_at": v.detected_at.isoformat(),
                    "diff_details": v.diff_json,
                }
                for v in versions
            ],
        }
    )


@router.get("/documents/{document_id}/download")
def download_document(
    document_id: str,
    db: Session = Depends(get_db),
) -> FileResponse:
    doc = db.get(Document, document_id)
    if not doc or not doc.local_path or not Path(doc.local_path).exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cached document file not available.")
    return FileResponse(doc.local_path, media_type=doc.mime_type, filename=doc.filename)


@router.post("/{notice_id}/save", response_model=ApiResponse[dict])
def save_notice(
    notice_id: str,
    payload: SavedNoticeNoteRequest | None = None,
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    notice = db.get(Notice, notice_id)
    if not notice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notice not found.")
    existing = db.execute(
        select(SavedNotice).where(
            SavedNotice.installation_id == inst.id, SavedNotice.notice_id == notice_id
        )
    ).scalar_one_or_none()
    if existing:
        if payload and payload.note is not None:
            existing.note = payload.note
            db.commit()
        return ApiResponse(message="Notice already saved.", data={"saved": True, "notice_id": notice_id})

    db.add(
        SavedNotice(
            installation_id=inst.id,
            notice_id=notice_id,
            note=payload.note if payload else None,
        )
    )
    db.commit()
    return ApiResponse(message="Notice saved for offline reading.", data={"saved": True, "notice_id": notice_id})


@router.delete("/{notice_id}/save", response_model=ApiResponse[dict])
def unsave_notice(
    notice_id: str,
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    existing = db.execute(
        select(SavedNotice).where(
            SavedNotice.installation_id == inst.id, SavedNotice.notice_id == notice_id
        )
    ).scalar_one_or_none()
    if existing:
        db.delete(existing)
        db.commit()
    return ApiResponse(message="Notice removed from saved list.", data={"saved": False, "notice_id": notice_id})
