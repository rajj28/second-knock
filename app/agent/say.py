"""Turns a decision into the message a customer reads. The sentences are fixed (texts.py), only the values change."""
import re
from datetime import date

from app.agent import calendar
from app.agent.texts import TEXTS, day_text, weekday, when
from app.agent.types import COURIER_NOTES, LANGUAGES, Parcel


_FIRST_SENTENCE = re.compile(r"[^.।:\n]+[.।] (?=\S)")


def render(say: list, language: str, parcel: Parcel, tone: str = "warm") -> str:
    """One message with each part on its own line. say is the list of (text key, values) from a decision."""
    lines = []
    for key, values in say:
        if key == "gap":
            lines.append("")
            continue
        line = _confirm(values, language) if key == "ask_confirm" else _line(key, values, language, parcel, tone)
        sorry = _FIRST_SENTENCE.match(line)
        if sorry and any(said.startswith(sorry.group()) for said in lines):     # one "Sorry about that." is enough
            line = line[sorry.end():]
        if line not in lines:
            lines.append(line)
        if key == "booked":
            lines += _notes(values.get("note", ""), language)
    return "\n".join(lines)


def text(key: str, language: str, **values) -> str:
    return TEXTS[key][LANGUAGES.index(language)].format(**values)


def money(amount: float) -> str:
    return f"{amount:,.0f}"


def _line(key: str, values: dict, language: str, parcel: Parcel, tone: str) -> str:
    if key == "open_COD_NOT_READY" and "prepaid" not in parcel.allowed:
        key = "open_cash_only"
    if tone == "formal" and key + "_formal" in TEXTS:
        key += "_formal"
    known = {"brand": parcel.brand, "items": parcel.items, "tail": parcel.awb[-4:],
             "name": f" {parcel.name}" if parcel.name else "", **values}
    if isinstance(values.get("address"), dict):
        known["address"] = _address(values["address"])
    if "amount" in values:
        known["amount"] = money(values["amount"])
    if key == "open_end":
        known["cash"] = text("open_cash", language, amount=money(parcel.cod_amount)) if parcel.cod_amount else ""
    if key in ("ask_when", "later_ok"):
        days = [day for day in calendar.delivery_days() if calendar.open_slots(day)]
        days = [day for day in days if day.isoformat() not in values.get("not_days", ())] or days
        known["days"] = _one_of([f"{weekday(day, language)} {day.day}" for day in days], language)
    if values.get("date"):
        known["day"] = day_text(date.fromisoformat(values["date"]), language)
        known["when"] = when(values, language) if values.get("slot") else known["day"]
    if values.get("wish"):
        wish = values["wish"]
        known["wish"] = when(wish, language) if wish.get("slot") else day_text(date.fromisoformat(wish["date"]), language)
    return text(key, language, **known)


def _confirm(values: dict, language: str) -> str:
    """Reads back exactly what will be written, so a yes means one thing only."""
    lines = [text("confirm_start", language)]
    if values["address"]:
        lines.append(text("confirm_address", language, address=_address(values["address"])))
    lines += [text(key, language) for key in ("check_pincode", "add_landmark") if values[key]]
    for change in values["changes"]:
        kind, payload = change["kind"], change["payload"]
        if kind == "prepaid":
            lines.append(text("confirm_prepaid", language))
        elif kind == "reattempt":
            lines.append(text("confirm_reattempt", language, when=when(payload, language)))
            if values["cash"]:
                lines.append(text("confirm_cash", language, amount=money(values["cash"])))
            lines += _notes(payload.get("note", ""), language)
    return "\n".join(lines + [text("confirm_end", language)])


def _notes(note: str, language: str) -> list[str]:
    """The note is written in English for the courier. The customer reads it in their own language."""
    return [text(wish, language) for wish, english in COURIER_NOTES.items() if english in note]


def _one_of(names: list[str], language: str) -> str:
    """"Friday 25 or Saturday 26". The Tamil sentence says "these days" after a plain list."""
    word = {"en": " or ", "hinglish": " ya ", "hi": " या "}.get(language, ", ")
    return word.join(filter(None, [", ".join(names[:-1]), *names[-1:]]))


def _address(address: dict) -> str:
    place = " ".join(filter(None, [address.get("city"), address.get("pincode")]))
    return ", ".join(filter(None, [address.get("line1"), address.get("landmark"), place]))
