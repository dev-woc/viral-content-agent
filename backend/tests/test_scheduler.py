import json
from datetime import datetime, timedelta, timezone

from app.db import Database
from app.models.report import ScheduledReport
from app.services import reports as svc
from app.services.scheduler import scheduler_enabled, start_scheduler
from tests.test_reports import PATTERNS_A, make_graph

NOW = datetime(2026, 6, 1, 12, tzinfo=timezone.utc)


def rep(id, enabled=True, next_run_at=None):
    return ScheduledReport(id=id, name=id, keywords='["k"]', accounts="[]", platforms='["tiktok"]',
                           frequency="daily", delivery="{}", enabled=enabled, next_run_at=next_run_at)


def test_select_due():
    reports = [
        rep("past", next_run_at=NOW - timedelta(minutes=1)),
        rep("exact", next_run_at=NOW),
        rep("future", next_run_at=NOW + timedelta(minutes=1)),
        rep("disabled", enabled=False, next_run_at=NOW - timedelta(days=1)),
        rep("never", next_run_at=None),
        rep("naive-past", next_run_at=(NOW - timedelta(hours=1)).replace(tzinfo=None)),
    ]
    assert {r.id for r in svc.select_due(reports, NOW)} == {"past", "exact", "never", "naive-past"}


def test_advance():
    assert svc.advance("daily", NOW) - NOW == timedelta(days=1)
    assert svc.advance("weekly", NOW) - NOW == timedelta(days=7)
    assert svc.advance("monthly", NOW) - NOW == timedelta(days=30)


async def test_run_due_reports_runs_only_due_and_advances(tmp_path):
    db = Database(f"sqlite+aiosqlite:///{tmp_path}/s.db")
    await db.init()
    async with db.session() as s:
        s.add_all([rep("due", next_run_at=NOW - timedelta(hours=1)), rep("later", next_run_at=NOW + timedelta(hours=1)),
                   rep("off", enabled=False, next_run_at=NOW - timedelta(hours=1))])
        await s.commit()
    done = await svc.run_due_reports(db, now=NOW, graph=make_graph(), aggregate=lambda d: PATTERNS_A)
    assert done == ["due"]
    async with db.session() as s:
        due, later, off = [await s.get(ScheduledReport, i) for i in ("due", "later", "off")]
        assert svc.as_utc(due.last_run_at) == NOW
        assert svc.as_utc(due.next_run_at) == NOW + timedelta(days=1)
        assert later.last_run_at is None and off.last_run_at is None
    # Not due again right after
    assert await svc.run_due_reports(db, now=NOW, graph=make_graph(), aggregate=lambda d: []) == []
    await db.close()


async def test_failed_build_records_error_and_still_advances(tmp_path):
    db = Database(f"sqlite+aiosqlite:///{tmp_path}/f.db")
    await db.init()
    async with db.session() as s:
        s.add(rep("x", next_run_at=NOW - timedelta(hours=1)))
        await s.commit()

    def boom(dnas):
        raise RuntimeError("agg failed")

    run = await svc.run_report(db, "x", now=NOW, graph=make_graph(), aggregate=boom)
    assert run.status == "error" and "agg failed" in json.loads(run.payload)["error"]
    async with db.session() as s:
        assert svc.as_utc((await s.get(ScheduledReport, "x")).next_run_at) == NOW + timedelta(days=1)
    await db.close()


def test_scheduler_env_toggle(monkeypatch):
    monkeypatch.setenv("SCHEDULER_ENABLED", "false")
    assert scheduler_enabled() is False
    assert start_scheduler(object()) is None
    monkeypatch.setenv("SCHEDULER_ENABLED", "true")
    assert scheduler_enabled() is True
    monkeypatch.delenv("SCHEDULER_ENABLED")
    assert scheduler_enabled() is True
