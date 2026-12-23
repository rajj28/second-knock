"""The rules reader: finds what a message says with word lists alone.

It is the fallback when no AI model is set up, when the model is slow or down, and for "stop", which never waits
for a model. The order of the steps matters: "paisa wapas" is a refund, so refunds are looked for before returns.
"""
import re

from app.agent import words as w
from app.agent.address import MONEY, read_address
from app.agent.text import Words, phrases
from app.agent.types import Reading
from app.agent.when import read_when

HINGLISH = phrases("""hai, hain, nahi, nahin, nhi, kal, parso, subah, subha, sham, shaam, dopahar, raat, bhejo, bhej, bhejna, karo, kar, kardo, krdo, karna, ka, ki, ke, ko, mein, mujhe, mera, meri, chahiye, chaiye, ghar, pe, haan, han, ji, bhai, bhaiya, yaar, aap,
    kya, kab, kyun, kyu, kaise, kaun, kahan, kitna, kitne, paisa, paise, wapas, mat, aana, aao, aa, ana, dena, dijiye, lena, tha, thi, hu, hoon, raha, rahi, rahunga, gaya, theek, thik, sahi, abhi, baad, pehle, tum, tumhara, maine, bekaar, bekar, pagal, bilkul, achha, accha, acha, aaj, aj, baje, tarikh, galat,
    pata, toh, wala, chalega, jaldi, lekin, magar, agar, kuch, koi, naya, band, phir, dobara, sirf, sab, jao, lao, milega, hoga, namaste, shukriya, dhanyavad""")
TAMIL_IN_ENGLISH = phrases("""nalai*, nalak*, naalai*, kalai*, malai*, malaila, madhiyam*, mathiyam*, sayang*, sayan*, iravu, vendam*, venam*, venum, vendum*, illa, illai, irukku, irukken, iruken, iruppen, irupen, enna, eppo, eppadi, epdi, yen, pannunga*, panunga*, pannu*, anuppunga*, anupunga*, anupp*, vanga, varunga, sari, saringa, seri, ama, amam,
    dhan, enakku, enaku, unga, ungal, veetla, veetu, kudunga*, kodunga*, nandri, vanakkam, konjam, romba, mudiyathu, mudiyadhu, mudiyuma, poi, vandhu*, vanthu*, pakkathula, pathu, mani, manikku, theriyala, solren, solunga, nalla, inniku, innaiku*, innaikku*, marunal*, order pannala, thappu, kasu, panam, evlo, evalo, yaru, yaar""")
ENGLISH = phrases("""the, is, are, was, i, im, ill, ive, my, me, you, your, it, its, this, that, please, want, need, dont, do, not, have, will, can, could, would, should, what, when, where, why, how, who, which, send, deliver, come, tomorrow, morning, evening, afternoon, today, to, at, for, of, and, but, with, order, parcel, am, be, there, here, we, no, yes, on, in, thank, thanks, sorry""")
_CANCEL = phrases("cancel*, रद्द*, कैंसिल*, कैंसल*, केंसल*, ரத்து*, கேன்சல்*")
_VENDAM_ALONE = phrases("வேண்டாம், வேணாம், வேணா, வேண்டா, vendam, venam, venda, vena, vendaam")
_QUESTIONS = (("open_box", w.ASK_OPEN_BOX), ("when", w.ASK_WHEN), ("why", w.ASK_WHY), ("amount", w.ASK_AMOUNT), ("item", w.ASK_ITEM), ("who", w.ASK_WHO), ("where", w.ASK_WHERE))


def says_stop(message: str) -> bool:
    """True for "stop writing to me", also inside a longer message. Not for "stop the delivery" or "bus stop"."""
    words = Words(message)
    words.take(w.NOT_STOP)
    if words.has(w.STOP):
        return True
    words.take(w.GREETING)
    words.take(w.THANKS)
    words.take(w.STOP_ALONE)
    before = Words(message)
    before.take(w.NOT_STOP)
    for clause, original in zip(words.text.split("|"), before.text.split("|")):
        rest = Words(clause.replace("~", " "))
        rest.take(w.FILLER)
        if w.STOP_ALONE.search(original) and not rest.left():
            return True
    return False


def read(message: str, expecting: str = "", language: str = "en", cod_amount: int = 0) -> Reading:
    """expecting is what we just asked for: confirm, return, when, address, house, landmark, pincode or nothing."""
    words = Words(message)
    out = Reading(language=language_of(words, language), stop=says_stop(message))
    asks = out.asks
    words.take(w.NEUTRAL)
    words.take(w.NOT_STOP if out.stop else w.STOP)

    when = read_when(words)
    out.day, out.slot, out.not_days, out.not_slots = when.day, when.slot, when.not_days, when.not_slots
    out.address, used = read_address(words, when, expecting)
    words.hide(used)
    if any((out.address.line1, out.address.landmark, out.address.pincode)):
        asks.add("address")
    dated = _clauses_of(words, when.places)           # clauses that name a day or a time
    chatter = _clauses_of(words, words.places(w.OFF_TOPIC)) - _clauses_of(words, words.places(w.DELIVER))
    if dated and dated <= chatter:                    # "who won the match today?" gives no day
        out.day, out.slot, out.not_days, out.not_slots, dated = None, "", set(), set(), set()
    words.hide(_places_in(words, chatter))

    if words.take(w.CALL_FIRST):
        asks.add("call_first")
    amounts = [int(number) for match in MONEY.findall(words.text) for number in re.findall(r"\d+", match)]
    discount = words.take(w.DISCOUNT) or any(cod_amount and amount < cod_amount for amount in amounts)
    if discount and not (cod_amount and cod_amount in amounts):
        asks.add("discount")
    if words.take(w.KEEP):
        asks.add("keep")
    if words.take(w.WRONG_NUMBER):
        asks.add("wrong_number")
    if words.take(w.PAID):
        out.question = "paid"
    if words.take(w.NOT_PREPAID):
        asks.add("cod")

    alone = not words.places(_VENDAM_ALONE) or len(words.left()) > 1
    if words.has(w.NOT_ORDERED):
        asks.add("not_ordered")
    returning = words.places(w.RETURN)
    cancelling = words.places(_CANCEL) & returning
    unwanted = {place for place in words.places(w.DONT_WANT) if _clause_at(words, place) not in dated}
    words.take(w.RETURN)
    words.take(w.DONT_WANT)
    if returning or (unwanted and not (out.day or out.slot or "address" in asks)):
        moved = (out.day or out.slot) and not (returning - cancelling and _clause_at(words, min(returning)) in dated)
        if expecting == "confirm" and not alone:
            out.reply = "no"                          # "வேண்டாம்" to "shall we come tomorrow?"
        elif expecting == "return" and not returning and words.has(w.DELIVER):
            asks.add("keep")                          # "வேண்டாம் விடுங்க, அம்மா வேணும்னு சொல்றாங்க": now they want it
        elif not moved and (alone or expecting != "return"):   # to "shall I send it back?" it could mean either
            asks.add("return")
    if "return" in asks and "keep" in asks:           # "don't cancel, I want it" is no return
        asks.discard("return")

    if words.take(w.NO_CASH):
        asks.add("no_cash")
    paying = _clauses_of(words, words.places(w.PREPAID))
    if words.take(w.PREPAID) and "return" not in asks:
        asks.add("prepaid")
        asks.discard("cod")
    if words.take(w.CASH) and "prepaid" not in asks:
        asks.add("cod")
    if words.take(w.NOBODY_CAME):
        asks.add("nobody_came")
    if words.take(w.ADDRESS_WRONG):
        asks.add("address")
    anytime = words.take(w.ANYTIME)
    for name, pattern in _QUESTIONS:
        if words.take(pattern) and not out.question:
            out.question = name
    called = _clauses_of(words, words.places(w.PERSON))
    if words.take(w.PERSON):
        asks.add("desk")
        if called & dated:                            # "call me tomorrow at 5" is not a delivery slot
            out.day, out.slot = None, ""
    if words.take(w.SOMEONE_ELSE):
        asks.add("someone_else")
    if words.take(w.LATER) and not (out.day or out.slot):
        asks.add("later")
    rude = _clauses_of(words, words.places(w.ABUSE))
    out.abusive = words.take(w.ABUSE)
    words.hide(_places_in(words, rude))               # the "karo" in "pareshan mat karo" is no yes
    if out.abusive and out.question in ("why", "who"):   # "why do you keep messaging, idiots"
        out.question = ""
    out.off_topic = words.take(w.OFF_TOPIC) or bool(chatter)
    if anytime:
        asks.add("anytime")
    if out.reply != "no":
        out.reply = _yes_or_no(words)
    coming = _clauses_of(words, words.places(w.DELIVER))
    if coming - paying and "return" not in asks:          # "send me a UPI link" is not "send the parcel"
        asks.add("deliver")
    if words.take(w.THANKS):
        asks.add("thanks")
    if "discount" in asks:
        out.reply = "" if out.reply == "yes" else out.reply   # "ok, but I pay only 300" is not a yes
    return out


def _yes_or_no(words: Words) -> str:
    fine = words.places(w.NOT_WORRIED)
    words.take(w.NOT_WORRIED)
    no = words.places(w.NO)
    words.take(w.NO)
    yes = {place for place in words.places(w.YES) if not _is_question(words, place)} | fine
    words.take(w.YES)
    condition = words.take(w.BUT)
    words.take(w.GREETING)
    rest = Words(words.text.replace("~", " ").replace("|", " "))
    rest.take(w.THANKS)
    rest.take(w.FILLER)
    if not yes and not no:
        weak = rest.has(w.WEAK_YES)
        rest.take(w.WEAK_YES)
        return "yes" if weak and not rest.left() and "~" not in words.text else ""
    if yes and condition and rest.left():             # "yes, but only if you open the box"
        return "no" if no and max(no) > max(yes) else ""
    return "yes" if yes and (not no or max(yes) > max(no)) else "no"


def _is_question(words: Words, place: int) -> bool:
    """True if the clause ends in "?" and says more than the yes itself ("sahi time pe aaoge?")."""
    tokens = words.text.split()
    end = next((p for p in range(place, len(tokens)) if tokens[p] == "|"), None)
    if end is None or "?" not in words.raw[words.spans[end][0]:words.spans[end][1]]:
        return False
    start = max((p for p in range(place) if tokens[p] == "|"), default=-1) + 1
    return end - start > 2


def _clause_at(words: Words, place: int) -> int:
    return words.text.split()[:place].count("|")


def _places_in(words: Words, clauses: set) -> set:
    return {place for place in range(len(words.spans)) if _clause_at(words, place) in clauses}


def _clauses_of(words: Words, places: set) -> set:
    return {_clause_at(words, place) for place in places}


def language_of(words: Words, before: str = "en") -> str:
    """The language to answer in. A short neutral message ("ok", an address) keeps the language used so far."""
    tamil = sum("\u0b80" <= ch <= "\u0bff" for ch in words.raw)
    hindi = sum("\u0900" <= ch <= "\u097f" for ch in words.raw)
    if tamil or hindi:
        return "ta" if tamil >= hindi else "hi"
    hinglish, tamil_words, english = (len(words.places(pattern)) for pattern in (HINGLISH, TAMIL_IN_ENGLISH, ENGLISH))
    if tamil_words and tamil_words >= hinglish:
        return "ta"
    if hinglish and (hinglish * 2 >= english or before == "hinglish"):
        return "hinglish"
    if english >= 2 or (english and before == "en"):
        return "en"
    return before
