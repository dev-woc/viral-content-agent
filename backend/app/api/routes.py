from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.agent.graph import dna_key
from app.db import SavedClip
from app.models.clip import Platform, RawClip
from app.models.content_dna import ContentDNA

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


class SearchResponse(BaseModel):
    results: list[SearchResult]
    errors: list[str]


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
    return SearchResponse(results=results, errors=state.get("errors", []))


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


@router.get("/library")
async def list_library(request: Request) -> list[dict]:
    async with request.app.state.db.session() as s:
        rows = (await s.execute(select(SavedClip).order_by(SavedClip.created_at.desc()))).scalars()
        return [r.to_dict() for r in rows]


@router.delete("/library/{item_id}", status_code=204)
async def delete_from_library(item_id: str, request: Request) -> Response:
    async with request.app.state.db.session() as s:
        row = await s.get(SavedClip, item_id)
        if row is None:
            raise HTTPException(404, "Not found")
        await s.delete(row)
        await s.commit()
    return Response(status_code=204)
