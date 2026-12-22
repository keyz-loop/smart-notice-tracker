from __future__ import annotations

import io
from pathlib import Path

from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas

from app.core.security import validate_public_url
from app.database.session import get_session_factory
from app.models.core_models import PublicSource
from app.monitoring.differ import calculate_deadline_delta_days
from app.monitoring.engine import run_source_check


def _make_sample_pdf(lines: list[str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    y = 780
    for line in lines:
        c.drawString(50, y, line)
        y -= 20
    c.showPage()
    c.save()
    return buf.getvalue()


def _register(client: TestClient, lang: str = "hi") -> dict:
    r = client.post("/api/v1/installations/register", json={"language": lang})
    assert r.status_code == 200
    return r.json()["data"]


def test_ssrf_and_url_validation() -> None:
    ok, _ = validate_public_url("https://ssc.gov.in/", allow_private=False)
    assert ok is True

    ok_bad_scheme, _ = validate_public_url("javascript:alert(1)", allow_private=False)
    assert ok_bad_scheme is False

    ok_local, _ = validate_public_url("http://127.0.0.1:8000/admin", allow_private=False)
    assert ok_local is False

    ok_file, _ = validate_public_url("file:///etc/passwd", allow_private=False)
    assert ok_file is False


def test_deadline_delta_calculation() -> None:
    assert calculate_deadline_delta_days("2026-01-20", "2026-01-30") == 10
    assert calculate_deadline_delta_days("2026-01-30", "2026-01-20") == -10
    assert calculate_deadline_delta_days("invalid", "2026-01-30") is None
    assert calculate_deadline_delta_days(None, "2026-01-30") is None


def test_end_to_end_baseline_new_notice_deadline_change_and_failure(
    client: TestClient, local_portal: dict, isolated_env: Path
) -> None:
    portal_url = local_portal["url"]
    state = local_portal["state"]

    # Attach a real generated PDF to the test portal
    state["pdfs"]["/pdf/railway-2026.pdf"] = _make_sample_pdf(
        [
            "Organization: Railway Recruitment Board Patna",
            "Notification: RRB Assistant Technician Recruitment 2026",
            "Application Deadline: 20 January 2026",
            "Examination Date: 15 March 2026",
            "Eligibility: Graduate or Diploma from recognized board",
            "Application Fee: Rs. 500 for General, Rs. 250 for SC/ST",
            "Required Documents: Aadhaar Card, 10th Marksheet, Photograph",
            "How to apply: Submit online form on the official portal",
        ]
    )

    state["html"] = """
    <html><head><title>Railway Test Notice Board</title></head>
    <body>
      <div class="ads">Visitor Counter: 1001 Buy Now</div>
      <div class="notice-item" data-notice-id="n1" data-deadline="2026-01-20">
        <a href="/notices/1">Old Existing Railway Notice</a>
        <span>Published: 01 January 2026. Last Date: 20 January 2026.</span>
      </div>
    </body></html>
    """

    # 1. Register TWO anonymous users tracking the SAME public URL (shared monitoring test!)
    u1 = _register(client, "hi")
    u2 = _register(client, "en")
    h1 = {"X-Install-Token": u1["install_token"]}
    h2 = {"X-Install-Token": u2["install_token"]}

    # 2. Preview URL first
    prev = client.post("/api/v1/sources/preview", json={"url": portal_url})
    assert prev.status_code == 200
    pdata = prev.json()["data"]
    assert pdata["supported"] is True
    assert pdata["page_title"] == "Railway Test Notice Board"
    assert pdata["item_count"] == 1

    # 3. Create trackers for both users (first establishes baseline -> MUST NOT flood old notices!)
    t1 = client.post(
        "/api/v1/trackers",
        headers=h1,
        json={"url": portal_url, "name": "Railway Bihar", "category": "railway_recruitment", "created_via": "link"},
    )
    assert t1.status_code == 201
    tracker1 = t1.json()["data"]

    t2 = client.post(
        "/api/v1/trackers",
        headers=h2,
        json={"url": portal_url, "name": "RRB Shared", "category": "railway_recruitment", "created_via": "link"},
    )
    assert t2.status_code == 201
    tracker2 = t2.json()["data"]
    # Both MUST share the exact same PublicSource record!
    assert tracker1["source_id"] == tracker2["source_id"]

    # Baseline MUST NOT generate new-notice notifications
    inbox1 = client.get("/api/v1/notifications/inbox", headers=h1).json()["data"]
    assert inbox1["unread_count"] == 0

    # 4. Change noise only (visitor counter) -> MUST NOT trigger false alert
    state["html"] = state["html"].replace("1001", "9999")
    chk_noise = client.post(f"/api/v1/trackers/{tracker1['id']}/check-now", headers=h1).json()["data"]
    assert chk_noise["ok"] is True
    assert chk_noise["check_state"] == "no_new_notices"

    # 5. Publish a NEW notice with linked PDF AND extend existing deadline 20 Jan -> 30 Jan
    state["html"] = """
    <html><head><title>Railway Test Notice Board</title></head>
    <body>
      <div class="notice-item" data-notice-id="n1" data-deadline="2026-01-30">
        <a href="/notices/1">Old Existing Railway Notice</a>
        <span>Published: 01 January 2026. Last Date: 30 January 2026.</span>
      </div>
      <div class="notice-item" data-notice-id="n2" data-deadline="2026-02-15">
        <a href="/notices/2">RRB Technician Recruitment 2026 Notification</a>
        <span>Last Date: 15 February 2026.</span>
        <a href="/pdf/railway-2026.pdf">Download PDF</a>
      </div>
    </body></html>
    """

    # Run ONE manual check — MUST detect both deadline extension AND new notice with PDF,
    # and fan out to BOTH u1 and u2 from that single fetch!
    hits_before = state["hits"]
    chk = client.post(f"/api/v1/trackers/{tracker1['id']}/check-now", headers=h1).json()["data"]
    assert chk["ok"] is True
    assert chk["check_state"] == "new_notices_found"
    assert chk["new_notices"] == 1
    assert chk["deadlines_changed"] == 1
    assert chk["documents_processed"] == 1
    # Exactly 1 HTML fetch + 1 PDF fetch
    assert state["hits"] - hits_before == 2

    # Duplicate check right after MUST produce zero duplicate notifications
    chk_dup = client.post(f"/api/v1/trackers/{tracker1['id']}/check-now", headers=h1).json()["data"]
    assert chk_dup["check_state"] == "no_new_notices"

    inbox1 = client.get("/api/v1/notifications/inbox", headers=h1).json()["data"]
    inbox2 = client.get("/api/v1/notifications/inbox", headers=h2).json()["data"]
    assert inbox1["unread_count"] == 2
    assert inbox2["unread_count"] == 2

    # Verify exact deadline extension message ("extended by 10 days")
    notices = client.get("/api/v1/notices?only_tracked=true", headers=h1).json()["items"]
    assert len(notices) == 2
    n1 = next(n for n in notices if "Old Existing" in n["title"])
    assert "extended by 10 days" in (n1["change_summary"] or "")
    versions = client.get(f"/api/v1/notices/{n1['id']}/versions").json()["data"]
    assert versions["current_version"] == 2
    assert versions["latest_comparison"]["previous_deadline"] == "2026-01-20"
    assert versions["latest_comparison"]["new_deadline"] == "2026-01-30"

    # Verify extracted PDF facts & grounded Q&A on n2
    n2 = next(n for n in notices if "Technician" in n["title"])
    detail = client.get(f"/api/v1/notices/{n2['id']}?language=en", headers=h1).json()["data"]
    assert detail["document_count"] == 1
    assert detail["documents"][0]["extraction_method"] == "pypdf"
    fact_map = {f["key"]: f["value"] for f in detail["facts"]}
    assert "500" in fact_map["application_fee"]
    assert "Aadhaar" in fact_map["required_documents"]

    # Ask grounded question (found)
    qa_fee = client.post(
        f"/api/v1/ai/notices/{n2['id']}/ask",
        json={"question": "फीस कितनी है?", "language": "hi"},
    ).json()["data"]
    assert qa_fee["found_in_notice"] is True
    assert "500" in qa_fee["answer"]

    # Ask grounded question (NOT found — must NOT hallucinate!)
    qa_missing = client.post(
        f"/api/v1/ai/notices/{n2['id']}/ask",
        json={"question": "What is the interview dress code?", "language": "en"},
    ).json()["data"]
    assert qa_missing["found_in_notice"] is False

    # 6. Simulate website failure (HTTP 503) -> MUST NEVER report "no_new_notices"!
    state["status_code"] = 503
    chk_fail = client.post(f"/api/v1/trackers/{tracker1['id']}/check-now", headers=h1).json()["data"]
    assert chk_fail["ok"] is False
    assert chk_fail["check_state"] == "website_unavailable"
    assert chk_fail["tracker"]["status_code"] == "retrying"
    assert chk_fail["tracker"]["status_label_hi"] == "दोबारा कोशिश होगी"

    # Verify next_check_at backoff was recorded in DB
    with get_session_factory()() as db:
        src = db.get(PublicSource, tracker1["source_id"])
        assert src is not None
        assert src.consecutive_failures == 1
        assert src.last_status == "website_unavailable"
        assert src.next_check_at is not None

    # 7. Check recovery after 2nd failure then HTTP 200
    state["status_code"] = 503
    client.post(f"/api/v1/trackers/{tracker1['id']}/check-now", headers=h1)
    state["status_code"] = 200
    chk_rec = client.post(f"/api/v1/trackers/{tracker1['id']}/check-now", headers=h1).json()["data"]
    assert chk_rec["ok"] is True
    assert chk_rec["tracker"]["status_code"] == "active"

    # Check source recovery notification fired
    inbox1_after = client.get("/api/v1/notifications/inbox", headers=h1).json()["data"]
    types = {item["event_type"] for item in inbox1_after["items"]}
    assert "source_unavailable" in types
    assert "source_recovered" in types


def test_run_source_check_directly_returns_explicit_failure(isolated_env: Path) -> None:
    import asyncio

    with get_session_factory()() as db:
        src = PublicSource(
            url="http://127.0.0.1:1/unreachable",
            canonical_url_hash="deadbeef" * 8,
            name="Unreachable Fixture",
            category="government_jobs",
        )
        db.add(src)
        db.commit()
        res = asyncio.run(run_source_check(db, src, allow_private=True, rate_limit_seconds=0))
        assert res.ok is False
        assert res.state == "website_unavailable"
        assert res.state != "no_new_notices"
