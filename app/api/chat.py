"""The customer's side: the web chat that stands in for WhatsApp, and the "Try it" page around it."""
import logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select

from app import followup, intake, store
from app.agent import turn
from app.api.shapes import clean, entry, iso, write_json
from app.limits import Limit
from app.store import Call, Conversation, Event, Message, Ndr, TmsWrite
from app.tms import client as tms

router = APIRouter(prefix="/api")
log = logging.getLogger(__name__)
MAX_MESSAGES = 60                       # from one customer in one chat
TEST_PARCELS = ("try", "eval")          # only these show what happens behind the chat


class Try(BaseModel):
    reason: Literal["CUSTOMER_NOT_REACHABLE", "ADDRESS_ISSUE", "FUTURE_DELIVERY_REQUESTED", "CUSTOMER_REFUSED", "COD_NOT_READY"]
    language: Literal["en", "hinglish", "hi", "ta"]
    name: str = Field(min_length=1, max_length=40)
    faults: list[Literal["lost_answer", "server_error", "slow"]] = Field([], max_length=3)


class Said(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


def answer(conversation_id: str, text: str) -> list[str]:
    """One customer message. If our own code breaks, the customer still gets a reply and a person gets the chat."""
    try:
        return turn.receive(conversation_id, text)
    except Exception:
        log.exception("could not answer a message in %s", conversation_id)
        return turn.give_up(conversation_id)


def messages_after(db, conversation_id: str, message_id: int = 0) -> list[Message]:
    return db.scalars(select(Message).where(Message.conversation_id == conversation_id, Message.id > message_id)
                      .order_by(Message.id)).all()


@router.post("/try", dependencies=[Depends(Limit(30, 600))])
def try_it(body: Try) -> dict:
    """Makes a test parcel in the TMS sandbox and opens a chat about it."""
    tenant_id = intake.our_tenant()
    if not tenant_id:
        raise HTTPException(503, "No TMS key is set on this server.")
    try:
        # The TMS knows en, hi and ta. Hinglish is Hindi in Latin letters, which only matters to us.
        spoken = "hi" if body.language == "hinglish" else body.language
        row = tms.client_for(tenant_id).create_test_ndr(body.reason, spoken, body.name)
    except (tms.TmsRejected, tms.TmsNotSent, tms.TmsUnclear):
        row, spare = None, intake.spare_parcel(body.reason)
        if not spare:
            raise HTTPException(503, "The courier's system did not answer. Please try again in a moment.")
    with store.session() as db:
        ndr = intake.save_ndr(db, tenant_id, row, "try") if row else db.get(Ndr, spare)
        ndr.source, ndr.preferred_language = "try", body.language     # the webhook may have saved it first
        ndr_id = ndr.id
    return {"conversation_id": turn.start(ndr_id, channel="web", faults=body.faults)[0]}


def _find(db, conversation_id: str, tests_only=False) -> tuple[Conversation, Ndr]:
    chat = db.get(Conversation, conversation_id)
    ndr = chat and db.get(Ndr, chat.ndr_id)
    if not chat or (tests_only and ndr.source not in TEST_PARCELS):
        raise HTTPException(404, "There is no such chat.")
    return chat, ndr


def _message_json(m: Message) -> dict:
    return {"id": m.id, "sender": m.sender, "text": m.text, "at": iso(m.at)}


@router.get("/chat/{conversation_id}")
def chat_view(conversation_id: str) -> dict:
    """What the customer sees. The long random id in the link is the key to it."""
    with store.session() as db:
        chat, ndr = _find(db, conversation_id)
        call = db.scalar(select(Call).where(Call.conversation_id == chat.id).order_by(Call.created_at.desc()).limit(1))
        pays_online = db.scalar(select(TmsWrite.id).where(TmsWrite.conversation_id == chat.id, TmsWrite.kind == "prepaid", TmsWrite.status == "confirmed").limit(1))
        return {"brand": ndr.brand, "item": ndr.items[0]["name"] if ndr.items else "", "amount": ndr.cod_amount, "pays_online": bool(pays_online), "awb": ndr.awb,
                "status": chat.status, "opted_out": store.opted_out(db, ndr.tenant_id, ndr.phone, ndr.awb), "human": chat.human, "asking": chat.state.get("asked", ""), "messages": [_message_json(m) for m in messages_after(db, chat.id)],
                "call": {"id": call.id, "status": call.status, "carrier": call.carrier} if call else None}


@router.post("/chat/{conversation_id}/messages", dependencies=[Depends(Limit(30, 60))])
def send(conversation_id: str, body: Said) -> dict:
    with store.session() as db:
        chat, _ = _find(db, conversation_id)
        earlier = messages_after(db, chat.id)
        if sum(m.sender == "customer" for m in earlier) >= MAX_MESSAGES:
            raise HTTPException(429, "This chat is full. Please start a new one.")
    answer(conversation_id, body.text)
    with store.session() as db:
        return {"messages": [_message_json(m) for m in messages_after(db, conversation_id, earlier[-1].id if earlier else 0)]}


@router.post("/chat/{conversation_id}/skip-wait", dependencies=[Depends(Limit(30, 60))])
def skip_wait(conversation_id: str) -> dict:
    """The next follow-up now instead of in 45 minutes, so that a visitor can see the reminder and the call."""
    with store.session() as db:
        _find(db, conversation_id, tests_only=True)
    return {"did": followup.advance(conversation_id)}


@router.get("/chat/{conversation_id}/trace")
def trace(conversation_id: str) -> dict:
    """What the system read, decided and wrote. Test parcels only: a real customer must not see this."""
    with store.session() as db:
        chat, ndr = _find(db, conversation_id, tests_only=True)
        about_us = or_(Event.conversation_id == chat.id, Event.conversation_id.is_(None))
        events = db.scalars(select(Event).where(Event.tenant_id == ndr.tenant_id, Event.awb == ndr.awb, about_us).order_by(Event.id))
        writes = db.scalars(select(TmsWrite).where(TmsWrite.conversation_id == chat.id).order_by(TmsWrite.id))
        heard = [m for m in messages_after(db, chat.id) if m.sender == "customer" and "read" in m.why]
        return clean({"timeline": [entry(iso(e.at), e.kind, e.detail, "ours") for e in events],
                      "writes": [write_json(w) for w in writes],
                      "reading": [{"text": m.text, "read": m.why["read"], "decided": m.why["decided"], "reader": m.why["reader"]} for m in heard]})
