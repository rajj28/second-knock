"""Everyday questions in words no list holds, and the statements that must not become questions."""
import pytest

from app.agent import rules, topics
from app.agent.text import Words


def read(message, expecting="when"):
    return topics.add_guess(message, rules.read(message, expecting, "", 799), expecting)


@pytest.mark.parametrize("message, question", [
    ("where has my box got stuck", "where"), ("mera saman kis shahar tak pahucha", "where"), ("मेरा पार्सल अभी किस शहर में पड़ा है", "where"),
    ("whats the riders name", "rider"), ("jo lekar aa raha hai uska naam kya hai", "rider"), ("ரைடர் நம்பர் என்ன", "rider"), ("rider kitta pesa mudiyuma", "rider"),
    ("will he ring me first before reaching", "call_time"), ("aane se pehle ek ghanti maroge kya", "call_time"), ("वो आने से पहले बता देंगे ना", "call_time"),
    ("can i peek inside, see it before i pay", "open_box"), ("paise dene se pehle dekh sakta hu kya", "open_box"), ("காசு குடுக்குறதுக்கு முன்னாடி பார்சல பிரிச்சு பாக்கலாமா", "open_box"),
    ("what if i miss it one more time then", "next_time"), ("phir se miss hua to kya hoga", "next_time"),
    ("what if i forget to answer you", "no_reply"), ("agar main jawab hi na du to kya hoga", "no_reply"), ("naan badhil sollalana enna aagum", "no_reply"),
    ("is this a genuine message or some fraud", "trust"), ("ye asli hai ya nakli", "trust"), ("இது போலி மெசேஜ் இல்லையே", "trust"),
    ("who gave my contact to you", "how_got"), ("mera mobile number kisne diya aapko", "how_got"),
    ("which house have you written there", "which_address"), ("kaunse pate pe bhej rahe ho", "which_address"), ("is it going to my office or home", "which_address"),
    ("can my son collect it at your branch", "pickup"), ("kya main hub pe aake le sakta hu", "pickup"),
    ("after booking can i shift it", "change_later"), ("book hone ke baad time badal sakte hai kya", "change_later"),
    ("add my dads number too", "new_phone"), ("dusra mobile number kaise jodu", "new_phone"),
    ("are you a robot or a human", "who"), ("insaan ho ya machine", "who"),
    ("y it was not delivered", "why"), ("wat should i do now", "explain"),
])
def test_a_question_in_new_words(message, question):
    said = read(message)
    assert said.question == question or question == "call_time" and "call_first" in said.asks      # the wish for a call is noted for the courier


@pytest.mark.parametrize("message, wish", [
    ("can you swap it for a bigger size", "exchange"), ("size chhota nikla to doosra milega kya", "exchange"),
    ("can you make the price a bit less", "discount"), ("thoda daam kam karo na", "discount"),
])
def test_a_wish_in_new_words(message, wish):
    assert wish in read(message).asks


@pytest.mark.parametrize("message", [
    "yes both are fine", "sahi time pe aana kal", "main khud le lunga kal shaam ko", "last chance, come tomorrow", "door number i will ask my mother and tell",
    "not sure yet, my travel plan is up in the air", "i was at work when he came", "the guard at the gate knows me", "rider was polite last time",
    "hold on, my shift may change", "bring change for 2000", "ok i will keep the phone near me",
])
@pytest.mark.parametrize("expecting", ["when", "confirm"])
def test_a_statement_stays_a_statement(message, expecting):
    said = rules.read(message, expecting, "", 799)
    after = topics.add_guess(message, said, expecting)
    assert after.question in ("", "change") and after.asks == said.asks and after.reply == said.reply


@pytest.mark.parametrize("message", ["if i dont reply will you cancel it?", "agar main reply na karu to cancel kar doge?", "msg ka jawab nahi diya to wapas bhej doge kya"])
def test_asking_what_happens_is_no_wish_to_return(message):
    said = read(message)
    assert "return" not in said.asks and said.question in ("no_reply", "next_time")


@pytest.mark.parametrize("message", ["तो फिर रहने दो, वापस भेज दो", "leave it then, send it back", "rehne do, wapas bhej do", "vendam, thiruppi anuppidunga"])
def test_a_real_return_wish_stays(message):
    assert "return" in read(message).asks


@pytest.mark.parametrize("message", ["pls confirm the appointment went through", "please confirm the slot is booked", "can u confirm the house details u have",
                                     "delivery anna number anuppunga", "i changed my sim, how to update it", "y it was not delivered", "phonepe chalega na delivery wale ke paas"])
def test_a_question_is_no_yes(message):
    said = read(message, "confirm")
    assert said.reply != "yes" and said.question


def test_y_alone_is_still_a_yes():
    assert read("y", "confirm").reply == "yes" and read("y, book it", "confirm").reply == "yes"


def test_no_idea_mixes_two_scripts():
    import re
    from pathlib import Path
    source = Path(topics.__file__).read_text(encoding="utf8")
    for word in re.findall(r"[^\s\"+=|(),:?<>\[\]{}\\.*]+", source):
        kinds = {"d" if "\u0900" <= c <= "\u097f" else "t" if "\u0b80" <= c <= "\u0bff" else "l" for c in word if c.isalpha() or "\u0900" <= c <= "\u0bff"}
        assert len(kinds) < 2, word


def test_every_topic_has_an_answer():
    from app.agent.texts import TEXTS
    for question in {question for _, question, _ in topics.TOPICS if question}:
        assert "answer_" + question in TEXTS or question in ("when", "hour", "why"), question
    assert topics.guess("hello", Words("hello").text) == ("", "")
