"""Turns a customer's message into plain words, so that simple word lists can match it."""
import difflib
import re
import unicodedata
from functools import lru_cache

# One word, number, clause end or symbol. Indian vowel signs are not "\w" in Python, so the blocks are listed.
_LETTER = r"[^\W\d_]|[\u0900-\u0963\u0971-\u097f\u0b80-\u0be5\u0bf0-\u0bff]"
_TOKEN = re.compile(rf"\d+(?:[:/.\-]\d+)*|(?:{_LETTER}|['’])+|[.,;:!?।॥()\n…]+|[%₹]|[\U0001F300-\U0001FAFF\u2600-\u27BF]")
_CLAUSE_END = re.compile(r"[.,;:!?।॥()\n…]+$")

# English words that people mistype in ways that change the result. Longer words only: short ones are too alike.
KEY_WORDS = ("tomorrow morning afternoon evening monday tuesday wednesday thursday friday saturday sunday cancel "
             "address delivery deliver return confirm message payment discount pincode landmark").split()
_NOT_TYPOS = {"cancer", "cancelled", "canceled", "delivered", "returned", "confirmed", "messages", "deliveries", "delivering",
              "returning", "messaging", "messaged", "addresses", "mornings", "evenings", "payments", "messenger",
              "chance", "chances", "chanel", "channel", "preventing"}


_SHORT_DAYS = {"2mor+ow|2moro|2mro|2mrw|2mrow|tmr+w|tmoro|tomorow|tomow|tomoro|tommorow|tomm?or+ow": "tomorrow", "2day|2dy": "today", "2nite|2night": "tonight", "aftr": "after"}


def clean(raw: str) -> str:
    """Same letters, one spelling: composed Unicode, plain digits, no invisible characters."""
    text = unicodedata.normalize("NFC", raw)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    text = "".join(str(unicodedata.decimal(ch)) if ch.isdecimal() else ch for ch in text)
    text = re.sub(r"\bb4(?= (?:noon|lunch|evening|evng|eve|night|dinner|[1-9]\b|1[0-2]\b))", "before", text)       # "b4 noon", but not flat B4
    text = re.sub(r"\b(\d{1,2})[-–]?ish\b", r"\1 ish", text)
    for short, whole in _SHORT_DAYS.items():
        text = re.sub(rf"\b(?:{short})\b", whole, text, flags=re.IGNORECASE)
    return re.sub(r"\b([ap])\. ?m\b\.?", r"\1m", text, flags=re.IGNORECASE)


_SHORT_FORMS = {"wat": "what", "wats": "whats", "wer": "where", "wen": "when", "nhi": "nahi", "nahin": "nahi", "नही": "नहीं", "हु": "हूं"}


def plain(word: str) -> str:
    """Spelling variants that mean the same: haan/han, हाँ/हां, ज़रूर/जरूर, yesss/yes, don't/dont, nhi/nahi."""
    word = word.lower().replace("'", "").replace("’", "").replace("ँ", "ं").replace("़", "")
    word = re.sub(r"([^\d])\1{2,}", r"\1", word)
    word = word.replace("aa", "a")
    return _SHORT_FORMS.get(word, word)


def _fix_typo(word: str) -> str:
    if len(word) < 6 or not word.isascii() or word in KEY_WORDS or word in _NOT_TYPOS:
        return word
    close = difflib.get_close_matches(word, KEY_WORDS, n=1, cutoff=0.82)
    return close[0] if close else word


# "y it was not delivered": a question. "y" alone, or before a comma, is a yes.
_Y_FOR_WHY = re.compile(r"(?<= )y(?= (?:it|is|was|were|did|didnt|not|no|u|you|are|arent|my|the|this|so|always|again|he|they|nobody|dont|havent|hasnt|late|delay)(?: ))")


@lru_cache(maxsize=64)      # one message is looked at about twenty times while we answer it
def _split(raw: str) -> tuple[str, str, tuple]:
    """The cleaned message, its words as one text, and where each word sits in the cleaned message."""
    text = clean(raw)
    words, spans = [], []
    for match in _TOKEN.finditer(text):
        token = match.group()
        word = "|" if _CLAUSE_END.match(token) else _fix_typo(plain(token))
        if word:
            words.append(word)
            spans.append(match.span())
    joined = _Y_FOR_WHY.sub("why", " " + " ".join(words) + " ")
    return text, joined, tuple(spans)


class Words:
    """A message as " word word | word ", where "|" marks the end of a clause.

    take() finds a word list and replaces those words with "~", so lists checked later do not see them again.
    The number of words never changes, so every word can be traced back to its place in the raw message.
    """

    def __init__(self, raw: str):
        self.raw, self.text, self.spans = _split(raw)

    def has(self, words: re.Pattern) -> bool:
        return bool(words.search(self.text))

    def take(self, words: re.Pattern) -> bool:
        self.text, count = words.subn(lambda match: " ".join("~" for _ in match.group().split()), self.text)
        return count > 0

    def hide(self, places: set[int]) -> None:
        """Marks the words at these places (0 = first word) as taken."""
        self.text = " " + " ".join("~" if place in places else word for place, word in enumerate(self.text.split())) + " "

    def places(self, words: re.Pattern) -> set[int]:
        """Where the words of this list stand. Nothing is taken."""
        found = set()
        for match in words.finditer(self.text):
            first = self.text.count(" ", 0, match.start()) - 1
            found.update(range(first, first + len(match.group().split())))
        return found

    def left(self) -> list[str]:
        """Words that no list has taken yet."""
        return [word for word in self.text.split() if word not in ("|", "~")]


EVERYDAY: set[str] = set()   # every word in our lists: ordinary talk that cannot identify anybody


def phrases(*lists: str) -> re.Pattern:
    """A word list as one pattern. Items are separated by commas. A final * allows any ending, " .. " allows up to three
    other words in between, and /.../ is a spelling rule, because romanised Hindi and Tamil have no fixed spelling."""
    items = dict.fromkeys(item.strip() for text in lists for item in text.replace("\n", ",").split(","))      # in the written order
    rules = [item[1:-1].replace("aa", "a").replace("ँ", "ं").replace("़", "") for item in items if item.startswith("/")]      # as plain() writes it
    items = {" ".join(plain(w) for w in clean(item).split()) for item in items if not item.startswith("/")} - {""}
    EVERYDAY.update(word for item in items for word in item.split() if word != "..")
    longest_first = sorted(items, key=len, reverse=True)
    parts = [re.escape(item).replace(r"\ \.\.\ ", "(?: [^ |]+){0,3} ").replace(r"\ ", " ").replace(r"\*", "[^ ]*") for item in longest_first]
    return re.compile(f"(?<= )(?:{'|'.join(parts + rules)})(?= )")
