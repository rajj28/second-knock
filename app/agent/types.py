"""The small set of shapes that the agent's parts pass to each other."""
from dataclasses import asdict, dataclass, field
from datetime import date

LANGUAGES = ("en", "hinglish", "hi", "ta")
SLOTS = ("morning", "afternoon", "evening")
ACTIONS = ("reattempt", "address", "prepaid", "rto")


@dataclass(frozen=True)
class Address:
    line1: str = ""
    landmark: str = ""
    city: str = ""
    pincode: str = ""


@dataclass(frozen=True)
class Parcel:
    """What the agent may know about the parcel and the brand's rules."""
    reason: str
    remark: str = ""
    address: Address = Address()       # as saved in the TMS now
    cod_amount: int = 0                # 0 if nothing is due at the door
    items: str = ""
    brand: str = ""
    allowed: tuple = ACTIONS


@dataclass
class Reading:
    """What one customer message says. Filled by the rules reader or the model reader."""
    reply: str = ""                        # "yes" or "no" to our last question
    # deliver, anytime, address, prepaid, cod, no_cash, return, not_ordered, keep, desk, later, discount,
    # nobody_came, wrong_number, call_first, someone_else, thanks
    asks: set = field(default_factory=set)
    day: date | None = None
    slot: str = ""
    not_days: set = field(default_factory=set)
    not_slots: set = field(default_factory=set)
    address: Address = Address()
    question: str = ""                     # item, amount, when, why, who, open_box, where, paid, other
    stop: bool = False
    abusive: bool = False
    off_topic: bool = False
    language: str = "en"
    source: str = "rules"                  # rules | model


@dataclass
class State:
    """What the conversation knows so far. Saved as JSON on the conversation row."""
    # Details the customer gave that are not in the TMS yet
    line1: str = ""
    landmark: str = ""
    city: str = ""
    pincode: str = ""
    day: str = ""                          # ISO date
    slot: str = ""
    note: str = ""                         # for the courier
    prepaid: bool = False
    not_days: list = field(default_factory=list)
    not_slots: list = field(default_factory=list)
    # What we asked the customer to say yes to: an ordered list of {"kind", "payload"}
    proposal: list = field(default_factory=list)
    asked: str = ""                        # confirm, return, when, address, house, landmark, pincode, nothing
    booked: dict = field(default_factory=dict)    # {"date", "slot"} once the TMS confirmed it
    returned: bool = False
    misses: int = 0                        # messages in a row that we did not understand
    bad_pincodes: int = 0

    def to_json(self) -> dict:
        return asdict(self)

    @classmethod
    def from_json(cls, data: dict) -> "State":
        return cls(**data)


@dataclass
class Decision:
    """The answer to one customer message. Nothing here has happened yet."""
    state: State
    say: list = field(default_factory=list)      # (text key, values), in the order the customer reads them
    writes: list = field(default_factory=list)   # {"kind", "payload"}, in the order they are sent
    status: str = "waiting"                      # waiting | resolved | desk | closed | opted_out
    because: str = ""                            # one plain sentence, shown in the console
    desk_reason: str = ""
    events: list = field(default_factory=list)   # (event name, detail)
