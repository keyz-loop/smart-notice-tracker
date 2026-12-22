from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient


def _register(client: TestClient) -> dict:
    r = client.post("/api/v1/installations/register", json={"language": "hi"})
    assert r.status_code == 200
    return r.json()["data"]


def test_health_and_catalog_only_verified(client: TestClient) -> None:
    assert client.get("/health").status_code == 200
    assert client.get("/ready").json()["database"] == "connected"
    st = client.get("/api/v1/status").json()["data"]
    assert st["verified_sources"] >= 10

    cats = client.get("/api/v1/sources/categories").json()["data"]
    assert len(cats) == 14

    catalog = client.get("/api/v1/sources/catalog").json()["data"]
    assert all(s["is_catalog_verified"] is True for s in catalog)
    # Unverified UPSC source must NOT appear in public catalog by default
    assert not any("upsc.gov.in" in s["url"] for s in catalog)

    # Search Bihar
    bihar = client.get("/api/v1/sources/catalog?state=Bihar").json()["data"]
    assert any("bpsc.bihar.gov.in" in s["url"] for s in bihar)


def test_tracker_lifecycle_pause_resume_share_delete_undo(client: TestClient) -> None:
    inst = _register(client)
    hdr = {"X-Install-Token": inst["install_token"]}
    src = client.get("/api/v1/sources/catalog?category=railway_recruitment").json()["data"][0]

    # Create without baseline fetch so test stays offline and fast
    t = client.post(
        "/api/v1/trackers?run_baseline=false",
        headers=hdr,
        json={"source_id": src["id"], "name": "My Rail Watch", "keywords": ["NTPC"]},
    )
    assert t.status_code == 201
    tid = t.json()["data"]["id"]
    share_code = t.json()["data"]["share_code"]

    # Rename & edit
    upd = client.patch(f"/api/v1/trackers/{tid}", headers=hdr, json={"name": "Rail Renamed", "check_interval_minutes": 180})
    assert upd.json()["data"]["name"] == "Rail Renamed"
    assert upd.json()["data"]["check_interval_minutes"] == 180

    # Pause & resume
    p = client.post(f"/api/v1/trackers/{tid}/pause", headers=hdr).json()["data"]
    assert p["is_paused"] is True
    assert p["status_label_hi"] == "रुका हुआ"

    res = client.post(f"/api/v1/trackers/{tid}/resume", headers=hdr).json()["data"]
    assert res["is_paused"] is False

    # Share link & QR (must NOT leak private installation ID)
    sh = client.get(f"/api/v1/trackers/{tid}/share", headers=hdr).json()["data"]
    assert sh["qr_png_base64"].startswith("data:image/png;base64,")
    pub = client.get(f"/api/v1/trackers/shared/{share_code}").json()["data"]
    assert pub["source_url"] == src["url"]
    assert "installation_id" not in pub

    # Soft delete & undo
    d = client.delete(f"/api/v1/trackers/{tid}", headers=hdr).json()["data"]
    assert d["can_undo"] is True
    assert len(client.get("/api/v1/trackers", headers=hdr).json()["data"]) == 0
    client.post(f"/api/v1/trackers/{tid}/restore", headers=hdr)
    assert len(client.get("/api/v1/trackers", headers=hdr).json()["data"]) == 1


def test_preferences_recovery_backup_reminders_and_deletion(client: TestClient) -> None:
    inst = _register(client)
    hdr = {"X-Install-Token": inst["install_token"]}

    # Preferences update
    pref = client.patch(
        "/api/v1/installations/preferences",
        headers=hdr,
        json={
            "language": "bho",
            "onboarding_completed": True,
            "guided_mode": True,
            "state": "Bihar",
            "preferred_categories": ["railway_recruitment"],
        },
    ).json()["data"]
    assert pref["language"] == "bho"
    assert pref["guided_mode"] is True

    # Reminders & ICS export
    due = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    rem = client.post(
        "/api/v1/reminders",
        headers=hdr,
        json={"title": "RRB Form Last Date", "event_date": due, "offset_days": [7, 3, 1, 0]},
    ).json()["data"]
    ics = client.get(f"/api/v1/reminders/{rem['id']}/ics", headers=hdr)
    assert ics.status_code == 200
    assert "BEGIN:VCALENDAR" in ics.text

    # Voice parse API
    vp = client.post(
        "/api/v1/ai/voice/parse",
        json={"text": "मुझे बिहार में रेलवे की नई भर्ती की जानकारी चाहिए।", "language": "hi"},
    ).json()["data"]
    assert vp["category"] == "railway_recruitment"
    assert len(vp["suggested_sources"]) >= 1

    # Recovery code & token rotation
    rc = client.post("/api/v1/installations/recovery-code", headers=hdr).json()["data"]["recovery_code"]
    rec = client.post("/api/v1/installations/recover", json={"recovery_code": rc}).json()["data"]
    new_hdr = {"X-Install-Token": rec["install_token"]}
    assert rec["installation_id"] == inst["installation_id"]
    # Old token invalidated after recovery
    assert client.get("/api/v1/installations/preferences", headers=hdr).status_code == 401
    assert client.get("/api/v1/installations/preferences", headers=new_hdr).status_code == 200

    # Backup export
    bk = client.get("/api/v1/installations/backup", headers=new_hdr).json()["data"]
    assert len(bk["reminders"]) == 1

    # Feedback report
    fb = client.post(
        "/api/v1/feedback",
        headers=new_hdr,
        json={"report_type": "incorrect_summary", "subject": "Wrong date", "message": "Please verify page 2."},
    )
    assert fb.status_code == 201

    # Delete all installation data
    assert client.delete("/api/v1/installations/me", headers=new_hdr).status_code == 200
    assert client.get("/api/v1/installations/preferences", headers=new_hdr).status_code == 401


def test_admin_auth_and_operations(client: TestClient) -> None:
    assert client.get("/api/v1/admin/overview").status_code == 403
    assert client.get("/api/v1/admin/overview", headers={"X-Admin-Key": "wrong"}).status_code == 403

    ahdr = {"X-Admin-Key": "test-admin-secret-key"}
    ov = client.get("/api/v1/admin/overview", headers=ahdr)
    assert ov.status_code == 200
    assert ov.json()["data"]["verified_catalog_sources"] >= 10

    ann = client.post(
        "/api/v1/admin/announcements",
        headers=ahdr,
        json={"title": "Pilot Active", "body": "Public notice pilot is online.", "severity": "info"},
    )
    assert ann.status_code == 201

    status_data = client.get("/api/v1/status").json()["data"]
    assert any(a["title"] == "Pilot Active" for a in status_data["announcements"])

    audit = client.get("/api/v1/admin/audit", headers=ahdr).json()["data"]
    assert len(audit) >= 1
