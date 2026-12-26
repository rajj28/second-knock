"""Everything the ops console reads and does. All of it needs the desk sign-in."""
import csv
import io
import json
import math
from datetime import datetime
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app import casefile, clock, demo, followup, pilot, safety, store
from app.agent import turn
from app.agent.texts import DESK_REPLIES
from app.agent.types import LANGUAGES
from app.api.shapes import clean, entry, iso, our_entries, write_json
from app.auth import require_desk
from app.config import settings
from app.kept import kept
from app.limits import Limit
from app.metrics import Parcel, costs, failed_at, load_parcels, metrics
from app.store import Brand, Conversation, Ndr, SavedCase, TmsWrite, log_event
from app.tms.writer import AlreadyDecided

router = APIRouter(prefix="/api/desk", dependencies=[Depends(require_desk)])
# Anybody with the link can use the demo desk: one address must not use up the AI or our requests to the TMS.
CHANGES = [Depends(Limit(40, 60))]
AI = [Depends(Limit(20, 60))]
PAGE_SIZE = 25
VIEWS = ("needs_person", "waiting", "resolved", "closed", "not_messaged")
EVAL_RESULTS = Path(__file__).resolve().parents[2] / "evals"
TIMELINE_SECONDS = 30  # the console refreshes often and the TMS allows only 30 requests a minute
_tms_cache: dict[tuple, tuple] = {}


class TakeOver(BaseModel):
    on: bool
    force: bool = False     # take it over from a colleague


class Reply(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class Write(BaseModel):
    kind: Literal["reattempt", "address", "prepaid", "rto", "opt_out"]
    payload: dict = {}

    @model_validator(mode="after")
    def complete(self):
        """A change with a part missing must never be saved: the TMS would refuse it for ever."""
        needed = {"reattempt": ("date", "slot"), "address": ("line1", "pincode")}.get(self.kind, ())
        texts = {name: value for name, value in self.payload.items() if name != "replace" and value is not None}
        if not all(isinstance(value, str) for value in texts.values()) or not all(texts.get(n, "").strip() for n in needed):
            raise ValueError("This change is not complete.")
        return self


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
        "language": c.language if c else ndr.preferred_language, "status": c.status if c else "closed_elsewhere" if ndr.closed_at else "not_started",
        "human": c.human if c else False, "taken_by": c.taken_by if c else None, "outcome": c.outcome if c else None, "desk_reason": c.desk_reason if c else None, "opted_out": p.opted_out,
        "booked": {k: booked[-1].payload.get(k) for k in ("date", "slot")} if booked and not p.returned else None,
        "last_message": {"text": last.text, "sender": last.sender, "at": iso(last.at)} if last else None,
        "first_seen_at": iso(ndr.first_seen_at), "minutes_open": max(0, int((end - failed_at(p)).total_seconds() // 60)),
        "arm": ndr.arm, "source": "simulated" if c and c.channel == "simulated" else ndr.source,
    }


def _activity(p: Parcel):
    times = [failed_at(p)] + [c.created_at for c in p.conversations] + [m.at for m in p.messages]
    return max(times)


def _who_first(row: dict) -> tuple:
    """Who needs an answer from us, the longest wait first. Who only went quiet comes after them, the freshest first."""
    if row["desk_reason"] in followup.WENT_QUIET:
        return 1, row["minutes_open"]
    since = row["last_message"]["at"] if row["last_message"] else row["first_seen_at"]
    return 0, datetime.fromisoformat(since).timestamp()


class Filters(BaseModel):
    view: Literal["all", "needs_person", "waiting", "resolved", "closed", "not_messaged"] = "all"
    reason: str = ""
    brand: str = ""
    language: str = ""
    q: str = ""


@kept(20)
def _everything() -> list[tuple[str, dict]]:
    """All parcels, the latest first, each with the view it belongs to. Every open page asks for this every few seconds."""
    with store.session() as db:
        return [(p.view, _row(p)) for p in sorted(load_parcels(db), key=_activity, reverse=True)]


def _found(filters: Filters) -> tuple[list[tuple[str, dict]], list[str]]:
    """The parcels that match, in the same order. And all brand names."""
    everything = _everything()
    needle = filters.q.strip().lower()
    found = []
    for view, row in everything:
        wanted = (("reason", filters.reason), ("brand", filters.brand), ("language", filters.language))
        if any(value and row[key] != value for key, value in wanted):
            continue
        if needle and not any(needle in row[key].lower() for key in ("awb", "customer", "city")):
            continue
        found.append((view, row))
    return found, sorted({row["brand"] for _, row in everything})


def _in_view(found: list[tuple[str, dict]], view: str) -> list[dict]:
    """The rows of one view, in the order the desk works through them. The page and the sheet both use it."""
    rows = [row for name, row in found if view in ("all", name)]
    if view == "needs_person":
        rows.sort(key=_who_first)
    if view == "not_messaged":                       # nothing is left to do for those the courier has closed
        rows.sort(key=lambda row: row["status"] == "closed_elsewhere")
    return rows


@router.get("/parcels")
def parcels(filters: Filters = Depends(), page: int = Query(1, ge=1)):
    found, brand_names = _found(filters)
    rows = _in_view(found, filters.view)
    counts = {"all": len(found), **{name: sum(v == name for v, _ in found) for name in VIEWS}}
    return clean({"rows": rows[(page - 1) * PAGE_SIZE:page * PAGE_SIZE], "total": len(rows), "page": page,
                  "pages": max(1, math.ceil(len(rows) / PAGE_SIZE)), "counts": counts,
                  "brands": brand_names})


COLUMNS = ("awb", "brand", "item", "amount", "city", "reason", "language", "status", "desk_reason", "outcome", "booked_date", "booked_slot",
           "minutes_open", "arm", "source")


@router.get("/parcels.csv")
def parcels_csv(filters: Filters = Depends()):
    """The list as a sheet, for a report. A file travels further than a page, so it holds no name, phone or address."""
    out = io.StringIO()
    sheet = csv.DictWriter(out, COLUMNS, extrasaction="ignore")
    sheet.writeheader()
    for row in _in_view(_found(filters)[0], filters.view):
        booked = row["booked"] or {}
        cells = {**row, "booked_date": booked.get("date"), "booked_slot": booked.get("slot")}
        # A cell that starts like a formula would run in Excel.
        sheet.writerow({key: "'" + value if isinstance(value, str) and value[:1] in "=+-@" and value else value for key, value in cells.items()})
    name = f"second-knock-{filters.view}-{clock.today()}.csv"
    return Response("\ufeff" + out.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{name}"'})


def _find(db, conversation_id: str) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if not conversation:
        raise HTTPException(404, "No such conversation.")
    return conversation


def _tms_timeline(tenant_id: str, awb: str) -> list[dict]:
    now = clock.now()
    cached = _tms_cache.get((tenant_id, awb))
    if cached and (now - cached[0]).total_seconds() < TIMELINE_SECONDS:
        return cached[1]
    try:
        from app.tms.client import client_for
        shipment = client_for(tenant_id).get_shipment(awb, budget=5)
        entries = [entry(e["at"], e["event"], e.get("detail"), "tms") for e in shipment["timeline"]]
    except Exception:  # the page must still open when the TMS is down
        entries = [{"at": now.isoformat(), "kind": "TMS_UNAVAILABLE", "detail": "", "source": "tms",
                    "title": "Could not read the courier's timeline just now. Only our own steps are shown."}]
    _tms_cache[(tenant_id, awb)] = (now, entries)
    return entries


def _when(entry: dict):
    """The TMS writes times with a Z and we write an offset, so compare moments and not text."""
    return datetime.fromisoformat(entry["at"].replace("Z", "+00:00"))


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
    ours = our_entries(parcel.events)
    return clean({
        "parcel": {**_row(parcel), "phone_masked": "******" + ndr.phone[-4:] if ndr.phone else "", "address": address,
                   "remark": ndr.remark, "attempt_no": ndr.attempt_no, "payment_mode": ndr.payment_mode},
        "messages": [{"id": m.id, "sender": m.sender, "text": m.text, "at": iso(m.at), "english": m.why.get("english", ""),
                      "why": {key: value for key, value in m.why.items() if key != "english"}} for m in parcel.messages],
        "ready_replies": [{"label": label, "text": texts[LANGUAGES.index(conversation.language)]} for label, texts in DESK_REPLIES.items()],
        "timeline": sorted(ours + _tms_timeline(ndr.tenant_id, ndr.awb), key=_when),
        "writes": [write_json(w) for w in parcel.writes],
        "proposal": conversation.state.get("proposal", []),
        "calls": [{"id": c.id, "status": c.status, "carrier": c.carrier, "offer": c.offer, "pressed": c.pressed,
                   "created_at": iso(c.created_at), "ended_at": iso(c.ended_at)} for c in parcel.calls],
        "cost_inr": round(cost, 2),
    })


@router.post("/parcels/{ndr_id}/start", dependencies=CHANGES)
def start_chat(ndr_id: str):
    """The desk asks the agent to message a customer from the backlog."""
    with store.session() as db:
        ndr = db.get(Ndr, ndr_id)
        if not ndr or ndr.source == "eval":
            raise HTTPException(404, "No such parcel.")
        if db.scalar(select(Conversation.id).where(Conversation.ndr_id == ndr_id).limit(1)):
            raise HTTPException(409, "This customer already has a chat.")
        if ndr.closed_at:
            raise HTTPException(409, "This parcel is already closed in the courier's system.")
    if followup.quiet_now():
        raise HTTPException(409, "It is too late or too early to message a customer. Try again between 8 am and 9 pm.")
    try:
        return {"conversation_id": turn.start(ndr_id, settings.channel, we_write_first=True)[0]}
    except turn.TMS_ERRORS:
        raise HTTPException(503, "The courier's system did not answer, so we cannot check whether this customer opted out. Try again in a moment.")


@router.post("/conversations/{conversation_id}/takeover", dependencies=CHANGES)
def takeover(conversation_id: str, body: TakeOver, name: str = Depends(require_desk)):
    with store.session() as db:
        c = _find(db, conversation_id)
        if not body.force:
            _not_someone_elses(c, name)
        if body.on:
            c.human, c.taken_by = True, name
        log_event(db, c.tenant_id, c.awb, "TAKEN_OVER" if body.on else "HANDED_BACK", c.id, by=name)
    if not body.on:
        turn.hand_back(conversation_id)
    with store.session() as db:
        c = _find(db, conversation_id)
        return {"human": c.human, "taken_by": c.taken_by, "status": c.status}


def _not_someone_elses(c: Conversation, name: str) -> None:
    if c.human and c.taken_by != name:
        raise HTTPException(409, f"{c.taken_by} is looking after this customer.")


def _mine(db, conversation_id: str, name: str) -> Conversation:
    """Two people must not write to one customer or change one parcel, and nor must a person and the agent."""
    c = _find(db, conversation_id)
    if not c.human:
        raise HTTPException(409, "Take over the conversation first.")
    _not_someone_elses(c, name)
    return c


@router.post("/conversations/{conversation_id}/reply", dependencies=CHANGES)
def reply(conversation_id: str, body: Reply, name: str = Depends(require_desk)):
    with store.session() as db:
        c = _mine(db, conversation_id, name)
        ndr = db.get(Ndr, c.ndr_id)
        if c.status == "opted_out" or store.opted_out(db, ndr.tenant_id, ndr.phone, ndr.awb):
            raise HTTPException(409, "This customer asked us to stop, so no message can be sent.")
    try:
        turn.desk_reply(conversation_id, body.text)
    except safety.MoneyPromise as error:
        raise HTTPException(422, str(error))
    return {"ok": True}


@router.post("/conversations/{conversation_id}/translate", dependencies=AI)
def translate(conversation_id: str, body: Reply, name: str = Depends(require_desk)):
    """A reply written in English, in the customer's language. Nothing is sent: the person reads it first."""
    with store.session() as db:
        _mine(db, conversation_id, name)
    try:
        text = turn.in_their_language(conversation_id, body.text)
    except (safety.MoneyPromise, safety.Private) as error:
        raise HTTPException(422, str(error))
    if text is None:
        raise HTTPException(503, "The AI cannot translate just now. Use a ready-made reply, or try again in a minute.")
    return {"text": text}


@router.post("/conversations/{conversation_id}/english", dependencies=AI)
def english(conversation_id: str):
    """For a person who does not read the customer's language."""
    with store.session() as db:
        _find(db, conversation_id)
    if not turn.in_english(conversation_id):
        raise HTTPException(503, "The AI cannot translate just now. Our own messages are shown in English, try the rest again in a minute.")
    return {"ok": True}


@router.post("/conversations/{conversation_id}/write", dependencies=CHANGES)
def write(conversation_id: str, body: Write, name: str = Depends(require_desk)):
    with store.session() as db:
        c = _mine(db, conversation_id, name)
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
    return clean(write_json(result))


@router.post("/conversations/{conversation_id}/keep", dependencies=CHANGES)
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
    return _metrics_json(days)


@kept(20)
def _metrics_json(days: int) -> dict:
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
    names, usual = [c.name for c in Brand.__table__.columns], store.default_brand()
    return {**{key: getattr(brand, key) for key in names}, "defaults": {key: getattr(usual, key) for key in names if key != "name"},
            "resets_after": demo.resets_after()}


@router.put("/brands/{name}", dependencies=CHANGES)
def save_brand(name: str, rules: BrandRules, person: str = Depends(require_desk)):
    with store.session() as db:
        brand = db.get(Brand, name)
        if not brand:
            raise HTTPException(404, "No such brand.")
        for key, value in rules.model_dump(exclude_none=True).items():
            setattr(brand, key, value)
        log_event(db, "", "", "BRAND_CHANGED", by=person, brand=name)
        return _brand_json(brand)


@router.get("/pilot")
@kept(20)
def get_pilot():
    with store.session() as db:
        return _pilot_json(db)


def _pilot_json(db) -> dict:
    return {**pilot.report(db), "resets_after": demo.resets_after()}


@router.post("/pilot", dependencies=CHANGES)
def pause_pilot(body: Pause, name: str = Depends(require_desk)):
    with store.session() as db:
        pilot.set_paused(db, body.paused, name)
        db.flush()
        return _pilot_json(db)


@router.get("/evals")
def evals():
    saved = {name: json.loads(path.read_text(encoding="utf-8")) for name in ("results", "ablation")
             if (path := EVAL_RESULTS / f"{name}.json").exists()}
    return {**saved.get("results", {}), "ablation": saved.get("ablation")}


@router.get("/cases")
def cases():
    with store.session() as db:
        rows = db.scalars(select(SavedCase).order_by(SavedCase.id.desc()))
        return clean([{"id": c.id, "name": c.name, "reason": c.reason, "language": c.language, "turns": c.turns,
                       "expected": c.expected, "conversation_id": c.conversation_id, "created_at": iso(c.created_at)}
                      for c in rows])
