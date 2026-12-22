from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.monitoring_models import AISummary, Document, ExtractedFact, Notice

SUPPORTED_LANGUAGES = {"hi", "en", "bho"}

CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "railway_recruitment": ["railway", "rrb", "rrc", "rail", "रेलवे", "रेल", "ट्रेन"],
    "banking_recruitment": ["bank", "banking", "ibps", "sbi", "rbi", "बैंक", "बैंकिंग"],
    "ssc_examinations": ["ssc", "staff selection", "cgl", "chsl", "mts", "gd", "एसएससी"],
    "upsc_examinations": ["upsc", "ias", "ips", "civil service", "यूपीएससी"],
    "state_government_recruitment": ["state govt", "state government", "bpsc", "uppsc", "bihar psc", "राज्य भर्ती", "बीपीएससी", "पीएससी"],
    "government_jobs": ["job", "recruitment", "vacancy", "bharti", "भर्ती", "नौकरी", "सरकारी"],
    "university_results": ["result", "marks", "score", "परिणाम", "रिजल्ट", "यूनिवर्सिटी", "विश्वविद्यालय"],
    "admit_cards": ["admit card", "hall ticket", "प्रवेश पत्र", "एडमिट कार्ड"],
    "examination_schedules": ["exam", "schedule", "timetable", "date sheet", "परीक्षा", "समय सारणी"],
    "scholarships": ["scholarship", "fellowship", "stipend", "छात्रवृत्ति", "स्कॉलरशिप"],
    "college_notices": ["college", "admission", "circular", "कॉलेज", "दाखिला", "नामांकन"],
    "internships": ["internship", "apprentice", "training", "इंटर्नशिप", "प्रशिक्षण"],
    "government_schemes": ["scheme", "yojana", "benefit", "योजना", "सब्सिडी"],
    "public_tenders": ["tender", "bid", "eprocure", "auction", "निविदा", "टेंडर"],
}

STATE_ALIASES: dict[str, str] = {
    "bihar": "Bihar",
    "बिहार": "Bihar",
    "uttar pradesh": "Uttar Pradesh",
    "उत्तर प्रदेश": "Uttar Pradesh",
    "up": "Uttar Pradesh",
    "delhi": "Delhi",
    "दिल्ली": "Delhi",
    "maharashtra": "Maharashtra",
    "महाराष्ट्र": "Maharashtra",
    "rajasthan": "Rajasthan",
    "राजस्थान": "Rajasthan",
    "madhya pradesh": "Madhya Pradesh",
    "मध्य प्रदेश": "Madhya Pradesh",
    "jharkhand": "Jharkhand",
    "झारखंड": "Jharkhand",
    "west bengal": "West Bengal",
    "प. बंगाल": "West Bengal",
    "bengal": "West Bengal",
}


@dataclass
class QAAnswer:
    answer: str
    grounded: bool
    found_in_notice: bool
    source_references: list[dict[str, Any]]
    provider: str
    confidence: str
    spoken_text: str


@dataclass
class VoiceIntent:
    raw_text: str
    category: str | None
    state: str | None
    keywords: list[str]
    notice_type: str
    summary_text: str
    confidence: str


def _normalize_lang(language: str | None) -> str:
    if not language:
        return "hi"
    code = language.lower().split("-")[0]
    return code if code in SUPPORTED_LANGUAGES else "en"


def parse_voice_query(text: str, language: str = "hi") -> VoiceIntent:
    """Extract category, state, keywords, and notice type from spoken Hindi/English/Bhojpuri."""
    cleaned = re.sub(r"\s+", " ", text).strip()
    lower = cleaned.lower()

    matched_category: str | None = None
    best_hits = 0
    for cat, kws in CATEGORY_KEYWORDS.items():
        hits = 0
        for kw in kws:
            if kw.isascii():
                if re.search(rf"\b{re.escape(kw)}\b", lower):
                    hits += 1
            elif kw in lower:
                hits += 1
        if hits > best_hits:
            best_hits = hits
            matched_category = cat

    matched_state: str | None = None
    for alias, canonical in STATE_ALIASES.items():
        if re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", lower):
            matched_state = canonical
            break

    notice_type = "new_notice"
    if any(w in lower for w in ["result", "परिणाम", "रिजल्ट"]):
        notice_type = "result"
    elif any(w in lower for w in ["admit", "प्रवेश पत्र", "एडमिट"]):
        notice_type = "admit_card"
    elif any(w in lower for w in ["deadline", "last date", "अंतिम तिथि", "आखिरी तारीख"]):
        notice_type = "deadline_changed"
    elif any(w in lower for w in ["scholarship", "छात्रवृत्ति"]):
        notice_type = "scholarship"
    elif any(w in lower for w in ["bharti", "recruitment", "vacancy", "भर्ती", "नौकरी"]):
        notice_type = "recruitment"

    stop_words = {
        "मुझे", "में", "की", "का", "के", "नई", "नया", "जानकारी", "चाहिए", "है", "हूं",
        "बताओ", "सूचना", "खबर", "i", "want", "need", "about", "in", "for", "new",
        "latest", "updates", "update", "notice", "notices", "the", "a", "an", "of",
        "हमरा", "के", "चाहीं", "खबरिया",
    }
    raw_tokens = re.findall(r"[\w\u0900-\u097F]{2,}", lower)
    keywords: list[str] = []
    for tok in raw_tokens:
        if tok not in stop_words and tok not in keywords:
            keywords.append(tok)

    lang = _normalize_lang(language)
    cat_label = (matched_category or "general_notices").replace("_", " ")
    if lang == "hi":
        state_part = f" ({matched_state})" if matched_state else ""
        summary = f"आप {cat_label}{state_part} की नई सूचनाओं को ट्रैक करना चाहते हैं।"
    elif lang == "bho":
        state_part = f" ({matched_state})" if matched_state else ""
        summary = f"रउआ {cat_label}{state_part} के नया सूचना देखल चाहत बानी।"
    else:
        state_part = f" in {matched_state}" if matched_state else ""
        summary = f"You want to track {cat_label} updates{state_part}."

    return VoiceIntent(
        raw_text=cleaned,
        category=matched_category,
        state=matched_state,
        keywords=keywords[:8],
        notice_type=notice_type,
        summary_text=summary,
        confidence="confirmed" if matched_category else "uncertain",
    )


def _estimate_cost_usd(in_tokens: int, out_tokens: int) -> float:
    s = get_settings()
    return round(
        (in_tokens / 1000.0) * s.ai_estimated_cost_per_1k_input_usd
        + (out_tokens / 1000.0) * s.ai_estimated_cost_per_1k_output_usd,
        6,
    )


async def _call_llm_json(prompt: str) -> tuple[dict[str, Any] | None, str, str, int, int]:
    """Call configured provider (openai_compatible / gemini / ollama). Returns (data, provider, model, in_tok, out_tok)."""
    settings = get_settings()
    provider = settings.ai_provider.lower()
    if provider == "disabled":
        return None, "fallback_extractive", "deterministic-v1", 0, 0

    try:
        async with httpx.AsyncClient(timeout=settings.ai_timeout_seconds) as client:
            if provider == "openai_compatible" and settings.ai_api_key:
                base = settings.ai_base_url.rstrip("/") or "https://api.openai.com/v1"
                resp = await client.post(
                    f"{base}/chat/completions",
                    headers={"Authorization": f"Bearer {settings.ai_api_key}"},
                    json={
                        "model": settings.ai_model,
                        "messages": [
                            {
                                "role": "system",
                                "content": "You analyze official public notices. Only state facts present in the provided text. Never invent dates, fees, or links. Respond with valid JSON.",
                            },
                            {"role": "user", "content": prompt},
                        ],
                        "response_format": {"type": "json_object"},
                        "temperature": 0.1,
                    },
                )
                resp.raise_for_status()
                body = resp.json()
                raw = body["choices"][0]["message"]["content"]
                usage = body.get("usage", {})
                return (
                    json.loads(raw),
                    "openai_compatible",
                    settings.ai_model,
                    int(usage.get("prompt_tokens", len(prompt) // 4)),
                    int(usage.get("completion_tokens", len(raw) // 4)),
                )

            if provider == "gemini" and settings.ai_api_key:
                url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{settings.ai_model}:generateContent?key={settings.ai_api_key}"
                )
                resp = await client.post(
                    url,
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {
                            "temperature": 0.1,
                            "responseMimeType": "application/json",
                        },
                    },
                )
                resp.raise_for_status()
                body = resp.json()
                raw = body["candidates"][0]["content"]["parts"][0]["text"]
                usage = body.get("usageMetadata", {})
                return (
                    json.loads(raw),
                    "gemini",
                    settings.ai_model,
                    int(usage.get("promptTokenCount", len(prompt) // 4)),
                    int(usage.get("candidatesTokenCount", len(raw) // 4)),
                )

            if provider == "ollama":
                base = settings.ai_base_url.rstrip("/") or "http://localhost:11434"
                resp = await client.post(
                    f"{base}/api/generate",
                    json={
                        "model": settings.ai_model,
                        "prompt": prompt,
                        "stream": False,
                        "format": "json",
                    },
                )
                resp.raise_for_status()
                raw = resp.json().get("response", "{}")
                return (
                    json.loads(raw),
                    "ollama",
                    settings.ai_model,
                    len(prompt) // 4,
                    len(raw) // 4,
                )
    except Exception:
        return None, "fallback_extractive", "deterministic-v1", 0, 0

    return None, "fallback_extractive", "deterministic-v1", 0, 0


def _build_fallback_summary(
    notice: Notice,
    facts: list[ExtractedFact],
    documents: list[Document],
    language: str,
) -> dict[str, Any]:
    fact_map = {f.fact_key: f for f in facts}

    def _val(key: str) -> str | None:
        f = fact_map.get(key)
        if f and f.confidence != "not_found" and "not found" not in f.fact_value.lower():
            return f.fact_value
        return None

    org = _val("organization") or notice.organization or "the official website"
    deadline = _val("application_deadline")
    exam = _val("exam_date")
    elig = _val("eligibility") or _val("educational_qualification")
    docs_text = _val("required_documents")
    process = _val("application_process")
    app_link = _val("official_application_link") or notice.normalized_url

    important_dates: list[dict[str, str]] = []
    for k, label in [
        ("publication_date", "Published"),
        ("application_start_date", "Application Start"),
        ("application_deadline", "Last Date"),
        ("exam_date", "Exam Date"),
    ]:
        v = _val(k)
        if v:
            important_dates.append({"label": label, "value": v})

    if language == "hi":
        summary = f"{org} से एक नया नोटिस आया है: {notice.title}."
        if deadline:
            summary += f" आवेदन की अंतिम तिथि: {deadline}."
        if notice.change_summary:
            summary += f" अपडेट: {notice.change_summary}"
        who = elig or "योग्यता की जानकारी इस नोटिस में नहीं मिली — कृपया मूल आधिकारिक नोटिस देखें।"
        steps = [
            "मूल आधिकारिक नोटिस लिंक खोलें और पूरी जानकारी पढ़ें।",
            f"अंतिम तिथि जांचें: {deadline}." if deadline else "नोटिस में आवेदन की अंतिम तिथि जांचें।",
            f"प्रक्रिया: {process}" if process else "आधिकारिक वेबसाइट पर दिए निर्देशों का पालन करें।",
        ]
        conf_note = (
            "यह सारांश बिना AI के मूल नोटिस के तथ्यों से तैयार किया गया है।"
            + (" स्कैन किए गए PDF से निकला टेक्स्ट अनिश्चित हो सकता है।" if notice.has_ocr_uncertainty else "")
        )
    elif language == "bho":
        summary = f"{org} से नया नोटिस आइल बा: {notice.title}."
        if deadline:
            summary += f" अंतिम तारीख: {deadline}."
        who = elig or "योग्यता के जानकारी नोटिस में ना मिलल — मूल नोटिस जरूर देखीं।"
        steps = [
            "मूल आधिकारिक नोटिस खोल के पूरा पढ़ीं।",
            f"अंतिम तारीख देखीं: {deadline}." if deadline else "अंतिम तारीख नोटिस में देखीं।",
            "केवल आधिकारिक वेबसाइट पर ही आवेदन करीं।",
        ]
        conf_note = (
            "ई सारांश बिना AI के मूल नोटिस से निकालल गइल बा।"
            + (" स्कैन PDF के टेक्स्ट में गलती हो सकेला।" if notice.has_ocr_uncertainty else "")
        )
    else:
        summary = f"New notice from {org}: {notice.title}."
        if deadline:
            summary += f" Application deadline: {deadline}."
        if exam:
            summary += f" Exam date: {exam}."
        if notice.change_summary:
            summary += f" Update: {notice.change_summary}"
        who = elig or "Not found in the notice. Please check the official source document."
        steps = [
            f"Open the official notice ({app_link}) and read all instructions carefully.",
            f"Note the deadline: {deadline}." if deadline else "Check whether an application deadline applies in the original PDF.",
            process or "Follow only the official application instructions published by the organization.",
        ]
        conf_note = (
            "Generated deterministically from extracted notice text (no AI provider configured)."
            + (" Text extracted via OCR from a scanned PDF may contain errors; verify against the original." if notice.has_ocr_uncertainty else "")
        )

    required_docs = (
        [d.strip(" -•,") for d in re.split(r"[,;\n]+", docs_text) if len(d.strip()) > 2][:12]
        if docs_text
        else []
    )

    refs: list[dict[str, Any]] = [{"label": "Original Notice", "url": notice.normalized_url}]
    for d in documents[:5]:
        refs.append({"label": d.filename, "url": d.url, "ocr_used": d.ocr_used})
    for f in facts:
        if f.page_number and f.confidence != "not_found":
            refs.append(
                {
                    "label": f"{f.fact_label} (PDF page {f.page_number})",
                    "url": f.source_reference,
                    "page_number": f.page_number,
                }
            )

    return {
        "simple_summary": summary,
        "who_is_it_for": who,
        "important_dates": important_dates,
        "action_steps": steps,
        "required_documents": required_docs,
        "source_references": refs[:12],
        "confidence_notes": conf_note,
    }


async def get_or_generate_summary(
    db: Session, notice: Notice, language: str = "hi", *, force_refresh: bool = False
) -> AISummary:
    """Return cached AISummary by (notice_id, latest_content_hash, language) or generate safely."""
    lang = _normalize_lang(language)
    if not force_refresh:
        existing = db.execute(
            select(AISummary).where(
                AISummary.notice_id == notice.id,
                AISummary.content_hash == notice.latest_content_hash,
                AISummary.language == lang,
            )
        ).scalar_one_or_none()
        if existing:
            return existing

    facts = list(
        db.execute(select(ExtractedFact).where(ExtractedFact.notice_id == notice.id)).scalars().all()
    )
    documents = list(
        db.execute(select(Document).where(Document.notice_id == notice.id)).scalars().all()
    )

    settings = get_settings()
    doc_text = "\n\n".join(d.extracted_text[:6000] for d in documents if d.extracted_text)
    full_context = (
        f"Title: {notice.title}\nSource URL: {notice.normalized_url}\n"
        f"Content:\n{notice.raw_content}\n\nDocuments:\n{doc_text}"
    )[: settings.ai_max_input_chars]

    lang_name = {"hi": "Simple Hindi (Devanagari)", "bho": "Simple Bhojpuri (Devanagari)", "en": "Simple English"}[lang]
    prompt = (
        f"Summarize the following official public notice in {lang_name} for ordinary citizens "
        f"with limited reading ability. Return ONLY a JSON object with keys: "
        f"simple_summary (string), who_is_it_for (string), important_dates (array of {{label, value}}), "
        f"action_steps (array of strings), required_documents (array of strings), confidence_notes (string). "
        f"NEVER invent facts, fees, dates, or eligibility.\n\n{full_context}"
    )

    llm_data, provider, model_name, in_tok, out_tok = await _call_llm_json(prompt)
    fallback = _build_fallback_summary(notice, facts, documents, lang)

    if llm_data and isinstance(llm_data.get("simple_summary"), str):
        payload = {
            "simple_summary": llm_data["simple_summary"],
            "who_is_it_for": str(llm_data.get("who_is_it_for") or fallback["who_is_it_for"]),
            "important_dates": llm_data.get("important_dates") if isinstance(llm_data.get("important_dates"), list) else fallback["important_dates"],
            "action_steps": llm_data.get("action_steps") if isinstance(llm_data.get("action_steps"), list) else fallback["action_steps"],
            "required_documents": llm_data.get("required_documents") if isinstance(llm_data.get("required_documents"), list) else fallback["required_documents"],
            "source_references": fallback["source_references"],
            "confidence_notes": str(llm_data.get("confidence_notes") or fallback["confidence_notes"]),
        }
        is_ai = True
        cost = _estimate_cost_usd(in_tok, out_tok)
    else:
        payload = fallback
        provider = "fallback_extractive"
        model_name = "deterministic-v1"
        is_ai = False
        cost = 0.0

    existing_same = db.execute(
        select(AISummary).where(
            AISummary.notice_id == notice.id,
            AISummary.content_hash == notice.latest_content_hash,
            AISummary.language == lang,
        )
    ).scalar_one_or_none()
    if existing_same:
        for k, v in payload.items():
            setattr(existing_same, k, v)
        existing_same.provider = provider
        existing_same.model_name = model_name
        existing_same.is_ai_generated = is_ai
        existing_same.input_tokens = in_tok
        existing_same.output_tokens = out_tok
        existing_same.estimated_cost_usd = cost
        db.commit()
        db.refresh(existing_same)
        return existing_same

    summary = AISummary(
        notice_id=notice.id,
        content_hash=notice.latest_content_hash,
        language=lang,
        provider=provider,
        model_name=model_name,
        is_ai_generated=is_ai,
        input_tokens=in_tok,
        output_tokens=out_tok,
        estimated_cost_usd=cost,
        **payload,
    )
    db.add(summary)
    db.commit()
    db.refresh(summary)
    return summary


async def answer_notice_question(
    db: Session, notice: Notice, question: str, language: str = "hi"
) -> QAAnswer:
    """Answer user questions strictly grounded in the notice and linked documents."""
    lang = _normalize_lang(language)
    facts = list(
        db.execute(select(ExtractedFact).where(ExtractedFact.notice_id == notice.id)).scalars().all()
    )
    documents = list(
        db.execute(select(Document).where(Document.notice_id == notice.id)).scalars().all()
    )
    q_lower = question.lower().strip()
    refs: list[dict[str, Any]] = [{"label": "Original Notice", "url": notice.normalized_url}]

    fact_map = {f.fact_key: f for f in facts}

    # Try configured LLM first for natural grounded QA
    settings = get_settings()
    if settings.ai_provider.lower() != "disabled":
        doc_text = "\n\n".join(d.extracted_text[:5000] for d in documents if d.extracted_text)
        context = (
            f"Title: {notice.title}\nChange summary: {notice.change_summary or 'None'}\n"
            f"Content:\n{notice.raw_content}\n\nDocuments:\n{doc_text}"
        )[: settings.ai_max_input_chars]
        prompt = (
            f"Answer the question ONLY using the official notice below. Do NOT invent answers or guarantee eligibility. "
            f"If the answer is not in the notice, set found_in_notice=false and clearly say so. "
            f"Respond in JSON: {{\"answer\": string, \"found_in_notice\": bool}}. Language: {lang}.\n\n"
            f"Question: {question}\n\nNotice:\n{context}"
        )
        llm_data, provider, _model, _in, _out = await _call_llm_json(prompt)
        if llm_data and isinstance(llm_data.get("answer"), str):
            found = bool(llm_data.get("found_in_notice", False))
            ans = llm_data["answer"]
            return QAAnswer(
                answer=ans,
                grounded=True,
                found_in_notice=found,
                source_references=refs,
                provider=provider,
                confidence="uncertain" if notice.has_ocr_uncertainty else ("confirmed" if found else "not_found"),
                spoken_text=ans,
            )

    # Deterministic grounded fallback QA mapped to extracted facts
    def _reply(key: str, hi_label: str, en_label: str, bho_label: str) -> QAAnswer | None:
        f = fact_map.get(key)
        if f and f.confidence != "not_found" and "not found" not in f.fact_value.lower():
            item_refs = list(refs)
            if f.page_number:
                item_refs.append({"label": f"PDF page {f.page_number}", "url": f.source_reference})
            if lang == "hi":
                ans = f"{hi_label}: {f.fact_value}"
            elif lang == "bho":
                ans = f"{bho_label}: {f.fact_value}"
            else:
                ans = f"{en_label}: {f.fact_value}"
            return QAAnswer(
                answer=ans,
                grounded=True,
                found_in_notice=True,
                source_references=item_refs,
                provider="fallback_extractive",
                confidence=f.confidence,
                spoken_text=ans,
            )
        return None

    intent_rules = [
        (["fee", "fees", "फीस", "शुल्क", "पैसा"], "application_fee", "आवेदन शुल्क", "Application fee", "आवेदन फीस"),
        (["last date", "deadline", "आखिरी", "अंतिम", "तारीख", "कब तक"], "application_deadline", "आवेदन की अंतिम तिथि", "Application deadline", "अंतिम तारीख"),
        (["exam", "परीक्षा"], "exam_date", "परीक्षा तिथि", "Examination date", "परीक्षा के तारीख"),
        (["document", "डॉक्यूमेंट", "दस्तावेज", "कागजात", "कागज"], "required_documents", "आवश्यक दस्तावेज", "Required documents", "जरूरी कागजात"),
        (["how to apply", "process", "कैसे", "आवेदन कैसे"], "application_process", "आवेदन प्रक्रिया", "How to apply", "आवेदन कइसे करीं"),
        (["age", "आयु", "उम्र"], "age_requirements", "आयु सीमा", "Age requirement", "उमिर सीमा"),
        (["eligib", "apply कर", "आवेदन कर सकता", "योग्यता", "qualification", "पात्रता"], "eligibility", "पात्रता (अंतिम निर्णय मूल नोटिस से करें)", "Eligibility (confirm from official notice)", "योग्यता (मूल नोटिस जरूर देखीं)"),
        (["contact", "helpline", "email", "संपर्क", "फोन"], "contact_details", "संपर्क विवरण", "Contact details", "संपर्क"),
    ]

    if any(w in q_lower for w in ["change", "changed", "बदला", "अंतर", "update"]):
        if notice.change_summary:
            ans = notice.change_summary
            return QAAnswer(
                answer=ans,
                grounded=True,
                found_in_notice=True,
                source_references=refs,
                provider="fallback_extractive",
                confidence="confirmed",
                spoken_text=ans,
            )
        not_chg = {
            "hi": "इस नोटिस के पिछले संस्करण में कोई दर्ज बदलाव नहीं मिला।",
            "bho": "एह नोटिस में कवनो बदलल जानकारी दर्ज नइखे।",
            "en": "No recorded changes were found compared to a previous version of this notice.",
        }[lang]
        return QAAnswer(
            answer=not_chg,
            grounded=True,
            found_in_notice=False,
            source_references=refs,
            provider="fallback_extractive",
            confidence="not_found",
            spoken_text=not_chg,
        )

    for triggers, fact_key, hi_l, en_l, bho_l in intent_rules:
        if any(t in q_lower for t in triggers):
            found = _reply(fact_key, hi_l, en_l, bho_l)
            if found:
                return found
            # Also try qualification if asking eligibility
            if fact_key == "eligibility":
                found2 = _reply("educational_qualification", "शैक्षणिक योग्यता", "Educational qualification", "पढ़ाई योग्यता")
                if found2:
                    return found2

    # Honest "not found" fallback — never hallucinate
    not_found_msg = {
        "hi": "इस सवाल का साफ जवाब इस नोटिस में नहीं मिला। कृपया मूल आधिकारिक नोटिस या PDF खोलकर जांचें।",
        "bho": "एह सवाल के जवाब एह नोटिस में ना मिलल। कृपया मूल आधिकारिक नोटिस खोल के देखीं।",
        "en": "Not found in the notice. Please open the original official notice or attached PDF to verify.",
    }[lang]
    return QAAnswer(
        answer=not_found_msg,
        grounded=True,
        found_in_notice=False,
        source_references=refs,
        provider="fallback_extractive",
        confidence="not_found",
        spoken_text=not_found_msg,
    )
