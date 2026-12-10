"""PDF export endpoints: a report's latest run and the (filtered) saved-clip library."""

import json
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query, Request, Response
from sqlalchemy import select

from app.db import SavedClip
from app.models.report import ReportRun, ScheduledReport
from app.services.pdf import render_pdf

router = APIRouter(prefix="/api")


def _pdf_response(data: bytes, filename: str) -> Response:
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/reports/{report_id}/pdf")
async def report_pdf(report_id: str, request: Request) -> Response:
    async with request.app.state.db.session() as s:
        report = await s.get(ScheduledReport, report_id)
        if report is None:
            raise HTTPException(404, "Report not found")
        run = (
            await s.execute(
                select(ReportRun)
                .where(ReportRun.report_id == report_id, ReportRun.status == "ok")
                .order_by(ReportRun.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        name = report.name
        try:
            payload = json.loads(run.payload) if run else {}
        except ValueError:
            payload = {}
    if not isinstance(payload, dict):
        payload = {}
    if not payload:
        payload = {"exec_summary": "This report has not produced a run yet."}
    return _pdf_response(render_pdf(payload, title=name), f"report-{report_id}.pdf")


def _get_path(d: dict, path: str):
    for part in path.split("."):
        if not isinstance(d, dict) or part not in d:
            return None
        d = d[part]
    return d


def _matches(item: dict, q: str | None, platform: str | None, min_score: float | None,
             tags: list[str], dna_filters: dict[str, str]) -> bool:
    if platform and item["platform"] != platform:
        return False
    if min_score is not None and item["score"] < min_score:
        return False
    dna = item["dna"] if isinstance(item["dna"], dict) else {}
    if tags:
        have = {str(t).lower() for t in dna.get("pattern_tags") or []}
        if not all(t.lower() in have for t in tags):
            return False
    for path, want in dna_filters.items():
        got = _get_path(dna, path)
        if got is None or str(got) != want:
            return False
    if q:
        clip = item["clip"] if isinstance(item["clip"], dict) else {}
        hay = " ".join(
            str(x or "")
            for x in (clip.get("caption"), clip.get("author"), item.get("niche"), item.get("note"),
                      dna.get("replication_notes"), " ".join(dna.get("pattern_tags") or []))
        ).lower()
        if q.lower() not in hay:
            return False
    return True


@router.get("/library/pdf")
async def library_pdf(
    request: Request,
    ids: str | None = None,
    q: str | None = None,
    platform: str | None = None,
    min_score: float | None = Query(default=None, ge=0, le=1),
    tags: str | None = None,
) -> Response:
    """Export saved clips. ``ids`` selects explicit items; the other params filter like GET /api/library."""
    id_list = [i for i in (ids or "").split(",") if i]
    tag_list = [t.strip() for t in (tags or "").split(",") if t.strip()]
    dna_filters = {k[4:]: v for k, v in request.query_params.items() if k.startswith("dna.") and len(k) > 4 and v}

    async with request.app.state.db.session() as s:
        stmt = select(SavedClip).order_by(SavedClip.score.desc(), SavedClip.created_at.desc())
        if id_list:
            stmt = stmt.where(SavedClip.id.in_(id_list))
        items = [r.to_dict() for r in (await s.execute(stmt)).scalars()]

    items = [i for i in items if _matches(i, q, platform, min_score, tag_list, dna_filters)]

    payload = {
        "title": "Library export",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "exec_summary": (
            f"{len(items)} saved clip(s) exported from the library."
            if items
            else "No saved clips match this export."
        ),
        "top_clips": [
            {"rank": n, "clip": i["clip"], "virality_score": i["score"], "dna": i["dna"]}
            for n, i in enumerate(items, 1)
        ],
        "patterns": _tag_counts(items),
        "pattern_delta": {},
    }
    return _pdf_response(render_pdf(payload), "library.pdf")


def _tag_counts(items: list[dict]) -> list[dict]:
    counts: dict[str, int] = {}
    for i in items:
        dna = i["dna"] if isinstance(i["dna"], dict) else {}
        for t in dna.get("pattern_tags") or []:
            counts[str(t)] = counts.get(str(t), 0) + 1
    return [{"tag": t, "count": c} for t, c in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]
