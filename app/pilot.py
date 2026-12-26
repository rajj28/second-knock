"""Which parcels the agent handles, which stay with the desk as the control group, and when to stop."""
import hashlib
from datetime import timedelta

from sqlalchemy import select

from app import clock, store
from app.metrics import costs, first_message_minutes, load_parcels, new_failures, resolve_minutes
from app.store import Brand, Event, Ndr, log_event

MIN_PARCELS = 20  # a rate from fewer parcels says nothing: one STOP out of three is not 33% of customers
STUCK_AFTER = timedelta(minutes=10)


def arm_for(awb: str, rollout_percent: int) -> str:
    """Fixed by the AWB, so a parcel never changes sides and nobody can pick the easy ones."""
    bucket = int(hashlib.sha256(awb.encode()).hexdigest(), 16) % 100
    return "agent" if bucket < rollout_percent else "control"


def _share(parcels, test) -> float:
    contacted = [p for p in parcels if p.contacted]
    return round(100 * sum(map(test, contacted)) / len(contacted), 1) if contacted else 0


def double_bookings(parcels) -> int:
    return sum(p.booked_twice for p in parcels)


def opt_out_percent(parcels) -> float:
    return _share(parcels, lambda p: p.opted_out)


def stuck_writes(parcels) -> int:
    old = clock.now() - STUCK_AFTER
    return sum(w.status in ("planned", "unclear") and w.created_at < old for p in parcels for w in p.writes)


def desk_percent(parcels) -> float:
    return _share(parcels, lambda p: p.has_event("SENT_TO_DESK") or p.conversation.status == "desk")


# name, limit, function, needs a minimum number of parcels
RULES = [
    ("Double bookings", 0, double_bookings, False),
    (f"Opt-outs, percent (judged from {MIN_PARCELS} parcels)", 5, opt_out_percent, True),
    ("Writes not settled after 10 minutes", 0, stuck_writes, False),
    (f"Sent to the desk, percent (judged from {MIN_PARCELS} parcels)", 40, desk_percent, True),
]


def stop_rules(db, everything: list | None = None) -> list[dict]:
    """Each rule with its value over the last 7 days. Chats from the test page cannot stop the pilot."""
    since = clock.now() - timedelta(days=7)
    parcels = [p for p in everything or load_parcels(db, since) if p.ndr.source != "try" and p.ndr.first_seen_at >= since]
    enough = sum(p.contacted for p in parcels) >= MIN_PARCELS
    rows = []
    for name, limit, measure, is_rate in RULES:
        value = measure(parcels)
        rows.append({"name": name, "limit": limit, "value": value, "ok": value <= limit or (is_rate and not enough)})
    return rows


def targets(db, everything: list | None = None) -> list[dict]:
    """What the client asked for in four weeks. met is None while the number cannot be judged, and note says why."""
    parcels = [p for p in everything or load_parcels(db) if p.ndr.source != "try"]
    rescued = [p for p in parcels if p.rescued]
    today = clock.today().isoformat()
    past = [p for p in rescued if p.confirmed("reattempt")[-1].payload["date"] < today]
    again = {(n.tenant_id, n.awb) for n in db.scalars(select(Ndr))
             for p in past if n.awb == p.ndr.awb and n.id != p.ndr.id and n.first_seen_at > p.confirmed("reattempt")[-1].settled_at}

    def row(name, target, value, met, number_of, note=""):
        if met is not None and number_of < MIN_PARCELS:
            met, note = None, f"Judged from {MIN_PARCELS} parcels, {number_of} so far."
        return {"name": name, "target": target, "value": value, "met": met, "note": note}

    timed = new_failures(db, parcels)
    first, solved = first_message_minutes(timed), resolve_minutes(timed)
    cost = round(sum(costs(db, parcels)) / len(rescued), 2) if rescued else None
    return [
        row("Return rate", "below 24%", None, None, 0,
            "Needs parcels to finish their journey, and the control group's results."),
        row("Re-attempt success", "above 70%", None, None, 0,
            f"The TMS does not report deliveries. Of {len(past)} bookings with a past date, {len(again)} failed again."),
        row("Middle time from failure to outcome, minutes", "under 120", solved, solved is not None and solved < 120, sum(p.resolved for p in timed)),
        row("Middle time to the first message, minutes (failures from 8 AM to 9 PM)", "within 30", first,
            first is not None and first <= 30, sum(p.contacted for p in timed)),
        row("Cost per rescued parcel, rupees", "below 10", cost, cost is not None and cost < 10, len(rescued)),
    ]


def set_paused(db, on: bool, by: str) -> None:
    log_event(db, "", "", "PILOT_PAUSED" if on else "PILOT_RESUMED", by=by)


def _paused_by_person(db) -> bool:
    last = db.scalars(select(Event.kind).where(Event.kind.in_(["PILOT_PAUSED", "PILOT_RESUMED"]))
                      .order_by(Event.id.desc()).limit(1)).first()
    return last == "PILOT_PAUSED"


def paused() -> bool:
    """Ask before starting a new conversation."""
    with store.session() as db:
        return _paused_by_person(db) or not all(rule["ok"] for rule in stop_rules(db))


def report(db) -> dict:
    """Agent against control for each brand. Every new failure of a side counts, contacted or not. The test page is no pilot customer."""
    everything = load_parcels(db)
    parcels = new_failures(db, [p for p in everything if p.ndr.source != "try"])
    rollout = {brand.name: brand.rollout_percent for brand in db.scalars(select(Brand))}
    brands = []
    for name in sorted({p.ndr.brand for p in parcels} | set(rollout)):
        sides = {}
        for arm in ("agent", "control"):
            group = [p for p in parcels if p.ndr.brand == name and p.ndr.arm == arm]
            # not p.rescued: that needs an agent message, which a control parcel never gets
            sides[arm] = {"parcels": len(group),
                          "rescued": sum(bool(p.confirmed("reattempt")) and not p.returned for p in group),
                          "returned": sum(p.returned for p in group)}
        brands.append({"brand": name, "rollout_percent": rollout.get(name, 100), **sides})
    rules = stop_rules(db, everything)
    return {"brands": brands, "stop_rules": rules, "targets": targets(db, everything),
            "paused": _paused_by_person(db) or not all(rule["ok"] for rule in rules),
            "note": "Only failures since the agent was switched on are counted, without chats from the test page. Control outcomes show only when they are recorded here."}
