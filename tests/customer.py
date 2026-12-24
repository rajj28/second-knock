"""A customer for the tests: opens a chat, writes messages, and shows what the TMS was told."""
from sqlalchemy import select

from app import store
from app.agent import turn
from app.store import Conversation, Event, Ndr


def parcel(fake, reason="CUSTOMER_NOT_REACHABLE", language="en", customer_name="Asha Rao", **fields) -> str:
    """A failed delivery that both the TMS and our database know. Returns our id for it."""
    row = fake.add_ndr(reason_code=reason, **fields)
    with store.session() as db:
        ndr = Ndr(id=f"t1:{row['ndr_id']}", tenant_id="t1", awb=row["awb"], brand="Plum", reason=reason, remark=row["courier_remark"],
                  payment_mode="COD", cod_amount=799, customer_name=customer_name, phone=row["customer"]["phone"],
                  preferred_language=language, line1=row["address"]["line1"], city=row["address"]["city"],
                  pincode=row["address"]["pincode"], items=[{"sku": "S1", "name": "Kurta", "qty": 1}])
        db.add(ndr)
    return ndr.id


class Chat:
    """A customer on the test hooks."""

    def __init__(self, fake, reason="CUSTOMER_NOT_REACHABLE", language="en", channel="eval", faults=(), ndr_id=None, **fields):
        self.fake = fake
        self.ndr_id = ndr_id or parcel(fake, reason, language, **fields)
        self.id, self.opening = turn.start(self.ndr_id, channel, faults)
        self.awb = self.row.awb

    @property
    def row(self) -> Conversation:
        with store.session() as db:
            return db.get(Conversation, self.id)

    @property
    def booked(self) -> list[tuple]:
        return [(slot["date"], slot["slot"]) for slot in self.fake.bookings(self.awb)]

    @property
    def writes(self) -> list[str]:
        """What the TMS was told, in order."""
        known = {"REATTEMPT_SCHEDULED": "book", "ADDRESS_UPDATED": "address", "PAYMENT_LINK_SENT": "prepaid",
                 "RTO_CONFIRMED": "return", "CUSTOMER_OPTED_OUT": "stop"}
        return [known[event] for event in self.fake.events(self.awb) if event in known]

    @property
    def events(self) -> list[str]:
        with store.session() as db:
            return list(db.scalars(select(Event.kind).where(Event.conversation_id == self.id).order_by(Event.id)))

    def says(self, *messages) -> str:
        answers = [turn.receive(self.id, message) for message in messages]
        return "\n".join(answers[-1])
