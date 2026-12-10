import json
import operator
from typing import Any, Literal, get_args

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.agent.graph import dna_key
from app.db import SavedClip
from app.models.clip import Platform, RawClip
from app.models import content_dna as dna_types
from app.models.content_dna import ContentDNA
from app.services.patterns import aggregate_patterns, normalize_tag

router = APIRouter(prefix="/api")


class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    platforms: list[Platform] = Field(min_length=1)
    timeframe: Literal["24h", "7d", "30d", "90d"] = "7d"
    top_n: int = Field(default=10, ge=1, le=50)


class SearchResult(BaseModel):
    clip: RawClip
    dna: ContentDNA | None
    virality_score: float


class PatternStat(BaseModel):
    tag: str
    pattern: str
    count: int
    frequency: float
    avg_virality: float | None = None


class SearchResponse(BaseModel):
    results: list[SearchResult]
    errors: list[str]
    patterns: list[PatternStat] = []


class SaveRequest(BaseModel):
    clip: RawClip
    dna: ContentDNA
    virality_score: float = Field(default=0.0, ge=0, le=1)
    note: str | None = None


def _graph(request: Request):
    app = request.app
    if app.state.graph is None:
        from app.agent.graph import build_graph

        app.state.graph = build_graph()
    return app.state.graph


@router.post("/search", response_model=SearchResponse)
async def search(body: SearchRequest, request: Request) -> SearchResponse:
    state = await _graph(request).ainvoke(
        {
            "query": body.query,
            "platforms": list(body.platforms),
            "timeframe": body.timeframe,
            "top_n": body.top_n,
            "errors": [],
        }
    )
    dnas = state.get("dnas", {})
    results = [
        SearchResult(clip=clip, dna=dnas.get(dna_key(clip)), virality_score=score)
        for clip, score in state.get("ranked", [])
    ]
    # Patterns cover exactly the clips returned (state["patterns"] is computed in the graph;
    # recompute when the graph is a custom one that does not provide it).
    patterns = state.get("patterns")
    if patterns is None:
        patterns = aggregate_patterns(r.dna for r in results if r.dna)
    return SearchResponse(results=results, errors=state.get("errors", []), patterns=patterns)


@router.post("/library")
async def save_to_library(body: SaveRequest, request: Request, response: Response) -> dict:
    async with request.app.state.db.session() as s:
        existing = (
            await s.execute(
                select(SavedClip).where(
                    SavedClip.platform == body.clip.platform, SavedClip.clip_id == body.clip.id
                )
            )
        ).scalar_one_or_none()
        if existing:
            return existing.to_dict()
        row = SavedClip(
            clip_id=body.clip.id,
            clip=body.clip.model_dump_json(),
            dna=body.dna.model_dump_json(),
            platform=body.clip.platform,
            niche=body.dna.niche,
            score=body.virality_score,
            note=body.note,
        )
        s.add(row)
        await s.commit()
        response.status_code = 201
        return row.to_dict()


# --------------------------------------------------------------------------- library filters

_STR, _FLOAT, _INT, _BOOL, _ENUM = "str", "float", "int", "bool", "enum"

# Filterable ContentDNA fields (dotted path -> (kind, allowed values for enums)).
DNA_FIELDS: dict[str, tuple[str, tuple[str, ...]]] = {
    "platform": (_ENUM, get_args(Platform)),
    "niche": (_STR, ()),
    "virality_score": (_FLOAT, ()),
    "hook.type": (_ENUM, get_args(dna_types.HookType)),
    "hook.delivery": (_ENUM, get_args(dna_types.HookDelivery)),
    "hook.duration_seconds": (_FLOAT, ()),
    "hook.text_verbatim": (_STR, ()),
    "format.type": (_ENUM, get_args(dna_types.FormatType)),
    "format.pacing": (_ENUM, get_args(dna_types.Pacing)),
    "format.cut_frequency": (_ENUM, get_args(dna_types.CutFrequency)),
    "format.caption_style": (_ENUM, get_args(dna_types.CaptionStyle)),
    "format.length_seconds": (_FLOAT, ()),
    "emotion.primary": (_ENUM, get_args(dna_types.EmotionType)),
    "emotion.secondary": (_STR, ()),
    "emotion.intensity": (_INT, ()),
    "structure.act_1_hook": (_STR, ()),
    "structure.act_2_body": (_STR, ()),
    "structure.act_3_close": (_STR, ()),
    "structure.loop_factor": (_BOOL, ()),
    "cta.type": (_ENUM, get_args(dna_types.CtaType)),
    "cta.placement": (_ENUM, get_args(dna_types.CtaPlacement)),
    "cta.text_verbatim": (_STR, ()),
    "replication_notes": (_STR, ()),
}
_OPS = {">=": operator.ge, "<=": operator.le, ">": operator.gt, "<": operator.lt}


def _bad(param: str, msg: str) -> HTTPException:
    return HTTPException(422, detail=[{"loc": ["query", param], "msg": msg, "type": "value_error"}])


def _compile_dna_filter(path: str, raw: str):
    """Validate one ``dna.<path>=<raw>`` filter and return a predicate over a DNA dict."""
    param = f"dna.{path}"
    if path not in DNA_FIELDS:
        raise _bad(param, f"Unknown ContentDNA field '{path}'. Allowed: {', '.join(sorted(DNA_FIELDS))}")
    value = raw.strip()
    if not value:
        raise _bad(param, "Value must not be empty")
    kind, choices = DNA_FIELDS[path]

    def get(dna: dict) -> Any:
        cur: Any = dna
        for part in path.split("."):
            cur = cur.get(part) if isinstance(cur, dict) else None
        return cur

    if kind == _ENUM:  # comma separated = any of
        wanted = {v.strip().lower() for v in value.split(",") if v.strip()}
        bad = sorted(wanted - set(choices))
        if not wanted or bad:
            raise _bad(param, f"Invalid value {bad or [raw]}; expected one of {', '.join(choices)}")
        return lambda d: str(get(d)).lower() in wanted
    if kind == _STR:  # case-insensitive substring
        needle = value.lower()
        return lambda d: needle in str(get(d) or "").lower()
    if kind == _BOOL:
        if value.lower() not in ("true", "false"):
            raise _bad(param, "Expected true or false")
        want = value.lower() == "true"
        return lambda d: get(d) is want
    # numeric: "3", ">=3", "<0.5"
    op, num = operator.eq, value
    for sym in (">=", "<=", ">", "<"):
        if value.startswith(sym):
            op, num = _OPS[sym], value[len(sym):].strip()
            break
    try:
        n = int(num) if kind == _INT else float(num)
    except ValueError:
        raise _bad(param, f"Expected a number (optionally prefixed with >=, <=, >, <), got '{raw}'") from None
    if n != n or n in (float("inf"), float("-inf")):
        raise _bad(param, "Number must be finite")

    def num_pred(d: dict) -> bool:
        v = get(d)
        return isinstance(v, (int, float)) and not isinstance(v, bool) and op(v, n)

    return num_pred


def _text_match(needle: str, item: dict, dna: dict) -> bool:
    clip = item["clip"]
    hay = [clip.get("caption"), clip.get("author"), item.get("note"), item.get("niche"), dna.get("replication_notes")]
    hay += dna.get("pattern_tags") or []
    return any(needle in str(h).lower() for h in hay if h)


class LibraryPage(BaseModel):
    items: list[dict]
    total: int
    page: int
    page_size: int
    patterns: list[PatternStat]


@router.get("/library", response_model=LibraryPage)
async def list_library(
    request: Request,
    q: str | None = Query(None, description="Case-insensitive substring match on caption, author, note, niche, notes and tags"),
    platform: Platform | None = None,
    niche: str | None = Query(None, description="Case-insensitive exact niche"),
    min_score: float | None = Query(None, ge=0, le=1),
    max_score: float | None = Query(None, ge=0, le=1),
    tags: str | None = Query(None, description="Comma-separated pattern tags; clips must carry all"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> dict:
    """List saved clips. Also accepts ``dna.<field>=<value>`` filters (see DNA_FIELDS)."""
    if min_score is not None and max_score is not None and min_score > max_score:
        raise _bad("min_score", "min_score must be <= max_score")
    predicates = []
    for key, raw in request.query_params.multi_items():
        if key.startswith("dna."):
            predicates.append(_compile_dna_filter(key[4:], raw))
    wanted_tags: set[str] = set()
    if tags is not None:
        wanted_tags = {t for t in (normalize_tag(x) for x in tags.split(",")) if t}
        if not wanted_tags:
            raise _bad("tags", "Provide at least one non-empty tag")

    stmt = select(SavedClip).order_by(SavedClip.created_at.desc(), SavedClip.id)
    # Column-backed filters run in SQL; JSON-backed ones (dna.*, tags, q) after loading.
    if platform:
        stmt = stmt.where(SavedClip.platform == platform)
    if niche:
        stmt = stmt.where(func.lower(SavedClip.niche) == niche.strip().lower())
    if min_score is not None:
        stmt = stmt.where(SavedClip.score >= min_score)
    if max_score is not None:
        stmt = stmt.where(SavedClip.score <= max_score)
    needle = q.strip().lower() if q and q.strip() else None
    async with request.app.state.db.session() as s:
        rows = (await s.execute(stmt)).scalars().all()

    matched: list[tuple[dict, dict]] = []
    for r in rows:
        dna = json.loads(r.dna)
        if wanted_tags:
            have = {t for t in (normalize_tag(x) for x in dna.get("pattern_tags") or []) if t}
            if not wanted_tags <= have:
                continue
        if not all(p(dna) for p in predicates):
            continue
        item = r.to_dict()
        if needle and not _text_match(needle, item, dna):
            continue
        matched.append((item, dna))
    start = (page - 1) * page_size
    return {
        "items": [d for d, _ in matched[start : start + page_size]],
        "total": len(matched),
        "page": page,
        "page_size": page_size,
        "patterns": aggregate_patterns(dna for _, dna in matched),
    }


@router.get("/library/fields")
async def library_fields(request: Request) -> dict:
    """Filterable ContentDNA fields with value facets (counts over the saved library)."""
    async with request.app.state.db.session() as s:
        dnas = [json.loads(d) for d in (await s.execute(select(SavedClip.dna))).scalars()]
    fields = []
    for path, (kind, choices) in DNA_FIELDS.items():
        counts: dict[str, int] = {}
        if kind in (_ENUM, _BOOL) or path == "niche":
            for d in dnas:
                v: Any = d
                for part in path.split("."):
                    v = v.get(part) if isinstance(v, dict) else None
                if v is not None:
                    key = str(v).lower() if isinstance(v, bool) else str(v)
                    counts[key] = counts.get(key, 0) + 1
        values = [{"value": k, "count": n} for k, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]
        fields.append({"name": path, "kind": kind, "choices": list(choices), "facets": values})
    return {"fields": fields}


@router.delete("/library/{item_id}", status_code=204)
async def delete_from_library(item_id: str, request: Request) -> Response:
    async with request.app.state.db.session() as s:
        row = await s.get(SavedClip, item_id)
        if row is None:
            raise HTTPException(404, "Not found")
        await s.delete(row)
        await s.commit()
    return Response(status_code=204)
