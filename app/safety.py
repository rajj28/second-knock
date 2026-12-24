"""What must never get out: customers' details in logs and AI prompts, secrets typed into a chat, and money promises."""
import logging
import re
from functools import cache

from app.agent.address import read_address
from app.agent.text import EVERYDAY, Words, phrases, plain
from app.agent.when import read_when
from app.config import settings

HIDDEN = "[hidden]"
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(r"(?<!\d)(?:\+?91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
_KEY = re.compile(r"(?i)bearer\s+\S+|\b(?:sk-|AIza)[\w-]{10,}")

# 13 to 19 digits in a row, or in groups of four as printed on bank and Aadhaar cards. A delivery never needs one.
_CARD = re.compile(r"(?<!\d)(?:\d{13,19}|\d{4}(?:[ -]\d{4}){2,3}(?:[ -]\d{1,3})?|\d{4}[ -]\d{6}[ -]\d{5})(?!\d)")
# "pin 411021" is a pincode, so a plain "pin" is not in this list.
_SECRET = (r"(?:otp|one[ -]time password|cvv|cvc|(?:upi|atm|card)[ -]?pin|mpin|password|passcode|ओटीपी|ओ\.टी\.पी\.?|सीवीवी|पासवर्ड"
           r"|ஓடிபி|ஓ\.டி\.பி\.?|பாஸ்வேர்ட்)")
_BETWEEN = r"(?:[\s:,=-]|is|was|hai|he|no|number|code|my|the|mera|meri|yeh|ye|है|मेरा|मेरी|यह|ये|என்|நம்பர்|எண்)*"
_WORD_THEN_NUMBER = re.compile(rf"(?i)(?<!\w)({_SECRET}{_BETWEEN})\d{{3,8}}(?!\d)")
_NUMBER_THEN_WORD = re.compile(rf"(?i)(?<!\d)\d{{3,8}}({_BETWEEN}{_SECRET})(?!\w)")

_MONEY = phrases("""refund*, discount*, cashback*, compensat*, voucher*, coupon*, waive*, money back, money returned, free delivery, free shipping, delivery free, delivery is free, delivery will be free,
    free of cost, free of charge, for free, percent off, % off, paisa wapas, paise wapas, paisa vapas, paise vapas, muft*, रिफंड*, डिस्काउंट*, कैशबैक*, छूट, मुआवज*,
    पैसे वापस, पैसा वापस, मुफ्त*, फ्री डिलीवरी, फ्री में, ரீஃபண்ட்*, ரீபண்ட்*, டிஸ்கவுண்ட்*, கேஷ்பேக்*, தள்ளுபடி*, இலவச*, பணம் திரும்ப*, பணத்தை திருப்பி*,
    பணத்தைத் திருப்பி*, பணம் திருப்பி*, ஃப்ரீ டெலிவரி, panam thirumba*, panam thiruppi*, ilavasam*""")
# "You pay Rs 100 less", "Rs 50 off", "your money will be returned"
_AMOUNT_OFF = re.compile(r"(?<= )(?:(?:rs|₹|inr|rupees?) [0-9]+|[0-9]+ (?:rs|₹|rupees?|rupaye|रुपये|रुपए|ரூபாய்|%|percent|per cent))(?: [^ |]+){0,2} "
                         r"(?:off|less|back|kam|wapas|vapas|discount|कम|वापस|छूट|குறைவு|குறைச்சு|குறைத்து|திரும்ப[^ ]*|kammi[^ ]*)(?= )|"
                         r"(?<= )(?:pay|pays|paying) (?:[^ |]+ ){0,3}less(?= )|"
                         r"(?<= )(?:money|amount|payment|cash|paisa|paise|पैसा|पैसे) (?:[^ |]+ ){0,4}(?:return|returned|back|wapas|vapas|वापस|लौटा[^ ]*)(?= )|"
                         r"(?<= )(?:return|give|send|pay|get|transfer|credit) (?:you |your |the |back )*(?:money|amount|payment|cash)(?= )")
_NEW_SENTENCE = re.compile(r" (?:but|however|instead|lekin|magar|लेकिन|मगर|ஆனா|ஆனால்|aana|anal|and(?= (?:we|i|will|you|ll|then|also) )|aur(?= (?:hum|ham|apko|aapko|main) )|और(?= (?:हम|आपको|मैं) ))(?= )")
_REFUSING = phrases("""not, no, cannot, cant, never, unable, wont, dont, nobody, nahi, nahin, nhi, नहीं, नही, इनकार, இல்லை, முடியாது, மாட்டோம், முடியவில்லை, இயலாது,
    illa, illai, mudiyathu, mudiyadhu, maatom""")
_COMFORT = phrases("""no problem*, no worries, no worry, no issue*, dont worry, do not worry, not to worry, no doubt, chinta mat, chinta na, fikar mat, tension mat,
    koi baat nahi, koi dikkat nahi, चिंता मत, चिंता न, फिक्र मत, कोई बात नहीं, கவலை வேண்டாம், கவலைப்பட வேண்டாம், kavalai vendam""")


class MoneyPromise(ValueError):
    """Nobody may promise a refund, a discount or free delivery, on the desk either."""


class Private(ValueError):
    """The text holds something that may not go to the AI."""


def hide_secrets(message: str) -> tuple[str, bool]:
    """Takes card numbers, OTPs and passwords out before the message is saved. The second value says if there were any."""
    text = _CARD.sub(HIDDEN, message)
    text = _WORD_THEN_NUMBER.sub(rf"\1{HIDDEN}", text)
    text = _NUMBER_THEN_WORD.sub(rf"{HIDDEN}\1", text)
    return text, text != message


def promises_money(message: str) -> bool:
    """True for "we will refund you", not for "we cannot promise a refund". Each clause is judged alone."""
    words = Words(message)
    words.take(_COMFORT)
    clauses = [f" {part.strip()} " for clause in words.text.split("|") for part in _NEW_SENTENCE.split(clause)]
    return any((_MONEY.search(clause) or _AMOUNT_OFF.search(clause)) and not _REFUSING.search(clause) for clause in clauses)


def no_money(message: str) -> None:
    if promises_money(message):
        raise MoneyPromise("Nobody may promise a refund, a discount or free delivery. Please say it differently.")


def for_model(message: str, asked: str = "", private: str = "") -> str:
    """The message as the AI model may see it. private is what we already know about this customer: name, phone, address.

    Our own rules read addresses, so the model never needs one. While an address is expected or given, every word
    that is not ordinary talk is hidden. Otherwise unknown words stay, because the model has to read misspellings."""
    words = Words(message)
    when = read_when(words)
    _, address = read_address(words, when, asked)
    known = {plain(word) for word in re.findall(r"\w+", private) if len(word) > 2 and not _ordinary(plain(word))}
    strict = bool(address) or asked in ("address", "house", "pincode")
    named = _named(words)
    parts, end = [], 0
    for place, (start, stop) in enumerate(words.spans):
        raw = words.raw[start:stop]
        word = plain(raw)
        number = any(ch.isdigit() for ch in raw)
        hide = place in address or place in named or word in known or (number and len(re.findall(r"\d", raw)) > 4)
        if strict and place not in when.places and raw.strip(".,;:!?।॥()\n…"):
            hide = hide or number or not _ordinary(word)
        parts += [_gap(words.raw[end:start]), HIDDEN if hide else raw]
        end = stop
    text = _EMAIL.sub(HIDDEN, "".join(parts) + _gap(words.raw[end:]))
    return re.sub(rf"{re.escape(HIDDEN)}(?:[\s,./-]*{re.escape(HIDDEN)})+", HIDDEN, text).strip()


_NAME_FOLLOWS = re.compile(r"(?<= )(?:my name is|name is|my name|i am|im|this is|myself|mera nam|mera name|naam|nam|main|mai|मेरा नाम|नाम|मैं|en peru|en per|en peyar|naan|nan|என் பெயர்|என் பேரு|என் பேர்|பெயர்|நான்|"
                           r"mr|mrs|ms|miss|dr|shri|smt|श्री|श्रीमती|திரு|திருமதி)(?= )")


def _named(words: Words) -> set[int]:
    """Places of words that look like a name: after "my name is", or unknown words written with a capital inside a sentence."""
    tokens = words.text.split()
    raw = [words.raw[start:stop] for start, stop in words.spans]
    found = set()
    for match in _NAME_FOLLOWS.finditer(words.text):
        place = words.text.count(" ", 0, match.end())
        while place < len(tokens) and place < words.text.count(" ", 0, match.end()) + 3 and tokens[place] in ("is", "hai", "है", "|") and tokens[place] != "|":
            place += 1
        for near in range(place, min(place + 3, len(tokens))):
            if tokens[near] == "|" or tokens[near][0].isdigit() or _ordinary(plain(raw[near])):
                break
            found.add(near)
    if not words.raw.isupper():
        capital = [text[:1].isupper() and text.isascii() and not _ordinary(plain(text)) for text in raw]
        for place in range(len(raw)):
            starts = place == 0 or tokens[place - 1] == "|"
            beside = (place and capital[place - 1]) or (place + 1 < len(raw) and capital[place + 1])
            if capital[place] and (not starts or beside):
                found.add(place)
    return found


def _gap(between: str) -> str:
    """Characters that are no words in any script we know."""
    return re.sub(r"[^\s@.,;:!?()'\"/&+-]", "", between)


@cache
def _ordinary(word: str) -> bool:
    """Is this word in one of our own lists (days, polite words, "near", "road")? Then it cannot identify anybody."""
    if word in EVERYDAY:
        return True
    return any(word.startswith(stem[:-1]) for stem in EVERYDAY if stem.endswith("*") and len(stem) > 4)


def mask_phone(phone: str) -> str:
    return "******" + phone[-4:] if phone else ""


def mask(line: str) -> str:
    """For log lines: no phone number, no email address, no key."""
    for secret in (settings.tms_api_key, settings.webhook_secret, settings.twilio_auth_token):
        if secret:
            line = line.replace(secret, "[key]")
    return _PHONE.sub("[phone]", _EMAIL.sub("[email]", _KEY.sub("[key]", line)))


class SafeFormatter(logging.Formatter):
    """Masks the finished line, so error traces are covered too."""

    def format(self, record: logging.LogRecord) -> str:
        return mask(super().format(record))
