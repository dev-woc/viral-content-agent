import hmac

from fastapi import APIRouter, HTTPException, Request

from app.config import get_settings
from app.services import reports as reports_svc

router = APIRouter()


def _bearer_token(header: str) -> str | None:
    parts = header.strip().split(None, 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return parts[1].strip()


@router.get("/api/cron/run-due-reports")
async def cron_run_due_reports(request: Request) -> dict:
    settings = getattr(request.app.state, "settings", None) or get_settings()
    secret = (settings.cron_secret or "").strip()
    if not secret:
        raise HTTPException(status_code=503, detail="CRON_SECRET not configured")
    token = _bearer_token(request.headers.get("authorization", ""))
    if token is None or not hmac.compare_digest(token.encode(), secret.encode()):
        raise HTTPException(status_code=401, detail="unauthorized")
    ran = await reports_svc.run_due_reports(request.app.state.db)
    return {"ran": ran}
