"""Bringing failed deliveries in from the TMS, and deciding who to message."""
import hashlib
import logging
import threading
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.dialects.sqlite import insert

from app import clock, pilot, store
from app.agent import turn
from app.config import settings
from app.store import Brand, Conversation, Event, Ndr, OptOut, Tenant
from app.tms import client as tms

FIRST_HOUR, LAST_HOUR = 8, 21       # in India; nobody is messaged at night
RECENT = timedelta(hours=14)        # a night and a bit. Older failures belong to the desk, which is already on them
READ_ALL_EVERY = timedelta(hours=1)
log = logging.getLogger(__name__)
_starting = threading.Lock()
_read_all_at: dict[str, datetime] = {}      # tenant -> when a poll last read every page


def our_tenant() -> str | None:
    """The tenant for our own TMS key, created on first use."""
    if not settings.tms_api_key:
        return None
    tenant_id = store.tenant_id_for(settings.tms_api_key)
    with store.session() as db:
        db.execute(insert(Tenant).values(id=tenant_id, api_key=settings.tms_api_key, is_ours=True)
                   .on_conflict_do_nothing())
    return tenant_id


def save_ndr(db, tenant_id: str, row: dict, source: str) -> Ndr:
    """Insert or update one TMS row. Safe when the webhook and the poll bring it at the same moment."""
    ndr_id = f"{tenant_id}:{row['ndr_id']}"
    db.execute(insert(Brand).values(name=row["brand"]).on_conflict_do_nothing())
    rollout = db.get(Brand, row["brand"]).rollout_percent
    added = db.execute(insert(Ndr).values(id=ndr_id, tenant_id=tenant_id, awb=row["awb"], brand=row["brand"],
                                          reason=row["reason_code"], source=source,
                                          arm=pilot.arm_for(row["awb"], rollout)).on_conflict_do_nothing()).rowcount
    ndr = db.get(Ndr, ndr_id)
    customer, address = row.get("customer") or {}, row.get("address") or {}
    attempted = row.get("attempted_at")
    ndr.brand, ndr.reason, ndr.remark = row["brand"], row["reason_code"], row.get("courier_remark") or ""
    ndr.attempt_no = row.get("attempt_no") or 1
    ndr.attempted_at = datetime.fromisoformat(attempted) if attempted else None
    ndr.payment_mode, ndr.cod_amount = row.get("payment_mode") or "COD", row.get("cod_amount") or 0
    ndr.customer_name, ndr.phone = customer.get("name") or "", customer.get("phone") or ""
    ndr.preferred_language = customer.get("preferred_language")
    ndr.line1, ndr.city = address.get("line1") or "", address.get("city") or ""
    ndr.pincode, ndr.items = address.get("pincode") or "", row.get("items") or []
    ndr.closed_at = (ndr.closed_at or clock.now()) if row.get("status") == "closed" else None
    if added:
        store.log_event(db, tenant_id, ndr.awb, "NDR_RECEIVED", source=source)
    return ndr


def poll() -> int:
    """Bring in failures the webhook missed. Returns how many were new.

    New ones are on the last pages, so a poll reads backwards until a page holds nothing new. Once an hour it
    reads every page, which also shows what has been closed. (Every page every time would eat up our requests.)
    """
    tenant_id = our_tenant()
    if not tenant_id:
        return 0
    started = clock.now()
    read_all = tenant_id not in _read_all_at or started - _read_all_at[tenant_id] >= READ_ALL_EVERY
    ours = select(Ndr.id).where(Ndr.tenant_id == tenant_id)
    with store.session() as db:
        known = set(db.scalars(ours))
    seen = set()
    for page in tms.client_for(tenant_id).open_ndrs():
        with store.session() as db:
            on_page = {save_ndr(db, tenant_id, row, "poll").id for row in page}
        seen |= on_page
        if not read_all and on_page <= known:
            return len(seen - known)
    # Gone from the open list means closed in the TMS. Rows that arrived during this poll are left alone.
    with store.session() as db:
        gone = set(db.scalars(ours.where(Ndr.closed_at.is_(None), Ndr.first_seen_at < started))) - seen
        db.execute(update(Ndr).where(Ndr.id.in_(gone)).values(closed_at=clock.now()))
    _read_all_at[tenant_id] = started
    return len(seen - known)


def listen() -> None:
    """Ask the TMS to tell us about new failures. Once per address, or every restart would add another copy."""
    tenant_id = our_tenant()
    if not (tenant_id and settings.public_url and settings.webhook_secret):
        return
    url = f"{settings.public_url}/api/webhooks/tms/{settings.webhook_secret}"
    mark = {"mark": hashlib.sha256(url.encode()).hexdigest()[:16]}      # the address holds a secret, so we keep a mark of it
    with store.session() as db:
        if mark in db.scalars(select(Event.detail).where(Event.kind == "WEBHOOK_REGISTERED")).all():
            return
    tms.client_for(tenant_id).register_webhook(url)
    with store.session() as db:
        store.log_event(db, tenant_id, "", "WEBHOOK_REGISTERED", **mark)


def spare_parcel(reason: str) -> str | None:
    """A parcel that nobody has contacted, for a visitor's chat when the TMS cannot make a new test parcel right now."""
    with store.session() as db:
        ndr = db.scalar(select(Ndr).where(
            Ndr.tenant_id == our_tenant(), Ndr.reason == reason, Ndr.arm == "agent", Ndr.source == "poll", Ndr.closed_at.is_(None),
            Ndr.id.not_in(select(Conversation.ndr_id))).order_by(Ndr.attempted_at).limit(1))      # the oldest: never the next one to be contacted
        return ndr and ndr.id


def start_waiting(limit: int = 5) -> int:
    """Message the newest recent failures that nobody has contacted yet, a few at a time."""
    tenant_id = our_tenant()
    if not tenant_id or not FIRST_HOUR <= clock.now().astimezone(clock.IST).hour < LAST_HOUR:
        return 0
    with _starting:                             # so one parcel never gets two conversations
        if pilot.paused():
            return 0
        with store.session() as db:
            opted_out = set(db.scalars(select(OptOut.who).where(OptOut.tenant_id == tenant_id)))
            waiting = db.scalars(select(Ndr).where(
                Ndr.tenant_id == tenant_id, Ndr.arm == "agent", Ndr.closed_at.is_(None),
                Ndr.source.in_(("poll", "webhook")),    # "try" and "eval" start their own conversation
                Ndr.attempted_at >= clock.now() - RECENT,
                Ndr.id.not_in(select(Conversation.ndr_id))).order_by(Ndr.attempted_at.desc())).all()
        allowed = [ndr.id for ndr in waiting
                   if ndr.awb not in opted_out and hashlib.sha256(ndr.phone.encode()).hexdigest() not in opted_out]
        started = 0
        for ndr_id in allowed[:limit]:
            try:
                turn.start(ndr_id, settings.channel, we_write_first=True)
                started += 1
            except Exception as error:          # one bad parcel must not stop the rest
                log.warning("could not start %s: %s", ndr_id, type(error).__name__)
        return started
