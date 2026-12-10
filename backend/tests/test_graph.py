from app.agent.graph import build_graph
from app.connectors.base import PlatformConnector
from app.extraction.extractor import ContentDNAExtractor
from tests.conftest import FakeAnthropic, make_clip


class FakeConnector(PlatformConnector):
    def __init__(self, platform, clips=None, fail=False):
        self.platform, self.clips, self.fail = platform, clips or [], fail

    async def search(self, query, timeframe, limit):
        if self.fail:
            raise RuntimeError("boom")
        return self.clips


def _graph(connectors, llm=None):
    return build_graph(
        extractor=ContentDNAExtractor(llm or FakeAnthropic()),
        connector_factory=lambda p: connectors[p],
    )


def _state(platforms, top_n=3):
    return {"query": "fitness", "platforms": platforms, "timeframe": "7d", "top_n": top_n, "errors": []}


def test_node_order():
    g = _graph({}).get_graph()
    names = {n for n in g.nodes}
    assert {"fetch", "rank", "extract", "patterns"} <= names
    edges = {(e.source, e.target) for e in g.edges}
    assert {("__start__", "fetch"), ("fetch", "rank"), ("rank", "extract"), ("extract", "patterns"), ("patterns", "__end__")} <= edges


async def test_end_to_end_top_n_sorted():
    tt = [make_clip(f"t{i}", "tiktok", shares=i * 20) for i in range(1, 6)]
    yt = [make_clip(f"y{i}", "youtube", shares=None, likes=i * 50) for i in range(1, 4)]
    g = _graph({"tiktok": FakeConnector("tiktok", tt), "youtube": FakeConnector("youtube", yt)})
    out = await g.ainvoke(_state(["tiktok", "youtube"], top_n=3))
    assert len(out["ranked"]) == 3
    scores = [s for _, s in out["ranked"]]
    assert scores == sorted(scores, reverse=True)
    assert len(out["dnas"]) == 3
    assert out["errors"] == []


async def test_one_connector_fails():
    tt = [make_clip("t1", "tiktok")]
    g = _graph({"tiktok": FakeConnector("tiktok", tt), "youtube": FakeConnector("youtube", fail=True)})
    out = await g.ainvoke(_state(["tiktok", "youtube"]))
    assert [c.id for c, _ in out["ranked"]] == ["t1"]
    assert len(out["errors"]) == 1 and out["errors"][0].startswith("youtube")


async def test_extraction_failure_not_fatal():
    clips = [make_clip("a", shares=10), make_clip("b", shares=90)]
    llm = FakeAnthropic([RuntimeError("llm down")])  # first call fails, rest default valid
    g = _graph({"tiktok": FakeConnector("tiktok", clips)}, llm)
    out = await g.ainvoke(_state(["tiktok"], top_n=2))
    assert len(out["ranked"]) == 2 and len(out["dnas"]) == 1
    assert any(e.startswith("extract") for e in out["errors"])


async def test_graph_outputs_patterns():
    clips = [make_clip("a", shares=10), make_clip("b", shares=90)]
    g = _graph({"tiktok": FakeConnector("tiktok", clips)})
    out = await g.ainvoke(_state(["tiktok"], top_n=2))
    assert out["patterns"], "patterns missing from graph output"
    top = out["patterns"][0]
    assert top["count"] == 2 and top["frequency"] == 1.0


async def test_graph_patterns_empty_when_no_dnas():
    g = _graph({"tiktok": FakeConnector("tiktok", fail=True)})
    out = await g.ainvoke(_state(["tiktok"]))
    assert out["patterns"] == []
