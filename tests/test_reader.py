"""The word rules against the phrases in tests/phrases. We wrote the phrases; none are from the client's samples."""
from datetime import datetime
from pathlib import Path

import pytest

from app import clock
from app.agent import rules
from app.agent.address import read_address
from app.agent.text import Words
from app.agent.when import read_when

PHRASES = Path(__file__).parent / "phrases"


def rows(name: str) -> list[str]:
    lines = (PHRASES / name).read_text(encoding="utf-8").splitlines()
    return [line for line in lines if line and not line.startswith("#")]


@pytest.mark.parametrize("row", rows("dates.txt"))
def test_dates(row, fake_clock):
    message, wanted = row.split("|")
    found = read_when(Words(message))
    got = f"{found.day.day if found.day else '-'} {found.slot or '-'}"
    got += "".join(f" x{day.day}" for day in sorted(found.not_days)) + "".join(f" !{slot}" for slot in sorted(found.not_slots))
    assert got == wanted


@pytest.mark.parametrize("message, day, days_out", [
    ("not on 4, 5", None, [4, 5]), ("4, 5 ko bahar hu", None, [4, 5]), ("4 aur 5 ko nahi, 6 ko aana", 6, [4, 5]),
    ("not on 4, 5 please", None, [4, 5]), ("send it on 3", 3, []), ("4th", 4, []), ("come by 5", None, [])])
def test_early_dates_in_the_last_days_of_a_month(message, day, days_out, fake_clock):
    """On 30 December "on 4, 5" are days. On the 21st they are two weeks away, and "5" is an hour."""
    fake_clock.time = datetime(2026, 12, 30, 10, 0, tzinfo=clock.IST)
    found = read_when(Words(message), "when")
    assert (found.day.day if found.day else None) == day
    assert sorted(one.day for one in found.not_days) == days_out


@pytest.mark.parametrize("row", rows("addresses.txt"))
def test_addresses(row, fake_clock):
    message, *wanted = row.split("|")
    words = Words(message)
    address, _ = read_address(words, read_when(words), "house")
    assert [address.line1, address.landmark, address.pincode] == wanted


@pytest.mark.parametrize("row", rows("meanings.txt"))
def test_meanings(row, fake_clock):
    """One message in English, Hinglish, Hindi or Tamil, and everything the rules must (or must not) read in it."""
    asked, message, wanted = row.split("|")
    said = rules.read(message, asked, "en", 499)
    got = {said.slot, said.reply, said.question, *said.asks, said.address.line1 and "L:" + said.address.line1, said.address.pincode,
           *(f"not-{day:%a}".lower() for day in said.not_days), *(f"not-{slot}" for slot in said.not_slots)}
    got |= {f"{said.day:%a}".lower()} if said.day else set()
    got |= {word for word, true in (("doubt", said.doubt), ("earliest", said.earliest), ("abusive", said.abusive), ("STOP", said.stop)) if true}
    for word in wanted.split():
        assert (word[1:] not in got) if word[0] == "!" else (word in got), got
    assert said.stop == ("STOP" in wanted.split()), got


def test_stop_and_its_look_alikes():
    text = (PHRASES / "stop.txt").read_text(encoding="utf-8")
    _, stops, others = text.split("# These")
    for block, wanted in ((stops, True), (others, False)):
        for message in block.splitlines()[1:]:
            assert rules.says_stop(message) is wanted, message


@pytest.mark.parametrize("message, odd", [
    ("kal raat 10 baje bhej do", True), ("tomorrow at 11 pm", True), ("कल रात 10 बजे", True), ("naalaikku rathiri 10 maniku", True),
    ("tomorrow after 9 pm", True), ("come at 5 am tomorrow", True), ("kal subah 5 baje", True), ("tomorrow midnight", True),
    ("any time before 10 pm tomorrow", False), ("kal raat 10 baje tak", False), ("tomorrow 8 pm", False), ("kal subah 10 baje", False),
    ("tomorrow 11 am", False), ("Flat 11, night shift worker", False), ("we are home until 11 pm", False)])
def test_hours_when_no_courier_comes(message, odd, fake_clock):
    assert rules.read(message, "when", "en").odd_hour is odd


def test_start_after_a_stop():
    for message in ("START", "start please", "Unstop", "please start messages again", "messages phir se bhejo", "मैसेज फिर से भेजो",
                    "I wrote stop by mistake", "மீண்டும் மெசேஜ் அனுப்புங்க"):
        assert rules.says_start(message) and not rules.says_stop(message), message
    for message in ("start from the main road", "ok", "thanks", "stop", "resume the delivery after 2 days"):
        assert not rules.says_start(message), message


YES = ["yes", "Yes, correct", "haan sahi hai", "ji haan", "हाँ, सही है", "ஆம், சரி", "aama", "ok", "👍", "yes please do it"]
SPOILERS = ["but ask my wife first", "if my husband agrees", "lekin abhi nahi", "soch ke bataunga", "लेकिन पहले पूछ कर बताऊँगा",
            "ஆனா வீட்ல இல்ல", "but only if you open the box", "but in the evening", "but bring it on Friday", "par paise kam karo"]


@pytest.mark.parametrize("yes", YES)
def test_a_clear_yes_is_a_yes(yes, fake_clock):
    assert rules.read(yes, "confirm").reply == "yes"


@pytest.mark.parametrize("spoiler", SPOILERS)
@pytest.mark.parametrize("yes", YES)
def test_a_yes_with_a_condition_is_not_a_plain_yes(yes, spoiler, fake_clock):
    """Either the yes is gone, or the message carries a new wish, and then nothing is written before it is shown."""
    said = rules.read(f"{yes}, {spoiler}", "confirm", cod_amount=799)
    assert said.reply != "yes" or said.day or said.slot or "later" in said.asks


@pytest.mark.parametrize("message", ["great, still not delivered", "theek nahi hai", "ok who is this", "are you sure?", "yes?", "thanks",
                                     "good morning", "Ok, but I will pay only 300", "haan pata nahi", "done with you"])
def test_these_are_not_a_yes(message, fake_clock):
    assert rules.read(message, "confirm", cod_amount=799).reply != "yes"


@pytest.mark.parametrize("message", ["Salary Wednesday ko aayegi", "I bought it in the Diwali sale", "Salad shop ke paas", "chorus road"])
def test_everyday_words_are_not_abuse(message):
    assert not rules.read(message).abusive


@pytest.mark.parametrize("message, discount", [
    ("Yes if you give me 100 off", True), ("20 percent off", True), ("yes if it is free", True), ("yes, if I am free tomorrow evening", False)])
def test_money_off_is_no_address_and_no_yes(message, discount):
    said = rules.read(message, "confirm", "en", 799)
    assert ("discount" in said.asks) == discount and not said.reply and said.doubt and not said.address.line1


def test_thinking_about_it_is_no_answer_yet():
    assert rules.read("I will think about it", "confirm").asks == {"later"}


@pytest.mark.parametrize("message", [
    "this is his son, papa doesnt use phone much", "morning no, papa sleeps. evening", "main unka beta bol raha hu", "mummy keh rahi hai shaam ko",
    "मम्मी का फोन है मै उनकी बेटी बोल रही हू", "रुकिए मम्मी कह रही है 24 को शाम", "அப்பா பார்சல் தான் இது நான் அவர் பையன்", "அம்மா சொல்றாங்க நாளைக்கு வாங்க"])
def test_a_relative_who_is_only_mentioned_does_not_take_the_parcel(message):
    assert "someone_else" not in rules.read(message, "when").asks


@pytest.mark.parametrize("message", [
    "papa le lenge kal", "papa ka parcel papa le lenge", "give it to my mother, tomorrow morning", "mummy ghar pe hai, unko de dena",
    "அப்பா பார்சல் வாங்கிப்பாங்க", "appa parcel vaangipanga", "என் பையன் வாங்குவான்", "मम्मी कह रही है पार्सल मम्मी ले लेंगी"])
def test_a_relative_who_takes_the_parcel_is_noted(message):
    assert "someone_else" in rules.read(message, "when").asks


@pytest.mark.parametrize("message, slot", [("1 to 3 kulla", "afternoon"), ("9 to 11 kulla vanga", "morning"), ("5 to 7 kulla", "evening"), ("12 kulla", "morning")])
def test_within_two_hours_is_not_before_them(message, slot):
    assert rules.read(message, "confirm").slot == slot


@pytest.mark.parametrize("message", [
    "did payment change or not", "has the payment been changed to online", "payment change hua ya nahi", "पेमेंट बदल गया क्या", "பேமெண்ட் மாறிடுச்சா"])
def test_asking_whether_the_payment_changed(message):
    assert rules.read(message, "when").question == "payment_changed"
