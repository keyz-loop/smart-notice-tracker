from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from urllib.parse import urljoin

import feedparser
from bs4 import BeautifulSoup, Tag
from dateutil import parser as date_parser

from app.core.security import canonicalize_url, sha256_text

NOISE_SELECTORS = [
    "script",
    "style",
    "noscript",
    "iframe",
    "svg",
    "nav",
    "footer",
    "header .advertisement",
    ".ads",
    ".ad-banner",
    ".advertisement",
    ".cookie-banner",
    ".visitor-counter",
    ".social-share",
    ".marquee-ad",
    "[role='banner']",
    "[aria-hidden='true']",
]

NOTICE_KEYWORDS = re.compile(
    r"(notice|notification|recruitment|vacancy|vacancies|result|admit\s*card|exam|examination|"
    r"schedule|timetable|scholarship|tender|circular|corrigendum|advt|advertisement|"
    r"deadline|last\s*date|apply|application|internship|scheme|merit\s*list|counsel|"
    r"सूं?चना|भर्ती|परिणाम|प्रवेश\s*पत्र|परीक्षा|छात्रवृत्ति|निविदा|अधिसूचना|विज्ञापन|तिथि)",
    re.IGNORECASE,
)

DATE_PATTERN = re.compile(
    r"\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}[/-]\d{1,2}[/-]\d{1,2}|"
    r"\d{1,2}\s+(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{2,4}|"
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{1,2},?\s+\d{4})\b",
    re.IGNORECASE,
)

DEADLINE_CONTEXT_RE = re.compile(
    r"(?:last\s*date|deadline|closing\s*date|extended\s*(?:to|till|upto)|apply\s*(?:by|before|till|upto)|"
    r"submission\s*date|अंतिम\s*तिथि|आखिरी\s*तारीख)\s*[:\-–]?\s*([^\n.;|]{4,40})",
    re.IGNORECASE,
)

SKIP_LINK_TEXT = re.compile(
    r"^(home|login|log\s*in|sign\s*in|register|contact|about|skip\s*to|menu|search|"
    r"privacy|terms|disclaimer|sitemap|accessibility|hindi|english|facebook|twitter|"
    r"youtube|instagram|linkedin|arrow|back|next|previous|more|read\s*more|click\s*here)$",
    re.IGNORECASE,
)


@dataclass
class ExtractedNoticeItem:
    fingerprint: str
    title: str
    url: str
    content: str
    published_date_iso: str | None = None
    deadline_iso: str | None = None
    document_urls: list[str] = field(default_factory=list)
    content_hash: str = ""
    raw_metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "fingerprint": self.fingerprint,
            "title": self.title,
            "url": self.url,
            "content": self.content,
            "published_date_iso": self.published_date_iso,
            "deadline_iso": self.deadline_iso,
            "document_urls": self.document_urls,
            "content_hash": self.content_hash,
            "raw_metadata": self.raw_metadata,
        }


@dataclass
class ExtractionResult:
    ok: bool
    source_type: str  # rss | json_api | html
    page_title: str
    items: list[ExtractedNoticeItem]
    raw_text_excerpt: str = ""
    error_message: str | None = None


def parse_date_safe(text: str | None) -> datetime | None:
    if not text:
        return None
    cleaned = re.sub(r"\s+", " ", text).strip(" :-–|,.")
    if len(cleaned) < 6:
        return None
    try:
        dt = date_parser.parse(cleaned, dayfirst=True, fuzzy=True)
        if dt.year < 1995 or dt.year > 2100:
            return None
        return dt
    except Exception:
        return None


def _extract_deadline_from_text(text: str) -> str | None:
    match = DEADLINE_CONTEXT_RE.search(text)
    if match:
        candidate = match.group(1)
        date_match = DATE_PATTERN.search(candidate)
        if date_match:
            parsed = parse_date_safe(date_match.group(0))
            if parsed:
                return parsed.date().isoformat()
        parsed = parse_date_safe(candidate)
        if parsed:
            return parsed.date().isoformat()
    return None


def _extract_first_date(text: str) -> str | None:
    match = DATE_PATTERN.search(text)
    if match:
        parsed = parse_date_safe(match.group(0))
        if parsed:
            return parsed.date().isoformat()
    return None


def _clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _make_fingerprint(source_url: str, item_url: str, title: str) -> str:
    # Stable across minor whitespace or deadline wording edits while distinct per notice
    canon_item = canonicalize_url(item_url) if item_url else ""
    canon_title = re.sub(r"\W+", " ", title.lower()).strip()
    if canon_item and canon_item != canonicalize_url(source_url):
        # Include short title slug when URL is a listing anchor so distinct items stay separate
        if "?" in canon_item or canon_item.endswith((".pdf", ".doc", ".docx")):
            return sha256_text(f"{canon_item}")
        return sha256_text(f"{canon_item}|{canon_title[:100]}")
    return sha256_text(f"{canonicalize_url(source_url)}|{canon_title[:120]}")


def _is_document_url(url: str) -> bool:
    lower = url.lower().split("?")[0]
    return lower.endswith((".pdf", ".doc", ".docx", ".xls", ".xlsx"))


def extract_from_rss(raw_text: str, source_url: str) -> ExtractionResult:
    feed = feedparser.parse(raw_text)
    if feed.bozo and not feed.entries:
        return ExtractionResult(
            ok=False,
            source_type="rss",
            page_title="",
            items=[],
            error_message="Failed to parse RSS/Atom feed.",
        )

    page_title = _clean_text(getattr(feed.feed, "title", "") or source_url)
    items: list[ExtractedNoticeItem] = []
    seen: set[str] = set()

    for entry in feed.entries[:100]:
        title = _clean_text(getattr(entry, "title", "") or "")
        if not title:
            continue
        link = urljoin(source_url, getattr(entry, "link", "") or source_url)
        summary_html = getattr(entry, "summary", "") or getattr(entry, "description", "") or ""
        summary_text = _clean_text(BeautifulSoup(summary_html, "lxml").get_text(" "))
        combined = f"{title}. {summary_text}".strip()

        pub_iso = None
        for attr in ("published", "updated"):
            val = getattr(entry, attr, None)
            parsed = parse_date_safe(val)
            if parsed:
                pub_iso = parsed.date().isoformat()
                break

        doc_urls: list[str] = []
        if _is_document_url(link):
            doc_urls.append(link)
        for enc in getattr(entry, "enclosures", []) or []:
            href = enc.get("href") or enc.get("url")
            if href:
                doc_urls.append(urljoin(source_url, href))
        # Also pull PDF links from summary HTML
        if "<a" in summary_html.lower():
            for a in BeautifulSoup(summary_html, "lxml").find_all("a", href=True):
                href = urljoin(source_url, a["href"])
                if _is_document_url(href) and href not in doc_urls:
                    doc_urls.append(href)

        deadline_iso = _extract_deadline_from_text(combined)
        fp = _make_fingerprint(source_url, link, title)
        if fp in seen:
            continue
        seen.add(fp)
        content_hash = sha256_text(f"{title}|{summary_text}|{deadline_iso or ''}|{','.join(sorted(doc_urls))}")
        items.append(
            ExtractedNoticeItem(
                fingerprint=fp,
                title=title[:1000],
                url=link[:1000],
                content=combined[:6000],
                published_date_iso=pub_iso,
                deadline_iso=deadline_iso,
                document_urls=doc_urls[:5],
                content_hash=content_hash,
                raw_metadata={"feed_entry_id": getattr(entry, "id", None)},
            )
        )

    excerpt = " | ".join(i.title for i in items[:8])
    return ExtractionResult(
        ok=True,
        source_type="rss",
        page_title=page_title[:500],
        items=items,
        raw_text_excerpt=excerpt[:2000],
    )


def extract_from_json(raw_text: str, source_url: str) -> ExtractionResult:
    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        return ExtractionResult(
            ok=False,
            source_type="json_api",
            page_title="",
            items=[],
            error_message=f"Invalid JSON response: {exc}",
        )

    records: list[dict[str, Any]] = []
    if isinstance(payload, list):
        records = [r for r in payload if isinstance(r, dict)]
    elif isinstance(payload, dict):
        for key in ("notices", "items", "results", "data", "records"):
            if isinstance(payload.get(key), list):
                records = [r for r in payload[key] if isinstance(r, dict)]
                break

    items: list[ExtractedNoticeItem] = []
    seen: set[str] = set()
    for rec in records[:100]:
        title = _clean_text(str(rec.get("title") or rec.get("name") or rec.get("subject") or ""))
        if not title:
            continue
        link = urljoin(source_url, str(rec.get("url") or rec.get("link") or source_url))
        body = _clean_text(
            str(rec.get("description") or rec.get("summary") or rec.get("content") or title)
        )
        deadline_raw = rec.get("deadline") or rec.get("last_date") or rec.get("closing_date")
        deadline_dt = parse_date_safe(str(deadline_raw)) if deadline_raw else None
        deadline_iso = deadline_dt.date().isoformat() if deadline_dt else _extract_deadline_from_text(body)
        pub_raw = rec.get("published_date") or rec.get("date") or rec.get("created_at")
        pub_dt = parse_date_safe(str(pub_raw)) if pub_raw else None
        pub_iso = pub_dt.date().isoformat() if pub_dt else None
        doc_urls: list[str] = []
        pdf = rec.get("pdf_url") or rec.get("document_url")
        if pdf:
            doc_urls.append(urljoin(source_url, str(pdf)))
        fp = _make_fingerprint(source_url, link, title)
        if fp in seen:
            continue
        seen.add(fp)
        content_hash = sha256_text(f"{title}|{body}|{deadline_iso or ''}|{','.join(sorted(doc_urls))}")
        items.append(
            ExtractedNoticeItem(
                fingerprint=fp,
                title=title[:1000],
                url=link[:1000],
                content=body[:6000],
                published_date_iso=pub_iso,
                deadline_iso=deadline_iso,
                document_urls=doc_urls[:5],
                content_hash=content_hash,
            )
        )

    return ExtractionResult(
        ok=True,
        source_type="json_api",
        page_title=source_url[:500],
        items=items,
        raw_text_excerpt=" | ".join(i.title for i in items[:8])[:2000],
    )


def _strip_noise(soup: BeautifulSoup) -> None:
    for selector in NOISE_SELECTORS:
        for el in soup.select(selector):
            el.decompose()


def _extract_item_from_element(el: Tag, source_url: str) -> ExtractedNoticeItem | None:
    # Prefer structured link inside card/row/li
    anchor = el if el.name == "a" else el.find("a", href=True)
    full_text = _clean_text(el.get_text(" "))
    if len(full_text) < 12 or len(full_text) > 1200:
        return None

    href = ""
    anchor_text = ""
    if anchor and anchor.has_attr("href"):
        raw_href = str(anchor["href"]).strip()
        if raw_href.startswith(("javascript:", "mailto:", "tel:", "#")):
            return None
        href = urljoin(source_url, raw_href)
        anchor_text = _clean_text(anchor.get_text(" "))

    title = anchor_text if len(anchor_text) >= 12 else full_text[:220]
    if SKIP_LINK_TEXT.match(title.strip()):
        return None

    doc_urls: list[str] = []
    if href and _is_document_url(href):
        doc_urls.append(href)
    for sub_a in el.find_all("a", href=True):
        sub_href = urljoin(source_url, str(sub_a["href"]).strip())
        if _is_document_url(sub_href) and sub_href not in doc_urls:
            doc_urls.append(sub_href)

    # Try explicit data attributes or text extraction for deadline/date
    deadline_iso = None
    if el.has_attr("data-deadline"):
        dt = parse_date_safe(str(el["data-deadline"]))
        deadline_iso = dt.date().isoformat() if dt else None
    if not deadline_iso:
        deadline_iso = _extract_deadline_from_text(full_text)

    pub_iso = None
    time_tag = el.find("time")
    if time_tag:
        pub_dt = parse_date_safe(time_tag.get("datetime") or time_tag.get_text(" "))
        pub_iso = pub_dt.date().isoformat() if pub_dt else None
    if not pub_iso:
        pub_iso = _extract_first_date(full_text)

    final_url = href or source_url
    fp = _make_fingerprint(source_url, final_url, title)
    # Use data-notice-id when present for stable identity even if title/deadline changes
    if el.has_attr("data-notice-id"):
        fp = sha256_text(f"{canonicalize_url(source_url)}|id:{el['data-notice-id']}")

    content_hash = sha256_text(
        f"{title}|{full_text}|{deadline_iso or ''}|{','.join(sorted(doc_urls))}"
    )
    return ExtractedNoticeItem(
        fingerprint=fp,
        title=title[:1000],
        url=final_url[:1000],
        content=full_text[:6000],
        published_date_iso=pub_iso,
        deadline_iso=deadline_iso,
        document_urls=doc_urls[:5],
        content_hash=content_hash,
    )


def extract_from_html(
    raw_html: str, source_url: str, *, css_selector: str | None = None
) -> ExtractionResult:
    if not raw_html or len(raw_html.strip()) < 20:
        return ExtractionResult(
            ok=False,
            source_type="html",
            page_title="",
            items=[],
            error_message="The page returned empty content.",
        )

    soup = BeautifulSoup(raw_html, "lxml")
    page_title = _clean_text(soup.title.get_text(" ")) if soup.title else source_url

    # Check JSON-LD structured notices if present
    items: list[ExtractedNoticeItem] = []
    seen: set[str] = set()

    def _add(item: ExtractedNoticeItem | None) -> None:
        if item and item.fingerprint not in seen:
            seen.add(item.fingerprint)
            items.append(item)

    _strip_noise(soup)

    # 1. Explicit CSS selector configured for source
    if css_selector:
        for el in soup.select(css_selector)[:120]:
            _add(_extract_item_from_element(el, source_url))

    # 2. Semantic notice containers (data-notice-id, article, notice tables, lists)
    if not items:
        for el in soup.select("[data-notice-id]")[:120]:
            _add(_extract_item_from_element(el, source_url))

    if not items:
        for el in soup.select(
            "main article, .notice-item, .notice, .notification-item, .latest-news li, "
            ".whats-new li, .updates li, .tender-row, .job-item, table tr"
        )[:200]:
            if el.name == "tr" and el.find("th"):
                continue
            item = _extract_item_from_element(el, source_url)
            if item and (item.document_urls or NOTICE_KEYWORDS.search(item.content) or el.find("time")):
                _add(item)

    # 3. Fallback: notice-relevant links or PDF links across body
    if not items:
        for a in soup.find_all("a", href=True)[:300]:
            href = urljoin(source_url, str(a["href"]).strip())
            text = _clean_text(a.get_text(" "))
            if len(text) < 12 or SKIP_LINK_TEXT.match(text):
                continue
            if _is_document_url(href) or NOTICE_KEYWORDS.search(text):
                _add(_extract_item_from_element(a, source_url))

    # 4. Last fallback: top meaningful content links (so generic public pages still preview cleanly)
    if not items:
        for a in soup.find_all("a", href=True)[:100]:
            text = _clean_text(a.get_text(" "))
            if 18 <= len(text) <= 220 and not SKIP_LINK_TEXT.match(text):
                _add(_extract_item_from_element(a, source_url))
            if len(items) >= 15:
                break

    body_text = _clean_text(soup.get_text(" "))[:2000]
    return ExtractionResult(
        ok=True,
        source_type="html",
        page_title=page_title[:500],
        items=items[:80],
        raw_text_excerpt=body_text,
    )


def extract_notices(
    *,
    raw_text: str,
    content_type: str,
    source_url: str,
    source_type_hint: str = "html",
    css_selector: str | None = None,
) -> ExtractionResult:
    ct = content_type.lower()
    stripped = raw_text.lstrip()

    if (
        source_type_hint == "rss"
        or "xml" in ct
        or "rss" in ct
        or "atom" in ct
        or stripped.startswith("<?xml")
        or "<rss" in stripped[:300].lower()
        or "<feed" in stripped[:300].lower()
    ):
        return extract_from_rss(raw_text, source_url)

    if source_type_hint == "json_api" or "application/json" in ct or stripped.startswith(("{", "[")):
        res = extract_from_json(raw_text, source_url)
        if res.ok:
            return res

    return extract_from_html(raw_html=raw_text, source_url=source_url, css_selector=css_selector)
