"""Startup DB init retry policy and degraded-mode behaviour."""

import logging

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db import INIT_ATTEMPTS, Database, SavedClip, select
from app.main import create_app


def sqlite_url(tmp_path, name="t.db") -> str:
    return f"sqlite+aiosqlite:///{tmp_path}/{name}"


async def test_init_retries_and_succeeds_on_later_attempt(tmp_path, monkeypatch):
    db = Database(sqlite_url(tmp_path, "retry.db"))
    real_init_once = Database._init_once
    calls = []

    async def flaky(self):
        calls.append(1)
        if len(calls) == 1:
            raise TimeoutError()
        return await real_init_once(self)

    monkeypatch.setattr(Database, "_init_once", flaky)

    await db.init(base_delay=0)

    assert len(calls) == 2
    assert db.ready is True
    # The schema really was created: querying the table would fail if it were missing.
    async with db.session() as session:
        assert (await session.execute(select(SavedClip))).scalars().all() == []
    await db.close()


async def test_init_exhausts_attempts_then_raises(tmp_path, monkeypatch, caplog):
    db = Database(sqlite_url(tmp_path, "fail.db"))
    calls = []

    async def always_timeout(self):
        calls.append(1)
        raise TimeoutError("cold start")

    monkeypatch.setattr(Database, "_init_once", always_timeout)

    with caplog.at_level(logging.ERROR, logger="app.db"):
        with pytest.raises(TimeoutError):
            await db.init(base_delay=0)

    assert len(calls) == INIT_ATTEMPTS == 3
    assert db.ready is False
    assert any(r.levelno == logging.ERROR for r in caplog.records)
    assert "database init failed after 3 attempts" in caplog.text
    assert "TimeoutError" in caplog.text
    # Logs must not leak the connection URL (which can carry credentials).
    assert str(tmp_path) not in caplog.text


async def test_non_connection_errors_are_not_retried(tmp_path, monkeypatch):
    db = Database(sqlite_url(tmp_path, "value.db"))
    calls = []

    async def bad_schema(self):
        calls.append(1)
        raise ValueError("bad schema")

    monkeypatch.setattr(Database, "_init_once", bad_schema)

    with pytest.raises(ValueError):
        await db.init(base_delay=0)

    assert len(calls) == 1
    assert db.ready is False


async def test_retry_delays_are_bounded_and_jittered(tmp_path, monkeypatch):
    db = Database(sqlite_url(tmp_path, "delay.db"))

    async def always_timeout(self):
        raise TimeoutError()

    monkeypatch.setattr(Database, "_init_once", always_timeout)
    slept = []

    async def fake_sleep(delay):
        slept.append(delay)

    monkeypatch.setattr("app.db.asyncio.sleep", fake_sleep)

    with pytest.raises(TimeoutError):
        await db.init(base_delay=1.0)

    assert len(slept) == INIT_ATTEMPTS - 1 == 2
    assert 0.5 <= slept[0] <= 1.0  # min(4.0, 1.0 * 2**0) * uniform(0.5, 1.0)
    assert 1.0 <= slept[1] <= 2.0  # min(4.0, 1.0 * 2**1) * uniform(0.5, 1.0)


async def test_retry_delay_is_capped(tmp_path, monkeypatch):
    db = Database(sqlite_url(tmp_path, "cap.db"))

    async def always_timeout(self):
        raise TimeoutError()

    monkeypatch.setattr(Database, "_init_once", always_timeout)
    slept = []

    async def fake_sleep(delay):
        slept.append(delay)

    monkeypatch.setattr("app.db.asyncio.sleep", fake_sleep)

    with pytest.raises(TimeoutError):
        await db.init(base_delay=10.0)

    assert slept and all(delay <= 4.0 for delay in slept)


def test_lifespan_degrades_then_health_self_heals(tmp_path, monkeypatch, caplog):
    settings = Settings(database_url=sqlite_url(tmp_path, "health.db"))
    app = create_app(settings, None)

    async def down(self, *args, **kwargs):
        raise TimeoutError("db down")

    with monkeypatch.context() as m:
        m.setattr(Database, "init", down)
        m.setattr(Database, "ensure_init", down)

        with caplog.at_level(logging.ERROR, logger="app.main"):
            with TestClient(app) as client:  # startup must not raise
                assert app.state.db.ready is False
                r = client.get("/health")
                assert r.status_code == 503
                assert r.json() == {"status": "degraded", "db": "down"}

        assert "degraded mode" in caplog.text

    # Patches removed: the lazy ensure_init path recovers without a restart.
    with TestClient(app) as client:
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json() == {"status": "ok", "db": "ok"}
        assert app.state.db.ready is True
