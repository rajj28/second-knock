"""Plain approvals of what we showed, in five ways of writing: each one is a yes, and the same words as a question are not."""
import pytest

from app.agent import rules, topics

SAID = {
    "english": (["", "yes, ", "ok "], ["this", "that", "it", "everything", "the address", "the time"],
                ["is right", "is correct", "looks good", "is fine", "is all right", "is perfect"]),
    "hinglish": (["", "haan ", "ji haan, "], ["ye", "yeh", "sab", "sab kuch", "address", "time", "bilkul"], ["sahi hai", "theek hai", "ekdum sahi hai", "sahi hai ji"]),
    "hindi": (["", "हाँ ", "जी हाँ, "], ["यह", "ये", "सब", "सब कुछ", "पता", "समय"], ["सही है", "ठीक है", "एकदम सही है"]),
    "tamil": (["", "ஆமா ", "ஆமாம், "], ["இது", "எல்லாம்", "அட்ரஸ்", "டைம்"], ["சரி", "சரியா இருக்கு", "சரியா தான் இருக்கு", "கரெக்டா இருக்கு", "ஓகே"]),
    "tanglish": (["", "aama "], ["idhu", "ellam", "address", "time"], ["sari", "sariya iruku", "correct", "ok"]),
}


def read(message):
    return topics.add_guess(message, rules.read(message, "confirm", "", 799), "confirm")


@pytest.mark.parametrize("language", SAID)
def test_every_plain_approval_is_a_yes(language):
    openers, subjects, fine = SAID[language]
    wrong = [message for o in openers for s in subjects for f in fine for message in [f"{o}{s} {f}"]
             if (said := read(message)).reply != "yes" or said.doubt or said.question]
    assert not wrong


@pytest.mark.parametrize("message", ["is this right?", "is everything all right?", "everything is fine?", "ye sahi hai kya", "यह सही है क्या", "यह सही है?", "இது சரியா?", "எல்லாம் சரியா இருக்கா",
                                     "ye asli hai kya", "is this real", "அட்ரஸ் சரியா இல்ல", "address sariya illa", "this is not right", "ye sahi nahi hai", "यह सही नहीं है"])
def test_the_same_words_as_a_question_or_a_no_are_not(message):
    assert read(message).reply != "yes"


def test_a_yes_and_a_question_keep_both():
    said = read("जी हाँ, यह सही है। क्या आने से पहले लड़का फोन करेगा?")
    assert said.reply == "yes" and "call_first" in said.asks and said.question in ("", "call_time")


@pytest.mark.parametrize("message", ["everything is fine but my flat is 14", "everything is fine, but come monday", "all ok, only the pincode is 411021"])
def test_fine_with_a_correction_is_not_a_plain_yes(message):
    said = read(message)
    assert said.reply != "yes" or said.day or any(vars(said.address).values())
