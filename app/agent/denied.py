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


def take_denied(words: Words) -> tuple[set[date], set[str], set[str]]:
    """Takes "who said morning?" out of the message. Returns the days, the slots and the other things that were never said."""
    days, slots, others = set(), set(), set()
    for pattern in _DENIED:
        for match in reversed(list(pattern.finditer(words.text))):        # from the end, so that the places before stay right
            topic = _THAT_TAMIL.sub(" ", _AND_THEN.sub(" ", f" {match.group(1)}"))
            said = Words(topic)
            if "~" in topic or not said.left():
                continue
            if names_only_a_time(topic):
                when = read_when(said, "when")
                days |= {when.day} if when.day else when.not_days
                slots |= {when.slot} if when.slot else when.not_slots
            elif said.has(w.RETURN):
                others.add("return")
            elif said.has(w.SOMEONE_ELSE) or _SOMEONE_ELSE.search(topic):
                others.add("someone_else")
            else:
                continue
            words.text = words.text[:match.start()] + "~ " * len(match.group().split()) + words.text[match.end():]
    return days - {None}, slots - {""}, others
