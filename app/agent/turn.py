"""Stub: the lead is writing this. Signatures are final (see the contract)."""


def start(ndr_id: str, channel: str = "web", faults=()) -> tuple[str, list[str]]:
    raise NotImplementedError


def receive(conversation_id: str, text: str) -> list[str]:
    raise NotImplementedError


def remind(conversation_id: str) -> list[str]:
    raise NotImplementedError


def press(conversation_id: str, digit: str, offers: list[dict]) -> str:
    raise NotImplementedError


def to_desk(conversation_id: str, reason: str) -> None:
    raise NotImplementedError


def desk_reply(conversation_id: str, text: str) -> None:
    raise NotImplementedError


def desk_write(conversation_id: str, kind: str, payload: dict):
    raise NotImplementedError


def replay(conversation_id: str) -> list[dict]:
    raise NotImplementedError
