import asyncio
import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, String, Text, UniqueConstraint, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.pool import NullPool


class Base(DeclarativeBase):
    pass


class SavedClip(Base):
    __tablename__ = "saved_clips"
    __table_args__ = (UniqueConstraint("platform", "clip_id", name="uq_saved_platform_clip"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    clip_id: Mapped[str] = mapped_column(String, index=True)
    clip: Mapped[str] = mapped_column(Text)  # JSON
    dna: Mapped[str] = mapped_column(Text)  # JSON
    platform: Mapped[str] = mapped_column(String)
    niche: Mapped[str] = mapped_column(String, default="")
    score: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "clip": json.loads(self.clip),
            "dna": json.loads(self.dna),
            "platform": self.platform,
            "niche": self.niche,
            "score": self.score,
            "created_at": self.created_at.isoformat(),
            "note": self.note,
        }


def normalize_database_url(url: str) -> tuple[str, dict]:
    """Return (sqlalchemy async url, connect_args). Maps Postgres URLs (e.g. Neon) to asyncpg."""
    parsed = make_url(url)
    if parsed.get_backend_name() not in {"postgres", "postgresql"}:
        return url, {}
    query = dict(parsed.query)
    sslmode = query.pop("sslmode", None)
    query.pop("channel_binding", None)
    parsed = parsed.set(drivername="postgresql+asyncpg", query=query)
    connect_args = {"ssl": "require"} if sslmode is not None else {}
    return parsed.render_as_string(hide_password=False), connect_args


class Database:
    def __init__(self, url: str):
        url, connect_args = normalize_database_url(url)
        kwargs: dict = {}
        if connect_args:
            kwargs["connect_args"] = connect_args
        if make_url(url).get_backend_name() == "postgresql":
            kwargs["poolclass"] = NullPool
        self.engine = create_async_engine(url, **kwargs)
        self._ready = False
        self._lock: asyncio.Lock | None = None
        db = self

        class _LazySession(AsyncSession):
            async def __aenter__(self):
                await db.ensure_init()
                return await super().__aenter__()

        self.sessionmaker = async_sessionmaker(self.engine, class_=_LazySession, expire_on_commit=False)

    async def init(self) -> None:
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self._ready = True

    async def ensure_init(self) -> None:
        if self._ready:
            return
        if self._lock is None:
            self._lock = asyncio.Lock()
        async with self._lock:
            if not self._ready:
                await self.init()

    async def close(self) -> None:
        await self.engine.dispose()

    def session(self) -> AsyncSession:
        return self.sessionmaker()


__all__ = ["Base", "SavedClip", "Database", "select"]
