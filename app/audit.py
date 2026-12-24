"""Does the TMS hold what we booked? A few confirmed bookings at a time are read back and compared.

The TMS's own timeline is the judge, not our database: it shows a second booking even if we never noticed making one.
"""
from datetime import datetime, timedelta

from sqlalchemy import select

from app import clock, intake, store
from app.store import TmsWrite
from app.tms import client as tms

WAIT = timedelta(minutes=2)         # a customer may still be changing things
AT_A_TIME = 3                       # one request each, out of the few that background work may use
CLOCKS_DIFFER = timedelta(minutes=1)


def compare(shipment: dict, bookings: list[TmsWrite]) -> str:
    """same | moved (somebody changed it in the TMS) | double. The last booking is the one that should stand."""
    since = min(b.created_at for b in bookings) - CLOCKS_DIFFER
    in_tms = [e for e in shipment.get("timeline", []) if e["event"] == "REATTEMPT_SCHEDULED"
              and datetime.fromisoformat(e["at"].replace("Z", "+00:00")) >= since]
    if len(in_tms) > len(bookings):
        return "double"
    if shipment.get("status") == "RTO_CONFIRMED":       # booked, and later sent back
        return "same"
    now, wanted = shipment.get("next_attempt") or {}, bookings[-1].payload
    return "same" if (now.get("date"), now.get("slot")) == (wanted["date"], wanted["slot"]) else "moved"


def run() -> int:
    tenant = intake.our_tenant()
    if not tenant:
        return 0
    with store.session() as db:
        due = db.scalars(select(TmsWrite).where(
            TmsWrite.tenant_id == tenant, TmsWrite.kind == "reattempt", TmsWrite.status == "confirmed",
            TmsWrite.compared.is_(None), TmsWrite.settled_at < clock.now() - WAIT).order_by(TmsWrite.id).limit(AT_A_TIME)).all()
    for write in due:
        shipment = tms.client_for(tenant).get_shipment(write.awb, budget=60, background=True)
        with store.session() as db:
            # A booking that a person replaced was confirmed before, so it was really sent.
            sent = db.scalars(select(TmsWrite).where(
                TmsWrite.tenant_id == tenant, TmsWrite.awb == write.awb, TmsWrite.kind == "reattempt", TmsWrite.attempts > 0,
                TmsWrite.status.in_(("confirmed", "superseded"))).order_by(TmsWrite.id)).all()
            result = compare(shipment, sent)
            db.get(TmsWrite, write.id).compared = result
            store.log_event(db, tenant, write.awb, "BOOKING_COMPARED", write.conversation_id, result=result)
    return len(due)
