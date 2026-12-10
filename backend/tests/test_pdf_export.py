import json

import pytest
from fastapi.testclient import TestClient

from app.api import exports
from app.config import Settings
from app.main import create_app
from app.services.pdf import render_pdf
from tests.conftest import dna_payload, make_clip


@pytest.fixture(autouse=True)
def no_scheduler(monkeypatch):
    monkeypatch.setenv("SCHEDULER_ENABLED", "false")


@pytest.fixture
def client(tmp_path):
    settings = Settings(database_url=f"sqlite+aiosqlite:///{tmp_path}/t.db")
    with TestClient(create_app(settings, object())) as c:
        yield c


def save(client, cid, platform="tiktok", score=0.5, hook="question", tags=(), caption="cap"):
    dna = dna_payload(pattern_tags=list(tags))
    dna["hook"] = {**dna["hook"], "type": hook}
    clip = make_clip(cid, platform=platform)
    clip.caption = caption
    r = client.post(
        "/api/library",
        json={"clip": json.loads(clip.model_dump_json()), "dna": dna, "virality_score": score},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def is_pdf(r):
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF")


@pytest.fixture
def captured(monkeypatch):
    calls = []
    real = exports.render_pdf

    def spy(data, title=None):
        calls.append(data)
        return real(data, title)

    monkeypatch.setattr(exports, "render_pdf", spy)
    return calls


def test_render_pdf_empty_and_long():
    assert render_pdf({}).startswith(b"%PDF")
    assert render_pdf(None).startswith(b"%PDF")
    big = {
        "exec_summary": "word " * 5000,
        "top_clips": [
            {"clip": {"author": "a" * 400, "caption": "€é" * 800, "views": 5},
             "virality_score": 0.5,
             "dna": {"hook": {"type": "q", "text_verbatim": "y" * 6000}, "pattern_tags": ["t" * 500]}},
            {"clip": None, "dna": "garbage"},
        ],
        "patterns": [{"pattern": "z" * 3000, "count": 2}, "plain"],
        "pattern_delta": {"new": [{"tag": "a"}], "rising": [{"tag": "b", "change": 0.4}], "dropped": ["c"]},
        "errors": ["boom"],
    }
    assert render_pdf(big, title="T" * 500).startswith(b"%PDF")


def test_library_pdf_empty_library(client):
    is_pdf(client.get("/api/library/pdf"))


def test_library_pdf_all_and_ids(client, captured):
    a, b = save(client, "a"), save(client, "b")
    is_pdf(client.get("/api/library/pdf"))
    assert len(captured[-1]["top_clips"]) == 2
    is_pdf(client.get(f"/api/library/pdf?ids={a}"))
    assert len(captured[-1]["top_clips"]) == 1
    is_pdf(client.get("/api/library/pdf?ids=nope"))
    assert captured[-1]["top_clips"] == []


def test_library_pdf_filters_applied(client, captured):
    save(client, "t1", platform="tiktok", score=0.9, hook="question", tags=["loop"], caption="Squat form")
    save(client, "t2", platform="tiktok", score=0.2, hook="bold_claim", tags=["loop", "fast"])
    save(client, "y1", platform="youtube", score=0.7, hook="question")

    def ids(qs):
        r = client.get(f"/api/library/pdf?{qs}")
        is_pdf(r)
        return sorted(c["clip"]["id"] for c in captured[-1]["top_clips"])

    assert ids("platform=youtube") == ["y1"]
    assert ids("min_score=0.5") == ["t1", "y1"]
    assert ids("tags=loop") == ["t1", "t2"]
    assert ids("tags=loop,fast") == ["t2"]
    assert ids("dna.hook.type=bold_claim") == ["t2"]
    assert ids("q=squat") == ["t1"]
    assert ids("platform=tiktok&min_score=0.5&dna.hook.type=question") == ["t1"]
    assert ids("platform=reddit") == []


def test_report_pdf_404(client):
    assert client.get("/api/reports/missing/pdf").status_code == 404


def _create_report(client):
    r = client.post(
        "/api/reports",
        json={"name": "Weekly fitness", "niche": "fitness", "keywords": ["gym"], "accounts": [],
              "platforms": ["tiktok"], "frequency": "weekly", "delivery": {"email": []}},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_report_pdf_without_runs(client):
    is_pdf(client.get(f"/api/reports/{_create_report(client)}/pdf"))


def test_report_pdf_uses_latest_ok_run(client, captured):
    from app.models.report import ReportRun

    rid = _create_report(client)
    payload = {
        "exec_summary": "Hello summary",
        "top_clips": [{"rank": 1, "clip": json.loads(make_clip("z").model_dump_json()),
                       "virality_score": 0.8, "dna": dna_payload()}],
        "patterns": [{"pattern": "question hook", "count": 3}],
        "pattern_delta": {"new": [{"pattern": "x"}], "dropped": [], "rising": [], "falling": []},
    }

    async def add():
        async with client.app.state.db.session() as s:
            s.add(ReportRun(report_id=rid, payload=json.dumps(payload)))
            await s.commit()

    client.portal.call(add)
    r = client.get(f"/api/reports/{rid}/pdf")
    is_pdf(r)
    assert captured[-1]["exec_summary"] == "Hello summary"
    assert "report-" in r.headers["content-disposition"]
