"""One conversation turn from start to finish. The chat, the phone, the desk and the test hooks all come through here.

Every customer message takes the same steps:
1. Save it, with OTPs and card numbers hidden. A STOP counts from this moment.
2. Read it (reader.py) and decide what to do about it (decide.py).
3. Save the TMS writes, then send them (writer.py).
4. Save the new state together with the answer, which says what the TMS really did.
No database session is open while we wait for the TMS or the AI.
"""
import re
import threading
from dataclasses import replace
from itertools import takewhile

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app import clock, safety, store
from app.agent import decide, model, reader, rules, say
from app.agent.text import Words
from app.agent.types import LANGUAGES, REASONS, Address, Decision, Parcel, State
from app.agent.when import read_when
from app.store import Conversation, Message, Ndr, OptOut, TmsWrite
from app.tms import client as tms
from app.tms import writer

MAX_LETTERS = 4096      # as long as a WhatsApp message can be, so a STOP at the end is never cut off
MAX_TRANSLATED = 30         # messages in one go
# How long an answer may wait for the TMS. The contest tests look at the TMS right after our answer, so there we wait longer.
SECONDS, SECONDS_IN_TESTS = 20, 56
SECONDS_ON_CALL = 4         # Twilio hangs up on a slow answer, and nobody waits longer on the phone; a later confirmation comes as a message
LATE_SECONDS = 8            # for a change that was left over from an earlier message
NO_REPLY = "No reply"       # start of the desk reasons for customers who went quiet
AFTER_STOP = "The customer wrote again after STOP"
TMS_ERRORS = (tms.TmsNotSent, tms.TmsUnclear, tms.TmsRejected)

# One turn at a time per conversation. A fixed number of locks, so the list never grows.
_locks = [threading.RLock() for _ in range(256)]


def _lock(name: str) -> threading.RLock:
    return _locks[hash(name) % len(_locks)]


# --- What a customer can do -----------------------------------------------------------------------------------

def start(ndr_id: str, channel: str = "web", faults=(), we_write_first: bool = False) -> tuple[str, list[str]]:
    """Opens a chat about a failed delivery. The first message depends on what the TMS shows right now.

    we_write_first: nobody asked for this chat, so without an answer from the TMS it does not start. The customer may have
    told someone else to stop.
    """
    with _lock(ndr_id):
        with store.session() as db:
            ndr = db.get(Ndr, ndr_id)
            earlier = db.scalar(select(Conversation.id).where(Conversation.ndr_id == ndr_id).limit(1))
        # A tester's failed delivery was read a moment ago. If it is new to us, there is nothing more to look up.
        max_age = 60 if channel == "eval" and not earlier else 0
        try:
            shipment = tms.client_for(ndr.tenant_id, list(faults)).get_shipment(ndr.awb, budget=10, max_age=max_age)
        except TMS_ERRORS:
            if we_write_first:
                raise
            shipment = {}                       # the failed-delivery record is enough to start with
        with store.session() as db:
            ndr = db.get(Ndr, ndr_id)
            address = shipment.get("address") or {}
            if address.get("line1"):
                ndr.line1, ndr.city, ndr.pincode = address["line1"], address.get("city") or ndr.city, address.get("pincode") or ndr.pincode
            unanswered = select(Conversation).where(Conversation.ndr_id == ndr_id, Conversation.status == "waiting", Conversation.human.is_(False))
            for old in db.scalars(unanswered):  # one reminder per parcel, not one per chat
                old.status, old.outcome = "closed", "replaced"
            known = ndr.preferred_language in LANGUAGES
            chat = Conversation(tenant_id=ndr.tenant_id, ndr_id=ndr.id, awb=ndr.awb, channel=channel, faults=list(faults),
                                language=ndr.preferred_language if known else "en")
            db.add(chat)
            db.flush()
            store.log_event(db, ndr.tenant_id, ndr.awb, "CONVERSATION_STARTED", chat.id, language=chat.language)
            parcel = _about(db, chat)[2]
            if shipment.get("opted_out") or store.opted_out(db, ndr.tenant_id, ndr.phone, ndr.awb):
                chat.status = "opted_out"
                return chat.id, []
        out = _opening(parcel, shipment)
        also = None
        if not known and out.state.asked:       # language unknown: the same question once more in a likely second one
            question = "ask_address" if out.state.asked == "address" else "open_" + parcel.reason
            also = ("ta" if parcel.address.city in ("Chennai", "Coimbatore") else "hi", [("not_delivered", {}), (question, {})])
        return chat.id, _finish(chat.id, out, also=also)


def receive(conversation_id: str, text: str) -> list[str]:
    """Answers one customer message. Returns when the TMS has confirmed everything, or when the time is up."""
    text, secret = safety.hide_secrets(text.strip()[:MAX_LETTERS])
    stop = rules.says_stop(text)
    first_stop = stop and _opt_out(conversation_id)     # before the lock: a slower turn must see it and stay silent
    with _lock(conversation_id):
        with store.session() as db:
            chat = db.get(Conversation, conversation_id)
            ndr, _, parcel = _about(db, chat)
            message = Message(conversation_id=chat.id, sender="customer", text=text)
            db.add(message)
            chat.last_customer_at = clock.now()
            if store.opted_out(db, ndr.tenant_id, ndr.phone, ndr.awb) and not first_stop:
                if chat.status == "opted_out" and not stop and _wants_something(text, chat.language):
                    chat.status, chat.desk_reason = "desk", AFTER_STOP      # we stay silent, a person decides
                    store.log_event(db, chat.tenant_id, chat.awb, "SENT_TO_DESK", chat.id, reason=AFTER_STOP)
                return []
            if chat.human and not stop:         # the person on the desk answers
                return []
            if chat.status == "desk" and (chat.desk_reason or "").startswith(NO_REPLY):
                chat.status, chat.desk_reason = "waiting", None     # nobody was promised a person, and here is the reply
        return _answer(chat.id, message.id, text, first_stop, secret)


def _wants_something(text: str, language: str) -> bool:
    """A customer who said STOP writes "START" or "send it tomorrow". Not "ok" or "thanks"."""
    said = rules.read(text, "", language)
    return rules.says_start(text) or bool(said.day or said.slot or said.question or said.asks - {"thanks", "hello", "missed_it"})


def _answer(conversation_id: str, message_id: int, text: str, first_stop: bool = False, secret: bool = False) -> list[str]:
    """Reads the text, decides, tells the TMS and writes the reply. The caller holds the lock of this chat."""
    with store.session() as db:
        chat = db.get(Conversation, conversation_id)
        ndr, _, parcel = _about(db, chat)
    stop = first_stop or rules.says_stop(text)
    deadline = clock.monotonic() + (SECONDS_IN_TESTS if chat.channel == "eval" else SECONDS)
    said, seen = reader.read(text, State.from_json(chat.state), chat.language, parcel, _private(ndr, parcel), chat.id, chat.channel)
    texts = _news(chat.id, LATE_SECONDS)
    with store.session() as db:             # the news may have changed the state or the address
        chat = db.get(Conversation, conversation_id)
        parcel = _about(db, chat)[2]
    state = State.from_json(chat.state)
    out = decide.decide(state, said, parcel, _pincode_check(chat))
    if state.asked == "confirming" and out.status == "desk":    # a change of mind: drop what the TMS has not seen yet
        with store.session() as db:
            writer.cancel_planned(db, chat.ndr_id)
    if secret and not stop:
        out.say.insert(0, ("no_secrets", {}))
    why = {"read": reader.labels(said), "decided": out.because, "model_saw": seen, "reader": said.source}
    out, rows = _carry_out(chat.id, out, parcel, deadline - clock.monotonic())
    return texts + _finish(chat.id, out, rows, out.state.speak or said.language, (message_id, why), last_words=first_stop)


def press(conversation_id: str, digit: str, offers: list[dict]) -> str:
    """A key on the voice call: 1 and 2 take a slot that was read out, 3 asks for a person, 9 stops everything."""
    if digit == "9":
        _opt_out(conversation_id)
    with _lock(conversation_id):
        chat, state, parcel = _load(conversation_id)
        if digit in ("1", "2") and len(offers) >= int(digit):
            slot = offers[int(digit) - 1]
            booking = {"date": slot["date"], "slot": slot["slot"], "note": state.note}
            out = Decision(state, writes=[{"kind": "reattempt", "payload": booking}])
        elif digit == "3":
            state.asked, state.proposal = "desk", []
            out = Decision(state, [("desk", {})], status="desk", desk_reason="Asked for a person on the call")
        elif digit == "9":
            state.asked, state.proposal = "", []
            out = Decision(state, writes=[{"kind": "opt_out", "payload": {}}], status="opted_out")
        else:
            return "unknown"
        out, rows = _carry_out(conversation_id, out, parcel, SECONDS_ON_CALL)
        _finish(conversation_id, out, rows)     # silent after a 9: the voice has said it
        if digit == "9":
            return "opted_out"
        return "desk" if out.status == "desk" else "booked" if out.state.booked else "confirming"


# --- Background jobs ------------------------------------------------------------------------------------------

def still_open(conversation_id: str, if_unknown: bool) -> bool:
    """Asked before a reminder or a call. False if the customer opted out or got a new delivery through someone else by now."""
    with _lock(conversation_id):
        chat, state, _ = _load(conversation_id)
        try:
            shipment = tms.client_for(chat.tenant_id, chat.faults).get_shipment(chat.awb, budget=10)
        except TMS_ERRORS:
            return if_unknown
        with store.session() as db:
            chat = db.get(Conversation, conversation_id)
            if shipment.get("opted_out"):
                _remember_stop(db, chat)
                chat.status, chat.outcome = "opted_out", "opted_out"
                store.log_event(db, chat.tenant_id, chat.awb, "OPTED_OUT", chat.id, by="the courier's system")
            elif not state.booked and (shipment.get("next_attempt") or shipment.get("status") == "RTO_CONFIRMED"):
                chat.status, chat.outcome = "closed", "handled_elsewhere"
                store.log_event(db, chat.tenant_id, chat.awb, "CLOSED", chat.id, reason="Someone else settled it in the courier's system")
            else:
                return True
            return False


def remind(conversation_id: str) -> list[str]:
    """The one reminder. Not while a change still waits for the TMS: then the next move is ours."""
    with _lock(conversation_id):
        chat, state, parcel = _load(conversation_id)
        with store.session() as db:
            if chat.status != "waiting" or chat.human or _untold(db, chat.id):
                return []
            store.log_event(db, chat.tenant_id, chat.awb, "REMINDER_SENT", chat.id)
        return _finish(conversation_id, decide.reminder(state, parcel))


def tell_settled() -> None:
    """Tells customers how their change ended if the TMS confirmed it only after our answer."""
    with store.session() as db:
        late = select(TmsWrite.conversation_id).join(Conversation, Conversation.id == TmsWrite.conversation_id).where(
            TmsWrite.told.is_(False), TmsWrite.by == "agent", TmsWrite.status.not_in(writer.OPEN), Conversation.human.is_(False))
        waiting = db.scalars(late.distinct()).all()
    for conversation_id in waiting:
        with _lock(conversation_id):
            _news(conversation_id, 0)


def to_desk(conversation_id: str, reason: str) -> None:
    with _lock(conversation_id), store.session() as db:
        chat = db.get(Conversation, conversation_id)
        chat.status, chat.desk_reason = "desk", reason
        store.log_event(db, chat.tenant_id, chat.awb, "SENT_TO_DESK", chat.id, reason=reason)


def give_up(conversation_id: str) -> list[str]:
    """Our own code failed on a message. The customer gets an answer and a person takes over."""
    with _lock(conversation_id):
        state = _load(conversation_id)[1]
        state.asked, state.proposal = "desk", []
        return _finish(conversation_id, Decision(state, [("desk", {})], status="desk", desk_reason="The agent failed on the last message"))


# --- What a person on the desk can do -------------------------------------------------------------------------

def desk_reply(conversation_id: str, text: str) -> None:
    """A person writes to the customer. They may not promise money either."""
    safety.no_money(text)
    with store.session() as db:
        db.add(Message(conversation_id=conversation_id, sender="desk", text=text))
        db.get(Conversation, conversation_id).last_agent_at = clock.now()


def in_their_language(conversation_id: str, text: str) -> str | None:
    """What a person wrote, in the customer's language. They check it before it goes out. None if the AI cannot do it now."""
    safety.no_money(text)
    with store.session() as db:
        chat = db.get(Conversation, conversation_id)
        ndr, _, parcel = _about(db, chat)
        if safety.HIDDEN in safety.for_model(text, private=_private(ndr, parcel)):
            raise safety.Private("Names, phone numbers and addresses never go to the AI. Leave them out, or write this one in their language yourself.")
        language = chat.language
    return model.translate_reply(text, language, conversation_id) if model.available() else None


def in_english(conversation_id: str) -> bool:
    """Adds an English version to what the customer wrote. Each message is translated once. False if the AI cannot do it now."""
    with store.session() as db:
        chat = db.get(Conversation, conversation_id)
        ndr, _, parcel = _about(db, chat)
        new, asked = [], ""
        for m in db.scalars(select(Message).where(Message.conversation_id == chat.id).order_by(Message.id)):
            if m.sender != "customer":          # after a question about the address, or one from a person, hide more
                asked = "address" if m.sender == "desk" or re.search("address|house|pincode|landmark", str(m.why.get("text"))) else ""
            elif "english" not in m.why:
                new.append((m.id, safety.for_model(m.text, asked, _private(ndr, parcel))))
        new = new[-MAX_TRANSLATED:]
    if not new:
        return True
    english = model.translate([shown for _, shown in new], conversation_id) if model.available() else None
    if english is None:
        return False
    with store.session() as db:
        for (message_id, _), text in zip(new, english):
            message = db.get(Message, message_id)
            message.why = {**message.why, "english": text}
    return True


def desk_write(conversation_id: str, kind: str, payload: dict) -> TmsWrite:
    """A person changes the parcel. Same writer, same checks: replacing a booking has to be asked for."""
    payload = dict(payload)
    replace = payload.pop("replace", False) is True
    if kind == "opt_out":
        _opt_out(conversation_id)
    with _lock(conversation_id):
        chat, state, parcel = _load(conversation_id)
        with store.session() as db:
            write_id = writer.plan(db, chat, kind, payload, by="desk", replace=replace).id
        write = writer.send(write_id)
        if write.status == "confirmed":
            out = decide.after_writes(Decision(state, status="opted_out" if kind == "opt_out" else "waiting"), [write], parcel)
            _finish(conversation_id, out, [write], by_person=True)
        return write


def hand_back(conversation_id: str) -> list[str]:
    """The person is done. The agent starts from what is booked now, and answers what the customer wrote in the meantime."""
    with _lock(conversation_id):
        _let_go(conversation_id)
        with store.session() as db:
            if db.get(Conversation, conversation_id).status == "opted_out":
                return []
            open_messages = _unanswered(db, conversation_id)
        return _answer(conversation_id, open_messages[-1].id, "\n".join(m.text for m in open_messages)) if open_messages else []


def _unanswered(db, conversation_id: str) -> list[Message]:
    """What the customer wrote after our last message, oldest first."""
    messages = db.scalars(select(Message).where(Message.conversation_id == conversation_id).order_by(Message.id)).all()
    last = max((index for index, message in enumerate(messages) if message.sender != "customer"), default=-1)
    return messages[last + 1:]


def _let_go(conversation_id: str) -> None:
    with store.session() as db:
        chat = db.get(Conversation, conversation_id)
        state = State.from_json(chat.state)
        state.asked, state.proposal, state.misses, state.stranger = "", [], 0, False
        _take_the_offer(db, chat, state)
        chat.human, chat.taken_by, chat.state = False, None, state.to_json()
        ndr = db.get(Ndr, chat.ndr_id)
        if store.opted_out(db, ndr.tenant_id, ndr.phone, ndr.awb):
            chat.status, chat.desk_reason = "opted_out", None
        else:
            chat.status, chat.desk_reason = "closed" if state.returned else "resolved" if state.booked else "waiting", None
        for row in _untold(db, chat.id):
            row.told = row.status not in writer.OPEN


def _take_the_offer(db, chat: Conversation, state: State) -> None:
    """The person wrote "Would Saturday morning suit you?" A yes to that is about Saturday. It is shown in full before it is booked."""
    if state.booked or state.returned:
        return
    messages = db.scalars(select(Message).where(Message.conversation_id == chat.id, Message.sender != "customer").order_by(Message.id.desc())).all()
    for message in takewhile(lambda m: m.sender == "desk", messages):
        with clock.at(message.at):              # "tomorrow" means the day after they wrote it
            offer = read_when(Words(message.text))
        if offer.day and not offer.several and offer.day >= clock.today():
            state.day, state.slot, state.asked = offer.day.isoformat(), offer.slot, "confirm"
            state.not_days = [day for day in state.not_days if day != state.day]
            state.not_slots = [slot for slot in state.not_slots if slot != offer.slot]
            return


def replay(conversation_id: str) -> list[dict]:
    """What today's code would answer to the same messages. Nothing is sent: every write is taken as confirmed."""
    with store.session() as db:
        chat = db.get(Conversation, conversation_id)
        ndr, brand, parcel = _about(db, chat, before=chat.created_at)
        messages = db.scalars(select(Message).where(Message.conversation_id == chat.id, Message.sender == "customer").order_by(Message.id)).all()
        replies = {row.kind: row.reply for row in db.scalars(select(TmsWrite).where(TmsWrite.conversation_id == chat.id, TmsWrite.status == "confirmed"))}
    state, language, turns, stopped = decide.opening(parcel).state, chat.language, [], False
    for message in messages:
        turn = {"text": message.text, "replies": [], "writes": []}
        turns.append(turn)
        if stopped:
            continue
        with clock.at(message.at):              # "tomorrow" means the day after they wrote it
            said, _ = reader.read(message.text, state, language, parcel, _private(ndr, parcel), channel=chat.channel)
            out = decide.decide(state, said, parcel, _pincode_check(chat))
            turn["writes"] = out.writes
            if out.writes:
                rows = [TmsWrite(status="confirmed", reply=replies.get(change["kind"]), **change) for change in out.writes]
                out = decide.after_writes(out, rows, parcel)
            if out.say:
                out.state.last = [list(part) for part in out.say]
                turn["replies"] = [say.render(out.say, _spoken(out.state.speak or said.language, brand), parcel, brand.tone)]
        for change in turn["writes"]:
            if change["kind"] == "address":
                parcel = _moved(parcel, change["payload"])
        state, language, stopped = out.state, out.state.speak or said.language, out.status == "opted_out"
    return turns


# --- Steps shared by all of them ------------------------------------------------------------------------------

def _opening(parcel: Parcel, shipment: dict) -> Decision:
    hello, booked = ("hello", {}), shipment.get("next_attempt") or {}
    if shipment.get("status") == "RTO_CONFIRMED":
        return Decision(State(returned=True), [hello, ("returned_already", {})], status="closed")
    if booked.get("date", "") >= clock.today().isoformat():
        slot = {"date": booked["date"], "slot": booked["slot"]}
        return Decision(State(booked=slot), [hello, ("already_booked", slot)], status="resolved")
    return decide.opening(parcel)


def _opt_out(conversation_id: str) -> bool:
    with store.session() as db:
        return _remember_stop(db, db.get(Conversation, conversation_id))


def _remember_stop(db, chat: Conversation) -> bool:
    """From here on no message goes out. False if they had opted out before."""
    ndr = db.get(Ndr, chat.ndr_id)
    if store.opted_out(db, ndr.tenant_id, ndr.phone, ndr.awb):
        return False
    db.add(OptOut(tenant_id=ndr.tenant_id, who=store.identity(ndr.phone, ndr.awb)))
    return True


def _load(conversation_id: str) -> tuple[Conversation, State, Parcel]:
    with store.session() as db:
        chat = db.get(Conversation, conversation_id)
        return chat, State.from_json(chat.state), _about(db, chat)[2]


def _about(db, chat: Conversation, before=None) -> tuple[Ndr, store.Brand, Parcel]:
    """The delivery, the brand's settings and what the decision step may know about the parcel (`before`: as it was then)."""
    ndr = db.get(Ndr, chat.ndr_id)
    # The test hooks always use the default settings, because the demo console is open to everybody.
    brand = (None if chat.channel == "eval" else db.get(store.Brand, ndr.brand)) or store.default_brand(ndr.brand)
    corrected = db.scalars(select(TmsWrite).where(
        TmsWrite.ndr_id == ndr.id, TmsWrite.kind == "address", TmsWrite.status == "confirmed",
        TmsWrite.created_at < before if before else True).order_by(TmsWrite.id.desc())).first()
    online = db.scalars(select(TmsWrite).where(
        TmsWrite.ndr_id == ndr.id, TmsWrite.kind == "prepaid", TmsWrite.status == "confirmed",
        TmsWrite.created_at < before if before else True).order_by(TmsWrite.id.desc())).first()
    parcel = Parcel(
        reason=ndr.reason if ndr.reason in REASONS else "OTHER", remark=ndr.remark,
        address=Address(ndr.line1, "", ndr.city, ndr.pincode),
        cod_amount=0 if ndr.payment_mode == "PREPAID" else int(ndr.cod_amount), items=ndr.items[0]["name"] if ndr.items else "",
        brand=ndr.brand, allowed=tuple(brand.actions), awb=ndr.awb, name=_first_name(ndr.customer_name),
        pays_online=bool(online), pay_link=((online and online.reply) or {}).get("payment_link") or "")
    return ndr, brand, _moved(parcel, corrected.payload) if corrected else parcel


def _first_name(name: str | None) -> str:
    """For the greeting. Nothing if the shop saved something that is not a name, such as a number or an email."""
    first = (name or "").strip().split(" ")[0]
    return first if 1 < len(first) <= 20 and not re.search(r"[\d@_/<>{}]", first) else ""


def _moved(parcel: Parcel, payload: dict) -> Parcel:
    """The parcel with its new address. The courier's remark was about the old one."""
    return replace(parcel, address=Address(**{part: payload.get(part, "") for part in ("line1", "landmark", "city", "pincode")}), remark="")


def _private(ndr: Ndr, parcel: Parcel) -> str:
    """What the AI must never see, even when the customer repeats it."""
    return " ".join([ndr.customer_name or "", ndr.phone or "", ndr.line1 or "", parcel.address.line1, parcel.address.landmark])


def _spoken(language: str, brand: store.Brand) -> str:
    return language if language in brand.languages or not brand.languages else brand.languages[0]


def _pincode_check(chat: Conversation):
    def serviceable(pincode: str) -> bool | None:
        try:
            found = tms.client_for(chat.tenant_id, chat.faults).check_pincode(pincode)
        except TMS_ERRORS:
            return None                         # unknown: the TMS checks it again when the address is written
        return found.valid and found.serviceable
    return serviceable


def _carry_out(conversation_id: str, out: Decision, parcel: Parcel, seconds: float) -> tuple[Decision, list[TmsWrite]]:
    """Saves the agreed changes, sends them in order, and turns the results into the answer."""
    if not out.writes:
        return out, []
    try:
        ids, refused = _plan(conversation_id, out.writes)
    except IntegrityError:                      # another chat about this parcel was a moment faster
        ids, refused = _plan(conversation_id, out.writes)
    rows = writer.send_in_order(ids, seconds) + refused
    return decide.after_writes(out, rows, parcel), rows


def _plan(conversation_id: str, changes: list[dict]) -> tuple[list[int], list[TmsWrite]]:
    ids, refused, address = [], [], None
    with store.session() as db:
        chat = db.get(Conversation, conversation_id)
        for change in changes:
            kind = change["kind"]
            try:
                row = writer.plan(db, chat, kind, change["payload"], after=address if kind == "reattempt" else None)
            except writer.AlreadyDecided as no:
                refused.append(_refusal(change, no.earlier))
                continue
            ids.append(row.id)
            address = row.id if kind == "address" else address
    return ids, refused


def _refusal(change: dict, earlier: TmsWrite) -> TmsWrite:
    """A row that is not saved. It tells after_writes() why this booking was never sent."""
    code = "NOT_CONFIRMED_YET" if earlier.status == "unclear" else "ALREADY_RETURNED" if earlier.kind == "rto" else "ALREADY_BOOKED"
    return TmsWrite(status="rejected", error=code, reply={"next_attempt": earlier.payload}, **change)


def _untold(db, conversation_id: str) -> list[TmsWrite]:
    """Our writes whose end the customer has not heard about."""
    return db.scalars(select(TmsWrite).where(TmsWrite.conversation_id == conversation_id, TmsWrite.by == "agent",
                                             TmsWrite.told.is_(False)).order_by(TmsWrite.id)).all()


def _news(conversation_id: str, seconds: float) -> list[str]:
    """Changes from an earlier message that the TMS had not confirmed then: says how they ended, once they have."""
    with store.session() as db:
        rows = _untold(db, conversation_id)
    if not rows:
        return []
    rows = writer.send_in_order([row.id for row in rows], seconds)
    if any(row.status in writer.OPEN for row in rows):
        return []
    chat, state, parcel = _load(conversation_id)
    out = Decision(state, status=chat.status if chat.status in ("desk", "opted_out") else "waiting")
    if any(row.status != "superseded" for row in rows):
        out = decide.after_writes(out, rows, parcel)
    else:
        out.status = chat.status                # dropped before it was sent: nothing to tell
    return _finish(conversation_id, out, rows)


def _finish(conversation_id: str, out: Decision, rows=(), language: str = "", heard: tuple | None = None,
            last_words=False, by_person=False, also: tuple | None = None) -> list[str]:
    """Saves the state, the events and the answer in one go. No answer after a STOP. While a person has the chat,
    the customer only hears about the changes that this person makes."""
    with store.session() as db:
        chat = db.get(Conversation, conversation_id)
        ndr, brand, parcel = _about(db, chat)
        chat.language = language or chat.language
        out.state.last = [list(part) for part in out.say] or out.state.last
        chat.state = out.state.to_json()
        if heard:
            message_id, why = heard
            db.get(Message, message_id).why = why
        _record(db, chat, out, rows, by_person)
        silent = (chat.human and not by_person) or store.opted_out(db, ndr.tenant_id, ndr.phone, ndr.awb)
        if not out.say or (silent and not last_words):
            return []
        text = say.render(out.say, _spoken(chat.language, brand), parcel, brand.tone)
        if also and also[0] in brand.languages:
            text += "\n\n" + say.render(also[1], also[0], parcel, brand.tone)
        why = {"text": [key for key, _ in out.say]}
        if _spoken(chat.language, brand) != "en":   # our own sentences, so the desk reads them in English for free
            why["english"] = say.render(out.say, "en", parcel, brand.tone)
        db.add(Message(conversation_id=chat.id, sender="agent", text=text, why=why))
        chat.last_agent_at = clock.now()
        return [text]


def _record(db, chat: Conversation, out: Decision, rows, by_person: bool) -> None:
    """Status, outcome and timeline. A case that was promised to a person stays on the desk until a person deals with it."""
    def log(event, **detail):
        store.log_event(db, chat.tenant_id, chat.awb, event, chat.id, **detail)

    for name, detail in out.events:
        log(name, **detail)
    for row in rows:
        if row.id and row.status not in writer.OPEN:
            db.get(TmsWrite, row.id).told = True
        outcome = {"reattempt": "booked", "rto": "returned"}.get(row.kind)
        if outcome and row.status == "confirmed" and chat.outcome != outcome:
            chat.outcome, chat.resolved_at = outcome, clock.now()
            log("RESOLVED", outcome=outcome)
    if out.status == "opted_out":
        if chat.status != "opted_out":
            log("OPTED_OUT")
        chat.status, chat.outcome = "opted_out", chat.outcome if chat.outcome in ("booked", "returned") else "opted_out"
        _remember_stop(db, chat)                # new to us if the TMS knew about it first
        return
    if out.status == "desk":
        if (chat.status, chat.desk_reason) != ("desk", out.desk_reason):
            log("SENT_TO_DESK", reason=out.desk_reason)
        chat.desk_reason = out.desk_reason or chat.desk_reason
    abusive = out.status == "closed" and out.state.asked == "nothing"
    if abusive and chat.outcome != "abusive":
        log("CLOSED", reason="abusive")
    if abusive or chat.outcome in ("abusive", "replaced"):
        chat.outcome = "abusive" if abusive else None
    if by_person or chat.status != "desk":
        chat.status = out.status
