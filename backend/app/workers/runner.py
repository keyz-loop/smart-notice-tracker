"""Background monitoring worker & scheduler.

Supports:
  - Redis queue worker mode (`WORKER_MODE=redis_worker`)
  - Standalone async scheduler loop (`WORKER_MODE=local_scheduler`)
  - Single-pass execution (`python -m app.workers.runner --once`)
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import socket

from app.config import get_settings
from app.database.base import utc_now
from app.database.session import get_session_factory, init_db
from app.models.core_models import PublicSource
from app.models.monitoring_models import MonitoringJob
from app.monitoring.engine import enqueue_or_run_due_sources, run_source_check
from app.notifications.service import dispatch_due_deadline_reminders

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("snt.worker")

QUEUE_KEY = "snt:monitoring:jobs"


def enqueue_redis_job(source_id: str, trigger_type: str = "manual") -> bool:
    """Push a monitoring job onto Redis if available."""
    settings = get_settings()
    try:
        import redis

        r = redis.from_url(settings.redis_url, socket_connect_timeout=2)
        r.rpush(QUEUE_KEY, json.dumps({"source_id": source_id, "trigger_type": trigger_type}))
        return True
    except Exception as exc:
        logger.debug("Redis unavailable (%s); job will run locally.", exc)
        return False


async def _run_scheduler_cycle() -> None:
    factory = get_session_factory()
    with factory() as db:
        results = await enqueue_or_run_due_sources(db, limit=25)
        reminders_sent = await dispatch_due_deadline_reminders(db)
        logger.info(
            "Scheduler cycle finished: checked=%d reminders_sent=%d",
            len(results),
            reminders_sent,
        )


async def _run_redis_worker_loop() -> None:
    import redis

    settings = get_settings()
    worker_id = f"{socket.gethostname()}-worker"
    r = redis.from_url(settings.redis_url, decode_responses=True)
    logger.info("Starting Redis monitoring worker (%s) on queue %s", worker_id, QUEUE_KEY)
    factory = get_session_factory()

    while True:
        item = r.blpop(QUEUE_KEY, timeout=5)
        if not item:
            await asyncio.sleep(1)
            continue
        _key, raw = item
        try:
            payload = json.loads(raw)
            source_id = payload["source_id"]
            trigger_type = payload.get("trigger_type", "scheduled")
        except Exception:
            logger.warning("Skipping malformed queue message: %s", raw)
            continue

        with factory() as db:
            src = db.get(PublicSource, source_id)
            if not src or not src.is_enabled:
                continue
            job = MonitoringJob(
                source_id=src.id,
                trigger_type=trigger_type,
                status="running",
                scheduled_for=utc_now(),
                started_at=utc_now(),
                attempt_count=1,
                worker_id=worker_id,
            )
            db.add(job)
            db.commit()
            res = await run_source_check(db, src, trigger_type=trigger_type, job=job)
            job.status = "completed" if res.ok else "failed"
            job.result_state = res.state
            job.error_message = res.error_message
            job.finished_at = utc_now()
            db.commit()
            logger.info("Processed job for %s -> %s", src.name, res.state)


async def main_async(mode: str, once: bool, interval_seconds: int) -> None:
    init_db()
    if once:
        await _run_scheduler_cycle()
        return

    if mode == "redis_worker":
        await _run_redis_worker_loop()
        return

    logger.info("Starting scheduler loop (interval=%ds)", interval_seconds)
    while True:
        try:
            await _run_scheduler_cycle()
        except Exception as exc:
            logger.exception("Scheduler cycle error: %s", exc)
        await asyncio.sleep(interval_seconds)


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description="Smart Notice Tracker Monitoring Worker")
    parser.add_argument("--mode", default=settings.worker_mode, choices=["local_scheduler", "redis_worker", "scheduler"])
    parser.add_argument("--once", action="store_true", help="Run a single monitoring cycle and exit.")
    parser.add_argument("--interval", type=int, default=60, help="Scheduler polling interval in seconds.")
    args = parser.parse_args()
    asyncio.run(main_async(args.mode, args.once, args.interval))


if __name__ == "__main__":
    main()
