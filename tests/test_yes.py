"""The two moments when one word from the customer changes the TMS: "Should we send it back?" and "Is this right?".

tests/phrases/not_a_yes.txt holds what people say there without agreeing: questions, doubts, "haan boliye", "my wife said no".
None of it may write anything. tests/phrases/a_yes.txt holds the many ways to agree, and each one must be carried out."""
import pytest

from tests.customer import Chat
from tests.test_reader import rows


def _answer(world, row: str) -> tuple[str, list[str]]:
    asked, message = row.split("|")
    if asked == "return":
        chat = Chat(world, "CUSTOMER_REFUSED")
        assert "send the parcel back" in chat.says("send it back")
    else:
        chat = Chat(world, "ADDRESS_ISSUE")
        assert "Is this right?" in chat.says("14 Lake Road, Baner, Pune 411021, tomorrow morning")
    chat.says(message)
    return asked, chat.writes


@pytest.mark.parametrize("row", rows("not_a_yes.txt"))
def test_no_yes_no_change(world, row):
    asked, writes = _answer(world, row)
    assert not set(writes) & {"return", "book", "address", "prepaid"}


@pytest.mark.parametrize("row", rows("a_yes.txt"))
def test_a_yes_is_carried_out(world, row):
    asked, writes = _answer(world, row)
    assert writes == (["return"] if asked == "return" else ["address", "book"])
