import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import NullPool

from app.config import Settings
from app.db import Database, normalize_database_url
from app.main import create_app
from app.services.scheduler import scheduler_enabled, start_scheduler

NEON = "@h/db?sslmode=require&channel_binding=require"


@pytest.mark.parametrize("scheme", ["postgres", "postgresql"])
def test_normalize_postgres(scheme):
    url, args = normalize_database_url(f"{scheme}://u:p{NEON}")
    assert url == "postgresql+asyncpg://u:p@h/db"
    assert args == {"ssl": "require"}


def test_normalize_no_sslmode():
    url, args = normalize_database_url("postgres://u:p%40x@h/db")
    assert url == "postgresql+asyncpg://u:p%40x@h/db"
    assert args == {}


def test_normalize_channel_binding_only():
    url, args = normalize_database_url("postgres://u:p@h/db?channel_binding=require")
    assert url == "postgresql+asyncpg://u:p@h/db"
    assert args == {}


def test_normalize_sqlite_unchanged():
    u = "sqlite+aiosqlite:///./x.db"
    assert normalize_database_url(u) == (u, {})


def test_nullpool_on_postgres_only(tmp_path):
    pytest.importorskip("asyncpg")
    assert isinstance(Database("postgres://u:p@h/db?sslmode=require").engine.pool, NullPool)
    assert not isinstance(Database(f"sqlite+aiosqlite:///{tmp_path}/a.db").engine.pool, NullPool)


def make_client(tmp_path, secret):
    s = Settings(database_url=f"sqlite+aiosqlite:///{tmp_path}/t.db", cron_secret=secret)
    return TestClient(create_app(s, None))


def test_cron_503_without_secret(tmp_path):
    assert make_client(tmp_path, None).get("/api/cron/run-due-reports").status_code == 503


def test_cron_401(tmp_path):
    c = make_client(tmp_path, "s3")
    assert c.get("/api/cron/run-due-reports").status_code == 401
    r = c.get("/api/cron/run-due-reports", headers={"Authorization": "Bearer nope"})
    assert r.status_code == 401


def test_cron_200(tmp_path, monkeypatch):
    calls = []

    async def fake(db, *a, **kw):
        calls.append(db)
        return ["r1"]

    monkeypatch.setattr("app.services.reports.run_due_reports", fake)
    c = make_client(tmp_path, "s3")
    r = c.get("/api/cron/run-due-reports", headers={"Authorization": "Bearer s3"})
    assert r.status_code == 200
    assert r.json() == {"ran": ["r1"]}
    assert len(calls) == 1


def test_scheduler_off_on_vercel(monkeypatch):
    monkeypatch.delenv("SCHEDULER_ENABLED", raising=False)
    monkeypatch.setenv("VERCEL", "1")
    assert scheduler_enabled() is False
    assert start_scheduler(None) is None
    monkeypatch.setenv("SCHEDULER_ENABLED", "true")
    assert scheduler_enabled() is True
    monkeypatch.delenv("VERCEL")
    monkeypatch.delenv("SCHEDULER_ENABLED")
    assert scheduler_enabled() is True


async def test_init_idempotent(tmp_path):
    db = Database(f"sqlite+aiosqlite:///{tmp_path}/i.db")
    await db.init()
    await db.init()
    await db.close()


def test_lazy_init_without_lifespan(tmp_path):
    c = TestClient(create_app(Settings(database_url=f"sqlite+aiosqlite:///{tmp_path}/l.db"), None))
    r = c.get("/api/reports")
    assert r.status_code == 200
