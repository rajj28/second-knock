"""Whole conversations, from the customer's message to what the TMS shows at the end."""
import threading
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from app import clock, followup, safety, store
from app.agent import turn
from app.agent.types import COURIER_NOTES
from app.store import Conversation, Event, Message, Ndr, OptOut, TmsWrite
from app.tms import client as tms
from app.tms import writer
from tests.customer import Chat, parcel
from tests.fake_tms import FakeTms, Refused

TUESDAY, WEDNESDAY = "2026-12-22", "2026-12-23"         # the test clock stands on Monday 21 December, 10:00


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


@pytest.mark.parametrize("words", ["yes change", "change it", "haan badal do", "बदल दो", "மாத்துங்க", "reschedule"])
def test_a_wish_to_change_is_no_yes(world, words):
    """"Reply YES, or tell us what to change." "Yes, change" must never book what we showed."""
    chat = Chat(world)
    chat.says("tomorrow evening", words)
    assert chat.writes == [] and chat.row.status == "waiting"
    chat.says("Wednesday morning", "yes")
    assert chat.booked == [(WEDNESDAY, "morning")]


@pytest.mark.parametrize("saved, hello", [("Priya Sharma", "Hi Priya! "), ("प्रिया", "Hi प्रिया! "), ("9876501234", "Hi! "), ("", "Hi! ")])
def test_the_greeting_uses_the_first_name_if_there_is_one(world, saved, hello):
    opening = Chat(world, customer_name=saved).opening[0]
    assert opening.startswith(hello)
    assert "9876501234" not in opening and "Sharma" not in opening


def test_an_upset_customer_gets_one_apology_and_then_help(world):
    chat, tired, rude = Chat(world), Chat(world), Chat(world)
    assert "sorry for the trouble" in chat.says("This is the third time you failed. Pathetic service")
    assert "sorry" not in chat.says("tomorrow evening")
    chat.says("yes")
    assert chat.booked == [(TUESDAY, "evening")] and chat.events.count("UPSET") == 1
    tired.says("worst service ever", "I am fed up")
    assert tired.row.status == "desk"                               # said twice: a person takes over
    assert "leave it here" in rude.says("useless idiots, pathetic service")
    assert rude.row.status == "closed" and "UPSET" not in rude.events


def test_an_excuse_or_a_hello_gets_a_kind_word_and_no_return(world):
    away, hello = Chat(world), Chat(world)
    reply = away.says("main ghar pe nahi tha")
    assert "Koi baat nahi" in reply and "wapas" not in reply
    away.says("kal shaam ko bhej do", "haan")
    assert away.booked == [(TUESDAY, "evening")]
    assert "kuch badla nahi" in away.says("nahi bas") and "samajh" not in away.says("rider ka number do")
    assert away.booked == [(TUESDAY, "evening")]                    # neither message changes the booking
    assert "Hello!" in hello.says("hello?") and "did not understand" in hello.says("hello?")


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
    assert "No cash is needed" in payer.says("how much do I have to pay?")
    assert "https://" in payer.says("the link is not opening") and payer.writes == ["prepaid"]
    assert "DESK" in payer.says("I will pay cash instead")
    recap = payer.says("tomorrow evening")
    assert "Is this right?" in recap and "ash" not in recap                      # nothing to keep ready any more
    assert "https://" in payer.says("yes", "send the payment link again")
    assert payer.writes == ["prepaid", "book"]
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


def test_wishes_for_the_courier_reach_the_tms_and_the_customer_sees_them(world):
    chat = Chat(world)
    answer = chat.says("tomorrow evening, but don't ring the bell", "yes, and please don't leave it with the guard")
    assert "do not ring the bell" in answer and "in person" in answer
    with store.session() as db:
        note = db.scalars(select(TmsWrite).where(TmsWrite.kind == "reattempt")).one().payload["note"]
    assert "ring the bell" in note and "in person" in note
    assert "passed your wish on" in chat.says("don't leave it outside please")      # too late for the note
    assert chat.booked == [(TUESDAY, "evening")] and chat.row.status == "desk"


@pytest.mark.parametrize("nobody", ["nobody will be home that day", "us din ghar pe koi nahi hoga", "उस दिन घर पर कोई नहीं होगा", "annaiku yarum irukka maatanga"])
def test_nobody_home_on_the_day_we_showed_is_no_yes(world, nobody):
    chat = Chat(world)
    answer = chat.says("tomorrow morning", nobody)
    assert chat.booked == [] and "23" in answer and "22" not in answer             # the other days, not that one
    chat.says("wednesday evening", "yes")
    assert chat.booked == [(WEDNESDAY, "evening")]


@pytest.mark.parametrize("asks", ["kitne baje aayega exactly", "amount is wrong, it was 699", "samajh nahi aaya", "புரியல", "i already paid online"])
def test_a_question_about_the_visit_we_showed_is_no_yes_and_no_no(world, asks):
    chat = Chat(world)
    answer = chat.says("tomorrow morning", asks)
    assert chat.booked == [] and "22" in answer                       # still shown, with the answer above it
    chat.says("yes")
    assert chat.booked == [(TUESDAY, "morning")]


def test_as_soon_as_you_can_gets_the_first_free_slot_and_any_time_gets_tomorrow(world):
    chat, other = Chat(world), Chat(world)
    assert "21" in chat.says("asap please") and "earliest we can come" in chat.says("earlier possible?")
    assert "22" in other.says("any time is fine")


@pytest.mark.parametrize("fear", ["is this a scam?", "do i have to give an otp", "fraud hai kya", "मुझे भरोसा नहीं है"])
def test_a_careful_customer_hears_that_we_never_ask_for_secrets(world, fear):
    chat = Chat(world)
    assert "OTP" in chat.says("tomorrow morning", fear) and chat.booked == []
    chat.says("yes")
    assert chat.booked == [(TUESDAY, "morning")]


def test_earlier_and_a_day_later_count_from_the_visit_we_showed(world):
    chat = Chat(world)
    assert "23" in chat.says("tomorrow morning", "ek din baad")
    first = chat.says("can it come earlier?")
    assert "earliest we can come" in chat.says("earlier please")
    assert "23" not in first and chat.booked == []


@pytest.mark.parametrize("later", ["earlier possible?", "nobody will be home then", "ek din baad aa sakte ho?"])
def test_a_booked_visit_that_no_longer_suits_goes_to_a_person(world, later):
    chat = Chat(world)
    assert "Only a person can move" in chat.says("tomorrow morning", "yes", later) or chat.row.language == "hinglish"
    assert chat.booked == [(TUESDAY, "morning")] and chat.row.status == "desk"


@pytest.mark.parametrize("wish, sign", [("hindi me bolo", "दिन"), ("speak in tamil", "நாள்"), ("मुझे हिंदी नहीं आती, english please", "day")])
def test_the_language_they_ask_for_stays(world, wish, sign):
    chat = Chat(world)
    assert sign in chat.says(wish)
    answer = chat.says("tomorrow morning")
    assert {"दिन": "डिलीवरी", "நாள்": "டெலிவரி", "day": "Delivery"}[sign] in answer


def test_a_language_we_do_not_have_is_said_so(world):
    chat = Chat(world)
    assert "English, Hindi or Tamil" in chat.says("speak in telugu")
    assert chat.row.status == "waiting"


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


@pytest.mark.parametrize("message, reaches_a_person", [
    ("START", True), ("send it tomorrow evening", True), ("messages phir se bhejo", True), ("ok", False), ("thanks", False), ("👍", False)])
def test_a_wish_after_stop_reaches_a_person_and_nobody_else(world, message, reaches_a_person):
    """The TMS has no way back from an opt-out, so the agent stays silent and changes nothing."""
    chat = Chat(world)
    chat.says("STOP")
    assert chat.says(message) == "" and chat.says("hello") == ""
    assert chat.writes == ["stop"] and chat.row.status == ("desk" if reaches_a_person else "opted_out")
    assert chat.row.desk_reason == (turn.AFTER_STOP if reaches_a_person else None)
    assert turn.hand_back(chat.id) == [] and chat.row.status == "opted_out"


def test_an_hour_without_a_courier_is_not_promised(world):
    chat = Chat(world)
    reply = chat.says("kal raat 10 baje bhej do")
    assert "pakka nahi" in reply and chat.writes == []
    chat.says("haan")
    assert chat.booked == [(TUESDAY, "evening")]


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


@pytest.mark.parametrize("offer, answer, slot", [
    ("Hello, this is Karan. Would Wednesday morning suit you?", "Yes, that works", (WEDNESDAY, "morning")),
    ("हम कल शाम को आ सकते हैं, ठीक है?", "हाँ", (TUESDAY, "evening")),
    ("Would Wednesday morning suit you?", "how much is it?", (WEDNESDAY, "morning")),
    ("Would Wednesday morning suit you?", "afternoon is better", (WEDNESDAY, "afternoon"))])
def test_after_the_hand_back_a_yes_is_about_the_day_the_person_offered(world, offer, answer, slot):
    chat = Chat(world)
    chat.says("I can't take it on Wednesday", "I want to talk to a person")
    take(chat)
    turn.desk_reply(chat.id, offer)
    turn.hand_back(chat.id)
    chat.says(answer)
    assert chat.writes == [] and chat.row.state["proposal"][0]["payload"]["date"] == slot[0]
    chat.says("yes")
    assert chat.booked == [slot]


def test_after_the_hand_back_a_no_to_the_offered_day_asks_for_another(world):
    chat = Chat(world)
    take(chat)
    turn.desk_reply(chat.id, "Would Wednesday morning suit you?")
    turn.hand_back(chat.id)
    assert "Which day" in chat.says("no") and chat.writes == []
    chat.says("tomorrow evening", "yes")
    assert chat.booked == [(TUESDAY, "evening")]


def test_a_no_to_a_person_is_no_return(world):
    chat = Chat(world)
    take(chat)
    turn.desk_reply(chat.id, "Is there anything else we can help you with?")
    turn.hand_back(chat.id)
    answer = chat.says("no thanks")
    assert "Which day" in answer and "send the parcel back" not in answer


def test_after_the_hand_back_the_agent_answers_what_was_written_meanwhile(world):
    chat = Chat(world)
    take(chat)
    chat.says("tomorrow evening please")
    [reply] = turn.hand_back(chat.id)
    assert "Tuesday, 22 December" in reply and chat.writes == []
    chat.says("yes")
    assert chat.booked == [(TUESDAY, "evening")]
    assert turn.hand_back(chat.id) == []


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


def test_a_caller_does_not_wait_for_a_slow_tms(world, fake_clock):
    chat = Chat(world)
    world.fail(*["server_error"] * 100, on="POST")
    asked = fake_clock.monotonic()
    assert turn.press(chat.id, "2", OFFERS) == "confirming"
    assert fake_clock.monotonic() - asked <= turn.SECONDS_ON_CALL + 1
    world.faults.clear()
    fake_clock.sleep(60)
    writer.finish_unsettled()
    turn.tell_settled()
    assert chat.booked == [(TUESDAY, "evening")]
    with store.session() as db:
        assert "22 December" in db.scalars(select(Message.text).order_by(Message.id.desc())).first()


def test_a_replay_gives_the_same_answers_days_later_and_writes_nothing(world, fake_clock):
    chat = Chat(world)
    first = [chat.says(message) for message in ("tomorrow evening please", "yes")]
    fake_clock.time += timedelta(days=9)
    turns = turn.replay(chat.id)
    assert [text for step in turns for text in step["replies"]] == first
    assert [write["payload"]["date"] for step in turns for write in step["writes"]] == [TUESDAY]
    assert len(chat.booked) == 1


def test_a_replay_follows_an_address_change(world):
    chat = Chat(world, "ADDRESS_ISSUE")
    first = [chat.says(message) for message in ("House 5, MG Road, near the temple, Mumbai 400021", "yes", "tomorrow evening", "yes")]
    turns = turn.replay(chat.id)
    assert [text for step in turns for text in step["replies"]] == first
    assert [write["kind"] for step in turns for write in step["writes"]] == ["address", "reattempt"]


def test_typed_secrets_are_not_kept(world):
    chat = Chat(world)
    chat.says("my otp is 482913, tomorrow evening")
    with store.session() as db:
        assert all("482913" not in message.text for message in db.scalars(select(Message)))
        assert all("482913" not in str(message.why) for message in db.scalars(select(Message)))


# --- When we write first, someone else may have settled it already ------------------------------------------------

def test_no_first_message_while_the_tms_cannot_say_whether_they_opted_out(world):
    ndr_id = parcel(world)
    world.fail(*["server_error"] * 100, on="GET /v1/shipments")
    with pytest.raises(turn.TMS_ERRORS):
        turn.start(ndr_id, "web", we_write_first=True)
    with store.session() as db:
        assert not db.scalars(select(Conversation)).all()
    assert turn.start(ndr_id, "web")[1]                 # a visitor who opens a test chat gets one anyway


@pytest.mark.parametrize("path,body,status", [
    ("opt-out", {}, "opted_out"), ("reattempt", {"date": "2026-12-22", "slot": "morning"}, "closed"), ("rto", {"reason": "refused"}, "closed")])
@pytest.mark.parametrize("reminded", [False, True])
def test_no_reminder_and_no_call_after_someone_else_settled_it(world, fake_clock, path, body, status, reminded):
    chat = Chat(world, channel="web")
    if reminded:
        assert followup.advance(chat.id) == "reminder"
    tms.client_for("t1")._retrying("POST", f"/v1/shipments/{chat.awb}/{path}", 5, json=body)
    fake_clock.sleep(46 * 60)
    before = messages(chat)
    followup.tick()
    assert chat.row.status == status and messages(chat) == before
    assert followup.advance(chat.id) == "nothing" and "CALL_STARTED" not in chat.events


def test_a_reminder_waits_for_the_tms_but_a_visitors_button_does_not(world, fake_clock):
    chat = Chat(world, channel="web")
    fake_clock.sleep(46 * 60)
    world.fail(*["server_error"] * 100, on="GET /v1/shipments")
    followup.tick()
    assert "REMINDER_SENT" not in chat.events and chat.row.status == "waiting"
    assert followup.advance(chat.id) == "reminder"


def test_a_reminder_still_goes_out_for_a_question_after_our_own_booking(world, fake_clock):
    chat = Chat(world, channel="web")
    chat.says("tomorrow morning", "yes", "please change my address to Flat 9, Rose Villa, near City Mall, Mumbai 400013")
    assert chat.booked and chat.row.status == "waiting"
    fake_clock.sleep(46 * 60)
    followup.tick()
    assert "REMINDER_SENT" in chat.events


def messages(chat) -> int:
    with store.session() as db:
        return len(db.scalars(select(Message).where(Message.conversation_id == chat.id)).all())


@pytest.mark.parametrize("words", ["nothing this week works for me", "koi bhi din nahi chalega", "इनमें से कोई दिन ठीक नहीं है", "entha naalum set aagathu"])
def test_when_no_day_works_we_book_nothing_and_call_a_person(world, words):
    chat = Chat(world)
    chat.says("tomorrow evening")                                  # we show the visit and ask for a yes
    chat.says(words)
    assert chat.writes == [] and chat.row.status == "desk"
    chat.says("ok my brother can take it Wednesday morning", "yes")  # the chat stays open for a day that does work
    assert chat.booked == [(WEDNESDAY, "morning")]


def test_a_changed_landmark_replaces_the_refused_one(world):
    chat = Chat(world, "ADDRESS_ISSUE")
    assert "bus stand" in chat.says("12 Lotus Street, Adyar 600020, near the bus stand")
    reply = chat.says("the landmark is not the bus stand, write water tank")
    assert "water tank" in reply and "bus stand" not in reply


def test_only_the_wrong_house_number_changes(world):
    chat = Chat(world, "ADDRESS_ISSUE")
    chat.says("5/22 Gandhi Street, near Apollo pharmacy, 600020")
    assert "5/23 Gandhi Street" in chat.says("oh wait, the door number is 5/23, not 22. rest is fine")
    assert "5/24 Gandhi Street" in chat.says("अरे रुको 5/24 है, 5/23 नहीं")


@pytest.mark.parametrize("words", ["on second thought make it prepaid, i will gpay it", "nahi rehne do, abhi online pay kar deta hu", "வேணாம், இப்பவே ஆன்லைன்ல கட்டுறேன்"])
def test_paying_online_instead_takes_the_promised_visit_back(world, words):
    chat = Chat(world, "COD_NOT_READY")
    chat.says("I will keep the cash ready tomorrow evening")
    chat.says(words, "yes")
    assert chat.writes == ["prepaid"]


def test_after_the_booking_nothing_more_is_needed(world):
    chat = Chat(world)
    chat.says("tomorrow evening", "yes")
    assert "nothing more" in chat.says("anything else needed from my side?")


def test_the_amount_is_not_split(world):
    chat = Chat(world, "COD_NOT_READY")
    reply = chat.says("can I pay half now and half later?")
    assert "in parts" in reply and chat.writes == []
@pytest.mark.parametrize("words", ["22 nahi 24, galti se likh diya. time wahi", "not 22, 24", "24, not 22", "22 இல்ல 24", "22 नहीं 24"])
def test_another_date_is_never_a_yes_to_the_first_one(world, words):
    chat = Chat(world)
    chat.says("22 tareekh subah")
    assert "24" in chat.says(words) and chat.writes == []
    chat.says("yes")
    assert chat.booked == [("2026-12-24", "morning")]


@pytest.mark.parametrize("words, street", [
    ("2nd cross nahi, 12th cross", "19, 12th Cross, Tower B, HAL Road"), ("12th cross, not 2nd cross", "19, 12th Cross, Tower B, HAL Road"),
    ("tower B nahi, tower C", "19, 2nd Cross, Tower C, HAL Road"), ("tower C, not B", "19, 2nd Cross, Tower C, HAL Road")])
def test_only_the_wrong_part_of_the_street_changes(world, words, street):
    chat = Chat(world, "ADDRESS_ISSUE")
    chat.says("19, 2nd Cross, Tower B, HAL Road, 560038, near the water tank")
    assert street in chat.says(words)


def test_only_the_letter_of_the_flat_changes(world):
    chat = Chat(world, "ADDRESS_ISSUE")
    chat.says("Flat B-12, Green Meadows, Saibaba Colony, 641012, near the temple")
    assert "Flat D-12, Green Meadows" in chat.says("sorry, B illa D-12")
    chat.says("yes D-12")
    assert chat.writes == ["address"]


def test_trouble_with_change_ends_in_a_payment_link_and_no_visit(world):
    chat = Chat(world, "COD_NOT_READY")
    chat.says("delivery ke time change ka jhanjhat rehta hai", "payment link bhej do", "haan")
    assert chat.writes == ["prepaid"]


def test_a_reason_we_do_not_know_is_not_made_up(world):
    chat = Chat(world, "OUT_OF_DELIVERY_AREA")
    assert "could not reach you" not in str(chat.opening) and "did not note a clear reason" in str(chat.opening)


def test_a_stop_at_the_end_of_a_very_long_message_counts(world):
    chat = Chat(world, "ADDRESS_ISSUE")
    chat.says("the parcel was late and nobody told me anything " * 40 + ". STOP")
    assert chat.writes == ["stop"]


def test_no_calls_please_reaches_the_courier_and_is_no_opt_out(world):
    chat = Chat(world, "CUSTOMER_NOT_REACHABLE")
    assert "will not call you" in str(chat.says("do not call me"))
    chat.says("tomorrow morning")
    chat.says("yes")
    assert chat.writes == ["book"]
    with store.session() as db:
        assert COURIER_NOTES["no_call"] in str(db.scalars(select(TmsWrite)).one().payload)
