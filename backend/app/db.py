import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, String, Text, UniqueConstraint, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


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


class Database:
    def __init__(self, url: str):
        self.engine = create_async_engine(url)
        self.sessionmaker = async_sessionmaker(self.engine, expire_on_commit=False)

    async def init(self) -> None:
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def close(self) -> None:
        await self.engine.dispose()

    def session(self) -> AsyncSession:
        return self.sessionmaker()


__all__ = ["Base", "SavedClip", "Database", "select"]
