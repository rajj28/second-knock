"""The open demo tidies up after its visitors. A real desk keeps everything as people left it."""
import dataclasses

import pytest

from app import demo, store
from app.agent import turn
from tests.customer import Chat

A_DAY = 24 * 3600


def _open_demo(monkeypatch, on: bool) -> None:
    monkeypatch.setattr(demo, "settings", dataclasses.replace(demo.settings, show_demo_passcode=on))


@pytest.mark.parametrize("messages,after", [
    (["I want to talk to a person"], "closed"),
    (["tomorrow evening", "yes", "I want to talk to a person"], "resolved"),     # the visit stays booked
])
def test_cases_nobody_works_on_are_closed_after_three_days(world, fake_clock, monkeypatch, messages, after):
    _open_demo(monkeypatch, True)
    chat = Chat(world, channel="web")
    chat.says(*messages)
    fake_clock.sleep(2 * A_DAY)
    demo.tidy()
    assert chat.row.status == "desk"
    fake_clock.sleep(1.1 * A_DAY)
    demo.tidy()
    assert chat.row.status == after and chat.row.desk_reason is None and chat.events[-1] == "CLOSED"
    demo.tidy()
    assert chat.events.count("CLOSED") == 1


def test_a_forgotten_take_over_ends_and_the_agent_answers_again(world, fake_clock, monkeypatch):
    _open_demo(monkeypatch, True)
    chat = Chat(world, channel="web")
    with store.session() as db:
        db.get(store.Conversation, chat.id).human = True
    fake_clock.sleep(4 * A_DAY)
    demo.tidy()
    assert not chat.row.human
    assert "Please check this" in "".join(turn.receive(chat.id, "tomorrow evening"))


@pytest.mark.parametrize("on,channel", [(False, "web"), (True, "eval")])
def test_a_real_desk_and_the_test_hooks_are_left_alone(world, fake_clock, monkeypatch, on, channel):
    _open_demo(monkeypatch, on)
    chat = Chat(world, channel="web")
    chat.says("I want to talk to a person")
    with store.session() as db:
        db.get(store.Conversation, chat.id).channel = channel
    fake_clock.sleep(5 * A_DAY)
    demo.tidy()
    assert chat.row.status == "desk"
