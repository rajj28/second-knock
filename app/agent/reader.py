"""Reads one customer message. Our rules (rules.py) read every message; the AI (model.py) reads it again if there is a key."""
import re

from app import safety
from app.agent import model, rules
from app.agent.types import Parcel, Reading, State

_PARCEL_NUMBER = re.compile(r"\bDLV[A-Z0-9]{6,}\b", re.I)


def read(message: str, state: State, language: str, parcel: Parcel, private: str = "", conversation_id: str | None = None,
         channel: str = "") -> tuple[Reading, str]:
    """What the message asks for, and the text the AI saw ("" if it was not asked). private: what we know about the customer."""
    others = {number.upper() for number in _PARCEL_NUMBER.findall(message)} - {parcel.awb.upper()}
    text = _PARCEL_NUMBER.sub(" ", message)         # its digits are no pincode and no house number
    said = rules.read(text, state.asked, language, parcel.cod_amount)
    if others:
        said.asks.add("other_parcel")
    if said.stop or _plain_yes(text, said) or not model.available(channel):
        return said, ""
    shown = safety.for_model(text, state.asked, private)
    form = model.read(shown, state, parcel, conversation_id)
    return (model.combine(said, form) if form else said), shown


def _plain_yes(message: str, said: Reading) -> bool:
    """"Yes" or "haan ji" and nothing else. There is nothing for the AI to find in it, and the customer waits for the booking."""
    return said.reply == "yes" and len(message.split()) <= 2 and not (said.asks or said.day or said.slot or said.question)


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
        "also": ", ".join(name for name, true in (("stop", said.stop), ("abusive", said.abusive), ("off topic", said.off_topic)) if true),
    }
    return {name: value for name, value in facts.items() if value}
