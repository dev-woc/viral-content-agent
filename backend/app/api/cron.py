import hmac

from fastapi import APIRouter, HTTPException, Request

from app.config import get_settings
from app.services import reports as reports_svc

router = APIRouter()


@router.get("/api/cron/run-due-reports")
async def cron_run_due_reports(request: Request) -> dict:
    settings = getattr(request.app.state, "settings", None) or get_settings()
    secret = settings.cron_secret
    if not secret:
        raise HTTPException(status_code=503, detail="CRON_SECRET not configured")
    supplied = request.headers.get("authorization", "")
    if not hmac.compare_digest(supplied.encode(), f"Bearer {secret}".encode()):
        raise HTTPException(status_code=401, detail="unauthorized")
    ran = await reports_svc.run_due_reports(request.app.state.db)
    return {"ran": ran}
