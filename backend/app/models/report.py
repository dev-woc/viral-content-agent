"""ORM models for scheduled reports. Registered on the shared ``Base`` so ``Database.init`` creates them."""

import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


def as_utc(dt: datetime | None) -> datetime | None:
    """SQLite drops tzinfo; treat naive datetimes as UTC."""
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _iso(dt: datetime | None) -> str | None:
    dt = as_utc(dt)
    return dt.isoformat() if dt else None


class ScheduledReport(Base):
    __tablename__ = "scheduled_reports"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String)
    niche: Mapped[str] = mapped_column(String, default="")
    keywords: Mapped[str] = mapped_column(Text, default="[]")  # JSON list[str]
    accounts: Mapped[str] = mapped_column(Text, default="[]")  # JSON list[str]
    platforms: Mapped[str] = mapped_column(Text, default="[]")  # JSON list[str]
    frequency: Mapped[str] = mapped_column(String, default="weekly")
    delivery: Mapped[str] = mapped_column(Text, default="{}")  # JSON {"email": [...]}
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "niche": self.niche,
            "keywords": json.loads(self.keywords),
            "accounts": json.loads(self.accounts),
            "platforms": json.loads(self.platforms),
            "frequency": self.frequency,
            "delivery": json.loads(self.delivery),
            "enabled": self.enabled,
            "last_run_at": _iso(self.last_run_at),
            "next_run_at": _iso(self.next_run_at),
            "created_at": _iso(self.created_at),
        }


class ReportRun(Base):
    __tablename__ = "report_runs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    report_id: Mapped[str] = mapped_column(
        String, ForeignKey("scheduled_reports.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[str] = mapped_column(String, default="ok")  # ok | error
    payload: Mapped[str] = mapped_column(Text, default="{}")  # JSON report payload
    delivery_status: Mapped[str] = mapped_column(String, default="pending")  # pending|sent|skipped|failed
    delivery_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)

    def to_dict(self, include_payload: bool = True) -> dict:
        d = {
            "id": self.id,
            "report_id": self.report_id,
            "status": self.status,
            "delivery_status": self.delivery_status,
            "delivery_error": self.delivery_error,
            "created_at": _iso(self.created_at),
        }
        if include_payload:
            d["payload"] = json.loads(self.payload)
        return d
