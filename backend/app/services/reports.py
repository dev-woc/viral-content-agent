"""Report generation: fetch -> rank -> ContentDNA -> patterns -> deterministic summary -> delta."""

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from sqlalchemy import select

from app.agent.graph import build_graph, dna_key
from app.connectors.base import PlatformConnector, get_connector
from app.models.report import ReportRun, ScheduledReport, as_utc

log = logging.getLogger(__name__)

TOP_N = 10
FREQUENCY_DELTA = {
    "daily": timedelta(days=1),
    "weekly": timedelta(days=7),
    "monthly": timedelta(days=30),
}
FREQUENCY_TIMEFRAME = {"daily": "24h", "weekly": "7d", "monthly": "30d"}


def advance(frequency: str, base: datetime) -> datetime:
    return base + FREQUENCY_DELTA[frequency]


def _default_aggregate(dnas: list) -> list:
    """Agent 3's ``aggregate_patterns`` when available, else no patterns."""
    try:
        from app.services.patterns import aggregate_patterns
    except ImportError:
        log.warning("app.services.patterns.aggregate_patterns not available; patterns empty")
        return []
    return aggregate_patterns(dnas)


def _jsonable(obj: Any) -> Any:
    if hasattr(obj, "model_dump"):
        return obj.model_dump(mode="json")
    if isinstance(obj, dict):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [_jsonable(v) for v in obj]
    if isinstance(obj, datetime):
        return obj.isoformat()
    return obj


def _normalize_patterns(raw: Any) -> list[dict]:
    raw = _jsonable(raw)
    if isinstance(raw, dict):
        raw = raw.get("patterns", [raw])
    return [p if isinstance(p, dict) else {"pattern": str(p)} for p in (raw or [])]


def pattern_key(p: dict) -> str:
    for k in ("key", "pattern", "name", "tag", "label", "id"):
        if p.get(k) is not None:
            return str(p[k])
    return json.dumps(p, sort_keys=True)


def _pattern_weight(p: dict) -> float | None:
    for k in ("share", "frequency", "count", "score", "prevalence"):
        if isinstance(p.get(k), (int, float)) and not isinstance(p.get(k), bool):
            return float(p[k])
    return None


def compute_pattern_delta(current: list[dict], previous: list[dict] | None) -> dict[str, list]:
    """Diff pattern lists by key. With no previous run every list is empty."""
    if previous is None:
        return {"new": [], "dropped": [], "rising": [], "falling": []}
    cur = {pattern_key(p): p for p in current}
    prev = {pattern_key(p): p for p in previous}
    rising, falling = [], []
    for k in cur.keys() & prev.keys():
        a, b = _pattern_weight(cur[k]), _pattern_weight(prev[k])
        if a is None or b is None or a == b:
            continue
        entry = {**cur[k], "previous": b, "change": round(a - b, 4)}
        (rising if a > b else falling).append(entry)
    key = lambda p: pattern_key(p)  # noqa: E731
    return {
        "new": sorted((cur[k] for k in cur.keys() - prev.keys()), key=key),
        "dropped": sorted((prev[k] for k in prev.keys() - cur.keys()), key=key),
        "rising": sorted(rising, key=key),
        "falling": sorted(falling, key=key),
    }


def build_exec_summary(report: dict, top: list[dict], patterns: list[dict], delta: dict, errors: list[str]) -> str:
    """Deterministic template text (no LLM)."""
    terms = report["keywords"] + [f"@{a.lstrip('@')}" for a in report["accounts"]]
    label = report.get("niche") or report["name"]
    if not top:
        text = f"No clips found for {label} ({', '.join(terms)}) on {', '.join(report['platforms'])} this period."
    else:
        best = top[0]
        c = best["clip"]
        text = (
            f"{report['frequency'].capitalize()} report for {label}: analysed the top {len(top)} clips across "
            f"{', '.join(report['platforms'])} for {', '.join(terms)}. "
            f"Top clip: {c['author']} on {c['platform']} with {c['views']:,} views "
            f"(score {best['virality_score']:.2f})."
        )
        dna = best.get("dna")
        if dna:
            text += f" It opens with a {dna['hook']['type'].replace('_', ' ')} hook in a {dna['format']['type'].replace('_', ' ')} format."
    if patterns:
        text += f" {len(patterns)} recurring pattern(s) identified."
    if any(delta.values()):
        text += (
            f" Versus last report: {len(delta['new'])} new, {len(delta['dropped'])} dropped, "
            f"{len(delta['rising'])} rising, {len(delta['falling'])} falling."
        )
    if errors:
        text += f" {len(errors)} source error(s) occurred."
    return text


async def build_report_payload(
    report: dict,
    previous_patterns: list[dict] | None = None,
    *,
    connector_factory: Callable[[str], PlatformConnector] = get_connector,
    extractor: Any | None = None,
    graph: Any | None = None,
    aggregate: Callable[[list], Any] | None = None,
    top_n: int = TOP_N,
) -> dict:
    """Build the payload for one run. ``report`` is ``ScheduledReport.to_dict()``."""
    graph = graph or build_graph(extractor=extractor, connector_factory=connector_factory)
    timeframe = FREQUENCY_TIMEFRAME[report["frequency"]]
    terms = report["keywords"] + [a.lstrip("@") for a in report["accounts"]]

    errors: list[str] = []
    ranked: dict[str, tuple[Any, float]] = {}
    dnas: dict[str, Any] = {}
    for term in terms:
        state = await graph.ainvoke(
            {"query": term, "platforms": report["platforms"], "timeframe": timeframe, "top_n": top_n, "errors": []}
        )
        errors.extend(state.get("errors", []))
        dnas.update(state.get("dnas", {}))
        for clip, score in state.get("ranked", []):
            k = dna_key(clip)
            if k not in ranked or score > ranked[k][1]:
                ranked[k] = (clip, score)

    ordered = sorted(ranked.values(), key=lambda p: p[1], reverse=True)[:top_n]
    top = [
        {
            "rank": i,
            "clip": clip.model_dump(mode="json"),
            "virality_score": score,
            "dna": _jsonable(dnas[dna_key(clip)]) if dna_key(clip) in dnas else None,
        }
        for i, (clip, score) in enumerate(ordered, 1)
    ]

    dna_list = [dnas[dna_key(c)] for c, _ in ordered if dna_key(c) in dnas]
    patterns = _normalize_patterns((aggregate or _default_aggregate)(dna_list)) if dna_list else []
    delta = compute_pattern_delta(patterns, previous_patterns)
    return {
        "report": {k: report[k] for k in ("id", "name", "niche", "keywords", "accounts", "platforms", "frequency")},
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "exec_summary": build_exec_summary(report, top, patterns, delta, errors),
        "top_clips": top,
        "patterns": patterns,
        "pattern_delta": delta,
        "errors": errors,
    }


async def previous_patterns(session, report_id: str) -> list[dict] | None:
    row = (
        await session.execute(
            select(ReportRun)
            .where(ReportRun.report_id == report_id, ReportRun.status == "ok")
            .order_by(ReportRun.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    return json.loads(row.payload).get("patterns", []) if row else None


async def run_report(
    db,
    report_id: str,
    *,
    send: Callable[..., Any] | None = None,
    now: datetime | None = None,
    **build_kwargs,
) -> ReportRun:
    """Generate a run, persist it, deliver by email, and advance the schedule."""
    from app.services.email_digest import send_digest_async

    send = send or send_digest_async
    now = now or datetime.now(timezone.utc)
    async with db.session() as s:
        report = await s.get(ScheduledReport, report_id)
        if report is None:
            raise LookupError(report_id)
        rd = report.to_dict()
        prev = await previous_patterns(s, report_id)

        run = ReportRun(report_id=report_id, created_at=now)
        try:
            payload = await build_report_payload(rd, prev, **build_kwargs)
            run.payload = json.dumps(payload)
        except Exception as e:  # keep the schedule moving even if a build fails
            log.exception("report %s failed", report_id)
            payload = None
            run.status = "error"
            run.payload = json.dumps({"error": f"{type(e).__name__}: {e}"})
            run.delivery_status = "skipped"

        if payload is not None:
            if rd["delivery"].get("email"):
                run.delivery_status, run.delivery_error = await send(rd, payload)
            else:
                run.delivery_status = "skipped"

        s.add(run)
        report.last_run_at = now
        report.next_run_at = advance(report.frequency, now)
        await s.commit()
        return run


def select_due(reports: list[ScheduledReport], now: datetime) -> list[ScheduledReport]:
    """Enabled reports whose next_run_at has passed (a missing next_run_at counts as due)."""
    due = []
    for r in reports:
        if not r.enabled:
            continue
        nxt = as_utc(r.next_run_at)
        if nxt is None or nxt <= now:
            due.append(r)
    return due


async def run_due_reports(db, now: datetime | None = None, **kwargs) -> list[str]:
    now = now or datetime.now(timezone.utc)
    async with db.session() as s:
        reports = (await s.execute(select(ScheduledReport).where(ScheduledReport.enabled.is_(True)))).scalars().all()
        ids = [r.id for r in select_due(list(reports), now)]
    done = []
    for rid in ids:
        try:
            await run_report(db, rid, now=now, **kwargs)
            done.append(rid)
        except Exception:
            log.exception("scheduled run of %s failed", rid)
    return done
