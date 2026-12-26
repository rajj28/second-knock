"""Decides what to do about a customer message. No database and no AI here: the same input gives the same answer.

The rules in decide() run from top to bottom, and the first one that applies answers.
Three promises hold everywhere:
- a change goes to the TMS only after the customer said yes to exactly that change,
- a delivery that is booked is never booked again,
- after "stop" nothing more is asked or offered.
"""
import copy
import re
from dataclasses import asdict, replace
from datetime import date, timedelta
from typing import Callable

from app import clock
from app.agent.address import has_house, merge, without
from app.agent.calendar import delivery_days, open_slots
from app.agent.types import COURIER_NOTES, Address, Decision, Parcel, Reading, State

NOT_ORDERED = "Customer says they did not order this"
NOT_WANTED = "Customer does not want the parcel"
# Asks that change the delivery. A yes together with one of these may be a yes to something else than we showed.
DETAILS = {"address", "prepaid", "cod", "no_cash", "deliver", "anytime", "keep", *COURIER_NOTES}
ADDRESS_QUESTIONS = ("address", "house", "pincode")
WAY_IN = re.compile(r"(?:(?:\d+(?:st|nd|rd|th)?|ground|first|second|third|fourth|fifth|top|last|back|front|main|side|left|right|gate|floor|lift|entrance|door|no|number|se|from|wala|manzil|mala|मंजिल|गेट|नंबर|मेन|மாடி|கேட்|எண்)[ .,-]*)+", re.IGNORECASE)


def opening(parcel: Parcel) -> Decision:
    """The first message. It asks an open question and never assumes a slot."""
    address = parcel.reason == "ADDRESS_ISSUE"
    question = "ask_address" if address else "open_" + parcel.reason
    say = [("hello", {}), ("not_delivered", {}), ("why_" + parcel.reason, {}), ("gap", {}),
           (question, {}), ("gap", {}), ("open_end", {})]
    return Decision(State(asked="address" if address else "when"), say, because="First message for this failed delivery")


def reminder(state: State, parcel: Parcel) -> Decision:
    """The one reminder: the last question again. A slot that has passed since then is replaced by the next one."""
    out = Decision(copy.deepcopy(state), [("reminder", {})], because="No answer yet, so one reminder")
    _refresh_slot(out, parcel)
    return _ask_again(out, parcel)


def decide(state: State, said: Reading, parcel: Parcel, serviceable: Callable[[str], bool | None]) -> Decision:
    """serviceable(pincode) is the TMS pincode check: True, False, or None if the TMS did not answer."""
    return _with_new_notes(state, _decide(state, said, parcel, serviceable))


def _with_new_notes(before: State, out: Decision) -> Decision:
    """"Can my neighbour take it?" is answered with the note for the courier, also when the visit (which lists it) is not shown yet."""
    keys = [key for key, _ in out.say]
    if out.status == "waiting" and "ask_confirm" not in keys:
        new = [(wish, {}) for wish, note in COURIER_NOTES.items() if note in out.state.note and note not in before.note]
        place = next((at for at, key in enumerate(keys) if key.startswith("ask_")), len(keys))
        out.say[place:place] = [part for part in new if not (part[0] == "no_call" and "no_call_ok" in keys)]
    return out


def _decide(state: State, said: Reading, parcel: Parcel, serviceable: Callable[[str], bool | None]) -> Decision:
    out, said = Decision(copy.deepcopy(state)), copy.deepcopy(said)
    _speak(out.state, said)
    _will_he_call(out.state, said)
    _keep_old_address(out.state, said, parcel)
    _has_paid(out.state, said)
    _wants_a_change(state, said)
    _another_number(state, said)
    _take_out(out.state, said, parcel)
    if "day_later" in said.asks and _shown(state):          # later than the day we showed, not later than today
        shown = date.fromisoformat(state.day)
        said.day = shown + timedelta(days=2 if shown.weekday() == 5 else 1)
    if "day_earlier" in said.asks and _shown(state):
        shown = date.fromisoformat(state.day)
        before = shown - timedelta(days=2 if shown.weekday() == 0 else 1)
        if before in delivery_days():
            said.day = before
        else:
            said.asks.add("earlier")                         # the news that this is the first one
    if "bare_no" in said.asks and (state.address_saved or parcel.pay_link):    # they have just put the order right: no visit now, not a return
        said.asks, said.reply = said.asks - {"return"}, "no"
    if "home_no" in said.asks and (state.resting or state.asked == "confirm"):
        said.asks = said.asks - {"keep", "deliver", "go_ahead", "later"} | {"return"}
        said.reply = ""
    if "weekday_today" in said.asks and said.day and clock.today() in delivery_days() and any(part[0] in ("ask_when", "later_ok") for part in state.last):
        said.day = clock.today()                             # we wrote "we can come on Monday 21", and they answer "Monday"
    if "last_day" in said.asks and not said.day:             # "what is the latest day you can deliver?"
        said.day = delivery_days()[-1]
    if state.asked == "nothing" and not said.abusive:       # they calmed down after an abusive message
        if "upset" in said.asks and not _new_details(said):    # still scolding
            said.abusive = True
        else:
            out.state.asked = ""
    if said.stop:
        return _stop(out, said, parcel, serviceable)
    if state.stranger or "wrong_number" in said.asks:
        return _stranger(out)
    if _cancels_booking(state, said):
        out.events.append(("CANCEL_BOOKING", {}))
        return _to_desk(out, "cancel_booked", "The customer wants to cancel a delivery that is already booked", state.booked)
    if "other_parcel" in said.asks:
        return _to_desk(out, "other_parcel", "The customer wrote about another parcel")
    if "damaged" in said.asks:
        return _to_desk(out, "desk", "The customer says the parcel is damaged or was opened")
    if "missing" in said.asks:
        out.events.append(("MISSING_PARCEL", {}))
        return _to_desk(out, "missing", "Marked as delivered, but the customer does not have it")
    if "received" in said.asks and "return" not in said.asks:     # "it came twice, take this one back" is a return
        return _to_desk(out, "desk", "The customer says the parcel is already there")
    if "exchange" in said.asks:
        return _to_desk(out, "desk", "The customer wants an exchange or says the wrong item came")
    if "desk" in said.asks:
        out.writes = _agreed_to(out.state, said)
        return _to_desk(out, "desk", "The customer asked for a person")

    if said.question == "desk_when" or state.asked == "desk" and said.question in ("when", "hour", "call_time") and not (said.day or said.slot):                        # a person has the chat: no new visit is offered meanwhile
        out.say, out.because = [("answer_desk_when", {})], "Waiting for a person, and asks how long that takes"
        return out
    if "repeat" in said.asks and state.last and not (said.reply or said.day or said.slot or said.question or said.asks - {"repeat", "thanks", "deliver"}):
        out.say, out.because = [tuple(part) for part in state.last], "Asked us to say it again"
        return out
    if "address_ok" in said.asks and state.asked in ADDRESS_QUESTIONS:   # "the address is correct": then a new day is enough
        said.asks.add("deliver")
        said.reply = ""
    same = "same_address" in said.asks
    said.asks.discard("same_address")
    other = "not_that" in said.asks                         # "no refund", "I need no help"
    said.asks.discard("not_that")
    if other and state.asked in ("confirm", "when", "return") and not (said.day or said.slot or said.reply or said.question or said.asks - {"thanks"}):
        out.say, out.because = [("nothing_changed", {})], "Turned something down that is not the parcel"
        return _ask_again(out, parcel)
    if same and state.asked == "confirm" and not (said.day or said.slot or said.question or said.asks - {"address_ok", "thanks", "keep"}):
        out.say, out.because = [("nothing_changed", {})], "Does not want the address changed, and it was not"
        return _ask_again(out, parcel)
    if _only_an_impossible_day(state, said):
        return _to_desk(out, "desk", "The customer can only take a day that we cannot book")
    if "bereaved" in said.asks:
        if not (said.day or said.slot or said.asks & {"deliver", "return", "anytime"}):
            return _to_desk(out, "condolence", "There was a death in the family, so a person handles this with care")
        out.say.append(("sorry_loss", {}))
    if "upset" in said.asks and state.sorry and state.asked != "desk" and not (_new_details(said) or said.reply or said.question or "return" in said.asks):
        return _to_desk(out, "desk", "The customer is upset and has said so twice")
    if state.address_saved and state.asked == "when" and said.address == Address() and _new_details(said) and said.asks & {"address", "no_visit"} == {"address"} \
            and not (said.swap or said.day or said.slot or said.asks & {"deliver", "anytime", "prepaid", "no_cash", "keep"}):
        said.asks.discard("address")                                # "just change the address for now": it is done, so show what we have
        said.reply = ""
        out.say.append(("address_is_saved", {"address": asdict(_full_address(state, parcel))}))
    if "that_address" in said.asks:                                 # "yes, just change the address": the new one we have read out
        said.asks.discard("that_address")
        if said.address == Address() and any(change["kind"] == "address" for change in state.proposal):
            said.asks.discard("address")
            if not (said.reply or said.asks or said.day or said.slot):
                said.asks.add("deliver")                            # without a yes we show it once more
    if "else_return" in said.asks:                                  # "if you don't come there, send it back"
        if said.address.pincode and serviceable(said.address.pincode) is not False:
            said.asks.discard("return")                             # we do
        else:
            said.asks -= {"keep", "deliver", "address", "pincode"}
            said.asks.add("return")
            said.address = Address()
    _notes(out, said, parcel)
    if state.returned:
        return _after_return(out, said)
    understood = (_waiting(out, said, parcel) or _none_works(out, said) or _return(out, said, parcel) or _not_then(out, said, parcel) or _earlier(out, said, parcel) or _no_visit(out, said, parcel) or _unfinished(out, said) or _yes(out, said, parcel) or _change_of_booking(out, said)
                  or _abuse(out, said) or _details(out, said, parcel, serviceable) or _no(out, said, parcel)
                  or _later(out, said) or _thanks(out, said, parcel))
    same_question = understood and out.state.asked == state.asked and state.asked in ADDRESS_QUESTIONS
    if understood and not same_question:
        out.state.misses = 0
        return out
    if not understood and not out.say and ("missed_it" in said.asks or "hello" in said.asks and not state.greeted):
        out.state.greeted = out.state.greeted or "hello" in said.asks
        out.say.append(("missed_ok" if "missed_it" in said.asks else "hello_again", {}))
        out.because = "Says why the parcel was missed, so we ask for a day" if "missed_it" in said.asks else "Only a greeting"
        return _ask_again(out, parcel)
    if not understood and (out.say or said.off_topic or said.question == "fixed"):      # a question, a discount or small talk: back to the delivery
        out.because = out.because or ("Answered, then back to the delivery" if out.say else "Off topic, so back to the delivery")
        out.say = out.say or ([("redirect", {})] if said.off_topic else [])
        if out.say and out.say[-1][0] == "answer_saved_address" and out.state.asked in ADDRESS_QUESTIONS:    # it asks for the rest itself
            return out
        return _ask_again(out, parcel)
    if not understood and "no_landmark" in said.asks:
        out.because = "There is no landmark nearby"
        return _ask_again(out, parcel)
    out.state.misses += 1
    if out.state.misses >= 3:
        out.say = []
        return _to_desk(out, "desk", "Three messages in a row that did not answer the question")
    if understood:
        return out
    if said.asking:
        out.say, out.because = [("answer_other", {})], "A question we have no answer to, so a person is offered"
    else:
        out.say, out.because = [("not_understood", {})], "Not understood, so the question is asked again"
    return _ask_again(out, parcel)


# --- Rules, in the order they are checked ---------------------------------------------------------------------

def _stop(out: Decision, said: Reading, parcel: Parcel, serviceable) -> Decision:
    """Opt out. First comes what this same message clearly asks for: "send it Friday evening and stop messaging me"."""
    state, wishes = out.state, _agreed_to(out.state, said)
    refused = not wishes and "return" in said.asks and not state.returned
    not_theirs = state.stranger or "wrong_number" in said.asks   # the parcel is for somebody else to decide about
    if not_theirs:
        wishes = []
    elif refused and said.names_return and "rto" in parcel.allowed:
        wishes = [_return_change(said)]
    elif not wishes and not refused and (said.day and (said.slot or "deliver" in said.asks) or said.asks & {"address", "prepaid"}):
        trial = Decision(copy.deepcopy(state))
        _details(trial, said, parcel, serviceable)
        wishes = trial.state.proposal
    state.proposal, state.asked = [], ""
    out.writes = wishes + [_change("opt_out")]
    out.status, out.because = "opted_out", "The customer asked us to stop"
    if refused and not wishes:                              # "I want nothing, stop messaging": a return cannot be undone, and we can no longer ask
        out.because += ". The number may belong to someone else, so the parcel is not touched" if not_theirs else \
            " and does not want the parcel. They never agreed to a return, so none is booked"
        out.events.append(("REFUSED_AT_STOP", {}))
    return out


def _stranger(out: Decision) -> Decision:
    """Wrong number: nothing about the order is said from here on."""
    first, out.state.stranger = not out.state.stranger, True
    return _to_desk(out, "wrong_number" if first else "ask_desk", "The number may belong to someone else")


# Said and noted first, then the chat goes on with the delivery.
COMPLAINTS = {"extra_money": "EXTRA_MONEY", "rude": "RUDE_RIDER", "collect": "TOLD_TO_COLLECT", "complaint": "COMPLAINT"}


def _notes(out: Decision, said: Reading, parcel: Parcel) -> None:
    """Things to say before the main answer. They never decide anything alone."""
    if "nobody_came" in said.asks:
        out.say.append(("nobody_came", {}))
        out.events.append(("NOBODY_CAME", {}))
        out.because = "The customer says nobody came, which is flagged for the courier"
    for complaint, event in COMPLAINTS.items():
        if complaint in said.asks:
            out.say.append((complaint, {}))
            out.events.append((event, {}))
            out.because = "A complaint about the rider, which is noted for the team"
    if "upset" in said.asks and not out.state.sorry and not said.abusive:
        out.state.sorry = True
        out.events.append(("UPSET", {}))
        if not out.say:                                     # else we have just said sorry
            out.say.append(("sorry_trouble", {}))
        out.because = out.because or "The customer is upset: one apology, then the delivery"
    if said.odd_hour and (said.day or said.slot) and not out.state.booked:
        out.say.append(("no_such_hour", {}))
    if "date_first" in said.asks and said.day and not out.state.booked:
        out.say.append(("date_first", {}))
    if "not_yet" in said.asks and out.state.asked == "confirm" and not said.reply:
        out.say.append(("nothing_changed", {}))
    if "no_landmark" in said.asks:
        out.state.no_landmark = True
    if "ring" in said.asks and COURIER_NOTES["no_bell"] in out.state.note or "drop_notes" in said.asks and out.state.note:
        kept = [] if "drop_notes" in said.asks else [note for note in out.state.note.split("; ") if note != COURIER_NOTES["no_bell"]]
        out.state.note = "; ".join(kept)
        if not said.reply:                                  # show the visit again, without it
            said.asks.add("deliver")
    if "drop_notes" in said.asks:
        said.asks -= set(COURIER_NOTES)
    if "nobody_else" in said.asks and COURIER_NOTES["someone_else"] in out.state.note:     # the one who takes it is the customer
        said.asks.discard("someone_else")
        out.state.note = "; ".join(note for note in out.state.note.split("; ") if note != COURIER_NOTES["someone_else"])
        if not said.reply:
            said.asks.add("deliver")
    if "in_person" in said.asks:                            # the last wish about who takes it counts
        out.state.note = "; ".join(note for note in out.state.note.split("; ") if note != COURIER_NOTES["someone_else"])
    if said.asks & {"later", "return"}:                     # "my wife may have ordered it, I will ask her"
        said.asks.discard("someone_else")
    for wish, note in COURIER_NOTES.items():
        if wish in said.asks and note not in out.state.note:
            out.state.note = "; ".join(filter(None, [out.state.note, note]))
    if "no_call" in said.asks:
        out.say.append(("no_call_ok", {}))
        out.because = "Wants no calls: ours is left out and the courier gets a note"
    if "refund" in said.asks:
        out.say.append(("refund_nothing_paid", {}) if parcel.cod_amount else ("refund_not_ours", {}))
        out.because = "Asked about money back, which nobody may promise"
    elif "discount" in said.asks:
        out.say.append(("no_discount", {}))
        out.because = "Asked for money off, which nobody may promise"
    if parcel.pays_online:
        _paying_online(out, said, parcel)
    if "language" in said.asks:
        out.say.append(("language_ok", {}))
    if "other_language" in said.asks:
        out.say.append(("other_language", {}))
    if said.question == "wrong_amount":
        out.say.append(("amount_wrong", {"amount": parcel.cod_amount}) if parcel.cod_amount else ("answer_paid", {}))
    elif said.question == "amount":
        out.say.append(("answer_amount", {"amount": parcel.cod_amount}) if parcel.cod_amount else ("answer_paid", {}))
    elif said.question == "no_money":
        _no_money(out, said, parcel)
    elif said.question == "cash":
        out.say.append(("answer_cash", {"amount": parcel.cod_amount}) if parcel.cod_amount else ("answer_paid", {}))
        if out.state.prepaid:                               # we had offered the link, and now they would rather pay cash
            said.asks.add("cod")
    elif said.question in ("when", "link") and said.asks & {"prepaid", "send_link"} and any(change["kind"] == "prepaid" for change in out.state.proposal):
        if said.reply != "yes":                             # "when will the link come?", before the yes to it
            out.say.append(("link_after_yes", {}))
    elif said.question == "how_pay" and (out.state.prepaid or "prepaid" in said.asks) and parcel.cod_amount:
        pass                                                # the change we show next says it
    elif said.question == "how_pay":
        out.say.append((("answer_how_pay" if "prepaid" in parcel.allowed else "answer_cash"), {"amount": parcel.cod_amount}) if parcel.cod_amount else ("answer_paid", {}))
    elif said.question == "paid":
        out.say.append(("paid_check", {"amount": parcel.cod_amount}) if parcel.cod_amount else ("answer_paid", {}))
    elif said.question == "why":
        out.say.append(("why_" + parcel.reason, {}))
    elif said.question == "change":
        out.say.append(("answer_change", {"amount": parcel.cod_amount}) if parcel.cod_amount else ("answer_paid", {}))
    elif said.question in ("when", "hour"):                 # "When will it come?" is answered with a slot to agree to
        if said.question == "hour":
            out.say.append(("answer_hour", {}))
        said.asks |= set() if "later" in said.asks else {"deliver"}
    elif said.question == "which_address" and parcel.reason == "ADDRESS_ISSUE":    # it is in doubt, so they may see it
        if out.state.asked != "confirm":                    # the visit we ask about shows it anyway
            out.say.append(("answer_saved_address", {"address": asdict(_full_address(out.state, parcel))}))
    elif said.question == "location" and "address" in said.asks and said.address != Address():
        pass                                                # they wrote it out as well, and that is what we show
    elif said.question == "call_time":
        if out.state.asked != "desk":                       # else "a person will write to you here" is the answer
            out.say.append(("answer_call_time", {}))
    elif said.question == "payment_changed":
        shown = any(change["kind"] == "prepaid" for change in out.state.proposal)
        out.say.append(("answer_not_saved", {}) if shown else ("answer_how_pay", {"amount": parcel.cod_amount}) if parcel.cod_amount and "prepaid" in parcel.allowed else ("answer_other", {}))
    elif said.question == "saved":
        shown = any(change["kind"] == "address" for change in out.state.proposal)
        if out.state.address_saved or shown:
            out.say.append(("answer_not_saved" if shown else "address_saved", {}))
        elif parcel.reason == "ADDRESS_ISSUE":
            out.say.append(("answer_saved_address", {"address": asdict(_full_address(out.state, parcel))}))
        else:
            out.say.append(("answer_other", {}))
    elif said.question == "where" and (out.state.booked or out.state.returned):    # no day is left to choose
        out.say.append(("answer_where_set", {}))
    elif said.question == "returned" and out.state.returned or said.question == "fixed" and (
            out.state.booked or out.state.asked in ("confirming", "desk") or out.state.asked == "confirm" and said.reply == "yes"):
        pass                                                # what we say next tells them
    elif said.question == "no_reply" and out.state.booked:
        out.say.append(("answer_nothing_more", {}))
    elif said.question == "change_later" and out.state.booked:
        out.say.append(("answer_change_booked", {}))
    elif said.question == "nothing_more":
        if out.state.booked or out.state.returned:          # before that, what we ask next is the answer
            out.say.append(("answer_nothing_more", {}))
    elif said.question == "split" and not parcel.cod_amount:
        out.say.append(("answer_paid", {}))
    elif said.question and said.question != "link":         # no link was sent yet: "cash is fine" is all this can mean
        out.say.append(("answer_" + said.question, {}))


def _no_money(out: Decision, said: Reading, parcel: Parcel) -> None:
    """The cash is not there yet: offer to pay online or another day, unless they have named one already."""
    if said.day or said.slot or out.state.booked or out.state.prepaid or said.asks & {"prepaid", "no_cash", "desk", "return", "later"}:
        return
    said.reply = ""                                         # "no, the money is not ready" is about the money
    said.asks -= {"deliver", "go_ahead", "anytime", "soonest"}      # "send it after payday": we cannot guess that day
    if not parcel.cod_amount:
        out.say.append(("answer_paid", {}))
        return
    out.say.append(("answer_no_money" if "prepaid" in parcel.allowed else "answer_no_money_day", {}))
    out.because = "The cash is not ready, so we offer another way or another day"
    if out.state.asked == "confirm" and any(change["kind"] == "reattempt" for change in out.state.proposal):
        out.state.proposal, out.state.day, out.state.slot, out.state.asked = [], "", "", "when"


def _paying_online(out: Decision, said: Reading, parcel: Parcel) -> None:
    """The order was changed to online payment. No cash is due any more, and the TMS has no way back to cash."""
    if said.question in ("link", "how_pay", "no_money") or said.asks & {"send_link", "no_cash"}:
        out.say.append(("pay_link_again", {"link": parcel.pay_link}) if parcel.pay_link else ("prepaid_noted", {}))
    elif "prepaid" in said.asks or said.question == "payment_changed":        # "did the payment change or not?"
        out.say.append(("prepaid_sent", {"link": parcel.pay_link}) if parcel.pay_link else ("prepaid_noted", {}))
    elif said.question in ("amount", "change", "wrong_amount"):
        out.say.append(("amount_online", {"amount": parcel.cod_amount}))
    elif said.question == "paid":
        out.say.append(("paid_online", {}))
    elif "cod" in said.asks:
        out.say.append(("cash_after_link", {}))
    said.asks -= {"prepaid", "send_link", "no_cash", "cod"}
    if said.question in ("link", "how_pay", "no_money", "amount", "change", "paid", "wrong_amount", "payment_changed"):
        said.question = ""


def _after_return(out: Decision, said: Reading) -> Decision:
    out.say.append(("returned_already", {}))
    if said.day or said.slot or said.asks & {"deliver", "keep", "address", "anytime"}:
        return _to_desk(out, "desk", "The customer wants the parcel again after the return was booked")
    out.status, out.because = "closed", "The return is already booked"
    return out


def _waiting(out: Decision, said: Reading, parcel: Parcel) -> bool:
    """We wait for a person or for the TMS. A new wish while a booking is unclear could book twice, so a person takes it."""
    state, unclear = out.state, out.state.asked == "confirming"
    if state.asked not in ("desk", "confirming"):
        return False
    wish = "return" in said.asks or (_new_details(said) and not (unclear and _agrees(state, said)))
    if unclear and wish:
        _to_desk(out, "desk", "The customer wants a change while the TMS has not confirmed the last one")
        return True
    if wish or said.abusive or out.say:
        return False
    out.because = "Waiting for the TMS to confirm" if unclear else "Waiting for a person"
    _ask(out, state.asked, parcel)
    return True


def _return(out: Decision, said: Reading, parcel: Parcel) -> bool:
    """A return cannot be undone, so it is asked once. Yes, or saying it again, confirms it."""
    state = out.state
    agreed = state.asked == "return" and said.reply == "yes" and not _new_details(said)
    if "later" in said.asks or "no_visit" in said.asks and not (agreed or said.names_return) or not ("return" in said.asks or agreed):
        return False
    if state.booked and "cancel_visit" in said.asks:
        _to_desk(out, "change_booked", "The customer wants to cancel a delivery that is already booked", state.booked)
        return True
    if "rto" not in parcel.allowed:
        _to_desk(out, "desk", "The customer wants a return, which this brand handles by hand")
    elif state.asked == "return" and state.proposal and not (said.day or said.slot or said.asks & {"deliver", "keep"}):
        out.writes, out.because = state.proposal, "The customer confirmed the return"
    else:
        state.proposal = [_return_change(said)]
        out.because = "A return cannot be undone, so it is confirmed once"
        _ask(out, "return", parcel)
    return True


def _no_visit(out: Decision, said: Reading, parcel: Parcel) -> bool:
    """"Only the address, no booking": the visit is dropped, and an address we showed is saved if that is what they ask."""
    state = out.state
    if "no_visit" not in said.asks or said.day or said.slot or state.booked:
        return False
    state.day, state.slot, state.guessed, state.resting = "", "", False, True
    if state.asked == "desk" and not _new_details(said):              # a person has the chat already: "no booking" is news for them, not a return
        said.asks -= {"return", "deliver"}
        out.say.append(("nothing_changed", {}))
        return True
    if "address" in said.asks and said.address == Address() and not said.swap and (state.line1 or state.address_saved):
        said.asks.discard("address")                                # "only change the address": they already gave it
    if state.asked == "return":                                     # "no return, only the address, no date now"
        state.proposal, state.asked = [], "when"
        said.reply = ""
    said.asks -= {"keep", "deliver", "return"}                      # "don't send it back, I only said no visit now"
    if _new_details(said):
        return False
    if state.asked == "confirm":
        state.proposal = _proposal(state, parcel)                   # what is left of it
        if state.proposal and said.reply == "yes":
            out.writes, out.because = state.proposal, "Only the address we showed, without a visit"
            return True
        if state.proposal:
            out.because = "No visit for now, so only the rest is shown"
            _ask(out, "confirm", parcel)
            return True
    out.say.append(("later_ok", {}))
    out.state.asked, out.because = "when", "The customer wants no visit for now"
    return True


def _unfinished(out: Decision, said: Reading) -> bool:
    """"Yes ok but": something is still to come, so nothing is written and the question stays open."""
    if "unfinished" not in said.asks or out.state.asked != "confirm":
        return False
    out.say.append(("go_on", {}))
    out.because = "The yes ends in a 'but', so nothing is written yet"
    return True


def _yes(out: Decision, said: Reading, parcel: Parcel) -> bool:
    state = out.state
    if _wants_the_link(state, said):
        said.reply = "yes"
    if said.reply != "yes" or "discount" in said.asks:
        return False
    if state.asked == "confirm" and state.proposal:
        _way_in(state, said)
        if said.odd_hour and (said.day or said.slot):
            return False                                            # "yes, at 6 in the morning, right?": not at that hour
        if _new_details(said) and not _agrees(state, said) or _wants_to_pay_online(state, said, parcel):
            return False                                            # "yes, but in the evening" is a new wish
        if _refresh_slot(out, parcel):
            out.because = "The slot passed before the yes, so the next one is offered"
            _ask(out, "confirm", parcel)
        else:                                                       # built again, because the yes may carry a note
            out.writes, out.because = _proposal(state, parcel), "The customer said yes to the change we showed"
        return True
    if _new_details(said):
        return False
    if state.asked in ADDRESS_QUESTIONS:
        out.because = "A yes, but the address is still missing"
        _ask(out, state.asked, parcel)
        return True
    if state.booked:
        out.say.append(("already_booked", state.booked))
        out.status, out.because = "resolved", "A second yes changes nothing"
        return True
    if state.resting:
        return _thanks(out, said, parcel)
    if state.asked in ("when", "", "confirm"):                      # confirm: yes to the day a person on the desk offered
        said.asks.add("deliver")                                    # "When should we come?" "Yes, please"
    return False


def _wants_to_pay_online(state: State, said: Reading, parcel: Parcel) -> bool:
    """"Yes, but I have no cash", "yes, I will pay online", said to a card with nothing about the payment."""
    return bool(said.asks & {"prepaid", "no_cash"} and "cod" not in said.asks
                and not state.prepaid and not parcel.pays_online and parcel.cod_amount and "prepaid" in parcel.allowed)


def _wants_the_link(state: State, said: Reading) -> bool:
    """"Shall we send a link to pay online?" "Send the link, I will pay": the same wish again is a yes."""
    only_the_link = state.asked == "confirm" and [change["kind"] for change in state.proposal] == ["prepaid"]
    nothing_else = not (said.reply or said.doubt or said.question or said.asks - {"prepaid", "send_link", "no_cash", "thanks"})
    return only_the_link and "send_link" in said.asks and nothing_else and _agrees(state, said)


def _way_in(state: State, said: Reading) -> None:
    """"Yes, 3rd floor" or "yes, gate no 2" helps the courier find the door. It does not replace the saved address."""
    way_in = said.address.line1
    if WAY_IN.fullmatch(way_in) and [change["kind"] for change in state.proposal] == ["reattempt"] and not said.address.pincode:
        state.note = "; ".join(part for part in (state.note, f"Customer adds: {way_in}") if part)
        said.asks.discard("address")
        said.address = Address()


def _cancels_booking(state: State, said: Reading) -> bool:
    """"Cancel that booking" is about the day and not about the parcel. No tool of the TMS takes a booking back, so a person has to."""
    cancels = "cancel_booking" in said.asks or "no_visit" in said.asks
    said.asks.discard("cancel_booking")
    if not cancels or not state.booked:
        return False
    said.asks -= {"return", "not_yet", "no_visit", "later"}
    another = said.day and said.day.isoformat() != state.booked.get("date") or said.slot and said.slot != state.booked.get("slot")
    return not another                                      # "cancel the 9th, come on the 11th" is a change


def _change_of_booking(out: Decision, said: Reading) -> bool:
    """A booked delivery is never booked twice. Only a person can move it."""
    booked = out.state.booked
    same = (said.day is None or said.day.isoformat() == booked.get("date")) and (not said.slot or said.slot == booked.get("slot"))
    if not booked or (same and not said.not_days and not said.not_slots and not said.asks & {*COURIER_NOTES, "earlier", "day_later", "day_earlier", "not_then"}):
        return False
    if same and not said.not_days and not said.not_slots and said.asks & set(COURIER_NOTES):
        _to_desk(out, "wish_booked", "A wish for the courier after the booking", booked)
    else:
        reason, state = "The customer wants to change a delivery that is already booked", out.state
        if (said.day or said.slot) and not same:
            earlier = state.wish.get("date", booked["date"]) if state.wish and not said.day else booked["date"]
            state.wish = {"date": said.day.isoformat() if said.day else earlier, "slot": said.slot or ("" if said.day else state.wish.get("slot", ""))}
        if state.wish and state.wish["date"] in {str(day) for day in said.not_days}:
            state.wish = {}
        if state.wish:
            _to_desk(out, "change_noted", f"{reason}. They asked for: {state.wish['date']} {state.wish['slot']}".strip(), {**booked, "wish": state.wish})
        else:
            _to_desk(out, "change_booked", reason, booked)
    return True


def _abuse(out: Decision, said: Reading) -> bool:
    if not said.abusive or _new_details(said) or said.question or said.reply or "nobody_came" in said.asks:     # a real complaint in rough words
        return False
    out.say = [] if out.state.asked == "nothing" else [("abuse_close", {})]      # said once, then silence
    out.state.proposal, out.state.asked = [], "nothing"
    out.status, out.because = "closed", "Abusive message: one polite close, no argument"
    return True


def _details(out: Decision, said: Reading, parcel: Parcel, serviceable) -> bool:
    """The message gives an address, a time or a way to pay: ask for what is missing, or show the change."""
    state = out.state
    if not _new_details(said):
        return False
    if parcel.reason == "COD_NOT_READY" and _shown(state) and "prepaid" in said.asks and said.reply == "no" and not state.prepaid and not said.day:
        said.asks.add("forget_it")                                  # that day was for the cash
    if "keep" in said.asks and state.asked in ("when", "return", "") and not state.booked and not state.proposal and not (
            said.day or said.slot or said.not_days or said.not_slots or said.reply == "yes" or said.asks - {"keep", "thanks", "upset"} or any(vars(said.address).values())):
        out.say.append(("kept", {}))
        out.because = "The customer keeps the parcel"
        _ask(out, "when", parcel)
        return True
    state.proposal = []                                             # what we showed before no longer counts
    state.resting = "no_visit" in said.asks or state.resting and not (said.day or said.slot or said.asks & {"deliver", "anytime", "keep", "soonest"})
    _remember(state, said)
    if "no_cash" in said.asks and not said.asks & {"cod", "deliver"} and not (said.day or said.slot or said.not_days) and "prepaid" in parcel.allowed:
        state.offered_online = not state.prepaid                    # offered, and written only after a yes
        state.prepaid = True
    if state.prepaid and not parcel.cod_amount:
        state.prepaid = False
        out.say.append(("answer_paid", {}))
    wanted = {"address": _has_address(state) or bool(said.asks & {"address", "address_ok"}), "prepaid": state.prepaid,
              "reattempt": bool(said.day or said.slot or said.not_days or said.not_slots or said.asks & {"deliver", "anytime", "keep"})}
    by_hand = [kind for kind, wants in wanted.items() if wants and kind not in parcel.allowed]
    if by_hand:
        _to_desk(out, "desk", f"This brand handles this by hand: {', '.join(by_hand)}")
        return True
    if said.earliest and said.day and said.day > delivery_days()[-1] and not state.booked:
        return _away(out, "The customer is away until after the last day we can book")
    if state.guessed and "address" in said.asks and said.reply != "yes" and not (said.day or said.slot) and not state.booked:
        state.day = state.slot = ""                                 # they answered our suggestion with a new address
    named_a_time = said.day or said.slot or state.day or state.slot or said.asks & {"anytime", "soonest"}
    another_change = _has_address(state) or "address" in said.asks or state.prepaid
    if (named_a_time or wanted["reattempt"] and not another_change) and not state.booked:      # no time of our own on top of a new address
        state.guessed = not named_a_time
        _choose_slot(out, "soonest" in said.asks)
    if wanted["address"] and _address_question(out, said, parcel, serviceable):
        return True
    state.proposal = _proposal(state, parcel)
    out.because = out.because or "Shown to the customer for a yes before anything is written"
    if state.proposal:
        _ask(out, "confirm", parcel)
    elif state.booked:
        out.say.append(("already_booked", state.booked))
        out.status = "resolved"
    else:
        _ask(out, "when", parcel)
    return True


def _not_then(out: Decision, said: Reading, parcel: Parcel) -> bool:
    if not _rules_out_the_visit(out.state, said) or _new_details(said):
        return False
    _remember(out.state, said)
    out.state.proposal = []
    out.say.append(("not_then", {}))
    out.because = "Nobody is there at the time we showed, so we ask for another"
    _ask(out, "when", parcel)
    return True


def _earlier(out: Decision, said: Reading, parcel: Parcel) -> bool:
    """"Can it come earlier?" to the visit we showed: the first free one, or the news that this is it."""
    state = out.state
    if "earlier" not in said.asks or not _shown(state) or _new_details(said):
        return False
    first = next(((day.isoformat(), slot) for day in delivery_days() for slot in open_slots(day)
                  if day.isoformat() not in state.not_days and slot not in state.not_slots), None)
    if first and first != (state.day, state.slot):
        state.day, state.slot = first
        state.proposal = _proposal(state, parcel)
        out.because = "They want it earlier, so the first free slot is offered"
    else:
        out.say.append(("earliest", {}))
        out.because = "They want it earlier, but this is the first free slot"
    _ask(out, "confirm", parcel)
    return True


def _shown(state: State) -> bool:
    return bool(state.asked == "confirm" and state.day and state.slot and not state.booked)


def _is_part_of(some: str, line1: str) -> bool:
    some, line1 = (" ".join(re.findall(r"\w+", part.lower())) for part in (some, line1))
    return bool(re.search(r"\d", some)) and f" {some} " in f" {line1} "


def _another_number(state: State, said: Reading) -> None:
    """At the yes, "22 nahi 24" is about the day we showed, and "yes, the new address" about the address we showed."""
    changes = {change["kind"] for change in state.proposal}
    if 5 <= said.hour <= 8 and said.slot == "evening" and state.slot == "morning" and state.chosen:
        said.slot, said.odd_hour = "morning", True      # "6 baje bola na", from somebody who asked for the morning
    if said.plain_number and "address" in changes and said.address == Address() and not said.swap \
            and re.search(rf"(?<!\d){said.plain_number}(?!\d)", f"{state.line1} {state.landmark}"):
        said.day, said.slot, said.hour, said.not_days, said.not_slots = None, "", 0, set(), set()       # "yes, 24 is right" is their flat
    if "shown_address" in said.asks:
        said.asks.discard("shown_address")
        if "address" not in changes:
            said.asks.add("address")
            said.reply = ""
    if said.reply == "yes" and "address" in changes and said.address.line1 and not said.swap and _is_part_of(said.address.line1, state.line1):
        said.address = replace(said.address, line1="")                                  # "yes, D-12 it is" repeats what we showed
        if not (said.address.landmark or said.address.pincode):
            said.asks.discard("address")
    if not (said.swap and _shown(state)) or said.day or said.address.landmark or said.address.pincode:
        return
    wrong, right = said.swap
    shown, today = date.fromisoformat(state.day), clock.today()
    in_address = "address" in changes and re.search(rf"(?<!\d){re.escape(wrong)}(?!\d)", state.line1)
    days = [day for day in (today + timedelta(days=ahead) for ahead in range(15)) if str(day.day) == right]
    if wrong == str(shown.day) and days and not in_address:
        said.day, said.address, said.swap, said.reply = days[0], Address(), (), ""
        said.asks.discard("address")


def _will_he_call(state: State, said: Reading) -> None:
    """"Will he call before coming?" Until the visit is booked we can ask the rider to do so. After that a change needs a person, and an answer does not."""
    if said.question == "call_time" and "call_first" in said.asks:
        if state.booked and not state.proposal:
            said.asks.discard("call_first")
        else:
            said.question = ""


def _keep_old_address(state: State, said: Reading, parcel: Parcel) -> None:
    """"Use my old address" to a card with a new one: the new one is dropped, and the rest is shown again."""
    half = state.asked in ("address", "house", "landmark", "pincode")       # we were still asking for the rest of the new one
    if not said.asks & ({"old_address", "forget_it"} if half else {"old_address"}):
        return
    said.asks.discard("old_address")
    if state.booked or said.address != Address() or said.swap:
        return
    if not half and not _has_address(state):
        said.asks.add("same_address")                       # the card shows the saved one already
        return
    if half:
        said.asks.discard("forget_it")
        state.bad_pincodes = 0                              # it was the new one's
    state.line1 = state.landmark = state.city = state.pincode = ""
    said.asks -= {"address", "pincode", "keep", "deliver", "change", "not_quite"}
    said.asks |= {"address_ok", "deliver"}
    said.reply = ""


def _has_paid(state: State, said: Reading) -> None:
    """The card says they will pay online. "Ok, I already paid" agrees to no payment."""
    if state.asked == "confirm" and state.prepaid and said.question == "paid":
        said.reply = ""


def _wants_a_change(state: State, said: Reading) -> None:
    """"Reply YES, or tell us what to change." "Yes, change it" agrees to a new address, but not to a visit."""
    if "not_quite" in said.asks:                            # "Is this right?" "Almost", "there is a mistake"
        said.asks -= {"not_quite", "change", "deliver"}
        if state.asked == "confirm" and not state.booked:
            said.reply = "no"
    if "change" not in said.asks:
        return
    said.asks.discard("change")
    corrects = any(change["kind"] != "reattempt" for change in state.proposal)
    if state.asked == "confirm" and not (corrects and said.reply == "yes"):
        said.reply = "no"
    elif state.booked:
        said.asks.add("not_then")


def _take_out(state: State, said: Reading, parcel: Parcel) -> None:
    """'Why did you write "to thk"? Remove it.' The address is shown again without these words."""
    if not said.take_out or said.address.line1 or state.booked or not (_has_address(state) or parcel.reason == "ADDRESS_ISSUE"):
        return
    shown = _full_address(state, parcel)
    line1, landmark = shown.line1, said.address.landmark or shown.landmark
    for unwanted in said.take_out:
        line1, landmark = without(line1, unwanted), without(landmark, unwanted)
    if (line1, landmark) == (shown.line1, shown.landmark):
        return
    state.line1, state.landmark = line1, landmark
    said.address = replace(said.address, line1=line1, landmark=landmark if line1 else "")
    said.asks.add("address")
    said.asks -= {"discount", "drop_notes", "forget_it", "return"}
    said.reply = ""                                         # a yes in the same message was not to this new line
    if said.question in ("why", "item", "who", "trust", "other"):
        said.question = ""


def _speak(state: State, said: Reading) -> None:
    """"Hindi me bolo" holds for the rest of the chat, whatever they type in. Tamil after "hindi me bolo" ends it."""
    if "language" in said.asks:
        state.speak = said.language
    elif state.speak and "ta" in (state.speak, said.language) and not {state.speak, said.language} & {"en"} and state.speak != said.language:
        state.speak = ""
    said.language = state.speak or said.language


def _no(out: Decision, said: Reading, parcel: Parcel) -> bool:
    state = out.state
    if said.reply == "no" and state.booked and state.asked in ("", "confirm"):
        state.proposal, state.asked = [], ""
        out.say.append(("nothing_changed", {}))
        out.because = "The customer said no, so nothing is written"
        _ask_again(out, parcel)
        return True
    if said.reply != "no" or state.booked or state.asked in ADDRESS_QUESTIONS or "discount" in said.asks:
        return False
    if "later" in said.asks and state.asked == "confirm":           # "don't change anything, I will ask him and tell you"
        return False
    if state.asked == "return":                 # "Shall we send it back?" "No"
        state.proposal = []
        out.say.append(("kept", {}))
        out.because = "The customer keeps the parcel"
        _ask(out, "when", parcel)
    elif state.asked == "confirm":              # "Is this right?" "No"
        address = any(change["kind"] == "address" for change in state.proposal)
        state.proposal, state.day, state.slot, state.prepaid = [], "", "", False
        out.say.append(("nothing_changed", {}))
        out.because = "The customer said no, so nothing is written"
        _ask(out, "address" if address else "when", parcel)
    elif not state.asked:                       # "Anything else we can help with?" "No", to a person on the desk
        out.because = "A no, but not to the parcel: the visit is still open"
        _ask(out, "when", parcel)
    elif state.resting:                         # they told us to leave it for now
        return _thanks(out, said, parcel)
    elif said.abusive or said.asks & {"nobody_came", "missed_it", "upset", "ring"}:      # the no is about the rider
        return False
    elif state.address_saved or parcel.pay_link:                # that is done, and the visit can wait
        said.asks.add("later")
        return _later(out, said)
    elif said.question:                         # "I don't know what they ordered, see what you can do": they ask first
        out.because = "They asked something, and the visit is still open"
        _ask(out, "when", parcel)
    else:                                       # "When should we come?" "No"
        said.asks.add("return")
        return _return(out, said, parcel)
    return True


def _none_works(out: Decision, said: Reading) -> bool:
    """"Nothing this week works for me": asking for a day again would not help."""
    if "none_works" not in said.asks or out.state.booked or _new_details(said) or said.asks & {"return", "not_ordered", "keep", "later"}:
        return False
    return _away(out, "None of the days we can book works for the customer")


def _away(out: Decision, because: str) -> bool:
    out.state.proposal, out.state.day, out.state.slot = [], "", ""      # an earlier day would find nobody at home
    _to_desk(out, "away", because, {"date": delivery_days()[-1].isoformat()})
    return True


def _later(out: Decision, said: Reading) -> bool:
    """They need time. An "ok" after that must not write what we showed before, so it is shown again first."""
    if "later" not in said.asks:
        return False
    out.state.proposal = []
    if out.state.asked == "confirm":
        out.state.asked = "when"
    out.state.resting = True
    out.say.append(("later_ok", {}))
    out.because = "The customer will decide later"
    return True


def _thanks(out: Decision, said: Reading, parcel: Parcel) -> bool:
    resting = out.state.resting and out.state.asked == "when" and not said.question
    if resting and "go_ahead" in said.asks and out.state.day and not out.say:
        out.because = "The customer is back with a yes, so what we showed before is shown again"
        _ask(out, "confirm", parcel)
        return True
    if "thanks" not in said.asks and not resting or said.off_topic or out.say:
        return False
    out.say.append(("welcome", {}))
    out.because = "A thank-you is not a yes"
    if resting:
        return True
    if out.state.asked:
        _ask(out, out.state.asked, parcel)
    elif out.state.booked:
        out.status = "resolved"
    return True


# --- After the TMS answered -----------------------------------------------------------------------------------

def after_writes(out: Decision, rows: list, parcel: Parcel) -> Decision:
    """Turns TMS results into the reply. rows have kind, payload, status, error and reply, in the order they were sent."""
    state, before = out.state, out.say
    rows = [row for row in rows if row.kind != "opt_out"]
    refused = next((row for row in rows if row.status == "rejected"), None)
    unclear = any(row.status not in ("confirmed", "rejected") for row in rows)
    out.say = []
    for row in rows:
        if row.status == "confirmed":
            _keep_result(out, row)
    state.proposal, state.asked = [], ""
    if out.status == "opted_out":                   # say what was done and that we stop, and nothing else
        out.say.append(("stopped", {}))
        return out
    if out.status == "desk":
        out.say += before
        state.asked = "desk"
        return out
    out.say = before + out.say
    if refused:
        return _refused(out, refused, parcel)
    if unclear:
        _ask(out, "confirming", parcel)
    elif state.returned:
        out.status = "closed"
    elif state.booked:
        out.status = "resolved"
    elif state.resting:                             # "only the address"
        state.asked = "when"
        out.say.append(("later_ok", {}))
    else:                                           # the address is saved: now the day
        _ask(out, "when", parcel)
    return out


def _keep_result(out: Decision, row) -> None:
    state = out.state
    if row.kind == "reattempt":
        state.booked = {"date": row.payload["date"], "slot": row.payload["slot"]}
        state.day = state.slot = state.note = ""
        out.say.append(("booked", {**state.booked, "note": row.payload.get("note", "")}))
    elif row.kind == "address":
        state.line1 = state.landmark = state.city = state.pincode = ""
        state.address_saved = True
        out.say.append(("address_saved", {}))
    elif row.kind == "prepaid":
        state.prepaid = False
        link = (row.reply or {}).get("payment_link") or ""
        out.say.append(("prepaid_sent", {"link": link}) if link else ("prepaid_noted", {}))
    elif row.kind == "rto":
        state.returned, state.booked = True, {}
        out.say.append(("returned", {}))


def _refused(out: Decision, row, parcel: Parcel) -> Decision:
    """The TMS said no. If the customer can fix it, ask. Otherwise a person takes over."""
    state, code = out.state, row.error or "UNKNOWN"
    if code == "OPTED_OUT":
        out.say, out.status, out.because = [], "opted_out", "The TMS says this customer has opted out"
        return out
    if code == "ALREADY_BOOKED":                    # someone else booked it in the TMS since we asked
        state.booked = (row.reply or {}).get("next_attempt") or {}
        return _to_desk(out, "change_booked" if state.booked else "failed", "The TMS already has another booking", state.booked)
    if code == "ALREADY_RETURNED":
        state.returned = True
        out.say.append(("returned_already", {}))
        return _to_desk(out, "desk", "The TMS already has a return for this parcel")
    if code in ("BAD_PINCODE", "NOT_SERVICEABLE"):
        out.say.append(("unserviceable", {"pincode": row.payload["pincode"]}))
        state.pincode, state.bad_pincodes = "", state.bad_pincodes + 1
        _ask(out, "pincode", parcel)
    elif code == "BAD_ADDRESS":
        state.line1 = ""
        _ask(out, "house", parcel)
    elif code in ("BAD_DATE", "SUNDAY", "BAD_SLOT"):
        out.say.append(("slot_refused", {}))
        state.not_days, state.day, state.slot = state.not_days + [state.day], "", ""
        _ask(out, "when", parcel)
    else:
        return _to_desk(out, "failed", f"The TMS refused the change: {code}")
    out.because = f"The TMS refused it ({code}), so the customer is asked again"
    return out


# --- Helpers --------------------------------------------------------------------------------------------------

def _change(kind: str, **payload) -> dict:
    return {"kind": kind, "payload": payload}


def _return_change(said: Reading) -> dict:
    return _change("rto", reason=NOT_ORDERED if "not_ordered" in said.asks else NOT_WANTED)


def _only_an_impossible_day(state: State, said: Reading) -> bool:
    """"Only Sunday, no other day": offering Monday again would not help."""
    if "only_day" not in said.asks or state.booked or state.returned or said.asks & {"return", "keep"}:
        return False
    return said.day not in delivery_days() if said.day else bool(state.missed_day)


def _new_details(said: Reading) -> bool:
    return bool(said.day or said.slot or said.not_days or said.not_slots or said.asks & DETAILS)


def _agrees(state: State, said: Reading) -> bool:
    """True if the details only repeat what we proposed: "yes, tomorrow morning is fine"."""
    if said.not_days or said.not_slots:
        return False
    trial = copy.deepcopy(state)
    _remember(trial, said)
    same = [_squeeze(getattr(trial, name)) == _squeeze(getattr(state, name)) for name in ("line1", "landmark", "pincode", "day", "slot")]
    return all(same) and trial.prepaid >= state.prepaid and not ("address" in said.asks and said.address == Address() and not said.swap)


def _squeeze(value: str) -> str:
    return re.sub(r"[\s,.-]", "", value).lower()             # "B12" is "B 12"


def _agreed_to(state: State, said: Reading) -> list[dict]:
    """The change we showed, if this message says yes to it on the way to a person or to a stop."""
    agreed = said.reply == "yes" and (not _new_details(said) or _agrees(state, said)) and _still_open(state)
    return state.proposal if agreed else []


def _rules_out_the_visit(state: State, said: Reading) -> bool:
    """"Nobody will be home then", said to the visit we showed."""
    return bool(_shown(state) and "not_then" in said.asks and not (said.day or said.slot))


def _corrects(state: State, said: Reading) -> bool:
    """"No, the address is wrong. 3 Bharathi Salai": what stands around that street on our card was never a part of it."""
    ours, theirs = _squeeze(state.line1), _squeeze(said.address.line1)
    return state.asked == "confirm" and said.address_wrong and bool(re.search(r"\d", theirs)) and theirs != ours and theirs in ours


def _remember(state: State, said: Reading) -> None:
    if _rules_out_the_visit(state, said):
        if "all_day" in said.asks:
            state.not_days = state.not_days + [state.day]
        else:
            state.not_slots = state.not_slots + [state.slot]
        state.day = state.slot = ""
    if "forget_it" in said.asks and state.asked == "confirm" and "cod" not in said.asks:      # "forget it, I will pay online"
        state.day = state.slot = ""
    if "address_ok" in said.asks:
        state.address_ok = True
    elif "address" in said.asks and said.address == Address() and not said.swap:
        state.address_ok = False
    if "address" in said.asks and said.address == Address() and not said.swap:        # "the address is wrong", and no new one yet
        state.pincode = state.city = ""
        if "pincode" in said.asks:
            state.bad_pincodes += 1
        else:
            state.line1 = state.landmark = ""
    elif "address" in said.asks:
        rest = bool(said.address.pincode) and not state.pincode and said.reply != "no"           # the area and the pincode of an address that had none
        known = merge(Address(state.line1, state.landmark, state.city, state.pincode), said.address,
                      adding=state.asked == "pincode" or bool(said.address.city) or rest, swap=said.swap, whole=said.whole or _corrects(state, said), theirs=True)
        state.line1, state.landmark, state.city, state.pincode = known.line1, known.landmark, known.city, known.pincode
    ruled_out = {day.isoformat() for day in said.not_days}
    state.not_days = sorted(set(state.not_days) | ruled_out)
    state.not_slots = sorted(set(state.not_slots) | said.not_slots)
    if state.day in ruled_out:
        state.day = ""
    if state.slot in said.not_slots:
        state.slot = ""
    if said.day:
        state.day = said.day.isoformat()
        state.not_days = [day for day in state.not_days if day != state.day]
    if said.slot:
        state.slot, state.chosen = said.slot, True
        state.not_slots = [slot for slot in state.not_slots if slot != said.slot]
    if said.asks & {"prepaid", "cod"} or state.offered_online and (said.day or said.slot):    # they named a day instead of paying online
        state.prepaid = "prepaid" in said.asks
        state.offered_online = False


def _choose_slot(out: Decision, soonest: bool = False) -> None:
    """Turns "tomorrow", "evening" or "any time" into one slot that can be booked, and says so if we had to change it."""
    state, today = out.state, clock.today()
    wanted = date.fromisoformat(state.day) if state.day else None
    free = {day: [slot for slot in open_slots(day) if slot not in state.not_slots]
            for day in delivery_days() if day.isoformat() not in state.not_days}
    free = {day: slots for day, slots in free.items() if slots}
    first = wanted or (today if soonest else today + timedelta(days=1))
    days = [day for day in free if day >= first] or list(free)[-1:]
    if state.slot:
        days = [day for day in days if state.slot in free[day]] or days
    if not days:
        state.day = state.slot = ""
        return
    day = days[0]
    state.missed_day = wanted.isoformat() if wanted and day != wanted else ""
    if wanted and day != wanted:
        note = "sunday" if wanted.weekday() == 6 and wanted >= clock.today() else "too_far" if wanted > day else "slot_gone"
        out.say.append((note, {"date": day.isoformat()}))
    elif state.slot and state.slot not in free[day]:
        out.say.append(("slot_gone", {}))
    state.day = day.isoformat()
    state.slot = state.slot if state.slot in free[day] else free[day][0]


def _still_open(state: State) -> bool:
    """False if the slot we proposed has started since then."""
    return all(change["payload"]["slot"] in open_slots(date.fromisoformat(change["payload"]["date"]))
               for change in state.proposal if change["kind"] == "reattempt")


def _refresh_slot(out: Decision, parcel: Parcel) -> bool:
    """Swaps a proposed slot that has passed for the next open one. True if it had to."""
    if _still_open(out.state):
        return False
    _choose_slot(out)
    out.state.proposal = _proposal(out.state, parcel)
    return True


def _has_address(state: State) -> bool:
    return bool(state.line1 or state.landmark or state.pincode)


def _full_address(state: State, parcel: Parcel) -> Address:
    """The saved address with the customer's changes on top. A pincode that is in doubt is not taken over."""
    doubted = "pincode" in parcel.remark.lower() and not state.address_ok or state.bad_pincodes
    saved = Address(parcel.address.line1, "" if state.line1 else parcel.address.landmark, parcel.address.city,
                    "" if doubted else parcel.address.pincode)
    return merge(saved, Address(state.line1, state.landmark, state.city, state.pincode))


def _is_saved(address: Address, saved: Address) -> bool:
    """They typed the address we already have. There is nothing to change in it."""
    plain = lambda value: re.sub(r"[^\w]+", " ", value).strip().lower()
    return plain(address.line1) == plain(saved.line1) and address.pincode == saved.pincode and plain(address.landmark) in ("", plain(saved.landmark))


def _address_question(out: Decision, said: Reading, parcel: Parcel, serviceable) -> bool:
    """Asks for the first thing that is wrong or missing in the address. False if the address is complete."""
    state, pincode = out.state, said.address.pincode
    if pincode:
        fits = bool(re.fullmatch(r"[1-9]\d{5}", pincode))
        if not fits or serviceable(pincode) is False:
            state.pincode, state.city, state.bad_pincodes = "", "", state.bad_pincodes + 1
            out.events.append(("PINCODE_REJECTED", {"pincode": pincode, "why": "not serviceable" if fits else "not a pincode"}))
            out.say.append(("unserviceable" if fits else "bad_pincode", {"pincode": pincode}))
            out.because = "The pincode check failed, so no address is written"
            if state.bad_pincodes >= 3:
                _to_desk(out, "desk", "Three pincodes in a row that we cannot deliver to")
            else:
                _ask(out, "pincode", parcel)
            return True
    address = _full_address(state, parcel)
    missing_house = "house" in parcel.remark.lower() and not (state.address_ok or state.landmark or state.pincode)                # the courier says the saved one has no house number
    if "address" in said.asks and said.address == Address() and not said.swap:
        question = "pincode" if "pincode" in said.asks else "address"
    elif not has_house(state.line1 if missing_house else address.line1):
        question = "house" if state.pincode or "address_ok" in said.asks else "address"
    elif not address.pincode:
        question = "pincode"
    else:
        return False
    out.because = "Part of the address is missing"
    _ask(out, question, parcel)
    return True


def _proposal(state: State, parcel: Parcel) -> list[dict]:
    """What we know, as changes for the TMS. The address goes first, so the booking uses the right one."""
    changes = []
    if _has_address(state) and not _is_saved(_full_address(state, parcel), parcel.address):
        changes.append(_change("address", **asdict(_full_address(state, parcel))))
    if state.prepaid:
        changes.append(_change("prepaid", mode="prepaid"))
    if state.day and state.slot and not state.booked:
        changes.append(_change("reattempt", date=state.day, slot=state.slot, note=state.note))
    return changes


def _ask(out: Decision, what: str, parcel: Parcel) -> None:
    """Every question we can ask. The same function repeats it later if the answer was about something else."""
    state, values = out.state, {}
    if what == "confirm" and not state.proposal:                     # a person on the desk offered this day: now show it in full
        _choose_slot(out)
        state.proposal = _proposal(state, parcel)
        what = "confirm" if state.proposal else "when"
    state.asked = what
    if what == "confirm":
        new = next((change["payload"] for change in state.proposal if change["kind"] == "address"), None)
        show_saved = parcel.reason == "ADDRESS_ISSUE" and not new    # let them see where the courier will go
        address = new or (asdict(parcel.address) if show_saved else None)
        values = {"changes": state.proposal, "address": address, "cash": 0 if state.prepaid or parcel.pays_online else parcel.cod_amount,
                  "check_pincode": bool(new and not state.pincode),
                  "add_landmark": bool(address and not address["landmark"] and "landmark" in parcel.remark.lower() and not state.no_landmark)}
    if what == "when":
        values = {"not_days": list(state.not_days)}
    out.say.append(("ask_" + what, values))


def _ask_again(out: Decision, parcel: Parcel) -> Decision:
    if out.state.resting and out.state.asked == "when" and out.say and out.say[-1][0] not in ("not_understood", "redirect"):
        return out                                          # answered. They will name a day when they want one
    if out.state.asked:
        _ask(out, out.state.asked, parcel)
    elif out.state.booked:
        out.status = "resolved"
        out.say.append(("already_booked", out.state.booked))
    else:
        _ask(out, "when", parcel)
    return out


def _to_desk(out: Decision, text: str, reason: str, values: dict | None = None) -> Decision:
    out.status, out.desk_reason, out.because = "desk", reason, reason
    out.state.proposal, out.state.asked = [], "desk"
    out.say.append((text, values or {}))
    return out
