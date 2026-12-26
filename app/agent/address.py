"""Finds an address in a message: house and street, landmark, pincode.

The message is cut into chunks at commas and at words that are not part of an address (a day, a phone number).
Each chunk is then a landmark ("near X", "X ke paas"), a city, part of the street address, or just talk.
"""
import re
from dataclasses import replace

from app.agent import spoken
from app.agent import words as w
from app.agent.text import Words, phrases, plain
from app.agent.types import Address
from app.agent.when import NUMBERS, When

CITY_OF_PINCODE = {"110": "Delhi", "226": "Lucknow", "400": "Mumbai", "411": "Pune", "500": "Hyderabad", "560": "Bengaluru",
                   "600": "Chennai", "641": "Coimbatore", "700": "Kolkata", "800": "Patna",
                   "122": "Gurugram", "141": "Ludhiana", "143": "Amritsar", "160": "Chandigarh", "208": "Kanpur", "211": "Prayagraj", "221": "Varanasi",
                   "248": "Dehradun", "282": "Agra", "302": "Jaipur", "380": "Ahmedabad", "390": "Vadodara", "395": "Surat", "440": "Nagpur",
                   "452": "Indore", "462": "Bhopal", "520": "Vijayawada", "530": "Visakhapatnam", "570": "Mysuru", "575": "Mangaluru",
                   "620": "Tiruchirappalli", "625": "Madurai", "636": "Salem", "682": "Kochi", "695": "Thiruvananthapuram", "751": "Bhubaneswar",
                   "781": "Guwahati", "834": "Ranchi"}
CITIES = phrases("""new delhi, delhi, dilli, lucknow, mumbai, bombay, pune, hyderabad, bengaluru, bangalore, chennai, madras, coimbatore, kovai, kolkata, patna, gurgaon, gurugram, noida,
    maharashtra, karnataka, tamil nadu, tamilnadu, telangana, uttar pradesh, bihar, west bengal, port blair, andaman, india,
    नई दिल्ली, दिल्ली, लखनऊ, मुंबई, पुणे, हैदराबाद, बेंगलुरु, बैंगलोर, चेन्नई, कोयंबटूर, कोलकाता, पटना, महाराष्ट्र, बिहार, உத்தர பிரதேசம்,
    சென்னை, கோயம்புத்தூர், கோவை, மும்பை, பெங்களூரு, பெங்களூர், டெல்லி, புனே, ஹைதராபாத், தமிழ்நாடு""")
PLACE = phrases("""/(?:unit|यूनिट|யூனிட்) (?:(?:no|number|नंबर|எண்) )?[a-z]?\\d+[a-z]?/, flat, house, hno, plot, door, dno, shop, room, floor, flor, flr, block, building, bldg, tower, wing, apartment*, apartmnt*, apt, apts, appartment*, society, soc, residency, residence, villa, villas, heights,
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
_SPELLED = re.compile(r" ([1-9](?: \d){5}|[1-9]\d{5}(?: _)+)(?= )")                     # one digit at a time, or number words
_SHORT_PIN = re.compile(r"(?<=\D) ([1-9]\d{4}|[1-9]\d{6,7})(?=(?: \|)* $)")
_FOUR_DIGITS = re.compile(r"(?<=[|\w]) ([1-9]\d{3})(?=(?: \|)* $)")       # only after a city: "Bangalore, 5600"
_NOT_A_PIN = re.compile(r" (?:order|awb|otp|id|ref|reference|rs|₹|phone|mobile|not|instead of) (?:no |number |is |id )?$")
_DENIED = re.compile(r"^ (?:nahi|nahin|nhi|is wrong|is not|galat|wrong|नहीं|गलत|இல்ல|இல்லை|தப்பு|தவறு)(?! (?:mila|milega))")
PHONE = re.compile(r"(?<= )(?:91 |0 )?(?:(?:91|0)?[6-9]\d{9}|[6-9]\d{4}[ -]\d{5}|[6-9]\d{2}[ -]\d{3}[ -]\d{4})(?= )")
MONEY = re.compile(r"(?<= )(?:(?:rs|₹|inr|rupees|only|sirf|pay|give|just|सिर्फ|केवल) \d+|\d+ (?:rs|rupees?|rupaye|rupay|₹|%|percent|रुपये|रुपए|ரூபா[^ ]*|ruba[^ ]*|rooba[^ ]*))(?= )")

# "Give it for 400", "400 me doge to lunga": a price of their own
BID = re.compile(r"(?<= )(?:(?:give|take|make|do|sell|let me have|final)(?: (?:it|this|me|to|for|at|in|price))* (\d{2,5})(?= )(?! (?:pm|am|baje|min|minutes|hours|days|floor))"
                 r"|(\d{2,5}) (?:me|mein|main|ku|kku|में|க்கு) (?:do|doge|dedo|de|dena|dijiye|milega|kudu[^ ]*|tharu[^ ]*|दो|दोगे|दे|देना|दीजिए|मिलेगा|கொடு[^ ]*|குடு[^ ]*|தரு[^ ]*))(?= )")

_LANDMARK_WORD = r"(?:lm(?= [^ |\d])|nishani|nishaani|nisani|pehchan|निशानी|पहचान|அடையாளம்|land ?mark|landmrk|लैंड ?मार्क|लैण्डमार्क|லேண்ட் ?மார்க்|லேன்ட்மார்க்|லேண்டுமார்க்|அருகில் உள்ள அடையாளம்|அடையாளம்|அடையாளத்துக்கு)(?: (?:மட்டும்|மாத்துங்க|மாத்தணும்|mattum|maathunga|only|sirf|bas|is|hai|h|है|:|ka|me|mein|ke liye|k liye|ko|में|के लिए|को|ku|kku|la|jod do|jod dena|jod dijiye|jod lo|jodo|jodna|जोड़ दो|जोड़ देना|जोड़ दीजिए|जोड़िए|जोड़ लो|add kar dena|add kar dijiye|add kijiye|dal do|dal dena|likh dena|likh dijiye|சேர்த்துக்கோங்க|சேர்த்துடுங்க|சேருங்க|add karo|add karna tha|add kar do|add kardo|add|likh lo|likho|likh do|\|))*"
NEAR_BEFORE = re.compile(rf"(?<= )(?:{_LANDMARK_WORD} (?:near|close to|opposite to)|{_LANDMARK_WORD}|near by to|near by|nearby|near to|near|nr|close to|beside|besides|next to|नियर|नीयर|निकट(?= [^ ]+ (?:स्कूल|मंदिर|बैंक|अस्पताल|पार्क|स्टेशन))|நியர்|adjacent to|just near|after the(?= (?:[^ |\d]+ ){0,3}(?:shop|temple|school|bank|atm|signal|bridge|pump|hospital|church|mosque|masjid|park|station|stop|college|mall|tower|gate|circle|junction|crossing|flyover)(?: |$))|(?<!ke )(?<!k )(?<!ki )pas (?:me|mein)|(?<!के )पास में|(?<!ke )(?<!k )bagal (?:me|mein)|(?<!के )बगल में|(?<=^ )(?:அருகில்|அருகே|பக்கத்துல|பக்கத்தில்)(?! (?:இருக்|உள்ள)))(?= )(?! (?:me|us|you|here|by|my (?:place|house|home|area|flat)|our (?:place|house|home|area)|is|was|are|were|has|have|and|but|so|does|doesnt|isnt) )")
FACING_BEFORE = re.compile(r"(?<= )(?:just |right )?(?:opposite to|opposite|opp to|opp|behind|in front of|across from|above|below)(?= )")
# "Thambi kitta kudunga" is "give it to my brother": the same word as "near", said of a person.
_NO_PERSON = "".join(f"(?<!{who} )" for who in """
    தம்பி அண்ணன் அண்ணா அக்கா தங்கச்சி தங்கை மனைவி கணவர் பையன் பொண்ணு மகன் மகள் ஆன்ட்டி அங்கிள் பாட்டி தாத்தா வாட்ச்மேன் செக்யூரிட்டி காவலாளி மேனேஜர்
    ஓனர் நண்பர் ஃப்ரெண்ட் வீட்டுக்காரர் thambi tambi anna annan aka thangachi paiyan ponu magan magal aunty uncle paati thatha watchman security guard
    manager owner friend neighbour neighbor""".split())
# "Shiv mandir hai na uske piche": the landmark is named first and pointed at afterwards.
_POINTED_AT = r"(?:hai|h|he|है) (?:na |naa |n |ना |न )?(?:uske|uski|iske|usi ke|us ke|उसके|उसकी|इसके|उस के|उसी के)"
_POINTED_TA = r"(?:irukku|iruku|irukkula|irukula|irukkulla|iruka|irukka|இருக்கு|இருக்குல|இருக்குல்ல|இருக்குள்ள|இருக்கா) (?:la |illa |ille |ல |இல்ல |ல்ல )?(?:adhuku|athuku|adhukku|athukku|adhoda|அதுக்கு|அதுக்குப்|அதற்கு|அதோட)"
_POINTED_AT_TA = re.compile(rf"(?<=[^ ]) {_POINTED_TA} $")
_POINTED = re.compile(rf" (?:{_POINTED_AT} (?:(?:thik|theek|bilkul|just|ठीक|बिल्कुल) )?(?:pas|pass|bagal|baju|bazu|samne|same|samane|piche|peeche|pichhe|upar|niche|neeche|age|aage|पास|बगल|बाजू|सामने|पीछे|ऊपर|नीचे|आगे)"
                      rf"|{_POINTED_TA} (?:பக்க|எதிர|பின்|pakka|paka|ethir|edhir|ethu|pin)[^ ]*) ")
NEAR_AFTER = re.compile(rf"(?<= )(?:(?:{_POINTED_AT}|ke|k|ki) (?:bilkul |ekdum |thik )?(?:pas|pass|nazdeek|nazdik|najdik|najdeek|karib|kareeb|bagal|baju|bazu|side|near|lage|nagich|nagij|nikat|lingere|dhore|next|agle mod(?: pe| par)?)(?: (?:me|mein|hi|wala|wali(?: (?:building|gali|galli|lane))?))*|" rf"(?:{_POINTED_AT}|के) " r"(?:बिल्कुल |एकदम )?(?:पास|नजदीक|नज़दीक|करीब|क़रीब|बगल|बाजू|साइड|लगे|जौरे|जोरे|ऐंगर|निकट|नगीच|धोरे)(?: (?:में|ही|वाला|वाली(?: (?:गली|बिल्डिंग))?))*|"
                        r"அருகில்|அருகே|அருகாமையில்|பக்கத்தில்[^ ]*|பக்கத்துல[^ ]*|பக்கத்து|பக்கம்|"
                        rf"{_NO_PERSON}(?<!அவர் )(?<!அவன் )(?<!அவள் )(?<!அவங்க )(?<!அம்மா )(?<!அப்பா )(?<!உங்க )(?<!உங்கள் )(?<!எங்க )(?<!என் )(?<!யார் )கிட்ட[^ ]*|pakkathula|pakathula|pakkathil|pakkam|arugil|aruge|arukil|"
                        rf"{_NO_PERSON}" r"(?<!avar )(?<!avan )(?<!aval )(?<!avanga )(?<!ivar )(?<!amma )(?<!apa )(?<!husband )(?<!wife )(?<!unga )(?<!ungal )(?<!enga )(?<!en )(?<!yar )kitta)(?= )")
FACING_AFTER = re.compile(rf"(?<= )(?:(?:{_POINTED_AT}|ke|k) " r"(?:(?:thik|theek|bilkul|ekdum|just|exact) )?(?:samne|same|samane|piche|peeche|pichhe|pichhwade|pichwade|upar|niche|neeche|age|aage|bahar)(?: (?:wala|wali|hi)(?: (?:gali|galli|lane|road|street|building|bldg)(?= )(?! (?:no|number|nambar|\d)))?)*|" rf"(?:{_POINTED_AT}|के) " r"(?:(?:ठीक|बिल्कुल|बिलकुल|एकदम) )?(?:सामने|पीछे|पिछवाड़े|पिछवाडे|ऊपर|नीचे|आगे|बाहर)(?: (?:वाला|वाली|ही)(?: (?:गली|रोड|सड़क|लेन|बिल्डिंग)(?= )(?! (?:नंबर|no|\d)))?)*|"
                          r"எதிரில்|எதிர்ல|எதிரே|எதிர்புறம்|எதிர்|எதுத்தாப்புல|எதுத்தாப்ல|எதுக்க|எதுத்த|தாண்டி|ஒட்டி|பின்னாடி|பின்னால்|பின்புறம்|பின்னால|மேல்|thaandi|thandi|otti|ethuthapla|ethuka|ethiril|ethirla|ethire|ethir|edhirla|edhiril|pinnadi|pinnaadi|pinpuram)(?= )")
# "... uske samne wali gali", "the lane behind it": where the house lies, seen from the landmark. It is no street of its own.
_BESIDE_IT = re.compile(r"^ (?:(?:uske|iske|us ke|is ke|उसके|इसके|उस के|இதுக்கு|அதுக்கு|அதற்கு|adhuku|athuku|adhukku|athukku) (?:(?:thik|theek|bilkul|ठीक|बिल्कुल|நேர்|ner) )?"
                        r"(?:samne|same|piche|peeche|pichhe|bagal|baju|pas|upar|niche|सामने|पीछे|बगल|बाजू|पास|ऊपर|नीचे|எதிர|பின்|பக்க|மேல|கீழ|ethir|edhir|pin|pakka|mela|kizha|keezha)[^ ]*(?: [^ \d]+){0,5}"
                        r"|(?:(?:its|it is|in|on|we are in|i am in|my house is in|house is in) )*(?:the )?(?:lane|street|road|gate|building|house|gali|galli) (?:just |right |directly |exactly )?"
                        r"(?:behind|opposite|opp|in front of|next to|beside|before|after|near) (?:to )?(?:it|that|this)) $")
# "Wipro gate opposite": Indian English often puts it last.
FACING_LAST = re.compile(r"(?<= )(?:just |right )?(?:opposite|opp|behind|near ?by|near)(?= $)")
# "Now it is Canara Bank, write that as the landmark"
LANDMARK_LAST = re.compile(rf"(?<= )(?:(?:is|as|the|new|now|likho|likh do|likh dijiye|likhna|rakho|dal do|kar do|ko|ka|लिखो|लिख दो|रखो|कर दो|को) )*{_LANDMARK_WORD}"
                           r"(?: (?:hai|h|he|hoga|hogi|likho|likh do|likh dijiye|likhna|rakho|dal do|kar do|है|होगा|लिखो|लिख दो|लिखिए|रखो|कर दो|podunga|than|dhan|போடுங்க|தான்))*(?= $)")
_UNIT = re.compile(r"^(?:(?:flat|house|plot|door|shop|room|h|d|hno|dno|unit|villa|block|tower|wing|f|makan|ghar|फ्लैट|मकान|घर|प्लॉट|பிளாட்|வீட்டு|வீடு|கதவு|டோர்|kathavu|kadhavu|veetu)\.? ?-?)?(?:(?:no|number|nos|num|नंबर|எண்|நம்பர்|en)(?![^\W\d_])\.? ?:? ?-?)?"
                   r"(?:[a-z]{1,2}[ -]?)?\d+(?:st|nd|rd|th)?(?:[ ]?[a-z])?(?:[/-]\w+)*$", re.IGNORECASE)
_LEADING_UNIT = re.compile(_UNIT.pattern[:-1] + r"(?=[ ,]|$)", re.IGNORECASE)
_NUMBER_IS = re.compile(r"^(?:my |the |our |mera |meri |मेरा |हमारा |hamara )?(?:(flat|plot|shop|room)|house|door|ghar|makan|h|मकान|घर|வீட்டு|கதவு|veetu|kathavu|kadhavu)\.? ?(?:ka |का )?(?:no|number|num|नंबर|எண்|en|nambar)?\.?(?: is| hai| है| :|:) ?(?=\S*\d|[a-z]\b)", re.IGNORECASE)

_NUMBER = r"(?:(?:flat|house|door|plot|shop|room|no|number|h|d|makan|ghar|फ्लैट|मकान|घर|नंबर|கதவு|வீட்டு|வீடு|எண்|நம்பர்|டோர்|kathavu|kadhavu|veetu|en|nambar) )*(?:[a-z]{1,2}[ -]?)?\d{1,4}(?: ?[a-z](?= ))?(?:[/-]\w+)*"
_NOT = r"(?:nahi|nahin|nhi|nai|नहीं|नही|illa|illai|illada|illanga|இல்ல|இல்லை|இல்லைங்க|இல்லங்க)(?: (?:hai|है))?"
_NOT_THAT_NUMBER = (re.compile(rf"(?<= ){_NUMBER} (?:[^ |\d]+ ){{0,4}}?(?:\| )?(not {_NUMBER})(?= )"),                          # "12C not 12B"
                    re.compile(rf"(?<= )(not {_NUMBER})(?= (?:\| )?(?:but |its |it is |is )*{_NUMBER} )"),   # "not 12B, 12C"
                    re.compile(rf"(?<= )((?:{_NUMBER}|[a-z]) {_NOT})(?= (?:\| )?{_NUMBER} )"),               # "12B nahi 12C hai"
                    re.compile(rf"(?<= ){_NUMBER} (?:[^ |\d]+ ){{0,4}}?(?:\| )?({_NUMBER} {_NOT})(?= )"))   # "12C hai, 12B nahi"
_PART_UNITS = ("cross", "main", "floor", "stage", "phase", "block", "sector", "lane", "street", "gali", "wing", "tower", "gate", "avenue", "manzil")
_PART = "|".join(_PART_UNITS)
_WHICH = r"(?:\d{1,3}(?: ?(?:st|nd|rd|th))?|[a-z])"
_NOT_THAT_PART = tuple(re.compile(rule) for rule in (
    rf"(?<= )(?P<wrong>{_WHICH}) (?P<after>{_PART}) {_NOT} (?:\| )?(?P<right>{_WHICH})(?= (?P=after) )",             # "2nd cross nahi, 12th cross"
    rf"(?<= )not (?:the )?(?P<wrong>{_WHICH}) (?P<after>{_PART}) (?:\| )?(?:but |its |it is )*(?P<right>{_WHICH})(?= (?P=after) )",
    rf"(?<= )(?P<right>{_WHICH}) (?P<after>{_PART}) (?:hai |है )?(?:\| )?not (?:the )?(?P<wrong>{_WHICH})(?= )",                    # "12th cross, not 2nd"
    rf"(?<= )(?P<right>{_WHICH}) (?P<after>{_PART}) (?:hai |है )?(?:\| )?(?P<wrong>{_WHICH})(?= (?:(?P=after) )?{_NOT} )",         # "12th cross hai, 2nd nahi"
    rf"(?<= )(?P<unit>{_PART}) (?P<wrong>{_WHICH}) {_NOT} (?:\| )?(?:(?P=unit) )?(?P<right>{_WHICH})(?= )",                    # "tower B nahi, C"
    rf"(?<= )(?P<unit>{_PART}) (?P<right>{_WHICH}) (?:\| )?not (?:(?P=unit) )?(?P<wrong>{_WHICH})(?= )",                       # "tower C, not B"
    rf"(?<= )not (?P<unit>{_PART}) (?P<wrong>{_WHICH}) (?:\| )?(?:but |its |it is )*(?:(?P=unit) )?(?P<right>{_WHICH})(?= )",
    rf"(?<= )(?P<wrong>[a-z]) {_NOT} (?:\| )?(?P<right>[a-z][ -]?\d{{1,4}})(?= )",                                            # "B nahi, D-12"
    rf"(?<= )not (?P<wrong>[a-z]) (?:\| )?(?:but |its |it is )*(?P<right>[a-z][ -]?\d{{1,4}})(?= )",
    rf"(?<= )(?P<right>[a-z][ -]?\d{{1,4}}) (?:\| )?not (?P<wrong>[a-z])(?= (?!\d))"))
EDGE_TALK = phrases("""update to, update it to, update, update kar do, update karo, update pannunga, अपडेट करो, अपडेट कर दो, ku, kku, ukku, sirf, सिर्फ, सिर्फ़, just, beta, beti, बेटा, बेटी, bhaiya, bhaiyya, भैया, भईया, thambi, tambi, தம்பி, தம்பீ, should say, it should say, must say, should read, மட்டும், mattum, jod do, jod dena, jod dijiye, jod lo, jodo, are ruko, arey ruko, arre ruko, are, arey, arre, oh wait, oops, अरे रुको, अरे रुकिए, अरे, ஸாரி, அய்யோ, new place is, my place is, place is, new house is, new home is, new flat is, live on, live at, live in, stay on, stay at, stay in, staying at, staying in, living at, living in, padta, padta hai, padta h, padega, pdta, पड़ता है, पड़ेगा, shud, shud be, shd be, /one(?= (?:is|\\|))/, னு, ன்னு, nu, nnu, likh do, likh dijiye, likh dena, add karo, add kar do, add kardo, add karna, add karna tha, add kar dijiye, daal do, dal do, daal dijiye, लिख दो, लिख दीजिए, जोड़ दो, जोड़ दीजिए, डाल दो, சேர்த்து*, சேருங்க*, போடுங்க*, வைங்க*, pls add, kindly, pta, wala, wali, vala, vali, wale, वाला, वाली, वाले, naya pta, pata likho, tha, thi, था, थी, थे, sorry, actually, correct, right, exact, full, complete, proper, current, new, updated, our, write, note, use, take, add, here, here is, heres, below, following, mistake, missing, was, were, wrong, incomplete, only, but, because,
    i stay at, i stay in, i live at, i live in, i am at, staying at, living at, located at, come to, deliver to, send to, bring to, change to, change it to, make it, note down, write down, should be, will be, as follows, now, instead,
    maf kijiye, maf karna, sorry ji, galti se, likh lo, likho, likhna, likh dena, likhdo, likh do, लिखना, लिख देना, लिख दो, likhiye, likh lijiye, note karo, note kar lo, note kijiye, pura, poora, sahi wala, rehta hu, rehti hu, rehte hai, rahta hu, par bhejo, pe bhejo, par bhej do, pe bhej do, yaha, yahan, isko, usko, ye raha, yeh raha,
    माफ कीजिए, माफ कीजिये, माफ करना, सॉरी, गलती से, लिख लो, लिखो, लिखिए, लिख लीजिए, नोट करो, नोट कर लीजिए, पूरा, सही, नया, मेरा, हमारा, रहता हूं, रहती हूं, पर भेज दो, पर भेजिए, यहां, यह रहा, ये रहा, इस पते पर, इस पर,
    மன்னிக்கவும், மன்னிச்சிடுங்க, சாரி, முழு, முழுமையான, சரியான, புதிய, புது, இதுதான், இது தான், என்னோட, எங்க, எங்கள், எழுதிக்கோங்க, குறிச்சுக்கோங்க, இங்க, இங்கே, க்கு, உள்ள, இருக்கேன், இருக்கிறேன்,
    mannikkavum, mannichidunga, muzhu, mulu, sariyana, ennoda, enga, ezhuthikonga, eluthikonga, idhu than, ithu than, inga,
    /(?:(?:sorry|thanks|thank you|thanku|thnx|thx|sry) (?:so much |a lot |again )?)?for (?:the |your |all |any |this )*(?:trouble|inconvenience|help|helping|support|delay|confusion|mistake|patience|reply|quick reply|understanding)(?= )/""")
EDGE_TALK_TOO = phrases("""/(?:office|hostel|home|shop|house|residence|ghar|hostal) (?:ka |ki )?(?:address|adress|pata)/, /(?:my |our )?residence is/, /(?:हॉस्टल|ऑफिस|घर|दुकान) (?:का )?(?:पता|एड्रेस)/, /(?:the |my )?(?:road|street|gali|lane|house|area|street name|road name|colony|society|apartment|full address|complete address|road ka naam|gali ka naam) (?:is|hai|name is)(?: (?:the same|same only|same|only|just|actually|now))*/,
/(?:its |it is )?better (?:if |to )?(?:(?:you|u|ya) )?(?:(?:can|could|should|just|pls|please) )*(?:send|deliver|bring|drop|come|ship|give)(?: (?:it|this|that|the|parcel|order|to|at|my))*/, /(?:can|could|will|would) (?:you|u) (?:(?:please|pls|just|also|instead) )*(?:send|deliver|bring|drop|ship)(?: (?:it|this|that|the|parcel|order|to|at|my|instead))*/,
aiyo, ayyo, aiyyo, ayyayyo, oh no, uff, ஐயோ, அய்யோ, அய்யய்யோ, ஐயையோ, अय्यो, उफ्फ, उफ,
batau, bataun, batau to, bataun to, batana ho, batana ho to, bolu, bolu to, bolun to, chahiye to, if you need*, if you want*, if needed, if u need*, if u want*, need one, for reference, बताऊं, बताऊं तो, बताना हो तो, बोलूं तो, சொல்லணும்னா*, சொல்லனும்னா*, சொன்னா, வேணும்னா*, sollanumna*, sonna, venumna*,
இந்த அட்ரஸுக்கு, இந்த அட்ரஸ்க்கு, இந்த அட்ரஸ், இந்த அட்ரஸ்ல, இந்த முகவரிக்கு, இந்த முகவரி, இந்த இடத்துக்கு, inda addressku, indha addressku, intha addressku, inda address ku, indha address ku, intha address ku, inda address, indha address, intha address,
galti ho gay*, galti ho gai*, galti hogay*, गलती हो गई*, गलती हो गयी*, गलती से लिख*, typing mistake*, typo*, by mistake, my mistake, my bad, thappa potten*, thappa solliten*, தப்பா போட்டேன்*, தப்பா போட்டுட்டேன்*, தப்பா சொல்லிட்டேன்*, தப்பாயிடுச்சு*, new one, correct one, right one, the one, likh le, likh lena, लिख ले, लिख लेना, apun ka, apun, apna, अपना, boss, suno, suniye, dekho, dekhiye, सुनो, सुनिए, देखो, देखिए, nu podunga, னு போடுங்க, nu ezhudhunga,
/(?:write|put|add|include|mention|show) (?:the |my )?(?:house|flat|door|plot) (?:number|no)(?! \\d)/, /(?:मकान|घर|फ्लैट) (?:नंबर|नम्बर) (?:तो |भी )?(?:लिखो|लिखिए|डालो)/, /(?:makan|ghar|flat|house) (?:number|no|nambar) (?:to |bhi )?(?:likho|likhiye|dalo|daalo)/, where is, where did, बाकी, baki, and rest, rest, wo line, vo line, that line, वो लाइन, other line, as such, rest is same, rest same, rest all same, rest is ok, rest is correct, rest is fine, all rest same, everything else is same, everything else same, everything else is correct, remaining same, remaining is same, others same, other things same,
    baki same, baki sab same, baki wahi, baki sab wahi, baki sahi, baki sab sahi, baki thik, baki sab thik, baki theek, baki sab theek, baki address same, baki address wahi, baki address sahi,
    बाकी वही, बाकी सब वही, बाकी सही, बाकी सब सही, बाकी सब ठीक, बाकी ठीक, बाकी पता वही, बाकी पता सही, बाकी सेम, बाकी सब सेम,
    மத்தது அதே, மத்ததெல்லாம் அதே, மத்தது எல்லாம் அதே, மற்றது அதே, மற்றதெல்லாம் அதே, மத்தது சரி, மத்ததெல்லாம் சரி, மத்தது எல்லாம் சரி, மற்றதெல்லாம் சரி, மீதி அதே, மீதி சரி,
    mathathu athe, mathadhu adhe, mathathellam athe, mathathu same, mathathellam same, mathathu sari, mathathellam sari, meethi same,
    likhta*, likhti*, likh raha*, likh rahi*, likh rha*, likh rhi*, bta rha*, bta rhi*, btata*, bej rha*, bhej rha*, to thk, to thik, to theek, तो ठीक, kara sakte*, karwa sakte*, karva sakte*, kar sakte*, करा सकते*, करवा सकते*, कर सकते*, करा दो, करवा दो, kara do, karwa do, இதுதான், இதான், இது தான், idhan, ithan, wali gali me*, bas itna*, itna hi*, इतना ही*, बस इतना*, सिर्फ इतना*, bhejta hu, bhejti hu, bata raha*, bata rahi*, लिखता*, लिखती*, लिख रहा*, लिख रही*, बता रहा*, बता रही*, எழுதுறேன், அனுப்புறேன், சொல்றேன், eluthuren, solren""")
# Shops and places whose name holds an everyday word.
NAMES = phrases("/(?:बस|bus) (?:अड्ड|स्टैंड|स्टैण्ड|स्टॉप|स्टाप|डिपो|स्टेशन|ad+[ae]|stand|depot|station)[^ ]*/, /(?:morning|evening|sunday|monday) (?:star|glory|dew|breeze|view|mist|walk)/, bus stop*, shoppers stop, link road, /good (?:morning|evening) (?:bakery|hotel|stores?|cafe|school|sweets|medicals?)/, /(?:morning|evening|sham|subah|sandhya) (?:bazar|nagar|lane|colony|bakery)/, cafe coffee day, coffee day, easy day, big bazar, reliance fresh, reliance smart, more supermarket, more megastore, sunday market, sunday bazar, monday market, friday market, good luck, morning star, evening star, new market")
_TALK = [value for name, value in vars(w).items() if isinstance(value, re.Pattern) and name not in ("CALL_LIMITS", "TAKES_IT", "TAKES_OTHER", "WONT_TAKE")] + [EDGE_TALK, EDGE_TALK_TOO]
_PART_OF_NAME = {"main", "new", "old", "the", "नया", "मेन"}      # "Main Road", "New Colony"
_NAMED = {"thambi", "தம்பி", "beta", "anna", "amma", "appa", "akka", "bhai", "boss", "raja", "velli", "good", "happy", "welcome", "royal", "अन्ना", "अम्मा", "அண்ணா", "அம்மா", "அப்பா", "வெள்ளி"}
_STREETS = {"chetty", "chetti", "செட்டி", "towers", "tower", "apartment", "apartments", "street", "st", "salai", "nagar", "road", "rd", "colony", "lane", "theru", "veedhi", "veethi", "marg", "layout", "avenue", "mandapam", "homes",
            "नगर", "रोड", "मार्ग", "कॉलोनी", "स्ट्रीट", "सलाई", "நகர்", "சாலை", "தெரு", "வீதி", "ரோடு", "காலனி"}      # "Anna Salai", and not "anna, 12 Gandhi Street"
_STARTS_OVER = re.compile(r" (?:wait|sorry|oops|ruko|rukiye|again|full address|fresh se|phir se|fir se|pura|puri|pora|poora|रुको|रुकिए|सॉरी|फिर से|पूरा|இருங்க|மறுபடி|முழு|முழுசா) ")


# "Better you send it to my office, 4th floor", "the new one: 22 Rose Villa", "41 hi hai 2nd cross": words between the parts.
_BETWEEN_PARTS = phrases("""/(?:better |rather |instead |so |then |pls |please |you |u |can |could |kindly |just )*(?:send|deliver|bring|drop|ship) (?:it |this |that |the parcel |my parcel |parcel )?(?:to|at) (?:my |our |the )?(?=(?:office|shop|work|home|house|flat|place|friend|brother|sister|\\d))/,
/(?:naya|nayi|naye|new|pudhu|puthu) (?:wala|wali|wale|ghar|makan|makaan|veedu|vidu|one|house)(?: (?:hai|h|ka|is))?(?= \\d)/, /(?:pudhusu|puthusu|pudusu|புதுசு|புதுசா)(?= \\d)/, /(?:नया|नयी|नई) (?:वाला|वाली|घर|मकान)(?: (?:है|का))?(?= \\d)/, /(?:புது|புதிய) (?:வீடு|வீட்டு)(?= \\d)/,
/(?<=\\d )(?:hi hai|hi h|ही है|than|dhan|dhaan|தான்)(?= [^|])/""")
# A sentence and no part of an address: "house is locked", "she takes parcels", "I can't read messages".
_SPEAKS = re.compile(r" (?:is|was|are|were|am|will|would|you|u|him|her|them|they|she|he|your|send|sends|sent|takes|take|gets|get|locked|because|cant|cannot|dont|doesnt|wont|isnt|who|how|why|already|told|asked|speaking|talking|reading|living|staying|"
                     r"raha|rahi|rahe|hu|hun|hoon|mujhe|maine|usko|unko|unhe|unki|uski|kyunki|kyuki|agar|kar|karna|karke|dunga|dungi|dena|lena|leta|lete|leti|milta|milte|rehta|rehti|rehte|gayab|jaye|jayega|samajh|padhna|"
                     r"रहा|रही|रहे|हूं|हूँ|मुझे|मैंने|उसको|उनको|उनकी|उसकी|क्योंकि|अगर|कर|करना|करके|दूंगा|दूंगी|देना|लेना|लेता|लेते|लेती|मिलता|रहता|रहती|रहते|गायब|जाए|जाएगा|समझ|बता|बताया|"
                     r"(?:பேசு|பேசறேன்|தெரியா|தெரியல|தெரியும்|சொல்ல|சொன்ன|வாங்கி|இருப்பா|இருக்கா|படிக்க|பாக்க|பார்க்க|வர சொல்|pesur|pesar|theriya|theriyu|solla|sonna|vangi|vaangi|iruppa|irukka|padikka|paakka|pakka )[^ ]*) ")
# One word that only a sentence has: "maariten", "panren", "mudiyuma", "rahenge", "shifted". The endings carry the verb in Tamil and Hindi.
SENTENCE = re.compile(
    r"(?:paisa|paise|money|panam|kasu|dunga|dungi|lunga|lungi|दूंगा|दूंगी|लूंगा|लूंगी|पैसा|पैसे|பணம்|காசு|we|weve|have|has|had|moved|shifted|shifting|stay|live|lives|want|wanted|need|make|hope|got|can|could|write|thats|that|here|there|anymore|properly|correctly|fine|useless|anyway|anyways|once|carefully|quickly|fast|soon|must|let|lets|know|think|see|says"
    r"|hum|ham|hume|humne|hamne|humein|hoga|hogi|honge|hoge|gaye|gayi|gai|gaya|gye|gyi|rehte|rehta|rehti|rahte|rahta|rahti|rahe|badal|badla|badli|liya|liye|diya|diye|bheja|bhejna|bhejo|bhejiye|bhejiyega|chuke|chuki|chuka|hain|tha|thi|log|wo|woh|waha|vaha|wahan|vahan|yaha|yahan"
    r"|samjhe|samajh|likhna|likha|padta|chahte|chahta|chahiye|aana|ana|ane|jana|dena|lena|karna|karo|thik|thikse|jaldi"
    r"|naan|nan|nanga|nanka|anga|inga|vera|veetuku|vitukku|vetuku|veetla|vitla|vetla|panna|pana|seri|sari|nala|nalla|konjam|konjum|than|dhan|dan|ipo|ippo|ipa|ippa|kondu|vanthu|vandhu"
    r"|हम|हमने|होगा|होगी|होंगे|गए|गये|गई|गयी|गया|रहते|रहता|रहती|लिया|लिये|दिया|दिये|भेजा|भेजना|भेजो|भेजिए|भेजिएगा|चुके|चुका|चुकी|हैं|हूं|था|थी|थे|लोग|वो|वहां|यहां|समझे|लिखना|लिखा|पड़ता|चाहिए|आना|जाना|करना|करो|जल्दी|से"
    r"|நான்|நாங்க|நாங்கள்|அங்க|அங்கே|இங்க|இங்கே|வேற|வீட்டுக்கு|வீட்ல|வீட்டுல|வீட்டில|பண்ண|கொண்டு|வந்து|கொஞ்சம்|நல்லா|தான்|இப்போ|இப்ப"
    r"|(?!om)[a-z]{2,}(?:unga|ungi|onga|enge|engi|ega|egi)|[a-z]{2,}(?:it+en|ut+en|iden|nren|uren|oren|uven|upen|uken|irkken|yuma|kuma|uruma|urom|orom|uvom|upom|it+om|it+u|yudha|yutha|kudha|kutha|rudha|rutha|uchu|anum|alama)|vanga|varanga|solranga"
    r"|[^ a-z]{2,}(?:ूंगा|ूंगी|ेंगे|ेंगी|ेगा|ेगी|ேன்|ோம்|ுங்க|ோங்க|ாங்க|ீங்க|வாங்க|ுமா|லாமா|ாச்சு|ுச்சு|ணும்|ுதா|ீங்களா|ிட்டு)|வாங்க|முடியுமா|ஆச்சா)")
_THAT_IS_IT = re.compile(r"(?<= )(?:hai|h|है) (?:bas|बस|lekin|लेकिन|par|पर|magar|मगर|jo|जो)(?= )")
_FLOOR = re.compile(r"(?i)(?:ground|first|second|third|fourth|fifth|top|pehli|pahli|dusri|doosri|teesri|tisri|chauthi|पहली|दूसरी|तीसरी|चौथी|ऊपरी|தரை|முதல்|முதலாவது|இரண்டாவது|ரெண்டாவது|மூன்றாவது|மூணாவது|நான்காவது|நாலாவது|ஐந்தாவது|அஞ்சாவது|மேல்) "
                    r"(?:floor|flr|manzil|mala|मंजिल|मंज़िल|फ्लोर|माला|மாடி|தளம்|ஃப்ளோர்)")
_FLOOR_FIRST = re.compile(_FLOOR.pattern + r",? \S+ \S+")      # "third floor, Sun Towers"

# Two small letters and a number are a flat ("b 12") unless the letters are a word: "by 7", "so 5", "se 11".
_SMALL_WORDS = r"(?:am|an|as|at|be|by|do|go|he|hi|if|in|is|it|me|my|no|of|oh|ok|on|or|pm|so|to|up|us|we|ye|ya|ka|ke|ki|ko|se|pe|na|ho|hu|to|aj|ab|a|i|u|k|h|n|r|s|x|ji|la|ku|rs)"
_LETTERS = {"ए": "A", "बी": "B", "सी": "C", "डी": "D", "ஏ": "A", "பி": "B", "சி": "C", "டி": "D"}
_BARE_UNIT = re.compile(rf"^ (?:(?:{'|'.join(_LETTERS)}) ?\d|(?!{_SMALL_WORDS} )[a-z]{{1,2}} \d|\d+[/-]\d|\d+ [a-z] \d|(?:no|a|h|k|n|r|s) \d+(?:[/-]\w+)? [^\d ]{{3}})")
_LONE_NUMBER = re.compile(r"^ (?:(?:old|new|purana|naya|no|number|num|எண்|நம்பர்|பழைய|புது|புதிய|नंबर|नं) )*\d{1,4} ?[a-z]?(?: (?:(?:old|new|no|number|purana|naya) )+\d{1,4} ?[a-z]?)? $")
# What a number counts: "2-3 things", "since 2 days", "a 500 note". None of these is a house.
_COUNTED = re.compile(r" (?:\d+(?:-\d+)?|had|only had|have a|a) (?:\d+ )?(?:days?|din|dino|times?|bar|things?|items?|orders?|parcels?|people|persons?|log|hours?|hrs|ghante|min|mins|minutes?|weeks?|months?|mahine|years?|sal|"
                      r"note|notes|coins?|calls?|messages?|msgs?|kids|bacche|missed|attempts?|saman|cheez\w*|दिन|बार|घंटे|लोग|महीने|नोट|நாள்|நாளா|தடவை|பேர்|மணி\w*|thadava\w*|tak|तक|வரை\w*) ")
# "Your boy went to the wrong house", "the number is printed wrong": how it went wrong is not a part of the address.
# "The landmark was the problem": says which part went wrong, and names none.
_BLAME = phrases("""/(?:लैंडमार्क|लैंड मार्क|landmark|पता|पते|address|pincode|पिनकोड) (?:की|के|ki|ke) (?:वजह|कारण|चक्कर|wajah|wajeh|vajah|karan|chakkar)(?: (?:से|में|se|me))?(?: (?:दिक्कत|problem|dikkat|परेशानी|pareshani|गड़बड़|gadbad|देरी|deri|issue)[^ ]*)?(?: (?:हुई|हुआ|थी|hui|hua|thi|आई|ayi|हो|ho))?(?: (?:है|hai|थी|thi|रही|rahi))*/""")
STORY = phrases("""/(?:so )?(?:just |first )?(?:please |pls )?(?:fix|sort|solve) (?:this|it|that)(?: out)?(?: first| now)?/, get lost, getting lost, your people, your guys, ur people, ur guys, enna kodumai*, என்ன கொடுமை*, he is just lazy, he is lazy, just lazy, so lazy, very lazy, /(?:ek|one|a|एक|ஒரு) \d (?:extra|jyada|zyada|jada|reh|rah|miss|missing|kam|less|more|digit|ज्यादा|रह|छूट|अधिक)[^ |]*(?: (?:lag|ho|kar|reh|rah|gaya|gya|diya|tha|hai|h|गया|था|है)[^ |]*)*/, delivery boy, delivery guy, delivery man, delivery person, delivery wala, delivery wale, delivery agent, courier boy, courier guy, courier wala, your boy, your guy, your man, your rider, ur boy, ur guy, ur man, the boy, the guy, the rider, ur rider,
    bhej do, bhej dijiye, bhej dena, bhejo, भेज दो, भेज दीजिए, भेज देना, भेजो, kaha gaya, kaha gya, kahan gaya, kahan gya, kha gya, kha gaya, kidhar gaya, कहा गया, कहां गया, किधर गया, enga poachu, எங்க போச்சு,
    bataya, bataya tha, btaya, btaya tha, bola tha, diya tha, बताया, बताया था, बोला था, दिया था, लिखा था, लिखना था, likhna tha, likhna h,
    went, go, gone, going, came, reached, visited, couldnt, didnt, search, searched, searching, find, found, lost, call, called, told, asked, shifted, shift, moved, relocated, printed, typed, entered, gave, given, put, last month, last week, last year, this month, this week,
    send there, sent, there, chhap gaya, chap gaya, chhap gya, chap gya, chhapa, likha, likha hai, likha h, likha tha, likh diya, likh di, gaya, gya, gayi, gaye, chala gaya, badal gaya, badal gya, dal diya, daal diya,
    galat, isi, usi, isi pe, usi pe, wahi, waha, wahan, sahi wala, sahi, one sec, ek sec, likho, likh lo, mila, nahi mila, nhi mila, dhund*, dhoond*, bhej*, bej*, boli, bola, chhod, chhoda, reh gaya, reh gya, extra, lag gaya, lag gya,
    गया, गए, गई, लिखा, छप, छपा, गलत, सही, इसी, उसी, वहीं, वहां, मिला, भेज*, डिलीवरी वाला, डिलीवरी वाले, லெட்டர், தப்பா, தப்பு, போயிட்டார், போனார், வந்தார், அங்க""")


# What stands right before an address: "new addr pls note: shop 3", "sahi pata makan no 45".
LEAD = phrases("एड्रेस, अड्रेस, ऐड्रेस, एड्रैस, अड्रस, addr, address, adress, pata, pata hai, pata h, please note, pls note, note, note kar*, address is, addr is, address hai, address h, पता, पता है, முகவரி, அட்ரஸ்")


def _drop_story(tokens: list, chunk: list, story: set, lead: set) -> list:
    """"ur guy went to wrong house, it is" and "ghar number galat chhap gya h" say what went wrong. The address starts after the
    last such word, if a number still follows it. A piece with a story in it and no number is no address at all."""
    while chunk and chunk[0] in lead:
        chunk = chunk[1:]
    told = [index for index, place in enumerate(chunk) if place in story]
    if not told and not any(place in lead for place in chunk):
        return chunk
    numbers = [index for index, place in enumerate(chunk) if tokens[place][0].isdigit() and place not in story]
    if not numbers:
        return [] if told else chunk
    before = [index for index, place in enumerate(chunk) if index < numbers[0] and place in story | lead]
    rest = chunk[before[-1] + 1:] if before else chunk
    after = [index for index, place in enumerate(rest) if place in story]
    return rest[:after[0]] if after and any(tokens[place][0].isdigit() for place in rest[:after[0]]) else rest


# "House no and street are fine", "address galat hai": about the address, without giving one.
_STATE = phrases("""gayab, gayab tha, गायब, गायब था, fine, right, correct, ok, okay, same, wrong, incorrect, incomplete, missing, needs, changed, old, thik, theek, sahi, galat, glt, wahi, vahi, purana, adhura, ठीक, सही, गलत, वही, पुराना, अधूरा, सेम,
    சரி*, தப்பு*, தப்பா*, தவறு*, பழசு, பழைய, thappu, thappa, thapu, thapa, sari, sariya, correcta, ur side, your side, my side""")
_LABEL = phrases("""location, loc, house, home, flat, building, bldg, door, no, number, num, street, area, landmark, address, addr, pincode, pin, code, city, and, n, all, all details, everything, details, ghar, makan, gali, pata, aur, sab, name,
    मकान, घर, नंबर, गली, पता, पिनकोड, पिन, और, सब, வீட்டு, வீடு, நம்பர், எண், தெரு, முகவரி, அட்ரஸ், பின்கோடு, நம்பரும், தெருவும், ही, तो, hi, to, गली नंबर, எல்லாம், veedu, veetu, nambar, theru, ellam, vilasam, vilaasam""")
NEW_ADDRESS = phrases("new addr*, new adress*, naya pata, naya address, nayi address, sahi pata, correct addr*, correct adress*, right addr*, right adress*, shift to, नया पता, सही पता, புது அட்ரஸ்*, புதிய முகவரி*, சரியான முகவரி*, pudhu address*, puthu address*, correctana address")
_GOING = re.compile(r" (?:jana|gaya|gaye|gayi|gya|gyi|ja|hu|hun|hoon|tha|the|thi|जाना|गया|गए|गई|जा|हूं|हूँ|था|थे|थी) ")
_OFFICE = phrases("office, ऑफिस, ஆபீஸ், ஆபிஸ்")

# What people name as a landmark without saying so.
_SIGHT = phrases("""atm, bank, college, school, temple, mandir, masjid, mosque, church, gurudwara, gurdwara, hospital, clinic, park, garden, station, stand, stop, metro, market, bazaar, bazar, mall, hotel, petrol pump, petrol bunk, chowk, circle, theatre, cinema, bakery, dairy, medical, stores, stadium, lake, fort, qila, kila, museum, tower, bridge, flyover,
एटीएम, बैंक, कॉलेज, स्कूल, मंदिर, मस्जिद, चर्च, गुरुद्वारा, अस्पताल, हॉस्पिटल, पार्क, स्टेशन, स्टैंड, मार्केट, बाज़ार, बाजार, मॉल, होटल, पेट्रोल पंप, चौक, किला, डाकघर, थिएटर, सिनेमा,
ஏடிஎம், பேங்க், வங்கி, கல்லூரி, காலேஜ், ஸ்கூல், பள்ளி, கோவில், கோயில், மசூதி, சர்ச், ஆஸ்பத்திரி, மருத்துவமனை, பார்க், பூங்கா, நிலையம், ஸ்டேஷன், ஸ்டாண்ட், மார்க்கெட், சந்தை, மால், ஹோட்டல், தியேட்டர், kovil, koil, palli, nilayam""")


# "The landmark is not the bus stand", "bus adda ke paas nahi, paani ki tanki likhiye"
_NOT_BEFORE_IT = re.compile(r" not (?:(?:near|the|a|by|opposite|behind|next|to|beside) )*$")
_NOT_AFTER_IT = re.compile(rf"^ (?:(?:hai|है) )?{_NOT}(?! (?:to|toh|तो|mil[^ ]*|मिल[^ ]*|a[^ ]*|आ[^ ]*|pata|पता|dikh[^ ]*|दिख[^ ]*)) ")


def _is_denied(tokens: list, places: set) -> bool:
    before, after = " ".join(tokens[:min(places)]), " ".join(tokens[max(places) + 1:])
    inside = tokens[min(places):max(places) + 1]
    return "not" in inside or bool(_NOT_BEFORE_IT.search(f" {before} ") or _NOT_AFTER_IT.match(f" {after} "))


_NUMBER_AND_NAME = re.compile(r"^ ?[1-9]\d{0,3}[a-z]?(?:[/-]\w+)*(?: [^\W\d]+){1,4} ?$", re.IGNORECASE)


_QUOTED = re.compile(r"""(?<![\w'’])["“”„'‘’`]([^"“”„\n]{1,60}?)["“”'‘’`](?!\w)""")
_TAKE_AWAY = (r"(?:hata\w*|hta\w*|htao|nikal\w*|remove|delete|erase|हटा[^ ]*|निकाल[^ ]*|எடுத்து[^ ]*|எடுங்க[^ ]*|நீக்க[^ ]*|eduthu\w*|edunga|neek\w*)"
              r"(?: (?:do|dena|de|dijiye|kar do|karo|it|this|दो|दे|देना|दीजिए|போடுங்க|podunga))*")
_WHY_THERE = r"(?:why|kyu|kyun|kyon|q|kya|क्यों|क्यूं|क्यू|क्या|ஏன்|எதுக்கு|என்ன|yen|en|ethukku|edhukku|enna)"
_IS_WRONG = r"(?:(?:is |are |was |ye |yeh |तो |to )?(?:wrong|galat|glt|incorrect|गलत|ग़लत|தப்பு|தவறு|thappu|thapu|not needed|not required|nahi chahiye|nhi chahiye|नहीं चाहिए|வேண்டாம்|வேணாம்|vendam|venam))"
_OUT_BEFORE = re.compile(rf" (?:(?:remove|delete|erase|drop|without|take out|{_WHY_THERE}|what|whats|what is) (?:(?:is|this|that|the|did|have|you|u|ye|yeh|ये|यह|word|words|part|line|write|written|wrote|put|add|added|it|hai|h|है|aapne|apne|likha|likh|diya|लिखा|आपने|இது|idhu|ithu) ){{0,6}}"
                         r"|(?:you|u|they|aapne|apne|tumne|आपने|तुमने) (?:have |has |had )?(?:wrote|written|put|added|typed|likha|likh diya|dala|लिखा|लिख दिया|डाला) (?:hai |h |है |as )?)$")
_OUT_AFTER = re.compile(rf"^ (?:(?:ko|wala|wali|vala|word|words|part|line|bhi|is|ye|yeh|को|वाला|शब्द|भी|ये|னு|nu) )*(?:{_TAKE_AWAY}|{_WHY_THERE}|{_IS_WRONG})(?= )")
_IS_RIGHT = re.compile(r"^ (?:(?:is|was|hi|to|ही|तो) )*(?:correct|right|sahi|ok|okay|theek|thik|सही|ठीक|சரி|sari)(?= )")
_OUT_OF_IT = (re.compile(r"^ (?:(?:please|pls|plz|ok|no|and|just|so|also) )*(?:remove|delete|erase|take out) (?:(?:the|this|that|word|words|line|part) )*(?P<what>[^ |~]+(?: [^ |~]+){0,5}?)"
                         r"(?: (?:from|in|out of) .*| (?:please|pls|word|words|line|part|also|too))? $"),
              re.compile(rf"^ (?:.* (?:me|mein|main|m|se|from|में|से|மே|la|ல|லேர்ந்து|irundhu) (?:se |से )?)?(?:(?:wo|woh|vo|ye|yeh|bas|sirf|aur|वो|वह|ये|यह|बस|और|அந்த|இந்த|antha|andha|indha) )*(?P<what>[^ |~]+(?: [^ |~]+){{0,5}}?)"
                         rf"(?: (?:ko|wala|wali|word|bhi|को|वाला|शब्द|भी|னு|nu))* {_TAKE_AWAY} (?:(?:please|pls|plz|na|ji|yaar|bhai|प्लीज|ना|जी|भाई) )*$"))


def taken_out(words: Words) -> tuple[list[str], set[int]]:
    """What the customer wants out of the address we showed: 'remove "to thk"', 'why did you write "to thk"?', "12 Lake Road hatao".
    The places are those of quoted words and of what is said about them: none of that belongs to a new address."""
    tokens, found, places = words.text.split(), [], set()
    for match in _QUOTED.finditer(words.raw):
        inside = [place for place, (start, end) in enumerate(words.spans) if start < match.end(1) and end > match.start(1)]
        if not inside:
            continue
        before = _OUT_BEFORE.search(f" {' '.join(tokens[:inside[0]])} ")
        rest = f" {' '.join(tokens[inside[-1] + 1:])} "
        after = _OUT_AFTER.match(rest)
        if (before or after) and not _IS_RIGHT.match(rest):
            first = inside[0] - (len(before.group().split()) if before else 0)
            found.append(match.group(1).strip())
            places |= set(range(first, inside[-1] + 1 + (len(after.group().split()) if after else 0)))
    start = 0
    for clause in words.text.split("|"):
        size = len(clause.split())
        if not places & set(range(start, start + size)):
            match = next(filter(None, (pattern.search(f" {clause.strip()} ") for pattern in _OUT_OF_IT)), None)
            if match:
                first = start + len(f" {clause.strip()} "[:match.start("what")].split())
                found.append(_raw(words, list(range(first, first + len(match["what"].split())))))
        start += size + 1
    return found, places


_ONLY_THIS = re.compile(r" (?:only|just|sirf|bas|सिर्फ|केवल|बस|மட்டும்|mattum) (?:(?:itna|itna hi|this|this much|address|addr|pata|likho|likhna|write|put|इतना|इतना ही|पता|लिखो|लिखना|इतना लिखो|मकान|house|flat|no) )*(?:\| )?(?:[^ |~]+ )?\d")


def is_all_of_it(words: Words, address: Address, taken: list[str]) -> bool:
    """"Only 42 MG Road" is the whole address, so nothing of the old line stays. "Just flat 6" is a part of one."""
    named = sum(len(word) > 1 and not re.search(r"\d", word) for word in re.split(r"[\s,.-]+", address.line1)) > 1 and re.search(r"\d", address.line1)
    return bool(named and (taken or _ONLY_THIS.search(words.text)))


def without(line: str, unwanted: str) -> str:
    """The address line without these words. The line as it is if they do not stand in it."""
    there, gone = Words(line), Words(unwanted).left()
    tokens = [token for token in there.text.split()]
    kept = [place for place, token in enumerate(tokens) if token != "|"]
    for start in range(len(kept) - len(gone) + 1):
        places = kept[start:start + len(gone)]
        if gone and [tokens[place] for place in places] == gone:
            rest = there.raw[:there.spans[places[0]][0]].rstrip(" ,.-") + (", " if "|" in tokens[places[0] - 1:places[0]] + tokens[places[-1] + 1:places[-1] + 2] else " ")
            return re.sub(r"\s+", " ", rest + there.raw[there.spans[places[-1]][1]:].lstrip(" ,.-")).strip(" ,.-")
    return line


_JUST_A_HOUSE = re.compile(r"(?<= )(?:only|sirf|just|सिर्फ|केवल) \d+(?= [a-z] | \d| (?:[^ |~]+ ){0,3}?(?:road|rd|street|st|nagar|colony|lane|gali|main|cross|floor|sector|block|marg|salai|theru|रोड|नगर|गली|मार्ग|कॉलोनी|सेक्टर|தெரு|நகர்|ரோடு|சாலை|வீதி) )")


def prices(words: Words) -> set[int]:
    """The places of amounts. "Just 500" is one, "just 47 B, Gandhi Nagar" is not."""
    return words.places(MONEY) - words.places(_JUST_A_HOUSE)


# These help the courier to find the door, but they are not the street.
_HOW_TO_FIND_IT = re.compile(r"^ (?:(?:from|by|via|through|use|the|at) )*(?:(?:main|back|side|front|rear|east|west|north|south) )?gate(?: (?:no|number|num))?(?: (?:\d+|[a-d]))? $"
                             r"|^ ask (?:for|anyone|anybody|the|at|in|any|someone) | (?:ji|jee|sahab|saab|seth) (?:ka|ke|ki) (?:ghar|makan) $| (?:जी|साहब|सेठ) (?:का|के|की) (?:घर|मकान) $")
_ASK_THERE = re.compile(r"^ ask (?:for|anyone at|anybody at|someone at|at|in) .*(?:house|home|shop|store|office|gate|building|counter|reception|desk) $")
_FLAT_LEFT_OUT = re.compile(r" (?:flat|apartment|apt)(?: (?:number|no))? (?:(?:is|was|to|hi) )*(?:missing|not there|not mentioned|not written|not added|left out|nahi (?:hai|likha|dala|tha)|chhut gaya|chut gaya|reh gaya|miss ho gaya) ")


# Words of a sentence that stands beside an address: "it is expensive, Flat 5, Rose Villa", "barish ho rahi hai, Flat 5".
_SENTENCE = re.compile(r" (?:i|im|ive|we|you|your|is|are|was|were|am|has|have|had|will|be|been|hope|please|thank|thanks|god|nobody|noone|love|so|very|too|this|there|theres|nothing|birthday|gift|hurry|do|its|ordered|traffic|guard|watchman|security|"
                       r"tha|thi|hu|hun|band|hoon|raha|rahi|rahe|gaya|gayi|bahut|bohot|bhot|kisi|koi|bata|samajh|samjho|kiya|baccha|bacha|bache|kutta|barish|pareshan|pareshani|dusri|doosri|akela|akeli|kharab|biwi|bhagwan|rider|rahunga|rahungi|rahenge|rahegi|rahega|"
                       r"था|थी|थे|हूं|हूँ|रहा|रही|रहे|बहुत|किसी|कोई|बता|समझिए|समझो|किया|बच्चा|बच्चे|कुत्ता|बारिश|परेशान|परेशानी|दूसरी|अकेला|अकेली|खराब|रहूंगा|रहूंगी|रहेंगे|रहेगी|रहेगा|बंद|जन्मदिन|तोहफा|ज्यादा|गार्ड|राइडर|पत्नी|भगवान|नंबर|नाइट|"
                       r"நான்|எனக்கு|உங்க|ரொம்ப|யாரும்|இது|ரைடர்|ரைடர்கிட்ட|பிறந்தநாள்|டிராஃபிக்|மழை|குழந்தை|நாய்|சொல்லுங்க|மன்னிக்கணும்|ஓகேவா|செக்யூரிட்டி|நைட்|ஷிஃப்ட்|கிஃப்ட்|அவசரம்|தடவை|இருக்கும்|நம்பர்|(?:இருக்கு|இருக்கே|இருப்ப|இருந்த|பண்ணே|சொன்னே|கொடுக்க|செய்ய|அடிக்க)[^ |]*|"
                       r"nan|enakku|enaku|unga|romba|yarum|idhu|ithu|rider|mazhai|kuzhandhai|sollunga|purinjukonga|thadava|avasaram|velai|adhigam|(?:iruk+[aeiu]|irup+[aei]|irund|irunth|pan+en|son+en|kuduk+a|seiyal|adik+al|pesin)[^ |]*) ")
_TELLS_WHERE = re.compile(r" (?:live|lives|stay|stays|staying|reside|address|adress|building|society|name|named|called|area|locality|located|location|shifted|moved|(?:house|flat|home|office|shop|place) is|(?:it is|that is|its|thats)(?! (?:a|an|my|the|very|so|too|not|for|expensive|costly|urgent|important|raining|hot|late|ok|fine|good|bad|only) )|new|naya|nayi|नया|नई|"
                          r"naam|nam|नाम|pata|पता|एड्रेस|ghar(?! (?:pe|par|me|mein|mai) )|घर(?! (?:पर|पे|में) )|makan|मकान|(?:main|mai|hum|ham|मैं|हम) (?!akel|अकेल)(?:[^ |]+ )+?(?:reht|raht|रहत)[^ |]*|(?<!night )shift|(?<!नाइट )शिफ्ट|"
                          r"(?!hospital|office|velai|work|meeting|veetl|veli)[^ |]+ (?:la|le) iruk+[^ |]*|peru|per|பேர்|பேரு|அட்ரஸ்|முகவரி|mugavari|vilasam) ")
_UNIT_HERE = re.compile(r" (?=(?:flat|house|plot|door|shop|room|hno|h no|h|dno|फ्लैट|मकान|प्लॉट|பிளாட்|டோர்|kathavu|கதவு) (?:no |number |num |नंबर |நம்பர் |n )?[a-z]?\d)")


# Where the customer is now, and not where the parcel goes: "naan hospital la irukken".
_I_AM_AT = phrases("""/(?:nan |naan )?(?:hospital|aspathiri|office|work|velai|meeting|class|college|school)(?:la| la| le) iruk+[ei]n[^ |]*/, /(?:நான் )?(?:ஆஸ்பத்திரி|மருத்துவமனை|ஹாஸ்பிடல்|ஆபீஸ்|ஆஃபீஸ்|வேலை|மீட்டிங்|காலேஜ்|ஸ்கூல்)[^ |]* (?:ல )?இருக்கேன்/,
/(?:i am|im) (?:still |now |currently )?(?:at|in) (?:the |a )?(?:hospital|meeting|work|class|office)(?: (?:now|right now))?/, /(?:main |mai |abhi )+(?:hospital|office|meeting|kaam|college|school) (?:me|mein|pe|par) (?:hu|hun|hoon)/, /(?:मैं |अभी )+(?:अस्पताल|हॉस्पिटल|ऑफिस|मीटिंग|काम|कॉलेज|स्कूल) (?:में|पर|पे) (?:हूं|हूँ|हु)/""")


def _sentences_beside(words: Words) -> set[int]:
    """The places of whole sentences that name no place, in a message whose address stands in another part."""
    tokens, places, start = Words(words.raw).text.split(), set(), 0
    if len(tokens) != len(words.text.split()):
        return places
    parts = []
    for place, token in enumerate(tokens + ["|"]):
        if token == "|":
            text = " " + " ".join(tokens[start:place]) + " "
            unit, pincode = _UNIT_HERE.search(text), re.search(r" \d{6}(?= [^ ])", text)
            first = len(text[:unit.start()].split()) if unit else 0
            last = len(text[:pincode.end()].split()) if pincode else place - start
            parts += [(start + a, start + b) for a, b in ((0, first), (first, max(first, last)), (max(first, last), place - start)) if a < b]
            start = place + 1
    held = [" " + " ".join(tokens[first:last]) + " " for first, last in parts]
    if not any(re.search(r"\d", text) and PLACE.search(text) for text in held):
        return places
    for (first, last), text in zip(parts, held):
        if _SENTENCE.search(text) and not (_STARTS_OVER.search(text) or re.search(r"\d", text) or PLACE.search(text) or _AREA.search(text) or CITIES.search(text) or NAMES.search(text) or _TELLS_WHERE.search(text) or _split_landmark(words, tokens, list(range(first, last)), set())[1]):
            places |= set(range(first, last))
    return places


_A_BUILDING = r"(?:building|bldg|ghar|house|home|hostel|office|apartments?|society|बिल्डिंग|घर|मकान|हॉस्टल|ऑफिस|सोसायटी|பில்டிங்|வீட்டு?க்கு|வீட்டுக்கு|பில்டிங்குக்கு)"
_OUR_BUILDING = re.compile(rf"(?:(?P<before>below|under|behind|opposite|opp|next to|beside|in front of|near)(?: (?:the|our|my|this))? {_A_BUILDING}"
                           rf"|{_A_BUILDING}(?: (?:ke|के))? (?:neeche|niche|samne|saamne|peeche|piche|bagal me|bagal mein|paas|नीचे|सामने|पीछे|बगल में|पास|கீழ|கீழே|எதிர்ல|எதிரே|பின்னாடி|பக்கத்துல))", re.IGNORECASE)
_A_STREET = re.compile(r"(?i)road|street|nagar|colony|lane|gali|sector|layout|block|floor|flat|enclave|vihar|रोड|नगर|कॉलोनी|गली|सेक्टर|फ्लैट|தெரு|நகர்|ரோடு|சாலை|மாடி")


def read_address(words: Words, when: When, expecting: str = "") -> tuple[Address, set[int]]:
    """The address in the message and the places of its words. expecting: what we just asked for."""
    if beside := _sentences_beside(words):            # "not working" there denies no flat number
        words, said_all = Words(words.raw), words.text
        words.text = said_all
        words.hide(beside)
    tokens = words.text.split()
    capital = _capital_names(words, tokens)
    known = set().union(*(words.places(pattern) for pattern in _TALK)) | {place for place in capital if tokens[place] in spoken.SPOKEN}
    named = _in_a_name(words.text) | {place for place in capital & known if not PLACE.search(f" {tokens[place]} ") and not _SIGHT.search(f" {tokens[place]} ") and (
        {place - 1, place + 1} & capital or place + 1 < len(tokens) and (_SIGHT.search(f" {tokens[place + 1]} ") or PLACE.search(f" {tokens[place + 1]} ")))}
    tokens = [token.capitalize() if place in named and token != "main" else token for place, token in enumerate(tokens)]      # a capital letter: no list of talk knows it
    asked = expecting in ("address", "house")
    old = (_written_before(words.text) if asked else set()) | _pins_taken_back(words.text)
    pincode, used = _find_pincode(" " + " ".join("~" if place in old else token for place, token in enumerate(tokens)) + " ", tokens)
    denied = _denied_numbers(words.text)
    asked, used = asked or bool(denied) or words.has(NEW_ADDRESS), used | denied
    state, label = words.places(_STATE), words.places(_LABEL)
    cut = used - denied | when.places | words.places(_I_AM_AT) | words.places(PHONE) | prices(words) | words.places(_THAT_IS_IT) | words.places(_BLAME) | words.places(_BETWEEN_PARTS) | old
    cut = (cut | _ruled_out(tokens)) - named
    talk = set().union(*(words.places(pattern) for pattern in _TALK)) - _main_in_name(words, tokens) - words.places(NAMES) - named
    if pincode:                                       # "send it to my office, 4th floor, Tower B, 122002": the office is part of it
        talk -= words.places(_OFFICE)
    story, lead = words.places(STORY) - words.places(NAMES), words.places(LEAD)
    names = talk - words.places(w.OFF_TOPIC)          # "Annapoorna hotel", "cricket ground"
    streets, landmark, city, started, waiting, aside, where = [], "", "", False, False, set(), []
    chunks = _without_the_talk(words, tokens, _chunks(words, tokens, cut, denied), names)
    for number, chunk in enumerate(chunks):
        if landmark and _BESIDE_IT.match(_text(tokens, chunk)):
            landmark = f"{landmark}, {_raw(words, chunk[:-1] if tokens[chunk[-1]] in ('hai', 'h', 'है') else chunk)}"
            used = used | set(chunk)
            continue
        said = _text(tokens, chunk)
        if len(chunk) > 1 and (_TAKE_OUT.search(said) or _ABOUT_IT.search(said) and not re.search(r"\d", said) and not _split_landmark(words, tokens, chunk, names)[1]):
            aside, waiting = aside | set(chunk), False
            continue
        if _ASK_THERE.search(said) and not re.search(r"\d", said) and not landmark:
            landmark, used = _raw(words, chunk), used | set(chunk)
            continue
        rest, mark, mark_places = _split_landmark(words, tokens, chunk, names)
        if waiting and not mark and not _UNIT.match(_text(tokens, chunk).strip()):      # "landmark add karo: Shiv mandir"
            name = _strip_talk(tokens, chunk, names)
            rest, mark, mark_places = [], _raw(words, name) if name else "", set(name)
        elif mark and _is_denied(tokens, mark_places):    # not that landmark: the next words may name the right one
            mark, used, waiting = "", used | mark_places, True
            continue
        waiting = bool(mark_places) and not mark and max(mark_places) == chunk[-1]
        numbers = any(tokens[place][0].isdigit() for place in rest)
        if mark and not (asked or pincode or numbers or started) and "?" in words.raw[words.spans[chunk[-1]][1]:words.spans[chunk[-1]][1] + 2]:
            continue                                      # "any good dosa place near Churchgate?"
        if not numbers and (state & set(rest) or set(rest) <= label):
            rest = []
        if mark:
            town = CITIES.search(f" {plain(mark)} ")
            mark = mark if not town or town.start() < 2 or town.end() < len(plain(mark)) else mark.rsplit(" ", 1)[0]
            landmark = f"{landmark}, {mark}" if landmark and plain(mark) not in plain(landmark) else landmark or mark
            used = used | mark_places
        text = _text(tokens, rest)
        town = CITIES.search(text)
        if town and not text[town.end():].strip():        # a city at the end is not part of the street
            city, used = city or _raw(words, _places(text, town, rest)), used | set(_places(text, town, rest))
            rest = rest[:len(rest) - len(town.group().split())]
        rest = _strip_talk(tokens, _drop_story(tokens, _strip_talk(tokens, rest, talk), story, lead), talk)
        rest = _strip_talk(tokens, _without_sentence(tokens, rest), talk)
        rest = spoken.without_talk(tokens, rest, lambda place: _names_a_place(tokens, place))
        town = CITIES.search(_text(tokens, rest)) if rest else None
        if set(rest) <= label or town and town.group() == _text(tokens, rest).strip():      # "home is 400021", "the Mumbai one is 400021"
            rest = []
        if not rest or _COUNTED.search(_text(tokens, rest)):
            continue
        if len(rest) > 1 and not re.search(r"\d", _text(tokens, rest)) and _SPEAKS.search(_text(tokens, rest)):
            continue
        text = _text(tokens, rest)
        has_number = any(re.match(r"\d{1,4}(?!\d)", tokens[place]) for place in rest)
        following = [_text(tokens, later) for later in chunks[number + 1:]]
        before_unit = any(_UNIT.match(later.strip()) for later in following)            # "Rose Apartments, flat 301"
        unit_first = _LONE_NUMBER.match(text) and following and PLACE.search(following[0])   # "14, Palm Street"
        floor_first = _FLOOR.fullmatch(text.strip()) and any(PLACE.search(later) for later in following)        # "third floor, Sun Towers, MG Road"
        is_place = bool(PLACE.search(text)) and (has_number or started or bool(pincode or landmark or before_unit) or asked)
        area = expecting in ("pincode", "confirm") and town and rest     # "Peelamedu Coimbatore" while we talk about the address
        unknown_name = (area or (pincode or landmark) and asked) and not any(place in talk or tokens[place][0].isdigit() for place in rest)
        well_known = pincode and _NUMBER_AND_NAME.search(text) and not any(place in talk for place in rest)          # "9 Hill View, 411021"
        if started or is_place or floor_first or unknown_name or well_known or (has_number and (asked or unit_first or _BARE_UNIT.search(text))):
            started = True
            streets.append(_tidy(_raw(words, rest)))
            where.append(rest)
            used = used | set(rest)
    streets = _only_the_address(words, tokens, streets, where)
    if expecting in ("pincode", "confirm") and not (streets or landmark or pincode or city) and "?" not in words.raw:      # "SBI ATM" to "what is the pincode?"
        said = [place for place, token in enumerate(tokens) if token != "|" and place not in aside]
        name = _strip_talk(tokens, said, names)
        if 1 < len(name) < 5 and len(said) - len(name) < 3 and not set(name) & (cut | talk) and "~" not in _text(tokens, said) and _SIGHT.search(_text(tokens, name)):
            landmark, used = _raw(words, name), used | set(name)
        elif len(said) == len(name) and not set(name) & (cut | talk) and (len(name) == 1 and _AREA.search(_text(tokens, name)) or
                                                                          1 < len(name) < 5 and PLACE.search(_text(tokens, name))):       # "KK Nagar", "Gandhipuram"
            streets, used = [_tidy(_raw(words, name))], used | set(name)
    if streets or landmark or pincode:
        used = used | aside
    streets = _own_correction(words.text, streets) if len(streets) > 1 or streets and used else streets
    if streets and not (landmark or pincode or re.search(r"\d", " ".join(streets[1:]))) and _HOW_TO_FIND_IT.search(f" {Words(streets[0]).text.replace('|', ' ').strip()} "):
        landmark = re.sub(r"^(?:from|by|via|through|use) (?:the )?", "", ", ".join(streets), flags=re.IGNORECASE)      # "gate number 3 se aana"
        streets = []
    if len(streets) == 1 and _OUR_BUILDING.fullmatch(landmark) and len(streets[0].split()) < 6 and not re.search(r"\d", streets[0]) and not _A_STREET.search(streets[0]):
        first, second = (streets[0], landmark) if _OUR_BUILDING.fullmatch(landmark)["before"] else (landmark, streets[0])
        landmark, streets = f"{first} {second}", []                  # "there is a medical shop below the building" gives no new street
    if len(streets) == 1 and streets[0].isdigit() and _FLAT_LEFT_OUT.search(words.text):       # "flat number is missing, it's 402"
        streets = [f"Flat {streets[0]}"]
    line1 = ", ".join(street for place, street in enumerate(streets)      # "house number is 12. 12, Park Road" names it once
                      if not any(f"{later} ".lower().startswith(f"{street} ".lower()) for later in streets[place + 1:]))
    return Address(line1, landmark, "" if pincode[:3] in CITY_OF_PINCODE else city, pincode), used


# Words that say what kind of place it is, but not which one.
_KIND_OF_PLACE = re.compile(r"""(?:the|a|an|its|it|is|my|our|your|this|that|same|new|old|big|small|main|temporary|rented|own|only|side|upper|lower|corner|also|and|in|at|on|of|to|
    building|bldg|house|home|residence|bungalow|outhouse|hostel|pg|shop|shed|society|quarters?|staff|campus|floor|portion|place|layout|clinic|dispensary|apartment|flat|room|gate|address|area|colony|entrance|xerox|
    naya|nayi|naye|purana|purani|mera|meri|mere|hamara|hamari|humara|humari|apna|apni|ghar|makan|makaan|dukan|dukaan|upar|niche|neeche|bahar|andar|wala|wali|wale|vala|vali|vale|ke|ka|ki|ko|me|mein|main|pe|par|se|hai|h|hi|bhi|kamra|
    pudhu|puthu|pazhaya|veedu|kadai|maadi|madi|en|enga|namma|la|
    नया|नयी|नई|नए|पुराना|पुरानी|पुराने|मेरा|मेरी|मेरे|हमारा|हमारी|हमारे|अपना|अपनी|घर|मकान|दुकान|ऑफिस|ऑफ़िस|आफिस|हॉस्टल|बिल्डिंग|सोसायटी|सोसाइटी|कमरा|फ्लैट|फार्म|हाउस|रिसेप्शन|गेट|नंबर|पता|का|की|के|को|में|मे|पर|पे|से|है|वाला|वाली|वाले|ऊपर|नीचे|बाहर|अंदर|सामने|मालिक|
    புது|புதுசு|பழைய|என்|எங்க|நம்ம|வீடு|வீட்டு|வீட்ல|கடை|ஆபீஸ்|ஆஃபீஸ்|பில்டிங்|ஹாஸ்டல்|ரூம்|அறை|அட்ரஸ்|முகவரி|மாடி|மேல|மேலே|கீழ|கீழே|பக்கம்|தான்|ல)""", re.VERBOSE)
# A piece without a capital letter that still belongs to the address: "flat 12", "3rd floor", "b wing", "gandhi road".
_HOUSE_PART = re.compile(r"(?<![^ ])(?:flat|room|door|house|home|h|plot|shop|site|wing|block|tower|phase|sector|lane|gali|galli|cross|main|stage|gate|unit|quarter|qtr|villa|khasra|ward|building|bldg|no|number|floor)(?: (?:no|number))? ?[a-z]?-?\d"
                         r"|\d ?(?:st|nd|rd|th) (?:floor|cross|main|street|lane|stage|phase|block|sector|gali)|(?<![^ ])[a-z] (?:wing|block|tower)(?![^ ])|(?<![^ ])(?:floor|manzil|manjil|mala|madi)(?![^ ])"
                         r"|[^ ]{3,} (?:road|rd|street|st|lane|nagar|colony|marg|salai|theru|vihar|apartments?|residency|towers?|heights)(?![^ ])")


_CITY_ONLY = re.compile(r"^ *(?:(?:side|to|in|shifted|now|a|aa|me|mein|आ|में|की|तरफ|साइड|பக்கம்) +)*~ +(?:(?:side|to|in|a|aa|me|mein|gaye|gaya|आ|में|की|तरफ|साइड|பக்கம்) +)+$")      # "we moved to Delhi side"


_STOREY = re.compile(r"(?:floor|manzil|manjil|mala|maala|maadi|madi|wing|block|tower|मंजिल|मंज़िल|माला|तल|तल्ला|विंग|ब्लॉक|टावर|भूतल|மாடி|தளம்|விங்|பிளாக்|டவர்)")
_BY_THE_GATE = re.compile(r"(?:^| )(?:gate|gates|door|darwaza|गेट|दरवाजा|दरवाज़ा|கேட்|கதவு)$")
_STARTS_WITH_ROAD = re.compile(r"(?:road|gali|galli|street|lane|रोड|गली|सड़क|सडक|தெரு|ரோடு|சாலை)(?: |$)")


def _between(words: Words, places: list, best: list) -> bool:
    """The end of a sentence, or the pincode, stands between this piece and the address itself."""
    first, second = (places, best) if places[0] < best[0] else (best, places)
    gap = words.raw[words.spans[first[-1]][1]:words.spans[second[0]][0]]
    return bool(re.search(r"[.!?।\n](?:\s|$)|[.!?।]{2}", gap)) or first is best and bool(re.search(r"(?<!\d)[1-9]\d{2} ?\d{3}(?!\d)", gap))


def _only_the_address(words: Words, tokens: list, streets: list[str], where: list) -> list[str]:
    """Beside a full "14 Rose Street", a piece like "new building" or "society gate closes 10" is talk and no part of the address."""
    def written(places) -> list[str]:
        return [words.raw[slice(*words.spans[place])] for place in places]

    def names(places) -> int:                                # words with a capital letter
        return sum(word[0].isupper() and word[0].isascii() for word in written(places))

    def full(places) -> bool:
        text = _text(tokens, places).lower()
        return len(places) > 2 and bool(re.search(r"\d", text)) and bool(PLACE.search(text) or _AREA.search(text) or names(places) > 1)

    there = [number for number, places in enumerate(where) if not _CITY_ONLY.search(CITIES.sub(" ~ ", _text(tokens, places)))]
    streets, where = [streets[number] for number in there], [where[number] for number in there]
    whole = [places for places in where if full(places)]
    if len(streets) < 2 or not whole:
        return streets
    best = max(whole, key=lambda places: (names(places), len(places)))
    in_capitals = names(best) > 1 and any(word.isascii() and word.isalpha() and word.islower() for word in written(range(len(tokens))) if len(word) > 2)
    kept = []
    for street, places in zip(streets, where):
        text = _text(tokens, places).strip().lower()
        if places is not best:
            if all(_KIND_OF_PLACE.fullmatch(token.lower()) for token in text.split()):
                continue
            if _BY_THE_GATE.search(text):                    # "its the blue gate" helps the rider
                kept.append(street)
                continue
            behind = words.raw[words.spans[places[-1]][1]:].lstrip(" ")[:1]
            if re.fullmatch(r"\d{1,2}", text) and behind not in (",", ".", "/", "-", "\n", ""):      # "I told you 2 times"
                continue
            if not re.search(r"\d", text) and not _HOUSE_PART.search(text) and not _STOREY.search(text) and names(places) < 2:
                far = _between(words, places, best)
                known = PLACE.search(f" {text} ") or _AREA.search(f" {text} ") or CITIES.search(f" {text} ") or _BY_THE_GATE.search(text)
                if far and (not known or _STARTS_WITH_ROAD.match(text)):
                    continue                             # another sentence, or behind the pincode, and nothing in it names a place
            latin = all(word.isascii() for word in written(places))
            if in_capitals and latin and not names(places) and places is not where[0] and not _HOUSE_PART.search(text):
                continue
            if in_capitals and latin and not names(places) and not re.search(r"\d", text) and not _HOUSE_PART.search(text):
                continue
        kept.append(street)
    return kept


def _without_sentence(tokens: list[str], places: list[int]) -> list[int]:
    """Takes the talk away in front of an address and behind it: "vera veetuku maariten", "pay panren 3 Bharathi Salai"."""
    spoken = [SENTENCE.fullmatch(tokens[place]) is not None for place in places]
    if not any(spoken):
        return places
    names = [tokens[place][0].isdigit() or bool(PLACE.search(f" {tokens[place]} ") or _AREA.fullmatch(tokens[place])) for place in places]
    if not any(names):
        return []
    first, last = names.index(True), len(names) - names[::-1].index(True)
    start = max((number + 1 for number in range(first) if spoken[number]), default=0)
    while start and start < first and tokens[places[start]] in _LEFT_OVER and tokens[places[start + 1]] not in ("number", "no", "नंबर", "नम्बर", "நம்பர்", "எண்"):
        start += 1
    if any(spoken[last:]):
        return places[start:last]
    return places[start:]


def _names_a_place(tokens: list, place: int) -> bool:
    word, following = tokens[place], tokens[place + 1:place + 2]
    if len(word) == 1 and word.isascii() and following and following[0][0].isdigit():       # "A 9"
        return True
    return any(ch.isdigit() for ch in word) or bool(PLACE.search(f" {word} ") or _AREA.fullmatch(word))


_ONLY_LABELS = re.compile(r" (?:(?:மேல|மேலே|கீழ|கீழே|left|right|side|the|my|our|your|a|this|that|mera|meri|mere|hamara|apna|मेरा|मेरे|हमारा|என்|எங்க|en|enga|flat|house|home|ghar|hostel|pg|shop|dukan|building|bldg|society|road|street|gali|lane|area|block|floor|gate|room|villa|address|"
                          r"फ्लैट|घर|मकान|दुकान|बिल्डिंग|सोसायटी|गली|रोड|கடை|வீடு|ரூம்|தெரு|ரோடு|pe|par|me|la|mein|in|at|on|पे|पर|में|ல) )+$")


# One or two names and then "write that": an area said right behind the street.
_PUT_IT = re.compile(r"(?<=^ )(?:[^ \d|]{4,}|[^ \d|]{4,} [^ \d|]{4,})(?= (?:nu|nnu|endru|enru|னு|ன்னு|என்று|என) (?:pod|potu|maath|math|update|ezhud|podu|போடு|மாத்து|எழுது|அப்டேட்)[^ ]*(?: [^ ]+)? $)")


def _without_the_talk(words: Words, tokens: list, chunks: list[list[int]], names: set) -> list[list[int]]:
    """The pieces that can be a part of the address. Beside a piece with a number and a street, a piece out of a sentence needs a place name of its own."""
    def cut_out(part) -> bool:                           # words were taken away right beside it
        sides = tokens[part[0] - 1:part[0]] + tokens[part[-1] + 1:part[-1] + 2]
        return any(token != "|" and not re.fullmatch(r"\d{6}", token) for token in sides)

    split = [(part, len(parts) > 1 or part != chunk or any(tokens[place] in spoken.SPOKEN for place in chunk) or cut_out(part))
             for chunk in chunks for parts in [[chunk] if _POINTED.search(_text(tokens, chunk)) else spoken.parts(tokens, chunk)] for part in parts]
    if not any(re.search(r"\d", _text(tokens, part)) and PLACE.search(_text(tokens, part)) and len(part) > 2 for part, _ in split):
        return [part for part, _ in split]
    kept = []
    for part, in_talk in split:
        text = _text(tokens, part)
        if part[0] > 1 and tokens[part[0] - 1] == "|" and kept and part[0] - 2 == kept[-1][-1]:
            to_the_end = next((place for place in range(part[0], len(tokens)) if tokens[place] == "|"), len(tokens))
            put = _PUT_IT.search(_text(tokens, range(part[0], to_the_end)))
            if put:                                          # "No 4 Kamaraj Street, Velachery nu podunga"
                area = [part[0] + step for step in range(put.group().count(" ") + 1)]
                if not any(tokens[place] in spoken.SPOKEN for place in area):
                    kept.append(area)
                    continue
        if in_talk and not _split_landmark(words, tokens, part, names)[1] and not any(tokens[place] in spoken.ABOUT_THE_REST for place in part):
            bare = _ONLY_LABELS.fullmatch(text) or len(part) == 1 and re.fullmatch(r" \d{1,3}(?:-\d)? ", text)
            much_talk = sum(tokens[place] in spoken.SPOKEN for place in range(part[0], part[-1] + 1)) > 1
            if bare or not (re.search(r"\d(?! ?[.:] ?[0-5]\d )", re.sub(r" \d{1,2} \| [0-5]\d ", " ", text)) or PLACE.search(text) and not much_talk or _AREA.search(text) or CITIES.search(text) or NAMES.search(text) or _TELLS_WHERE.search(text) or _OFFICE.search(text)):
                continue
        kept.append(part)
    return kept


_LEFT_OVER = {"home", "ghar", "fine", "ok", "hai", "h", "me", "pe", "par", "la", "घर", "है", "में", "पे", "पर", "வீடு"}


_AREA = re.compile(r"(?<![^ ])[^ \d]{2,}(?:puram|palayam|pettai|nagar|wadi|ganj|halli|pally|pakkam|kuppam|gaon|garh|abad|புரம்|பாளையம்|பேட்டை|நகர்|பாக்கம்|குப்பம்|पुरम|गंज|नगर|वाड़ी|वाडी|गांव|बाद|पुर)(?![^ ])")

_KINDS = [re.compile(rf"(?<![^ ])(?:{kind})(?![^ ])") for kind in (
    "road|rd|street|st|str|strt|lane|marg|gali|galli|cross|theru|salai|veedhi|veethi|रोड|गली|मार्ग|स्ट्रीट|தெரு|சாலை|ரோடு|வீதி|ஸ்ட்ரீட்|ஸ்ட்ரீட்டு",
    "apartments?|apts?|towers?|heights|residency|society|soc|building|bldg|complex|mansion|अपार्टमेंट|सोसायटी|सोसाइटी|बिल्डिंग|टावर|அப்பார்ட்மென்ட்|டவர்ஸ்|டவர்",
    "nagar|colony|vihar|puram|layout|extension|extn|enclave|peth|नगर|कॉलोनी|विहार|पेठ|நகர்|காலனி|புரம்")]


def _kinds(part: str) -> set[int]:
    """What a part of an address names: 0 a street, 1 a building, 2 an area."""
    words = " ".join(plain(word) for word in part.replace(",", " ").split())
    return {kind for kind, names in enumerate(_KINDS) if names.search(words)} | ({2} if _AREA.fullmatch(words) else set())


_NUMBERED_STREET = re.compile(r"(?:(?<= )|^)(?:\d{1,2} ?(?:st|nd|rd|th) (?:cross|main|street|lane|road|block|phase|stage|avenue)|(?:lane|gali|galli|cross|main|sector|phase|ward|street|road|block|गली|सेक्टर|ब्लॉक|फेज|செக்டர்)(?: (?:no|number|नंबर))? \d+)(?=[ ,]|$)")


def _is_more_of_it(line1: str, part: str) -> bool:
    """"Gandhipuram" after "14 Bharathi Street", or "Gandhi Road" after "Flat 204, Sai Krupa Apartment"."""
    kinds = _kinds(part)
    if _NUMBERED_STREET.match(plain(part)) and re.search(r"\d", line1) and not (0 in _kinds(line1) or _NUMBERED_STREET.search(plain(line1))):
        return True                                       # "3rd cross road" after "14/2, Shanti Kunj"
    if re.search(r"\d", part) or not re.search(r"\d", line1) or not kinds:
        return False
    return kinds == {2} or not kinds & _kinds(line1)


def city_for(address: Address) -> str:
    """The city follows the pincode: the saved city is wrong whenever the pincode was wrong."""
    return CITY_OF_PINCODE.get(address.pincode[:3]) or address.city


def _is_a_street(line1: str) -> bool:
    """"H-12 Hauz Khas" has a number and names. "Flat 12" is only a number."""
    names = [word for word in plain(line1).replace(",", " ").split() if len(word) > 2 and not re.search(r"\d", word) and not _UNIT.match(f"{word} 1")]
    return bool(re.search(r"\d", line1)) and len(names) > 1


def merge(old: Address, new: Address, adding: bool = False, swap: tuple = (), whole: bool = False, theirs: bool = False) -> Address:
    """Adds what a new message says to what we already know. "No, flat 6" changes only the flat.
    adding: we only miss the pincode, so an area name is more of the same address and not a new one.
    theirs: the customer wrote the old address in this chat, so "Gandhipuram" goes behind the street they gave."""
    if whole:                                                          # "only 42 MG Road": nothing of the old line stays
        cleaned = new.line1 and plain(new.line1) != plain(old.line1) and plain(new.line1) in plain(old.line1)      # "why is there a 11? Only 42 MG Road": the landmark was fine
        old = Address("", old.landmark if cleaned else "", old.city, old.pincode)
    if new.pincode[:3] != old.pincode[:3] and new.pincode and old.pincode and _is_a_street(new.line1):      # another city: nothing of the old address stays
        old = Address("", "", "", new.pincode)
    if new.line1 and old.line1 and all(f" {plain(part).strip()} " in f" {plain(new.line1).replace(',', ' ').replace('|', ' ')} " for part in old.line1.split(",")):
        old = replace(old, line1="")                   # "B Block, Flat 301", and then the full address with both in it
    line1 = new.line1 or old.line1
    swapped = _swap_number(old.line1, new, swap)
    if swapped:
        line1 = swapped
    elif adding and new.line1 and old.line1 and not re.search(r"\d", new.line1):
        line1 = f"{old.line1}, {new.line1}"
    elif theirs and _is_more_of_it(old.line1, new.line1):
        parts = [part.strip() for part in old.line1.split(",")]
        if not any(plain(new.line1) in plain(part) for part in parts):
            parts = parts[:-1] if len(parts) > 1 and _kinds(parts[-1]) == _kinds(new.line1) == {2} else parts      # another area, not a second one
            line1 = ", ".join([*parts, new.line1])
    elif new.line1 and old.line1:
        first, _, rest = old.line1.partition(",")
        same_part = _swap_part(old.line1, new.line1) or _only_a_part(old.line1, new.line1)
        if _said_again(old.line1, new.line1):
            line1 = old.line1
        elif same_part:
            line1 = same_part
        elif _UNIT.match(new.line1):
            labelled = re.match(r"\D{3,}", new.line1)                  # "15" keeps the "door no" that stands before the old number
            line1 = f"{new.line1}, {rest.strip()}" if labelled and _UNIT.match(first.strip()) and rest else _swap_unit(old.line1, new.line1)
        elif (_UNIT.match(old.line1) or _numbers_only(old.line1)) and not re.search(r"\d", new.line1.split(",")[0]):
            line1 = f"{old.line1}, {new.line1}"
    landmark = new.landmark or old.landmark
    if f" {plain(new.landmark)} " in f" {plain(old.landmark)} ":     # "yes, near the temple" is still the Pillaiyar temple
        landmark = old.landmark
    merged = Address(line1, landmark, new.city or old.city, new.pincode or old.pincode)
    return Address(merged.line1, merged.landmark, city_for(merged), merged.pincode)


_PART = (r"floor|flr|sector|sec|block|wing|tower|phase|lane|gali|galli|cross|street|road|rd|nagar|colony|layout|building|apartments?|society|"
         r"मंजिल|मंज़िल|सेक्टर|ब्लॉक|टावर|फ्लोर|गली|रोड|नगर|कॉलोनी|மாடி|தெரு|நகர்|பிளாக்|ரோடு|சாலை|theru|madi")


def _swap_part(line1: str, part: str) -> str:
    """"4th floor" changes only the floor in "Flat 12, 3rd floor, Rose Apartments". Empty if there is no such part."""
    after = re.fullmatch(rf"({_PART})(?: ?(?:no|number|नंबर))?\.? ?-?([a-z]|\d+\w?)", part, re.IGNORECASE)      # "sector 15"
    if after:
        return _put(line1, rf"\b{after.group(1)}(?: ?(?:no|number|नंबर))?\.? ?-?(?:[a-z]|\d+\w?)(?!\w)", part)
    before = re.fullmatch(rf"((?:\d+(?:st|nd|rd|th)?|[^\W\d]\S*)) ({_PART})", part, re.IGNORECASE)              # "4th floor", "Gandhi nagar"
    if before and not before.group(1).isdigit():
        number = before.group(1)[0].isdigit() or len(before.group(1)) == 1
        return _put(line1, rf"(?<!\S){'(?:[0-9]+[a-z]*|[a-z]|ground|first|second|third|top)' if number else '[^ ,0-9]+'} {before.group(2)}(?!\w)", part)
    return ""


_PLACE_LABELS = set("""house flat plot door shop room no number h d hno dno makan ghar road rd street st lane gali galli cross main floor flr sector sec block
    wing tower phase building bldg फ्लैट मकान घर प्लॉट नंबर रोड गली मंजिल सेक्टर ब्लॉक टावर வீட்டு வீடு கதவு எண் நம்பர் ரோடு தெரு மாடி""".split())


def _numbers_only(line1: str) -> bool:
    """"House no 14, road no 3" has no name in it yet, so "Shivaji Nagar" comes after it and does not replace it."""
    words = re.findall(r"[^\s,.\-]+", line1.lower())
    return any(re.search(r"\d", word) for word in words) and all(re.search(r"\d", word) or word in _PLACE_LABELS or len(word) == 1 for word in words)


def _said_again(line1: str, part: str) -> bool:
    """"House 14, road no 3" repeats the start of "house no 14 road no 3, Shivaji Nagar". The area stays."""
    had, now = ([word for word in re.findall(r"\w+", plain(text)) if word not in ("no", "number", "नंबर")] for text in (line1, part))
    if re.search(r"\d", part) and f"{plain(line1)},".replace(" ", ",").startswith(f"{plain(part)},".replace(" ", ",")):
        return True                                                    # "B-17? write the house number", with B-17 in front already
    return len(now) > 2 and had[:len(now)] == now


def _only_a_part(line1: str, part: str) -> str:
    """"1st floor" is not a whole address: it goes in front of the street we know."""
    alone = re.fullmatch(rf"(?:\d+(?:st|nd|rd|th)?|ground|first|second|third|top|\w) ?(?:{_PART})|(?:{_PART}) ?\w{{1,3}}", part, re.IGNORECASE)
    return f"{part}, {line1}" if alone and not re.search(r"(?i)street|road|nagar|colony|society|apartment", part) else ""


def _put(line1: str, pattern: str, part: str) -> str:
    changed, count = re.subn(pattern, lambda _: part, line1, count=1, flags=re.IGNORECASE)
    return changed if count else ""


def _swap_unit(line1: str, unit: str) -> str:
    """"65" turns "house 56 Teachers Colony" into "house 65 Teachers Colony". "Flat 6" goes in front of "12 Lake Road"."""
    old, label = _LEADING_UNIT.match(line1), re.match(r"\D{3,}", unit)
    if not old or (label and not re.match(r"\D{3,}", old.group())):
        return f"{unit}, {line1}"
    kept = re.match(r"\D{3,}", old.group())
    if kept and unit[0].isalpha():                                     # "Flat B2" becomes "Flat B4", not "Flat BB4"
        kept = re.match(r".*?(?=(?<!\w)[A-Za-z][ -]?$|$)", kept.group())
    return (kept.group() if kept and not label else "") + unit + line1[old.end():]


def has_house(line1: str) -> bool:
    """Enough for a courier to find the door: a number, a named house or village, or a floor and the building."""
    named = re.search(r"villa|niva|niwa|bhav|bhaw|sadan|manzil|house|hostel|village|gaon|gram|shop|office|makan|kothi|गांव|मकान|भवन|निवास|दुकान|हॉस्टल|கிராம|விடுதி|கடை"
                      r"|(?:flat|house|door|plot|shop|room|unit)(?: no| number)? (?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b|(?:கதவு|வீட்டு|டோர்) (?:எண்|நம்பர்) \S+", line1, re.IGNORECASE)
    return len(line1.strip()) >= 5 and bool(re.search(r"\d", line1) or named or _FLOOR_FIRST.search(line1))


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
        match = _SHORT_PIN.search(text) or _FOUR_DIGITS.search(text)
        before = text[:match.start() + 1] if match else ""
        if match and (len(match.group(1)) > 4 or CITIES.search(before) or before.endswith("| ") and PLACE.search(before) and re.search(r" \d", before)):
            best, places = match.group(1), {text.count(" ", 0, match.start())}
    cue = re.compile(rf"(?<= ){PIN_CUE}(?= )")
    for match in cue.finditer(text):
        first, last = text.count(" ", 0, match.start()) - 1, text.count(" ", 0, match.end()) - 1
        if best and last < min(places) <= last + 8 and "|" not in tokens[last:min(places)]:
            last = min(places) - 1                     # "pincode six lakh twenty, that is 600020"
        places.update(range(first, last + 1))
    return best, places


def _written_before(text: str) -> set[int]:
    """"Room 12, Fort 400021 h... wait, full address: Room 12, Shanti Niwas, Fort 400021": only the second try counts."""
    pins, only_the_pin = list(_ALONE.finditer(text)), [match.span() for match in _PIN_AGAIN.finditer(text)]
    for match in _STARTS_OVER.finditer(text):
        if any(start < match.start() < end for start, end in only_the_pin):      # "600021 sorry 600020": the street before it stays
            continue
        if any(pin.end() <= match.start() + 1 for pin in pins) and any(pin.start() >= match.end() - 1 for pin in pins):
            return set(range(text.count(" ", 0, match.end() - 1)))
    return set()


# Words of ordinary talk that are part of a name here: "amman temple", "Air India", "Old No 8", "12th main".
_IN_A_NAME = re.compile(r"(?<= )(?:amman(?= (?:temple|kovil|koil|kovl|street|st|nagar|statue|arch|koyil))|(?<=air )india|(?<=bank of )india|(?<=gateway of )india|an(?= college)|qr(?= (?:\| )?no\b)|(?:old|new)(?= (?:no|number|door|flat|house) (?:\| )?\d)"
                        r"|nala(?= (?:road|rd|street|para|wadi))|(?<=\d (?:st|nd|rd|th) )main|(?<=\d(?:st|nd|rd|th) )main|ganapathy|ganapathi|ganpati(?= (?:mandir|temple|nagar|chowk|road|peth))|அம்மன்(?= (?:கோவில்|கோயில்|டீ))|"
                        r"(?:दूसरा|पहला|तीसरा|चौथा)(?= (?:माला|मंजिल|मंज़िल|तल्ला|तल|फ्लोर)))(?= )")


# Often written with a capital letter, and still no name.
_NO_NAME = re.compile(r"(?:i|im|ill|its|address|adress|add|pin|pincode|pls|please|landmark|near|opp|opposite|behind|beside|next|delivery|deliver|send|bring|my|our|the|a|an|is|and|but|cod|cash|otp|stop|yes|no|not|ok|okay|sir|madam|mam|bhaiya|ji|"
                      r"today|tomorrow|morning|evening|afternoon|night|noon|sunday|monday|tuesday|wednesday|thursday|friday|saturday|sun|mon|tue|wed|thu|fri|sat|january|february|december|jan|feb|dec|am|pm|call|phone|upi|courier|parcel|order|"
                      r"name|number|kindly|namaste|hello|hi|dear|thanks|thank|new address|correct|wrong|old|rto|qr|dellivery|flipkart|amazon|main|me|mera|ghar|hai|ke|ka|ki|pe|par|se)")


def _capital_names(words: Words, tokens: list) -> set[int]:
    """Words with a capital letter in the middle of a sentence of small letters: "opp Status restaurant", "Kumar Cycle Works 4 Gandhiji Road"."""
    raw = [words.raw[slice(*words.spans[place])] if token != "|" else "|" for place, token in enumerate(tokens)]
    small = sum(len(word) > 2 and word.isascii() and word.isalpha() and word.islower() for word in raw)
    large = {place for place, word in enumerate(raw) if len(word) > 1 and word.isascii() and word[0].isupper()}
    if small < 3 or small * 2 < len(large) or any(raw[place].isupper() and len(raw[place]) > 4 for place in large):
        return set()
    first = {place for place in large if not (before := words.raw[:words.spans[place][0]].rstrip()) or before[-1] in ".!?\n:;" or not (before[-1].isalnum() or before[-1] in ",-/&)")}
    return {place for place in large if not _NO_NAME.fullmatch(tokens[place]) and (place not in first or place + 1 in large - first and place + 2 in large | {
        number for number, word in enumerate(raw) if word[0].isdigit()} and tokens[place] not in spoken.SPOKEN)}


def _in_a_name(text: str) -> set[int]:
    if not re.search(r"\d", text):
        return set()
    return {place for match in _IN_A_NAME.finditer(text) for place in [text.count(" ", 0, match.start()) - 1]}


_NEGATION = {"nahi", "nahin", "nhi", "nai", "illa", "illai", "ila", "illenga", "illinga", "illa", "no", "இல்ல", "இல்லை", "இல்லங்க", "இல்லைங்க", "नहीं", "नही"}
_NOT_A_PLACE = {"lift", "gate", "guard", "watchman", "landmark", "number", "board", "bell", "parking", "light", "name", "flat", "house", "ghar", "veedu", "floor", "security", "लिफ्ट", "गेट", "गार्ड", "घर", "लैंडमार्क", "லிப்ட்", "வீடு", "லிஃப்ட்"}


def _ruled_out(tokens: list) -> set[int]:
    """Places of a name the customer rules out while they give the right one: "not Tower 1", "Nancy Homes nahi, Rohan Nilay", "Egmore illa Adyar"."""
    out, clauses, clause = set(), [], []
    for place, token in enumerate(tokens + ["|"]):
        if token != "|":
            clause.append(place)
        elif clause:
            clauses.append(clause)
            clause = []

    def is_main(clause) -> bool:
        text = _text(tokens, clause)
        return len(clause) > 2 and bool(re.search(r"\d", text) and (PLACE.search(text) or _AREA.search(text)))

    for clause in clauses:
        said = [tokens[place] for place in clause]
        for spot in range(1, len(said) - 1):               # one name against another, in the middle
            before, after = said[spot - 1], said[spot + 1]
            if said[spot] in _NEGATION - {"no", "nai"} and before.isalpha() and after.isalpha() and len(before) > 3 and len(after) > 3 and not {before, after} & (spoken.SPOKEN | _NOT_A_PLACE):
                out |= {clause[spot - 1], clause[spot]}
        if not any(is_main(other) for other in clauses if other is not clause):
            continue
        while said and said[-1] in ("hai", "h", "है", "anna", "sir", "bhai", "ji"):
            said = said[:-1]
        text = " " + " ".join(said) + " "
        names_a_place = PLACE.search(text) or _AREA.search(text)
        if len(said) > 2 and said[-1] in _NEGATION and not said[-2][0].isdigit() and said[-2] not in spoken.SPOKEN | _NOT_A_PLACE and names_a_place:
            out |= set(clause)
        elif 1 < len(said) < 5 and said[0] == "not" and names_a_place or re.search(r" no no (?:that|its|it|thats) (?:is )?wrong $", text):
            out |= set(clause)
    return out


def _main_in_name(words: Words, tokens: list) -> set[int]:
    """The "Main" in "Green Park Main", which is Hindi for "I" or "in" when written small. And the "KK" of "KK Nagar", which is also an "ok"."""
    initials = {place for place, token in enumerate(tokens[:-1]) if token == "kk" and tokens[place + 1] in _STREETS}
    return initials | {place for place, token in enumerate(tokens) if token == "main" and place and words.raw[words.spans[place][0]] == "M"
            and (words.raw[words.spans[place - 1][0]].isupper() or tokens[place - 1] in ("st", "nd", "rd", "th"))}


# "pin 110061.. sorry typo, it's 110016": the first pincode and the words of the correction are not part of the address.
_PIN_AGAIN = re.compile(r"(?<! not) [1-9]\d{5} (?:[|] )*(?:(?:no|not that|nahi|nahin|nhi|nai|sorry|sry|soory|oops|typo|wait|its|it|is|i mean|mean|matlab|are|arey|arrey|arre|ary|correct|correction|actually|galti|galat|se|likh|likha|gaya|diya|"
                        r"galti se|ruko|sahi|hai|ye|yeh|नहीं|नही|सॉरी|अरे|मतलब|गलती|गलत|से|लिख|गया|दिया|सही|है|रुको|illa|illai|ila|thappu|thappa|இல்ல|இல்லை|சாரி|தப்பு|தப்பா|ஸாரி|அடடா|pincode|pin|code|the|oh|ohh|ooh|uff|my|mistake|bad|to|with|but|was|wrong|incorrect|glt|right|one|should|be|actual|instead) |[|] )+(?=[1-9]\d{5} )")
# The second of two is the wrong one: "400021 not 400013", "400021 hai, 400013 nahi", "400021 (it was 400013)".
_SECOND_PIN_WRONG = re.compile(rf"(?<= [1-9]\d{{5}} )(?:(?:\| )?(?:(?:and|but|so|is|hai|है|right|correct|sahi|सही) |\| )*(?:not|instead of|in place of|rather than) (?:(?:the|pin|pincode) )*[1-9]\d{{5}}"
                               rf"|(?:[^ |\d]+ ){{0,3}}(?:\| )?(?:[^ |\d]+ ){{0,3}}(?:was|tha) (?:(?:the|pin|pincode) )*[1-9]\d{{5}}"
                               rf"|(?:(?:hai|है|is|right|correct|sahi|सही|ok|the|and|aur|और) |\| )*[1-9]\d{{5}} (?:(?:is|was|the|wala|वाला|hai|है) )*(?:{_NOT}|not|galat|glt|wrong|incorrect|गलत|thappu|thappa|தப்பு|தவறு)(?: (?:hai|है|tha|था))?(?= [|]| $))(?= )")


def _pins_taken_back(text: str) -> set[int]:
    second = {place for match in _SECOND_PIN_WRONG.finditer(text)
              for place in range(text.count(" ", 0, match.start()) - 1, text.count(" ", 0, match.end()))}
    text = f" {' '.join('~' if place in second else token for place, token in enumerate(text.split()))} "
    return second | {place for match in _PIN_AGAIN.finditer(text)
                     for place in range(text.count(" ", 0, match.start()), text.count(" ", 0, match.end() - 1))}


_OWN = r"(?:[a-z][ -]?)?\d{1,4}(?:[/-]\d{1,4})?[a-z]?"
_SLIP = (r"(?:(?:was |is |to |toh |तो |wala |वाला )*(?:galti se|galt se|by mistake|mistakenly|galat|glt|wrong|a typo|typo|गलती से|गलत|தப்பா|தப்பு|தவறா|thappa|thapa|thapu)"
         r"(?: (?:likh|type|typ|bol|bhej|de|di|ho|gaya|gya|gayi|tha|hai|h|लिख|टाइप|बोल|भेज|दिया|दी|गया|था|है|போட்|சொல்|டைப்|அடிச்|எழுத|pot|sol|adich|ezhudh)[^ |]*)*)")
_NAME_IT = r"(?:(?:its|it is|is|sahi|correct|right|actual|actually|asli|flat|house|door|plot|shop|room|number|no|makan|ghar|सही|असली|नंबर|फ्लैट|मकान|सरी|சரியான|பிளாட்|நம்பர்) )*"
_SLIPPED = (re.compile(r"(?<= )(?P<right>\d{1,4} ?[a-z]) (?:\| )?(?P<slip>not (?P<wrong>[a-z]))(?= (?:\||$))"),                                                        # "47 B, not A"
            re.compile(rf"(?<= )(?P<right>{_OWN}) (?:(?:hai|h|he|is|it is|है|dhan|than|தான்) )?(?:\| )?(?:and |aur |और )?(?P<slip>(?P<wrong>{_OWN}) {_SLIP})(?= )"),      # "201 hai, 210 galti se likha"
            re.compile(rf"(?<= )(?P<slip>(?P<wrong>{_OWN}) {_SLIP}) (?:\| )?{_NAME_IT}(?P<right>{_OWN})(?= )"))                                                          # "210 galat hai, 201"
# "Flat 210 Lotus Residency, Kondapur. Sorry, 201"
_SORRY = (r"(?<= )(?:sorry|sry|soory|oops|typo|wait|ruko|no no|nahi nahi|nahin nahin|nhi nhi|i mean|i meant|matlab|mera matlab|correction|"
          r"सॉरी|रुको|नहीं नहीं|मतलब|சாரி|ஸாரி|இல்ல இல்ல|illa illa) (?:\| )?")
_SECOND_TRY = re.compile(rf"{_SORRY}{_NAME_IT}(?P<right>{_OWN})(?= (?:(?:hai|h|है|dhan|than|தான்) )?(?:\||$))")
_SECOND_PART = re.compile(rf"{_SORRY}{_NAME_IT}(?P<part>\d+ ?(?:st|nd|rd|th) (?:{_PART})|(?:tower|wing|block|sector|phase|lane|gali|road) (?:no )?(?:[a-z]|\d{{1,3}}))(?= )")


def _own_correction(text: str, streets: list) -> list:
    """"Flat 210 Lotus Residency, Kondapur, sorry 201": the last number goes where the first one stands."""
    part = _SECOND_PART.search(text)                                   # "3rd floor ... sorry 4th floor"
    if part:
        said = [street for street in streets if plain(street).replace(" ", "") == part["part"].replace(" ", "")]
        rest = ", ".join(street for street in streets if street not in said)
        fixed = _swap_part(rest, said[0]) if said and rest else ""
        return [fixed] if fixed else streets
    swap, again = number_swap(text), _SECOND_TRY.search(text)
    if not swap and again:
        before = re.search(rf"(?<= )(?:[a-z] )?{_OWN}(?= )", text[:again.start()])
        swap = (before.group().replace(" ", ""), again["right"].replace(" ", "")) if before else ()
    if not swap or swap[0] == swap[1]:
        return streets
    swap = tuple(re.sub(r"(?<=^[a-z])-", "", number) for number in swap)
    alone = [re.sub(r"(?<=^[a-z])-", "", re.sub(rf"^{_NAME_IT}", "", f"{plain(street)} ").replace(" ", "")) for street in streets]
    kept = [street for place, (street, number) in enumerate(zip(streets, alone)) if number not in swap or number == swap[0] and swap[0] not in alone[:place] and place == 0]
    fixed = _swap_number(", ".join(kept), Address(swap[1]), swap)
    return [fixed] if fixed else streets


def number_swap(text: str) -> tuple:
    """("88", "89") for "89, not 88": the wrong number and the right one."""
    for pattern in _NOT_THAT_PART:                                    # "2nd cross nahi, 12th cross", "tower B, not A", "B nahi D-12"
        match = pattern.search(text)
        if match:
            return _parts(**match.groupdict())
    for pattern in _SLIPPED:
        match = pattern.search(text)
        if match:
            wrong, right = match["wrong"].replace(" ", ""), match["right"].replace(" ", "")
            return (right[:-1] + wrong if wrong.isalpha() else wrong), right
    for pattern in _NOT_THAT_NUMBER:
        match = pattern.search(text)
        if match:
            beside = text[match.start():match.start(1)] or text[match.end(1):]
            lettered = [re.search(r"(?<= )[a-z][ -]?\d+(?= )", f" {part} ") for part in (match.group(1), beside)]             # "B2, not B4"
            if all(lettered):
                return tuple(found.group().replace(" ", "") for found in lettered)
            wrong, right = (re.search(r"(?<= )\d+(?:[/-]\d+)?(?: ?[a-z](?= ))?", f" {part} ") for part in (match.group(1), beside))
            return (wrong.group().replace(" ", ""), right.group().replace(" ", "")) if wrong and right else ()
    return ()


def _parts(wrong: str, right: str, unit: str = "", after: str = "") -> tuple:
    """The wrong part and the right part as they stand in an address: ("2nd cross", "12th cross")."""
    wrong, right = wrong.replace(" ", ""), right.replace(" ", "")
    if unit:
        return f"{unit} {wrong}", f"{unit} {right}"
    if after:
        return f"{wrong} {after}", f"{right} {after}"
    return wrong + re.sub(r"^[a-z]", "", right), right                 # "B, not D-12" is about B-12


def _swap_number(line1: str, new: Address, swap: tuple) -> str:
    """The old street with the right number in it. Empty if the message names another street or the wrong number is not there."""
    others = [word for word in re.findall(r"[^\W\d]{3,}", new.line1.lower()) if word not in _LABELS and word not in line1.lower()]
    if not swap or others or not (new.line1 or " " in swap[0]):
        return ""
    wrong, right = swap
    before = r"(?:\d+[/-])?" if "/" in right and "/" not in wrong else ""             # "5/23, not 22"
    if " " in wrong:                                                                  # a cross, a floor, a tower: only the number changes
        old, unit = sorted(wrong.split(), key=_PART_UNITS.__contains__)
        number = next(word for word in right.split() if word != unit)
        number = number.upper() if len(number) == 1 else number
        near = rf"(?<![\w/]){old}(?= {unit}\b)" if wrong.startswith(old) else rf"(?<=\b{unit} ){old}(?![\w/])"
        fixed = re.sub(near, number, line1, count=1, flags=re.IGNORECASE)
        return fixed if fixed != line1 else ""
    pattern = rf"(?<![^\W_]){before}{re.sub(r'(?<=[0-9])(?=[a-z])|(?<=[a-z])-?(?=[0-9])', '[ -]?', wrong)}(?![\w/])"
    gap = re.search(r"(?<=[a-z])[ -](?=\d)", (re.search(pattern, line1, re.IGNORECASE) or [""])[0], re.IGNORECASE)       # "B-12" becomes "D-12", not "D12"
    right = re.sub(r"(?<=^[a-z])(?=\d)", gap.group() if gap else "", right)
    behind = re.search(r"(?<=\d)[ -](?=[a-z])", (re.search(pattern, line1, re.IGNORECASE) or [""])[0], re.IGNORECASE)    # "47 A" becomes "47 B"
    right = re.sub(r"(?<=\d)(?=[a-z]$)", behind.group() if behind else "", right)
    fixed = re.sub(pattern, right.upper(), line1, count=1, flags=re.IGNORECASE)
    return fixed if fixed != line1 else ""


_LABELS = {"not", "but", "its", "nahi", "nahin", "नहीं", "இல்ல", "இல்லை", "flat", "house", "door", "plot", "shop", "room", "number", "makan", "ghar", "veetu", "kathavu", "फ्लैट", "मकान", "घर", "नंबर", "கதவு", "வீட்டு", "வீடு", "எண்", "நம்பர்", "பிளாட்"}


def _denied_numbers(text: str) -> set[int]:
    """Places of a house number the customer rules out: the "12B" in "12C, not 12B"."""
    found = [match.span("slip") for pattern in _SLIPPED for match in pattern.finditer(text)] or [
        match.span(1) for pattern in _NOT_THAT_NUMBER for match in pattern.finditer(text)]
    return {place for start, end in found[:1] for place in range(text.count(" ", 0, start) - 1, text.count(" ", 0, end))}


_MIXED_DIGITS = re.compile(rf"(?<= )(?:(?:\d{{1,5}}|{'|'.join(_DIGIT)}) ){{1,5}}(?:\d{{1,5}}|{'|'.join(_DIGIT)})(?= )")


def _six_digits(match) -> str:
    """"800 0 one two" is 800012. Figures alone ("12 34 56") stay as they are."""
    tokens = match.group().split()
    digits = "".join(_DIGIT.get(token, token) for token in tokens)
    if len(digits) != 6 or digits[0] == "0" or len(tokens) == 6 or all(token.isdigit() for token in tokens):
        return match.group()
    return digits + " _" * (len(tokens) - 1)


# How people say the first half of a pincode: "five sixty 038", "chhe sau 020", "ஐந்நூத்தி அறுபது 038".
_SAID_FIRST_HALF = {" ".join(map(plain, said.split())): first for first, words_for in {
    "110": "one ten, ek sau das, एक सौ दस, நூத்தி பத்து, நூற்றி பத்து, nuthi pathu",
    "226": "two twenty six, do sau chabbis, do sau chhabbis, दो सौ छब्बीस, இருநூத்தி இருபத்தாறு, இருநூற்றி இருபத்தி ஆறு, irunuthi irubathi aru",
    "400": "four hundred, char sau, चार सौ, நானூறு, நாநூறு, nanuru, nanooru",
    "411": "four eleven, char sau gyarah, चार सौ ग्यारह, நானூத்தி பதினொன்னு, நானூத்தி பதினொண்ணு, நானூற்றி பதினொன்று, nanuthi pathinonu",
    "500": "five hundred, panch sau, पांच सौ, ஐநூறு, ஐந்நூறு, அஞ்சுநூறு, ainuru, ainooru, anjunuru",
    "560": "five sixty, panch sau sath, पांच सौ साठ, ஐநூத்தி அறுபது, ஐந்நூத்தி அறுபது, ஐநூற்றி அறுபது, ஐந்நூற்று அறுபது, ainuthi arubathu, ainoothi arubathu",
    "600": "six hundred, chhe sau, che sau, छह सौ, छः सौ, छे सौ, அறுநூறு, ஆறுநூறு, arunuru, arunooru",
    "641": "six forty one, chhe sau iktalis, che sau iktalis, छह सौ इकतालीस, அறுநூத்தி நாப்பத்தொண்ணு, அறுநூத்தி நாப்பத்தி ஒண்ணு, அறுநூற்று நாற்பத்தொன்று, arunuthi napathonnu",
    "800": "eight hundred, ath sau, आठ सौ, எண்ணூறு, எட்டுநூறு, ennuru, ennooru"}.items() for said in words_for.split(",")}
_FIRST_HALF = re.compile(rf"(?<= )({'|'.join(sorted(_SAID_FIRST_HALF, key=len, reverse=True))}) (\d{{3}}|(?:(?:\d|{'|'.join(_DIGIT)}) ){{2}}(?:\d|{'|'.join(_DIGIT)}))(?= )")


def _digits_from_words(text: str) -> str:
    """"four one one zero two one" becomes "4 1 1 0 2 1". Only runs of four or more, so "do" and "one" stay words."""
    def joined(match) -> str:
        last = "".join(_DIGIT.get(token, token) for token in match.group(2).split())
        return _SAID_FIRST_HALF[match.group(1)] + last + " _" * (len(match.group().split()) - 1)

    text = _MIXED_DIGITS.sub(_six_digits, _FIRST_HALF.sub(joined, text))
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


def _chunks(words: Words, tokens: list, cut: set[int], denied: set[int]) -> list[list[int]]:
    chunks, chunk = [], []
    for place, token in enumerate(tokens):
        if place in denied:                            # "door no 5 illa 15" is "door no 15"
            continue
        if token == "|" and set(_raw(words, [place]).strip()) == {"."} and place and (len(tokens[place - 1]) == 1 and not (tokens[place - 1] == "h" and tokens[place + 1:place + 2] and not re.match(r"no$|\d", tokens[place + 1])) or tokens[place - 1] in ("no", "st", "dr", "rd", "hno", "apt", "opp", "nr")):
            continue                                   # "H. No. 14" is one piece
        if token in ("|", "~") or place in cut:
            chunks.append(chunk)
            chunk = []
        else:
            chunk.append(place)
    return [chunk for chunk in chunks + [chunk] if chunk]


_PEOPLE = {"courier", "kuriyar", "rider", "ridar", "aal", "aalu", "anna", "annan", "paiyan", "payyan", "driver", "aapke", "apke", "tumhare", "ungaloda", "avar", "avan", "avanga", "wala", "wali", "कूरियर", "कुरियर", "आपके", "उनके", "वाला", "கூரியர்", "குரியர்", "ஆள்", "ஆளு", "அண்ணா", "அவர்", "அவங்க", "பையன்",
           "bande", "banday", "bandhe", "ladke", "ladka", "larke", "rider", "raider", "driver", "boy", "aadmi", "admi", "agent", "bhai", "unke", "inke", "sabke", "kisi", "wale",
           "बंदे", "बन्दे", "लड़के", "राइडर", "ड्राइवर", "आदमी", "एजेंट", "बॉय", "भाई", "किसी", "वाले", "ரைடர்", "டிரைவர்"}


_ENDS_A_STREET = {"tola", "toli", "tolla", "mohalla", "residency", "टोला", "टोली", "रेजीडेंसी", "रेजिडेंसी", "नगर", "कॉलोनी", "एन्क्लेव", "அபார்ட்மெண்ட்", "அபார்ட்மென்ட்"}


_TIME_WORDS = {"time", "neram", "samay", "waqt", "baje", "mani", "நேரம்", "டைம்", "மணி", "समय", "टाइम", "वक्त", "बजे"}
_LANE = re.compile(r" (?:gali|galli|lane|street|road|गली|लेन|रोड) ?$")


def _split_landmark(words: Words, tokens: list, chunk: list, talk: set) -> tuple[list, str, set]:
    """Cuts "near X" or "X ke paas" out of a chunk. "Opposite" and "behind" stay in the landmark: they matter."""
    text = _text(tokens, chunk)
    last = LANDMARK_LAST.search(text)
    if last:
        cue = _places(text, last, chunk)
        name = _strip_talk(tokens, chunk[:chunk.index(cue[0])], talk)
        if name and _SIGHT.search(_text(tokens, name)) and not any(ch.isdigit() for ch in _text(tokens, name)):
            return [], _raw(words, name), set(cue + name)
    for pattern, keep in ((NEAR_BEFORE, False), (FACING_BEFORE, True)):
        match = pattern.search(text)
        if match:
            cue = _places(text, match, chunk)
            name = _strip_talk(tokens, chunk[chunk.index(cue[-1]) + 1:], talk)
            if len(name) > 1:
                name = spoken.name_only(tokens, name)
            if name:
                return chunk[:chunk.index(cue[0])], _raw(words, (cue if keep else []) + name), set(cue + name)
            if not re.search("mark|मार्क|மார்க்|அடையாள", match.group()) and (pattern is NEAR_BEFORE or chunk[0] != cue[0]):
                continue
            return chunk[:chunk.index(cue[0])], "", set(chunk[chunk.index(cue[0]):])        # "landmark, if you want one: SBI ATM"
    for pattern, keep in ((FACING_AFTER, True), (NEAR_AFTER, False), (FACING_LAST, True)):
        match = pattern.search(text)
        if match:
            cue = _places(text, match, chunk)
            before = chunk[:chunk.index(cue[0])]
            if _GOING.match(_text(tokens, range(cue[-1] + 1, min(cue[-1] + 2, len(tokens))))) or before and tokens[before[-1]] in _TIME_WORDS:
                continue                               # "doctor ke paas jana hai", "past lunch time"
            start = 0                                  # the landmark starts after the last street word or number
            for index, place in enumerate(before[:-1]):    # the word right before "ke paas" always belongs to the landmark
                if any(ch.isdigit() for ch in tokens[place]) or PLACE.search(f" {tokens[place]} ") or tokens[place] in _ENDS_A_STREET and index < len(before) - 2:
                    start = min(index + (2 if tokens[place] in ("gram", "ग्राम") else 1), len(before) - 1)
            if start and _LANE.search(match.group()) and tokens[before[start - 1]][0].isdigit() and (PLACE.search(f" {tokens[before[-1]]} ") or tokens[before[-1]] in ("सलाई", "सालै")):
                return chunk, "", set()                # "56 Anna Salai ke paas wali gali" is the street itself
            name = _strip_talk(tokens, before[start:], talk)
            if pointed := _POINTED_AT_TA.search(_text(tokens, name)):                         # "amman kovil irukku la adhuku pakkathula"
                name = name[:-len(pointed.group().split())]
            if name and not (pattern is NEAR_AFTER and tokens[name[-1]] in _PEOPLE):          # "aapke bande ke paas change nahi tha"
                return before[:start] + chunk[chunk.index(cue[-1]) + 1:], _raw(words, name + (cue if keep else [])), set(cue + name)
    return chunk, "", set()


# A piece without any number that talks about the address and is no part of it: "flat number was not written, I think", "not the other words".
_ABOUT_IT = phrases("""not, was, were, wasnt, isnt, think, written, missing, remove, delete, wrong, words, these, those, why, nahi, nahin, nhi, kyu, kyun, kyon, likh diya, likha, hatao, hata do, hata dijiye, hata dena, nikalo, nikal do,
नहीं, नही, क्यों, क्यूं, क्यूँ, लिखा, लिख दिया, हटाओ, हटा दो, हटा दीजिए, हटा देना, निकालो, निकाल दो, இல்ல, இல்லை, இல்லப்பா, ஏன், எழுதல, எழுதலை, எடுங்க, எடுத்துடுங்க, எடுத்துருங்க, நீக்குங்க, illa, illai, illappa, yen, eduthudunga, neekunga""")
# "12 Lake Road hatao", "remove 12 Lake Road", "what is this 12 Lake Road??"
_TAKE_OUT = re.compile(r"^ (?:please |pls |plz )?(?:remove|delete|erase) (?!.* (?:and|write|put|add) )|^ (?:what is|whats|why|who wrote) (?:this |that )?(?=.*\d)"
                       r"| (?:hatao|hata do|hata dijiye|hata dena|nikalo|nikal do|हटाओ|हटा दो|हटा दीजिए|हटा देना|निकालो|निकाल दो|எடுங்க|எடுத்துடுங்க|எடுத்துருங்க|நீக்குங்க|eduthudunga|neekunga|remove it|kya hai|क्या है|என்ன) $")


_BEFORE_HAI = {"wahi", "vahi", "yahi", "sahi", "same", "ye", "yeh", "address", "pata", "galat", "naya", "new"}


def _strip_talk(tokens: list, chunk: list, talk: set) -> list:
    """Drops ordinary words from both ends: "my address is B-17 please send" is "B-17"."""
    def kept(index: int, step: int) -> bool:
        word, beside = tokens[chunk[index]], index + step
        if chunk[index] not in talk:
            return True
        if not 0 <= beside < len(chunk):
            return False
        neighbour = tokens[chunk[beside]]
        if word == "h" and neighbour[0].isdigit() and chunk[index] and tokens[chunk[index] - 1] in _BEFORE_HAI:
            return False
        by_number, by_place = neighbour[0].isdigit(), bool(PLACE.search(f" {neighbour} "))
        if len(word) == 1 and word.isascii():          # "B 17", "H No", "Tower A"
            return by_number or by_place or neighbour in ("no", "number")
        if step == 1 and word in _NAMED and neighbour in _STREETS:
            return True
        return step == 1 and (by_number and word in ("no", "number") or by_place and word in _PART_OF_NAME)

    start, end = 0, len(chunk)
    while start < end and not kept(start, 1):
        start += 1
    while end > start and not kept(end - 1, -1):
        end -= 1
    return chunk[start:end]


# "33 ஏ" and "12 बी" are how people write 33A and 12B. "12 बी ब्लॉक" is flat 12 in block B.
_LETTER_NAME = re.compile(rf"(?<!\S)(\d{{1,4}})[ -]?({'|'.join(_LETTERS)})(?=$|[ ,](?! ?(?:ब्लॉक|विंग|टावर|பிளாக்|விங்)))")


# "703 hai flat", "45 number makan": the number came first.
_NUMBER_FIRST = re.compile(r"(\d{1,4}[a-zA-Z]?),? (?:(?:hai|h|he|है|is|no|number|nambar|नंबर) )*(flat|makan|house|door|shop|plot|ghar|फ्लैट|मकान|घर)(?: (?:no|number|nambar|नंबर))?(?: (?:hai|h|है))?", re.IGNORECASE)


def _tidy(street: str) -> str:
    first = _NUMBER_FIRST.fullmatch(street.strip(" ,.-"))
    if first:
        street = f"{first[2]} {first[1]}"
    match = _NUMBER_IS.match(street)
    if match:
        street = f"{match.group(1).capitalize()} {street[match.end():]}" if match.group(1) else street[match.end():]
    street = re.sub(r"(?<=\d) ?(?:by|bata|बटा|बाई|பை) ?(?=\d)", "/", street)
    street = re.sub(r"(?i)^(?:ghar|घर|veedu|வீடு) (?=(?:makan|मकान|flat|फ्लैट|house|plot|door)(?: |$))", "", street)
    street = _LETTER_NAME.sub(lambda m: m.group(1) + _LETTERS[m.group(2)], street)
    return re.sub(r"\s+", " ", street).strip(" ,.-")


def _text(tokens: list, chunk: list) -> str:
    return " " + " ".join(tokens[place] for place in chunk) + " "


def _places(text: str, match, chunk: list) -> list:
    first = text.count(" ", 0, match.start()) - 1
    return chunk[first:first + len(match.group().split())]


def _raw(words: Words, places: list) -> str:
    """The customer's own spelling of these words. Words in between that were left out stay out: "floor 3 nahi 4" is "floor 4"."""
    tokens, parts, start = words.text.split(), [], None
    for place, after in zip(places, [*places[1:], None]):
        start = place if start is None else start
        if after is None or any(tokens[between] != "|" for between in range(place + 1, after)):
            parts.append(words.raw[words.spans[start][0]:words.spans[place][1]])
            start = None
    return " ".join(parts)
