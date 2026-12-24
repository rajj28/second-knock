"""Finds the day and the time of day a customer wants, and the ones they rule out.

A message can hold several days ("busy tomorrow, come on Friday"), so every day or time found is a
"mention", and the words around it decide whether it is wanted, ruled out or about the past.
"""
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from app import clock
from app.agent.text import Words, phrases
from app.agent.types import SLOTS

DAYS = {
    0: phrases("""today, tdy, 2day, tonight, aj, आज, இன்று*, இன்னைக்*, இன்னிக்*, இன்றைக்*, innaik*, innik*, inniku*, indru*"""),
    1: phrases("""tomorrow*, tmrw*, tmrow, tomo, tmr, tmw, tomm, 2moro, 2mrw, 2morrow, next day, kal, kl, कल, நாளை, நாளைக்கு*, நாளைக்கே, நாளைய,
        nalai*, nalak*, nalek*, nalik*, nale, naley"""),
    2: phrases("""day after tomorrow*, day after tmrw*, day after tmr, /day after(?! (?:that|it) )/, dayafter*, day aftr*, overmorrow, parso*, parson, parsu, prso*, kal ke bad, kal ke agle din,
        परसों*, परसो*, कल के बाद, நாளைக்கு மறுநாள்*, நாளை மறுநாள்*, நாளைக்கு மறுநாள்*, நாளை மறுதினம்*, மறுநாள்*, நாளன்*, நாளானி*, நாளான்*, நாளைக்கழித்து*,
        nalai marunal*, nalaiku marunal*, nalaikku marunal*, nalai maru nal*, marunal*, maru nal*, nalanik*, nalannik*, nalaniku*"""),
    3: phrases("""narso*, tarso*, tarson, नरसों*, तरसों*"""),
    7: phrases("""next week*, agle hafte*, agle week*, अगले हफ्ते*, अगले सप्ताह*, அடுத்த வாரம்*, adutha varam*, coming week"""),
}
WEEKDAYS = [phrases(names) for names in (
    "monday*, mon, somwar*, somvar*, सोमवार*, मंडे*, திங்கள்*, திங்கக்*, திங்கட்*, மண்டே*, thingal*, thinga*",
    "tuesday*, tue, tues, mangalwar*, mangalvar*, mangal ko, मंगलवार*, मंगल को, ट्यूजडे*, செவ்வாய்*, sevvai*, sevvay*",
    "wednesday*, wed, weds, budhwar*, budhvar*, budh ko, budh, बुधवार*, बुध को, बुध, वेडनेसडे*, புதன்*, pudhan*, puthan*, budhan*",
    "thursday*, thu, thur, thurs, guruwar*, guruvar*, veervar*, virvar*, brihaspativar*, brihaspatiwar*, गुरुवार*, गुरूवार*, बृहस्पतिवार*, वीरवार*, थर्सडे*, வியாழன்*, வியாழக்*, /v[iy]+a(?:zh|z|l)a[^ ]*/",
    "friday*, fri, shukrawar*, shukravar*, shukarwar*, sukrawar*, jumma*, शुक्रवार*, फ्राइडे*, जुम्मे*, வெள்ளி*, ஃப்ரைடே*, velli*",
    "saturday*, sat, shaniwar*, shanivar*, sanivar*, शनिवार*, शनि को, सैटरडे*, சனி*, sani, /sani ?k[ie](?:zh|z|l)a[^ ]*/",
    "sunday*, itwar*, itvar*, raviwar*, ravivar*, रविवार*, इतवार*, संडे*, ஞாயிறு*, ஞாயிற்று*, சண்டே*, nayiru*, nyayiru*, gnayiru*",
)]
PLACE_AFTER = re.compile(r"(?= (?:peth|peeth|market|bazar|bazaar|road|nagar|colony|lane|पेठ|बाजार|मार्केट|रोड|नगर|சந்தை|நகர்))")
MONTHS = {name: number for number, names in enumerate(
    ("jan january जनवरी ஜனவரி", "feb february फरवरी பிப்ரவரி", "mar march मार्च மார்ச்", "apr april अप्रैल ஏப்ரல்", "may मई மே", "jun june जून ஜூன்",
     "jul july जुलाई ஜூலை", "aug august अगस्त ஆகஸ்ட்", "sep sept september सितंबर செப்டம்பர்", "oct october अक्टूबर அக்டோபர்",
     "nov november नवंबर நவம்பர்", "dec december दिसंबर டிசம்பர்"), start=1) for name in names.split()}
FESTIVALS = {(12, 24): phrases("christmas eve, xmas eve"), (12, 31): phrases("new year eve, new years eve"),
             (12, 25): phrases("christmas*, xmas*, x mas, क्रिसमस*, கிறிஸ்துமஸ்*, கிறிஸ்மஸ்*"), (1, 1): phrases("new year*, naya sal, naye sal*, नया साल, नए साल*, புத்தாண்டு*"),
             (1, 14): phrases("pongal*, பொங்கல்*, makar sankranti, sankranti"), (1, 26): phrases("republic day*, गणतंत्र दिवस*")}

SLOT_WORDS = {
    "morning": phrases("""morning*, mrng, mrg, mng, mornin, forenoon, before noon, first half, subah*, subha, suba, subeh, sube, savere*, सुबह*, सुभह*, सुबे, सवेरे*, காலை*, காலைல*, kalai*, kalaila*, kalaiyil*, kalela*"""),
    "afternoon": phrases("""afternoon*, afternon*, aftrnoon*, noon, after noon, midday, lunch*, second half, /d[ou]p[aeh]+r[^ ]*/, दोपहर*, दुपहर*, लंच*, மதிய*, பிற்பகல்*, மத்தியா*, மதியா*, /ma[dt]h?[iy]+a[nm][^ ]*/"""),
    "evening": phrases("""evening*, evng, evg, eve, evenin, eveng, tonight, night*, nite, nyt, late evening, after office*, after work*, after college*, sham, shamko, sham ko, office se .. bad, ऑफिस से .. बाद, ஆபீஸ் .. முடிஞ்ச*, ஆபிஸ் .. முடிஞ்ச*, office .. mudinj*, office .. mudinch*, work .. mudinj*, shyam ko, saam, rat, ratko, ratri, office ke bad*, office se ane*,
        शाम*, सायं*, रात*, ऑफिस के बाद*, மாலை*, மாலைல*, சாயங்கால*, சாயந்திர*, சாயந்தர*, சாயுங்கால*, இரவு*, ராத்திரி*, நைட்*, ஈவ்னிங்*, ஆபீஸ் முடிஞ்சு*, malai*, malaila*, /say[au]n[dgkt][^ ]*/, iravu*, rathiri*, rathri*, office mudinj*"""),
}
DAYTIME = re.compile(r"(?<= )(?<!\d )(?<!kuch )(?<!kitne )(?<!ek )(?<!do )(?<!teen )(?<!कुछ )(?<!कितने )(?<!एक )(?<!दो )(?<!तीन )(?:din (?:me|mein|ke time|ke samay|ko)|दिन (?:में|के समय|के टाइम|को)|day ?time|during the day|in the day|பகல்[^ ]*|பகலில்[^ ]*)(?= )")
NUMBERS = {word: number for number, words in enumerate((
    "zero shunya sifar शून्य ஜீரோ பூஜ்ஜியம் பூஜ்யம்", "one ek एक ஒன்று ஒன்னு ஒண்ணு onnu ondru", "two do दो இரண்டு ரெண்டு rendu irandu",
    "three teen tin तीन மூன்று மூணு munu moonu mundru", "four char चार நான்கு நாலு nalu nangu", "five panch paanch पांच ஐந்து அஞ்சு anju ainthu",
    "six chhe che chah cheh छह छः छे ஆறு aru aaru", "seven sat saat सात ஏழு elu ezhu", "eight ath aath आठ எட்டு ettu", "nine nau no9 नौ ஒன்பது ஒம்பது onbathu ombathu",
    "ten das दस பத்து pathu", "eleven gyarah gyara ग्यारह பதினொன்று பதினோரு பதினொன்னு pathinoru", "twelve barah bara बारह பன்னிரண்டு பன்னெண்டு pannendu")) for word in words.split()}

PAST = phrases("""was, were, came, had, did, didnt, couldnt, wasnt, missed, visited, yesterday, tha, thi, thay, aya, ayi, aye the, aye, hui, hua, gaya tha, gaye the, kiya, diya, nahi mila, mila nahi,
    था, थी, थे, आया, आई, आए, आये, हुई, हुआ, गया था, गए थे, किया, दिया, வந்தார்*, வந்தாங்க*, வந்தது*, வந்தீங்க*, வந்தான்*, இருந்தேன்*, இருந்தது*, போயிருந்தேன்*, வரல*, வரவில்லை*, வரலை*, vandhar*, vanthar*, vandhang*, vanthang*, irundhen*, irunthen*, poirunthen*, varala*, varale*""")
SEND = phrases("""send*, come*, deliver*, bring*, drop*, reattempt*, retry*, try*, give*, book*, schedule*, reschedule*, please, works, work, better, best, good, fine, ok, okay, great, perfect, possible, convenient, suits*, available, free, ஃப்ரீ*, ப்ரீ*, ஃபிரீ*, at home, be home, be there, am home, am there, is ok, prefer*, only, confirm*, yes, sure,
    ao, ana, a jao, a jana, a jaiye*, a jaiyega, aiye*, aiyega, ajao, ajana, ajaiye*, ayega, ayenge, bhej*, bhjo, bej*, le ao, le ana, lao, lana, la do, dena, de do, de dena, dijiye*, dijiyega, chahiye*, chaiye*, rakh*, theek*, thik*, sahi, chalega*, kar do, kar dena, karo, kardo, krdo, milunga*, milungi*, rahunga*, rahungi*, rahenge*, hoga, hu, hoon, hun, ghar pe hu*, ghar par hu*, ghar pe hoon, ghar par hoon, le lunga, le lungi, le lenge, haan, han, ho sakta*, sakte*, mil jayega, pakka,
    भेज*, आओ, आना, आइए*, आइये*, आ जाओ, आ जाइए*, आ जाना, आएं, आएगा, लाओ, लाना, लाइए*, ले आओ, ला दो, दे दो, देना, दीजिए*, चाहिए*, रख*, ठीक*, सही, चलेगा*, कर दो, कीजिए*, कर देना, करना, करो, मिलूंगा*, मिलूंगी*, रहूंगा*, रहूंगी*, रहेंगे*, हूं, हां, ले लूंगा*, ले लूंगी*, सकते*, होगा,
    வா, வாங்க*, வாருங்*, வரவும்*, வரலாம்*, வர*, வந்து*, அனுப்பு*, அனுப்பி*, கொண்டு*, எடுத்து*, கொடு*, குடு*, தாருங்*, இருப்பேன்*, இருப்போம்*, இருக்கேன்*, சரி*, ஓகே*, பண்ணு*, பண்ணி*, செய்*, முடியும்*, வேண்டும்*, வேணும்*, பரவாயில்ல*, நல்ல*, டெலிவரி*, டெலிவர்*,
    va, vanga*, varunga*, varavum*, varalam*, vandhu*, vanthu*, anup*, kondu*, eduthu*, kudu*, kodu*, iruppen*, irupen*, irukken*, iruken*, sari*, seri*, pannu*, panidu*, pannidu*, mudiyum*, venum*, vendum*, nalla*, paravalla*""")
RULED_OUT = phrases("""cancel*, रद्द*, कैंसिल*, ரத்து*, கேன்சல்*, doesnt, dont, isnt, not possible, not good, not convenient, not fine, not ok, not okay, not suit*, doesnt work, does not work, wont work, will not work, dont come, do not come, dont send, do not send, dont deliver, do not deliver, dont bring, do not bring, dont want*, do not want*, not, cant*, cannot*, can not*, wont*, will not*, no, never, avoid, except, excluding, other than, instead of, rather than, apart from, skip, difficult*, mushkil*,
    nahi*, nahin*, nhi*, nai, mat, mt, na ana, chhod*, chod*, ke alawa, ke siva, ke bajay*, ki jagah*, नहीं*, नही*, मत, न, छोड़*, के अलावा, के सिवा*, के बजाय*, की जगह*, मुश्किल*,
    வேண்டாம்*, வேணாம்*, முடியாது*, முடியல*, இல்லை, இல்ல, இல்லாம*, கூடாது*, வராதீ*, அனுப்பாதீ*, தவிர*, பதில்*, பதிலா*, கஷ்டம்*, vendam*, venam*, mudiyath*, mudiyadh*, illa, illai, ila, varath*, varadh*, thavira*, bathil*, badhil*, kashtam*""")
AWAY = phrases("""busy*, out of station, out of town, out of city, outstation*, travelling*, traveling*, not home, not at home, not be home, not be at home, not be there, not be available, not available, not there, nobody home, nobody at home, nobody will*, no one will*, no one home, no one at home, out, away, outside, on leave, in office, at office, at work,
    bahar*, busy hu, nahi hu*, nahi hoon*, nahi hun*, nahi rahunga*, nahi rahungi*, nahi rahenge*, nahi milunga*, nahi milungi*, nahi honga*, nahi hoga*, nahi ho paunga*, nahi le paunga*, koi nahi hai*, koi nahi hoga*, koi nahi rahega*, koi nahi milega*, shehar se bahar*, gaon ja*, ja raha*, ja rahi*, office mein*, office me*,
    बाहर*, व्यस्त*, बिजी*, नहीं हूं*, नहीं रहूंगा*, नहीं रहूंगी*, नहीं मिलूंगा*, नहीं मिलूंगी*, नहीं होऊंगा*, नहीं रहेंगे*, कोई नहीं है*, कोई नहीं होगा*, कोई नहीं रहेगा*, कोई नहीं मिलेगा*, जा रहा*, जा रही*,
    வெளியூர்*, வெளிய*, பிஸி*, இருக்க மாட்டேன்*, இருக்கமாட்டேன்*, இருக்க மாட்டோம்*, இருக்க மாட்டாங்க*, வீட்டில் இல்லை*, வீட்ல இல்ல*, யாரும் இல்ல*, யாரும் இருக்க*, யாரும் வீட்ல*, ஊர்ல இல்ல*, ஊரில் இல்லை*, ஊருக்கு*, வேலை இருக்கு*,
    veliyur*, veliya*, bussy*, irukka mat*, iruka mat*, veetla illa*, yarum illa*, yarum irukka*, yarum iruka*, oorla illa*, ooruku*, oorukku*, velai iruk*""")
# These hold a "no" word but mean yes.
FINE = phrases("""dont forget*, பண்ண வரல*, பண்ண வரலை*, panna varala*, dont mind, no problem*, no issue*, why not, mat bhul*, koi dikkat nahi*, koi problem nahi*, koi baat nahi*, koi issue nahi*, मत भूल*, कोई दिक्कत नहीं*, कोई बात नहीं*, कोई परेशानी नहीं*""")
# Somebody else can take the parcel, so "I am away" no longer rules the day out.
RECEIVER = re.compile(r"(?<= )(?:wife|husband|mother|mom|father|dad|brother|sister|son|daughter|roommate|neighbou?r|maid|family|someone|somebody|security|guard|watchman|reception|padosi|"
                      r"mummy|papa|patni|pati|biwi|bhai|behen|maa|ma|gharwale|पत्नी|पति|मम्मी|पापा|मां|भाई|बहन|पड़ोसी|गार्ड|सिक्योरिटी|घरवाले|அம்மா|அப்பா|மனைவி|கணவர்|தம்பி|அண்ணன்|அக்கா|செக்யூரிட்டி|amma|appa|manaivi|thambi)"
                      r"(?: [^ |]+){0,3}? (?:will|can|is|le|lega|legi|lenge|rahe[^ ]*|hoga|hogi|honge|hai|hain|lelega|lelegi|collect|receive|take|ले|लेगा|लेगी|लेंगे|रहेगा|रहेगी|रहेंगे|होगा|होगी|होंगे|है|हैं|இருப்ப[^ ]*|இருக்க[^ ]*|வாங்கி[^ ]*|irupp?[^ ]*|irukk?[^ ]*|vangi[^ ]*)(?= )")
OR = re.compile(r"(?<= )(?:or|ya|या|அல்லது|இல்லனா|இல்லன்னா|illana|allathu)(?= )")
NEW_CLAUSE = phrases("but, lekin, magar, because, cuz, coz, kyunki, kyuki, isliye, so, लेकिन, मगर, क्योंकि, इसलिए, ஆனா, ஆனால், ஏன்னா, ஏனென்றால், அதனால, அதனால்")
UNTIL = phrases("until, till, til, upto, up to, by, tak, तक, வரை*, varai*, varaik*, varaikum*")
# "Salary comes on Wednesday, after that" at the end of the message. Not "Wednesday, after that no more messages".
AFTER_THAT = re.compile(r" (?:only )?(?:after (?:that|it|this)|uske (?:bad|baad)|us ke bad|उसके बाद|அதுக்கு அப்புறம்|அதுக்கு பிறகு|அதன் பிறகு|adhuku apram|athuku apram)"
                        r"(?: (?:only|hi|ही|please|pls|deliver|send|come|bhejna|bhejo|bhej do|ana|aana|a jana|lana|भेजना|भेज दो|आना|लाना|தான்|வாங்க|அனுப்புங்க|vanga|anupunga))*(?: \|)* $")
AFTER = phrases("after, post, ke bad*, k bad*, bad mein, के बाद*, அப்புறம்*, பிறகு*, கழித்து*, மேல*, apram*, appuram*, piragu*, aprom*, mela*, mudinj*, முடிஞ்சு*")
BEFORE = phrases("before, ke pehle, se pehle*, se pahle*, pehle, से पहले*, के पहले*, முன்*, முன்னாடி*, முன்னால*, munnadi*, munnad*, munna*, kulla*, உள்ள*, குள்ள*")
IN_DAYS = re.compile(r"(?<= )(?:in |after )?(\d|[^ \d]+) (?:days?|din|dino|दिन|दिनों|நாள்[^ ]*|நாட்[^ ]*|nal|nall?ai|naal[^ ]*|nal[^ ]*)(?: (?:later|after|ke bad|bad|में|के बाद|बाद|கழித்து|கழிச்சு|அப்புறம்|பிறகு|la|kalichu|kazhichu|kalithu|kazhithu|apram|appuram))?(?= )")
IN_DAYS_CUE = re.compile(r" (?:in|after|later|bad|बाद|में|கழித்து|கழிச்சு|அப்புறம்|பிறகு|kalichu|kazhichu|kalithu|kazhithu|apram|appuram) ")

_MONTH = "|".join(sorted(MONTHS, key=len, reverse=True))
_HOUR = "|".join(sorted((w for w, n in NUMBERS.items() if 1 <= n <= 12), key=len, reverse=True))
DATES = [
    re.compile(rf"(?<= )(\d{{1,2}})(?: ?(?:st|nd|rd|th))?(?: of)? ({_MONTH})(?: \d{{4}})?(?= )"),                       # 24 dec, 24th of december
    re.compile(rf"(?<= )(?P<month>{_MONTH}) (?P<day>\d{{1,2}})(?: ?(?:st|nd|rd|th))?(?= )"),                            # dec 24
    re.compile(r"(?<= )(\d{1,2})[/.\-](\d{1,2})(?:[/.\-]\d{2,4})?(?= )"),                                                    # 24/12
    re.compile(r"(?<= )(\d{1,2}) ?(?:st|nd|rd|th)(?= )(?! (?:floor|flor|flr|cross|street|main|block|phase|stage|lane|avenue|road|sector|standard|class|mile|wing|a|b|c)\b)"),  # 24th
    re.compile(r"(?<= )(\d{1,2}) (?:tarikh|tareekh|tarik|taarikh|date|ko|तारीख|को|ஆம் தேதி|ம் தேதி|தேதி[^ ]*|ந் தேதி|theethi|thethi|thedhi|am thethi)(?= )"),        # 24 tarikh
    re.compile(r"(?<= )(\d{1,2})-?(?:ஆம்|ம்|ந்) (?:தேதி[^ ]*)(?= )"),
]
CLOCK = re.compile(
    rf"(?<= )(?P<pre>at |by |around |about |after |before |between |from |post |till |until )?(?P<h>\d{{1,2}}|{_HOUR})(?:[:.](?P<m>\d\d))?(?:(?: ?- ?| to | se | and | से | முதல் | mudhal )(?:\d{{1,2}}|{_HOUR})(?:[:.]\d\d)?)?"
    r"(?P<unit> ?(?:am|pm|o ?clock|oclock|bje|baje|baj|bajay|बजे|बज|மணி[^ ]*|mani|manikk?u?|manik[^ ]*|hrs))?(?= )")
# "not tomorrow", "instead of Friday": in English the "no" stands right before the day it rules out.
NOT_NEXT = re.compile(r"(?<= )(?:not|except|excluding|instead of|rather than|other than|apart from|avoid|skip|better than)(?: (?:on|in|the|by|at|for|this))*(?= $)")
# In Hindi and Tamil it belongs to what was said before: "kal nahi, parso".
SAYS_NO = re.compile(r"(?:(?<= )(?:nahi|nahin|nhi|nai|नहीं|नही|illa|illai|ila|vendam|venam|இல்லை|இல்ல|வேண்டாம்|வேணாம்) )+$|^ no $")
BETWEEN = re.compile(r"^ (?:(?:in|the|at|by|around|during|only|ko|ke|ki|me|mein|hi|को|के|की|में|ही|la|அன்று|andru) )*$")


@dataclass
class Mention:
    """One day, one time of day, or both together ("kal shaam")."""
    start: int
    end: int
    day: date | None = None
    slot: str = ""
    verdict: str = "wanted"      # wanted | ruled_out | ignored


@dataclass
class When:
    day: date | None = None
    slot: str = ""
    not_days: set = field(default_factory=set)
    not_slots: set = field(default_factory=set)
    places: set = field(default_factory=set)      # which words of the message name a day or a time


def read_when(words: Words) -> When:
    text = NEW_CLAUSE.sub(lambda m: " ".join("|" for _ in m.group().split()), words.text)
    mentions = _join(_find(text), text)
    for index, mention in enumerate(mentions):
        before = text[mentions[index - 1].end if index else 0:mention.start]
        after = text[mention.end:mentions[index + 1].start if index + 1 < len(mentions) else len(text)]
        if index + 1 < len(mentions):
            after = NOT_NEXT.sub("", after)
        _judge(mention, before.rsplit("|", 1)[-1], after)
    result = When()
    for mention in mentions:
        first = text.count(" ", 0, mention.start) - 1
        result.places.update(range(first, first + len(text[mention.start:mention.end].split())))
    for mention in mentions:                          # "din me" means before the evening
        if mention.slot == "daytime":
            if mention.verdict != "ignored":
                result.not_slots |= {"evening"} if mention.verdict == "wanted" else set(SLOTS[:2])
            mention.slot, mention.verdict = "", "wanted" if mention.day and mention.verdict != "ignored" else "ignored"
    wanted = [m for m in mentions if m.verdict == "wanted"]
    days, slots = [m for m in wanted if m.day], [m for m in wanted if m.slot]
    result.day = _choose(days, text).day if days else None
    result.slot = _choose(slots, text).slot if slots else ""
    for mention in mentions:
        if mention.verdict != "ruled_out":
            continue
        if mention.day and not mention.slot:
            result.not_days.add(mention.day)
        elif mention.slot and (not mention.day or result.day in (None, mention.day)):
            result.day = result.day or mention.day    # "not tomorrow morning" still leaves the rest of tomorrow
            result.not_slots.add(mention.slot)
    if result.day and AFTER_THAT.search(text[mentions[-1].end:]):
        result.day = _next_open_day(result.day)
    result.not_days.discard(result.day)
    result.not_slots.discard(result.slot)
    return result


def _choose(options: list, text: str):
    """The last one said is what they settled on, except in "tomorrow or Friday", where any will do."""
    either = len(options) > 1 and OR.search(text[options[0].end:options[-1].start])
    return options[0] if either else options[-1]


def _judge(mention: Mention, before: str, after: str) -> None:
    """Decides what the words around a day say about it. "before" ends at the last clause break."""
    same_clause, _, next_clause = after.partition("|")
    if mention.day and re.search(r" not (?:until|till|before) $", before):
        return
    until = UNTIL.match(after, 1) or re.search(r" (?:until|till|til|upto|up to) $", before)
    if mention.day and until and (AWAY.search(before) or AWAY.search(same_clause)):   # "busy until Friday"
        mention.day, mention.slot = _next_open_day(mention.day), ""
        return
    if mention.day and not mention.slot and (AFTER.match(after, 1) or before.endswith(" after ")):
        mention.day = _next_open_day(mention.day)
        return
    if mention.slot in SLOTS and not mention.day and (before.endswith(" before ") or BEFORE.match(after, 1)):
        mention.slot = SLOTS[max(SLOTS.index(mention.slot) - 1, 0)]
        return
    receiver = RECEIVER.search(same_clause)
    if receiver and not RULED_OUT.search(f" {receiver.group()} "):
        return
    if NOT_NEXT.search(before):
        mention.verdict = "ignored" if before.endswith(" than ") and "rather" not in before and "other" not in before else "ruled_out"
        return
    before = SAYS_NO.sub("", before) or " "
    past, send = PAST.search(same_clause), SEND.search(same_clause)
    if past and (not send or past.start() < send.start()):
        mention.verdict = "ignored"      # "kal aaye the" is yesterday
        return
    said = _signals(same_clause)[:2]     # Hindi and Tamil put "no" after the verb ("bhejna mat")
    if not said:
        gone = [match.start() for match in PAST.finditer(before)]
        said = _signals(before)[-2:]
        if gone and not any(position > gone[-1] for position, _ in said):
            mention.verdict = "ignored"  # "nobody came kal"
            return
    if not said:
        said = _signals(f" {next_clause.partition('|')[0].strip()} ")[:1]
    if any(answer == "no" for _, answer in said):
        mention.verdict = "ruled_out"


def _signals(text: str) -> list:
    """(position, "yes" or "no") for each telling word, in order."""
    found = []
    for pattern, answer in ((FINE, "yes"), (AWAY, "no"), (RULED_OUT, "no"), (SEND, "yes")):
        found += [(match.start(), answer) for match in pattern.finditer(text)]
        text = pattern.sub(lambda m: "~" * len(m.group()), text)
    return sorted(found)


# --- Finding the mentions -------------------------------------------------------------------------------------

def _find(text: str) -> list[Mention]:
    found = []

    def add(match, day=None, slot=""):
        nonlocal text
        found.append(Mention(match.start(), match.end(), day, slot))
        text = text[:match.start()] + re.sub(r"[^ ]", "~", match.group()) + text[match.end():]

    today = clock.today()
    for match in IN_DAYS.finditer(text):
        word = match.group(1)
        count = int(word) if word.isdigit() else NUMBERS.get(word)
        if count and IN_DAYS_CUE.search(f" {match.group()} "):
            add(match, today + timedelta(days=count))
    for pattern in DATES:
        for match in pattern.finditer(text):
            day = _calendar_date(match)
            if day:
                add(match, day)
    for (month, number), pattern in FESTIVALS.items():
        for match in pattern.finditer(text):
            add(match, _nearest(number, month))
    for days in (3, 2, 7, 1, 0):                     # "kal ke baad" before "kal"
        for match in DAYS[days].finditer(text):
            add(match, today + timedelta(days=days), "evening" if match.group() == "tonight" else "")
    for weekday, pattern in enumerate(WEEKDAYS):
        for match in pattern.finditer(text):
            if not PLACE_AFTER.match(text, match.end()):
                add(match, today + timedelta(days=(weekday - today.weekday() - 1) % 7 + 1))
    for slot, pattern in (*SLOT_WORDS.items(), ("daytime", DAYTIME)):
        for match in pattern.finditer(text):
            add(match, None, slot)
    for match in CLOCK.finditer(text):
        slot = _slot_of_hour(match, text)
        if slot:
            add(match, None, slot)
    return sorted(found, key=lambda m: m.start)


def _join(mentions: list, text: str) -> list:
    """Puts "kal" and "shaam" of "kal shaam" together. In "subah 7 baje" the word wins over the clock."""
    joined = []
    for mention in mentions:
        last = joined[-1] if joined else None
        if last and BETWEEN.match(text[last.end:mention.start]) and not (last.day and mention.day) and (mention.day or mention.slot):
            last.end, last.day, last.slot = mention.end, last.day or mention.day, last.slot or mention.slot
        else:
            joined.append(mention)
    return joined


def _calendar_date(match) -> date | None:
    groups = match.groupdict() or dict(zip(("day", "month"), match.groups()))
    number, month = int(groups["day"]), groups.get("month")
    if month and month.isdigit():                    # 24/12, but 14/2 may be a house number
        day = _nearest(number, int(month)) if 1 <= int(month) <= 12 else None
        return day if day and abs((day - clock.today()).days) <= 10 else None
    return _nearest(number, MONTHS.get(month) if month else None)


def _nearest(number: int, month: int | None) -> date | None:
    """The next date with this number. A named date a few days ago stays in the past, so we can say so."""
    today = clock.today()
    for offset in range(-3, 340 if month else 28):
        day = today + timedelta(days=offset)
        if day.day == number and month in (None, day.month) and (offset >= 0 or month):
            return day
    return None


def _slot_of_hour(match, text: str) -> str:
    unit, before = (match["unit"] or "").strip(), (match["pre"] or "").strip()
    is_number, rest = match["h"].isdigit(), match.end() + 1
    if not unit and not (is_number and (before or ":" in match.group())):
        return ""
    if not unit and re.match(r"[^ |~]", text[rest:]) and before in ("at", "from", "by"):
        return ""                                    # "at 14 Gandhi Road" is an address
    hour = int(match["h"]) if is_number else NUMBERS[match["h"]]
    if hour > 23:
        return ""
    if unit == "pm" and hour < 12:
        hour += 12
    elif unit != "am" and 1 <= hour <= 8:            # couriers come between 9 and 9, so "7 baje" is the evening
        hour += 12
    if before in ("after", "post") or AFTER.match(text, rest):
        hour += 1
    elif before in ("before", "by", "till", "until") or BEFORE.match(text, rest) or UNTIL.match(text, rest):
        hour -= 2
    return SLOTS[0] if hour < 12 else SLOTS[1] if hour < 16 else SLOTS[2]


def _next_open_day(day: date) -> date:
    day += timedelta(days=1)
    return day + timedelta(days=1) if day.weekday() == 6 else day
