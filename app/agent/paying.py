"""Questions about the payment that need an answer and change nothing: "is it cod?", "do I need to pay?", "payment ho gaya kya?"."""

from __future__ import annotations

import re

from app.agent.text import Words, phrases

_THE = r"(?:it|this|that|this one|(?:(?:the|my|this|that|our) )?(?:order|parcel|package|delivery|product|item|payment)|everything)"
_COD = r"(?:cod|c o d|cash|cash on delivery|pay on delivery|cash payment)"
_PAID = r"(?:prepaid|pre paid|pre-paid|paid)"
_STATE = rf"(?:(?:a|an|already|fully|still|it|in|on|by) )*(?:{_COD}|{_PAID})(?: (?:already|order|parcel|one|type|only))*"
_TAG = r"(?: (?:right|na|naa|no|correct|yes|only|please|pls|bro|sir|bhaiya|bhai|madam|or not|or no|~ ~|yet|ya|now))*"
_END = r"(?= (?:[|]|$))"
_AT_DOOR = (r"(?: (?:anything|something|any|some|more|money|cash|amount|ready|the|for|at|on|to|it|this|that|door|gate|home|delivery|deliver|rider|boy|guy|man|person|courier|agent|time|parcel|order|him|them|now|you|when|he|comes|it comes"
            r"|in|with|me|here|still|or not|~|then|also|full|please|bro|sir))*")

_SAYS_MINE = r"(?:(?:ye|yeh|yah|isme|is me|is mein|iska|iske|mera|meri|mere|order|parcel|mujhe|mujhko|muje|hume|hame|humko|hamko|abhi|kuch|kuchh|koi|aur|bhi|to|delivery|time|pe|par|ko|ke|liye|rider|bhaiya|kya|ये|यह|इसमें|इसका|इसके|मेरा|मेरी|ऑर्डर|पार्सल|मुझे|हमें|हमको|अभी|कुछ|कोई|और|भी|तो|डिलीवरी|टाइम|पर|पे|को|के|लिए|राइडर|क्या) )*"
_IS = r"(?:hai|h|he|hain|tha|na|kya|bhaiya|bhai|sir|ya nahi|ya nhi|ji|है|हैं|हे|था|ना|न|क्या|या नहीं|भैया|जी)"
_MONEY = r"(?:paise|paisa|pese|pesa|paisay|cash|kaish|payment|pement|pay|amount|rupaye|rupay|rupees|raqam|bhugtan|पैसे|पैसा|कैश|नकद|पेमेंट|पेमेन्ट|भुगतान|रुपये|रुपए|अमाउंट)"
_MUST = (r"(?:(?:ready|taiyar|bhi|wapas|baki|रेडी|तैयार|भी|बाकी) )*(?:dene|dena|deni|karna|karni|karne|rakhna|rakhne|rakhni|rakhu|rakhun|bharna|bharne|du|dun|doon|karu|karun|lagega|lagenge|lagte|baki|baqi|bacha|pending|due|देने|देना|देनी|करना|करनी|करने|रखना|रखने|रखूं|रखनी|भरना|दूं|करूं|लगेगा|लगेंगे|बाकी|बचा|पेंडिंग)"
         r"(?: (?:hai|h|he|hain|padega|padenge|padegi|parega|hoga|honge|hogi|kya|na|ka|abhi|ya nahi|bhaiya|bhai|है|हैं|पड़ेगा|पडेगा|पड़ेंगे|पडेंगे|होगा|होंगे|होगी|क्या|ना|न|या नहीं|भैया))*")
_DONE = (r"(?:ho gaya|ho gya|hogaya|hogya|ho gayi|ho chuka|ho chuki|hua|hui|ho rakha|kiya hua|kar diya|aa gaya|a gaya|mil gaya|mila|complete|done|हो गया|हो गयी|हो गई|हो चुका|हो चुकी|हुआ|हुई|मिल गया|मिला|कर दिया)")

_TAMIL_MONEY = r"(?:panam|kasu|cash|payment|amount|pay|rupa|rubai|பணம்|காசு|கேஷ்|பேமெண்ட்|பேமென்ட்|அமௌண்ட்|பே|ரூபா|ரூபாய்)"
_TAMIL_MUST = r"[^ |]*(?:numa|numa|num a|num ah|numah|vendiyadhu irukka|vendi irukka|vendiyirukka|ணுமா|னுமா|வேண்டுமா|வேண்டியிருக்கா|வேண்டியது இருக்கா)"
_TAMIL_DONE = r"[^ |]*(?:aagiducha|agiducha|ayiducha|ayiduchu a|aayiducha|acha|aacha|mudinjiducha|mudinjucha|pannitena|panniyacha|panniyachu a|ஆயிடுச்சா|ஆகிடுச்சா|ஆச்சா|ஆயிருச்சா|முடிஞ்சிடுச்சா|முடிஞ்சுதா|பண்ணியாச்சா|பண்ணிட்டேனா|ஆகியிருக்கா)"

# Asked outright: the form alone makes it a question.
_ASKS = phrases(rf"""
/(?:is|was|isnt|are) {_THE} {_STATE}(?: or (?:not|{_STATE}))?{_TAG}{_END}/,
/(?:(?:so|but|and|then|or) )?(?:do|should|must|will|shall|would|am|may) (?:i|we) (?:(?:still|also|really|just|supposed to|have to|need to|got to|be|must) )*(?:pay|paying|owe){_AT_DOOR}{_END}/,
/(?:do|should|must|will|shall|would) (?:i|we) (?:(?:still|also|really|just|have to|need to|got to) )*(?:give|keep|arrange|hand over|bring|have)(?: (?:the|any|some|him|them|rider|you|full|exact))* (?:money|cash|amount|payment|rupees){_AT_DOOR}{_END}/,
/(?:is|are) (?:(?:there|the|any|my|a|some|still|this|that|order) )*(?:payment|amount|money|cash|anything|something|balance|dues?)(?: (?:amount|left|still|for this|for it|for this order))* (?:to pay|to be paid|pending|due|left to pay|left|remaining|done|needed|required|completed|complete|received|made|already done|already paid|yet to pay|paid){_AT_DOOR}(?: already)?{_TAG}{_END}/,
/(?:anything|something|any amount|any money|any cash|any payment) (?:(?:left|due|pending|still|is) )*to (?:pay|give|be paid){_AT_DOOR}{_END}/,
/(?:have|did|had) (?:i|we) (?:(?:already|not) )*(?:paid|pay|made the payment|make the payment|done the payment|do the payment)(?: (?:already|for|this|it|the|order|parcel|online|before|when|i|ordered|or not))*{_END}/,
/{_TAMIL_MONEY} (?:(?:edhavadhu|ethavathu|ready|ah|a|naan|nan|ippo|delivery|appo|la|ரெடி|ரெடியா|நான்|ஏதாவது|இப்போ|டெலிவரி|அப்போ|டெலிவரில) )*{_TAMIL_MUST}{_TAG}{_END}/,
/(?:payment|panam|cash|amount|பேமெண்ட்|பேமென்ட்|பணம்) (?:ellam |already |எல்லாம் )?{_TAMIL_DONE}{_TAG}{_END}/,
/(?:payment|amount|panam|பேமெண்ட்|பணம்) (?:edhavadhu |ஏதாவது )?(?:pending|balance|bakki|baki|பாக்கி|பெண்டிங்) ?(?:a|ah|irukka|iruka|ஆ|இருக்கா|யா){_END}/, பாக்கியா,
/(?:(?:idhu|ithu|indha|order|parcel|இது|இந்த|ஆர்டர்|பார்சல்) )*(?:(?:cod|c o d|cash on delivery|prepaid|paid)(?: (?:order|parcel))? ?(?:a|ah|va|ஆ|வா)|சிஓடி ?(?:யா|ஆ)|கேஷ் ஆன் டெலிவரி ?(?:யா|ஆ)|ப்ரீபெய்ட் ?ஆ|ப்ரீபெய்டா|பிரீபெய்டா|பெய்டா|பெய்ட் ஆ){_TAG}{_END}/""")

# These are questions only with a "?", "kya" or "na": "paise dene hai" may be what they plan.
_MAY_ASK = phrases(rf"""
/{_THE} (?:is|was) {_STATE}(?: or (?:not|{_STATE}))?{_TAG}{_END}/,
/{_SAYS_MINE}(?:cod|c o d|cash on delivery|cash|prepaid|pre paid|paid|unpaid|सीओडी|कैश ऑन डिलीवरी|कैश|प्रीपेड|पेड)(?: (?:wala|wali|vala|order|parcel|वाला|वाली|ऑर्डर|पार्सल))*(?: {_IS})+{_END}/,
/{_SAYS_MINE}(?:payment|pement|paise|paisa|amount|पेमेंट|पेमेन्ट|पैसे|पैसा|भुगतान) (?:(?:already|pehle|pehle se|पहले|पहले से|ऑलरेडी) )*{_DONE}(?: {_IS})*{_END}/,
/{_SAYS_MINE}{_MONEY} {_MUST}{_END}/,
/(?:cod|cash on delivery|prepaid|paid|सीओडी|प्रीपेड) (?:or|ya|या) (?:cod|cash on delivery|prepaid|paid|not|nahi|सीओडी|प्रीपेड|नहीं){_TAG}(?: {_IS})*{_END}/""")

_A_QUESTION = re.compile(r" (?:kya|क्या|na|ना|न|right|or not|ya nahi|या नहीं) (?:[|] |[^ |]+ [|]? ?$|$)|(?:^|[|]) (?:kya|क्या) ")
_IS_COD = re.compile(rf" (?:{_COD}|கேஷ் ஆன் டெலிவரி[^ ]*|சிஓடி[^ ]*|सीओडी|कैश ऑन डिलीवरी|कैश वाला|cash wala) ")
_IS_PAID = re.compile(rf" (?:{_PAID}|{_DONE}|have i|did i|had i|done|received|completed?|made|ப்ரீ[^ ]*|பிரீ[^ ]*|பெய்[^ ]*|प्रीपेड|पेड|{_TAMIL_DONE}) ")


def pay_question(words: Words, message: str) -> str:
    """Takes a question about the payment out of the words: "cash" (is it cod?), "paid" (is it paid?), "amount" (must I pay?) or ""."""
    places = words.places(_ASKS)
    if not places and ("?" in message or _A_QUESTION.search(words.text)):
        places = words.places(_MAY_ASK)
    if not places:
        return ""
    tokens = words.text.split()
    said = " " + " ".join(tokens[place] for place in sorted(places)) + " "
    words.hide(places)
    cod, paid = _IS_COD.search(said), _IS_PAID.search(said)
    if cod and not paid and not re.search(r" (?:pay|owe|give|keep|arrange|dene|dena|देना|देने|rakhna) ", said):
        return "cash"
    return "paid" if paid and not cod else "amount"
