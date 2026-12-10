import json

import pytest
from fastapi.testclient import TestClient

from app.agent.graph import build_graph
from app.config import Settings
from app.connectors.base import PlatformConnector
from app.db import Database
from app.extraction.extractor import ContentDNAExtractor
from app.main import create_app
from app.models.report import ReportRun, ScheduledReport
from app.services import reports as svc
from tests.conftest import FakeAnthropic, make_clip


class FakeConnector(PlatformConnector):
    def __init__(self, platform):
        self.platform = platform

    async def search(self, query, timeframe, limit):
        return [make_clip(f"{self.platform}-{query}-{i}", platform=self.platform, views=1000 * i, shares=i * 10)
                for i in range(1, 4)]


def make_graph():
    return build_graph(extractor=ContentDNAExtractor(FakeAnthropic()), connector_factory=FakeConnector)


def report_dict(**kw):
    d = dict(id="r1", name="Weekly fitness", niche="fitness", keywords=["gym"], accounts=[],
             platforms=["tiktok", "youtube"], frequency="weekly", delivery={"email": []})
    d.update(kw)
    return d


PATTERNS_A = [{"pattern": "question hook", "count": 3}, {"pattern": "fast pacing", "count": 2}]
PATTERNS_B = [{"pattern": "question hook", "count": 5}, {"pattern": "loop ending", "count": 1}]


@pytest.fixture(autouse=True)
def no_scheduler(monkeypatch):
    monkeypatch.setenv("SCHEDULER_ENABLED", "false")


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(svc, "_default_aggregate", lambda dnas: PATTERNS_A)
    settings = Settings(database_url=f"sqlite+aiosqlite:///{tmp_path}/t.db")
    with TestClient(create_app(settings, make_graph())) as c:
        yield c


VALID = {"name": "R", "keywords": ["gym"], "platforms": ["tiktok"], "frequency": "daily",
         "delivery": {"email": ["a@b.com"]}}


def test_crud(client):
    r = client.post("/api/reports", json=VALID)
    assert r.status_code == 201
    rep = r.json()
    assert rep["enabled"] is True and rep["next_run_at"] and rep["last_run_at"] is None
    assert [x["id"] for x in client.get("/api/reports").json()] == [rep["id"]]
    assert client.get(f"/api/reports/{rep['id']}").json()["name"] == "R"

    r = client.patch(f"/api/reports/{rep['id']}", json={"enabled": False, "accounts": ["@bob"]})
    assert r.status_code == 200 and r.json()["enabled"] is False and r.json()["accounts"] == ["@bob"]

    assert client.delete(f"/api/reports/{rep['id']}").status_code == 204
    assert client.get(f"/api/reports/{rep['id']}").status_code == 404
    assert client.delete("/api/reports/nope").status_code == 404
    assert client.patch("/api/reports/nope", json={}).status_code == 404


@pytest.mark.parametrize("override", [
    {"keywords": [], "accounts": []},
    {"keywords": ["  "]},
    {"platforms": []},
    {"platforms": ["myspace"]},
    {"frequency": "hourly"},
    {"delivery": {"email": ["not-an-email"]}},
    {"name": ""},
])
def test_create_validation(client, override):
    assert client.post("/api/reports", json={**VALID, **override}).status_code == 422


def test_account_only_is_valid(client):
    body = {**VALID, "keywords": [], "accounts": ["@bob"]}
    assert client.post("/api/reports", json=body).status_code == 201


def test_patch_cannot_empty_targets(client):
    rid = client.post("/api/reports", json=VALID).json()["id"]
    assert client.patch(f"/api/reports/{rid}", json={"keywords": []}).status_code == 422
    assert client.patch(f"/api/reports/{rid}", json={"delivery": {"email": ["bad"]}}).status_code == 422


async def test_build_payload_mocked(monkeypatch):
    payload = await svc.build_report_payload(
        report_dict(), None, graph=make_graph(), aggregate=lambda dnas: PATTERNS_A
    )
    assert len(payload["top_clips"]) == 6  # 3 per platform
    scores = [t["virality_score"] for t in payload["top_clips"]]
    assert scores == sorted(scores, reverse=True)
    assert [t["rank"] for t in payload["top_clips"]] == list(range(1, 7))
    assert payload["top_clips"][0]["dna"]["hook"]["type"]
    assert payload["patterns"] == PATTERNS_A
    assert "Weekly" in payload["exec_summary"] and "analysed the top 6 clips" in payload["exec_summary"]
    assert payload["errors"] == []


async def test_first_run_delta_is_empty():
    payload = await svc.build_report_payload(report_dict(), None, graph=make_graph(), aggregate=lambda d: PATTERNS_A)
    assert payload["pattern_delta"] == {"new": [], "dropped": [], "rising": [], "falling": []}


async def test_later_run_delta():
    payload = await svc.build_report_payload(report_dict(), PATTERNS_A, graph=make_graph(), aggregate=lambda d: PATTERNS_B)
    d = payload["pattern_delta"]
    assert [p["pattern"] for p in d["new"]] == ["loop ending"]
    assert [p["pattern"] for p in d["dropped"]] == ["fast pacing"]
    assert [p["pattern"] for p in d["rising"]] == ["question hook"] and d["rising"][0]["change"] == 2
    assert d["falling"] == []


async def test_connector_error_is_reported():
    def factory(p):
        if p == "youtube":
            raise RuntimeError("down")
        return FakeConnector(p)

    g = build_graph(extractor=ContentDNAExtractor(FakeAnthropic()), connector_factory=factory)
    payload = await svc.build_report_payload(report_dict(), None, graph=g, aggregate=lambda d: [])
    assert len(payload["errors"]) == 1 and len(payload["top_clips"]) == 3


async def test_run_report_persists_and_uses_previous_patterns(tmp_path):
    db = Database(f"sqlite+aiosqlite:///{tmp_path}/r.db")
    await db.init()
    async with db.session() as s:
        s.add(ScheduledReport(id="r1", name="n", keywords='["gym"]', accounts="[]", platforms='["tiktok"]',
                              frequency="daily", delivery="{}"))
        await s.commit()
    seq = iter([PATTERNS_A, PATTERNS_B])
    from datetime import datetime, timedelta, timezone
    t0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
    kw = dict(graph=make_graph(), aggregate=lambda d: next(seq))
    run1 = await svc.run_report(db, "r1", now=t0, **kw)
    run2 = await svc.run_report(db, "r1", now=t0 + timedelta(days=1), **kw)
    assert run1.delivery_status == "skipped"  # no recipients
    p1, p2 = json.loads(run1.payload), json.loads(run2.payload)
    assert p1["pattern_delta"]["new"] == []
    assert [p["pattern"] for p in p2["pattern_delta"]["new"]] == ["loop ending"]
    async with db.session() as s:
        rep = await s.get(ScheduledReport, "r1")
        assert rep.last_run_at is not None
        assert svc.as_utc(rep.next_run_at) == t0 + timedelta(days=2)
    await db.close()


def test_run_endpoint_and_runs_listing(client):
    rid = client.post("/api/reports", json={**VALID, "delivery": {"email": []}}).json()["id"]
    r = client.post(f"/api/reports/{rid}/run")
    assert r.status_code == 201
    run = r.json()
    assert run["status"] == "ok" and run["payload"]["patterns"] == PATTERNS_A
    runs = client.get(f"/api/reports/{rid}/runs").json()
    assert [x["id"] for x in runs] == [run["id"]] and runs[0]["payload"] is None
    assert client.get(f"/api/reports/{rid}/runs/{run['id']}").json()["payload"]["exec_summary"]
    assert client.get(f"/api/reports/{rid}/runs/nope").status_code == 404
    assert client.get(f"/api/reports/{rid}").json()["last_run_at"] is not None
    assert client.post("/api/reports/nope/run").status_code == 404
