"""The small set of shapes that the agent's parts pass to each other."""
from dataclasses import asdict, dataclass, field
from datetime import date

LANGUAGES = ("en", "hinglish", "hi", "ta")
SLOTS = ("morning", "afternoon", "evening")
ACTIONS = ("reattempt", "address", "prepaid", "rto")
REASONS = ("ADDRESS_ISSUE", "COD_NOT_READY", "CUSTOMER_NOT_REACHABLE", "CUSTOMER_REFUSED", "FUTURE_DELIVERY_REQUESTED")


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
    cod_amount: int = 0                # 0 if the order was paid before it was sent
    items: str = ""
    brand: str = ""
    allowed: tuple = ACTIONS
    awb: str = ""                      # the customer sees only its last four characters
    name: str = ""                     # first name, only for the greeting
    pays_online: bool = False          # changed from cash to online payment after the failed delivery
    pay_link: str = ""


# What a customer may ask of the courier, and the note the courier gets
COURIER_NOTES = {
    "call_first": "Please call the customer before arriving",
    "someone_else": "Someone else will receive the parcel",
    "no_bell": "Please do not ring the bell",
    "in_person": "Please hand the parcel over in person, do not leave it anywhere",
    "no_call": "Please do not call the customer",
}


@dataclass
class Reading:
    """What one customer message says. Filled by the rules reader or the model reader."""
    reply: str = ""                        # "yes" or "no" to our last question
    # deliver, anytime, address (new, or the one we have is wrong), pincode (the one we have is wrong), prepaid, cod,
    # no_cash, return, not_ordered, keep, desk, damaged, received (it is already there), exchange, only_day (no other day is possible), none_works (no day at all), later, discount, nobody_came, missed_it, not_then (nobody is there at the time we showed), all_day (with not_then), upset, hello, wrong_number, other_parcel,
    # call_first, someone_else, no_bell, in_person, no_call, language (they ask for another one), other_language (one we do not have),
    # earlier, day_later (than what we showed), last_day (the last one we can offer), thanks, send_link (with prepaid: they ask for the link, not only about it)
    asks: set = field(default_factory=set)
    day: date | None = None
    slot: str = ""
    odd_hour: bool = False                 # "10 pm" or "5 in the morning": the TMS has no slot for that
    hour: int = 0                          # "6 baje", and nothing in the message says morning or evening
    earliest: bool = False                 # they cannot take it before this day ("I am out till Monday")
    not_days: set = field(default_factory=set)
    not_slots: set = field(default_factory=set)
    address: Address = Address()
    swap: tuple = ()                       # ("88", "89") for "89, not 88": only this number of the address changes
    whole: bool = False                    # "only 42 MG Road": this is the whole address, nothing of the old one stays
    take_out: list = field(default_factory=list)      # words the customer wants out of the address we showed
    doubt: bool = False                    # "yes, if ...", "ok, but later": no yes, whatever else reads it as one
    condition: bool = False                # there is an "if" in it
    question: str = ""                     # item, amount, when, hour, why, who, open_box, where, paid, how_pay, link, change, rider, next_time, which_address, other
    asking: bool = False                   # it is a question, whether or not we know the answer
    stop: bool = False
    abusive: bool = False
    off_topic: bool = False
    language: str = "en"
    source: str = "rules"                  # rules | model
    names_return: bool = False             # "send it back", "cancel it": more than "I don't want anything"
    plain_number: str = ""                 # "24" in "yes 24": a day, unless the address we showed has a 24
    address_wrong: bool = False            # "no, the address is wrong"
    unread: tuple[str, ...] = ()           # words that no rule used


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
    missed_day: str = ""                   # the day they wished for, if we cannot book it
    prepaid: bool = False
    offered_online: bool = False           # paying online was our idea, after "I have no cash"
    chosen: bool = False                   # they named the part of the day themselves
    guessed: bool = False                  # the visit we showed was our own suggestion; they named no time
    not_days: list = field(default_factory=list)
    not_slots: list = field(default_factory=list)
    # What a yes would change now: an ordered list of {"kind", "payload"}. Only filled while asked is confirm or return
    proposal: list = field(default_factory=list)
    # confirm, return, when, address, house, pincode; desk and confirming while the customer has to wait for
    # a person or for the TMS; nothing after an abusive message
    asked: str = ""
    booked: dict = field(default_factory=dict)    # {"date", "slot"} once the TMS confirmed it
    returned: bool = False
    sorry: bool = False                    # we have apologised for the trouble. Said once
    greeted: bool = False                  # we answered a "hello?" once. After that it counts as a miss
    stranger: bool = False                 # they said it is the wrong number: no more details about the order
    address_ok: bool = False               # they said the saved address is right, whatever the courier wrote
    no_landmark: bool = False              # they said there is none, so we stop asking
    resting: bool = False                  # they want no visit for now: a thank-you or an "ok" needs no question
    address_saved: bool = False
    misses: int = 0                        # messages in a row that brought us no further
    bad_pincodes: int = 0
    last: list = field(default_factory=list)       # what we wrote last, for "say that again"
    wish: dict = field(default_factory=dict)      # {"date", "slot"} they asked for after the booking. Only a person can book it
    speak: str = ""                        # the language they asked for. It stays, whatever they type in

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
