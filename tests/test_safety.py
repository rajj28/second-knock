"""What may be stored, what the AI may see, and what nobody may promise."""
import logging

import pytest

from app import safety
from app.agent import texts


@pytest.mark.parametrize("message, kept", [
    ("my otp is 482913", "my otp is [hidden]"),
    ("482913 is the OTP", "[hidden] is the OTP"),
    ("मेरा ओटीपी 4829 है", "मेरा ओटीपी [hidden] है"),
    ("card 4111 1111 1111 1111 cvv 123", "card [hidden] cvv [hidden]"),
    ("4111111111111111", "[hidden]"),
])
def test_secrets_are_hidden_before_anything_is_saved(message, kept):
    assert safety.hide_secrets(message) == (kept, True)


@pytest.mark.parametrize("message", [
    "pin 411021", "pincode 411021 hai", "otp nahi aaya, 411021 pe bhejo", "flat 1204, 5th floor", "call me on 9876543210"])
def test_addresses_and_phone_numbers_are_no_secrets(message):
    assert safety.hide_secrets(message) == (message, False)


@pytest.mark.parametrize("message", [
    "We will refund you 200 rupees", "You get a 10% discount", "We'll waive the charge", "Delivery will be free for you",
    "आपका पैसा वापस मिल जाएगा", "Aapko cashback milega", "உங்களுக்கு தள்ளுபடி கிடைக்கும்",
    "Your money will be returned tomorrow", "You only need to pay Rs 100 less", "We will give you Rs 100 off", "We will send your money back",
    "We cannot come today but will refund you", "We cannot come today and we will give a discount", "aapko 100 rupaye kam dene honge",
    "आपके पैसे वापस हो जाएंगे", "உங்க பணம் திரும்ப வரும்"])
def test_promises_of_money_are_caught(message):
    assert safety.promises_money(message)


@pytest.mark.parametrize("message", [
    "We cannot offer a discount.", "Refund ka vaada hum nahi kar sakte.", "Please keep ₹799 ready.", "No problem, we come tomorrow.",
    "We cannot promise a refund or a discount", "Refund nahi milega", "रिफंड नहीं दे सकते", "Please pay Rs 499 in cash", "Your parcel will be returned to the seller"])
def test_normal_answers_are_no_promise(message):
    assert not safety.promises_money(message)


def test_none_of_our_own_texts_promises_money():
    assert [key for key, versions in texts.TEXTS.items() for text in versions if safety.promises_money(text)] == []


@pytest.mark.parametrize("message, asked, secret", [
    ("Flat 9, Green Heights, near Shiv Mandir, Pune 411021", "address", ["Green", "Shiv", "411021", "Flat 9"]),
    ("My name is Asha Rao, send it kal shaam", "when", ["Asha", "Rao"]),
    ("I am Priya Sharma, come tomorrow", "when", ["Priya", "Sharma"]),
    ("मेरा नाम सुनीता शर्मा है", "when", ["सुनीता", "शर्मा"]),
    ("என் பெயர் கார்த்திக், நாளைக்கு வாங்க", "when", ["கார்த்திக்"]),
    ("mail me at asha@example.com or 98765 43210", "when", ["asha@", "98765", "43210"]),
    ("yes, but the pincode is 560038", "confirm", ["560038"]),
])
def test_the_ai_never_sees_who_or_where(message, asked, secret):
    seen = safety.for_model(message, asked, "Asha Rao 9876543210 12 Lake Road")
    assert not [part for part in secret if part.lower() in seen.lower()], seen


@pytest.mark.parametrize("message", ["tmrw evng pls", "kal shaam ko bhej do", "நாளை மாலை அனுப்புங்க", "stop messaging me",
                                     "I am not at home tomorrow", "main ghar pe nahi hu", "Please deliver on Friday evening"])
def test_the_ai_still_sees_the_wish(message):
    assert safety.for_model(message, "when", "Asha Rao 9876543210 12 Lake Road") == message.replace("tmrw", "tomorrow")


def test_logs_are_masked_down_to_the_traceback():
    try:
        raise ValueError("no answer for 9876543210, key sk-ant-REDACTED")
    except ValueError as error:
        record = logging.LogRecord("app", 40, "x.py", 1, "Bearer abcdef1234567890 failed for %s", ("asha@example.com",), (type(error), error, error.__traceback__))
    line = safety.SafeFormatter("%(message)s").format(record)
    assert not [part for part in ("9876543210", "sk-ant-REDACTED", "abcdef1234567890", "asha@") if part in line], line
