"""What the customer says they never said: "who said morning?", "maine kab bola shanivar", "return yaaru kettaanga".

Such a day or slot is ruled out. Read as a wish it would book exactly what they complain about.
"""
import re
from datetime import date

from app.agent import words as w
from app.agent.text import Words
from app.agent.when import names_only_a_time, read_when

_WORD = r"(?:(?!(?:but|par|lekin|magar|aana|पर|लेकिन|मगर|ஆனா|ஆனால்) )[^ |]+ )"
_I_HINDI = r"(?:maine|mene|mainne|hamne|humne|मैंने|मैने|हमने) (?:to |तो |aisa |ऐसा )?"
_SAID_HINDI = r"(?:bola|boli|bole|kaha|kahi|chuna|likha|बोला|बोली|बोले|कहा|कही|चुना|लिखा) (?:tha |thi |था |थी )?"
_ASKED_HINDI = r"(?:bola|boli|bole|kaha|kahi|chuna|likha|manga|mangi|बोला|बोली|बोले|कहा|कही|चुना|लिखा|मांगा|मांगी) (?:tha |thi |था |थी )?"
_I_TAMIL = r"(?:na+n|na|நான்|நா) "
_WHEN_TAMIL = r"(?:eppo|eppa|epo|yeppo|எப்போ|எப்ப|எப்போது) "
_SAID_TAMIL = r"(?:son+en|ket+en|ket+ene|சொன்னேன்|கேட்டேன்|சொன்னேனா|கேட்டேனா) "
_WHO_TAMIL = r"(?:ya+ru|ya+r|yar|யாரு|யார்) "
_THEY_TAMIL = r"(?:son+a|son+anga|son+adhu|son+athu|ket+a|ket+anga|ket+adhu|ket+athu|சொன்னா|சொன்னாங்க|சொன்னது|கேட்டா|கேட்டாங்க|கேட்டது) "
_NOT_SAID_TAMIL = r"(?:sol+ala|sol+alai|sol+ave illa|kekala|ketkala|kekave illa|சொல்லல|சொல்லலை|சொல்லவே இல்ல|சொல்லவே இல்லை|கேக்கல|கேட்கல|கேக்கவே இல்ல) "
_DENIED = [re.compile(r"(?<= )" + rule) for rule in (
    rf"(?:(?:when|where) (?:did|have|had) (?:i|we) (?:ever )?(?:say|said|ask|asked|tell|told|choose|chosen|pick|picked) |who (?:has )?(?:said|told|asked|chose|picked|mentioned) |"
    rf"(?:i|we) (?:never|didnt|did not|havent|have not|hadnt|had not|dont remember) (?:even |ever )?(?:say|said|saying|ask|asked|asking|choose|chose|chosen|pick|picked|tell|told|mention|mentioned|select|selected) )"
    rf"(?:(?:you|u|for|about|anything|any|that|to|me|it|is|on|as|the) )*({_WORD}{{1,7}})",
    rf"why (?:is it |the |a |on |in )?({_WORD}{{1,4}})(?:[|] )?(?:i |we )?(?:never|didnt|did not) (?:even |ever )?(?:say|said|ask|asked|choose|chose|pick|picked) (?:so |that |it )?(?=[|]|$)",
    rf"({_WORD}{{1,5}}){_I_HINDI}(?:kab|कब) {_ASKED_HINDI}",
    rf"({_WORD}{{1,5}}){_I_HINDI}(?:nahi|nhi|kabhi nahi|नहीं|नही|कभी नहीं) {_SAID_HINDI}",
    rf"{_I_HINDI}(?:kab|कब) ({_WORD}{{1,3}}){_ASKED_HINDI}",
    rf"{_I_HINDI}({_WORD}{{1,5}})(?:kab|कब) {_ASKED_HINDI}",
    rf"{_I_HINDI}({_WORD}{{1,5}})(?:nahi|nhi|kabhi nahi|नहीं|नही|कभी नहीं) {_SAID_HINDI}",
    rf"{_I_HINDI}(?:kab|कब) {_ASKED_HINDI}(?:ki |ke |कि |की |के )?({_WORD}{{1,7}})",
    rf"{_I_HINDI}(?:nahi|nhi|kabhi nahi|नहीं|नही|कभी नहीं) {_SAID_HINDI}(?:ki |ke |कि |की |के )({_WORD}{{1,7}})",
    rf"{_I_HINDI}({_WORD}{{1,3}}){_ASKED_HINDI}(?:hi |ही |to |तो )?(?:nahi|nhi|नहीं|नही) (?=[|]|$|(?:hai|thi|tha|है|थी|था) )",
    rf"(?:kisne|किसने) {_ASKED_HINDI}(?:ki |ke |कि |की |के )?({_WORD}{{1,7}})",
    rf"({_WORD}{{1,5}})(?:kisne|किसने) {_ASKED_HINDI}",
    rf"(?:kisne|किसने) ({_WORD}{{1,3}}){_ASKED_HINDI}",
    rf"({_WORD}{{1,5}}){_I_TAMIL}{_WHEN_TAMIL}{_SAID_TAMIL}",
    rf"(?:{_I_TAMIL})?{_WHEN_TAMIL}({_WORD}{{1,5}}){_SAID_TAMIL}",
    rf"{_I_TAMIL}({_WORD}{{1,5}}){_WHEN_TAMIL}{_SAID_TAMIL}",
    rf"({_WORD}{{1,5}}){_WHO_TAMIL}{_THEY_TAMIL}",
    rf"{_WHO_TAMIL}({_WORD}{{1,5}}){_THEY_TAMIL}",
    rf"({_WORD}{{1,5}}){_I_TAMIL}{_NOT_SAID_TAMIL}",
    rf"{_I_TAMIL}({_WORD}{{1,5}}){_NOT_SAID_TAMIL}",
)]
_SOMEONE_ELSE = re.compile(r" (?:(?:koi|kisi|कोई|किसी) (?:aur|dusr[^ ]*|और|दूसर[^ ]*)|(?:someone|somebody|anyone|anybody) else|another person|ver[ae] (?:ya+r|a+l)[^ ]*|வேற (?:யார|ஆள)[^ ]*) ")
_THAT_TAMIL = re.compile(r"(?: (?:nu|னு|ன்னு|னா|nna)|(?<=[^ ])(?:nu|னு|ன்னு)) $")      # "monday-nu": the "that" of Tamil
_AND_THEN = re.compile(r"^ (?:(?:why|kyu|kyun|kyon|yen|yaen|क्यों|ஏன்|aur|and|और|arre|are|hey|no|nahi|नहीं|अरे|wait) )+")


_KIN = (r"(?:(?:my|our|the) )?(?:wife|husband|hubby|mom|mum|mummy|mumy|mother|dad|daddy|papa|father|son|daughter|brother|sister|parents|family|roommate|boss|biwi|patni|pati|pati ji|bhai|bhaiya|bhabhi|behen|didi|beta|bete|beti|bacche"
        r"|ghar ?wale|ghar ?walo|maa|ma|sab|usne|unhone|he|she|they|everyone)")
_KIN_HINDI = (r"(?:(?:meri|mere|mera|मेरी|मेरे|मेरा) )?(?:wife|husband|mom|mummy|mumy|papa|dad|biwi|patni|pati|pati ji|bhai|bhaiya|bhabhi|behen|didi|bete|beti|bacche|ghar ?wal[oe]n?|maa|ma|sabhi|sab|us|un|usne|unhone"
              r"|मम्मी|पापा|पत्नी|पति|बीवी|वाइफ|हस्बैंड|भाई|भैया|भाभी|बहन|दीदी|बेटे|बेटी|घरवालों|घर वालों|मां|माँ|सब|उन|उस)")
_KIN_TAMIL = r"(?:(?:en|என்|enga|எங்க) )?(?:am+a|ap+a|akka|anna|thambi|thangachi|ponnu|paiyan|payan|wife|husband|manaivi|avar|avanga|அம்மா|அப்பா|அக்கா|அண்ணா|தம்பி|தங்கச்சி|பொண்ணு|பையன்|மனைவி|கணவர்|வீட்டுக்காரர்|அவர்|அவங்க|வைஃப்|ஹஸ்பண்ட்)"
_FINE = (r"(?:ok|okay|okey|oke|k|yes|yeah|yep|its (?:ok|okay|fine|good|alright)|it is (?:ok|fine)|fine|alright|sure|agreed|agrees|approved|go ahead|han|haan|ha|ji|thik hai|theek hai|thik|theek|sahi hai|sahi|chalega|chalegi|done|sari|seri|saringa"
         r"|हां|हाँ|ठीक है|ठीक|सही है|चलेगा|ओके|जी|சரி|சரிங்க|ஓகே)")
_TOLD_HINDI = r"(?:bola|boli|bole|bol diya|bol di|kaha|kah diya|keh diya|kiya|kar diya|kar di|बोला|बोली|बोल दिया|कहा|कह दिया|किया|कर दिया|कर दी)(?: (?:hai|h|ki|ke|है|कि))*"
_KIN_AGREES = [re.compile(rf"(?<= ){rule}(?= )") for rule in (
    rf"(?P<a>{_KIN}(?: (?:also|too|has|have|is|are))* (?:said|says|say|saying|told me|told|tells me)(?: that)?(?: me)?) (?P<fine>{_FINE})(?P<b>)",
    rf"(?P<a>{_KIN}(?: (?:also|too|has|have))*) (?P<fine>agreed|agrees|approved)(?P<b>)",
    rf"(?P<a>(?:i )?(?:have |just )?(?:asked|checked with|spoke to|spoke with|talked to|talked with|confirmed with) {_KIN}(?: also| too| about it)?(?: [|])?(?: (?:and|he|she|they|said|says))*) (?P<fine>{_FINE})(?P<b>)",
    rf"(?P<a>{_KIN_HINDI}(?: (?:ne|ने))?(?: (?:bhi|भी))? {_TOLD_HINDI}(?: [|])?) (?P<fine>{_FINE})(?P<b>)",
    rf"(?P<a>{_KIN_HINDI}(?: (?:ne|ने))?(?: (?:bhi|भी))?) (?P<fine>{_FINE}) (?P<b>{_TOLD_HINDI})",
    rf"(?P<a>{_KIN_HINDI} (?:se|से)(?: (?:bhi|भी))? (?:puch|pooch|poochh|puchh|baat kar|bat kar|पूछ|बात कर) (?:liya|li|lia|chuka|chuki|लिया|ली)(?: (?:hai|है))?(?: (?:maine|मैंने))?(?: [|])?) (?P<fine>{_FINE})(?P<b>)",
    rf"(?P<a>{_KIN_TAMIL}(?:vum|um|வும்|ும்)?) (?P<fine>{_FINE}) (?P<b>(?:(?:nu|னு|ன்னு) )?(?:son+[^ |]*|solli[^ |]*|sollit[^ |]*|சொன்ன[^ |]*|சொல்லி[^ |]*))",
    rf"(?P<a>{_KIN_TAMIL}(?:vum|um|வும்|ும்)?) (?P<nu>சரின்னு|சரினு|ஓகேன்னு|ஓகேனு|sarinu|serinu|oknu) (?P<b>(?:son+[^ |]*|solli[^ |]*|சொன்ன[^ |]*|சொல்லி[^ |]*))",
    rf"(?P<a>{_KIN_TAMIL} ?(?:kitta|kita|ta|கிட்ட|ட்ட) (?:ket+u?t+[^ |]*|kett?[^ |]*|pesit+[^ |]*|கேட்டு[^ |]*|பேசிட்டே[^ |]*)(?: [|])?) (?P<fine>{_FINE})(?P<b>)")]


def kin_agrees(text: str) -> str:
    """"My wife said ok" says ok. The wife in it takes no parcel."""
    def only_the_ok(match):
        found = match.groupdict()
        fine = found.get("fine") or ("சரி" if found["nu"][0] == "ச" else "ஓகே" if found["nu"][0] == "ஓ" else "ok")
        return " ".join(["~" if word != "|" else "|" for word in found["a"].split()] + [fine] + ["~"] * len(found["b"].split()))

    for pattern in _KIN_AGREES:
        text = pattern.sub(only_the_ok, text)
    return text


_NOBODY_EN = r"(?:nobody|no one|noone|no body|none of you)"
_KOI = r"(?:koi|koyi|कोई)"
_YAARUM = r"(?:yarum|yaarum|yarume|யாரும்|யாருமே)"
_NOBODY_COMES = [re.compile(rf"(?<= )(?:{rule})(?= )") for rule in (
    rf"{_NOBODY_EN} (?:should|must|shall|has to|have to|needs to|need to|is to|may|can) (?:come|visit|be sent|be coming)(?: (?:home|here|over|to my (?:house|home|place|door)))?",
    rf"(?:make sure|ensure|see that|see to it that|let|please|pls|i (?:want|need|hope|said|told you)) (?:that )?{_NOBODY_EN} (?:come|comes|visits|visit)(?: (?:home|here|over))?",
    rf"{_KOI} (?:bhi |भी )?(?:na|mat|ना|न|मत) (?:aye|aay|ae|aen|ayen|aana|ana|ao|aao|aiye|aiyega|आए|आये|आएं|आयें|आना|आओ|आइए|आइएगा)",
    rf"{_KOI} (?:bhi |भी )?(?:nahi|nahin|nhi|नहीं|नही) (?:aye|aayein|ayein|ayen|aen|aega|ayega|आए|आएं|आएँ|आये)",
    rf"(?:dont|do not|never|please dont|pls dont) (?:send|bring) (?:anyone|anybody|any one|any body|someone|somebody|him|your (?:guy|man|boy|rider)|the (?:guy|man|boy|rider|courier))(?: (?:here|home|over))?",
    rf"{_KOI} (?:bhi |भी )?(?:nahi|nahin|nhi|नहीं|नही) (?:ana|आना) (?:chahiye|चाहिए|चाहिये)(?: (?:hai|है))?",
    rf"{_YAARUM} (?:vara|varave|வர|வரவே) (?:vendam|venam|venda|ko+da[dt]h?u|kudadhu|வேண்டாம்|வேணாம்|வேண்டா|கூடாது)",
    rf"{_YAARUM} (?:vara[dt]h?[ei]+nga?|varaven[^ |]*|varako+da[dt]h?u|வராதீங்க|வராதீர்கள்|வரவேண்டாம்|வரவேணாம்|வரக்கூடாது|வரகூடாது)")]
_NO_RIDER = re.compile(r"(?<= )no (?:rider|courier|delivery boy|delivery guy|delivery man|delivery person|agent)(?= )")


def nobody_comes(text: str) -> str:
    """"Nobody should come today" is "don't come today". Word by word it holds "come today", which would offer exactly that day."""
    def dont(match, day_follows: bool) -> str:
        rest = ["~"] * (len(match.group().split()) - 2)
        not_come = ["dont", "come"] if match.group()[0].isascii() and re.match(r"(?:dont|do|never|please|pls) ", match.group()) else ["mat", "ana"]
        return " ".join([*rest, *not_come] if day_follows else [*not_come, *rest])

    for pattern in _NOBODY_COMES:
        for match in reversed(list(pattern.finditer(text))):
            before, after = (names_only_a_time(_PLAIN.sub(" ", f" {part} ")) for part in (text[:match.start()].rpartition("|")[2], text[match.end():].partition("|")[0]))
            if before or after:
                text = text[:match.start()] + dont(match, after) + text[match.end():]
    for match in reversed(list(_NO_RIDER.finditer(text))):
        after = text[match.end():].partition("|")[0]
        if names_only_a_time(_PLAIN.sub(" ", f" {after} ")):
            text = text[:match.start()] + "~ " * (len(match.group().split()) - 1) + "not" + text[match.end():]
    return text


_PLAIN = re.compile(r"(?<= )(?:or|and|nor|aur|ya|and also|और|या|please|pls|plz|ok|but|and|sir|madam|bhai|bhaiya|ji|anna|only|then|also|so|toh|to|lekin|par|bas|make|sure|भाई|प्लीज|लेकिन|पर|அண்ணா|ஆனா) ")
_ONLY_TO_COME = re.compile(r" (?:(?:any|the|a|an|my|this|that|it|its|to|for|you|me|him|anyone|someone|ko|ke|liye|ki|ka|ye|yeh|को|के|लिए|की|का|ये|yet|now|here|abhi|parcel|पार्सल|பார்சல்"
                           r"|delivery|deliveries|deliver|delivered|visit|booking|send|sending|sent|come|coming|bring|book|redeliver|redelivery|reattempt|bhejo|bhejne|bhejna|bhej|do|karo|karne|karna|kar|aane|ane|ana|aana|ao|aao|lane|lana|lao"
                           r"|डिलीवरी|डिलिवरी|विजिट|भेजो|भेजने|भेजना|करो|करने|करना|आने|आना|आओ|लाने|लाना|anup+a|vara|kondu|டெலிவரி|விசிட்|அனுப்ப|வர|கொண்டு) )+$")


_SENT_BACK = re.compile(r" (?:return|returned|rto|wapas|vapas|cancel|cancelled|रिटर्न|वापस|वापिस|कैंसल|कैंसिल|ரிட்டர்ன்|திருப்பி|கேன்சல்) ")


def take_denied(words: Words) -> tuple[set[date], set[str], set[str]]:
    """Takes "who said morning?" out of the message. Returns the days, the slots and the other things that were never said."""
    days, slots, others = set(), set(), set()
    for pattern in _DENIED:
        for match in reversed(list(pattern.finditer(words.text))):        # from the end, so that the places before stay right
            topic = _THAT_TAMIL.sub(" ", _AND_THEN.sub(" ", f" {match.group(1)}"))
            said = Words(topic)
            if "~" in topic or not said.left() or Words(match.group()).has(w.NOT_ORDERED):        # "I never asked for this parcel"
                continue
            if names_only_a_time(topic):
                when = read_when(said, "when")
                days |= {when.day} if when.day else when.not_days
                slots |= {when.slot} if when.slot else when.not_slots
            elif said.has(w.RETURN) or _SENT_BACK.search(topic):
                others.add("return")
            elif said.has(w.SOMEONE_ELSE) or _SOMEONE_ELSE.search(topic):
                others.add("someone_else")
            elif _ONLY_TO_COME.search(re.sub(" ", "  ", topic)) or _ONLY_TO_COME.search(topic):
                others.add("no_visit")
            else:
                continue
            words.text = words.text[:match.start()] + "~ " * len(match.group().split()) + words.text[match.end():]
    return days - {None}, slots - {""}, others
