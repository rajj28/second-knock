"""A conversation the desk wants to keep: how today's code would handle it, and saving it as a test."""
from sqlalchemy import select

from app import store
from app.agent import turn
from app.store import Conversation, Message, Ndr, SavedCase, TmsWrite


def _then(conversation_id: str) -> list[dict]:
    """What happened at the time: each customer message with the agent's replies and writes that followed it."""
    with store.session() as db:
        messages = list(db.scalars(select(Message).where(Message.conversation_id == conversation_id).order_by(Message.id)))
        writes = list(db.scalars(select(TmsWrite).where(TmsWrite.conversation_id == conversation_id,
                                                        TmsWrite.by == "agent").order_by(TmsWrite.id)))
    turns = []
    for message in messages:
        if message.sender == "customer":
            turns.append({"text": message.text, "at": message.at, "replies": [], "writes": []})
        elif message.sender == "agent" and turns:
            turns[-1]["replies"].append(message.text)
    for write in writes:
        earlier = [t for t in turns if t["at"] <= write.created_at]
        if earlier:
            earlier[-1]["writes"].append({"kind": write.kind, "payload": write.payload})
    return turns


def compare(conversation_id: str) -> list[dict]:
    """turn.replay gives one {text, replies, writes:[{kind, payload}]} per customer message."""
    now = turn.replay(conversation_id)
    then = _then(conversation_id)
    rows = []
    for index in range(max(len(then), len(now))):
        old = then[index] if index < len(then) else {}
        new = now[index] if index < len(now) else {}
        sides = [{"replies": side.get("replies", []),
                  "writes": [{"kind": w["kind"], "payload": w["payload"]} for w in side.get("writes", [])]}
                 for side in (old, new)]
        rows.append({"text": old.get("text") or new.get("text", ""), "then": sides[0], "now": sides[1],
                     "same": sides[0] == sides[1]})
    return rows


def keep_case(conversation_id: str, name: str) -> int:
    """Save the customer's turns. The expected result is what the TMS shows now, not what our code thought."""
    from app.tms.client import client_for

    with store.session() as db:
        conversation = db.get(Conversation, conversation_id)
        tenant_id, awb, language = conversation.tenant_id, conversation.awb, conversation.language
        reason = db.get(Ndr, conversation.ndr_id).reason
        turns = [m.text for m in db.scalars(select(Message).where(
            Message.conversation_id == conversation_id, Message.sender == "customer").order_by(Message.id))]
    shipment = client_for(tenant_id).get_shipment(awb)  # no session is open here
    # The street address stays out: saved cases are listed in the console.
    expected = {key: shipment.get(key) for key in ("status", "next_attempt", "payment_mode", "opted_out")}
    expected["pincode"] = (shipment.get("address") or {}).get("pincode")
    with store.session() as db:
        case = SavedCase(name=name, reason=reason, language=language, turns=turns, expected=expected,
                         conversation_id=conversation_id)
        db.add(case)
        db.flush()
        return case.id
