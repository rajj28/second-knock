"""Writing to the TMS exactly once.

plan() saves what we want before anything is sent. send() sends it with one fixed key. If an answer
is lost, we read the parcel before sending again, because the TMS may already have done the work.
A booking or a return is also checked before the first send: the TMS would accept a second booking.
"""
import hashlib
import json
import logging
import random
import threading
from datetime import timedelta

from sqlalchemy import select, update

from app import clock, store
from app.store import TmsWrite
from app.tms import client as tms

log = logging.getLogger(__name__)

# A new decision of one of these kinds replaces an unsent one of the same group.
BOOK_OR_RETURN = ("reattempt", "rto")
OPEN = ("planned", "unclear")

_locks: dict[int, threading.Lock] = {}


class AlreadyDecided(ValueError):
    """This delivery is already booked or returned (or may be). A person has to change it."""

    def __init__(self, earlier: TmsWrite):
        super().__init__("this delivery is already booked or returned")
        self.earlier = earlier


def _rivals(kind: str) -> tuple:
    return BOOK_OR_RETURN if kind in BOOK_OR_RETURN else (kind,)


def _same(kind: str, old: dict, new: dict) -> bool:
    if kind == "reattempt":     # a different note is still the same booking
        return (old["date"], old["slot"]) == (new["date"], new["slot"])
    return old == new


def plan(db, conversation, kind: str, payload: dict, by="agent", replace=False, after: int | None = None) -> TmsWrite:
    """Add the write in the caller's transaction. Asking twice for the same thing returns the same row.

    replace=True is a person changing a booking: it is allowed to overwrite what the parcel shows.
    after is the write that has to succeed first: no booking to an address the TMS has not accepted."""
    if replace and by != "desk":
        raise ValueError("only a person can replace a booking")
    of_ndr = select(TmsWrite).where(TmsWrite.ndr_id == conversation.ndr_id).order_by(TmsWrite.id)
    rows = db.scalars(of_ndr).all()
    mine = [row for row in rows if row.kind == kind]
    if mine and mine[-1].status in OPEN + ("confirmed",) and _same(kind, mine[-1].payload, payload):
        if after and mine[-1].status == "planned":
            mine[-1].reply = {**(mine[-1].reply or {}), "after": after}
        return mine[-1]
    confirmed = sum(row.status == "confirmed" for row in mine)
    cancel_planned(db, conversation.ndr_id, _rivals(kind))
    # The TMS would accept a second booking, or a booking after a return. We must not.
    old = None
    if kind == "reattempt":
        live = [row for row in rows if row.kind in BOOK_OR_RETURN and row.status in ("unclear", "confirmed")]
        if replace and [(row.kind, row.status) for row in live] == [("reattempt", "confirmed")]:
            old = live[0]
            old.status = "superseded"
            db.flush()              # frees the one live booking this delivery may have
        elif live:
            raise AlreadyDecided(live[-1])
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:8]
    base = key = f"{conversation.ndr_id}:{conversation.awb}:{kind}:{digest}:{confirmed}"
    used = {row.key for row in rows}
    extra = 0
    while key in used:          # an earlier rejected or replaced row has this key
        extra += 1
        key = f"{base}.{extra}"
    write = TmsWrite(tenant_id=conversation.tenant_id, ndr_id=conversation.ndr_id, awb=conversation.awb,
                     conversation_id=conversation.id, kind=kind, payload=payload, key=key, by=by,
                     status="planned", attempts=0,
                     reply={"replaces": old and old.id} if replace else {"after": after} if after else {})
    db.add(write)
    db.flush()
    _log(db, write, "WRITE_PLANNED", payload=payload)
    return write


def cancel_planned(db, ndr_id: str, kinds: tuple | None = None) -> None:
    """Drops writes that were never sent. "planned" means the TMS has seen nothing of them."""
    rows = update(TmsWrite).where(TmsWrite.ndr_id == ndr_id, TmsWrite.status == "planned")
    db.execute((rows.where(TmsWrite.kind.in_(kinds)) if kinds else rows).values(status="superseded", settled_at=clock.now()))


def send_in_order(write_ids: list[int], budget: float) -> list[TmsWrite]:
    """Sends one after the other. All of them share the time."""
    deadline = clock.monotonic() + budget
    return [send(write_id, deadline - clock.monotonic()) for write_id in write_ids]


def send(write_id: int, budget: float = 20.0) -> TmsWrite:
    """Send until confirmed or rejected, or leave it unclear when the time is up."""
    with _locks.setdefault(write_id, threading.Lock()):     # two threads must not both post
        deadline = clock.monotonic() + budget
        pause = 0.5
        while True:
            write, faults = _load(write_id)
            left = deadline - clock.monotonic()
            if write.status not in OPEN or left < 1 or _held_back(write):
                return write
            client = tms.client_for(write.tenant_id, faults)
            try:
                read = write.status == "unclear" or write.kind in BOOK_OR_RETURN
                if not (read and _look_first(client, write, left)):
                    _post(client, write, min(5.0, deadline - clock.monotonic()))
                continue            # the row changed: load it again
            except (tms.TmsNotSent, tms.TmsUnclear):
                pass                # nothing settled: wait, then go round again
            except tms.TmsRejected:
                return _load(write_id)[0]   # we cannot even read the parcel, so it stays unclear
            clock.sleep(max(0, min(pause * random.uniform(0.5, 1.5), deadline - clock.monotonic())))
            pause = min(pause * 2, 4)


def finish_unsettled() -> int:
    """Background job: carry on with writes left over. Returns how many are now settled."""
    with store.session() as db:
        ids = db.scalars(select(TmsWrite.id).where(TmsWrite.status.in_(OPEN),
                         TmsWrite.created_at < clock.now() - timedelta(seconds=30)).order_by(TmsWrite.id)).all()
    settled = 0
    for write_id in ids:
        try:
            settled += send(write_id).status not in OPEN
        except Exception as error:      # one bad row must not hold up the others
            log.error("write %s could not be settled: %s", write_id, type(error).__name__)
    return settled


def _held_back(write: TmsWrite) -> bool:
    """True while the write this one depends on is not confirmed. If that one failed, this one is dropped."""
    first = write.status == "planned" and (write.reply or {}).get("after")
    if not first:
        return False
    status = _load(first)[0].status
    if status not in OPEN + ("confirmed",):
        _settle(write, "superseded")
        write.status = "superseded"
    return status != "confirmed"


def _look_first(client, write: TmsWrite, budget: float) -> bool:
    """Read the parcel before sending. True if the row is now settled and nothing must be sent."""
    lost = write.status == "unclear"        # then only a new read will do
    shipment = client.get_shipment(write.awb, budget=budget, max_age=0 if lost else 60)
    found = _applied(write, shipment)
    with store.session() as db:
        of_ndr = select(TmsWrite).where(TmsWrite.ndr_id == write.ndr_id)
        newer = db.scalars(of_ndr.where(TmsWrite.id > write.id, TmsWrite.kind.in_(_rivals(write.kind)),
                                        TmsWrite.status.in_(OPEN + ("confirmed",)))).first()
        booked = db.scalars(of_ndr.where(TmsWrite.kind == "reattempt",
                                         TmsWrite.status.in_(("unclear", "confirmed", "superseded")))).all()
        clash = _clash(write, shipment, [row.payload for row in booked])
        if found or clash or (lost and write.attempts < 2):     # the first look is enough while the TMS stays down
            _log(db, write, "WRITE_CHECKED", found=found)
    if found:
        _settle(write, "confirmed", reply=shipment)
    elif lost and newer:            # sending it now would undo what the customer chose later
        _settle(write, "superseded")
    elif clash:
        _settle(write, "rejected", reply=shipment, error=clash)
    else:
        return False
    return True


def _clash(write: TmsWrite, shipment: dict, ours: list[dict]) -> str | None:
    """Why a booking or a return must not be sent, going by what the parcel shows."""
    if write.kind not in BOOK_OR_RETURN:
        return None
    if shipment.get("opted_out"):
        return "OPTED_OUT"
    if shipment.get("status") == "RTO_CONFIRMED":
        return "ALREADY_RETURNED"
    booked = shipment.get("next_attempt")
    if not booked or booked["date"] < clock.today().isoformat() or "replaces" in (write.reply or {}):
        return None
    # A customer may cancel the booking we made for them, but not one somebody else made.
    if write.kind == "rto" and any((p["date"], p["slot"]) == (booked["date"], booked["slot"]) for p in ours):
        return None
    return "ALREADY_BOOKED"


def _post(client, write: TmsWrite, timeout: float) -> None:
    """One attempt, recorded as unclear before it leaves, so a crash cannot lead to a blind resend."""
    with store.session() as db:
        claimed = db.execute(update(TmsWrite).where(TmsWrite.id == write.id, TmsWrite.status == write.status)
                             .values(status="unclear", attempts=TmsWrite.attempts + 1)).rowcount
    if not claimed:                 # replaced by a newer decision meanwhile
        return
    try:
        reply = client.post_once(write.awb, write.kind, _body(write), write.key, timeout=max(1.0, timeout))
        if not _applied(write, reply):      # for example, an old answer replayed for our key
            raise tms.TmsUnclear("reply does not match")
    except tms.TmsNotSent as error:
        _mark(write.id, status=write.status, attempts=write.attempts, error=str(error))     # it never left us
        raise
    except tms.TmsUnclear as error:
        _mark(write.id, error=str(error))
        if not write.attempts:      # an outage can last for hours, and one line says it
            with store.session() as db:
                _log(db, write, "WRITE_UNCLEAR", error=str(error))
        raise
    except tms.TmsRejected as no:
        # Opting out twice is refused, and it also means the job is done.
        done = write.kind == "opt_out" and no.code == "OPTED_OUT"
        _settle(write, "confirmed" if done else "rejected", error=None if done else no.code)
    else:
        _settle(write, "confirmed", reply=reply)


def _body(write: TmsWrite) -> dict:
    if write.kind == "prepaid":
        return {"mode": "prepaid"}
    return {} if write.kind == "opt_out" else write.payload


def _applied(write: TmsWrite, shipment: dict) -> bool:
    """Does the parcel in the TMS show this change?"""
    wanted = write.payload
    if shipment.get("awb") != write.awb:
        return False
    if write.kind == "reattempt":
        booked = shipment.get("next_attempt") or {}
        same = (booked.get("date"), booked.get("slot")) == (wanted["date"], wanted["slot"])
        return same and shipment.get("status") != "RTO_CONFIRMED"
    if write.kind == "address":
        address = shipment.get("address") or {}
        return all((address.get(part) or "").strip() == (wanted.get(part) or "").strip()
                   for part in ("line1", "landmark", "pincode"))
    if write.kind == "prepaid":
        return shipment.get("payment_mode") == "PREPAID_PENDING"
    if write.kind == "rto":
        return shipment.get("status") == "RTO_CONFIRMED"
    return bool(shipment.get("opted_out"))


def _load(write_id: int) -> tuple[TmsWrite, list]:
    with store.session() as db:
        write = db.get(TmsWrite, write_id)
        conversation = write.conversation_id and db.get(store.Conversation, write.conversation_id)
        return write, list(conversation.faults) if conversation else []


def _mark(write_id: int, **values) -> None:
    with store.session() as db:
        db.execute(update(TmsWrite).where(TmsWrite.id == write_id).values(**values))


def _settle(write: TmsWrite, status: str, reply: dict | None = None, error: str | None = None) -> None:
    with store.session() as db:
        row = db.get(TmsWrite, write.id)
        replaced = (row.reply or {}).get("replaces")
        row.status, row.error, row.reply, row.settled_at = status, error, reply or {}, clock.now()
        if status == "confirmed":
            _log(db, row, "WRITE_CONFIRMED", payload=row.payload, attempts=row.attempts)
        elif status == "rejected":
            _log(db, row, "WRITE_REJECTED", code=error)
            if replaced:            # the change was refused, so the earlier booking still stands
                db.flush()
                db.get(TmsWrite, replaced).status = "confirmed"


def _log(db, write: TmsWrite, event: str, **detail) -> None:
    store.log_event(db, write.tenant_id, write.awb, event, write.conversation_id, kind=write.kind, **detail)
