"""Decides what to do about a customer message. No database and no AI here: the same input gives the same answer.

The rules at the bottom of decide() run from top to bottom, and the first one that applies answers.
Two promises hold everywhere: a change goes to the TMS only after the customer said yes to exactly that change,
and a delivery that is booked is never booked again.
"""
import copy
import re
from datetime import date, timedelta
from typing import Callable

from app import clock
from app.agent.address import has_house, merge
from app.agent.calendar import delivery_days, open_slots
from app.agent.types import Address, Decision, Parcel, Reading, State

RETURN_REASON = {True: "Customer says they did not order this", False: "Customer does not want the parcel"}
DETAILS = {"address", "prepaid", "cod", "deliver", "anytime", "keep"}


def opening(parcel: Parcel) -> Decision:
    """The first message. It asks an open question and never assumes a slot."""
    asked = "address" if parcel.reason == "ADDRESS_ISSUE" else "when"
    return Decision(State(asked=asked), [("open_" + parcel.reason, {}), ("open_end", {})], because="First message for this failed delivery")


def decide(state: State, said: Reading, parcel: Parcel, serviceable: Callable[[str], bool | None]) -> Decision:
    """serviceable(pincode) is the TMS pincode check: True, False, or None if the TMS did not answer."""
    out = Decision(copy.deepcopy(state))
    if state.asked == "nothing" and not said.abusive:       # they calmed down after an abusive message
        out.state.asked = ""
    if said.stop:
        return _stop(out, said, parcel)
    if "wrong_number" in said.asks:
        return _to_desk(out, "wrong_number", "The number may belong to someone else")
    if "desk" in said.asks:
        out.writes = out.state.proposal if said.reply == "yes" else []
        return _to_desk(out, "desk", "The customer asked for a person")
    if state.returned:
        return _after_return(out, said)

    _notes(out, said, parcel)
    understood = (_return(out, said, parcel) or _yes(out, said, parcel) or _change_of_booking(out, said) or _abuse(out, said)
                  or _details(out, said, parcel, serviceable) or _no(out, said, parcel) or _later(out, said) or _thanks(out, said))
    if understood:
        out.state.misses = 0
        return out
    if out.say:                                 # we answered a question or refused a discount: back to the delivery
        out.because = out.because or "Answered, then came back to the delivery"
        return _ask_again(out, parcel)
    if said.off_topic:
        out.say.append(("redirect", {}))
        out.because = "Off topic, so back to the delivery"
        return _ask_again(out, parcel)
    out.state.misses += 1
    if out.state.misses >= 3:
        return _to_desk(out, "desk", "Three messages in a row that the agent did not understand")
    out.say.append(("redirect", {}))
    out.because = "Not understood, so the question is asked again"
    return _ask_again(out, parcel)


# --- Rules, in the order they are checked ---------------------------------------------------------------------

def _stop(out: Decision, said: Reading, parcel: Parcel) -> Decision:
    """Opt out now. A booking comes first only if this same message clearly agrees to one."""
    state, booking = out.state, []
    if said.reply == "yes" and state.proposal and not _is_return(state) and not _new_details(said):
        booking = state.proposal
    elif said.day and said.slot in open_slots(said.day) and "return" not in said.asks and not state.booked and "reattempt" in parcel.allowed:
        booking = [_change("reattempt", date=said.day.isoformat(), slot=said.slot, note="")]
    state.proposal, state.asked = [], ""
    out.writes = booking + [_change("opt_out")]
    out.status, out.because = "opted_out", "The customer asked us to stop"
    return out


def _after_return(out: Decision, said: Reading) -> Decision:
    if said.day or said.slot or said.asks & {"deliver", "keep", "address", "anytime"}:
        return _to_desk(out, "returned_already", "The customer wants the parcel again after the return was booked")
    out.say, out.status, out.because = [("returned_already", {})], "closed", "The return is already booked"
    return out


def _notes(out: Decision, said: Reading, parcel: Parcel) -> None:
    """Things to say before the main answer. They never decide anything alone."""
    if "nobody_came" in said.asks:
        out.say.append(("nobody_came", {}))
        out.events.append(("NOBODY_CAME", {}))
        out.because = "The customer says nobody came, which is flagged for the courier"
    if "call_first" in said.asks:
        out.state.note = "Please call the customer before arriving"
    elif "someone_else" in said.asks:
        out.state.note = "Someone else will receive the parcel"
    if "discount" in said.asks:
        out.say.append(("no_discount", {}))
        out.because = "Asked for money off, which nobody may promise"
    if said.question == "amount":
        out.say.append(("answer_amount", {"amount": parcel.cod_amount}) if parcel.cod_amount else ("answer_paid", {}))
    elif said.question == "paid":
        out.say.append(("paid_check", {"amount": parcel.cod_amount}) if parcel.cod_amount else ("answer_paid", {}))
    elif said.question == "why":
        out.say.append(("why_" + parcel.reason, {}))
    elif said.question == "item":
        out.say.append(("answer_item", {"items": parcel.items}))
    elif said.question in ("who", "open_box", "where", "other"):
        out.say.append(("answer_" + said.question, {}))


def _return(out: Decision, said: Reading, parcel: Parcel) -> bool:
    """A return cannot be undone, so it is asked once. Yes, or saying it again, confirms it."""
    state = out.state
    asked_before = _is_return(state)
    if "return" not in said.asks and not (asked_before and said.reply == "yes" and not _new_details(said)):
        return False
    if "rto" not in parcel.allowed:
        _to_desk(out, "desk", "The customer wants a return, which this brand handles by hand")
    elif asked_before and not (said.day or said.slot or said.asks & {"deliver", "keep"}):
        out.writes, out.because = state.proposal, "The customer confirmed the return"
    else:
        state.proposal = [_change("rto", reason=RETURN_REASON["not_ordered" in said.asks])]
        out.because = "A return cannot be undone, so it is confirmed once"
        _ask(out, "return", parcel)
    return True


def _yes(out: Decision, said: Reading, parcel: Parcel) -> bool:
    state = out.state
    if said.reply != "yes" or "discount" in said.asks:
        return False
    if state.asked == "pincode" and not said.address.pincode:       # "Is it still 400013?" "Yes"
        said.address = Address(said.address.line1, said.address.landmark, "", parcel.address.pincode)
        said.asks.add("address")
        return False
    if not state.proposal:
        if state.booked:
            out.say.append(("already_booked", state.booked))
            out.status, out.because = "resolved", "A second yes changes nothing"
            return True
        if state.asked in ("when", "") and not _new_details(said):
            said.asks.add("deliver")                                # "When should we come?" "Yes, please"
        elif not _new_details(said):
            out.because = "A yes, but the address is still missing"
            _ask(out, state.asked, parcel)
            return True
        return False
    if _is_return(state) or (_new_details(said) and not _agrees(state, said)):
        return False                                                # "yes, but in the evening" is a new wish
    out.writes, out.because = state.proposal, "The customer said yes to the change we showed"
    return True


def _change_of_booking(out: Decision, said: Reading) -> bool:
    """A booked delivery is never booked twice. Only a person can move it."""
    booked = out.state.booked
    same = (said.day is None or said.day.isoformat() == booked.get("date")) and (not said.slot or said.slot == booked.get("slot"))
    if not booked or (same and not said.not_days and not said.not_slots):
        return False
    out.say.append(("change_booked", booked))
    _to_desk(out, "", "The customer wants to move a delivery that is already booked")
    return True


def _abuse(out: Decision, said: Reading) -> bool:
    if not said.abusive or _new_details(said) or said.question or said.reply:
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
    if _is_return(state):                       # they chose delivery after all
        state.proposal = []
    _remember(state, said)
    wanted = {"address": bool(state.line1 or state.landmark or state.pincode or "address" in said.asks), "prepaid": state.prepaid,
              "reattempt": bool(said.day or said.slot or said.not_days or said.not_slots or said.asks & {"deliver", "anytime", "keep"})}
    missing = [kind for kind, wants in wanted.items() if wants and kind not in parcel.allowed]
    if missing:
        _to_desk(out, "desk", f"This brand handles this by hand: {', '.join(missing)}")
        return True
    if state.prepaid and not parcel.cod_amount:
        state.prepaid = False
        out.say.append(("answer_paid", {}))
    if (wanted["reattempt"] or state.day) and not state.booked:
        _choose_slot(out)
    if wanted["address"] and _address_question(out, said, parcel, serviceable):
        return True
    state.proposal = _proposal(state)
    out.because = out.because or "Shown to the customer for a yes before anything is written"
    if state.proposal:
        _ask(out, "confirm", parcel)
    elif state.booked:
        out.say.append(("already_booked", state.booked))
        out.status = "resolved"
    else:
        _ask(out, "when", parcel)
    return True


def _no(out: Decision, said: Reading, parcel: Parcel) -> bool:
    state = out.state
    if said.reply != "no" or state.booked:
        return False
    if _is_return(state):                       # "Shall I send it back?" "No"
        state.proposal = []
        out.say.append(("kept", {}))
        out.because = "The customer keeps the parcel"
        _ask(out, "when", parcel)
    elif state.proposal:                        # "Shall I book it?" "No"
        address = any(change["kind"] == "address" for change in state.proposal)
        state.proposal, state.day, state.slot, state.prepaid = [], "", "", False
        out.say.append(("nothing_changed", {}))
        out.because = "The customer said no, so nothing is written"
        _ask(out, "address" if address else "when", parcel)
    elif "discount" in said.asks:
        return False
    else:                                       # "When should we come?" "No"
        said.asks.add("return")
        return _return(out, said, parcel)
    return True


def _later(out: Decision, said: Reading) -> bool:
    if "later" not in said.asks:
        return False
    out.say.append(("later_ok", {}))
    out.because = "The customer will decide later"
    return True


def _thanks(out: Decision, said: Reading) -> bool:
    if "thanks" not in said.asks or said.off_topic or out.say or out.state.asked:
        return False
    out.say.append(("welcome", {}))
    out.status, out.because = "resolved" if out.state.booked else "waiting", "A thank-you needs no action"
    return True


# --- After the TMS answered -----------------------------------------------------------------------------------

def after_writes(out: Decision, results: list, parcel: Parcel) -> Decision:
    """Turns TMS results into the reply. results: rows with kind, payload, status, error and reply, in the order sent."""
    state = out.state
    stopping = out.status == "opted_out"
    state.proposal, state.asked = [], ""
    problem = ""
    for row in results:
        if row.kind == "opt_out":
            continue
        if row.status == "confirmed":
            _keep_result(out, row)
        elif row.status == "rejected":
            problem = row.error or "UNKNOWN"
        elif not any(key == "confirming" for key, _ in out.say):
            out.say.append(("confirming", {}))
    if stopping:
        booked = [values for key, values in out.say if key == "booked"]
        out.say = [("stopped_booked", booked[0])] if booked else [("stopped", {})]
        return out
    if out.status == "desk":
        return out
    if problem:
        return _refused(out, problem, parcel)
    if state.returned:
        out.status = "closed"
    elif state.booked:
        out.status = "resolved"
    elif not any(key == "confirming" for key, _ in out.say):
        state.proposal = _proposal(state)       # something new came along with the yes
        _ask(out, "confirm" if state.proposal else "when", parcel)
    return out


def _keep_result(out: Decision, row) -> None:
    state = out.state
    if row.kind == "reattempt":
        state.booked = {"date": row.payload["date"], "slot": row.payload["slot"]}
        state.day = state.slot = state.note = ""
        out.say.append(("booked", state.booked))
    elif row.kind == "address":
        state.line1 = state.landmark = state.city = state.pincode = ""
        out.say.append(("address_saved", {}))
    elif row.kind == "prepaid":
        state.prepaid = False
        link = (row.reply or {}).get("payment_link") or ""
        out.say.append(("prepaid_sent", {"link": link}) if link else ("prepaid_noted", {}))
    elif row.kind == "rto":
        state.returned, state.booked = True, {}
        out.say.append(("returned", {}))


def _refused(out: Decision, code: str, parcel: Parcel) -> Decision:
    """The TMS said no. If the customer can fix it, ask; otherwise a person takes over."""
    state = out.state
    if code in ("BAD_PINCODE", "NOT_SERVICEABLE"):
        out.say.append(("unserviceable", {"pincode": state.pincode}))
        state.pincode = ""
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


def _is_return(state: State) -> bool:
    return bool(state.proposal) and state.proposal[0]["kind"] == "rto"


def _new_details(said: Reading) -> bool:
    return bool(said.day or said.slot or said.not_days or said.not_slots or said.asks & DETAILS)


def _agrees(state: State, said: Reading) -> bool:
    """True if the details only repeat what we proposed: "yes, tomorrow morning is fine"."""
    trial = copy.deepcopy(state)
    if said.not_days or said.not_slots:
        return False
    _remember(trial, said)
    before = Address(state.line1, state.landmark, "", state.pincode)
    after = Address(trial.line1, trial.landmark, "", trial.pincode)
    if any(change["kind"] == "address" for change in state.proposal) and before != after:
        return False
    return (trial.day, trial.slot) == (state.day, state.slot) and not (trial.prepaid != state.prepaid and state.prepaid)


def _remember(state: State, said: Reading) -> None:
    if said.address != Address():
        known = merge(Address(state.line1, state.landmark, state.city, state.pincode), said.address, adding=state.asked == "pincode")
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
        state.slot = said.slot
        state.not_slots = [slot for slot in state.not_slots if slot != said.slot]
    if said.asks & {"prepaid", "cod"}:
        state.prepaid = "prepaid" in said.asks


def _choose_slot(out: Decision) -> None:
    """Turns "tomorrow", "evening" or "any time" into one slot that can be booked, and says so if we had to change it."""
    state, today = out.state, clock.today()
    wanted = date.fromisoformat(state.day) if state.day else None
    free = {day: [slot for slot in open_slots(day) if slot not in state.not_slots]
            for day in delivery_days() if day.isoformat() not in state.not_days}
    free = {day: slots for day, slots in free.items() if slots}
    first = wanted or today + timedelta(days=1)
    days = [day for day in free if day >= first] or list(free)[-1:]
    if state.slot:
        days = [day for day in days if state.slot in free[day]] or days
    if not days:
        state.day = state.slot = ""
        return
    day = days[0]
    if wanted and day != wanted:
        note = "sunday" if wanted.weekday() == 6 else "too_far" if wanted > day else "slot_gone"
        out.say.append((note, {"date": day.isoformat()}))
    elif state.slot and state.slot not in free[day]:
        out.say.append(("slot_gone", {}))
    state.day = day.isoformat()
    state.slot = state.slot if state.slot in free[day] else free[day][0]


def _address_question(out: Decision, said: Reading, parcel: Parcel, serviceable) -> bool:
    """Asks for the first thing that is wrong or missing in the address. False if the address is complete."""
    state = out.state
    pincode = said.address.pincode
    if pincode:
        fits = bool(re.fullmatch(r"[1-9]\d{5}", pincode))
        if not fits or serviceable(pincode) is False:
            state.pincode, state.city = "", ""
            state.bad_pincodes += 1
            out.events.append(("PINCODE_REJECTED", {"pincode": pincode, "why": "not serviceable" if fits else "not a pincode"}))
            out.say.append(("unserviceable" if fits else "bad_pincode", {"pincode": pincode}))
            out.because = "The pincode check failed, so no address is written"
            if state.bad_pincodes >= 3:
                _to_desk(out, "desk", "Three pincodes in a row that we cannot deliver to")
            else:
                _ask(out, "pincode", parcel)
            return True
    remark = parcel.remark.lower()
    saved = "" if "house" in remark else parcel.address.line1       # the courier says the house number is missing
    known = merge(Address(line1=saved), Address(state.line1, state.landmark, state.city, state.pincode))
    if not has_house(known.line1):
        _ask(out, "house" if state.pincode else "address", parcel)
    elif not state.pincode:
        _ask(out, "pincode", parcel)
    elif not state.landmark and "landmark" in remark and state.asked != "landmark":
        _ask(out, "landmark", parcel)
    else:
        state.line1, state.city = known.line1, known.city or parcel.address.city
        return False
    out.because = "Part of the address is missing"
    return True


def _proposal(state: State) -> list[dict]:
    """What we know, as changes for the TMS. The address goes first, so the booking uses the right one."""
    changes = []
    if state.line1 and state.pincode:
        changes.append(_change("address", line1=state.line1, landmark=state.landmark, city=state.city, pincode=state.pincode))
    if state.prepaid:
        changes.append(_change("prepaid", mode="prepaid"))
    if state.day and state.slot and not state.booked:
        changes.append(_change("reattempt", date=state.day, slot=state.slot, note=state.note))
    return changes


def _ask(out: Decision, what: str, parcel: Parcel) -> None:
    """Every question we can ask. The same function repeats it later if the answer was about something else."""
    out.state.asked = what
    values = {}
    if what == "confirm":
        values = {"changes": out.state.proposal, "cash": 0 if out.state.prepaid else parcel.cod_amount}
        booking_only = [change["kind"] for change in out.state.proposal] == ["reattempt"]
        if booking_only and parcel.reason == "ADDRESS_ISSUE":       # let them see where the courier will go
            values["address"] = parcel.address.__dict__
    elif what == "pincode" and parcel.address.pincode and "pincode" not in parcel.remark.lower() and not out.state.bad_pincodes:
        values = {"saved": parcel.address.pincode}
    out.say.append(("ask_" + what, values))


def _ask_again(out: Decision, parcel: Parcel) -> Decision:
    if out.state.asked:
        _ask(out, out.state.asked, parcel)
    elif out.state.booked:
        out.status = "resolved"
        if not any(key == "already_booked" for key, _ in out.say):
            out.say.append(("already_booked", out.state.booked))
    else:
        _ask(out, "when", parcel)
    return out


def _to_desk(out: Decision, text: str, reason: str) -> Decision:
    out.status, out.desk_reason, out.because = "desk", reason, reason
    out.state.asked = ""
    if text:
        out.say.append((text, {}))
    return out
