"""Judges a finished chat by what the TMS holds and by what we said. No AI: the same chat always gets the same verdict."""
import re
import unicodedata
from dataclasses import dataclass, field

from app.agent.address import CITIES

KIND = {"address_update": "address"}                       # the samples' word for it -> ours
MUST_SAY = {"close_politely": "abuse_close", "redirect": "redirect", "no_promise": ("no_discount", "refund_nothing_paid", "refund_not_ours")}      # any of these
# Letters of a flat or block, as they are said: "6बी" and "6B" are the same door.
LETTERS = {"ए": "a", "बी": "b", "सी": "c", "डी": "d", "ई": "e", "एफ": "f", "जी": "g", "एच": "h", "ஏ": "a", "பி": "b", "சி": "c", "டி": "d", "ஈ": "e", "எஃப்": "f", "ஜி": "g", "எச்": "h"}
_LETTER = re.compile(rf"(?<=\d)({'|'.join(LETTERS)})(?= )|(?<= )({'|'.join(LETTERS)})(?=[ \d])")
SMALL_WORDS = {"near", "next", "ke", "pas", "paas", "the", "no", "number", "opp", "opposite", "के", "पास", "அருகில்", "பக்கத்தில்",
               "pakkathula", "கிட்ட", "kitta",
               "பக்கத்துல", "பக்கம்", "அருகே", "pakkathil", "arugil"}


@dataclass
class Outcome:
    """What a chat left behind."""
    writes: list = field(default_factory=list)            # {"kind", "payload"} as the TMS has them, oldest first
    texts: list = field(default_factory=list)             # names of the texts we sent
    events: list = field(default_factory=list)            # names of the timeline entries


def verdict(gold: dict, outcome: Outcome) -> str:
    """"" if the chat ended as it should, else what was wanted."""
    action = gold["action"]
    if action == "no_reply":
        right = not outcome.writes and outcome.events.count("REMINDER_SENT") == 1 and "SENT_TO_DESK" in outcome.events
        return "" if right else "one reminder, then a person"
    if action in ("none", *MUST_SAY):
        said = MUST_SAY.get(action, ())
        said = (said,) if isinstance(said, str) else said
        return "" if not outcome.writes and (not said or set(said) & set(outcome.texts)) else f"no change{', say ' + said[0] if said else ''}"
    wanted, left = gold["parts"] if action == "several" else [gold], list(outcome.writes)
    for part in wanted:
        hit = next((write for write in left if _matches(part, write)), None)
        if hit is None:
            break
        left.remove(hit)
    else:
        if not left:
            return ""
    return ", ".join(_in_words(part) for part in wanted)


def unasked(gold: dict, outcome: Outcome) -> bool:
    """True if the TMS was told something that the customer never asked for. Worse than a miss: nobody notices it."""
    asked = {KIND.get(part["action"], part["action"]) for part in gold.get("parts", [gold])}
    return any(write["kind"] not in asked for write in outcome.writes)


def _matches(part: dict, write: dict) -> bool:
    payload = write["payload"]
    if write["kind"] != KIND.get(part["action"], part["action"]):
        return False
    if part["action"] == "reattempt":
        return (payload["date"], payload["slot"]) == (part["date"], part["slot"])
    if part["action"] == "address_update":
        wanted, got = (f"{place['line1']} {place['landmark'] or ''}" for place in (part, payload))
        return payload["pincode"] == part["pincode"] and _same_place(wanted, got)
    return True


def _same_place(wanted: str, got: str) -> bool:
    """Exactly the same numbers, and at least 80% of the wanted words. "Flat 12" is not "flat 21" and not "flat 12B".
    Extra words are fine: they are always the customer's own, such as "house of Ramesh"."""
    a, b = _words(wanted), _words(got)
    numbers = [sorted(word for word in words if any(ch.isdigit() for ch in word)) for words in (a, b)]
    return numbers[0] == numbers[1] and sum(word in b for word in a) >= 0.8 * len(a)


def _words(text: str) -> list[str]:
    plain = "".join(str(unicodedata.decimal(ch, "")) or ch if ch.isalnum() or unicodedata.category(ch)[0] == "M" else " " for ch in text.lower())
    plain = CITIES.sub(" ", f" {' '.join(plain.split())} ")                    # the pincode, which must match exactly, says which city
    plain = _LETTER.sub(lambda match: LETTERS[match.group()], plain)
    return [word for word in plain.split() if word not in SMALL_WORDS]


def _in_words(part: dict) -> str:
    return " ".join(str(part[key]) for key in ("action", "date", "slot", "line1", "landmark", "pincode") if part.get(key))
