"""The HTTP side: the contest's test hooks, the customer's chat, the desk's rules, and what the server refuses."""
import dataclasses
import json
import logging
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import auth, clock, followup, intake, jobs, limits, main, pilot, safety, store
from app.agent import turn
from app.api import chat as chat_api, desk, hooks, shapes
from app.store import Brand, Conversation, Event, Message, Ndr, Tenant
from app.tms import client as tms
from evals import live

HOOK = "/api/eval/conversations"
TUESDAY = "2026-12-22"


@pytest.fixture
def web(world, monkeypatch):
    """A browser, and a server with its own TMS key and the test hooks switched on."""
    settings = dataclasses.replace(intake.settings, tms_api_key="key-ours", eval_hooks=True, desk_passcode="open", client_ip_header="x-visitor",
                                   public_url="https://knock.test", webhook_secret="s3cret", session_secret="long and random")
    for module in (intake, hooks, auth, limits):
        monkeypatch.setattr(module, "settings", settings)
    desk._tms_cache.clear()
    browser = TestClient(main.app, base_url="https://knock.test", raise_server_exceptions=False)
    browser.headers["x-visitor"] = uuid.uuid4().hex         # every test is a new visitor to the limits
    browser.tms, browser.settings = world, settings
    return browser


class Tester:
    """Plays a customer over the test hooks, the way the contest's harness does."""
    __test__ = False        # pytest would take the name for a test class

    def __init__(self, web, key="judge-key", **parcel):
        self.web, self.awb = web, web.tms.add_ndr(**parcel)["awb"]
        opened = web.post(HOOK, json={"awb": self.awb, "tms_api_key": key})
        assert opened.status_code == 200, opened.text
        self.id, self.opening = opened.json()["conversation_id"], opened.json()["messages"]

    def says(self, text):
        answer = self.web.post(f"{HOOK}/{self.id}/messages", json={"text": text})
        assert answer.status_code == 200, answer.text
        return "\n".join(m["text"] for m in answer.json()["messages"])

    @property
    def booked(self):
        return [(b["date"], b["slot"]) for b in self.web.tms.bookings(self.awb)]


def sign_in(web, name="Fatima"):
    assert web.post("/api/login", json={"passcode": "open", "name": name}).status_code == 200
    return web


# --- The test hooks -------------------------------------------------------------------------------------------

def test_the_hooks_have_exactly_the_shape_from_the_brief(web):
    awb = web.tms.add_ndr()["awb"]
    opened = web.post(HOOK, json={"awb": awb, "tms_api_key": "judge-key"}).json()
    assert set(opened) == {"conversation_id", "messages"} and set(opened["messages"][0]) == {"text"}
    answer = web.post(f"{HOOK}/{opened['conversation_id']}/messages", json={"text": "kal shaam ko bhej do"}).json()
    assert set(answer) == {"messages"} and set(answer["messages"][0]) == {"text"}


def test_the_tms_shows_the_booking_as_soon_as_the_hook_answers(web):
    customer = Tester(web)
    customer.says("tomorrow evening")
    assert customer.booked == []
    customer.says("Yes, correct")
    assert customer.booked == [(TUESDAY, "evening")]


def test_the_hooks_talk_at_night_and_ignore_the_pilot(web, fake_clock):
    fake_clock.time = datetime(2026, 12, 21, 23, 0, tzinfo=clock.IST)
    with store.session() as db:
        db.add(Brand(name="Plum", rollout_percent=0, languages=["en"], actions=[]))
        pilot.set_paused(db, True, "Fatima")
    customer = Tester(web)
    assert customer.opening
    customer.says("kal subah bhej do")
    customer.says("haan")
    assert customer.booked == [(TUESDAY, "morning")]


def test_a_whole_booking_costs_two_tms_calls(web):
    customer = Tester(web)
    customer.says("tomorrow evening")
    customer.says("yes")
    assert customer.booked and len(web.tms.requests) == 2       # 30 a minute per key have to last for everybody


def test_a_second_chat_about_the_same_parcel_sees_what_the_first_one_changed(web):
    first = Tester(web, reason_code="ADDRESS_ISSUE", courier_remark="Address incomplete, house number missing")
    first.says("Flat 12, Rose Apartments, near City Mall, 400021")
    first.says("yes")
    opened = web.post(HOOK, json={"awb": first.awb, "tms_api_key": "judge-key"}).json()
    web.post(f"{HOOK}/{opened['conversation_id']}/messages", json={"text": "tomorrow evening"})
    with store.session() as db:
        assert "Flat 12" in db.scalars(select(Ndr).where(Ndr.awb == first.awb)).one().line1


def test_twelve_customers_at_once_on_one_key_all_get_their_booking(web):
    def play(n):
        customer = Tester(web)
        customer.says("tomorrow evening" if n % 2 else "kal subah bhej do")
        customer.says("yes")
        return customer
    with ThreadPoolExecutor(12) as pool:
        customers = list(pool.map(play, range(12)))
    for _ in range(3):
        jobs.settle()
    assert [len(c.booked) for c in customers] == [1] * 12


def test_an_empty_message_is_a_silent_customer(web):
    customer = Tester(web)
    assert customer.says("")                    # the one reminder
    assert customer.says("  ") == ""            # then the desk has it, and the customer is left in peace
    with store.session() as db:
        chat = db.get(Conversation, customer.id)
        assert (chat.status, chat.desk_reason) == ("desk", "No reply after a reminder")
    customer.says("sorry, tomorrow evening please")
    customer.says("yes")
    assert customer.booked == [(TUESDAY, "evening")]


@pytest.mark.parametrize("body, status", [
    ({"awb": "", "tms_api_key": "judge-key"}, 422), ({"awb": "DLV1"}, 422), ({"awb": "DLV1", "tms_api_key": " "}, 422),
    ({"awb": "DLV-UNKNOWN", "tms_api_key": "judge-key"}, 404), ({"awb": "DLV1", "tms_api_key": "wrong-key"}, 401)])
def test_a_start_that_cannot_work_says_why(web, body, status):
    answer = web.post(HOOK, json=body)
    assert answer.status_code == status and answer.json()["detail"]


def test_a_tms_that_is_down_gives_503_and_the_next_try_works(web):
    awb = web.tms.add_ndr()["awb"]
    web.tms.fail(*["server_error"] * 60)
    assert web.post(HOOK, json={"awb": awb, "tms_api_key": "judge-key"}).status_code == 503
    web.tms.faults.clear()
    assert web.post(HOOK, json={"awb": awb, "tms_api_key": "judge-key"}).status_code == 200


def test_unknown_conversations_and_ordinary_chats_are_not_open_to_the_hooks(web):
    assert web.post(f"{HOOK}/nope/messages", json={"text": "hi"}).status_code == 404
    made = web.post("/api/try", json={"reason": "ADDRESS_ISSUE", "language": "en", "name": "Priya"}).json()
    assert web.post(f"{HOOK}/{made['conversation_id']}/messages", json={"text": "hi"}).status_code == 404


def test_the_hooks_are_gone_when_they_are_switched_off(web, monkeypatch):
    awb = web.tms.add_ndr()["awb"]
    monkeypatch.setattr(hooks, "settings", dataclasses.replace(web.settings, eval_hooks=False))
    assert web.post(HOOK, json={"awb": awb, "tms_api_key": "judge-key"}).status_code == 404


def test_a_testers_key_is_never_shown_and_their_account_never_polled(web):
    Tester(web, key="judge-key-very-private")
    web.tms.requests.clear()
    intake.poll()
    with store.session() as db:
        theirs = db.scalars(select(Tenant).where(Tenant.api_key == "judge-key-very-private")).one()
        assert theirs.is_ours is False
        assert {n.tenant_id for n in db.scalars(select(Ndr).where(Ndr.source == "poll"))} == {intake.our_tenant()}
    sign_in(web)
    for path in ("parcels", "metrics", "brands", "pilot", "evals", "cases"):
        assert "judge-key" not in web.get(f"/api/desk/{path}").text


def test_a_bug_of_ours_still_gets_the_customer_an_answer(web, monkeypatch):
    customer = Tester(web)
    monkeypatch.setattr(turn.decide, "decide", lambda *_: 1 / 0)
    assert customer.says("tomorrow evening")
    with store.session() as db:
        assert db.get(Conversation, customer.id).status == "desk"


# --- The "Try it" page ----------------------------------------------------------------------------------------

def start_try(web, reason="CUSTOMER_NOT_REACHABLE", language="en", **more):
    answer = web.post("/api/try", json={"reason": reason, "language": language, "name": "Priya", **more})
    assert answer.status_code == 200, answer.text
    return answer.json()["conversation_id"]


def test_try_it_shows_the_chat_and_what_happened_behind_it(web):
    chat = start_try(web)
    view = web.get(f"/api/chat/{chat}").json()
    assert view["brand"] == "Plum" and view["amount"] == 499 and len(view["messages"]) == 1 and view["call"] is None
    sent = web.post(f"/api/chat/{chat}/messages", json={"text": "tomorrow evening"}).json()["messages"]
    assert [m["sender"] for m in sent] == ["customer", "agent"]
    web.post(f"/api/chat/{chat}/messages", json={"text": "yes"})
    behind = web.get(f"/api/chat/{chat}/trace").json()
    assert [w["status"] for w in behind["writes"]] == ["confirmed"]
    assert behind["timeline"][-1]["title"] == "Resolved" and behind["reading"][0]["read"]


@pytest.mark.parametrize("language, words", [("hinglish", "Aapka"), ("hi", "आप"), ("ta", "உங்கள்"), ("en", "Your")])
def test_try_it_opens_in_the_chosen_language(web, language, words):
    first = web.get(f"/api/chat/{start_try(web, language=language)}").json()["messages"][0]["text"]
    assert words.lower() in first.lower()


@pytest.mark.parametrize("fault", ["lost_answer", "server_error", "slow"])
def test_try_it_with_a_broken_tms_still_books_once(web, fault):
    chat = start_try(web, faults=[fault])
    for text in ("tomorrow evening", "yes"):
        web.post(f"/api/chat/{chat}/messages", json={"text": text})
    jobs.settle()
    awb = web.get(f"/api/chat/{chat}").json()["awb"]
    assert len(web.tms.bookings(awb)) == 1


def test_try_it_uses_a_waiting_parcel_when_no_test_parcel_can_be_made(web):
    waiting = web.tms.add_ndr(reason_code="ADDRESS_ISSUE")["awb"]
    intake.poll()
    web.tms.fail(*["server_error"] * 60)
    chat = start_try(web, reason="ADDRESS_ISSUE")
    web.tms.faults.clear()
    assert web.get(f"/api/chat/{chat}").json()["awb"] == waiting
    again = web.post("/api/try", json={"reason": "COD_NOT_READY", "language": "en", "name": "Priya"})
    assert again.status_code == 200


def test_skip_wait_goes_through_reminder_call_and_desk(web):
    chat = start_try(web)
    did = [web.post(f"/api/chat/{chat}/skip-wait", json={}).json()["did"] for _ in range(4)]
    assert did == ["reminder", "call", "desk", "nothing"]


def test_a_real_customers_chat_hides_what_happens_behind_it(web):
    awb = web.tms.add_ndr()["awb"]
    intake.poll()
    intake.start_waiting()
    with store.session() as db:
        chat = db.scalars(select(Conversation).where(Conversation.awb == awb)).one().id
    assert web.get(f"/api/chat/{chat}").status_code == 200
    assert web.get(f"/api/chat/{chat}/trace").status_code == 404
    assert web.post(f"/api/chat/{chat}/skip-wait", json={}).status_code == 404


@pytest.mark.parametrize("change", [{"reason": "OTHER"}, {"language": "fr"}, {"name": ""}, {"name": "x" * 41}, {"faults": ["drop_table"]}])
def test_try_it_refuses_odd_input(web, change):
    assert web.post("/api/try", json={"reason": "ADDRESS_ISSUE", "language": "en", "name": "Priya", **change}).status_code == 422


def test_a_chat_cannot_grow_for_ever(web, monkeypatch):
    monkeypatch.setattr(chat_api, "MAX_MESSAGES", 2)
    chat = start_try(web)
    codes = [web.post(f"/api/chat/{chat}/messages", json={"text": "hello"}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_one_visitor_cannot_use_up_the_page_for_the_others(web):
    def tries(visitor):
        body = {"reason": "ADDRESS_ISSUE", "language": "en", "name": "Priya"}
        return [web.post("/api/try", json=body, headers={"x-visitor": visitor}).status_code for _ in range(31)]
    codes = tries("1.1.1.1")
    assert 429 not in codes[:30] and codes[30] == 429
    assert tries("2.2.2.2")[0] == 200


# --- The desk -------------------------------------------------------------------------------------------------

@pytest.fixture
def case(web):
    """A chat that waits for a person, with Fatima signed in."""
    chat = start_try(web)
    web.post(f"/api/chat/{chat}/messages", json={"text": "I want to talk to a person"})
    sign_in(web)
    return f"/api/desk/conversations/{chat}"


def test_everything_on_the_desk_needs_the_sign_in(web):
    for path in ("parcels", "metrics", "brands", "pilot", "evals", "cases", "conversations/x"):
        assert web.get(f"/api/desk/{path}").status_code == 401


def test_a_person_takes_over_writes_and_hands_back(web, case):
    assert web.post(case + "/reply", json={"text": "Hello"}).status_code == 409             # not without taking over
    assert web.post(case + "/takeover", json={"on": True}).json() == {"human": True, "taken_by": "Fatima", "status": "desk"}
    assert web.post(case + "/reply", json={"text": "Hello, this is Fatima."}).status_code == 200
    chat = case.rsplit("/", 1)[1]
    assert web.post(f"/api/chat/{chat}/messages", json={"text": "tomorrow evening"}).json()["messages"][-1]["sender"] == "customer"
    booked = web.post(case + "/write", json={"kind": "reattempt", "payload": {"date": TUESDAY, "slot": "evening"}}).json()
    assert (booked["status"], booked["by"]) == ("confirmed", "desk")
    assert web.post(case + "/takeover", json={"on": False}).json() == {"human": False, "taken_by": None, "status": "resolved"}
    seen = web.get(case).json()
    assert [m["sender"] for m in seen["messages"]][-3:] == ["desk", "customer", "agent"]
    assert {"TAKEN_OVER", "HANDED_BACK"} <= {e["kind"] for e in seen["timeline"]}


def test_two_people_do_not_work_on_the_same_customer(web, case):
    web.post(case + "/takeover", json={"on": True})
    sign_in(web, "Karan")
    for action, body in (("takeover", {"on": True}), ("takeover", {"on": False}), ("reply", {"text": "Hi"}),
                         ("write", {"kind": "rto", "payload": {"reason": "x"}})):
        refused = web.post(f"{case}/{action}", json=body)
        assert refused.status_code == 409 and "Fatima" in refused.json()["detail"]
    assert web.post(case + "/takeover", json={"on": True, "force": True}).json()["taken_by"] == "Karan"


def test_the_desk_can_message_a_customer_from_the_backlog(web, monkeypatch):
    web.tms.add_ndr(attempted_at="2026-12-18T10:00:00.000Z")
    intake.poll()
    assert intake.start_waiting() == 0                      # too old for the agent to start by itself
    sign_in(web, "Fatima")
    row = web.get("/api/desk/parcels").json()["rows"][0]
    assert row["conversation_id"] is None
    path = f"/api/desk/parcels/{row['ndr_id']}/start"
    with monkeypatch.context() as at_night:
        at_night.setattr(followup, "quiet_now", lambda: True)
        assert web.post(path, json={}).status_code == 409   # nobody is messaged at night
    chat = web.post(path, json={}).json()["conversation_id"]
    assert web.get(f"/api/desk/conversations/{chat}").json()["messages"][0]["sender"] == "agent"
    assert web.post(path, json={}).status_code == 409       # and nobody twice
    assert web.post("/api/desk/parcels/nothing/start", json={}).status_code == 404


def test_the_history_is_in_plain_words():
    def words(kind, /, **detail):
        return shapes.entry("", kind, detail, "ours")["detail"]

    slot = {"kind": "reattempt", "payload": {"date": "2026-12-22", "slot": "evening", "note": ""}}
    assert words("WRITE_PLANNED", **slot) == "Delivery: 2026-12-22, evening"
    assert words("WRITE_CONFIRMED", **slot, attempts=2) == "Delivery: 2026-12-22, evening. Sent 2 times with one key"
    assert words("WRITE_CHECKED", kind="reattempt", found=True) == "Delivery. It is there, so it is not sent again"
    assert words("WRITE_CHECKED", kind="reattempt", found=False) == "Delivery. It is not there"
    assert words("WRITE_REJECTED", kind="reattempt", code="SUNDAY") == "Delivery. There are no deliveries on Sunday."
    assert words("PINCODE_REJECTED", pincode="744101", why="not serviceable") == "744101: the courier does not deliver there"
    assert words("SENT_TO_DESK", reason="No reply") == "No reply"
    assert words("CALL_STARTED", carrier="browser") == "In the browser"
    assert words("CALL_ENDED", status="done", pressed="1") == "Answered. Pressed 1"
    assert words("CALL_ENDED", status="missed", pressed=None) == "Not answered"
    assert words("SOMETHING_NEW", size=1, pressed=None) == "size: 1"


def test_a_person_cannot_promise_money_either(web, case):
    web.post(case + "/takeover", json={"on": True})
    refused = web.post(case + "/reply", json={"text": "We will refund the full amount today"})
    assert refused.status_code == 422 and "refund" in refused.json()["detail"]
    with store.session() as db:
        assert not db.scalars(select(Message).where(Message.sender == "desk")).all()


# --- The server itself ----------------------------------------------------------------------------------------

def test_every_answer_has_the_security_headers_and_big_bodies_are_refused(web):
    assert "frame-ancestors 'none'" in web.get("/api/login").headers["content-security-policy"]
    assert web.post("/api/login", content=b"x" * 70_000).status_code == 413


def test_unknown_api_addresses_are_not_answered_with_a_web_page(web):
    assert web.get("/api/nothing-here").status_code == 404


def test_health_tells_when_each_job_last_worked(web):
    def broken():
        raise OSError("no network")
    jobs.last_run.clear()
    for name, _, work in jobs.JOBS:
        jobs.run(name, work)
    jobs.run("broken", broken)
    health = web.get("/api/health").json()
    assert health["ok"] and set(health["seconds_since_job"]) == {name for name, _, _ in jobs.JOBS}


def test_background_jobs_leave_requests_for_people(fake_clock):
    limiter = tms.RateLimiter()
    client = tms.TmsClient("k", transport=httpx.MockTransport(lambda request: httpx.Response(200, json={"awb": "A"})))
    client.limiter = limiter

    def busy():
        with pytest.raises(tms.TmsNotSent):
            while True:
                client.get_shipment("A", budget=2)

    jobs.run("simulated customers", busy)
    assert len(limiter._calls) == 12
    client.get_shipment("A", budget=2)          # a visitor, right after
    assert len(limiter._calls) == 13
    jobs.run("settle", busy)                    # finishing a customer's change may use all that is left
    assert len(limiter._calls) == 28


def test_the_webhook_is_registered_once_and_brings_a_failure_in(web, monkeypatch):
    from app.api import webhook
    monkeypatch.setattr(webhook, "settings", web.settings)
    intake.listen()
    intake.listen()
    assert web.tms.webhooks == ["https://knock.test/api/webhooks/tms/s3cret"]
    row = web.tms.add_ndr()
    assert web.post("/api/webhooks/tms/s3cret", json={"event": "ndr.created", "data": row}).status_code == 202
    assert web.post("/api/webhooks/tms/wrong", json={"event": "ndr.created", "data": row}).status_code == 404
    with store.session() as db:
        assert db.scalars(select(Ndr)).one().source == "webhook"
        assert "s3cret" not in json.dumps([e.detail for e in db.scalars(select(Event))])


def test_logs_hold_no_secrets_and_no_customer_details(web, monkeypatch):
    lines = []
    handler = logging.Handler()
    handler.emit = lambda record: lines.append(safety.SafeFormatter("%(name)s %(message)s").format(record))
    logging.getLogger().addHandler(handler)
    logging.getLogger("app").setLevel(logging.INFO)
    try:
        customer = Tester(web, name="Asha Rao")
        monkeypatch.setattr(turn.decide, "decide", lambda *_: int("call me on 9876543210"))
        customer.says("my number is 9876543210, flat 4 Rose Apartments")
        web.post("/api/webhooks/tms/s3cret", json={})
    finally:
        logging.getLogger().removeHandler(handler)
    text = "\n".join(lines)
    assert "could not answer" in text and "/webhooks/tms/" in text
    for private in ("9876543210", "Rose Apartments", "Asha", "judge-key", "s3cret"):
        assert private not in text


@pytest.mark.parametrize("day", [21, 26])       # a Monday, and a Saturday, when tomorrow has no deliveries
def test_the_live_check_passes_on_our_own_app(web, fake_clock, day):
    fake_clock.time = datetime(2026, 12, day, 10, 0, tzinfo=clock.IST)
    with httpx.Client(base_url=live.TMS, transport=web.tms.transport(), headers={"Authorization": "Bearer judge-key"}) as own:
        for customer in live.customers(fake_clock.time.date()):
            fake_clock.time += timedelta(minutes=1)
            right, line = live.play(web, own, "judge-key", customer)
            assert right, line


def test_an_answer_about_a_bad_request_never_repeats_it(web):
    said = web.post(HOOK, json={"awb": ["DLV1"], "tms_api_key": "tms_secret_key"})
    assert said.status_code == 422 and "awb" in said.text and "tms_secret_key" not in said.text
    said = web.post(HOOK, json={"tms_api_key": {"key": "tms_secret_key"}})
    assert said.status_code == 422 and "tms_secret_key" not in said.text
