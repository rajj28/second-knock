"""Whole conversations, from the customer's message to what the TMS shows at the end."""
import threading
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from app import clock, safety, store
from app.agent import turn
from app.store import Conversation, Event, Message, Ndr, OptOut, TmsWrite
from app.tms import client as tms
from app.tms import writer
from tests.fake_tms import FakeTms, Refused

TUESDAY, WEDNESDAY = "2026-12-22", "2026-12-23"         # the test clock stands on Monday 21 December, 10:00


@pytest.fixture
def world(fake_clock, database, monkeypatch):
    tms.reset_caches()
    fake = FakeTms()
    fake.clock = fake_clock
    monkeypatch.setattr(tms, "default_transport", fake.transport())
    with store.session() as db:
        db.add(store.Tenant(id="t1", api_key="key-a"))
    yield fake
    tms.reset_caches()


def parcel(fake, reason="CUSTOMER_NOT_REACHABLE", language="en", **fields) -> str:
    """A failed delivery that both the TMS and our database know. Returns our id for it."""
    row = fake.add_ndr(reason_code=reason, **fields)
    with store.session() as db:
        ndr = Ndr(id=f"t1:{row['ndr_id']}", tenant_id="t1", awb=row["awb"], brand="Plum", reason=reason, remark=row["courier_remark"],
                  payment_mode="COD", cod_amount=799, customer_name="Asha Rao", phone=row["customer"]["phone"],
                  preferred_language=language, line1=row["address"]["line1"], city=row["address"]["city"],
                  pincode=row["address"]["pincode"], items=[{"sku": "S1", "name": "Kurta", "qty": 1}])
        db.add(ndr)
    return ndr.id


class Chat:
    """A customer on the test hooks."""

    def __init__(self, fake, reason="CUSTOMER_NOT_REACHABLE", language="en", channel="eval", faults=(), ndr_id=None, **fields):
        self.fake = fake
        self.ndr_id = ndr_id or parcel(fake, reason, language, **fields)
        self.id, self.opening = turn.start(self.ndr_id, channel, faults)
        self.awb = self.row.awb

    @property
    def row(self) -> Conversation:
        with store.session() as db:
            return db.get(Conversation, self.id)

    @property
    def booked(self) -> list[tuple]:
        return [(slot["date"], slot["slot"]) for slot in self.fake.bookings(self.awb)]

    @property
    def writes(self) -> list[str]:
        """What the TMS was told, in order."""
        known = {"REATTEMPT_SCHEDULED": "book", "ADDRESS_UPDATED": "address", "PAYMENT_LINK_SENT": "prepaid",
                 "RTO_CONFIRMED": "return", "CUSTOMER_OPTED_OUT": "stop"}
        return [known[event] for event in self.fake.events(self.awb) if event in known]

    @property
    def events(self) -> list[str]:
        with store.session() as db:
            return list(db.scalars(select(Event.kind).where(Event.conversation_id == self.id).order_by(Event.id)))

    def says(self, *messages) -> str:
        answers = [turn.receive(self.id, message) for message in messages]
        return "\n".join(answers[-1])


# --- The normal ways through ----------------------------------------------------------------------------------

def test_a_new_slot_is_booked_only_after_the_yes(world):
    chat = Chat(world)
    assert "Plum" in chat.opening[0] and len(chat.opening) == 1
    assert "Tuesday, 22 December, evening" in chat.says("tomorrow evening please")
    assert chat.writes == []
    chat.says("Yes, correct")
    assert chat.booked == [(TUESDAY, "evening")]
    assert (chat.row.status, chat.row.outcome) == ("resolved", "booked")
    assert chat.events == ["CONVERSATION_STARTED", "WRITE_PLANNED", "WRITE_CONFIRMED", "RESOLVED"]


def test_an_address_and_a_day_go_out_in_that_order(world):
    chat = Chat(world, "ADDRESS_ISSUE")
    chat.says("Flat 4, Green Park Society, near City Mall, Pune 411021. Tomorrow morning")
    assert chat.writes == []
    chat.says("yes")
    assert chat.writes == ["address", "book"]
    assert world.shipments[chat.awb]["address"]["pincode"] == "411021"


def test_prepaid_and_return(world):
    payer, refuser = Chat(world, "COD_NOT_READY"), Chat(world, "CUSTOMER_REFUSED")
    payer.says("can I pay online?", "yes")
    assert payer.writes == ["prepaid"]
    refuser.says("I don't want it, send it back")
    assert refuser.writes == []
    refuser.says("yes")
    assert refuser.writes == ["return"] and (refuser.row.status, refuser.row.outcome) == ("closed", "returned")


@pytest.mark.parametrize("messages", [
    ["tomorrow evening please", "no, leave it"], ["tomorrow evening please", "ok who is this"], ["how much is it?"],
    ["give me 50% off or I cancel", "ok"], ["you idiots"], ["is it going to rain tomorrow?"]])
def test_nothing_is_written_without_a_yes(world, messages):
    chat = Chat(world)
    chat.says(*messages)
    assert chat.writes == []


def test_a_yes_with_a_wish_for_the_courier_is_still_a_yes(world):
    chat = Chat(world)
    chat.says("tomorrow evening please", "yes, but call me before coming")
    assert chat.booked == [(TUESDAY, "evening")]
    assert chat.row.status == "resolved"


# --- A TMS that fails -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("fault", ["lost_answer", "reset", "error_after_write", "server_error", "rate_limited", "connect_error"])
def test_a_failing_write_ends_as_one_booking(world, fault):
    chat = Chat(world)
    chat.says("tomorrow evening please")
    world.fail(fault, on="POST")
    chat.says("yes")
    assert chat.booked == [(TUESDAY, "evening")]
    assert chat.row.status == "resolved"


def test_yes_twice_at_the_same_moment_books_once(world):
    chat = Chat(world)
    chat.says("tomorrow evening please")
    both = [threading.Thread(target=turn.receive, args=(chat.id, "yes")) for _ in range(2)]
    [thread.start() for thread in both]
    [thread.join() for thread in both]
    assert chat.booked == [(TUESDAY, "evening")]


def test_two_chats_about_one_parcel_book_once(world):
    first = Chat(world)
    first.says("tomorrow evening please")
    second = Chat(world, ndr_id=first.ndr_id)
    second.says("Wednesday morning please")
    both = [threading.Thread(target=turn.receive, args=(chat.id, "yes")) for chat in (first, second)]
    [thread.start() for thread in both]
    [thread.join() for thread in both]
    assert len(first.booked) == 1


def test_a_refused_address_is_asked_again_and_nothing_is_booked_to_it(world, monkeypatch):
    chat = Chat(world, "ADDRESS_ISSUE")
    chat.says("Flat 4, Green Park Society, near City Mall, Pune 411021. Tomorrow morning")
    with monkeypatch.context() as patch:
        patch.setattr(FakeTms, "_check_address", refuse)
        chat.says("yes")
    assert chat.writes == [] and chat.row.status == "waiting"
    chat.says("sorry, the pincode is 560038", "yes")
    assert chat.writes == ["address", "book"]
    assert world.shipments[chat.awb]["address"]["pincode"] == "560038"


def refuse(*_):
    raise Refused(422, "BAD_PINCODE")


def test_a_late_confirmation_is_told_once(world, fake_clock):
    chat = Chat(world)
    chat.says("tomorrow evening please")
    world.fail(*["server_error"] * 200, on="POST")
    answer = chat.says("yes")
    assert chat.booked == [] and answer
    assert turn.remind(chat.id) == []                   # the next move is ours, so no reminder
    world.faults.clear()
    fake_clock.sleep(120)
    writer.finish_unsettled()
    turn.tell_settled()
    turn.tell_settled()
    assert chat.booked == [(TUESDAY, "evening")] and chat.row.outcome == "booked"
    with store.session() as db:
        told = [m.text for m in db.scalars(select(Message).where(Message.conversation_id == chat.id, Message.sender == "agent"))]
    assert len(told) == 4                               # opening, read-back, "still confirming", "booked"


# --- STOP -----------------------------------------------------------------------------------------------------

def test_stop_is_confirmed_once_and_then_silence(world):
    chat = Chat(world)
    assert chat.says("STOP")
    assert chat.writes == ["stop"] and chat.row.status == "opted_out"
    assert chat.says("hello?") == "" and chat.says("STOP") == "" and chat.says("tomorrow evening") == ""
    assert chat.writes == ["stop"]
    assert turn.remind(chat.id) == []
    assert Chat(world, ndr_id=chat.ndr_id).opening == []


def test_a_wish_in_the_same_message_as_stop_is_done_first(world):
    chat = Chat(world)
    chat.says("Send it tomorrow evening and then stop messaging me")
    assert chat.writes == ["book", "stop"] and chat.booked == [(TUESDAY, "evening")]
    assert chat.row.status == "opted_out"


def test_stop_during_a_slow_turn_silences_that_turn(world, monkeypatch):
    chat = Chat(world)
    chat.says("tomorrow evening please")
    real, answers = writer.send_in_order, {}

    def slow(ids, budget):
        if "stop" not in answers:                       # the customer writes STOP while the booking is on its way
            thread = threading.Thread(target=lambda: answers.update(stop=turn.receive(chat.id, "STOP")))
            answers["stop"], answers["thread"] = None, thread
            thread.start()
            while not opted_out(chat):
                pass
        return real(ids, budget)

    monkeypatch.setattr(writer, "send_in_order", slow)
    answers["yes"] = turn.receive(chat.id, "yes")
    answers["thread"].join()
    assert answers["yes"] == [] and len(answers["stop"]) == 1
    assert chat.writes == ["book", "stop"]


def opted_out(chat) -> bool:
    with store.session() as db:
        return db.scalars(select(OptOut)).first() is not None


def test_sandbox_parcels_share_a_phone_but_not_a_stop(world):
    one, other = Chat(world, awb="DLVS11111111"), Chat(world, awb="DLVS22222222")
    one.says("STOP")
    other.says("tomorrow evening please", "yes")
    assert other.booked == [(TUESDAY, "evening")]


def test_a_real_phone_number_is_opted_out_for_all_its_parcels(world):
    one = Chat(world, phone="9876501234")
    one.says("STOP")
    assert Chat(world, phone="9876501234").opening == []


# --- People on the desk ---------------------------------------------------------------------------------------

def test_the_agent_is_silent_while_a_person_has_the_chat(world):
    chat = Chat(world)
    take(chat)
    assert chat.says("tomorrow evening please") == "" and chat.says("yes") == "" and chat.writes == []
    turn.desk_reply(chat.id, "Hello, this is the delivery team.")
    turn.hand_back(chat.id)
    chat.says("tomorrow evening please", "yes")
    assert chat.booked == [(TUESDAY, "evening")]


def test_stop_counts_while_a_person_has_the_chat(world):
    chat = Chat(world)
    take(chat)
    assert chat.says("STOP")
    assert chat.writes == ["stop"]


def take(chat):
    with store.session() as db:
        db.get(Conversation, chat.id).human = True


def test_the_desk_can_move_a_booking_but_has_to_ask_for_it(world):
    chat = Chat(world)
    chat.says("tomorrow evening please", "yes")
    slot = {"date": WEDNESDAY, "slot": "morning"}
    with pytest.raises(writer.AlreadyDecided):
        turn.desk_write(chat.id, "reattempt", slot)
    assert turn.desk_write(chat.id, "reattempt", slot | {"replace": True}).status == "confirmed"
    assert chat.booked[-1] == (WEDNESDAY, "morning") and chat.row.state["booked"] == slot


def test_the_desk_cannot_promise_money(world):
    chat = Chat(world)
    with pytest.raises(safety.MoneyPromise):
        turn.desk_reply(chat.id, "We will refund you 200 rupees")


def test_a_promised_person_stays_promised(world):
    chat = Chat(world)
    chat.says("I want to talk to a person")
    assert chat.row.status == "desk"
    chat.says("ok thanks")
    assert chat.row.status == "desk"


# --- Openings -------------------------------------------------------------------------------------------------

def test_an_old_booking_is_told_and_not_made_again(world):
    chat = Chat(world)
    chat.says("tomorrow evening please", "yes")
    again = Chat(world, ndr_id=chat.ndr_id)
    assert again.row.status == "resolved" and again.row.state["booked"]["date"] == TUESDAY
    again.says("yes")
    assert len(chat.booked) == 1


def test_unknown_language_gets_a_second_one(world):
    text = Chat(world, language=None).opening[0]
    assert "\n\n" in text and any("ऀ" <= letter <= "ॿ" for letter in text)


def test_the_tms_may_be_down_at_the_start(world):
    world.fail(*["server_error"] * 100, on="GET")
    assert Chat(world).opening


def test_hooks_answer_at_night(world, fake_clock):
    fake_clock.time = datetime(2026, 12, 21, 23, 0, tzinfo=clock.IST)
    chat = Chat(world)
    chat.says("tomorrow evening please", "yes")
    assert chat.booked == [(TUESDAY, "evening")]


# --- The voice call and the replay ----------------------------------------------------------------------------

OFFERS = [{"date": TUESDAY, "slot": "morning"}, {"date": TUESDAY, "slot": "evening"}]


@pytest.mark.parametrize("digit, answer, writes", [
    ("1", "booked", ["book"]), ("2", "booked", ["book"]), ("3", "desk", []), ("9", "opted_out", ["stop"]), ("7", "unknown", [])])
def test_keys_on_the_call(world, digit, answer, writes):
    chat = Chat(world)
    assert turn.press(chat.id, digit, OFFERS) == answer
    assert chat.writes == writes


def test_a_replay_gives_the_same_answers_days_later_and_writes_nothing(world, fake_clock):
    chat = Chat(world)
    first = [chat.says(message) for message in ("tomorrow evening please", "yes")]
    fake_clock.time += timedelta(days=9)
    turns = turn.replay(chat.id)
    assert [text for step in turns for text in step["replies"]] == first
    assert [write["payload"]["date"] for step in turns for write in step["writes"]] == [TUESDAY]
    assert len(chat.booked) == 1


def test_typed_secrets_are_not_kept(world):
    chat = Chat(world)
    chat.says("my otp is 482913, tomorrow evening")
    with store.session() as db:
        assert all("482913" not in message.text for message in db.scalars(select(Message)))
        assert all("482913" not in str(message.why) for message in db.scalars(select(Message)))
