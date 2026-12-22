from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.ai.service import (
    answer_notice_question,
    get_or_generate_summary,
    parse_voice_query,
)
from app.database.session import get_db
from app.models.core_models import PublicSource
from app.models.monitoring_models import Notice
from app.schemas.common import ApiResponse, NoticeAskRequest, SourceResponse, VoiceParseRequest

router = APIRouter(prefix="/ai", tags=["AI & Voice Assistant"])


@router.post("/voice/parse", response_model=ApiResponse[dict])
def parse_voice_tracker_request(
    payload: VoiceParseRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    """Parse spoken Hindi/English/Bhojpuri request and suggest verified public sources."""
    intent = parse_voice_query(payload.text, language=payload.language)

    stmt = select(PublicSource).where(
        PublicSource.is_catalog_listed.is_(True),
        PublicSource.is_catalog_verified.is_(True),
        PublicSource.is_enabled.is_(True),
    )
    filters = []
    if intent.category:
        filters.append(PublicSource.category == intent.category)
    if intent.state:
        filters.append(PublicSource.state.ilike(f"%{intent.state}%"))
    if filters:
        stmt = stmt.where(or_(*filters))

    suggestions = list(db.execute(stmt.limit(6)).scalars().all())
    if not suggestions:
        suggestions = list(
            db.execute(
                select(PublicSource)
                .where(
                    PublicSource.is_catalog_listed.is_(True),
                    PublicSource.is_catalog_verified.is_(True),
                    PublicSource.is_enabled.is_(True),
                )
                .limit(5)
            )
            .scalars()
            .all()
        )

    return ApiResponse(
        data={
            "raw_text": intent.raw_text,
            "category": intent.category,
            "state": intent.state,
            "keywords": intent.keywords,
            "notice_type": intent.notice_type,
            "summary_text": intent.summary_text,
            "confidence": intent.confidence,
            "suggested_sources": [SourceResponse.model_validate(s).model_dump() for s in suggestions],
        }
    )


@router.post("/notices/{notice_id}/summary", response_model=ApiResponse[dict])
async def summarize_notice(
    notice_id: str,
    language: str = Query(default="hi"),
    force_refresh: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    notice = db.get(Notice, notice_id)
    if not notice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notice not found.")
    summary = await get_or_generate_summary(db, notice, language=language, force_refresh=force_refresh)
    return ApiResponse(
        data={
            "notice_id": notice.id,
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
            "spoken_text": f"{summary.simple_summary} {summary.who_is_it_for}",
        }
    )


@router.post("/notices/{notice_id}/ask", response_model=ApiResponse[dict])
async def ask_about_notice(
    notice_id: str,
    payload: NoticeAskRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    notice = db.get(Notice, notice_id)
    if not notice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notice not found.")
    ans = await answer_notice_question(db, notice, payload.question, language=payload.language)
    return ApiResponse(
        data={
            "question": payload.question,
            "answer": ans.answer,
            "grounded": ans.grounded,
            "found_in_notice": ans.found_in_notice,
            "source_references": ans.source_references,
            "provider": ans.provider,
            "confidence": ans.confidence,
            "spoken_text": ans.spoken_text,
        }
    )
