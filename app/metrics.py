"""The numbers the head of last-mile operations sees. Counted from the database each time, never stored.

A parcel is one failed delivery. Parcels received in the last `days` days are counted. Test (eval) parcels are left out.
  contacted       at least one message sent by the agent
  replied         contacted, and the customer wrote or pressed a key on a call
  resolved        conversation status is resolved, or closed by a confirmed return
  returned        a confirmed return to the seller
  rescued         contacted, with a confirmed re-attempt and no confirmed return
  rescued %       rescued / contacted
  reached %       replied / contacted
  time to resolve and time to first message
                  from attempted_at, or first_seen_at if the courier gave none (median, minutes), for new failures only
  nine in ten     the time within which 90% of them were resolved
  groups          the same counts by reason, language, brand and city (the twelve cities with the most chats)
  day failures    first message time without parcels that failed 21:00 to 08:00 IST, when we do not message
  test_conversations  eval conversations, which are in no other number
  double_bookings parcels with more than one confirmed re-attempt that was not superseded, or with more
                  bookings in the TMS than we made (must be 0)
  compared        our bookings read back from the TMS: the same, moved by somebody there, or booked twice
  answers_lost    confirmed writes whose first answer got lost (a WRITE_UNCLEAR event for the same change)
  cost per rescue (model cost + messages sent x 0.115 + call minutes x 4.6) / rescued, in rupees
simulated       parcels from simulated customers, so demo data is labelled
A number with nothing to divide by is null, not 0.
"""
import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import timedelta
from statistics import median

from sqlalchemy import func, or_, select

from app import clock
from app.store import Call, Conversation, Event, Message, ModelCall, Ndr, TmsWrite

MESSAGE_INR = 0.115
CALL_MINUTE_INR = 4.6
COMPLAINTS = ("MISSING_PARCEL", "EXTRA_MONEY", "RUDE_RIDER", "TOLD_TO_COLLECT", "COMPLAINT")
COUNTED = ("OPTED_OUT", "SENT_TO_DESK", "NOBODY_CAME", "WRITE_UNCLEAR", *COMPLAINTS)     # the events that lists and numbers look at


@dataclass
class Parcel:
    ndr: Ndr
    conversations: list = field(default_factory=list)  # oldest first
    messages: list = field(default_factory=list)
    writes: list = field(default_factory=list)
    events: list = field(default_factory=list)
    calls: list = field(default_factory=list)

    @property
    def conversation(self):
        return self.conversations[-1] if self.conversations else None

    def confirmed(self, kind: str) -> list:
        return [w for w in self.writes if w.kind == kind and w.status == "confirmed"]

    def has_event(self, kind: str) -> bool:
        assert kind in COUNTED, kind
        return any(e.kind == kind for e in self.events)

    @property
    def contacted(self) -> bool:
        return any(m.sender == "agent" for m in self.messages)

    @property
    def replied(self) -> bool:
        return self.contacted and (any(m.sender == "customer" for m in self.messages) or any(c.pressed for c in self.calls))

    @property
    def returned(self) -> bool:
        return bool(self.confirmed("rto"))

    @property
    def booked_twice(self) -> bool:
        return len(self.confirmed("reattempt")) > 1 or any(w.compared == "double" for w in self.writes)

    @property
    def rescued(self) -> bool:
        return self.contacted and bool(self.confirmed("reattempt")) and not self.returned

    @property
    def resolved(self) -> bool:
        status = self.conversation.status if self.conversation else ""
        return status == "resolved" or (status == "closed" and self.returned)

    @property
    def opted_out(self) -> bool:
        return self.has_event("OPTED_OUT") or any(c.status == "opted_out" for c in self.conversations)

    @property
    def view(self) -> str:
        """Which list in the console the parcel belongs to."""
        chat = self.conversation
        if not chat:
            return "not_messaged"
        if chat.status == "desk" or (chat.human and chat.status == "waiting"):
            return "needs_person"
        if self.resolved:
            return "resolved"
        return "closed" if chat.status == "opted_out" else chat.status


def load_parcels(db, since=None, ndr_id=None) -> list[Parcel]:
    """One parcel comes with all its events. Many come with one of each kind that is counted: an outage writes thousands."""
    query = select(Ndr).where(Ndr.source != "eval")
    if ndr_id:
        query = query.where(Ndr.id == ndr_id)
    if since:
        query = query.where(Ndr.first_seen_at >= since)
    parcels = {ndr.id: Parcel(ndr) for ndr in db.scalars(query)}
    by_conversation, evals = {}, {}
    for c in db.scalars(select(Conversation).where(Conversation.ndr_id.in_(parcels)).order_by(Conversation.created_at)):
        if c.channel == "eval":
            evals[c.id] = c.ndr_id
        else:
            parcels[c.ndr_id].conversations.append(c)
            by_conversation[c.id] = parcels[c.ndr_id]
    for row in db.scalars(select(Message).where(Message.conversation_id.in_(by_conversation)).order_by(Message.id)):
        by_conversation[row.conversation_id].messages.append(row)
    for row in db.scalars(select(Call).where(Call.conversation_id.in_(by_conversation))):
        by_conversation[row.conversation_id].calls.append(row)
    for row in db.scalars(select(TmsWrite).where(TmsWrite.ndr_id.in_(parcels)).order_by(TmsWrite.id)):
        if row.conversation_id not in evals:
            parcels[row.ndr_id].writes.append(row)
    by_awb = {(p.ndr.tenant_id, p.ndr.awb): p for p in parcels.values()}
    awbs = [awb for _, awb in by_awb]
    events = select(Event).where(Event.awb.in_(awbs)).order_by(Event.id)
    if not ndr_id:
        events = events.where(Event.id.in_(
            select(func.min(Event.id)).where(Event.kind.in_(COUNTED))
            .group_by(Event.tenant_id, Event.awb, Event.conversation_id, Event.kind, func.json_extract(Event.detail, "$.kind"))))
    for row in db.scalars(events):
        parcel = by_conversation.get(row.conversation_id) or by_awb.get((row.tenant_id, row.awb))
        if parcel and row.conversation_id not in evals:
            parcel.events.append(row)
    only_eval = {ndr_id for ndr_id in evals.values() if not parcels[ndr_id].conversations}
    return [p for ndr_id, p in parcels.items() if ndr_id not in only_eval]


def _answer_was_lost(parcel: Parcel, write: TmsWrite) -> bool:
    """The write went through although we heard nothing at first."""
    return write.status == "confirmed" and any(
        e.kind == "WRITE_UNCLEAR" and e.conversation_id == write.conversation_id and e.detail.get("kind") == write.kind
        for e in parcel.events)


def costs(db, parcels: list[Parcel]) -> tuple[float, float, float]:
    """Model, message and call cost in rupees."""
    ids = [c.id for p in parcels for c in p.conversations]
    model = sum(db.scalars(select(ModelCall.cost_inr).where(ModelCall.conversation_id.in_(ids))))
    sent = sum(m.sender != "customer" for p in parcels for m in p.messages)
    # Ringing time is included, so call cost errs on the high side.
    seconds = sum((c.ended_at - c.created_at).total_seconds()
                  for p in parcels for c in p.calls if c.ended_at and c.status in ("answered", "done"))
    return model, sent * MESSAGE_INR, seconds / 60 * CALL_MINUTE_INR


def failed_at(parcel: Parcel):
    return parcel.ndr.attempted_at or parcel.ndr.first_seen_at


def new_failures(db, parcels: list[Parcel]) -> list[Parcel]:
    """Those that failed after the agent was switched on. The first poll also brings in the client's old failures.
    They say nothing about how fast we are, and most were never ours to work on."""
    start = db.scalar(select(func.min(Ndr.first_seen_at)).where(Ndr.source != "eval"))
    return [p for p in parcels if failed_at(p) >= start]


def _failed_in_day(parcel: Parcel) -> bool:
    return 8 <= failed_at(parcel).astimezone(clock.IST).hour < 21


def _minutes_from_failure(parcel: Parcel, end) -> float:
    return max(0.0, (end - failed_at(parcel)).total_seconds() / 60)


def first_message_minutes(parcels: list[Parcel], day_only=True) -> float | None:
    return _median([_minutes_from_failure(p, next(m.at for m in p.messages if m.sender == "agent"))
                    for p in parcels if p.contacted and (_failed_in_day(p) or not day_only)])


def resolve_minutes(parcels: list[Parcel], part=0.5) -> float | None:
    """The time within which this part of them was settled: half of them, or nine in ten."""
    minutes = sorted(_minutes_from_failure(p, p.conversation.resolved_at)
                     for p in parcels if p.resolved and p.conversation.resolved_at)
    if part == 0.5 or not minutes:
        return _median(minutes)
    return round(minutes[math.ceil(part * len(minutes)) - 1], 1)


GROUPS = {
    "reason": lambda p: p.ndr.reason,
    "language": lambda p: p.conversation.language if p.conversation else "",
    "brand": lambda p: p.ndr.brand,
    "city": lambda p: p.ndr.city,
}
CITIES = 12


def groups(parcels: list[Parcel]) -> dict[str, list[dict]]:
    """Where it works and where it does not. Only parcels that got a message, the largest group first."""
    result = {}
    for name, key in GROUPS.items():
        counts = defaultdict(Counter)
        for p in parcels:
            if p.contacted:
                counts[key(p) or "unknown"].update(contacted=1, replied=int(p.replied), rescued=int(p.rescued), returned=int(p.returned),
                                                   nobody_came=int(p.has_event("NOBODY_CAME")))
        rows = [{"name": group, **{k: c[k] for k in ("contacted", "replied", "rescued", "returned", "nobody_came")}} for group, c in counts.items()]
        result[name] = sorted(rows, key=lambda row: (-row["contacted"], row["name"]))[:CITIES if name == "city" else None]
    return result


def _test_conversations(db, since) -> int:
    return db.scalar(select(func.count()).select_from(Conversation).join(Ndr, Conversation.ndr_id == Ndr.id)
                     .where(Ndr.first_seen_at >= since, or_(Conversation.channel == "eval", Ndr.source == "eval")))


def _median(values: list) -> float | None:
    return round(median(values), 1) if values else None


def _percent(part: int, whole: int) -> float | None:
    return round(100 * part / whole, 1) if whole else None


def metrics(db, days: int = 7) -> dict:
    since = clock.now() - timedelta(days=days)
    parcels = load_parcels(db, since)
    contacted, rescued = [p for p in parcels if p.contacted], sum(p.rescued for p in parcels)
    timed = new_failures(db, [p for p in parcels if p.ndr.source != "try"])     # a visitor of the test page answers at once
    model, messages, calls = costs(db, parcels)
    total = model + messages + calls
    statuses = Counter(w.status for p in parcels for w in p.writes)
    found = Counter(w.compared for p in parcels for w in p.writes)
    return {
        "received": len(parcels), "contacted": len(contacted),
        "replied": sum(p.replied for p in parcels), "resolved": sum(p.resolved for p in parcels),
        "rescued": rescued, "rescued_percent": _percent(rescued, len(contacted)),
        "reached_percent": _percent(sum(p.replied for p in parcels), len(contacted)),
        "median_minutes_to_resolve": resolve_minutes(timed),
        "nine_in_ten_minutes_to_resolve": resolve_minutes(timed, 0.9),
        "median_minutes_to_first_message": first_message_minutes(timed, day_only=False),
        "median_minutes_to_first_message_day_failures": first_message_minutes(timed),
        "test_conversations": _test_conversations(db, since),
        "needs_person": sum(p.view == "needs_person" for p in parcels),
        "opted_out": sum(p.opted_out for p in contacted), "returned": sum(p.returned for p in parcels),
        "nobody_came": sum(p.has_event("NOBODY_CAME") for p in parcels),
        "complaints": sum(any(p.has_event(kind) for kind in COMPLAINTS) for p in parcels),
        "cost_per_rescue_inr": round(total / rescued, 2) if rescued else None,
        "model_cost_inr": round(model, 2), "message_cost_inr": round(messages, 2), "call_cost_inr": round(calls, 2),
        "double_bookings": sum(p.booked_twice for p in parcels),
        "compared": {k: found[k] for k in ("same", "moved", "double")},
        "writes": {**{k: statuses[k] for k in ("confirmed", "unclear", "rejected")},
                   "answers_lost": sum(_answer_was_lost(p, w) for p in parcels for w in p.writes)},
        "groups": groups(parcels),
        "simulated": sum(any(c.channel == "simulated" for c in p.conversations) for p in contacted),
    }
