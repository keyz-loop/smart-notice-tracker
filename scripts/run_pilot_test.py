"""Real public-website pilot verification script.

Fetches a small set of verified public sources through the real Smart Notice Tracker
monitoring engine, establishes a baseline snapshot, saves extracted items, and prints
an honest summary report (never fabricating results).
"""

from __future__ import annotations

import asyncio
import json
import sys
import tempfile
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.core.security import canonicalize_url, url_hash  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.session import configure_database, get_session_factory  # noqa: E402
from app.models.core_models import PublicSource  # noqa: E402
from app.monitoring.engine import run_source_check  # noqa: E402

PILOT_SOURCES = [
    {
        "url": "https://rbi.org.in/notifications_rss.xml",
        "feed_url": "https://rbi.org.in/notifications_rss.xml",
        "source_type": "rss",
        "name": "RBI Notifications RSS",
        "category": "banking_recruitment",
    },
    {
        "url": "https://bpsc.bihar.gov.in/",
        "source_type": "html",
        "name": "BPSC Bihar",
        "category": "state_government_recruitment",
    },
    {
        "url": "https://nta.ac.in/",
        "source_type": "html",
        "name": "NTA Official",
        "category": "examination_schedules",
    },
    {
        "url": "https://www.isro.gov.in/Careers.html",
        "source_type": "html",
        "name": "ISRO Careers",
        "category": "government_jobs",
    },
]


async def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        db_url = f"sqlite+pysqlite:///{tmp}/pilot.db"
        engine = configure_database(db_url)
        import app.models  # noqa: F401

        Base.metadata.create_all(bind=engine)
        get_settings.cache_clear()
        factory = get_session_factory()

        results = []
        with factory() as db:
            for item in PILOT_SOURCES:
                canon = canonicalize_url(item["url"])
                src = PublicSource(
                    url=canon,
                    canonical_url_hash=url_hash(canon),
                    name=item["name"],
                    category=item["category"],
                    source_type=item["source_type"],
                    feed_url=item.get("feed_url"),
                    is_catalog_verified=True,
                    is_catalog_listed=True,
                )
                db.add(src)
                db.commit()
                res = await run_source_check(
                    db,
                    src,
                    trigger_type="baseline",
                    allow_private=False,
                    rate_limit_seconds=0.5,
                    generate_summaries=False,
                )
                results.append(
                    {
                        "name": item["name"],
                        "url": canon,
                        "ok": res.ok,
                        "state": res.state,
                        "page_title": src.detected_page_title,
                        "notices_extracted": res.notices_extracted,
                        "documents_processed": res.documents_processed,
                        "error": res.error_message,
                    }
                )
        engine.dispose()
        print(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
