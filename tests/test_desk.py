"""The desk's side: sign-in, the parcel list, takeover, masking, the numbers, stop rules and replay."""
import csv
import dataclasses
import io
import json
import sys
import types
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import auth, casefile, clock, demo, followup, pilot, store
from app.agent import turn
from app.api import desk
from app.metrics import metrics
from app.tms.writer import AlreadyDecided
from app.store import Brand, Call, Conversation, Event, Message, ModelCall, Ndr, Tenant, TmsWrite, log_event

KEY = "sk_test_do_not_show_0001"
PHONE = "9876501521"


class FakeTms:
    def __init__(self):
        self.calls, self.down = 0, False

    def get_shipment(self, awb, budget=15):
        self.calls += 1
        if self.down:
            raise RuntimeError(f"boom {KEY}")
        return {"awb": awb, "status": "REATTEMPT_SCHEDULED", "payment_mode": "COD", "opted_out": False,
                "next_attempt": {"date": "2026-12-22", "slot": "morning"},
                "address": {"line1": "12 Lake Road", "city": "Pune", "pincode": "411021"},
                "timeline": [{"at": "2026-12-21T04:00:00.000Z", "event": "DELIVERY_FAILED", "detail": "No answer"}]}


@pytest.fixture
def tms(monkeypatch):
    fake = FakeTms()
    module = types.ModuleType("app.tms.client")
    module.client_for = lambda tenant_id, faults=(): fake
    monkeypatch.setitem(sys.modules, "app.tms.client", module)
    desk._tms_cache.clear()
    return fake


def add_parcel(db, n, *, status=None, channel="web", brand="Kiva", reason="customer_unavailable", city="Pune",
               arm="agent", source="poll", book=False, rto=False, reply=False):
    """One parcel, first seen 60 minutes ago. status None means nobody has started on it."""
    now = clock.now()
    ndr = Ndr(id=f"t1:{n}", tenant_id="t1", awb=f"DLV900000{n:04d}", brand=brand, reason=reason, city=city,
              customer_name=f"Asha {n}", phone=PHONE, line1="12 Lake Road", pincode="411021", cod_amount=499, arm=arm,
              source=source, items=[{"name": "Kurta", "qty": 1}], attempted_at=now - timedelta(hours=3),
              first_seen_at=now - timedelta(minutes=60))
    db.add(ndr)
    db.flush()
    if not status:
        return ndr
    c = Conversation(id=f"c{n}", tenant_id="t1", ndr_id=ndr.id, awb=ndr.awb, status=status, channel=channel,
                     created_at=now - timedelta(minutes=55),
                     resolved_at=now - timedelta(minutes=60 - 10 * n) if status == "resolved" else None)
    db.add(c)
    db.flush()
    db.add(Message(conversation_id=c.id, sender="agent", text="Hello", at=now - timedelta(minutes=55)))
    if reply:
        db.add(Message(conversation_id=c.id, sender="customer", text=f"call me on {PHONE}", at=now - timedelta(minutes=50)))
    for wanted, kind, payload in ((book, "reattempt", {"date": "2026-12-22", "slot": "morning"}), (rto, "rto", {})):
        if wanted:
            db.add(TmsWrite(tenant_id="t1", ndr_id=ndr.id, awb=ndr.awb, conversation_id=c.id, kind=kind,
                            payload=payload, key=f"{kind}-{n}", status="confirmed"))
    return ndr


@pytest.fixture
def seeded(database, fake_clock):
    with store.session() as db:
        db.add(Tenant(id="t1", api_key=KEY, is_ours=True))
        db.flush()
        db.add(Brand(name="Kiva", rollout_percent=80))
        add_parcel(db, 1, status="resolved", reply=True, book=True)
        add_parcel(db, 2, status="resolved", reply=True, book=True, channel="simulated")
        add_parcel(db, 3, status="closed", reply=True, rto=True)
        add_parcel(db, 4, status="desk", city="Chennai", brand="Nilam", reason="bad_address")
        add_parcel(db, 5, status="waiting")
        add_parcel(db, 6, arm="control").first_seen_at = clock.now() - timedelta(hours=4)       # the agent runs since then
        add_parcel(db, 7, status="resolved", channel="eval", book=True, reply=True)
        db.add(ModelCall(conversation_id="c1", model="m", cost_inr=2.0))
        db.add(ModelCall(conversation_id="c7", model="m", cost_inr=99.0))  # eval, must not count
        db.add(Call(conversation_id="c2", carrier="browser", status="done", created_at=clock.now(),
                    ended_at=clock.now() + timedelta(minutes=2), pressed="1"))
        db.add(Event(tenant_id="t1", awb="DLV9000000001", conversation_id="c1", kind="WRITE_UNCLEAR",
                     detail={"kind": "reattempt", "error": f"timeout {PHONE}"}))
        log_event(db, "t1", "DLV9000000004", "SENT_TO_DESK", "c4", reason="bad address")


@pytest.fixture
def app():
    application = FastAPI()
    application.include_router(auth.router)
    application.include_router(desk.router)
    auth._wrong.clear()
    return application


@pytest.fixture
def client(app, seeded, tms):
    web = TestClient(app)
    assert web.post("/api/login", json={"passcode": "second-knock", "name": "Ravi"}).status_code == 200
    return web


def test_sign_in(app, fake_clock, monkeypatch):
    web = TestClient(app)
    assert web.get("/api/me").status_code == 401
    assert web.get("/api/desk/metrics").status_code == 401
    good = web.post("/api/login", json={"passcode": "second-knock", "name": "Ravi"})
    cookie = good.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "secure" not in cookie
    assert web.get("/api/me").json() == {"name": "Ravi"}
    body, signature = web.cookies["desk"].strip('"').split(".")
    forged = TestClient(app, cookies={"desk": f"{body}.{'0' * len(signature)}"})
    assert forged.get("/api/me").status_code == 401
    fake_clock.sleep(13 * 3600)
    assert web.get("/api/me").status_code == 401
    monkeypatch.setattr(auth, "settings", dataclasses.replace(auth.settings, public_url="https://x.example",
                                                              session_secret="a-real-secret"))
    secure = web.post("/api/login", json={"passcode": "second-knock", "name": "Ravi"})
    assert "secure" in secure.headers["set-cookie"].lower()


def test_demo_passcode_and_default_secret(app, fake_clock, monkeypatch):
    web = TestClient(app)
    assert web.get("/api/login").json() == {"demo": "second-knock"}
    monkeypatch.setattr(auth, "settings", dataclasses.replace(auth.settings, show_demo_passcode=False))
    assert web.get("/api/login").json() == {"demo": None}
    for no_secret in ("local-development-only", ""):
        monkeypatch.setattr(auth, "settings", dataclasses.replace(auth.settings, public_url="https://x.example", session_secret=no_secret))
        with pytest.raises(RuntimeError, match="SESSION_SECRET"):
            web.post("/api/login", json={"passcode": "second-knock", "name": "Ravi"})


def test_the_settings_file_works_with_docker():
    lines = (Path(__file__).parent.parent / ".env.example").read_text(encoding="utf-8").splitlines()
    assert not [line for line in lines if "=" in line and not line.startswith("#") and " " in line], "docker keeps a comment as part of the value"


def test_ten_wrong_passcodes_then_wait(app, fake_clock):
    web = TestClient(app)
    wrong = {"passcode": "नहीं", "name": "x"}
    assert [web.post("/api/login", json=wrong).status_code for _ in range(10)] == [401] * 10
    right = {"passcode": "second-knock", "name": "x"}
    assert web.post("/api/login", json=right).status_code == 429
    fake_clock.sleep(601)
    assert web.post("/api/login", json=right).status_code == 200


def test_who_needs_an_answer_comes_first_on_the_desk():
    def row(minutes, reason, at):
        return {"minutes_open": minutes, "desk_reason": reason, "last_message": {"at": f"2026-12-21T{at}+05:30"}}
    rows = [row(5, followup.NO_REPLY_AFTER_CALL, "09:00:00"), row(20, "The customer asked for a person", "09:50:00"),
            row(1, followup.NO_REPLY_NO_CALL, "08:00:00"), row(90, "Damaged", "09:55:00")]
    assert [r["minutes_open"] for r in sorted(rows, key=desk._who_first)] == [20, 90, 1, 5]      # by how long they wait for us


def test_list_filters_and_counts(client):
    body = client.get("/api/desk/parcels").json()
    assert body["total"] == 6 and body["pages"] == 1 and body["brands"] == ["Kiva", "Nilam"]
    assert body["counts"] == {"all": 6, "needs_person": 1, "waiting": 1, "resolved": 3, "closed": 0, "not_messaged": 1}
    assert [row["awb"] for row in client.get("/api/desk/parcels?view=not_messaged").json()["rows"]] == [next(row["awb"] for row in body["rows"] if not row["conversation_id"])]
    assert body["counts"]["resolved"] == client.get("/api/desk/metrics").json()["resolved"]     # a confirmed return is settled too
    control = next(row for row in body["rows"] if row["arm"] == "control")
    assert control["conversation_id"] is None and control["status"] == "not_started"
    assert {row["source"] for row in body["rows"]} == {"poll", "simulated"}

    narrowed = client.get("/api/desk/parcels?brand=Nilam&reason=bad_address&q=chen&view=waiting").json()
    assert narrowed["rows"] == [] and narrowed["counts"]["needs_person"] == 1 and narrowed["counts"]["all"] == 1
    assert client.get("/api/desk/parcels?q=DLV9000000002").json()["rows"][0]["booked"]["slot"] == "morning"
    assert client.get("/api/desk/parcels?q=asha 5").json()["total"] == 1
    assert control["minutes_open"] == 180                   # from the failed delivery, not from our import an hour ago
    assert client.get("/api/desk/parcels?page=2").json()["rows"] == []


def test_a_parcel_closed_by_the_courier_before_we_wrote_is_not_messaged_and_comes_last(client):
    with store.session() as db:
        add_parcel(db, 8).closed_at = clock.now()                  # newer than the open one
    body = client.get("/api/desk/parcels?view=not_messaged").json()
    assert [row["status"] for row in body["rows"]] == ["not_started", "closed_elsewhere"] and body["counts"]["closed"] == 0


def test_conversation_view_masks_and_merges(client, tms):
    body = client.get("/api/desk/conversations/c1").json()
    assert body["parcel"]["phone_masked"] == "******1521"
    assert body["parcel"]["address"]["line1"] == "12 Lake Road"
    assert body["messages"][1]["text"] == "call me on ******1521"
    titles = [entry["title"] for entry in body["timeline"]]
    assert "TMS did not answer, checking the parcel before trying again" in titles
    assert body["timeline"][0]["source"] == "tms"  # the courier's step is the oldest
    assert body["cost_inr"] == 2.12  # 2.00 model + one message at 0.115
    assert body["writes"][0]["status"] == "confirmed"
    client.get("/api/desk/conversations/c1")
    assert tms.calls == 1  # cached, to spare the rate limit


def test_conversation_view_when_tms_is_down(client, tms):
    tms.down = True
    body = client.get("/api/desk/conversations/c1").json()
    assert "TMS_UNAVAILABLE" in [entry["kind"] for entry in body["timeline"]]
    assert KEY not in json.dumps(body)


def test_takeover_reply_and_write(client, monkeypatch):
    sent, written = [], []
    monkeypatch.setattr(turn, "desk_reply", lambda cid, text: sent.append((cid, text)))

    def desk_write(cid, kind, payload):
        written.append(payload)
        return TmsWrite(id=9, tenant_id="t1", awb="DLV9000000004", kind=kind, payload=payload, status="confirmed",
                        attempts=1, by="desk")

    monkeypatch.setattr(turn, "desk_write", desk_write)
    booking = {"kind": "reattempt", "payload": {"date": "2026-12-23", "slot": "evening"}}
    assert client.post("/api/desk/conversations/c4/write", json=booking).status_code == 409
    taken = client.post("/api/desk/conversations/c4/takeover", json={"on": True}).json()
    assert taken == {"human": True, "taken_by": "Ravi", "status": "desk"}
    assert client.post("/api/desk/conversations/c4/write", json=booking).json()["by"] == "desk"
    assert client.post("/api/desk/conversations/c4/reply", json={"text": "Hi"}).status_code == 200
    assert sent == [("c4", "Hi")]

    client.post("/api/desk/conversations/c1/takeover", json={"on": True})
    refused = client.post("/api/desk/conversations/c1/write", json=booking)
    assert refused.status_code == 409 and "replace" in refused.json()["detail"]
    booking["payload"]["replace"] = True
    assert client.post("/api/desk/conversations/c1/write", json=booking).status_code == 200
    assert len(written) == 2 and written[1]["replace"] is True

    handed = client.post("/api/desk/conversations/c4/takeover", json={"on": False}).json()
    assert handed == {"human": False, "taken_by": None, "status": "waiting"}
    timeline = client.get("/api/desk/conversations/c4").json()["timeline"]
    assert [e["detail"] for e in timeline if e["kind"] in ("TAKEN_OVER", "HANDED_BACK")] == ["Ravi"] * 2


def test_refused_writes_are_explained(client, monkeypatch):
    client.post("/api/desk/conversations/c5/takeover", json={"on": True})
    body = {"kind": "reattempt", "payload": {"date": "2026-12-27", "slot": "morning"}}

    def rejected(cid, kind, payload):
        return TmsWrite(id=9, tenant_id="t1", awb="x", kind=kind, payload=payload, status="rejected", error="SUNDAY")

    def decided(cid, kind, payload):
        raise AlreadyDecided("this delivery is already booked or returned")

    monkeypatch.setattr(turn, "desk_write", rejected)
    assert client.post("/api/desk/conversations/c5/write", json=body).json()["error"] == "There are no deliveries on Sunday."
    monkeypatch.setattr(turn, "desk_write", decided)
    refused = client.post("/api/desk/conversations/c5/write", json=body)
    assert refused.status_code == 409 and "already booked" in refused.json()["detail"]
    with store.session() as db:
        db.add(TmsWrite(tenant_id="t1", ndr_id="t1:5", awb="x", kind="reattempt", key="open", status="unclear"))
    assert "still being checked" in client.post("/api/desk/conversations/c5/write", json=body).json()["detail"]


def test_the_list_as_a_sheet_names_no_customer(client):
    with store.session() as db:
        db.get(Ndr, "t1:5").brand = "=cmd()"
        names = [ndr.customer_name for ndr in db.query(Ndr) if ndr.customer_name]
    answer = client.get("/api/desk/parcels.csv")
    lines = answer.text.lstrip("\ufeff").splitlines()
    assert answer.headers["content-type"].startswith("text/csv") and len(lines) == 1 + client.get("/api/desk/parcels").json()["total"]
    assert names and not any(name in answer.text for name in names) and "phone" not in lines[0]
    assert "'=cmd()" in answer.text
    assert len(client.get("/api/desk/parcels.csv?brand=nothing").text.splitlines()) == 1


def test_a_chat_that_a_colleague_takes_over_stands_where_its_wait_puts_it(client):
    now = clock.now()
    with store.session() as db:
        for n, status, waits in ((21, "desk", 40), (22, "waiting", 50)):
            add_parcel(db, n, status=status)
            db.flush()
            db.query(Message).filter(Message.conversation_id == f"c{n}").update({"at": now - timedelta(minutes=waits)})

    def both():
        page = [row["awb"][-2:] for row in client.get("/api/desk/parcels?view=needs_person").json()["rows"]]
        sheet = csv.DictReader(io.StringIO(client.get("/api/desk/parcels.csv?view=needs_person").text.lstrip("\ufeff")))
        assert [row["awb"][-2:] for row in sheet] == page
        return [n for n in page if n in ("21", "22")]

    assert both() == ["21"]
    assert client.post("/api/desk/conversations/c22/takeover", json={"on": True}).status_code == 200    # without a message
    assert both() == ["22", "21"]


def test_the_sheet_has_the_order_of_the_page(client):
    now = clock.now()
    with store.session() as db:
        for n, waits in ((11, 50), (12, 40), (13, 45)):         # who waits longest comes first
            add_parcel(db, n, status="desk")
            db.flush()
            db.query(Message).filter(Message.conversation_id == f"c{n}").update({"at": now - timedelta(minutes=waits)})
        add_parcel(db, 14)
        closed = add_parcel(db, 15)                             # failed last, but the courier has closed it
        closed.attempted_at, closed.closed_at = now - timedelta(minutes=30), now
    first = {}
    for view in ("all", "needs_person", "waiting", "resolved", "closed", "not_messaged"):
        page = [row["awb"] for row in client.get(f"/api/desk/parcels?view={view}").json()["rows"]]
        sheet = list(csv.DictReader(io.StringIO(client.get(f"/api/desk/parcels.csv?view={view}").text.lstrip("\ufeff"))))
        assert [row["awb"] for row in sheet] == page, view
        first[view] = page
    desk = [awb for awb in first["needs_person"] if awb[-2:] in ("11", "12", "13")]
    assert [awb[-2:] for awb in desk] == ["11", "13", "12"]
    assert first["not_messaged"][-1].endswith("15")


def test_no_message_after_stop(client, monkeypatch):
    monkeypatch.setattr(turn, "desk_reply", lambda cid, text: pytest.fail("sent after STOP"))
    with store.session() as db:
        db.get(Conversation, "c5").status = "opted_out"
    assert client.post("/api/desk/conversations/c5/reply", json={"text": "Hi"}).status_code == 409
    with store.session() as db:                         # they wrote again, so the chat is on the desk
        db.get(Conversation, "c5").status = "desk"
        ndr = db.get(store.Ndr, "t1:5")
        db.add(store.OptOut(tenant_id="t1", who=store.identity(ndr.phone, ndr.awb)))
    assert client.post("/api/desk/conversations/c5/reply", json={"text": "Hi"}).status_code == 409


def test_a_lost_answer_counts_once_and_only_when_the_write_went_through(client):
    with store.session() as db:
        for _ in range(50):         # rows from an outage, also for a parcel where nothing went through
            for n in (1, 4):
                db.add(Event(tenant_id="t1", awb=f"DLV900000000{n}", conversation_id=f"c{n}", kind="WRITE_UNCLEAR", detail={"kind": "reattempt"}))
                db.add(Event(tenant_id="t1", awb=f"DLV900000000{n}", conversation_id=f"c{n}", kind="WRITE_CHECKED", detail={"kind": "reattempt", "found": False}))
    with store.session() as db:
        assert metrics(db)["writes"]["answers_lost"] == 1
    kinds = [row["kind"] for row in client.get("/api/desk/conversations/c4").json()["timeline"]]
    assert kinds.count("WRITE_UNCLEAR") == 1 and kinds.count("WRITE_CHECKED") == 1


def test_metrics_by_hand(seeded):
    with store.session() as db:
        m = metrics(db)
    # parcels 1-6 count, 7 is eval. 1-5 were messaged, 1-3 replied, 1 and 2 rescued, 3 returned.
    assert (m["received"], m["contacted"], m["replied"], m["resolved"], m["rescued"]) == (6, 5, 3, 3, 2)
    assert (m["rescued_percent"], m["reached_percent"], m["returned"], m["needs_person"]) == (40.0, 60.0, 1, 1)
    # resolved 130 and 140 minutes after the failed attempt for parcels 1 and 2; parcel 3 has no resolved_at
    assert m["median_minutes_to_resolve"] == 135.0 and m["nine_in_ten_minutes_to_resolve"] == 140.0
    assert m["model_cost_inr"] == 2.0 and m["message_cost_inr"] == 0.58 and m["call_cost_inr"] == 9.2
    assert m["cost_per_rescue_inr"] == 5.89  # (2 + 5 x 0.115 + 2 x 4.6) / 2
    assert m["double_bookings"] == 0 and m["simulated"] == 1
    assert m["writes"] == {"confirmed": 3, "unclear": 0, "rejected": 0, "answers_lost": 1}
    for rows in m["groups"].values():           # every way to split them adds up to the same totals
        assert [sum(row[k] for row in rows) for k in ("contacted", "replied", "rescued", "returned")] == [5, 3, 2, 1]
        assert [row["contacted"] for row in rows] == sorted((row["contacted"] for row in rows), reverse=True)
    assert {"name": "bad_address", "contacted": 1, "replied": 0, "rescued": 0, "returned": 0, "nobody_came": 0} in m["groups"]["reason"]


def test_time_counts_from_the_failed_attempt(seeded):
    # Parcels failed 3 hours before now (07:00 IST, at night), so the first message came 125 minutes after.
    with store.session() as db:
        m = metrics(db)
        assert m["median_minutes_to_first_message"] == 125.0
        assert m["median_minutes_to_first_message_day_failures"] is None and m["test_conversations"] == 1
        db.get(Ndr, "t1:1").attempted_at = clock.now() - timedelta(minutes=80)  # 08:40 IST
    with store.session() as db:
        assert metrics(db)["median_minutes_to_first_message_day_failures"] == 25.0


def test_failures_from_before_the_start_are_not_timed(seeded, client):
    with store.session() as db:
        db.get(Ndr, "t1:6").first_seen_at = clock.now() - timedelta(minutes=60)     # now all failed 2 hours before the start
    with store.session() as db:
        m = metrics(db)
    assert m["median_minutes_to_resolve"] is None and m["median_minutes_to_first_message"] is None
    assert (m["contacted"], m["rescued"]) == (5, 2)         # what we did for them still counts
    assert client.get("/api/desk/pilot").json()["brands"][0]["agent"]["parcels"] == 0


def test_metrics_with_no_data(database, fake_clock):
    with store.session() as db:
        m = metrics(db)
    assert m["received"] == 0 and m["rescued_percent"] is None and m["cost_per_rescue_inr"] is None
    assert m["median_minutes_to_resolve"] is None and not any(m["groups"].values())


def test_pilot_results_and_stop_rules(client, fake_clock):
    body = client.get("/api/desk/pilot").json()
    kiva = body["brands"][0]
    assert kiva["rollout_percent"] == 80 and kiva["agent"] == {"parcels": 4, "rescued": 2, "returned": 1}
    assert kiva["control"] == {"parcels": 1, "rescued": 0, "returned": 0}
    assert body["paused"] is False and all(rule["ok"] for rule in body["stop_rules"])

    assert client.post("/api/desk/pilot", json={"paused": True}).json()["paused"] is True
    assert pilot.paused()
    client.post("/api/desk/pilot", json={"paused": False})
    assert not pilot.paused()

    with store.session() as db:
        db.add(TmsWrite(tenant_id="t1", ndr_id="t1:5", awb="x", kind="reattempt", key="late", status="unclear",
                        created_at=clock.now()))
    assert not pilot.paused()  # not yet 10 minutes old
    fake_clock.sleep(601)
    assert pilot.paused()


def test_rates_wait_for_enough_parcels(database, fake_clock):
    with store.session() as db:
        db.add(Tenant(id="t1", api_key=KEY))
        db.flush()
        add_parcel(db, 1, status="opted_out")
    assert not pilot.paused()
    with store.session() as db:
        for n in range(2, 21):
            add_parcel(db, n, status="opted_out" if n == 2 else "waiting")
    with store.session() as db:
        rule = pilot.stop_rules(db)[1]
    assert rule["value"] == 10.0 and not rule["ok"] and pilot.paused()
    with store.session() as db:
        for ndr in db.scalars(select(Ndr)):
            ndr.source = "try"
    assert not pilot.paused()           # visitors trying STOP on the test page do not stop the pilot
    with store.session() as db:
        assert not any(brand["agent"]["parcels"] for brand in pilot.report(db)["brands"])                # nor are they pilot customers
        assert metrics(db)["contacted"] == 20 and metrics(db)["median_minutes_to_first_message"] is None    # and they say nothing about speed


def test_arm_is_fixed():
    assert pilot.arm_for("DLV1", 100) == "agent" and pilot.arm_for("DLV1", 0) == "control"
    assert pilot.arm_for("DLV1", 50) == pilot.arm_for("DLV1", 50)


def test_replay_and_keep(client, tms, monkeypatch):
    with store.session() as db:
        db.add(Message(conversation_id="c5", sender="customer", text="tomorrow morning", at=clock.now()))
        db.add(Message(conversation_id="c5", sender="agent", text="Booked", at=clock.now()))
    now = [{"text": "tomorrow morning", "replies": ["Booked"], "writes": []}]
    monkeypatch.setattr(turn, "replay", lambda cid: now)
    turns = client.post("/api/desk/conversations/c5/replay").json()["turns"]
    assert turns[0]["same"] is True
    now[0]["replies"] = ["Which day suits you"]
    turns = client.post("/api/desk/conversations/c5/replay").json()["turns"]
    assert turns[0]["same"] is False and turns[0]["then"]["replies"] == ["Booked"]

    case_id = client.post("/api/desk/conversations/c5/keep", json={"name": "Morning"}).json()["id"]
    saved = client.get("/api/desk/cases").json()[0]
    assert saved["id"] == case_id and saved["turns"] == ["tomorrow morning"]
    assert saved["expected"]["status"] == "REATTEMPT_SCHEDULED" and saved["expected"]["pincode"] == "411021"
    assert "Lake Road" not in json.dumps(saved)
    tms.down = True
    assert client.post("/api/desk/conversations/c5/keep", json={"name": "No TMS"}).status_code == 503


def test_on_the_open_demo_a_visitors_settings_go_back_after_an_hour(client, fake_clock, monkeypatch):
    client.put("/api/desk/brands/Kiva", json={"tone": "formal", "languages": ["en"], "rollout_percent": 0})
    client.post("/api/desk/pilot", json={"paused": True})
    kiva = lambda: client.get("/api/desk/brands").json()[0]
    fake_clock.sleep(50 * 60)
    demo.tidy()
    assert kiva()["rollout_percent"] == 0 and client.get("/api/desk/pilot").json()["paused"]
    fake_clock.sleep(15 * 60)
    monkeypatch.setattr(demo, "settings", dataclasses.replace(demo.settings, show_demo_passcode=False))      # a real desk keeps its settings
    demo.tidy()
    assert kiva()["rollout_percent"] == 0 and kiva()["resets_after"] is None
    monkeypatch.setattr(demo, "settings", dataclasses.replace(demo.settings, show_demo_passcode=True))
    demo.tidy()
    assert {key: kiva()[key] for key in kiva()["defaults"]} == kiva()["defaults"] and kiva()["resets_after"] == 60
    assert not client.get("/api/desk/pilot").json()["paused"]


def test_brands(client):
    assert [b["name"] for b in client.get("/api/desk/brands").json()] == ["Kiva", "Nilam"]
    saved = client.put("/api/desk/brands/Kiva", json={"tone": "formal", "rollout_percent": 50}).json()
    assert saved["defaults"]["rollout_percent"] == 100 and saved["defaults"]["languages"] == ["en", "hinglish", "hi", "ta"]
    assert saved["tone"] == "formal" and saved["rollout_percent"] == 50 and saved["calls_enabled"] is True
    assert client.put("/api/desk/brands/Kiva", json={"rollout_percent": 101}).status_code == 422
    assert client.put("/api/desk/brands/Nobody", json={}).status_code == 404


def test_no_key_or_phone_in_any_response(client, monkeypatch):
    monkeypatch.setattr(turn, "replay", lambda cid: [{"text": f"my number is +91 {PHONE}", "replies": [], "writes": []}])
    client.post("/api/desk/conversations/c1/keep", json={"name": "Phone"})
    urls = ["/api/desk/parcels", "/api/desk/conversations/c1", "/api/desk/metrics", "/api/desk/brands",
            "/api/desk/pilot", "/api/desk/evals", "/api/desk/cases", "/api/me"]
    responses = [client.get(url) for url in urls] + [client.post("/api/desk/conversations/c1/replay")]
    for response in responses:
        assert response.status_code == 200
        assert PHONE not in response.text and KEY not in response.text, response.url


@pytest.mark.parametrize("kind, payload", [
    ("reattempt", {}), ("reattempt", {"date": "2026-12-23"}), ("reattempt", {"date": "2026-12-23", "slot": " "}),
    ("reattempt", {"date": {"a": 1}, "slot": "evening"}), ("address", {"line1": "12 MG Road"}),
    ("address", {"line1": "12 MG Road", "pincode": "411021", "landmark": ["x"]})])
def test_an_incomplete_change_is_refused_and_never_saved(client, kind, payload):
    client.post("/api/desk/conversations/c4/takeover", json={"on": True})
    before = count_writes()
    assert client.post("/api/desk/conversations/c4/write", json={"kind": kind, "payload": payload}).status_code == 422
    assert count_writes() == before


def count_writes():
    with store.session() as db:
        return len(db.query(TmsWrite).all())
