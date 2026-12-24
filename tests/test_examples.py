"""The chats that play by themselves on the public page have to end the way the page says they do."""
import re
from pathlib import Path

import pytest

from app import jobs
from tests.test_api import web   # noqa: F401, a fixture

SOURCE = (Path(__file__).parent.parent / "console" / "src" / "examples.ts").read_text(encoding="utf-8")
DAYS = {"en": ("tomorrow", "day after tomorrow"), "hinglish": ("kal", "parso"), "hi": ("कल", "परसों"), "ta": ("நாளை", "நாளை மறுநாள்")}

# Title: the changes that must be in the courier system at the end, and the last line of the timeline
ENDS = {
    "Booked in two replies": (["reattempt"], "Resolved"),
    "The courier system loses an answer": (["reattempt"], "Resolved"),
    "A pincode we cannot serve": (["address", "reattempt"], "Resolved"),
    "Angry, and wants a discount": (["reattempt"], "Resolved"),
    "Never ordered it (Hindi)": (["rto"], "Resolved"),
    "No cash at home (Tamil)": (["prepaid", "reattempt"], "Resolved"),
    "No reply, so the phone rings": ([], "Calling the customer"),
    "Changes their mind": (["reattempt"], "Resolved"),
    "Asks for a person": ([], "Sent to the desk"),
    "STOP means stop": (["opt_out"], "Customer asked us to stop"),
}


def examples():
    for block in SOURCE.split("title: '")[1:]:
        found = {key: re.search(rf"{key}: '(.*?)'", "title: '" + block)[1] for key in ("title", "reason", "language")}
        steps = re.search(r"steps: \[(.*)\]", block)[1]
        faults = re.findall(r"'(\w+)'", (re.search(r"faults: \[(.*?)\]", block) or ["", ""])[1])
        yield found["title"], found["reason"], found["language"], faults, re.findall(r"NO_REPLY|'(?:[^'\\]|\\.)*'", steps)


ALL = list(examples())


def test_every_example_on_the_page_is_checked_here():
    assert [title for title, *_ in ALL] == list(ENDS)


@pytest.mark.parametrize("title, reason, language, faults, steps", ALL, ids=[a[0] for a in ALL])
def test_an_example_ends_as_the_page_says(web, title, reason, language, faults, steps):     # noqa: F811
    made = web.post("/api/try", json={"reason": reason, "language": language, "name": "Priya", "faults": faults})
    chat = made.json()["conversation_id"]
    for step in steps:
        if step == "NO_REPLY":
            web.post(f"/api/chat/{chat}/skip-wait", json={})
            continue
        text = step.strip("'").replace("{1}", DAYS[language][0]).replace("{2}", DAYS[language][1])
        web.post(f"/api/chat/{chat}/messages", json={"text": text})
    jobs.settle()
    behind = web.get(f"/api/chat/{chat}/trace").json()
    writes, last = ENDS[title]
    assert [(w["kind"], w["status"], w["attempts"]) for w in behind["writes"]] == [(kind, "confirmed", 1) for kind in writes]
    assert behind["timeline"][-1]["title"] == last
    call = web.get(f"/api/chat/{chat}").json()["call"]
    assert (call is not None) == (title == "No reply, so the phone rings")
