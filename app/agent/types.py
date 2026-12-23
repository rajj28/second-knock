"""The small set of shapes that the agent's parts pass to each other."""
from dataclasses import asdict, dataclass, field
from datetime import date

LANGUAGES = ("en", "hinglish", "hi", "ta")
SLOTS = ("morning", "afternoon", "evening")


@dataclass(frozen=True)
class Address:
    line1: str = ""
    landmark: str = ""
    city: str = ""
    pincode: str = ""


@dataclass
class Reading:
    """What one customer message says. Filled by the rules reader or the model reader."""
    reply: str = ""                        # "yes" or "no" to our last question
    asks: set = field(default_factory=set)  # deliver, address, prepaid, cod, return, keep, desk, later, discount, nobody_came
    day: date | None = None
    slot: str = ""
    not_days: set = field(default_factory=set)
    not_slots: set = field(default_factory=set)
    address: Address = Address()
    question: str = ""                     # item, amount, when, why, who, open_box, other
    stop: bool = False
    abusive: bool = False
    off_topic: bool = False
    language: str = "en"
    source: str = "rules"                  # rules | model


@dataclass
class State:
    """What the conversation knows so far. Saved as JSON on the conversation row."""
    line1: str = ""
    landmark: str = ""
    city: str = ""
    pincode: str = ""
    day: str = ""                          # ISO date
    slot: str = ""
    prepaid: bool = False
    # What we asked the customer to say yes to: an ordered list of {"kind", "payload"}.
    proposal: list = field(default_factory=list)
    done: list = field(default_factory=list)      # kinds the TMS has confirmed
    booked: dict = field(default_factory=dict)    # {"date", "slot"} once confirmed
    misses: int = 0                        # messages in a row that we did not understand
    asked_return: bool = False

    def to_json(self) -> dict:
        return asdict(self)

    @classmethod
    def from_json(cls, data: dict) -> "State":
        return cls(**data)
