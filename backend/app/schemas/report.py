import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.clip import Platform

Frequency = Literal["daily", "weekly", "monthly"]
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _clean(items: list[str]) -> list[str]:
    out: list[str] = []
    for i in items:
        i = i.strip()
        if i and i not in out:
            out.append(i)
    return out


class DeliveryConfig(BaseModel):
    email: list[str] = Field(default_factory=list)

    @field_validator("email")
    @classmethod
    def _valid_emails(cls, v: list[str]) -> list[str]:
        v = _clean(v)
        bad = [e for e in v if not _EMAIL_RE.match(e)]
        if bad:
            raise ValueError(f"invalid email address(es): {', '.join(bad)}")
        return v


class ReportCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    niche: str = ""
    keywords: list[str] = Field(default_factory=list)
    accounts: list[str] = Field(default_factory=list)
    platforms: list[Platform] = Field(min_length=1)
    frequency: Frequency = "weekly"
    delivery: DeliveryConfig = Field(default_factory=DeliveryConfig)
    enabled: bool = True

    @field_validator("keywords", "accounts")
    @classmethod
    def _strip(cls, v: list[str]) -> list[str]:
        return _clean(v)

    @field_validator("platforms")
    @classmethod
    def _dedupe_platforms(cls, v: list[str]) -> list[str]:
        return list(dict.fromkeys(v))

    @model_validator(mode="after")
    def _need_keyword_or_account(self):
        if not self.keywords and not self.accounts:
            raise ValueError("at least one keyword or account is required")
        return self


class ReportUpdate(BaseModel):
    """Partial update; omitted fields are left unchanged."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    niche: str | None = None
    keywords: list[str] | None = None
    accounts: list[str] | None = None
    platforms: list[Platform] | None = Field(default=None, min_length=1)
    frequency: Frequency | None = None
    delivery: DeliveryConfig | None = None
    enabled: bool | None = None

    @field_validator("keywords", "accounts")
    @classmethod
    def _strip(cls, v):
        return None if v is None else _clean(v)


class ReportOut(BaseModel):
    id: str
    name: str
    niche: str
    keywords: list[str]
    accounts: list[str]
    platforms: list[str]
    frequency: Frequency
    delivery: DeliveryConfig
    enabled: bool
    last_run_at: str | None
    next_run_at: str | None
    created_at: str | None


class ReportRunOut(BaseModel):
    id: str
    report_id: str
    status: str
    delivery_status: str
    delivery_error: str | None
    created_at: str | None
    payload: dict | None = None
