"""The two test hooks from the contest brief. They exist only while EVAL_HOOKS is on.

A tester brings their own TMS key. We use it for their parcels only, and never poll their account.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.dialects.sqlite import insert

from app import followup, intake, store
from app.agent import turn
from app.api.chat import answer, messages_after
from app.config import settings
from app.store import Conversation, Tenant
from app.tms import client as tms

# Many chats may start at once, and the TMS allows 30 requests a minute per key. Most clients and proxies give up after 60 s.
READ_SECONDS = 48


def only_when_on() -> None:
    if not settings.eval_hooks:
        raise HTTPException(404, "Not found.")


router = APIRouter(prefix="/api/eval/conversations", dependencies=[Depends(only_when_on)])


class Start(BaseModel):
    awb: str
    tms_api_key: str


class Said(BaseModel):
    text: str = ""


@router.post("")
def start(body: Start) -> dict:
    awb, key = body.awb.strip(), body.tms_api_key.strip()
    if not awb or not key:
        raise HTTPException(422, "Both awb and tms_api_key are needed.")
    tenant_id = store.tenant_id_for(key)
    with store.session() as db:
        db.execute(insert(Tenant).values(id=tenant_id, api_key=key, is_ours=False).on_conflict_do_nothing())
    row = _read_ndr(tenant_id, awb)
    with store.session() as db:
        ndr_id = intake.save_ndr(db, tenant_id, row, "eval").id
    conversation_id, texts = turn.start(ndr_id, channel="eval")
    return {"conversation_id": conversation_id, "messages": [{"text": text} for text in texts]}


def _read_ndr(tenant_id: str, awb: str) -> dict:
    try:
        row = tms.client_for(tenant_id).get_ndr(awb, budget=READ_SECONDS)
    except tms.TmsRejected as error:
        if error.status == 401:
            raise HTTPException(401, "The TMS does not accept this tms_api_key.")
        raise HTTPException(502, f"The TMS refused to look up this AWB ({error.code}).")
    except (tms.TmsNotSent, tms.TmsUnclear):
        raise HTTPException(503, "The TMS did not answer in time. Please try again.", {"Retry-After": "20"})
    if not row:
        raise HTTPException(404, "This TMS account has no failed delivery with that AWB.")
    return row


@router.post("/{conversation_id}/messages")
def message(conversation_id: str, body: Said) -> dict:
    """Answers when everything is done, TMS writes included. An empty text stands for a customer who stays silent."""
    with store.session() as db:
        chat = db.get(Conversation, conversation_id)
        if not chat or chat.channel != "eval":
            raise HTTPException(404, "No such conversation.")
        last = messages_after(db, conversation_id)[-1:]
    if body.text.strip():
        return {"messages": [{"text": text} for text in answer(conversation_id, body.text)]}
    followup.advance(conversation_id)
    with store.session() as db:
        return {"messages": [{"text": m.text} for m in messages_after(db, conversation_id, last[0].id if last else 0)]}
