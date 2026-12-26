"""Small corrections of the address on the card: "it's Station Road yaar", "403 nahi 304", "the building is Shakti Apartments", "last digit of the pin is 8".

rename.py swaps a name the customer denies word for word. This looks at what kind of thing they name (a number, a road, a building, a landmark)
and puts it in the place of the same kind of thing on the card. The card is always shown again before anything is saved."""
import difflib
import re

from app.agent.rename import WHICH_ONE
from app.agent.spoken import SPOKEN, WEAK
from app.agent.text import Words, plain
from app.agent.types import Address


def _set(said: str) -> frozenset:
    return frozenset(plain(word).strip() for word in said.split())


ROADS = _set("road rd street marg lane gali galli theru salai veedhi veethi रोड सड़क गली मार्ग स्ट्रीट தெரு சாலை ரோடு வீதி ஸ்ட்ரீட்")
BUILDINGS = _set("""apartment apartments appartment appartments apts tower towers residency heights kunj niwas nivas nilayam nilaya bhavan bhawan enclave manor residence homes court plaza villa complex society mansion
    अपार्टमेंट अपार्टमेंट्स टावर टावर्स रेजीडेंसी हाइट्स कुंज निवास भवन एन्क्लेव विला सोसायटी அபார்ட்மெண்ட் அபார்ட்மென்ட் அபார்ட்மெண்ட்ஸ் டவர்ஸ் நிலையம் இல்லம் வில்லா ரெசிடென்சி""")
SIGHTS = _set("""atm bank college school temple mandir masjid mosque church gurudwara hospital clinic park station metro market bazaar mall hotel pump chowk circle theatre bakery dairy medical medicals stores store showroom restaurant cafe gym hall stadium kovil koil office
    स्टोर रेस्टोरेंट ढाबा ஸ்டோர் ஆபீஸ் ஆஃபீஸ் एटीएम बैंक कॉलेज स्कूल मंदिर मस्जिद चर्च गुरुद्वारा अस्पताल हॉस्पिटल पार्क स्टेशन मार्केट बाजार मॉल होटल पंप चौक मेडिकल ऑफिस ஏடிஎம் பேங்க் வங்கி கல்லூரி காலேஜ் ஸ்கூல் பள்ளி கோவில் கோயில் மசூதி சர்ச் ஆஸ்பத்திரி மருத்துவமனை பார்க் பூங்கா ஸ்டேஷன் மால் ஹோட்டல் ஆபீஸ்""")
AREAS = _set("""nagar colony vihar layout sector phase stage extension cross khand puram pura mohalla enclave नगर कॉलोनी विहार सेक्टर खंड मोहल्ला நகர் காலனி லேஅவுட் குறுக்கு""")
LABELS = _set("flat house plot door shop villa room makan ghar number no h unit bungalow quarter फ्लैट मकान घर नंबर नं प्लॉट दुकान कमरा வீடு நம்பர் பிளாட் கதவு எண் ஃபிளாட்")
NOT = _set("தப்புங்க thappunga not nahi nahin nhi nai na illa illai illenga illinga kidaiyathu kidaiyadhu wrong galat nako नहीं नही नईं ना न गलत இல்ல இல்லை இல்லங்க இல்லீங்க கிடையாது தப்பு")
GONE = NOT | _set("instead venam vendam vena band closed removed remove hat hata hatao jagah badhila bathila pathila eduthurunga eduthudunga बंद हट हटा हटाओ जगह बदले வேணாம் வேண்டாம் பதிலா எடுத்துருங்க எடுத்துடுங்க மூடிட்டாங்க")
CHANGES = GONE | _set("""but except only should actually mistake spelling correct correction update change its is name naam peru per likho likhna likhiye likhein likhen kar add podunga maathunga mathunga than dhan hai h sorry
    लेकिन पर बस सिर्फ स्पेलिंग सही नाम लिखो लिखिए लिखना लिखीं बदलो कर है ஆனா தான் பேரு பெயர் சரி மாத்துங்க போடுங்க""")
_AFTER_A_NAME = _set("aakunga akunga ஆக்குங்க aur and also as है nu னு daalo daliye daal dal डालो डालिए डाल ba बा बाटे ங்க nga ng hai h है than dhan தான் pls please likho likhna likhiye लिखो लिखिए लिखीं kar कर is ji जी sir yaar and aur और nu னு podunga")
_NOT_A_UNIT = _set("""floor flr st nd rd th baje bje am pm min mins minute minutes hour hours day days din dino baar bar times time rs rupees rupaye rupee digit digits people log kids number% mani naal manikku km phone calls
    बजे दिन मिनट घंटे बार रुपये मंजिल माला அங்கம் மணி நாள் ரூபா ரூபாய் மாடி தடவை அंक अंक""")
_PART_OF = _set("लेन लाइन தெரு லேன் குறுக்கு galli street cross tower sector sec lane gali block wing phase road street floor pin pincode last पिन सेक्टर गली ब्लॉक टावर பின் பின்கோடு")
_MONEY = _set("cash rs rupees rupaye amount change pay paisa paise upi कैश रुपये पैसे பணம் ரூபாய் காசு")
_VAGUE = _set("doosri dusri doosra dusra teesri pichli agli bagal दूसरी दूसरा तीसरी पिछली अगली बगल main side back front next same high cross service inner outer मेन மெயின்")
_WAY = _set("from via by through towards side se से வழியா vazhiya")
_MARKS = _set("wali wala vali vaali वाली वाला ke के ka ki का की landmark near opposite opp name naam peru called लैंडमार्क नाम பேரு லேண்ட்மார்க் pakkathula pakkam pakathula பக்கத்துல பக்கம் and aur और se ab now")
_AFTER_A_KIND = _set("is name naam ka ki hai nahi to and peru per है का की नाम तो नहीं பேரு பெயர் பேர்")
_MOVED = _set("new naya nayi naye shifted maariten maarittom vera नया नई नये புது வேற மாறிட்டோம் மாறிட்டேன்")
_BUT = _set("but except only just bas lekin par magar sirf बस लेकिन पर मगर सिर्फ aana ana ஆனா ஆனால் மட்டும் mattum")
_PARTS = _set("flat pin pincode building landmark number फ्लैट पिन पिनकोड नंबर பின்கோடு நம்பர்")
_FINE = _set("ok okay fine correct right same sahi theek thik thk सही ठीक சரி sari")
_KIND_WORDS = _set("spelling building bldg society landmark address बिल्डिंग सोसायटी लैंडमार्क பில்டிங் லேண்ட்மார்க்")
_LAST = re.compile(r" (?:last|akhri|akhiri|akhir|आखिरी|आखरी|अंतिम|kadaisi|kadasi|kadesi|கடைசி)[^ ]* ")
_PIN = re.compile(r" (?:pin|pincode|pincod|पिन|पिनकोड|பின்|பின்கோ)[^ ]* ")
_NAMED = re.compile(r" (?:name|naam|nam|peru|per|नाम|பேரு|பெயர்|பேர்) (?:(?:is|hai|to|है|தான்) )*")
# "lane 5", "gali no 2", "2nd cross", "2வது குறுக்கு தெரு"
_LANE = r"(?:lane|gali|galli|street|cross|लेन|गली|தெரு|லேன்)"
_NUMBERED = re.compile(rf" (?:{_LANE} (?:(?:no|number|नंबर|நம்பர்) )?\d{{1,2}}|\d{{1,2}} ?(?:st|nd|rd|th|वीं|வது|vadhu|vathu) (?:(?:main|குறுக்கு|kurukku) )?(?:{_LANE}|main|theru|குறுக்கு))(?= )")
_BY = re.compile(r" (?:near|nearby|opp|opposite|next to|beside|behind) ")
_KIND_IS = r" (?:the |that |wo |woh )?{} (?:is|hai|ka naam|का नाम|name is|है) "
# The same sight in the other scripts.
_TWINS = [_set(line) for line in ("atm एटीएम ஏடிஎம்", "bank बैंक பேங்க் வங்கி", "temple mandir मंदिर கோவில் கோயில் kovil koil", "school स्कूल ஸ்கூல் பள்ளி", "college कॉलेज காலேஜ்",
                                  "hospital अस्पताल हॉस्पिटल ஆஸ்பத்திரி", "park पार्क பார்க்", "station स्टेशन ஸ்டேஷன்", "church चर्च சர்ச்", "masjid mosque मस्जिद மசூதி", "mall मॉल மால்")]
_FLOORS = _set("floor manzil manjil mala maadi madi मंजिल माला மாடி")
_OUR_HOUSE = _set("hamara hamari mera meri mine ours हमारा हमारी हमाओ हमार मेरा मेरी namma enga நம்ம எங்க என்")
_EXTRA = r"(?:[a-h] (?:wing|block|tower)|(?:wing|block|tower) (?:[a-h]|\d{1,2})|[a-h])"
LONGEST = 26


def amended(message: str, shown: Address) -> Address | None:
    """The address on the card with their correction in it. None if they correct nothing that we can place for sure."""
    words = Words(message)
    tokens = words.text.split()
    if not shown.line1 or len(tokens) > LONGEST + tokens.count("|") or "http" in message or set(tokens) & _MOVED:
        return None
    clauses = _clauses(words, tokens)
    if _LAST.search(words.text) and _PIN.search(words.text):
        return _last_digits(tokens, shown)
    if not set(tokens) & CHANGES and not any(tokens[place].isdigit() for clause in clauses for place in clause) and not _road_and_another(tokens, shown):
        return None
    line1 = _number(words, tokens, clauses, shown.line1)
    if street := _spelled(words, tokens, shown.line1):
        return Address(street, shown.landmark, shown.city, shown.pincode)
    if street := _numbered_street(words, tokens, shown):
        return Address(street, shown.landmark, shown.city, shown.pincode)
    number, names, used, sure = line1 != shown.line1, 0, set(), False
    if set(tokens) & CHANGES or _road_and_another(tokens, shown):
        for kinds in (BUILDINGS, ROADS):
            name, places = _new_name(words, tokens, clauses, kinds, shown)
            old = _names_of(shown.line1, kinds)
            if name and len(old) == 1:
                line1 = re.sub(rf"(?i)(?<!\w){re.escape(old[0])}(?!\w)", lambda _: name, line1, count=1)
                names, used = names + 1, used | places
                sure = _gone(tokens, old[0]) or bool(_NAMED.search(words.text))
    landmark, places = _new_landmark(words, tokens, clauses, shown, number)
    pincode = _new_pin(tokens)
    if not pincode and any(re.fullmatch(r"[1-9]\d{5}", token) and token != shown.pincode for token in tokens):
        return None                                     # two pincodes, or one they take back
    if names and not _about_the_card(tokens, used, shown):
        return None
    if pincode and pincode != shown.pincode and (names or number and landmark or number and set(tokens) & (SIGHTS | BUILDINGS | ROADS | AREAS)):
        return None
    if number + names > (2 if sure and names == 1 else 1) or names and pincode and pincode != shown.pincode or not (number or names or landmark):
        return None                                     # that much is a new address, and rules.py reads it as one
    if _more_of_an_address(tokens, clauses, used | places, shown, line1, 0 if pincode and pincode != shown.pincode else 1 if number else 3):
        return None
    return Address(line1, landmark or shown.landmark, "" if pincode else shown.city, pincode or shown.pincode)


def _gone(tokens: list, name: str) -> bool:
    """They say that this name on the card is wrong."""
    said = [token for token in Words(name).text.split() if token != "|"]
    gone = GONE | {"mat", "मत"}
    return any(tokens[place:place + len(said)] == said and (_denied(tokens, place, place + len(said) - 1) or set(tokens[place + len(said):place + len(said) + 2]) & gone)
               for place in range(len(tokens)))


def _road_and_another(tokens: list, shown: Address) -> bool:
    """"Why did you write MG Road, our house is on Kursi Road": the road on the card and one that is not on it."""
    roads = _names_of(shown.line1, ROADS)
    said = f" {' '.join(tokens)} "
    return len(roads) == 1 and f" {plain(roads[0]).strip()} " in said and bool(set(tokens) & _OUR_HOUSE) and sum(token in ROADS for token in tokens) == 2


def _numbered_street(words: Words, tokens: list, shown: Address) -> str:
    """"It is lane 5 and not MG Road": the numbered street goes where the road stands on the card."""
    roads, streets = _names_of(shown.line1, ROADS), list(_NUMBERED.finditer(words.text))
    if len(roads) != 1 or len(streets) != 1 or not _gone(tokens, roads[0]):
        return ""
    first = words.text[:streets[0].start() + 1].count(" ") - 1
    last = first + streets[0].group().strip().count(" ")
    if any(re.search(r"\d", token) for place, token in enumerate(tokens) if not first <= place <= last):
        return ""
    return shown.line1.replace(roads[0], words.raw[words.spans[first][0]:words.spans[last][1]].strip(" ,.-"))


def _spelled(words: Words, tokens: list, line1: str) -> str:
    """"The spelling is Shanthi with h": one word that looks like a word on the card and is not the same."""
    if not set(tokens) & _set("spelling spell spelt spelled स्पेलिंग ஸ்பெல்லிங்"):
        return ""
    card = [word for word in re.findall(r"[A-Za-z]{4,}", line1) if plain(word).strip() not in ROADS | BUILDINGS | LABELS]
    found = {(word, words.raw[slice(*words.spans[place])]) for place, token in enumerate(tokens) if len(token) > 3 and token.isascii() and token.isalpha() for word in card
             if token != plain(word).strip() and difflib.SequenceMatcher(None, token, word.lower()).ratio() > 0.8 and not _denied(tokens, place, place)}
    if len(found) != 1:
        return ""
    old, new = found.pop()
    return line1.replace(old, new[:1].upper() + new[1:])


def _about_the_card(tokens: list, used: set, shown: Address) -> bool:
    """They name what stands on the card, or say which part is wrong: "MG Road nahi", "the building is". Not "I was at Morning Star Apartments"."""
    others = {token for place, token in enumerate(tokens) if place not in used}
    return bool(others & (set(Words(f"{shown.line1}, {shown.landmark}").text.split()) | ROADS | BUILDINGS | _KIND_WORDS) - {"|"})


def _more_of_an_address(tokens: list, clauses: list, used: set, shown: Address, line1: str, spare: int) -> bool:
    """Something else in the message belongs to an address and is not on the card: "Plot 9, Lane 4, Shivaji Colony"."""
    card = set(Words(f"{shown.line1}, {shown.landmark}").text.split())
    left = [(place, token) for place, token in enumerate(tokens) if place not in used and token not in card and token != "|" and not re.search(r"\d", token)]
    numbers = set(re.findall(r"\d+", f"{shown.line1} {shown.landmark} {line1}"))
    if any(re.fullmatch(r"\d{1,4}(?:[/-]\w+)?", token) and token not in numbers and not set(tokens[place + 1:place + 2]) & _NOT_A_UNIT and not set(tokens[max(place - 1, 0):place]) & {"tower", "block", "wing"}
           and not _denied(tokens, place, place) for place, token in enumerate(tokens)):
        return True                                     # "12 Station Road" is a new address, "Station Road" a correction
    talks_of_it = bool(card & set(tokens) - {"|"})
    left = [(place, token) for place, token in left if not (token in ROADS | BUILDINGS and set(tokens[place + 1:place + 2]) & _AFTER_A_KIND)]      # "the street is Park Road"
    left = [(place, token) for place, token in left if not {token, *tokens[place + 1:place + 2]} & _FLOORS]
    left = [(place, token) for place, token in left if not (place and tokens[place - 1] in _VAGUE)]      # "in the next lane" is on the way, not in the address
    if any(token in ROADS | AREAS or token in BUILDINGS and not talks_of_it for place, token in left if not _denied(tokens, place, place)):
        return True
    sentences = {place for clause in clauses if len(clause) > 4 or used & set(clause) or tokens[clause[-1]] in NOT for place in clause}      # "my grandfather kept the name" is talk, "Model Town" is a place
    return sum(len(token) > 2 and place not in sentences and token not in SPOKEN | WEAK | LABELS | CHANGES | _PART_OF | _AFTER_A_NAME | SIGHTS | BUILDINGS for place, token in left) > spare


def leaves_a_part_open(message: str) -> bool:
    """"Address is fine, only the apartment name is ...": a yes with a "but" about one part of the address. The old address must not be saved on it."""
    tokens = Words(message).text.split()
    buts = [place for place, token in enumerate(tokens) if token in _BUT]
    return any(token in (ROADS | BUILDINGS | _KIND_WORDS | _PARTS) - {"address"} and not set(tokens[place + 1:place + 3]) & _FINE for but in buts for place, token in enumerate(tokens[but:but + 7], but))


def _clauses(words: Words, tokens: list) -> list[list[int]]:
    """The places of each clause, without the ones that end in a question mark."""
    clauses, clause = [], []
    for place, token in enumerate([*tokens, "|"]):
        if token != "|":
            clause.append(place)
            continue
        if clause and "?" not in words.raw[words.spans[clause[-1]][1]:words.spans[clause[-1]][1] + 2]:
            clauses.append(clause)
        clause = []
    return clauses


def _denied(tokens: list, first: int, last: int) -> bool:
    if tokens[last + 1:last + 2] == ["not"] and tokens[last + 2:last + 3] not in ([], ["|"]):
        return False                                    # "8 not 0" denies the 0
    after = [token for token in tokens[last + 1:last + 4] if token not in ("|", "to", "तो", "wala", "vala", "bhi")]
    if "|" in tokens[last + 1:last + 2]:
        after = []
    before = tokens[max(first - 1, 0):first]
    jagah = " ".join(tokens[last + 1:last + 3])
    return bool(before and before[0] == "not" or tokens[max(first - 2, 0):first] == ["instead", "of"] or after and after[0] in NOT or re.match(r"(?:ki|ke|की|के) (?:jagah|badle|bajay|जगह|बदले)|ku (?:badhila|bathila)|க்கு பதி", jagah))


def _last_digits(tokens: list, shown: Address) -> Address | None:
    said = {token for place, token in enumerate(tokens) if token.isdigit() and len(token) < 4 and not _denied(tokens, place, place)
            and not set(tokens[place + 1:place + 2]) & {"digit", "digits", "number", "numbers", "ank", "अंक", "நம்பர்"}}
    if len(said) != 1 or not re.fullmatch(r"\d{6}", shown.pincode):
        return None
    digits = said.pop()
    return Address(shown.line1, shown.landmark, "", shown.pincode[:-len(digits)] + digits)


def _new_pin(tokens: list) -> str:
    pins = [token for place, token in enumerate(tokens) if re.fullmatch(r"[1-9]\d{5}", token) and not _denied(tokens, place, place)]
    return pins[0] if len(set(pins)) == 1 else ""


def _number(words: Words, tokens: list, clauses: list, line1: str) -> str:
    """The line with the right house number."""
    card = re.search(r"(?i)(?:\b(flat|house|plot|door|shop|villa|room|makan|फ्लैट|मकान|प्लॉट|வீடு)\.? ?(?:no\.?|number)? ?)?(?<!\w)([a-z]-)?(\d{1,4})(?!\w)", line1)
    if not card:
        return line1
    now = card.group(3)
    new, there, answers, letters = set(), False, set(), set()
    for clause in clauses:
        for place in clause:
            token, following = tokens[place], tokens[place + 1:place + 2]
            before = tokens[max(place - 2, 0):place]
            if not re.fullmatch(r"\d{1,4}", token) or set(following) & _NOT_A_UNIT or any(near.isdigit() for near in [*following, *before[-1:]]):
                continue
            if set(before[-1:]) & _PART_OF or set(before[:1]) & _PART_OF and set(before[-1:]) & LABELS:
                continue
            if token == now:
                there = True
                continue
            if _denied(tokens, place, place):
                return line1                            # "304 nahi, 403": the card is right
            labelled = bool(set(before) & LABELS or set(following) & {"hai", "है", "is"} and set(tokens[place + 2:place + 3]) & _OUR_HOUSE or set(following) & _OUR_HOUSE)
            ends = not following or following[0] == "|" or following[0] in _AFTER_A_NAME or following[0] in SPOKEN - WEAK or following[0] in _OUR_HOUSE or following[0] in NOT
            if ends and not {tokens[spot] for spot in clause} & _MONEY:
                letter = before[-1] if before and re.fullmatch("[a-z]", before[-1]) and words.raw[words.spans[place - 1][0]].isupper() else ""
                if letter and not card.group(2):
                    letters.add(f"{letter.upper()}-")   # "B-203"
                new.add(token)
                if labelled or len(clause) < 4 and len(token) == len(now) > 2 and (not following or following[0] == "|" or following[0] in _AFTER_A_NAME):
                    answers.add(token)
    if len(new) == 1 and (answers or there and (len(next(iter(new))) == len(now) > 2 or _denied_somewhere(tokens, now))):
        return line1[:card.start(3)] + "".join(letters) + new.pop() + line1[card.end(3):] if len(letters) < 2 else line1
    return _same_number(words, tokens, line1, card) if there and not new else line1


_SLASHED = re.compile(r"(?i)(?<![\w/])(\d{1,4}) ?/ ?([a-z]|\d{1,4}[a-z]?)(?![\w/])")


def slashed(message: str, shown: Address) -> Address | None:
    """"ghar no 17 nahi 17/B hai": the number on the card, with the part behind the slash that was missing."""
    card = re.search(r"(?<![\w/])(\d{1,4})(?![\w/])", shown.line1)
    found = {(first, last.upper()) for first, last in _SLASHED.findall(message)}
    tokens = Words(message).text.split()
    if not card or len(found) != 1 or re.search(r"(?<!\d)[1-9]\d{5}(?!\d)", message) or len(tokens) > LONGEST:
        return None
    first, last = found.pop()
    named = set(tokens) & (LABELS - {"h", "no"} | _KIND_WORDS) or not last.isdigit() and set(tokens) & NOT      # and not 5/1, the date
    if first != card.group(1) or not named or _more_of_an_address(tokens, [], set(), shown, f"{shown.line1} {last}", 3):
        return None
    return Address(shown.line1[:card.end(1)] + "/" + last + shown.line1[card.end(1):], shown.landmark, shown.city, shown.pincode)


def _denied_somewhere(tokens: list, token: str) -> bool:
    return any(said == token and _denied(tokens, place, place) for place, said in enumerate(tokens))


def _same_number(words: Words, tokens: list, line1: str, card: re.Match) -> str:
    """"403 B wing", "B-403", "House 403 not flat": the number is right and something beside it is not."""
    now, text = card.group(3), words.text
    label = re.search(rf" (house|plot|villa|door|shop|makan|bungalow|मकान|प्लॉट|வீடு) (?:no |number |नंबर )?{now} ", text)
    old = plain(card.group(1) or "").strip()
    if label and old and label.group(1) != old and any(token == old and _denied(tokens, place, place) for place, token in enumerate(tokens)):
        said = words.raw[words.spans[text[:label.start(1)].count(" ") - 1][0]:][:len(label.group(1))]
        return line1[:card.start(1)] + said.capitalize() + line1[card.end(1):]
    found = [match for match in re.finditer(rf"(?<= {now} ){_EXTRA}(?= )", text) if _capital(words, text, match)]
    if found:
        best = max(found, key=lambda match: len(match.group()))
        first = text[:best.start()].count(" ") - 1
        extra = words.raw[words.spans[first - 1][1]:words.spans[first + best.group().count(" ")][1]]      # " B wing", or the "B" of "12B"
        after = line1[card.end(3):]
        if len(best.group()) == 1 and (letter := re.match(r"[ -]?[A-Ha-h](?![^\W_])", after)):      # "47 B not A" beside "47 A, Nehru Nagar"
            return line1[:card.end(3)] + letter.group()[:-1] + best.group().upper() + after[letter.end():]
        return line1 if plain(after).strip().startswith(plain(extra).strip()) else f"{line1[:card.end(3)]}{extra}{after}"
    before = re.search(rf"(?<= )([a-h])(?= {now} )", text)
    if before and not card.group(2) and words.raw[words.spans[text[:before.start()].count(" ") - 1][0]].isupper():
        return line1[:card.start(3)] + before.group().upper() + "-" + line1[card.start(3):]
    return line1


def _capital(words: Words, text: str, match: re.Match) -> bool:
    return len(match.group()) > 1 or words.raw[words.spans[text[:match.start()].count(" ") - 1][0]].isupper()


def _runs(words: Words, tokens: list, clause: list, kinds: frozenset, card: set) -> list[list[int]]:
    """The names of this kind in a clause: "Station Road", "Shanti Kunj". The words before the last one go back to the first word that is no name."""
    found = []
    for index, place in enumerate(clause):
        if tokens[place] not in kinds:
            continue
        run = [place]
        for before in reversed(clause[max(index - 3, 0):index]):
            token = tokens[before]
            a_name = token in card or words.raw[words.spans[before][0]].isupper()       # "shanti" and "Good" are talk too, and "M G Marg" has two
            if (token in SPOKEN or token in WEAK) and not a_name or token in NOT | GONE | LABELS | _MARKS | ROADS | BUILDINGS | _OUR_HOUSE | _KIND_WORDS or token in CHANGES and not a_name or token.endswith(("றது", "ரது")) or re.search(r"\d", token) or WHICH_ONE.fullmatch(token):
                break
            run.insert(0, before)
        if len(run) > 1 and tokens[run[-2]] not in {"wali", "vali", "वाली", "vaali"} and not {tokens[spot] for spot in run[:-1]} <= _VAGUE:
            found.append(run)
    return found


def _new_name(words: Words, tokens: list, clauses: list, kinds: frozenset, shown: Address) -> tuple[str, set]:
    """The one road or building they name that is not on the card, and its places in the message."""
    card = f" {plain(shown.line1)} {plain(shown.landmark)} "
    names = {}
    for clause in clauses:
        for run in _runs(words, tokens, clause, kinds, set(card.split()) - {"|"}) + _called(words, tokens, clause, kinds):
            said = " ".join(tokens[place] for place in run)
            if any(f" {' '.join(said.split()[start:])} " in card for start in range(len(run) - 1)) or f" {said} " in card or _denied(tokens, run[0], run[-1]) or set(tokens[max(run[0] - 1, 0):run[0]]) & _WAY or set(tokens[run[-1] + 1:run[-1] + 2]) & _WAY:
                continue
            names[said] = words.raw[words.spans[run[0]][0]:words.spans[run[-1]][1]].strip(" ,.-"), set(run)
    return next(iter(names.values())) if len(names) == 1 else ("", set())


def _called(words: Words, tokens: list, clause: list, kinds: frozenset) -> list[list[int]]:
    """"the building name is Shanti Kunj", "road ka naam Ashok Path hai": the kind stands before the name."""
    text = " " + " ".join(tokens[place] for place in clause) + " "
    match = _NAMED.search(text)
    before = text[:match.start()].split() if match else []
    labels = kinds | (_set("building bldg बिल्डिंग பில்டிங்") if kinds is BUILDINGS else frozenset())
    if not match or not set(before[-3:]) & labels:
        return []
    run = []
    for place in clause[text[:match.end()].count(" ") - 1:][:4]:
        if tokens[place] in NOT | _AFTER_A_NAME or tokens[place] in SPOKEN and run or re.search(r"\d", tokens[place]):
            break
        run.append(place)
    return [run] if run and tokens[run[-1]] not in ROADS | BUILDINGS and sum(len(tokens[place]) for place in run) > 3 else []


def _names_of(line1: str, kinds: frozenset) -> list[str]:
    """The road names, or the building names, that stand in the line on the card."""
    words = Words(line1)
    tokens = words.text.split()
    found = []
    for place, token in enumerate(tokens):
        if token in kinds:
            first = place
            while first and tokens[first - 1] != "|" and not re.search(r"\d", tokens[first - 1]) and tokens[first - 1] not in ROADS | BUILDINGS and tokens[first - 1] not in LABELS:
                first -= 1
            if first < place:
                found.append(words.raw[words.spans[first][0]:words.spans[place][1]])
    return found


def _new_landmark(words: Words, tokens: list, clauses: list, shown: Address, number: bool = False) -> tuple[str, set]:
    """"SBI ATM is closed, write HDFC Bank": the old landmark goes and exactly one other sight is named."""
    old = [token for token in Words(shown.landmark).text.split() if token != "|"]
    if not old:
        return "", set()
    old += [twin for twins in _TWINS if twins & set(old) for twin in twins - set(old) if _gone(tokens, twin)]
    labelled = bool(re.search(r" (?:landmark|लैंडमार्क|லேண்ட்மார்க்) ", words.text) or number and _BY.search(words.text)
                    or any(re.search(_KIND_IS.format(re.escape(token)), words.text) for token in old if token in SIGHTS))
    if not (labelled or set(old) & set(tokens)) or not labelled and not set(tokens) & GONE:
        return "", set()
    names = {}
    for clause in clauses:
        for run in _runs(words, tokens, clause, SIGHTS, set(old)):
            while run[-1] + 1 in clause and tokens[run[-1] + 1] not in SPOKEN | CHANGES | _AFTER_A_NAME | WEAK | ROADS | _MARKS and not re.search(r"\d", tokens[run[-1] + 1]):
                run.append(run[-1] + 1)                 # "Sagar medical store", "Wave Mall gate"
            said = [tokens[place] for place in run]
            if tokens[run[-1]] in _MARKS or set(tokens[run[-1] + 1:run[-1] + 2]) & {"wali", "wala", "वाली", "वाला"}:
                continue
            if said != old and not _denied(tokens, run[0], run[-1]) and " ".join(said) not in " ".join(old) and not set(said) <= set(old):
                names[" ".join(said)] = words.raw[words.spans[run[0]][0]:words.spans[run[-1]][1]].strip(" ,.-"), set(run)
    return next(iter(names.values())) if len(names) == 1 else ("", set())
