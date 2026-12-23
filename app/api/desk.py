"""Everything the ops console reads and does. All of it needs the desk sign-in."""
import json
import math
import re
from datetime import datetime
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app import casefile, clock, pilot, store
from app.agent import turn
from app.agent.types import LANGUAGES
from app.auth import require_desk
from app.metrics import Parcel, costs, load_parcels, metrics, view_of
from app.store import Brand, Conversation, Ndr, SavedCase, TmsWrite, log_event
from app.tms.writer import AlreadyDecided

router = APIRouter(prefix="/api/desk", dependencies=[Depends(require_desk)])
PAGE_SIZE = 25
VIEWS = ("needs_person", "waiting", "resolved", "closed")
EVAL_RESULTS = Path(__file__).resolve().parents[2] / "evals" / "results.json"
# An Indian mobile number standing on its own, so AWBs and ids are left alone.
PHONE = re.compile(r"(?<![A-Za-z0-9])(?:\+?91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?![A-Za-z0-9])")
TIMELINE_SECONDS = 30  # the console refreshes often and the TMS allows only 30 requests a minute
_tms_cache: dict[tuple, tuple] = {}

TITLES = {
    "NDR_RECEIVED": "Delivery failed, parcel received from the courier",
    "CONVERSATION_STARTED": "We messaged the customer", "REMINDER_SENT": "Reminder sent",
    "CALL_STARTED": "Calling the customer", "CALL_ENDED": "Call ended",
    "WRITE_PLANNED": "Change saved, about to send it to the TMS",
    "WRITE_UNCLEAR": "TMS did not answer, checking the parcel before trying again",
    "WRITE_CHECKED": "Checked the parcel in the TMS", "WRITE_CONFIRMED": "TMS confirmed the change",
    "WRITE_REJECTED": "TMS refused the change", "PINCODE_REJECTED": "Pincode could not be used",
    "SENT_TO_DESK": "Sent to the desk", "TAKEN_OVER": "A person took over", "HANDED_BACK": "Handed back to the agent",
    "OPTED_OUT": "Customer asked us to stop", "RESOLVED": "Resolved", "CLOSED": "Closed",
    "NOBODY_CAME": "Customer says nobody came to deliver", "DELIVERY_FAILED": "Courier marked the delivery as failed",
    "REATTEMPT_SCHEDULED": "Courier booked a new delivery attempt", "ADDRESS_UPDATED": "Courier updated the address",
    "PAYMENT_LINK_SENT": "Courier sent a payment link", "RTO_CONFIRMED": "Parcel is going back to the seller",
    "CUSTOMER_OPTED_OUT": "Courier recorded that the customer opted out",
}


# Why the courier's system refused a change, in words the desk can act on.
REFUSALS = {
    "BAD_DATE": "That date cannot be booked.", "SUNDAY": "There are no deliveries on Sunday.",
    "BAD_SLOT": "That time slot does not exist.", "BAD_PINCODE": "That pincode is not valid.",
    "NOT_SERVICEABLE": "The courier does not deliver to that pincode.", "BAD_MODE": "That payment change is not allowed.",
    "BAD_ADDRESS": "The address is too short or incomplete.", "NOT_FOUND": "The courier has no parcel with this number.",
    "UNAUTHORIZED": "The courier did not accept our key.", "OPTED_OUT": "This customer asked us to stop.",
}


class TakeOver(BaseModel):
    on: bool


class Reply(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class Write(BaseModel):
    kind: Literal["reattempt", "address", "prepaid", "rto", "opt_out"]
    payload: dict = {}


class Keep(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class Pause(BaseModel):
    paused: bool


class BrandRules(BaseModel):
    tone: Literal["warm", "formal"] | None = None
    languages: list[Literal[LANGUAGES]] | None = None
    actions: list[Literal["reattempt", "address", "prepaid", "rto"]] | None = None
    remind_after_min: int | None = Field(None, ge=1, le=1440)
    call_after_min: int | None = Field(None, ge=1, le=1440)
    calls_enabled: bool | None = None
    rollout_percent: int | None = Field(None, ge=0, le=100)


def clean(value):
    """Hide any phone number inside text, including ones a customer typed."""
    if isinstance(value, str):
        return PHONE.sub(lambda m: "******" + m.group()[-4:], value)
    if isinstance(value, dict):
        return {key: clean(item) for key, item in value.items()}
    if isinstance(value, list):
        return [clean(item) for item in value]
    return value


def _iso(at):
    return at.isoformat() if at else None


def _row(p: Parcel) -> dict:
    ndr, c = p.ndr, p.conversation
    last = p.messages[-1] if p.messages else None
    booked = p.confirmed("reattempt")
    item = ndr.items[0]["name"] if ndr.items else ""
    if len(ndr.items) > 1:
        item += f" and {len(ndr.items) - 1} more"
    end = (c.resolved_at if c else None) or ndr.closed_at or clock.now()
    return {
        "ndr_id": ndr.id, "conversation_id": c.id if c else None, "awb": ndr.awb, "brand": ndr.brand, "item": item,
        "amount": ndr.cod_amount, "customer": ndr.customer_name, "city": ndr.city, "reason": ndr.reason,
        "language": c.language if c else ndr.preferred_language, "status": c.status if c else "not_started",
        "human": c.human if c else False, "outcome": c.outcome if c else None, "desk_reason": c.desk_reason if c else None,
        "booked": {k: booked[-1].payload.get(k) for k in ("date", "slot")} if booked and not p.returned else None,
        "last_message": {"text": last.text, "sender": last.sender, "at": _iso(last.at)} if last else None,
        "first_seen_at": _iso(ndr.first_seen_at), "minutes_open": int((end - ndr.first_seen_at).total_seconds() // 60),
        "arm": ndr.arm, "source": "simulated" if c and c.channel == "simulated" else ndr.source,
    }


def _activity(p: Parcel):
    times = [p.ndr.first_seen_at] + [c.created_at for c in p.conversations] + [m.at for m in p.messages]
    return max(times)


@router.get("/parcels")
def parcels(view: Literal["all", "needs_person", "waiting", "resolved", "closed"] = "all", reason: str = "",
            brand: str = "", language: str = "", q: str = "", page: int = Query(1, ge=1)):
    with store.session() as db:
        everything = load_parcels(db)
    needle = q.strip().lower()
    found = []
    for p in sorted(everything, key=_activity, reverse=True):
        row = _row(p)
        wanted = (("reason", reason), ("brand", brand), ("language", language))
        if any(value and row[key] != value for key, value in wanted):
            continue
        if needle and not any(needle in row[key].lower() for key in ("awb", "customer", "city")):
            continue
        found.append((view_of(p.conversation), row))
    rows = [row for row_view, row in found if view in ("all", row_view)]
    counts = {"all": len(found), **{name: sum(v == name for v, _ in found) for name in VIEWS}}
    return clean({"rows": rows[(page - 1) * PAGE_SIZE:page * PAGE_SIZE], "total": len(rows), "page": page,
                  "pages": max(1, math.ceil(len(rows) / PAGE_SIZE)), "counts": counts,
                  "brands": sorted({p.ndr.brand for p in everything})})


def _find(db, conversation_id: str) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if not conversation:
        raise HTTPException(404, "No such conversation.")
    return conversation


def _plain(detail) -> str:
    if isinstance(detail, dict):
        return ", ".join(f"{key}: {_plain(value)}" for key, value in detail.items() if value not in (None, "", {}, []))
    return "" if detail is None else str(detail)


def _entry(at: str, kind: str, detail, source: str) -> dict:
    title = TITLES.get(kind, kind.replace("_", " ").capitalize())
    return {"at": at, "kind": kind, "title": title, "detail": _plain(detail), "source": source}


def _tms_timeline(tenant_id: str, awb: str) -> list[dict]:
    now = clock.now()
    cached = _tms_cache.get((tenant_id, awb))
    if cached and (now - cached[0]).total_seconds() < TIMELINE_SECONDS:
        return cached[1]
    try:
        from app.tms.client import client_for
        shipment = client_for(tenant_id).get_shipment(awb, budget=5)
        entries = [_entry(e["at"], e["event"], e.get("detail"), "tms") for e in shipment["timeline"]]
    except Exception:  # the page must still open when the TMS is down
        entries = [{"at": now.isoformat(), "kind": "TMS_UNAVAILABLE", "detail": "", "source": "tms",
                    "title": "Could not read the courier's timeline just now. Only our own steps are shown."}]
    _tms_cache[(tenant_id, awb)] = (now, entries)
    return entries


def _when(entry: dict):
    """The TMS writes times with a Z and we write an offset, so compare moments and not text."""
    return datetime.fromisoformat(entry["at"].replace("Z", "+00:00"))


def _write_json(w) -> dict:
    error = w.error
    if w.status == "rejected":
        error = REFUSALS.get(w.error, "The courier's system refused this change.")
    return {"id": w.id, "kind": w.kind, "payload": w.payload, "status": w.status, "attempts": w.attempts, "by": w.by,
            "error": error, "created_at": _iso(w.created_at), "settled_at": _iso(w.settled_at)}


@router.get("/conversations/{conversation_id}")
def conversation_view(conversation_id: str):
    with store.session() as db:
        conversation = _find(db, conversation_id)
        found = load_parcels(db, ndr_id=conversation.ndr_id)
        if not found:
            raise HTTPException(404, "This is a test conversation and is not shown in the console.")
        parcel = found[0]
        parcel.conversations = [conversation]  # show the one that was asked for
        parcel.messages = [m for m in parcel.messages if m.conversation_id == conversation_id]
        parcel.calls = [c for c in parcel.calls if c.conversation_id == conversation_id]
        cost = sum(costs(db, [parcel]))
    ndr = parcel.ndr
    address = {"line1": ndr.line1, "city": ndr.city, "pincode": ndr.pincode}
    if parcel.confirmed("address"):
        address = parcel.confirmed("address")[-1].payload
    ours = [_entry(_iso(e.at), e.kind, e.detail, "ours") for e in parcel.events]
    return clean({
        "parcel": {**_row(parcel), "phone_masked": "******" + ndr.phone[-4:] if ndr.phone else "", "address": address,
                   "remark": ndr.remark, "attempt_no": ndr.attempt_no, "payment_mode": ndr.payment_mode},
        "messages": [{"id": m.id, "sender": m.sender, "text": m.text, "at": _iso(m.at), "why": m.why}
                     for m in parcel.messages],
        "timeline": sorted(ours + _tms_timeline(ndr.tenant_id, ndr.awb), key=_when),
        "writes": [_write_json(w) for w in parcel.writes],
        "proposal": conversation.state.get("proposal", []),
        "calls": [{"id": c.id, "status": c.status, "carrier": c.carrier, "offer": c.offer, "pressed": c.pressed,
                   "created_at": _iso(c.created_at), "ended_at": _iso(c.ended_at)} for c in parcel.calls],
        "cost_inr": round(cost, 2),
    })


@router.post("/conversations/{conversation_id}/takeover")
def takeover(conversation_id: str, body: TakeOver, name: str = Depends(require_desk)):
    with store.session() as db:
        c = _find(db, conversation_id)
        c.human = body.on
        if not body.on and c.status == "desk":
            c.status, c.desk_reason = "waiting", None
        log_event(db, c.tenant_id, c.awb, "TAKEN_OVER" if body.on else "HANDED_BACK", c.id, by=name)
        return {"human": c.human, "status": c.status}


@router.post("/conversations/{conversation_id}/reply")
def reply(conversation_id: str, body: Reply):
    with store.session() as db:
        if _find(db, conversation_id).status == "opted_out":
            raise HTTPException(409, "This customer asked us to stop, so no message can be sent.")
    turn.desk_reply(conversation_id, body.text)
    return {"ok": True}


@router.post("/conversations/{conversation_id}/write")
def write(conversation_id: str, body: Write):
    with store.session() as db:
        c = _find(db, conversation_id)
        if not c.human:
            raise HTTPException(409, "Take over the conversation before changing the parcel.")
        # The database allows one live booking per parcel, so there is at most one status to find.
        booking = db.scalar(select(TmsWrite.status).where(
            TmsWrite.ndr_id == c.ndr_id, TmsWrite.kind == "reattempt",
            TmsWrite.status.in_(("planned", "unclear", "confirmed"))))
    if body.kind in ("reattempt", "rto") and booking:
        if booking != "confirmed":
            raise HTTPException(409, "The last booking is still being checked with the TMS. Try again shortly.")
        if body.payload.get("replace") is not True:
            raise HTTPException(409, "This parcel already has a booking. Confirm that you want to replace it.")
    try:
        result = turn.desk_write(conversation_id, body.kind, body.payload)
    except AlreadyDecided:
        raise HTTPException(409, "This parcel is already booked or returned, or may be. Check its history first.")
    except ValueError:
        raise HTTPException(409, "That change could not be made. Check the details and try again.")
    except IntegrityError:
        raise HTTPException(409, "Someone else just booked this parcel. Reload and look again.")
    _tms_cache.pop((result.tenant_id, result.awb), None)
    return clean(_write_json(result))


@router.post("/conversations/{conversation_id}/keep")
def keep(conversation_id: str, body: Keep):
    with store.session() as db:
        _find(db, conversation_id)
    try:
        return {"id": casefile.keep_case(conversation_id, body.name)}
    except Exception:
        raise HTTPException(503, "Could not read the parcel from the TMS, so the case was not saved. Try again.")


@router.post("/conversations/{conversation_id}/replay")
def replay(conversation_id: str):
    with store.session() as db:
        _find(db, conversation_id)
    return clean({"turns": casefile.compare(conversation_id)})


@router.get("/metrics")
def get_metrics(days: int = Query(7, ge=1, le=90)):
    with store.session() as db:
        return metrics(db, days)


@router.get("/brands")
def brands():
    with store.session() as db:
        have = set(db.scalars(select(Brand.name)))
        db.add_all(Brand(name=name) for name in set(db.scalars(select(Ndr.brand))) - have)
        db.flush()
        return [_brand_json(b) for b in db.scalars(select(Brand).order_by(Brand.name))]


def _brand_json(brand: Brand) -> dict:
    columns = Brand.__table__.columns
    # What a new brand gets, read from the table so it is written down only once.
    defaults = {c.name: c.default.arg(None) if c.default.is_callable else c.default.arg for c in columns if c.default}
    return {**{c.name: getattr(brand, c.name) for c in columns}, "defaults": defaults}


@router.put("/brands/{name}")
def save_brand(name: str, rules: BrandRules):
    with store.session() as db:
        brand = db.get(Brand, name)
        if not brand:
            raise HTTPException(404, "No such brand.")
        for key, value in rules.model_dump(exclude_none=True).items():
            setattr(brand, key, value)
        return _brand_json(brand)


@router.get("/pilot")
def get_pilot():
    with store.session() as db:
        return pilot.report(db)


@router.post("/pilot")
def pause_pilot(body: Pause, name: str = Depends(require_desk)):
    with store.session() as db:
        pilot.set_paused(db, body.paused, name)
        db.flush()
        return pilot.report(db)


@router.get("/evals")
def evals():
    return json.loads(EVAL_RESULTS.read_text(encoding="utf-8")) if EVAL_RESULTS.exists() else {}


@router.get("/cases")
def cases():
    with store.session() as db:
        rows = db.scalars(select(SavedCase).order_by(SavedCase.id.desc()))
        return clean([{"id": c.id, "name": c.name, "reason": c.reason, "language": c.language, "turns": c.turns,
                       "expected": c.expected, "conversation_id": c.conversation_id, "created_at": _iso(c.created_at)}
                      for c in rows])
