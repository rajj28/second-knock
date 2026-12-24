"""Polling, the webhook, and who gets messaged first."""
import dataclasses
import hashlib
import threading
from datetime import timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import clock, intake, pilot, store
from app.api import webhook
from app.store import Brand, Conversation, Event, Ndr, OptOut
from app.tms import client as tms
from tests.fake_tms import FakeTms


@pytest.fixture
def world(fake_clock, database, monkeypatch):
    tms.reset_caches()
    fake = FakeTms()
    settings = dataclasses.replace(intake.settings, tms_api_key="key-ours", webhook_secret="s3cret")
    monkeypatch.setattr(intake, "settings", settings)
    monkeypatch.setattr(webhook, "settings", settings)
    monkeypatch.setattr(tms, "default_transport", fake.transport())

    def start(ndr_id, channel="web", faults=(), we_write_first=False):
        assert we_write_first
        with store.session() as db:
            ndr = db.get(Ndr, ndr_id)
            db.add(Conversation(tenant_id=ndr.tenant_id, ndr_id=ndr.id, awb=ndr.awb))
        return "id", []

    monkeypatch.setattr(intake.turn, "start", start)
    yield fake
    tms.reset_caches()


def ago(**time):
    return (clock.now() - timedelta(**time)).isoformat()


def all_of(column):
    with store.session() as db:
        return list(db.scalars(select(column)))


def web():
    app = FastAPI()
    app.include_router(webhook.router)
    return TestClient(app)


def test_save_updates_the_same_row_and_logs_once(world):
    row = world.add_ndr(brand="Mamaearth")
    tenant = intake.our_tenant()
    for attempt, source in ((1, "poll"), (2, "webhook")):
        with store.session() as db:
            ndr = intake.save_ndr(db, tenant, {**row, "attempt_no": attempt}, source)
    assert (ndr.id, ndr.attempt_no, ndr.source, ndr.arm) == (f"{tenant}:{row['ndr_id']}", 2, "poll", "agent")
    assert ndr.attempted_at.tzinfo and ndr.pincode == "400013"
    assert all_of(Brand.name) == ["Mamaearth"] and all_of(Event.kind) == ["NDR_RECEIVED"]


def test_rollout_percent_sets_the_arm(world):
    with store.session() as db:
        db.add(Brand(name="Plum", rollout_percent=0))
    world.add_ndr()
    assert intake.poll() == 1
    assert all_of(Ndr.arm) == ["control"] and intake.start_waiting() == 0


def test_poll_counts_new_rows_and_marks_closed_ones(world, fake_clock):
    rows = [world.add_ndr() for _ in range(60)]
    assert intake.poll() == 60
    fake_clock.sleep(3600)
    world.ndrs[rows[0]["ndr_id"]]["status"] = "closed"
    world.add_ndr()
    assert intake.poll() == 1
    with store.session() as db:
        closed = db.scalars(select(Ndr.awb).where(Ndr.closed_at.is_not(None))).all()
    assert closed == [rows[0]["awb"]]


def test_most_polls_read_only_the_newest_pages(world, fake_clock):
    for _ in range(230):
        world.add_ndr()
    assert intake.poll() == 230
    fake_clock.sleep(300)
    world.requests.clear()
    new = [world.add_ndr()["awb"] for _ in range(3)]
    assert intake.poll() == 3 and set(new) <= set(all_of(Ndr.awb))
    assert len(world.requests) == 3                 # the count, the page with the new ones, one page we know


def test_starts_only_recent_newest_first_and_a_few_at_a_time(world):
    old = world.add_ndr(attempted_at=ago(hours=15))
    recent = [world.add_ndr(attempted_at=ago(hours=n)) for n in (5, 1, 3)]
    intake.poll()
    assert intake.start_waiting(limit=2) == 2
    assert all_of(Conversation.awb) == [recent[1]["awb"], recent[2]["awb"]]
    assert intake.start_waiting() == 1 and intake.start_waiting() == 0
    assert old["awb"] not in all_of(Conversation.awb)


@pytest.mark.parametrize("hours,started", [(-3, 0), (-2, 1), (10, 1), (11, 0)])
def test_quiet_hours(world, fake_clock, hours, started):
    fake_clock.time += timedelta(hours=hours)          # from 10:00 in India
    world.add_ndr()
    intake.poll()
    assert intake.start_waiting() == started


def test_opted_out_people_are_skipped(world):
    by_phone = world.add_ndr()
    by_parcel = world.add_ndr(customer={"name": "B", "phone": "9111111111"})
    intake.poll()
    tenant = intake.our_tenant()
    with store.session() as db:
        db.add(OptOut(tenant_id=tenant, who=hashlib.sha256(by_phone["customer"]["phone"].encode()).hexdigest()))
        db.add(OptOut(tenant_id=tenant, who=by_parcel["awb"]))
    assert intake.start_waiting() == 0


def test_nothing_starts_while_the_pilot_is_paused(world):
    world.add_ndr()
    intake.poll()
    with store.session() as db:
        pilot.set_paused(db, True, "Meera")
    assert intake.start_waiting() == 0
    with store.session() as db:
        pilot.set_paused(db, False, "Meera")
    assert intake.start_waiting() == 1


@pytest.mark.parametrize("source,started", [("poll", 1), ("webhook", 1), ("try", 0), ("eval", 0)])
def test_only_polled_and_webhook_parcels_are_started(world, source, started):
    row = world.add_ndr()
    with store.session() as db:
        intake.save_ndr(db, intake.our_tenant(), row, source)
    assert intake.start_waiting() == started


def test_one_failure_does_not_stop_the_rest(world, monkeypatch):
    good = intake.turn.start
    bad = world.add_ndr(attempted_at=ago(minutes=1))
    world.add_ndr()
    intake.poll()

    def start(ndr_id, channel, we_write_first):
        if ndr_id.endswith(bad["ndr_id"]):
            raise RuntimeError("boom")
        return good(ndr_id, channel, we_write_first=we_write_first)

    monkeypatch.setattr(intake.turn, "start", start)
    assert intake.start_waiting() == 1


@pytest.mark.parametrize("wrap", [None, "data", "ndr", "event"])
def test_webhook_reads_the_ndr_from_the_tms(world, wrap):
    awb = world.add_ndr()["awb"]
    hint = {"awb": awb, "reason_code": "MADE_UP"}
    reply = web().post("/api/webhooks/tms/s3cret", json={wrap: hint} if wrap else hint)
    assert reply.status_code == 202
    assert all_of(Ndr.reason) == ["CUSTOMER_NOT_REACHABLE"] and all_of(Ndr.source) == ["webhook"]


def test_webhook_ignores_what_it_cannot_use(world):
    client = web()
    assert client.post("/api/webhooks/tms/wrong", json={"awb": "X"}).status_code == 404
    for body in (b"not json", b"[1]", b'{"awb": 5}', b'{"awb": "UNKNOWN"}'):
        assert client.post("/api/webhooks/tms/s3cret", content=body).status_code == 202
    world.chaos(seed=1, rate=1, faults=("server_error",))
    assert client.post("/api/webhooks/tms/s3cret", json={"awb": "X"}).status_code == 202
    assert all_of(Ndr.id) == []


def test_webhook_and_poll_together_make_one_row_and_one_conversation(world):
    awb = world.add_ndr()["awb"]

    def both():
        web().post("/api/webhooks/tms/s3cret", json={"awb": awb})
        intake.start_waiting()

    def polled():
        intake.poll()
        intake.start_waiting()

    threads = [threading.Thread(target=run) for run in (both, polled, both, polled)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(all_of(Ndr.id)) == 1 and len(all_of(Conversation.id)) == 1
    assert all_of(Event.kind) == ["NDR_RECEIVED"]
