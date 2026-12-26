"""One name in the address on the card is wrong: "not Green Park, it's Hauz Khas", "MG Road nahi, Brigade", "the street name is wrong, Brigade Road".

It only acts when the name they deny stands in the address we showed, so an ordinary "not X, Y" is never taken for a change of address."""
import re

from app.agent.address import SENTENCE
from app.agent.text import EVERYDAY, Words, phrases, plain
from app.agent.types import Address

_NOT = r"(?:nahi|nahin|nhi|nai|na|nahi hai|nhi h|nahi h|galat|galat hai|wrong|is wrong|is not right|illa|illai|illinga|kidaiyathu|kidayadhu|thappu|thappa|नहीं|नहीं है|गलत|गलत है|இல்ல|இல்லை|இல்லீங்க|இல்லங்க|கிடையாது|தப்பு|தவறு)"
_FOR = r"(?:ki jagah|ke jagah|ki jagah pe|ke badle|ke bajay|की जगह|के बदले|के बजाय|ku badhila|ku bathila|ku pathila|kku badhila|க்கு பதிலா|க்கு பதில்|கு பதிலா|பதிலா)"
_BEFORE = r"(?:not|its not|it is not|isnt|instead of|there is no|its no longer|nahi ki|na ki)"
_KIND = {"street": r"road|rd|street|st|lane|marg|gali|galli|theru|salai|veedhi|veethi|cross|रोड|सड़क|सडक|गली|मार्ग|स्ट्रीट|தெரு|சாலை|ரோடு|வீதி|ஸ்ட்ரீட்",
         "building": r"building|bldg|society|apartment|apartments|apts?|tower|towers|residency|villa|heights|complex|मकान|बिल्डिंग|सोसायटी|सोसाइटी|अपार्टमेंट|बिल्डिंग्स|பில்டிங்|அபார்ட்மெண்ட்|அபார்ட்மென்ட்|குடியிருப்பு",
         "area": r"area|colony|nagar|locality|mohalla|vihar|layout|इलाका|कॉलोनी|नगर|मोहल्ला|ஏரியா|நகர்|காலனி",
         "landmark": r"landmark|लैंडमार्क|லேண்ட்மார்க்|அடையாளம்"}
_ROAD = re.compile(r"(?i)(?:road|rd|street|st|lane|marg|theru|salai|रोड|गली|मार्ग|தெரு|சாலை|ரோடு)$")
_NUMBERED = re.compile(r"(?:lane|gali|galli|cross|street|main|लेन|गली|தெரு|லேன்|குறுக்கு)[^|]*\d|\d[^|]*(?:lane|gali|galli|cross|street|main|लेन|गली|தெரு|லேன்|குறுக்கு)")
_SIGHT = re.compile(r"(?<![^ ])(?:atm|bank|temple|mandir|masjid|church|school|college|hospital|park|station|mall|shop|store|hotel|post office|एटीएम|बैंक|मंदिर|मस्जिद|स्कूल|कॉलेज|अस्पताल|पार्क|स्टेशन|दुकान|டெம்பிள்|ஏடிஎம்|பேங்க்|வங்கி|கோவில்|கோயில்|ஸ்கூல்|பள்ளி|பார்க்|ஸ்டேஷன்|கடை|ஆபீஸ்|ஆஃபீஸ்)(?![^ ])")
_BY_IT = re.compile(r"(?i) (?:(?:ke|k|के) (?:paas|pas|pass|samne|saamne|peeche|piche|bagal me|bagal mein|पास|सामने|पीछे|बगल में)|பக்கம்|பக்கத்துல|பக்கத்தில்|கிட்ட|எதிர்ல|எதிரில்|pakkam|pakkathula|kitta|ethirla)$")
_NAME = r"(?: (?:name|names|naam|ka naam|ka name|peru|per|pera|का नाम|का नेम|பேரு|பெயர்|பேர்|பெயரு))?"
_BAD = (r"(?: (?:is|was|hai|h|to|bhi|है|तो|भी))*(?: (?:wrong|incorrect|not correct|not right|galat|galat hai|galat h|galat likha hai|galat likha|galat likh diya|thappu|thappa irukku|thappa iruku|thappa pottuten|thappa potten|"
        r"गलत|गलत है|गलत लिखा है|गलत लिखा|गलत लिख दिया|தப்பு|தவறு|தப்பா இருக்கு|தப்பா போட்டுட்டேன்|தப்பா இருக்குங்க)|(?: should be| should read| must be| shd be| hona chahiye| होना चाहिए))")
_TALK = phrases("""landmark, landmark is, landmark hai, लैंडमार्क, लैंडमार्क है, லேண்ட்மார்க், balki, बल्कि, namma, namma veedu, enga veedu, nga, நம்ம, நம்ம வீடு, எங்க வீடு, ங்க, hamara ghar, hamara ghar to, mera ghar, mera ghar to, हमारा घर, हमारा घर तो, मेरा घर, मेरा घर तो,
    but, par, magar, lekin, पर, लेकिन, मगर, ana, aanaa, anaal, ஆனா, ஆனால், its, it is, it should be, should be, it must be, that is, thats, is, are, the, a, but, no, yes, yeah, ya, ok, okay, sorry, actually, please, pls, plz, correct, correct one, right one, name, right, real, change, change it to, change to, make it, put, write, add, with, to, and, use, only, instead, here,
    rest is same, rest same, rest all same, rest is ok, rest is fine, rest is correct, everything else is same, everything else is ok, everything else is right, everything else is fine, others same, other things are right, all else is right, also, now, new, my, our,
    hai, h, he, ye, yeh, wo, woh, vo, to, toh, bhi, sahi, sahi hai, sahi naam, asli, likho, likh do, likhna, likh dijiye, likhiye, kar do, karo, kar dijiye, kardo, chahiye, hona chahiye, hoga, haan, han, ha, ji, bhai, bhaiya, baaki sab same, baaki sab sahi hai, baaki sab sahi, baaki sahi hai, baki sab same, baki sab sahi hai, baki sab sahi, baki sahi hai, baki same, baki same hai, baki sab thik hai, baaki sab thik hai, baki thik hai, naam, ka, ki, nahi,
    है, यह, ये, वो, तो, भी, सही, सही है, सही नाम, असली, लिखो, लिख दो, लिखना, लिख दीजिए, लिखिए, कर दो, कर दीजिए, चाहिए, होना चाहिए, होगा, हां, जी, भैया, नाम, का, की, बाकी सब सही है, बाकी सही है, बाकी सब ठीक है, बाकी ठीक है, बाकी सब वही, बाकी वही,
    adhu, idhu, athu, ithu, than, dhan, dhaan, aama, ama, mathathu ellam sari, mathadhu ellam sari, mathathu sari, mathadhu sari, meethi sari, mathathellam sari, nu podunga, podunga, nu maathunga, maathunga, nu ezhudhunga, ezhudhunga, nu, sariyana, peru, anna,
    அது, இது, தான், ஆமா, ஆமாம், மத்தது எல்லாம் சரி, மத்ததெல்லாம் சரி, மத்தது சரி, மற்றது சரி, மீதி சரி, னு போடுங்க, போடுங்க, னு மாத்துங்க, மாத்துங்க, மாற்றுங்க, னு, ன்னு, சரியான, பேரு, பெயர், அண்ணா, சரி""")


_NO_NAME = re.compile(r"not|nahi|nahin|illa|नहीं|இல்ல|why|where|who|how|when|what|which|is|was|am|i|he|she|they|because|kyu|kyun|kyon|kaise|kahan|kaha|kab|kaun|kya|mil|raha|rahi|क्यों|कैसे|कहां|कब|कौन|क्या|मिल|en|yen|enga|epdi|eppo|yaaru|ஏன்|எங்க|எப்படி|எப்போ|யாரு|என்ன|enna")


def renamed(message: str, shown: Address) -> Address | None:
    """The address on the card with the name they corrected. None if the message corrects no name of it."""
    words = Words(message)
    text = words.text
    if not (shown.line1 or shown.landmark) or len(text.replace("|", " ").split()) > 24:
        return None
    parts = [part.strip() for part in shown.line1.split(",") if part.strip()]
    for number, part in enumerate([*parts, shown.landmark]):
        for wrong in _names(part):
            said = re.escape(wrong)
            matches = [re.search(pattern, text) for pattern in (rf"(?<= ){_BEFORE} (?:the |a |in |at |on |near )?{said}(?: anymore| any more)?(?= )", rf"(?<= ){said} {_FOR}(?= )", rf"(?<= ){said} (?:[|] )?{_NOT}(?= )")]
            if any(matches):                               # "not MG Road" denies the whole name, and not the "MG" in it
                right = next(filter(None, (_right_name(words, match, wrong) for match in matches if match)), "")
                return _with(parts, shown.landmark, number, wrong, right) if right else None
    for kind, names in _KIND.items():
        match = re.search(rf"(?<= )(?:the |my |your )?(?:{names}){_NAME}{_BAD}(?= )", text)
        right = match and _right_name(words, match, "")
        if right:
            places = [len(parts)] if kind == "landmark" else [number for number, part in enumerate(parts) if re.search(rf"(?<![^ ])(?:{names})(?![^ ])", plain(part))]
            if len(places) == 1:
                old = ([*parts, shown.landmark])[places[0]]
                return _with(parts, shown.landmark, places[0], _without_number(old), right)
    return None


_ANY_KIND = re.compile("|".join(_KIND.values()))
WHICH_ONE = re.compile(r"the|a|this|that|these|those|my|your|our|his|her|same|other|another|next|wrong|right|correct|first|second|last|previous|any|some|different|ye|yeh|wo|woh|dusra|dusri|"
                        r"agla|agli|pehla|pehli|mera|meri|यह|ये|वो|दूसरा|दूसरी|अगला|अगली|मेरा|मेरी|andha|indha|adutha|vera|en|அந்த|இந்த|அடுத்த|வேற|என்")


_UNIT_WORD = re.compile(r"flat|house|plot|door|shop|room|makan|ghar|no|number|फ्लैट|मकान|घर|प्लॉट|नंबर|வீடு|நம்பர்|எண்")


def _names(part: str) -> list[str]:
    """Every run of words in this part that is a name, longest first: "14 MG Road" gives "mg road" and "mg"."""
    tokens = [token for token in Words(part).text.split() if token != "|"]
    kinds = re.compile("|".join(_KIND.values()))
    runs = [tokens[start:end] for start in range(len(tokens)) for end in range(start + 1, len(tokens) + 1)]
    runs = [run for run in runs if not all(_UNIT_WORD.fullmatch(token) for token in run) and not any(re.search(r"\d", token) for token in run) and any(len(token) > 1 and not kinds.fullmatch(token) for token in run)]
    return [" ".join(run) for run in sorted(runs, key=len, reverse=True)]


def _without_number(part: str) -> str:
    return re.sub(r"^(?:(?:flat|house|door|plot|h|no|number)\.? ?)*\d\S*,? +", "", part, flags=re.IGNORECASE)


def _right_name(words: Words, match: re.Match, wrong: str) -> str:
    """The one other name in the message, in the customer's spelling. Empty if there is none, or more than one."""
    tokens = words.text.split()
    first = len(words.text[:match.start()].split())
    denied = set(range(first, first + len(match.group().split())))
    talk = words.places(_TALK)
    found = []
    clause: list[int] = []
    for place, token in [*enumerate(tokens), (len(tokens), "|")]:
        if token == "|" or place in denied:
            while clause and clause[0] in talk:
                clause.pop(0)
            while clause and clause[-1] in talk:
                clause.pop()
            if clause:
                found.append(clause)
            clause = []
        else:
            clause.append(place)
    if len(found) != 1 or len(found[0]) > 5 or set(found[0]) & talk or any(re.fullmatch(r"\d{6}|~", tokens[place]) for place in found[0]):
        return ""
    name = words.raw[words.spans[found[0][0]][0]:words.spans[found[0][-1]][1]].strip(" ,.-")
    said = [tokens[place] for place in found[0]]
    if plain(name) == wrong or len(re.findall(r"[^\W\d]", name)) < 3 or any(_NO_NAME.fullmatch(token) or SENTENCE.fullmatch(token) for token in said) or set(said) <= EVERYDAY and not _a_place(said):
        return ""
    return name


def _a_place(said: list[str]) -> bool:
    """"Temple Road" and "Market Street" are everyday words, and still a name. "The other road" is not."""
    return len(said) > 1 and bool(_ANY_KIND.fullmatch(said[-1])) and not any(WHICH_ONE.fullmatch(token) for token in said)


def _with(parts: list[str], landmark: str, number: int, wrong: str, right: str) -> Address:
    """The address with the right name in the place of the wrong one."""
    old = ([*parts, landmark])[number]
    tail = _ROAD.search(plain(wrong))
    if number == len(parts):
        right = _BY_IT.sub("", right)                      # "ATM nahi, Kali mandir ke paas"
        if _SIGHT.fullmatch(wrong) and _SIGHT.search(plain(right)):
            return Address(", ".join(parts), right)        # and not "SBI Kali mandir"
    if tail and not _ROAD.search(plain(right)) and not _NUMBERED.search(plain(right)):            # "not MG Road, Brigade" is still a road
        right = f"{right} {old.split()[-1]}"
    there, gone = Words(old), wrong.split() if wrong else []
    tokens = there.text.split()
    gone = [token for token in Words(wrong).text.split() if token != "|"]
    kept = [place for place, token in enumerate(tokens) if token != "|"]
    new = old
    for start in range(len(kept) - len(gone) + 1):
        places = kept[start:start + len(gone)]
        if gone and [tokens[place] for place in places] == gone:
            before, after = there.raw[:there.spans[places[0]][0]], there.raw[there.spans[places[-1]][1]:]
            if plain(after).strip() and plain(right).endswith(plain(after).strip()):     # "not MG, Brigade Road" for "MG Road"
                after = ""
            new = f"{before}{right}{after}".strip()
            break
    if number == len(parts):
        return Address(", ".join(parts), new)
    return Address(", ".join([*parts[:number], new, *parts[number + 1:]]), landmark)
