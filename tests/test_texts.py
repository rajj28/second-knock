"""Every sentence exists in all four languages and can be filled in."""
import re

import pytest

from app.agent import decide, say
from app.agent.texts import TEXTS, when
from app.agent.types import LANGUAGES, Address, Parcel, State

VALUES = {"brand": "Plum", "items": "Face wash", "tail": "0723", "cash": "", "amount": 799, "days": "", "link": "https://pay.example/x", "pincode": "400001",
          "date": "2026-12-22", "slot": "morning", "wish": {"date": "2026-12-24", "slot": ""}, "address": "B-17, Green Park"}


@pytest.mark.parametrize("key", TEXTS)
def test_all_four_languages_say_the_same_thing(key):
    texts = TEXTS[key]
    assert len(texts) == 4 and all(texts)
    holes = [set(re.findall(r"{(\w+)}", text)) for text in texts]
    assert all(found == holes[0] for found in holes)
    assert re.search("[\u0900-\u097f]", texts[2]) and not re.search("[\u0b80-\u0bff]", texts[2])
    assert re.search("[\u0b80-\u0bff]", texts[3]) and not re.search("[\u0900-\u097f]", texts[3])


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_part_renders(language, fake_clock):
    parcel = Parcel("ADDRESS_ISSUE", "Landmark needed", Address("12 Lake Road", "", "Mumbai", "400013"), 799, "Face wash", "Plum", awb="DLVS0723")
    for key in TEXTS:
        line = say.render([(key, VALUES)], language, parcel)
        assert line and "{" not in line


def test_the_read_back_shows_everything_that_will_be_written(fake_clock):
    parcel = Parcel("ADDRESS_ISSUE", "Landmark needed", Address("12 Lake Road", "", "Mumbai", "400013"), 799, "Face wash", "Plum")
    changes = [{"kind": "address", "payload": {"line1": "Flat 6, 12 Lake Road", "landmark": "", "city": "Mumbai", "pincode": "400013"}},
               {"kind": "reattempt", "payload": {"date": "2026-12-22", "slot": "evening", "note": "Please call the customer before arriving"}}]
    out = decide.Decision(State(proposal=changes))
    decide._ask(out, "confirm", parcel)
    message = say.render(out.say, "en", parcel)
    for part in ("Flat 6, 12 Lake Road, Mumbai 400013", "Tuesday, 22 December, evening", "799", "landmark", "pincode"):
        assert part in message
    assert when({"date": "2026-12-27", "slot": "morning"}, "hi") == "रविवार, 27 दिसंबर, सुबह"
