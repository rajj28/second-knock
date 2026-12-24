"""Finds an address in a message: house and street, landmark, pincode.

The message is cut into chunks at commas and at words that are not part of an address (a day, a phone number).
Each chunk is then a landmark ("near X", "X ke paas"), a city, part of the street address, or just talk.
"""
import re

from app.agent import words as w
from app.agent.text import Words, phrases, plain
from app.agent.types import Address
from app.agent.when import NUMBERS, When

CITY_OF_PINCODE = {"110": "Delhi", "226": "Lucknow", "400": "Mumbai", "411": "Pune", "500": "Hyderabad", "560": "Bengaluru",
                   "600": "Chennai", "641": "Coimbatore", "700": "Kolkata", "800": "Patna"}
CITIES = phrases("""new delhi, delhi, dilli, lucknow, mumbai, bombay, pune, hyderabad, bengaluru, bangalore, chennai, madras, coimbatore, kovai, kolkata, patna, gurgaon, gurugram, noida,
    maharashtra, karnataka, tamil nadu, tamilnadu, telangana, uttar pradesh, bihar, west bengal, port blair, andaman, india,
    नई दिल्ली, दिल्ली, लखनऊ, मुंबई, पुणे, हैदराबाद, बेंगलुरु, बैंगलोर, चेन्नई, कोयंबटूर, कोलकाता, पटना, महाराष्ट्र, बिहार, உத்தர பிரதேசம்,
    சென்னை, கோயம்புத்தூர், கோவை, மும்பை, பெங்களூரு, பெங்களூர், டெல்லி, புனே, ஹைதராபாத், தமிழ்நாடு""")
PLACE = phrases("""flat, house, hno, plot, door, dno, shop, room, floor, flor, flr, block, building, bldg, tower, wing, apartment*, apartmnt*, apt, apts, appartment*, society, soc, residency, residence, villa, villas, heights,
    enclave, complex, colony, nagar, ngr, sector, sec, phase, street, st, strt, road, rd, lane, gali, galli, cross, layout, extension, extn, extention, marg, chowk, mohalla, vihar, bazar, bagh, hostel, pg, village, vill, gaon, gav, gram, taluk, taluka, tehsil, dist, district,
    ward, quarter, quarters, bungalow, chawl, basti, para, pally, salai, theru, veedhi, veethi, nivas, niwas, bhavan, bhawan, sadan, kunj, puram, avenue, garden, gardens, manzil, makan, ka ghar, ke ghar, ka makan, c o, s o, w o, care of, ghar no, ghar number, kothi, dukan, godown, office no, post office, near,
    veetu en, vittu en, kathavu en, kadhavu en, madi, kudiyiruppu,
    फ्लैट, फ़्लैट, मकान, घर नंबर, हाउस, प्लॉट, प्लाट, गली, रोड, सेक्टर, मंजिल, ब्लॉक, अपार्टमेंट*, सोसायटी, सोसाइटी, कॉलोनी, कालोनी, नगर, गांव, गाँव, ग्राम, मोहल्ला, चौक, टावर, बिल्डिंग, दुकान, वार्ड, विहार, लेन, क्रॉस, स्ट्रीट, मार्ग, एक्सटेंशन, हॉस्टल, बस्ती, निवास, भवन,
    வீட்டு எண், கதவு எண், வீடு எண், பிளாட், ஃப்ளாட், ஃபிளாட், பிளாட்*, தெரு*, சாலை, ரோடு, நகர், காலனி, மாடி, அப்பார்ட்மென்ட்*, அபார்ட்மெண்ட்*, அடுக்குமாடி, பிளாக், செக்டர், செக்டார், கிராமம், குறுக்கு, லேன், விடுதி, கடை, எக்ஸ்டென்ஷன், கிராஸ், ஹாஸ்டல்""")

PIN_CUE = r"(?:pin ?codes?|pincode is|pin no|pin number|pin|zip ?code|zip|postal code|पिन ?कोड|पिन|பின் ?கோடு|பின் ?கோட்|பின்கோட்|பின் ?நம்பர்|பின்|pin ?kod[ue]?|pinkod[^ ]*)"
_FILL = r"(?: (?:is|no|number|code|hai|to|h|new|correct|sahi|asli|actually|should|be|will|नंबर|है|सही|का|எண்|சரியான|ka|\|))*"
_DIGIT = {word: str(number) for word, number in NUMBERS.items() if number < 10} | {"o": "0", "oh": "0", "नाइन": "9"}
_DOUBLE = {"double", "डबल", "டபுள்"}
_AFTER_CUE = re.compile(rf" {PIN_CUE}{_FILL} (\d[\d ]*\d)(?= )")
_ALONE = re.compile(r" ([1-9]\d{5}|[1-9]\d\d[ -]\d{3})(?= )")
_SPELLED = re.compile(r" ([1-9](?: \d){5})(?= )")                     # one digit at a time, or number words
_SHORT_PIN = re.compile(r"(?<=\D) ([1-9]\d{4}|[1-9]\d{6})(?=(?: \|)* $)")
_NOT_A_PIN = re.compile(r" (?:order|awb|otp|id|ref|reference|rs|₹|phone|mobile|not|instead of) (?:no |number |is |id )?$")
_DENIED = re.compile(r"^ (?:nahi|nahin|nhi|is wrong|is not|galat|wrong|नहीं|गलत|இல்ல|இல்லை|தப்பு|தவறு)(?! (?:mila|milega))")
PHONE = re.compile(r"(?<= )(?:91 |0 )?(?:(?:91|0)?[6-9]\d{9}|[6-9]\d{4}[ -]\d{5}|[6-9]\d{2}[ -]\d{3}[ -]\d{4})(?= )")
MONEY = re.compile(r"(?<= )(?:(?:rs|₹|inr|rupees|only|sirf|pay|give|just|सिर्फ|केवल) \d+|\d+ (?:rs|rupees?|rupaye|rupay|₹|%|percent|रुपये|रुपए|ரூபாய்|ரூபா))(?= )")

_LANDMARK_WORD = r"(?:land ?mark|landmrk|लैंड ?मार्क|लैण्डमार्क|லேண்ட் ?மார்க்|லேன்ட்மார்க்|லேண்டுமார்க்|அடையாளம்)(?: (?:is|hai|है|:|ka|\|))*"
NEAR_BEFORE = re.compile(rf"(?<= )(?:{_LANDMARK_WORD} (?:near|close to|opposite to)|{_LANDMARK_WORD}|near by to|near by|nearby|near to|near|nr|close to|beside|besides|next to|adjacent to|just near)(?= )")
FACING_BEFORE = re.compile(r"(?<= )(?:just |right )?(?:opposite to|opposite|opp to|opp|behind|in front of|across from|above|below)(?= )")
NEAR_AFTER = re.compile(r"(?<= )(?:(?:ke|k|ki) (?:pas|nazdeek|nazdik|najdik|najdeek|karib|kareeb|bagal|side|near)(?: (?:me|mein|hi|wala|wali))*|के (?:पास|नजदीक|करीब|बगल|साइड)(?: (?:में|ही|वाला|वाली))*|"
                        r"அருகில்|அருகே|அருகாமையில்|பக்கத்தில்|பக்கத்துல|பக்கம்|கிட்ட|pakkathula|pakathula|pakkathil|pakkam|arugil|aruge|arukil|kitta)(?= )")
FACING_AFTER = re.compile(r"(?<= )(?:(?:ke|k) (?:samne|same|piche|peeche|pichhe|upar|niche)(?: (?:wala|wali|hi))*|के (?:सामने|पीछे|ऊपर|नीचे)(?: (?:वाला|वाली|ही))*|"
                          r"எதிரில்|எதிர்ல|எதிரே|எதிர்புறம்|எதிர்|பின்னாடி|பின்னால்|பின்புறம்|பின்னால|மேல்|ethiril|ethirla|ethire|ethir|edhirla|edhiril|pinnadi|pinnaadi|pinpuram)(?= )")
_UNIT = re.compile(r"^(?:(?:flat|house|plot|door|shop|room|h|d|hno|dno|unit|villa|block|tower|wing|f|makan|ghar|फ्लैट|मकान|घर|प्लॉट|பிளாட்|வீட்டு|கதவு)\.? ?-?)?(?:(?:no|number|nos|num|नंबर|எண்|en)\b\.? ?:? ?-?)?"
                   r"(?:[a-z]{1,2}[ -]?)?\d+(?:st|nd|rd|th)?(?:[ ]?[a-z])?(?:[/-]\w+)*$", re.IGNORECASE)
_LEADING_UNIT = re.compile(_UNIT.pattern[:-1] + r"(?=[ ,]|$)", re.IGNORECASE)
_NUMBER_IS = re.compile(r"^(?:my |mera |meri |मेरा )?(?:(flat|plot|shop|room)|house|door|ghar|makan|h|मकान|घर|வீட்டு|கதவு|veetu|kathavu|kadhavu)\.? ?(?:ka |का )?(?:no|number|num|नंबर|எண்|en|nambar)?\.?(?: is| hai| है| :|:) ?(?=\S*\d|[a-z]\b)", re.IGNORECASE)

_NUMBER = r"(?:(?:flat|house|door|plot|shop|room|no|number|h|d|makan|ghar|फ्लैट|मकान|घर|नंबर) )*(?:[a-z]{1,2}[ -]?)?\d{1,4}(?: ?[a-z](?= ))?(?:[/-]\w+)*"
_NOT = r"(?:nahi|nahin|nhi|nai|नहीं|नही|illa|illai|இல்ல|இல்லை)(?: (?:hai|है))?"
_NOT_THAT_NUMBER = (re.compile(rf"(?<= ){_NUMBER} (?:\| )?(not {_NUMBER})(?= )"),                          # "12C not 12B"
                    re.compile(rf"(?<= )(not {_NUMBER})(?= (?:\| )?(?:but |its |it is |is )*{_NUMBER} )"),   # "not 12B, 12C"
                    re.compile(rf"(?<= )((?:{_NUMBER}|[a-z]) {_NOT})(?= (?:\| )?{_NUMBER} )"),               # "12B nahi 12C hai"
                    re.compile(rf"(?<= ){_NUMBER} (?:hai |है )?(?:\| )?({_NUMBER} {_NOT})(?= )"))            # "12C hai, 12B nahi"
EDGE_TALK = phrases("""pta, wala, wali, vala, vali, wale, वाला, वाली, वाले, naya pta, pata likho, tha, thi, था, थी, थे, sorry, actually, correct, right, exact, full, complete, proper, current, new, updated, our, write, note, use, take, add, here, here is, heres, below, following, mistake, missing, was, were, wrong, incomplete, only, but, because,
    i stay at, i stay in, i live at, i live in, i am at, staying at, living at, located at, come to, deliver to, send to, bring to, change to, change it to, make it, note down, write down, should be, will be, as follows, now, instead,
    maf kijiye, maf karna, sorry ji, galti se, likh lo, likho, likhiye, likh lijiye, note karo, note kar lo, note kijiye, pura, poora, sahi wala, rehta hu, rehti hu, rehte hai, rahta hu, par bhejo, pe bhejo, par bhej do, pe bhej do, yaha, yahan, isko, usko, ye raha, yeh raha,
    माफ कीजिए, माफ कीजिये, माफ करना, सॉरी, गलती से, लिख लो, लिखो, लिखिए, लिख लीजिए, नोट करो, नोट कर लीजिए, पूरा, सही, नया, मेरा, हमारा, रहता हूं, रहती हूं, पर भेज दो, पर भेजिए, यहां, यह रहा, ये रहा, इस पते पर, इस पर,
    மன்னிக்கவும், மன்னிச்சிடுங்க, சாரி, முழு, முழுமையான, சரியான, புதிய, புது, இதுதான், இது தான், என்னோட, எங்க, எங்கள், எழுதிக்கோங்க, குறிச்சுக்கோங்க, இங்க, இங்கே, க்கு, உள்ள, இருக்கேன், இருக்கிறேன்,
    mannikkavum, mannichidunga, muzhu, mulu, sariyana, ennoda, enga, ezhuthikonga, eluthikonga, idhu than, ithu than, inga""")
_TALK = [value for value in vars(w).values() if isinstance(value, re.Pattern)] + [EDGE_TALK]
_PART_OF_NAME = {"main", "new", "old", "the", "नया", "मेन"}      # "Main Road", "New Colony"


def read_address(words: Words, when: When, expecting: str = "") -> tuple[Address, set[int]]:
    """The address in the message and the places of its words. expecting: what we just asked for."""
    tokens = words.text.split()
    asked = expecting in ("address", "house")
    pincode, used = _find_pincode(words.text, tokens)
    denied = _denied_numbers(words.text)
    asked, used = asked or bool(denied), used | denied
    cut = used | when.places | words.places(PHONE) | words.places(MONEY)
    talk = set().union(*(words.places(pattern) for pattern in _TALK))
    streets, landmark, city, started = [], "", "", False
    for chunk in _chunks(words, tokens, cut):
        rest, mark, mark_places = _split_landmark(words, tokens, chunk, talk)
        if mark and not landmark:
            town = CITIES.search(f" {plain(mark)} ")
            landmark = mark if not town or town.start() < 2 or town.end() < len(plain(mark)) else mark.rsplit(" ", 1)[0]
            used = used | mark_places
        text = _text(tokens, rest)
        town = CITIES.search(text)
        if town and not text[town.end():].strip():        # a city at the end is not part of the street
            city, used = city or _raw(words, _places(text, town, rest)), used | set(_places(text, town, rest))
            rest = rest[:len(rest) - len(town.group().split())]
        rest = _strip_talk(tokens, rest, talk)
        if not rest:
            continue
        text = _text(tokens, rest)
        has_number = any(re.match(r"\d{1,4}(?!\d)", tokens[place]) for place in rest)
        is_place = bool(PLACE.search(text)) and (has_number or started or bool(pincode or landmark) or asked)
        area = expecting in ("pincode", "confirm") and town and rest     # "Peelamedu Coimbatore" while we talk about the address
        unknown_name = (area or (pincode or landmark) and asked) and not any(place in talk or tokens[place][0].isdigit() for place in rest)
        if started or is_place or unknown_name or (has_number and (asked or re.search(r" [a-z]{1,2} \d| \d+[/-]\d", text))):
            started = True
            streets.append(_tidy(_raw(words, rest)))
            used = used | set(rest)
    line1 = ", ".join(streets)
    return Address(line1, landmark, "" if pincode[:3] in CITY_OF_PINCODE else city, pincode), used


def city_for(address: Address) -> str:
    """The city follows the pincode: the saved city is wrong whenever the pincode was wrong."""
    return CITY_OF_PINCODE.get(address.pincode[:3]) or address.city


def merge(old: Address, new: Address, adding: bool = False) -> Address:
    """Adds what a new message says to what we already know. "No, flat 6" changes only the flat.
    adding: we only miss the pincode, so an area name is more of the same address and not a new one."""
    line1 = new.line1 or old.line1
    if adding and new.line1 and old.line1 and not re.search(r"\d", new.line1):
        line1 = f"{old.line1}, {new.line1}"
    elif new.line1 and old.line1:
        first, _, rest = old.line1.partition(",")
        if _UNIT.match(new.line1):
            line1 = f"{new.line1}, {rest.strip()}" if _UNIT.match(first.strip()) and rest else _swap_unit(old.line1, new.line1)
        elif _UNIT.match(old.line1) and not re.search(r"\d", new.line1.split(",")[0]):
            line1 = f"{old.line1}, {new.line1}"
    merged = Address(line1, new.landmark or old.landmark, new.city or old.city, new.pincode or old.pincode)
    return Address(merged.line1, merged.landmark, city_for(merged), merged.pincode)


def _swap_unit(line1: str, unit: str) -> str:
    """"65" turns "house 56 Teachers Colony" into "house 65 Teachers Colony". "Flat 6" goes in front of "12 Lake Road"."""
    old, label = _LEADING_UNIT.match(line1), re.match(r"\D{3,}", unit)
    if not old or (label and not re.match(r"\D{3,}", old.group())):
        return f"{unit}, {line1}"
    kept = re.match(r"\D{3,}", old.group())
    return (kept.group() if kept and not label else "") + unit + line1[old.end():]


def has_house(line1: str) -> bool:
    """Enough for a courier to find the door: a number, or a named house or village."""
    named = re.search(r"villa|niva|niwa|bhav|bhaw|sadan|manzil|house|hostel|village|gaon|gram|shop|office|makan|kothi|गांव|मकान|भवन|निवास|दुकान|हॉस्टल|கிராம|விடுதி|கடை", line1, re.IGNORECASE)
    return len(line1.strip()) >= 5 and bool(re.search(r"\d", line1) or named)


# --- Parts ----------------------------------------------------------------------------------------------------

def _find_pincode(text: str, tokens: list) -> tuple[str, set[int]]:
    """The last six-digit pincode that the customer did not call wrong. After the word "pincode" any length counts,
    so that we can say "that has only five digits"."""
    text = _digits_from_words(text)
    text = PHONE.sub(lambda m: re.sub(r"\d", "x", m.group()), text)
    best, places = "", set()
    for pattern in (_ALONE, _SPELLED, _AFTER_CUE):
        for match in pattern.finditer(text):
            digits = re.sub(r"\D", "", match.group(1))
            if not 3 <= len(digits) <= 8 or _NOT_A_PIN.search(text[:match.start() + 1]) or _DENIED.match(text[match.end():]):
                continue
            if pattern is _AFTER_CUE and len(digits) != 6 and len(best) == 6:
                continue
            first = text.count(" ", 0, match.start())
            best, places = digits, set(range(first, first + len(match.group().split())))
    if not best:                                       # "..., Sector 21, 40002": five digits at the end are a short pincode
        match = _SHORT_PIN.search(text)
        if match:
            best, places = match.group(1), {text.count(" ", 0, match.start())}
    cue = re.compile(rf"(?<= ){PIN_CUE}(?= )")
    for match in cue.finditer(text):
        first, last = text.count(" ", 0, match.start()) - 1, text.count(" ", 0, match.end()) - 1
        if best and last < min(places) <= last + 8 and "|" not in tokens[last:min(places)]:
            last = min(places) - 1                     # "pincode six lakh twenty, that is 600020"
        places.update(range(first, last + 1))
    return best, places


def _denied_numbers(text: str) -> set[int]:
    """Places of a house number the customer rules out: the "12B" in "12C, not 12B"."""
    found = [match for pattern in _NOT_THAT_NUMBER for match in pattern.finditer(text)]
    return {place for match in found[:1] for place in
            range(text.count(" ", 0, match.start(1)) - 1, text.count(" ", 0, match.end(1)))}


def _digits_from_words(text: str) -> str:
    """"four one one zero two one" becomes "4 1 1 0 2 1". Only runs of four or more, so "do" and "one" stay words."""
    tokens, run = text.split(), []
    for place, token in enumerate(tokens + ["|"]):
        if token in _DIGIT or token in _DOUBLE or (run and re.fullmatch(r"\d", token)):
            run.append(place)
            continue
        if len(run) >= 4:
            for p in reversed(run):                    # "double four" is two fours, and still two words
                tokens[p] = tokens[p + 1] if tokens[p] in _DOUBLE else _DIGIT.get(tokens[p], tokens[p])
        run = []
    return " " + " ".join(tokens) + " "


def _chunks(words: Words, tokens: list, cut: set[int]) -> list[list[int]]:
    chunks, chunk = [], []
    for place, token in enumerate(tokens):
        if token == "|" and set(_raw(words, [place]).strip()) == {"."} and place and (len(tokens[place - 1]) == 1 or tokens[place - 1] in ("no", "st", "dr", "rd", "hno", "apt", "opp", "nr")):
            continue                                   # "H. No. 14" is one piece
        if token in ("|", "~") or place in cut:
            chunks.append(chunk)
            chunk = []
        else:
            chunk.append(place)
    return [chunk for chunk in chunks + [chunk] if chunk]


def _split_landmark(words: Words, tokens: list, chunk: list, talk: set) -> tuple[list, str, set]:
    """Cuts "near X" or "X ke paas" out of a chunk. "Opposite" and "behind" stay in the landmark: they matter."""
    text = _text(tokens, chunk)
    for pattern, keep in ((NEAR_BEFORE, False), (FACING_BEFORE, True)):
        match = pattern.search(text)
        if match:
            cue = _places(text, match, chunk)
            name = _strip_talk(tokens, chunk[chunk.index(cue[-1]) + 1:], talk)
            if name:
                return chunk[:chunk.index(cue[0])], _raw(words, (cue if keep else []) + name), set(cue + name)
            if pattern is NEAR_BEFORE and "mark" not in match.group() and "மார்க்" not in match.group():
                continue
            return chunk[:chunk.index(cue[0])], "", set(cue)
    for pattern, keep in ((FACING_AFTER, True), (NEAR_AFTER, False)):
        match = pattern.search(text)
        if match:
            cue = _places(text, match, chunk)
            before = chunk[:chunk.index(cue[0])]
            start = 0                                  # the landmark starts after the last street word or number
            for index, place in enumerate(before[:-1]):    # the word right before "ke paas" always belongs to the landmark
                if any(ch.isdigit() for ch in tokens[place]) or PLACE.search(f" {tokens[place]} "):
                    start = min(index + (2 if tokens[place] in ("gram", "ग्राम") else 1), len(before) - 1)
            name = _strip_talk(tokens, before[start:], talk)
            if name:
                return before[:start] + chunk[chunk.index(cue[-1]) + 1:], _raw(words, name + (cue if keep else [])), set(cue + name)
    return chunk, "", set()


def _strip_talk(tokens: list, chunk: list, talk: set) -> list:
    """Drops ordinary words from both ends: "my address is B-17 please send" is "B-17"."""
    def kept(index: int, step: int) -> bool:
        word, beside = tokens[chunk[index]], index + step
        if chunk[index] not in talk:
            return True
        if not 0 <= beside < len(chunk):
            return False
        neighbour = tokens[chunk[beside]]
        by_number, by_place = neighbour[0].isdigit(), bool(PLACE.search(f" {neighbour} "))
        if len(word) == 1 and word.isascii():          # "B 17", "H No", "Tower A"
            return by_number or by_place or neighbour in ("no", "number")
        return step == 1 and (by_number and word in ("no", "number") or by_place and word in _PART_OF_NAME)

    start, end = 0, len(chunk)
    while start < end and not kept(start, 1):
        start += 1
    while end > start and not kept(end - 1, -1):
        end -= 1
    return chunk[start:end]


def _tidy(street: str) -> str:
    match = _NUMBER_IS.match(street)
    if match:
        street = f"{match.group(1).capitalize()} {street[match.end():]}" if match.group(1) else street[match.end():]
    street = re.sub(r"(?<=\d) ?(?:by|bata|बटा|बाई|பை) ?(?=\d)", "/", street)
    return re.sub(r"\s+", " ", street).strip(" ,.-")


def _text(tokens: list, chunk: list) -> str:
    return " " + " ".join(tokens[place] for place in chunk) + " "


def _places(text: str, match, chunk: list) -> list:
    first = text.count(" ", 0, match.start()) - 1
    return chunk[first:first + len(match.group().split())]


def _raw(words: Words, places: list) -> str:
    return words.raw[words.spans[places[0]][0]:words.spans[places[-1]][1]] if places else ""
