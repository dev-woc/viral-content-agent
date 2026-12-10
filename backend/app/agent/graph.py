import asyncio
import operator
from typing import Annotated, Any, Callable, TypedDict

from langgraph.graph import END, START, StateGraph

from app.connectors.base import PlatformConnector, get_connector
from app.extraction.extractor import ContentDNAExtractor
from app.models.clip import RawClip
from app.models.content_dna import ContentDNA
from app.scoring.virality import rank as rank_clips
from app.services.patterns import aggregate_patterns

EXTRACT_CONCURRENCY = 4


class SearchState(TypedDict, total=False):
    query: str
    platforms: list[str]
    timeframe: str
    top_n: int
    clips: list[RawClip]
    ranked: list[tuple[RawClip, float]]
    dnas: dict[str, ContentDNA]  # keyed by "{platform}:{clip_id}"
    patterns: list[dict]  # cross-clip pattern_tags aggregation over the extracted DNAs
    errors: Annotated[list[str], operator.add]


def dna_key(clip: RawClip) -> str:
    return f"{clip.platform}:{clip.id}"


def build_graph(
    extractor: Any | None = None,
    connector_factory: Callable[[str], PlatformConnector] = get_connector,
    concurrency: int = EXTRACT_CONCURRENCY,
):
    """Build the compiled search graph: START -> fetch -> rank -> extract -> patterns -> END."""

    async def fetch(state: SearchState) -> dict:
        top_n = state.get("top_n", 10)
        limit = min(max(top_n * 5, 25), 50)

        async def one(platform: str) -> list[RawClip]:
            return await connector_factory(platform).search(state["query"], state["timeframe"], limit)

        platforms = state["platforms"]
        results = await asyncio.gather(*(one(p) for p in platforms), return_exceptions=True)
        clips: list[RawClip] = []
        errors: list[str] = []
        for platform, res in zip(platforms, results):
            if isinstance(res, BaseException):
                errors.append(f"{platform}: {type(res).__name__}: {res}")
            else:
                clips.extend(res)
        return {"clips": clips, "errors": errors}

    async def rank(state: SearchState) -> dict:
        seen: set[str] = set()
        usable: list[RawClip] = []
        for c in state.get("clips", []):
            if c.views <= 0 or dna_key(c) in seen:
                continue
            seen.add(dna_key(c))
            usable.append(c)
        return {"ranked": rank_clips(usable, state.get("top_n", 10))}

    async def extract(state: SearchState) -> dict:
        ex = extractor or ContentDNAExtractor()
        sem = asyncio.Semaphore(concurrency)

        async def one(clip: RawClip, score: float):
            async with sem:
                return await ex.extract(clip, score, state["query"])

        ranked = state.get("ranked", [])
        results = await asyncio.gather(*(one(c, s) for c, s in ranked), return_exceptions=True)
        dnas: dict[str, ContentDNA] = {}
        errors: list[str] = []
        for (clip, _), res in zip(ranked, results):
            if isinstance(res, BaseException):
                errors.append(f"extract {dna_key(clip)}: {type(res).__name__}: {res}")
            else:
                dnas[dna_key(clip)] = res
        return {"dnas": dnas, "errors": errors}

    async def patterns(state: SearchState) -> dict:
        return {"patterns": aggregate_patterns(state.get("dnas", {}).values())}

    g = StateGraph(SearchState)
    g.add_node("fetch", fetch)
    g.add_node("rank", rank)
    g.add_node("extract", extract)
    g.add_edge(START, "fetch")
    g.add_edge("fetch", "rank")
    g.add_edge("rank", "extract")
    g.add_node("patterns", patterns)
    g.add_edge("extract", "patterns")
    g.add_edge("patterns", END)
    return g.compile()
