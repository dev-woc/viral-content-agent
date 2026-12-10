"""APScheduler wiring. Disabled with SCHEDULER_ENABLED=false."""

import logging
import os

from app.services.reports import run_due_reports

log = logging.getLogger(__name__)
TICK_SECONDS = 60


def scheduler_enabled() -> bool:
    explicit = os.environ.get("SCHEDULER_ENABLED")
    if explicit is None and os.environ.get("VERCEL"):
        return False
    return (explicit if explicit is not None else "true").strip().lower() not in {"0", "false", "no", "off"}


def start_scheduler(db):
    """Start an AsyncIOScheduler that runs due reports every minute. Returns it, or None if disabled."""
    if not scheduler_enabled():
        log.info("scheduler disabled (SCHEDULER_ENABLED=false)")
        return None
    try:
        from apscheduler.schedulers.asyncio import AsyncIOScheduler
    except ImportError:
        log.warning("apscheduler not installed; scheduled reports will not run automatically")
        return None

    async def tick():
        await run_due_reports(db)

    sched = AsyncIOScheduler(timezone="UTC")
    sched.add_job(tick, "interval", seconds=TICK_SECONDS, id="run-due-reports", max_instances=1, coalesce=True)
    sched.start()
    return sched


def stop_scheduler(sched) -> None:
    if sched is not None:
        sched.shutdown(wait=False)
