"""A yes with unread words around it gets a second look by the AI. It may take a yes back, but never adds a change of its own."""
import pytest

from app.agent import decide, model, reader
from app.agent.types import Parcel, State
from tests.test_model import form

PARCEL = Parcel(reason="CUSTOMER_NOT_REACHABLE", awb="DLVS1", cod_amount=799)


def look(monkeypatch, message: str, asked: str = "confirm", **answer):
    """(does the visit get booked, how often was the AI asked)"""
    asked_ai = []
    monkeypatch.setattr(model, "available", lambda channel="": ["one"])
    monkeypatch.setattr(model, "read", lambda *_: asked_ai.append(1) or form(**answer))
    state = State(asked=asked, day="2026-12-23", slot="morning")
    state.proposal = decide._proposal(state, PARCEL)
    said, _ = reader.read(message, state, "en", PARCEL)
    return bool(decide.decide(state, said, PARCEL, lambda pincode: True).writes), len(asked_ai)


@pytest.mark.parametrize("message, answer", [
    ("my cousin's wedding was perfect", {"off_topic": True}),                       # nothing about the visit, and more than three words
    ("everyone says correct things online", {"question": "trust"}),
    ("yes yes very funny", {"reply": "no"})])
def test_words_that_only_sound_like_a_yes_book_nothing(world, monkeypatch, message, answer):
    assert look(monkeypatch, message, **answer) == (False, 1)


@pytest.mark.parametrize("message, answer", [
    ("yes, how heavy is the box", {"question": "item"}),                            # a yes and a question: both count
    ("haan bhaiya mast", {}),
    ("fantastic, all correct", {"reply": "yes"}),
    ("hmm dada ok", {})])
def test_a_real_yes_stays_a_yes(world, monkeypatch, message, answer):
    assert look(monkeypatch, message, **answer)[0]


def test_a_plain_yes_does_not_wait(world, monkeypatch):
    assert look(monkeypatch, "yes, that is right", reply="no") == (True, 0)


def test_without_an_answer_the_rules_decide(world, monkeypatch):
    monkeypatch.setattr(model, "available", lambda channel="": ["one"])
    monkeypatch.setattr(model, "read", lambda *_: None)
    state = State(asked="confirm", day="2026-12-23", slot="morning")
    assert reader.read("hmm dada ok", state, "en", PARCEL)[0].reply == "yes"
