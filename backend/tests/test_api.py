import pytest
from fastapi.testclient import TestClient

from app.agent.graph import build_graph
from app.config import Settings
from app.connectors.base import PlatformConnector
from app.extraction.extractor import ContentDNAExtractor
from app.main import create_app
from tests.conftest import FakeAnthropic, dna_payload, make_clip


class Fake(PlatformConnector):
    platform = "tiktok"

    async def search(self, query, timeframe, limit):
        return [make_clip(f"t{i}", shares=i * 10) for i in range(1, 4)]


@pytest.fixture
def client(tmp_path):
    settings = Settings(database_url=f"sqlite+aiosqlite:///{tmp_path}/t.db")
    graph = build_graph(
        extractor=ContentDNAExtractor(FakeAnthropic()),
        connector_factory=lambda p: Fake() if p == "tiktok" else (_ for _ in ()).throw(RuntimeError("down")),
    )
    with TestClient(create_app(settings, graph)) as c:
        yield c


def test_health(client):
    assert client.get("/health").status_code == 200


def test_search(client):
    r = client.post(
        "/api/search",
        json={"query": "fitness", "platforms": ["tiktok", "youtube"], "timeframe": "7d", "top_n": 2},
    )
    assert r.status_code == 200
    body = r.json()
    assert len(body["results"]) == 2
    assert {"clip", "dna", "virality_score"} <= body["results"][0].keys()
    assert body["results"][0]["dna"]["hook"]["type"] == "question"
    assert len(body["errors"]) == 1


def test_search_validation(client):
    assert client.post("/api/search", json={"query": "x", "platforms": ["tiktok"], "timeframe": "1y"}).status_code == 422


def test_library_crud(client):
    clip = make_clip("t9").model_dump(mode="json")
    payload = {"clip": clip, "dna": dna_payload(), "virality_score": 0.8}
    assert client.post("/api/library", json=payload).status_code == 201
    assert client.post("/api/library", json=payload).status_code == 200  # idempotent
    page = client.get("/api/library").json()
    assert page["total"] == 1 and page["page"] == 1
    items = page["items"]
    assert len(items) == 1 and items[0]["clip"]["id"] == "t9" and items[0]["platform"] == "tiktok"
    assert client.delete(f"/api/library/{items[0]['id']}").status_code == 204
    assert client.get("/api/library").json()["items"] == []
    assert client.delete("/api/library/nope").status_code == 404


def test_search_includes_patterns(client):
    body = client.post(
        "/api/search", json={"query": "fitness", "platforms": ["tiktok"], "timeframe": "7d", "top_n": 3}
    ).json()
    assert body["patterns"]
    p = body["patterns"][0]
    assert {"tag", "count", "frequency"} <= p.keys()
    assert p["count"] == 3 and p["frequency"] == 1.0
    assert p["tag"] == p["tag"].lower().strip()


def test_search_patterns_empty_without_results(client):
    body = client.post("/api/search", json={"query": "x", "platforms": ["youtube"], "timeframe": "7d"}).json()
    assert body["results"] == [] and body["patterns"] == []
