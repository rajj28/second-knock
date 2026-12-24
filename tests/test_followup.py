import hashlib
from datetime import datetime

import pytest

from app import clock, followup, store
from app.agent import turn
from app.agent.types import COURIER_NOTES

pytestmark = pytest.mark.usefixtures("database")


@pytest.fixture
def sent(monkeypatch):
    """What the ladder asked the agent to do. to_desk moves the chat, as the real one does."""
    done = []

    def to_desk(conversation_id, reason):
        done.append(("desk", reason))
        with store.session() as db:
            db.get(store.Conversation, conversation_id).status = "desk"

    monkeypatch.setattr(turn, "remind", lambda conversation_id: done.append(("reminder", conversation_id)) or ["Still there?"])
    monkeypatch.setattr(turn, "to_desk", to_desk)
    monkeypatch.setattr(turn, "still_open", lambda conversation_id, if_unknown: True)
    return done


def make_chat(channel="web", awb="A1", phone="9000000001", **brand):
    with store.session() as db:
        if not db.get(store.Tenant, "t"):
            db.add(store.Tenant(id="t", api_key="k"))
        if not db.get(store.Brand, "Acme"):
            db.add(store.Brand(name="Acme", **brand))
        db.add(store.Ndr(id=f"t:{awb}", tenant_id="t", awb=awb, brand="Acme", reason="UNREACHABLE", phone=phone,
                         attempted_at=clock.now()))
        db.flush()
        chat = store.Conversation(tenant_id="t", ndr_id=f"t:{awb}", awb=awb, channel=channel,
                                  created_at=clock.now(), last_agent_at=clock.now())
        db.add(chat)
    return chat.id


def calls():
    with store.session() as db:
        return [(c.carrier, c.status) for c in db.query(store.Call)]


def wait(fake_clock, minutes):
    fake_clock.sleep(minutes * 60)
    followup.tick()


def test_ladder_goes_in_order_and_only_once(fake_clock, sent):
    chat = make_chat()
    wait(fake_clock, 44)
    assert sent == []
    wait(fake_clock, 1)
    assert sent == [("reminder", chat)]
    wait(fake_clock, 44)
    assert calls() == []
    wait(fake_clock, 1)
    assert calls() == [("browser", "ringing")]
    wait(fake_clock, 45)
    wait(fake_clock, 45)
    assert sent == [("reminder", chat), ("desk", "No reply after a reminder and a call")]
    assert calls() == [("browser", "missed")]


def test_skip_wait_does_one_step_each_time(fake_clock, sent):
    chat = make_chat()
    assert [followup.advance(chat) for _ in range(4)] == ["reminder", "call", "desk", "nothing"]


def test_eval_chat_and_calls_off_never_ring(fake_clock, sent):
    assert_no_call = ["reminder", "desk", "nothing"]
    chat = make_chat("eval")
    assert [followup.advance(chat) for _ in range(3)] == assert_no_call
    assert calls() == []
    assert sent[-1] == ("desk", "No reply after a reminder")


def test_who_asked_for_no_calls_is_not_rung(fake_clock, sent):
    chat = make_chat()
    with store.session() as db:
        db.get(store.Conversation, chat).state = {"note": f"Leave it with the guard. {COURIER_NOTES['no_call']}"}
    assert [followup.advance(chat) for _ in range(2)] == ["reminder", "desk"]
    assert calls() == []


def test_brand_with_calls_off(fake_clock, sent):
    chat = make_chat(calls_enabled=False)
    assert [followup.advance(chat) for _ in range(2)] == ["reminder", "desk"]
    assert calls() == []


@pytest.mark.parametrize("hour, quiet", [(21, True), (23, True), (7, True), (8, False), (20, False)])
def test_quiet_hours_stop_tick_but_not_the_button(fake_clock, sent, hour, quiet):
    chat = make_chat()
    fake_clock.time = datetime(2026, 12, 22, hour, 0, tzinfo=clock.IST)
    followup.tick()
    assert (sent == []) == quiet
    if quiet:
        assert followup.advance(chat) == "reminder"


@pytest.mark.parametrize("change", [{"human": True}, {"status": "resolved"}, {"status": "opted_out"}])
def test_takeover_and_finished_chats_are_left_alone(fake_clock, sent, change):
    chat = make_chat()
    with store.session() as db:
        for name, value in change.items():
            setattr(db.get(store.Conversation, chat), name, value)
    wait(fake_clock, 200)
    assert followup.advance(chat) == "nothing"
    assert sent == [] and calls() == []


@pytest.mark.parametrize("who", ["A1", hashlib.sha256(b"9000000001").hexdigest()])
def test_opted_out_person_is_left_alone(fake_clock, sent, who):
    chat = make_chat()
    with store.session() as db:
        db.add(store.OptOut(tenant_id="t", who=who))
    wait(fake_clock, 200)
    assert followup.advance(chat) == "nothing"
    assert sent == []


def test_failed_reminder_is_tried_again_and_does_not_block_others(fake_clock, sent, monkeypatch):
    first, second = make_chat(), make_chat(awb="A2")
    good = turn.remind

    def remind(conversation_id):
        if conversation_id == first:
            raise RuntimeError
        return good(conversation_id)

    monkeypatch.setattr(turn, "remind", remind)
    wait(fake_clock, 45)
    assert sent == [("reminder", second)]
    monkeypatch.setattr(turn, "remind", good)
    followup.tick()
    assert ("reminder", first) in sent


def test_nobody_is_interrupted_during_a_call(fake_clock, sent):
    chat = make_chat()
    followup.advance(chat), followup.advance(chat)
    with store.session() as db:
        db.query(store.Call).one().status = "answered"
    assert followup.advance(chat) == "nothing"
    fake_clock.sleep(301)
    assert followup.advance(chat) == "desk"
