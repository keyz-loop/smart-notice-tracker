from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.security import canonicalize_url, url_hash, validate_public_url
from app.database.seed_sources import CATEGORIES_METADATA
from app.database.session import get_db
from app.models.core_models import PublicSource
from app.monitoring.extractor import extract_notices
from app.monitoring.fetcher import fetch_public_url
from app.schemas.common import (
    ApiResponse,
    SourcePreviewItem,
    SourcePreviewRequest,
    SourcePreviewResponse,
    SourceResponse,
)

router = APIRouter(prefix="/sources", tags=["Public Sources"])


@router.get("/categories", response_model=ApiResponse[list[dict]])
def list_categories() -> ApiResponse[list[dict]]:
    return ApiResponse(data=CATEGORIES_METADATA)


@router.get("/catalog", response_model=ApiResponse[list[SourceResponse]])
def list_catalog_sources(
    q: str | None = Query(default=None, max_length=120),
    category: str | None = Query(default=None),
    country: str | None = Query(default=None),
    state: str | None = Query(default=None),
    district: str | None = Query(default=None),
    institution: str | None = Query(default=None),
    include_unverified: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> ApiResponse[list[SourceResponse]]:
    stmt = select(PublicSource)
    if not include_unverified:
        stmt = stmt.where(
            PublicSource.is_catalog_listed.is_(True),
            PublicSource.is_catalog_verified.is_(True),
            PublicSource.is_enabled.is_(True),
        )
    if category:
        stmt = stmt.where(PublicSource.category == category)
    if country:
        stmt = stmt.where(PublicSource.country.ilike(f"%{country}%"))
    if state:
        stmt = stmt.where(PublicSource.state.ilike(f"%{state}%"))
    if district:
        stmt = stmt.where(PublicSource.district.ilike(f"%{district}%"))
    if institution:
        stmt = stmt.where(PublicSource.institution.ilike(f"%{institution}%"))
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                PublicSource.name.ilike(pattern),
                PublicSource.name_hi.ilike(pattern),
                PublicSource.description.ilike(pattern),
                PublicSource.institution.ilike(pattern),
                PublicSource.category.ilike(pattern),
                PublicSource.state.ilike(pattern),
            )
        )
    stmt = stmt.order_by(PublicSource.name.asc())
    sources = list(db.execute(stmt).scalars().all())
    return ApiResponse(data=[SourceResponse.model_validate(s) for s in sources])


@router.post("/preview", response_model=ApiResponse[SourcePreviewResponse])
async def preview_source_url(
    payload: SourcePreviewRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[SourcePreviewResponse]:
    """Validate a public website URL and preview detected notices & PDFs before creating a tracker."""
    valid, err = validate_public_url(payload.url)
    if not valid:
        return ApiResponse(
            message=err or "Unsupported URL.",
            data=SourcePreviewResponse(
                supported=False,
                url=payload.url,
                error_code="invalid_url",
                user_message=err or "Please enter a valid public http:// or https:// website link.",
            ),
        )

    canon = canonicalize_url(payload.url)
    existing = db.execute(
        select(PublicSource).where(PublicSource.canonical_url_hash == url_hash(canon))
    ).scalar_one_or_none()

    fetch = await fetch_public_url(canon, rate_limit_seconds=0.5)
    if not fetch.ok:
        return ApiResponse(
            message="Website could not be checked right now.",
            data=SourcePreviewResponse(
                supported=False,
                url=canon,
                existing_source_id=existing.id if existing else None,
                error_code=fetch.error_code,
                user_message=fetch.error_message
                or "This website could not be reached for preview. Not all websites allow automated checks.",
            ),
        )

    extraction = extract_notices(
        raw_text=fetch.text,
        content_type=fetch.content_type,
        source_url=fetch.final_url,
    )
    if not extraction.ok:
        return ApiResponse(
            message="Notice section could not be extracted.",
            data=SourcePreviewResponse(
                supported=False,
                url=fetch.final_url,
                existing_source_id=existing.id if existing else None,
                error_code="extraction_failed",
                user_message=extraction.error_message
                or "We reached the page, but could not identify a notice list to monitor.",
            ),
        )

    pdf_count = sum(1 for item in extraction.items if item.document_urls)
    preview_items = [
        SourcePreviewItem(
            title=item.title,
            url=item.url,
            published_date_iso=item.published_date_iso,
            deadline_iso=item.deadline_iso,
            has_pdf=bool(item.document_urls),
        )
        for item in extraction.items[:10]
    ]
    return ApiResponse(
        message="Source verified and ready to monitor.",
        data=SourcePreviewResponse(
            supported=True,
            url=fetch.final_url,
            page_title=extraction.page_title,
            source_type=extraction.source_type,
            item_count=len(extraction.items),
            pdf_count=pdf_count,
            preview_items=preview_items,
            existing_source_id=existing.id if existing else None,
            user_message=(
                f"Found {len(extraction.items)} notice item(s)"
                + (f" and {pdf_count} linked PDF(s)." if pdf_count else ".")
            ),
        ),
    )
