"""The TMS tells us about a new NDR. The body is undocumented, so it is only a hint: we read the TMS ourselves."""
import hmac
import logging

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request

from app import intake, store
from app.config import settings
from app.tms import client as tms

router = APIRouter()
log = logging.getLogger(__name__)


@router.post("/api/webhooks/tms/{secret}", status_code=202)
async def tms_webhook(secret: str, request: Request, background: BackgroundTasks):
    if not settings.webhook_secret or not hmac.compare_digest(secret.encode(), settings.webhook_secret.encode()):
        raise HTTPException(404, "Not found.")
    try:
        body = await request.json()
    except ValueError:
        body = None
    awb = _find_awb(body)
    if awb:
        background.add_task(_fetch, awb)
    return {"ok": True}


def _find_awb(body) -> str:
    if not isinstance(body, dict):
        return ""
    for part in (body, body.get("data"), body.get("ndr"), body.get("event")):
        if isinstance(part, dict) and isinstance(part.get("awb"), str):
            return part["awb"]
    return ""


def _fetch(awb: str) -> None:
    tenant_id = intake.our_tenant()
    if not tenant_id:
        return
    try:
        row = tms.client_for(tenant_id).get_ndr(awb)
    except (tms.TmsRejected, tms.TmsNotSent, tms.TmsUnclear) as error:
        log.warning("webhook read failed, the next poll will catch it: %s", type(error).__name__)
        return
    if row:
        with store.session() as db:
            intake.save_ndr(db, tenant_id, row, "webhook")
