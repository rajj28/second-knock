"""Reads one customer message. Our rules (rules.py) read every message. The AI (model.py) reads it again if the rules found nothing
in it or if it is long. On 80 chats: AI on every message 152 calls and 76 right, this way 20 calls and 77, the rules alone 77 (evals/HISTORY.md)."""
import re

from app import safety
from app.agent import model, rules
from app.agent.types import Parcel, Reading, State

LONG = 12                   # words. In a longer message the rules may have found one wish and missed another
_PARCEL_NUMBER = re.compile(r"\bDLV[A-Z0-9]{6,}\b", re.I)


def read(message: str, state: State, language: str, parcel: Parcel, private: str = "", conversation_id: str | None = None,
         channel: str = "") -> tuple[Reading, str]:
    """What the message asks for, and the text the AI saw ("" if it was not asked). private: what we know about the customer."""
    others = {number.upper() for number in _PARCEL_NUMBER.findall(message)} - {parcel.awb.upper()}
    text = _PARCEL_NUMBER.sub(" ", message)         # its digits are no pincode and no house number
    said = rules.read(text, state.asked, language, parcel.cod_amount)
    if others:
        said.asks.add("other_parcel")
    if said.stop or _clear(text, said) or not model.available(channel):
        return said, ""
    shown = safety.for_model(text, state.asked, private)
    form = model.read(shown, state, parcel, conversation_id)
    return (model.combine(said, form) if form else said), shown


def _clear(message: str, said: Reading) -> bool:
    """The rules found something and the message is short: the AI has nothing to add, and the customer need not wait for it."""
    found = (said.reply or said.asks - {"thanks"} or said.day or said.slot or said.not_days or said.not_slots
             or said.question or said.abusive or said.off_topic or said.take_out)
    return bool(found) and len(message.split()) <= LONG


def labels(said: Reading) -> dict:
    """The reading in plain words, for the desk."""
    address = said.address
    facts = {
        "answer": said.reply,
        "day": said.day.isoformat() if said.day else "",
        "time": said.slot,
        "not on": ", ".join([day.isoformat() for day in sorted(said.not_days)] + sorted(said.not_slots)),
        "wants": ", ".join(sorted(said.asks)).replace("_", " "),
        "asks about": said.question,
        "address": ", ".join(filter(None, [address.line1, address.landmark, address.city, address.pincode])),
        "take out": ", ".join(said.take_out),
        "also": ", ".join(name for name, true in (("stop", said.stop), ("abusive", said.abusive), ("off topic", said.off_topic)) if true),
    }
    return {name: value for name, value in facts.items() if value}
