from __future__ import annotations

import io

from reportlab.pdfgen import canvas

from app.ai.service import parse_voice_query
from app.monitoring.pdf_processor import extract_pdf_bytes


def test_voice_intent_hindi_railway_bihar() -> None:
    intent = parse_voice_query("मुझे बिहार में रेलवे की नई भर्ती की जानकारी चाहिए।", language="hi")
    assert intent.category == "railway_recruitment"
    assert intent.state == "Bihar"
    assert intent.notice_type == "recruitment"
    assert "रेलवे" in intent.keywords or "बिहार" in intent.keywords


def test_voice_intent_english_scholarship() -> None:
    intent = parse_voice_query("I want new scholarship updates in Uttar Pradesh", language="en")
    assert intent.category == "scholarships"
    assert intent.state == "Uttar Pradesh"
    assert intent.notice_type == "scholarship"


def test_pdf_extraction_and_scanned_fallback() -> None:
    # Normal text PDF
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(40, 750, "Public Tender Notice No 2026/01")
    c.drawString(40, 730, "Application Deadline: 28 February 2026")
    c.drawString(40, 710, "Fee: Rs. 1000")
    c.showPage()
    c.save()
    res = extract_pdf_bytes(buf.getvalue())
    assert res.ok is True
    assert res.method == "pypdf"
    assert res.page_count == 1
    assert "28 February 2026" in res.extracted_text

    # Blank/scanned-like PDF with no embedded text
    buf2 = io.BytesIO()
    c2 = canvas.Canvas(buf2)
    c2.rect(50, 500, 200, 100, fill=1)
    c2.showPage()
    c2.save()
    res2 = extract_pdf_bytes(buf2.getvalue())
    assert res2.ok is False
    assert res2.text_uncertain is True
    assert res2.method == "failed"
    assert res2.error_message is not None
