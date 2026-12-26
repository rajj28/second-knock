"""Exactly-once writes, under every way the TMS can fail."""
import random
import threading
import time
from collections import Counter

import httpx
import pytest
from sqlalchemy import select

from app import store
from app.store import Conversation, Event, Ndr, TmsWrite
from app.tms import client as tms
from app.tms import writer
from tests.fake_tms import FAULTS, FakeTms

DAY = {"date": "2026-12-23", "slot": "morning"}
PAYLOADS = {"reattempt": DAY, "prepaid": {}, "opt_out": {}, "rto": {"reason": "Customer refused"},
            "address": {"line1": "44 Hill Street", "landmark": "Near school", "city": "Pune", "pincode": "411021"}}
ACTION = {"reattempt": "REATTEMPT_SCHEDULED", "address": "ADDRESS_UPDATED", "prepaid": "PAYMENT_LINK_SENT",
          "rto": "RTO_CONFIRMED", "opt_out": "CUSTOMER_OPTED_OUT"}


@pytest.fixture
def world(fake_clock, database, monkeypatch):
    tms.reset_caches()
    fake = FakeTms()
    monkeypatch.setattr(tms, "default_transport", fake.transport())
    with store.session() as db:
        db.add(store.Tenant(id="t1", api_key="key-a"))
    yield fake
    tms.reset_caches()


def conversation_for(fake) -> Conversation:
    row = fake.add_ndr()
    with store.session() as db:
        ndr = Ndr(id=f"t1:{row['ndr_id']}", tenant_id="t1", awb=row["awb"], brand="Plum", reason="X")
        db.add(ndr)
        db.flush()
        conversation = Conversation(tenant_id="t1", ndr_id=ndr.id, awb=ndr.awb)
        db.add(conversation)
    return conversation


def plan(conversation, kind, payload=None) -> int:
    with store.session() as db:
        return writer.plan(db, conversation, kind, PAYLOADS[kind] if payload is None else payload).id


def write_of(write_id) -> TmsWrite:
    with store.session() as db:
        return db.get(TmsWrite, write_id)


def events(conversation) -> list[str]:
    with store.session() as db:
        return list(db.scalars(select(Event.kind).where(Event.conversation_id == conversation.id).order_by(Event.id)))


def posts(fake) -> int:
    return sum(method == "POST" for method, _ in fake.requests)


@pytest.mark.parametrize("kind", PAYLOADS)
def test_clean_write_is_confirmed(world, kind):
    conversation = conversation_for(world)
    write = writer.send(plan(conversation, kind))
    assert (write.status, write.attempts) == ("confirmed", 1)
    assert world.events(conversation.awb).count(ACTION[kind]) == 1
    assert events(conversation) == ["WRITE_PLANNED", "WRITE_CONFIRMED"]


@pytest.mark.parametrize("kind", PAYLOADS)
@pytest.mark.parametrize("fault", ["lost_answer", "lost_answer_forget_key", "reset", "error_after_write"])
def test_lost_answer_is_checked_not_resent(world, kind, fault):
    conversation = conversation_for(world)
    world.fail(fault, on="POST")
    assert writer.send(plan(conversation, kind)).status == "confirmed"
    assert posts(world) == 1 and world.events(conversation.awb).count(ACTION[kind]) == 1
    assert events(conversation) == ["WRITE_PLANNED", "WRITE_UNCLEAR", "WRITE_CHECKED", "WRITE_CONFIRMED"]


@pytest.mark.parametrize("fault", ["server_error", "rate_limited", "connect_error"])
def test_write_that_did_not_happen_is_sent_again_with_the_same_key(world, fault):
    conversation = conversation_for(world)
    world.fail(fault, on="POST")
    write = writer.send(plan(conversation, "reattempt"))
    assert write.status == "confirmed" and len(world.bookings(conversation.awb)) == 1
    assert list(world.keys) == [write.key]


def test_no_second_post_until_the_parcel_has_been_read(world):
    conversation = conversation_for(world)
    write_id = plan(conversation, "reattempt")
    tms.client_for("t1").get_shipment(conversation.awb)     # just read, so the send goes straight out
    world.fail("lost_answer_forget_key", on="POST")
    world.fail(*["server_error"] * 100, on="GET")
    assert writer.send(write_id).status == "unclear"
    assert posts(world) == 1
    world.chaos(seed=0, rate=0)
    world.faults.clear()
    assert writer.send(write_id).status == "confirmed"
    assert posts(world) == 1 and len(world.bookings(conversation.awb)) == 1


def test_only_requests_that_left_us_count_as_sent(world):
    """A judge reads "sent 2 times" as two bookings, so a try that waited for our own limit must not count."""
    conversation = conversation_for(world)
    limiter = tms.client_for("t1").limiter
    write_id = plan(conversation, "prepaid")
    while limiter.acquire(False, 0):        # use up this minute's requests
        pass
    write = writer.send(write_id, budget=5)
    assert (write.status, write.attempts, posts(world)) == ("planned", 0, 0)
    write = writer.send(write_id, budget=90)
    assert (write.status, write.attempts, posts(world)) == ("confirmed", 1, 1)


def test_stops_at_the_time_budget_and_finishes_later(world, fake_clock):
    conversation = conversation_for(world)
    write_id = plan(conversation, "reattempt")
    world.chaos(seed=1, rate=1, faults=("server_error",))
    start = fake_clock.monotonic()
    assert writer.send(write_id, budget=20).status == "planned"     # could not read, so nothing was sent
    assert fake_clock.monotonic() - start <= 21 and posts(world) == 0
    assert writer.finish_unsettled() == 0     # younger than 30 s
    world.chaos(seed=1, rate=0)
    fake_clock.sleep(60)
    writer.finish_unsettled()
    assert write_of(write_id).status == "confirmed" and len(world.bookings(conversation.awb)) == 1


def test_a_long_outage_is_logged_once(world, fake_clock):
    """The sandbox refused every write for a day, and each parcel got a line for every try."""
    conversation = conversation_for(world)
    write_id = plan(conversation, "reattempt")
    for _ in range(60):
        world.fail("server_error", on="POST")
    writer.send(write_id, budget=20)
    for _ in range(3):
        fake_clock.sleep(60)
        writer.finish_unsettled()
    tried = write_of(write_id).attempts
    assert tried > 3 and write_of(write_id).status == "unclear"
    assert events(conversation) == ["WRITE_PLANNED", "WRITE_UNCLEAR", "WRITE_CHECKED"]


def test_fresh_rows_are_left_to_their_caller(world):
    plan(conversation_for(world), "reattempt")
    assert writer.finish_unsettled() == 0 and posts(world) == 0


def test_wrong_reply_is_not_believed(world):
    conversation = conversation_for(world)
    write_id = plan(conversation, "reattempt")
    other = {"awb": "SOMEONE-ELSE", "next_attempt": DAY}
    world.keys[write_of(write_id).key] = other
    assert writer.send(write_id).status == "unclear"
    assert world.bookings(conversation.awb) == []


def test_same_decision_is_one_row_and_one_booking(world):
    conversation = conversation_for(world)
    first = plan(conversation, "reattempt")
    assert plan(conversation, "reattempt", {**DAY, "note": "gate 2"}) == first
    writer.send(first)
    assert plan(conversation, "reattempt") == first
    assert writer.send(first).status == "confirmed" and posts(world) == 1


def test_a_second_booking_or_booking_after_return_is_blocked(world):
    booked = conversation_for(world)
    writer.send(plan(booked, "reattempt"))
    with pytest.raises(writer.AlreadyDecided):
        plan(booked, "reattempt", {"date": "2026-12-24", "slot": "evening"})
    assert writer.send(plan(booked, "rto")).status == "confirmed"       # cancelling afterwards is allowed
    returned = conversation_for(world)
    writer.send(plan(returned, "rto"))
    with pytest.raises(writer.AlreadyDecided):
        plan(returned, "reattempt")
    assert world.bookings(returned.awb) == []


def test_newer_decision_replaces_an_unsent_one(world):
    conversation = conversation_for(world)
    old = plan(conversation, "reattempt")
    new = plan(conversation, "rto")
    assert write_of(old).status == "superseded"
    assert writer.send(old).status == "superseded" and writer.send(new).status == "confirmed"
    assert world.bookings(conversation.awb) == []


def test_address_a_b_a_is_written_each_time(world):
    conversation = conversation_for(world)
    a, b = PAYLOADS["address"], {**PAYLOADS["address"], "line1": "9 Canal Road"}
    writes = [writer.send(plan(conversation, "address", payload)) for payload in (a, b, a)]
    assert [w.status for w in writes] == ["confirmed"] * 3 and len({w.key for w in writes}) == 3
    assert world.shipments[conversation.awb]["address"]["line1"] == a["line1"]


def test_old_unclear_address_never_overwrites_a_newer_one(world):
    conversation = conversation_for(world)
    old = plan(conversation, "address")
    world.fail("server_error", on="POST")
    world.fail(*["server_error"] * 100, on="GET")
    assert writer.send(old).status == "unclear"
    world.faults.clear()
    newer = {**PAYLOADS["address"], "line1": "9 Canal Road"}
    writer.send(plan(conversation, "address", newer))
    assert writer.send(old).status == "superseded"
    assert world.shipments[conversation.awb]["address"]["line1"] == "9 Canal Road"


def test_keys_are_never_shared_between_parcels(world):
    keys = []
    for conversation in (conversation_for(world), conversation_for(world)):
        keys.append(writer.send(plan(conversation, "reattempt")).key)
        assert len(world.bookings(conversation.awb)) == 1
    assert len(set(keys)) == 2


def test_after_opt_out_writes_are_rejected_but_opting_out_again_is_fine(world):
    conversation = conversation_for(world)
    writer.send(plan(conversation, "opt_out"))
    write = writer.send(plan(conversation, "reattempt"))
    assert (write.status, write.error) == ("rejected", "OPTED_OUT")
    assert events(conversation)[-1] == "WRITE_REJECTED"
    other = conversation_for(world)
    world.shipments[other.awb]["opted_out"] = True
    assert writer.send(plan(other, "opt_out")).status == "confirmed"


@pytest.mark.parametrize("kind,payload,code", [
    ("reattempt", {"date": "2026-12-20", "slot": "morning"}, "BAD_DATE"),
    ("reattempt", {"date": "2026-12-23", "slot": "night"}, "BAD_SLOT"),
    ("address", {"line1": "B-17", "landmark": "", "city": "Pune", "pincode": "411021"}, "BAD_ADDRESS"),
    ("address", {"line1": "44 Hill Street", "landmark": "", "city": "", "pincode": "744101"}, "NOT_SERVICEABLE")])
def test_refusals_are_rejected_once_and_can_be_planned_again(world, kind, payload, code):
    conversation = conversation_for(world)
    first = plan(conversation, kind, payload)
    write = writer.send(first)
    assert (write.status, write.error, posts(world)) == ("rejected", code, 1)
    assert plan(conversation, kind, payload) != first


def test_two_threads_sending_one_write_post_once(world, monkeypatch):
    conversation = conversation_for(world)
    write_id = plan(conversation, "reattempt")
    inner = world.transport()

    def slow(request):
        time.sleep(0.05)
        return inner.handle_request(request)

    monkeypatch.setattr(tms, "default_transport", httpx.MockTransport(slow))
    results = []
    threads = [threading.Thread(target=lambda: results.append(writer.send(write_id).status)) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results == ["confirmed", "confirmed"] and posts(world) == 1


def booked_elsewhere(world, conversation, **change):
    world.shipments[conversation.awb].update(change)


@pytest.mark.parametrize("kind,change,status,error", [
    ("reattempt", {"next_attempt": DAY}, "confirmed", None),
    ("rto", {"status": "RTO_CONFIRMED"}, "confirmed", None),
    ("reattempt", {"next_attempt": {"date": "2026-12-24", "slot": "evening"}}, "rejected", "ALREADY_BOOKED"),
    ("rto", {"next_attempt": {"date": "2026-12-24", "slot": "evening"}}, "rejected", "ALREADY_BOOKED"),
    ("reattempt", {"status": "RTO_CONFIRMED"}, "rejected", "ALREADY_RETURNED"),
    ("reattempt", {"status": "RTO_CONFIRMED", "next_attempt": DAY}, "rejected", "ALREADY_RETURNED"),
    ("reattempt", {"opted_out": True}, "rejected", "OPTED_OUT")])
def test_parcel_is_read_before_the_first_booking_or_return(world, kind, change, status, error):
    conversation = conversation_for(world)
    booked_elsewhere(world, conversation, **change)
    write = writer.send(plan(conversation, kind))
    assert (write.status, write.error, posts(world)) == (status, error, 0)
    assert write.reply["awb"] == conversation.awb


def test_an_old_booking_date_does_not_block_a_new_one(world):
    conversation = conversation_for(world)
    booked_elsewhere(world, conversation, next_attempt={"date": "2026-12-19", "slot": "morning"})
    assert writer.send(plan(conversation, "reattempt")).status == "confirmed"


def test_a_recent_read_or_reply_is_not_read_again(world, fake_clock):
    conversation = conversation_for(world)
    writer.send(plan(conversation, "address"))              # its reply is a fresh copy of the parcel
    writer.send(plan(conversation, "reattempt"))
    assert [method for method, _ in world.requests] == ["POST", "POST"]
    old = conversation_for(world)
    tms.client_for("t1").get_shipment(old.awb)
    fake_clock.sleep(61)
    writer.send(plan(old, "reattempt"))
    assert [method for method, _ in world.requests][2:] == ["GET", "GET", "POST"]


def test_never_posts_a_booking_without_a_read(world):
    conversation = conversation_for(world)
    world.fail(*["server_error"] * 100, on="GET")
    assert writer.send(plan(conversation, "reattempt")).status == "planned"
    assert posts(world) == 0


def test_only_a_person_can_replace_a_booking(world):
    conversation = conversation_for(world)
    first = plan(conversation, "reattempt")
    writer.send(first)
    later = {"date": "2026-12-24", "slot": "evening"}
    with store.session() as db:
        with pytest.raises(ValueError, match="only a person"):
            writer.plan(db, conversation, "reattempt", later, replace=True)
    second = replace(conversation, later)
    assert write_of(first).status == "superseded"
    assert writer.send(second).status == "confirmed"
    assert world.shipments[conversation.awb]["next_attempt"] == later
    third = replace(conversation, DAY)                      # back to the first day: a new key, a real write
    assert writer.send(third).status == "confirmed" and world.shipments[conversation.awb]["next_attempt"] == DAY


def replace(conversation, payload) -> int:
    with store.session() as db:
        return writer.plan(db, conversation, "reattempt", payload, by="desk", replace=True).id


def test_replace_waits_for_an_unclear_booking(world):
    conversation = conversation_for(world)
    tms.client_for("t1").get_shipment(conversation.awb)
    world.fail("lost_answer", on="POST")
    world.fail(*["server_error"] * 100, on="GET")
    writer.send(plan(conversation, "reattempt"))
    with pytest.raises(writer.AlreadyDecided):
        replace(conversation, {"date": "2026-12-24", "slot": "evening"})


@pytest.mark.parametrize("change,error", [({"status": "RTO_CONFIRMED"}, "ALREADY_RETURNED"),
                                          ({"opted_out": True}, "OPTED_OUT"), ({}, "BAD_DATE")])
def test_a_refused_replacement_leaves_the_earlier_booking(world, fake_clock, change, error):
    conversation = conversation_for(world)
    first = plan(conversation, "reattempt")
    writer.send(first)
    booked_elsewhere(world, conversation, **change)
    fake_clock.sleep(61)
    day = "2026-12-30" if error == "BAD_DATE" else "2026-12-24"
    write = writer.send(replace(conversation, {"date": day, "slot": "evening"}))
    assert (write.status, write.error) == ("rejected", error)
    assert write_of(first).status == "confirmed"


def test_600_random_fault_runs(fake_clock, monkeypatch):
    store.open_db(":memory:")           # one thread here, and 600 runs on disk would be slow
    with store.session() as db:
        db.add(store.Tenant(id="t1", api_key="key-a"))
    seen = Counter()
    for seed in range(600):
        tms.reset_caches()
        fake = FakeTms()
        monkeypatch.setattr(tms, "default_transport", fake.transport())
        dice = random.Random(seed)
        kind = list(PAYLOADS)[seed % 5]
        with store.session() as db:
            row = fake.add_ndr(awb=f"RUN{seed}", ndr_id=f"RUN{seed}")
            db.add(Ndr(id=f"t1:RUN{seed}", tenant_id="t1", awb=row["awb"], brand="Plum", reason="X"))
            db.flush()
            conversation = Conversation(tenant_id="t1", ndr_id=f"t1:RUN{seed}", awb=row["awb"])
            db.add(conversation)
        fake.chaos(seed, rate=dice.choice((0.2, 0.5, 0.8)), faults=FAULTS)
        write_id = plan(conversation, kind)
        write = writer.send(write_id)
        for turn in range(6):
            assert len(fake.bookings(row["awb"])) <= 1, seed
            if write.status != "unclear" and write.status != "planned":
                break
            fake_clock.sleep(60)
            if turn >= 2:
                fake.chaos(seed, rate=0)        # the TMS recovers
            assert plan(conversation, kind) == write_id     # the customer says yes again
            write = writer.send(write_id)
        fake_clock.sleep(1)

        assert write.status == "confirmed", (seed, write.status, write.error)
        assert fake.events(row["awb"]).count(ACTION[kind]) == 1, seed
        assert len(fake.bookings(row["awb"])) == (kind == "reattempt"), seed
        assert writer._applied(write, fake.shipments[row["awb"]]), seed
        seen.update(method for method, _ in fake.requests)
        seen["unclear"] += events(conversation).count("WRITE_UNCLEAR") > 0
    assert seen["unclear"] > 100        # the faults really did hit the writes


def test_one_broken_row_does_not_hold_up_the_others(world, fake_clock):
    broken, good = conversation_for(world), conversation_for(world)
    with store.session() as db:
        writer.plan(db, broken, "reattempt", {}, by="desk")
    write_id = plan(good, "reattempt")
    fake_clock.sleep(60)
    assert writer.finish_unsettled() == 1
    assert write_of(write_id).status == "confirmed" and len(world.bookings(good.awb)) == 1
