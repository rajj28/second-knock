"""What an unfamiliar question is about. reader.py asks here only when no phrase list knew the message.

A topic is known by two or three ideas that stand in the same message ("rider" and "number"), in any order and any of our
languages. An idea is a list of word beginnings. A guess only picks an answer from texts.py; it never changes a delivery."""

from __future__ import annotations

import re
from dataclasses import replace

from app.agent.text import Words, plain
from app.agent.types import Reading


def _idea(starts: str) -> re.Pattern:
    """Word beginnings, separated by spaces. "=" in front: this whole word only. "+" joins two words."""
    parts = []
    for item in starts.split():
        word = " ".join(plain(w) for w in item.lstrip("=").split("+"))
        parts.append(re.escape(word) + ("(?= )" if item.startswith("=") else "[^ ]*"))
    return re.compile(f"(?<= )(?:{'|'.join(parts)})(?= )")


ASKING = _idea("""sollunga solunga =illaye =unda உண்டா இல்லையே what wat whats which who whos whose how when wen where wheres why any anyone right
kya kaun kon konsa kaunsa kaunse kis kisne kisko kab kaise kese kitn kidhar kahan =kaha kyu kyo kaunsi sakt skt milega milegi chalega =ya =na btao batao batana bataiye
क्या कौन किस कब कैसे कितन कहां किधर क्यों सकत मिलेगा मिलेगी चलेगा =या =ना =न बताओ बताइए बता+दो
enna ena epdi eppadi eppo =epo enga evlo evalavu yaar yaru ethana mudiyuma =illaya kidaikum
என்ன எப்படி எப்போ எப்ப எங்க எங்கே எவ்வளவு எவ்ளோ யார் எத்தனை முடியுமா இல்லையா சொல்லுங்க""")
# "will tell you later" asks nothing, "will you call me" does: these count only where a clause starts.
_ASKS_FIRST = re.compile(r"(?:^ |[|] )(?:(?:ok|okay|so|and|but|then|also|hi|hello|hey|pls|please|sir|bro|bhai|bhaiya|anna) )*(?:can|cn|could|will|would|shall|may|is|are|am|did|does|do|has|have|u|r|you|if|suppose)(?= )|(?<= )(?:will|can|would|could|do|did|are|have) (?:u|you|ya|he|they|i|we)(?= )|(?<= )(?:to nahi|toh nahi|तो नहीं)(?= )|(?<= )(?:do|de do|dena|dijiye|dedo|दो|दीजिए|दे दो|tharuveengala|kudunga|குடுங்க|கொடுங்க)(?= (?:[|]|$))|(?<= )(?:tell|send|give|share) me(?= )")
_TAMIL_ASKING = re.compile(r"(?<= )(?:[^ |]{2,}(?:uma|lama|ngala|dcha|ducha|ucha|iya|kuma|ruma|vara|dhana|thana)|[^ |]*(?:ுமா|லாமா|களா|ச்சா|டியா|வாரா|தானா|லையா|குதா))(?= )")

RIDER = _idea("anna+number அண்ணா+நம்பர் lane+wale लाने+वाले fellow courier+guy ladke delivery+anna delivery+pandra டெலிவரி+பண்ற kondu+varavar kondu+varrav கொண்டு+வர்ற rider raider delivery+guy delivery+boy delivery+man delivery+wala delivery+wale delivery+person delivery+anna delivery+partner delivery+agent courier+boy courier+wala courier+wale driver ladka banda bande राइडर डिलीवरी+बॉय डिलीवरी+वाला डिलीवरी+वाले लड़का ड्राइवर ரைடர் டெலிவரி+பாய் டெலிவரி+பையன் டெலிவரி+அண்ணா paiyan பையன்")
COMES = _idea("aa+rahe आ+रहे varavar varravar வர்றவர் aayega ayega aayenge =aa+raha =a+raha lekar laega layega coming =comes bringing brings bring आएगा आएंगे =आ+रहा लेकर लाएगा varuvar varuvaar varar varanga வருவார் வர்றார் கொண்டு")
NUMBER = _idea("number =no =num nambar contact mobile phone+no नंबर नम्बर मोबाइल कॉन्टैक्ट நம்பர் எண் போன்")
NAME = _idea("=name =naam =nam नाम =per =peru பேர் பெயர்")
WHO_IS = _idea("who kaun kon kaunsa कौन yaar yaru யார்")
TALK = _idea("talk speak baat bat reach contact बात pesa pesalam பேச")
DIRECT = _idea("direct seedha sidha सीधा neradi நேரடி நேரா")
CALLS = _idea("ghanti ghnti ek+ring oru+ring bata+de bata+dena बता+दे बता+देंगे घंटी =கால் thagaval தகவல் call calls ring rings phone phones fone inform notify intimat heads message+me msg+me text+me batake bata+ke batakar bataye bataya कॉल फोन बताकर बता+कर बताए बताये सूचना கால் ஃபோன் போன் =call+pannuv sollitu சொல்லிட்டு")
BEFORE = _idea("nearby near paas+aa nikalne nikalte निकलने निकलते पास+आ kilamb கிளம்ப pakkathula பக்கத்துல vandha+udane =not before first pehle pahle phle beforehand advance heads bina without पहले बिना munnadi munadi munnala முன்னாடி முன்னால் முன்ன")
SHE_COMES = _idea("aa+jao nearby nikalne nikalte निकलने vandha vandhu வந்த கிளம்ப kilamb aane ane pahunch pohoch come comes coming =reach reaches reaching arriv deliver visit aa+jay aa+jaay आने पहुंच आ+जा vara varu வர டெலிவர்")
ANY_CALL = _idea("get milega milegi aayega ayega will do does मिलेगा आएगा varuma வருமா")

SEE = _idea("opening जांचने kholna kholne खोलना खोलने dekhna open check inspect see look view test try khol dekh jaanch janch chek parakh unbox खोल देख जांच जाँच चेक परख ट्राई திற பிரி பாக்க பார்க்க பாத்து பார்த்து செக் pirich pirith paaka paakka paarka parka pakka pakalam open+pann check+pann")
FIRST = _idea("front saamne samne सामने allowed इजाज़त इजाजत ijazat permission before first pehle pahle phle prior पहले munnadi munadi munnala முன்னாடி முன்னால்")
GOODS = _idea("front saamne samne सामने money giving item product parcel box package maal saman samaan cheez andar thing order pay paying payment paise paisa आइटम प्रोडक्ट पार्सल बॉक्स माल सामान चीज अंदर पैसे பொருள் பார்சல் பாக்ஸ் காசு பணம் kasu panam porul")

CARD = _idea("card swipe upi gpay google+pay phonepe paytm qr scan pos कार्ड यूपीआई स्वाइप क्यूआर கார்ட் யூபிஐ ஜிபே")
AT_DOOR = _idea("door rider delivery possible accept chalega chlega hai option allowed milega ho+jay दरवाजे चलेगा होगा मिलेगा முடியுமா mudiyuma irukk pannal இருக்க பண்ண")
CHARGE = _idea("total शुल्क thaniya+kasu thaniya+panam தனியா+காசு தனியா+பணம் charge charges fee fees extra alag additional चार्ज शुल्क अलग एक्स्ट्रा சார்ஜ் கட்டணம் எக்ஸ்ட்ரா")
FOR_IT = _idea("keep+ready cash+to दुबारा கேப்பீ varradhu vara வர marupadi delivery deliver again second dobara dubara phir fir visit lagega lagenge lag lena dena pay any redelivery दोबारा फिर लगेगा देना डिलीवरी டெலிவரி திரும்ப மறுபடி கொடுக்க irukk இருக்க thirumba")

HUB = _idea("myself खुद+आकर khud+aakar office hub centre center kendra warehouse branch godown depot store केंद्र केन्द्र ऑफिस सेंटर ब्रांच गोदाम दफ्तर आफिस ஆபீஸ் ஆஃபீஸ் ஹப் சென்டர்")
FETCH = _idea("myself take+it n+take fetch vaangikuren vaangikkuren vaangikiren neraa+vandhu nerla collect pick pickup take get come =le lelu lene =lu utha aake aakar khud ले उठा खुद आके आकर लेने vaang vang edu vandh வாங் எடு வந்து")

PARCEL = _idea("parcel order package it courier shipment item saman पार्सल ऑर्डर सामान कूरियर பார்சல் ஆர்டர்")
PLACE = _idea("kis+shahar+tak kis+jagah tak+pahuch tak+pohoch nikla nikal निकला entha+oorla endha+oorla எந்த+ஊர்ல current+location live+location entha+area endha+area எந்த+ஏரியா nikkuthu nikuthu where which+area even+reached reached+my which+city which+hub which+state my+city my+area stuck reached location status kahan kahaan kaha kidhar kaunse+hub kis+shahar kis+sheher kis+city kaunsi+city pahunch pahucha pohoch कहां किधर किस+शहर किस+जगह पहुंच स्टेटस enga engge எங்க எங்கே entha+oor எந்த+ஊர்")
IS_NOW = _idea("pahucha pahuncha pohcha पहुंचा tak =got ki+nahi =ya+nahi மாட்டி location நிக்கு மாட்டி nikk nikku mati matti sollunga =is =has now right+now =hai pada stuck reached abhi ab =h अभी है अब गया irukk ippo இருக்க இப்போ வந்த")

MISSED = _idea("that+time+also im+out i+am+out phir+se+miss thadava thadavai தடவை baar bar बार chhut chut छूट nahi+mila nahi+mile नहीं+मिला नहीं+मिले not+home not+there miss =mis again phir fir dobara dubara attempt attempts try tries times innoru maruppadi marupadi thirumba मिस फिर दोबारा दुबारा प्रयास மிஸ் மறுபடி திரும்ப இன்னொரு")
THEN = _idea("agar cancel =to =तो yethana எத்தன karoge करोगे what if then suppose happen happens will return returned toh hoga honge wapas bhej how+many kitn तो होगा अगर वापस कितन enna aana ana aayidum ayidum ethana என்ன ஆனா ஆகும் ஆயிடும் எத்தனை")
ANSWER = _idea("उत्तर uttar silent stay+quiet chup chupchap चुप type+pann likha likhu likhun लिखूं kandukk கண்டுக்க reply respond response answer jawab jawaab ignore message msg see+this seen dekh read जवाब रिप्लाई मैसेज देख உத்தரவு பதில் மெசேஜ் ரிப்ளை badhil bathil padhil")
NOT = _idea("forget bhul bhool மறந்து marandh compulsory necessary zaruri jaruri ज़रूरी जरूरी mandatory silent quiet chup चुप =न pannama பண்ணாம pannaama kandukkama கண்டுக்கல கண்டுக்காம not dont cant cannot didnt wont never ignore ignored miss late nahi =na =nai busy नहीं न+दूं ना+दूं भूल illa illana mat sollala pannala anuppala இல்ல சொல்லல சொல்லலை சொல்லலைன்னா பண்ணல அனுப்பல")
IF = _idea("compulsory necessary zaruri jaruri ज़रूरी जरूरी mandatory is+it rahu =vitta vittaa =விட்டா stay =kya =क्या then+what kandukkala கண்டுக்கலனா if suppose supposing what+happens then agar agr =to toh kya+hoga अगर तो क्या+होगा illana sollalana pannalana சொல்லலைன்னா சொல்லலனா பண்ணலைன்னா பண்ணலனா இல்லன்னா enna+agum")

FAKE = _idea("cheating cheat cheater dhoka loot लूट fake fraud froad frod dhokhadhadi bharosa chakkar धोखाधड़ी भरोसा fraudulent scam scammer genuine legit legitimate real =asli nakli farzi sachi sach original spam phishing thug dhokha फर्जी फ्रॉड असली नकली धोखा सच स्कैम போலி மோசடி உண்மை நிஜ ஏமாத் =unmai =poli mosadi emath")
MINE = _idea("my mera meri mere मेरा मेरी मेरे =en =ennoda என் என்னோட")
GOT = _idea("kaise+aayi kaise+aaya messaging how+come shared diya+hi got get getting gave given give diya kisne mila =aaya =aya pahunch find found from kahan leak shared share दिया किसने मिला आया पहुंच कहां से kedach kidaich kudutha kuduthanga கிடைச்ச கிடைத்த கொடுத்த")
MY_CONTACT = _idea("whatsapp watsapp व्हाट्सएप வாட்ஸ்அப் number contact mobile details detail info data jankari नंबर नम्बर मोबाइल जानकारी डिटेल நம்பர் எண் விவரம் தகவல்")

ADDRESS = _idea("ठिकाना ठिकाने thikana flat+pe veetuka veettuka house+details address adress addres addr =pata =pate pata+hai ghar+wala ghar+wale house location एड्रेस पता पते அட்ரஸ் முகவரி விலாசம்")
WHICH = _idea("purane purana pazhaya palaya पुराने पुराना பழைய which what where+to old+or old+house my+old new+house or+new or+old kis kaunsa kaunse konsa kya =ya किस कौन क्या =या endha entha enna எந்த என்ன")
SENDING = _idea("=ja+raha =ja+rahi जा+रहा pogutha pogudhu போகுத going coming deliver have sending send going saved written there registered given bhej likha dala hai de+rakha aa+raha wala wale bhejoge bhejenge भेज लिखा है दिया irukk potru anupp இருக்க போட்ட அனுப்ப")

OFFER = _idea("discount offer coupon cashback concession promo some+off kuch+kam reduce kam+karo+na thoda+kam kuch+off any+off percent+off off+milega give+off less+price cheaper chhoot choot riyayat डिस्काउंट छूट ऑफर कूपन रियायत டிஸ்கவுண்ட் ஆஃபர் தள்ளுபடி thallupadi")
SWAP = _idea("exchange swap replace replacement swapping एक्सचेंज बदली रिप्लेस எக்ஸ்சேஞ்ச் ரீப்ளேஸ்")
FITS = _idea("blue black red white green pink =xl =xxl =l =m large medium small naap नाप नीला काला लाल fit size colour color fitting फिट साइज रंग कलर சைஸ் கலர்")
ANOTHER = _idea("instead =jagah =ki+jagah जगह பதிலா badhila another other different change swap doosra dusra dusri badal दूसरा दूसरी बदल வேற மாத்த vera matha")

BOOKED = _idea("mera+time my+slot time appo appointment =tay तय request message booked booking book confirm confirmed slot visit saved scheduled fixed final pakki pakka बुकिंग बुक कन्फर्म पक्की फाइनल स्लॉट புக்கிங் புக் கன்ஃபர்ம் ஃபிக்ஸ்")
DONE = _idea("final+now लग+गया तय+मान கன்பர்ம் fix+aai fix+aay fix+agi maan+lu मान+लूं ஆச்சா went+through =note noted lag+gayi lag+gaya तय+हो pathiva pathivu பதிவா aayducha confirmed booked saved scheduled done fixed is+it its+confirm ho+gayi ho+gaya hogaya hogayi =hua =hui samjhu samjhun samjhe हो+गई हो+गया हुई हुआ समझूं agidu aagidu aayidu ayidu ஆயிடு ஆச்சு ஆகிடு")

AFTER = _idea("karne+ke+baad kuch+kaam something+comes piragu pirahu =apram later after afterwards baad apram appuram aprom appuram pinnadi बाद அப்புறம் அப்புறமா பின்னாடி பிறகு")
SHIFT = _idea("வேற+ஸ்லாட் வேற+நேர vera+neram vera+slot vera+time change changed edit editable modify reschedule shift move postpone badal khisk aage cancel बदल खिसक आगे शिफ्ट चेंज matha mathi maatha mathik மாத்த மாத்தி மாற்ற")
NEW = _idea("=sim changed dusre दूसरे =other wife wifes amma இன்னொரு innoru மாத்துற சேக்க another new change update add different alternate second dusra doosra naya nayi badal daal jod दूसरा नया नयी नई बदल जोड़ अपडेट डाल pudhu puthu vera matha mathan add+pann புது வேற மாத்த சேர்")
PHONE = _idea("puthu+phone mobile =sim phone+pe phone+kar call+on number =no contact mobile phone+number नंबर नम्बर मोबाइल நம்பர் எண்")

DO = _idea("next+step dabana dabau dabaun दबाना seyyanum seiyanum seyyanu ab+kya do+now to+do do+next supposed next+step karna karu karun karein करना करूं करें pannanum pannanu panna seiyanum பண்ணணும் பண்ணனும் செய்யணும் செய்ய")
WHAT = _idea("next =just what wat whats kya क्या enna ena என்ன")
UNCLEAR = _idea("upar+se+gay simple+ah confusing understand understood samajh samjha confus clear समझ समझा puriya puriyala புரிய குழப்ப")

WAIT = _idea("rukna wait days day date long intezar intezaar wait time din தேதி நாள்  दिन इंतज़ार इंतजार तारीख nal naal")
MORE = _idea("how+many how+long more+days expected idea kitna kitne aur+kitna कितना कितने और evlo ethana எத்தனை எவ்வளவு delivery")
GET_IT = _idea("get+it receive reach+me arrive come aayega milega मिलेगा आएगा varum வரும் kidaikum கிடைக்கும்")
WHEN = _idea("when wen by+when kab till+when kab+tak कब eppo epo எப்போ எப்ப")
HOUR = _idea("one+time time+batao time+bataiye टाइम+बताइए टाइम+बताओ kis+waqt kis+time what+time what+oclock entha+neram+ku entha+nerathu endha+nerathu எந்த+நேரத்து किस+वक्त किस+समय किस+टाइम oclock clock baje bje exact exactly ghante ghanta hour hours hourly minute precise बजे घंटे घंटा  manikku =mani மணி மணிக்கு")
PART = _idea("office+hours =time timing samay நேரம் neram matlab+9 morning afternoon evening subah dopahar shaam sham slot slots timing timings available option options सुबह दोपहर शाम स्लॉट समय टाइम காலை மதியம் மாலை ஸ்லாட் டைமிங் kaalai kalai maalai")
HAVE = _idea("list =le+sakte konsa+konsa kaunsa+kaunsa kaun+kaun choose pick select choice vikalp विकल्प चुन தேர்வு ethu+ethu anything select+pann available have options option there offer means mean matlab till until उपलब्ध मतलब तक irukk na+enna இருக்க varaikkum")

BOT = _idea("=bot =bots robot computer machine human insaan insan automated automatic =ai chatbot recorded मशीन रोबोट कंप्यूटर इंसान बॉट பாட் ரோபோ மிஷின் கம்ப்யூட்டர் மனுஷ manush")
WITH = _idea("are talking talk chatting baat reply this is ho =hai hu bat you u बात हो हूं है ना pesar pesur நீங்க பேசு neenga")

ORDERED = _idea("packet पैकेट पैकिट purchase purchased vaangina vangina வாங்கின shopping buy =order+ki kharid खरीद ordered order bought item product parcel ऑर्डर मंगाया  ஆர்டர் பார்சல் mangaya")
WHICH_ONE = _idea("is+it+the whats+inside में+क्या mein+kya me+kya which+purchase which+order =which =ethu =edhu kis+order kis+cheez किस+ऑर्डर किस+चीज எது this+about which+is+it which+one which+order what+item what+is+it inside kaunsa kaunsi kya+hai kya+tha konsa कौनसा कौन+सा क्या+है endha entha =enna எந்த =என்ன")
FAIL = _idea("why reason kyu kyo kyon क्यों वजह ஏன் yen en+varala karan கரணம் காரணம்")
FAILED = _idea("deliver delivered delivery come came fail failed return returned nahi aaya aya डिलीवर डिलीवरी नहीं வரல ஆகல varala agala")
REFUND = _idea("refund money+back paisa+wapas paise+wapas रिफंड पैसा+वापस पैसे+वापस ரீஃபண்ட் ரிஃபண்ட் பணம்+திரும்ப")
LEAVE = _idea("le+lenge le+lega le+legi rakhwa पकड़ा pakda vaangi வாங்கி kudu குடு leave drop chhod chod rakh keep छोड़ रख दे+दो vachu vechu வச்சு வெச்சு kudutha")
AWAY = _idea("bagal+wale wale+flat next+door bagal padosi padosan pados पड़ोस बगल pakkathu+veet பக்கத்து+வீட் door gate security guard watchman lobby neighbour neighbor outside without+me दरवाजे गेट गार्ड வாசல் கேட் செக்யூரிட்டி vasal")

_HOUSE, _OFFICE = "(?:home|house|ghar|veetu|veetuk[^ ]*|veettuk[^ ]*|घर|வீட்டு[^ ]*)", "(?:office|shop|dukan|hostel|pg|ऑफिस|दफ्तर|ஆபீஸ்[^ ]*|ஆஃபீஸ்[^ ]*|aapees[^ ]*|officeuk[^ ]*|officek[^ ]*)"
_OFFICE_OR_HOME = re.compile(rf"(?<= )(?:{_HOUSE}|{_OFFICE}) (?:(?:or|ya|या|illa|illana|இல்ல|pe|par|my|the|address) )*(?:{_HOUSE}|{_OFFICE})(?= )")

# The first topic whose ideas are all there. The ones that need more, or rarer, words stand first.
TOPICS = (
    ("refund", "other", (REFUND,)), ("refund", "other", (_idea("money paise paisa rupaye rupay रुपये रकम பணத்த panatha charge amount पैसे पैसा चार्ज பணம் காசு சார்ஜ் panam kasu"), _idea("wapas return+kar return+kaise give+back get+back back+my refund returned wapis வாபஸ் वापस திரும்ப திருப்பி thirumba thiruppi"))),
    ("exchange", "", (SWAP,)), ("exchange", "", (FITS, ANOTHER)),
    ("discount", "", (OFFER,)), ("discount", "", (_idea("price =daam =dam =rate cost amount दाम कीमत रेट விலை vilai"), _idea("kam ghata ghatao reduce less lower कम घटा கம்மி kammi குறை kurai"))),
    ("trust", "trust", (FAKE,)),
    ("who", "who", (BOT, WITH)),
    ("rider", "rider", (RIDER, NUMBER)), ("rider", "rider", (RIDER, NAME)), ("rider", "rider", (RIDER, TALK)), ("rider", "rider", (WHO_IS, COMES)), ("rider", "rider", (NAME, COMES)), ("rider", "rider", (TALK, COMES)),
    ("how_got", "how_got", (MY_CONTACT, GOT, _idea("my mera meri mere who how kisne aapko kaise kese मेरा मेरी मेरे किसने कैसे en ennoda epdi eppadi yaar எப்படி யார் என்"))),
    ("new_phone", "new_phone", (PHONE, NEW)),
    ("open_box", "open_box", (SEE, FIRST, GOODS)), ("open_box", "open_box", (SEE, _idea("before first giving pehle pahle पहले உள்ள ulla munnadi"), _idea("let allow doge denge देंगे दोगे விடுவ viduv"))),
    ("no_reply", "no_reply", (ANSWER, NOT, IF)), ("no_reply", "no_reply", (_idea("ignore ignored respond reply jawab जवाब பதில் badhil"), NOT)),
    ("change_later", "change_later", (AFTER, SHIFT)),
    ("call_time", "call_time", (CALLS, BEFORE, SHE_COMES)), ("call_time", "call_time", (RIDER, CALLS, FIRST)), ("call_time", "call_time", (_idea("rings ring heads+up ring+first bina+bata bina+bataye bina+call without+calling"), _idea("first any get before not aa+jay aayega ayega come"))),
    ("next_time", "next_time", (MISSED, THEN)), ("next_time", "next_time", (_idea("return returned wapas वापस திரும்ப return+aayid"), _idea("attempt after+this try मौका chance"))),
    ("fixed", "fixed", (BOOKED, DONE)),
    ("pickup", "pickup", (HUB, FETCH)),
    ("leave_out", "leave_out", (LEAVE, AWAY)),
    ("amount", "amount", (CHARGE, FOR_IT)), ("amount", "amount", (_idea("prepaid cod"), _idea("=or amount pending"))),
    ("how_pay", "how_pay", (CARD, AT_DOOR)),
    ("which_address", "which_address", (ADDRESS, WHICH, SENDING)), ("which_address", "which_address", (_OFFICE_OR_HOME, SENDING)), ("which_address", "which_address", (_idea("purane purana pazhaya palaya पुराने पुराना பழைய old"), _idea("flat house home ghar veet घर வீட்"), SENDING)), ("which_address", "which_address", (_idea("old+house new+house ghar+wala ghar+wale office+wala purana+ghar"), _idea("or ya या"))),
    ("where", "where", (PLACE, IS_NOW)), ("where", "where", (HUB, IS_NOW, WHICH)),
    ("why", "why", (FAIL, FAILED)),
    ("explain", "explain", (WHAT, DO)), ("explain", "explain", (UNCLEAR, WHAT)), ("explain", "explain", (_idea("upar+se+gay simple+ah"),)),
    ("slots", "slots", (PART, HAVE)),
    ("hour", "hour", (HOUR,)),
    ("when", "when", (WHEN, GET_IT)), ("when", "when", (WAIT, MORE)),
    ("item", "item", (ORDERED, WHICH_ONE)),
)


SURER = {"discount": ("amount",), "open_box": ("item",), "refund": ("when", "paid"), "call_time": ("when",), "next_time": ("other", "where"), "slots": ("explain",), "how_got": ("where",),
         "which_address": ("where", "item"), "new_phone": ("when", "where"), "exchange": ("how_pay",), "pickup": ("where",)}
_MAY_STAND_BESIDE = {"deliver", "go_ahead", "later", "thanks", "desk", "upset"}
_MAY_STAND_BY = {"new_phone": {"someone_else", "call_first"}, "leave_out": {"someone_else"}}
_WISHES = {"new_phone", "discount", "exchange", "trust"}        # these need no question: "add my brother's number", "make it a bit cheaper"     # a question often mentions these: "will he call me before the delivery"
_FIRST_WORD_ANSWERS = _idea("=yes =ok =okay =haan =han =ha =ji =no =nope =nahi =na =हां =जी =नहीं =ना =ஆமா =ஆம் =சரி =இல்ல =இல்லை =வேண்டாம் =ama =amam =sari =seri =illa =venam =vendam")


_WILL_YOU = re.compile(r"(?<= )(?:will|kya|क्या|[^ |]*(?:oge|ogey|ouge|ोगे|ेंगे|enge|iduma|idumaa|ிடுமா|ுவீங்களா|uvingala|uveengala))(?= )")
_SEND_IT = re.compile(r"(?<= )(?:bhej|kar|भेज|कर) (?:do|dena|dijiye|दो|देना|दीजिए)(?= )|(?<= )(?:anuppidunga|anuppunga|அனுப்பிடுங்க|அனுப்புங்க|cancel it|send it back|please cancel|pls cancel)(?= )")


def add_guess(message: str, said: Reading, expecting: str, sure: bool = False) -> Reading:
    """The reading, with the topic of a question that no phrase list knew."""
    text = Words(message).text
    topic, question = guess(message, text)
    surer = said.question in SURER.get(topic, ())
    only_asked = (topic in ("next_time", "no_reply") and not sure or said.question in ("next_time", "no_reply")) and ("?" in message or _WILL_YOU.search(text)) and not _SEND_IT.search(text) and said.reply != "yes"       # "if i dont reply will you cancel it?": no wish to cancel
    if only_asked:
        said = replace(said, asks=said.asks - {"return"})
    if sure and (said.asks or said.question or said.reply):
        return said
    if said.day and topic == "hour" and not said.slot and not said.question:
        return replace(said, question=question)
    found = (said.question and not surer or said.day or said.slot or said.not_days or said.not_slots or said.earliest or said.stop or said.abusive
             or said.asks - _MAY_STAND_BESIDE - _MAY_STAND_BY.get(topic, set()) or any(vars(said.address).values()))
    if found or expecting in ("address", "house", "landmark", "pincode") and "?" not in message:
        return said
    if topic == "fixed" and said.reply == "yes" and "?" not in message:      # "ya confirmed"
        return said
    if not topic or "desk" in said.asks and topic not in ("call_time", "rider"):
        return said
    asks = said.asks - {"desk", "later", "go_ahead"}
    first = _FIRST_WORD_ANSWERS.match(text, 1)               # "no, can i get it from your office": the no stays
    return replace(said, question=question, asks=asks if question else asks - {"deliver"} | {topic}, reply=said.reply if first else "")


def asks_something(message: str, text: str) -> bool:
    return "?" in message or bool(ASKING.search(text) or _ASKS_FIRST.search(text) or _TAMIL_ASKING.search(text))


_HOUSE_NUMBER = re.compile(r"(?<= )(?:door|flat|house|plot|gali|street|order|room|shop|makan|ghar|फ्लैट|मकान|வீட்டு|டோர்|கதவு)(?: ka| ki)? (?:number|no|num|nambar|नंबर|நம்பர்|எண்)(?= )")


def guess(message: str, text: str) -> tuple[str, str]:
    """(topic, the question it answers) or ("", ""). text: the message as words, as rules.py sees it."""
    asks = asks_something(message, text)
    if _HOUSE_NUMBER.search(text):
        return "", ""
    for topic, question, ideas in TOPICS:
        if (asks or topic in _WISHES) and all(idea.search(text) for idea in ideas):
            return topic, question
    return "", ""
