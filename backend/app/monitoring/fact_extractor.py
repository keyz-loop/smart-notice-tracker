from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.monitoring.extractor import parse_date_safe

NOT_FOUND = "Not found in the notice."


@dataclass
class ExtractedField:
    key: str
    label: str
    value: str
    source_reference: str | None = None
    page_number: int | None = None
    confidence: str = "confirmed"  # confirmed | uncertain | not_found


FIELD_PATTERNS: list[tuple[str, str, list[str]]] = [
    (
        "organization",
        "Organization",
        [
            r"(?:organization|department|board|commission|authority|university|issued\s*by|ministry)\s*[:\-–]\s*([^\n]{3,140})",
        ],
    ),
    (
        "publication_date",
        "Publication date",
        [
            r"(?:published\s*(?:on|date)?|notification\s*date|issue\s*date|date\s*of\s*issue|dated)\s*[:\-–]\s*([^\n.;]{5,45})",
        ],
    ),
    (
        "application_start_date",
        "Application start date",
        [
            r"(?:start\s*date|opening\s*date|application\s*begins?|commencement\s*of\s*(?:online\s*)?application|apply\s*from)\s*[:\-–]\s*([^\n.;]{5,45})",
        ],
    ),
    (
        "application_deadline",
        "Application deadline",
        [
            r"(?:last\s*date(?:\s*to\s*apply|\s*for\s*submission|\s*of\s*application)?|application\s*deadline|closing\s*date|deadline\s*extended\s*(?:to|till|upto)|extended\s*(?:to|till|upto)|apply\s*(?:by|before|till|upto)|अंतिम\s*तिथि|आखिरी\s*तारीख)\s*[:\-–]?\s*([^\n.;]{5,50})",
        ],
    ),
    (
        "exam_date",
        "Examination date",
        [
            r"(?:exam(?:ination)?\s*date|date\s*of\s*exam(?:ination)?|written\s*test\s*date|cbt\s*date|परीक्षा\s*तिथि)\s*[:\-–]\s*([^\n.;]{5,50})",
        ],
    ),
    (
        "eligibility",
        "Eligibility",
        [
            r"(?:eligibility(?:\s*criteria)?|who\s*can\s*apply|पात्रता)\s*[:\-–]\s*([^\n]{6,260})",
        ],
    ),
    (
        "educational_qualification",
        "Educational qualification",
        [
            r"(?:educational\s*qualification|qualification|education|शैक्षणिक\s*योग्यता)\s*[:\-–]\s*([^\n]{4,240})",
        ],
    ),
    (
        "age_requirements",
        "Age requirements",
        [
            r"(?:age\s*limit|age\s*requirements?|age\s*criteria|आयु\s*सीमा)\s*[:\-–]\s*([^\n]{4,180})",
        ],
    ),
    (
        "application_fee",
        "Application fee",
        [
            r"(?:application\s*fee|exam(?:ination)?\s*fee|fee\s*details?|fees?|आवेदन\s*शुल्क)\s*[:\-–]\s*([^\n]{3,180})",
        ],
    ),
    (
        "required_documents",
        "Required documents",
        [
            r"(?:required\s*documents?|documents?\s*required|enclosures?|आवश्यक\s*दस्तावेज)\s*[:\-–]\s*([^\n]{5,300})",
        ],
    ),
    (
        "application_process",
        "Application process",
        [
            r"(?:how\s*to\s*apply|application\s*process|mode\s*of\s*application|आवेदन\s*कैसे\s*करें)\s*[:\-–]\s*([^\n]{6,280})",
        ],
    ),
    (
        "official_application_link",
        "Official application link",
        [
            r"(?:official\s*(?:website|link|portal)|apply\s*(?:online\s*)?at|application\s*link)\s*[:\-–]?\s*(https?://[^\s<>\")]+)",
        ],
    ),
    (
        "contact_details",
        "Contact details",
        [
            r"(?:contact(?:\s*details|\s*us)?|helpline|helpdesk|email)\s*[:\-–]\s*([^\n]{5,180})",
        ],
    ),
    (
        "important_instructions",
        "Important instructions",
        [
            r"(?:important\s*instructions?|note|महत्वपूर्ण\s*निर्देश)\s*[:\-–]\s*([^\n]{6,280})",
        ],
    ),
]


def _search_with_page_ref(
    patterns: list[str],
    main_text: str,
    pages: list[dict[str, Any]] | None,
    source_url: str,
    *,
    ocr_uncertain: bool,
) -> tuple[str | None, str | None, int | None, str]:
    search_sources: list[tuple[int | None, str, bool]] = []
    if pages:
        for p in pages:
            search_sources.append(
                (p.get("page_number"), p.get("text", ""), bool(p.get("uncertain", False)))
            )
    search_sources.append((None, main_text, ocr_uncertain))

    for page_num, chunk, is_uncertain in search_sources:
        if not chunk:
            continue
        for pat in patterns:
            match = re.search(pat, chunk, re.IGNORECASE)
            if match:
                val = re.sub(r"\s+", " ", match.group(1)).strip(" ,;.")
                if len(val) >= 2:
                    ref = f"{source_url} (PDF page {page_num})" if page_num else source_url
                    conf = "uncertain" if is_uncertain else "confirmed"
                    return val, ref, page_num, conf

    return None, None, None, "not_found"


def extract_structured_facts(
    *,
    title: str,
    content: str,
    source_url: str,
    default_organization: str | None = None,
    pdf_pages: list[dict[str, Any]] | None = None,
    ocr_uncertain: bool = False,
) -> tuple[list[ExtractedField], dict[str, Any]]:
    """Extract grounded structured facts without ever fabricating missing fields."""
    fields: list[ExtractedField] = [
        ExtractedField(
            key="notice_title",
            label="Notice title",
            value=title.strip() or NOT_FOUND,
            source_reference=source_url,
            confidence="confirmed" if title.strip() else "not_found",
        )
    ]

    parsed_dates: dict[str, Any] = {
        "publication_date": None,
        "application_start_date": None,
        "application_deadline": None,
        "exam_date": None,
        "organization": default_organization,
    }

    for key, label, patterns in FIELD_PATTERNS:
        val, ref, page_num, conf = _search_with_page_ref(
            patterns, content, pdf_pages, source_url, ocr_uncertain=ocr_uncertain
        )
        if key == "organization" and not val and default_organization:
            val, ref, conf = default_organization, source_url, "confirmed"

        if key in {"publication_date", "application_start_date", "application_deadline", "exam_date"} and val:
            dt = parse_date_safe(val)
            if dt:
                parsed_dates[key] = dt
                # Keep original wording alongside standardized date when clear
                val = f"{dt.strftime('%d %B %Y')} (source text: {val})"

        if key == "organization" and val:
            parsed_dates["organization"] = val[:255]

        fields.append(
            ExtractedField(
                key=key,
                label=label,
                value=val if val else NOT_FOUND,
                source_reference=ref if val else None,
                page_number=page_num,
                confidence=conf,
            )
        )

    return fields, parsed_dates
