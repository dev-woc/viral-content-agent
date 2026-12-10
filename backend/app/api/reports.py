import json
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import select

from app.models.report import ReportRun, ScheduledReport
from app.schemas.report import ReportCreate, ReportOut, ReportRunOut, ReportUpdate
from app.services.reports import advance, run_report

router = APIRouter(prefix="/api/reports")


async def _get(s, report_id: str) -> ScheduledReport:
    row = await s.get(ScheduledReport, report_id)
    if row is None:
        raise HTTPException(404, "Report not found")
    return row


def _apply(row: ScheduledReport, data: dict) -> None:
    for k, v in data.items():
        if k in ("keywords", "accounts", "platforms", "delivery"):
            setattr(row, k, json.dumps(v))
        else:
            setattr(row, k, v)


@router.post("", response_model=ReportOut, status_code=201)
async def create_report(body: ReportCreate, request: Request) -> dict:
    data = body.model_dump(mode="json")
    row = ScheduledReport()
    _apply(row, data)
    row.next_run_at = advance(row.frequency, datetime.now(timezone.utc))
    async with request.app.state.db.session() as s:
        s.add(row)
        await s.commit()
        return row.to_dict()


@router.get("", response_model=list[ReportOut])
async def list_reports(request: Request) -> list[dict]:
    async with request.app.state.db.session() as s:
        rows = (await s.execute(select(ScheduledReport).order_by(ScheduledReport.created_at.desc()))).scalars()
        return [r.to_dict() for r in rows]


@router.get("/{report_id}", response_model=ReportOut)
async def get_report(report_id: str, request: Request) -> dict:
    async with request.app.state.db.session() as s:
        return (await _get(s, report_id)).to_dict()


@router.patch("/{report_id}", response_model=ReportOut)
async def update_report(report_id: str, body: ReportUpdate, request: Request) -> dict:
    async with request.app.state.db.session() as s:
        row = await _get(s, report_id)
        merged = {**row.to_dict(), **body.model_dump(mode="json", exclude_unset=True)}
        # Re-validate the merged result so an update can't leave a report with no keywords/accounts.
        try:
            ReportCreate.model_validate(merged)
        except ValueError as e:
            raise HTTPException(422, str(e))
        changes = body.model_dump(mode="json", exclude_unset=True)
        _apply(row, changes)
        if "frequency" in changes:
            row.next_run_at = advance(row.frequency, row.last_run_at or datetime.now(timezone.utc))
        await s.commit()
        return row.to_dict()


@router.delete("/{report_id}", status_code=204)
async def delete_report(report_id: str, request: Request) -> Response:
    async with request.app.state.db.session() as s:
        row = await _get(s, report_id)
        for run in (await s.execute(select(ReportRun).where(ReportRun.report_id == report_id))).scalars():
            await s.delete(run)
        await s.delete(row)
        await s.commit()
    return Response(status_code=204)


@router.post("/{report_id}/run", response_model=ReportRunOut, status_code=201)
async def run_now(report_id: str, request: Request) -> dict:
    db = request.app.state.db
    async with db.session() as s:
        await _get(s, report_id)
    run = await run_report(db, report_id, graph=getattr(request.app.state, "graph", None))
    return run.to_dict()


@router.get("/{report_id}/runs", response_model=list[ReportRunOut])
async def list_runs(report_id: str, request: Request) -> list[dict]:
    async with request.app.state.db.session() as s:
        await _get(s, report_id)
        rows = (
            await s.execute(
                select(ReportRun).where(ReportRun.report_id == report_id).order_by(ReportRun.created_at.desc())
            )
        ).scalars()
        return [r.to_dict(include_payload=False) for r in rows]


@router.get("/{report_id}/runs/{run_id}", response_model=ReportRunOut)
async def get_run(report_id: str, run_id: str, request: Request) -> dict:
    async with request.app.state.db.session() as s:
        run = await s.get(ReportRun, run_id)
        if run is None or run.report_id != report_id:
            raise HTTPException(404, "Run not found")
        return run.to_dict()
