"""The rules reader: finds what a message says with word lists alone.

It is the fallback when no AI model is set up, when the model is slow or down, and for "stop", which never waits
for a model. The order of the steps matters: "paisa wapas" is a refund, so refunds are looked for before returns.
"""
import copy
import re
from dataclasses import replace
from datetime import timedelta

from app import clock
from app.agent import asked, everyday
from app.agent import words as w
from app.agent.denied import kin_agrees, nobody_comes, take_denied
from app.agent.address import BID, CITIES, MONEY, PLACE, has_house, is_all_of_it, number_swap, read_address, taken_out
from app.agent.paying import pay_question
from app.agent.text import EVERYDAY, Words, phrases
from app.agent.types import COURIER_NOTES, Reading
from app.agent.when import AWAY, names_only_a_time, odd_hour, read_when, wants_it_before

HINGLISH = phrases("""/number (?:do|dena|dedo|de do)(?= (?:[|]|$))/, se, hua, hui, hue, galti, gaye, gayi, ne, bhi, tak, fir, bolo, batao, lelo, dedo, diya, kiya, hum, humko, paas, rakho, rakhna, isko, usko, yeh, ye, woh, wo, hai, hain, nahi, nahin, nhi, kal, parso, subah, subha, sham, shaam, dopahar, raat, bhejo, bhej, bhejna, karo, kar, kardo, krdo, karna, ka, ki, ke, ko, mein, mujhe, mera, meri, chahiye, chaiye, ghar, pe, haan, han, ji, bhai, bhaiya, yaar, aap,
    kya, kab, kyun, kyu, kaise, kaun, kahan, kitna, kitne, paisa, paise, wapas, mat, aana, aao, ana, dena, dijiye, lena, tha, thi, hu, hoon, raha, rahi, rahunga, gaya, theek, thik, sahi, abhi, baad, pehle, tum, tumhara, maine, bekaar, bekar, pagal, bilkul, achha, accha, acha, aaj, aj, baje, tarikh, galat,
    thoda, thodi, tabhi, lunga, lungi, lenge, dunga, dungi, denge, karunga, karungi, karenge, bataunga, bataungi, batata, batati, iske, uske, badle, wahi, jana, kaam, yaad, usse, pehle, aur, kisi, din, pata, toh, wala, chalega, jaldi, lekin, magar, agar, kuch, koi, naya, band, phir, dobara, sirf, sab, jao, lao, milega, hoga, namaste, shukriya, dhanyavad""")
TAMIL_IN_ENGLISH = phrases("""/[^ |]+(?:teengala|tingala|teengla)/, endha, entha, venuma, venumaa, nalai*, nalak*, naalai*, kalai*, malai*, malaila, madhiyam*, mathiyam*, sayang*, sayan*, iravu, vendam*, venam*, venum, vendum*, illa, illai, irukku, irukken, iruken, iruppen, irupen, enna, eppo, eppadi, epdi, yen, pannunga*, panunga*, pannu*, anuppunga*, anupunga*, anupp*, vanga, varunga, sari, saringa, seri, ama, amam,
    dhan, enakku, enaku, unga, ungal, veetla, veetu, kudunga*, kodunga*, nandri, vanakkam, konjam, romba, mudiyathu, mudiyadhu, mudiyuma, poi, vandhu*, vanthu*, pakkathula, pathu, mani, manikku, theriyala, solren, solunga, nalla, inniku, innaiku*, innaikku*, marunal*, order pannala, thappu, kasu, panam, evlo, evalo, yaru, neenga, ninga, nee, naan, enga, engal,
    thayavu*, dhayavu*, senju, senji*, seinga*, intha, indha, antha, andha, niruthunga*, niruthidunga*, nirutunga*, kizhamai*, kilamai*, kelamai*, velai, velaiku, velaila, mudinju*, mudinja*, mudiyum, mudiyala, varuven, varuvom, varuvan, varen, varom, varanum, vandha, vantha, appo, appuram, aprom, ippo, ipo, summa, irukka, iruka, irukum, irukanum, irukadhu*, irukathu*, irundhu*, irunthu*, irunga, vera, yaro, mathunga*, mathidunga*, mathanum, mathidu*, pakkam, pakathula, pakkathila, ethirla, edhirla, ethirka, kovil, kattalama, kattiten*, katren, kuduthu*, kudukiren*, kudukren*, kudukanum, nanga, ooruku*, oorla, oorle, ooru, varaikum, varaikkum, athuvaraikum, adhuvaraikum, vaika, vachu*, vechu*, mudiyadha, mudiyatha, inime, inimel, inimey, kitta, pesa, pesanum, pesunga*, virumbala, oru, aal, sollunga*, sollu*, podunga*, kidaikuma, kidaikum, kidaikala, illainga, illinga, illaya, illaiya, panna, pannidunga*, pannathinga*, pannadhinga*, pannadheenga*, pannitu*, pannanum, thirupi, thiruppi, thirumba, edhuku, ethuku, ethukku, yenaku, unaku, ungaluku, ungalukku, avanga, avar, avaru, engaluku, engalukku, thambi, ponga, poitu, sendru, kaasu, vangikuren, vangikaren, vangikren, vangiduven, vangikalam, vangitten, vanguven, vangala, vandhale, seekiram, sikiram, sikram, naal, nalum, veedu, veetuku, veettu, vittu, thevai, thevaiyillai, pudikala, pudikkala, venaam, epo, epa, yaar kitta, paakanum, pakanum""")
ENGLISH = phrases("""the, is, are, was, i, im, ill, ive, my, me, you, your, it, its, this, that, please, want, need, dont, do, not, have, will, can, could, would, should, what, when, where, why, how, who, which, send, deliver, come, tomorrow, morning, evening, afternoon, today, to, at, for, of, and, but, with, order, parcel, am, be, there, here, we, no, yes, on, in, thank, thanks, sorry""")
_CANCEL = phrases("cancel*, रद्द*, कैंसिल*, कैंसल*, केंसल*, ரத்து*, கேன்சல்*")
# "Back mat karo", "वापसी नहीं चाहिए", "no return": a return word with a "no" next to it is no yes to a return.
_BACK = r"(?:return[^ ]*|back|[wv]ap[ai]s[^ ]*|cancel[^ ]*|वाप[सि][^ ]*|रिटर्न[^ ]*|लौटा[^ ]*|कैंसिल[^ ]*|रद्द[^ ]*|திருப்பி[^ ]*|திரும்ப[^ ]*|ரிட்டர்ன்[^ ]*|கேன்சல்[^ ]*|ரத்து[^ ]*|thirup+i[^ ]*|thirumba[^ ]*)"
_NOT = r"(?:mat|na|nahi|nahin|nhi|nai|not|no|dont|never|without|मत|न|ना|नहीं|नही|வேண்டாம்|வேணாம்|வேண்டா|வேணா|இல்ல|இல்லை|கூடாது|கூடாதுங்க|சொல்லல[^ ]*|சொல்லவில்[^ ]*|சொல்லவே|[^ ]*ாதீ[^ ]*|[^ ]*ாதே[^ ]*|வேண்டாங்[^ ]*|வேணாங்[^ ]*|இல்ல[^ ]*|கிடையாது[^ ]*|vend[ae]+n+g[^ ]*|ven[ae]+n+g[^ ]*|ill[ae]+[^ ]*|kid[ae]i?y+a[dt]h?u[^ ]*|vendam|venam|venda|vena|illa|illai|k[ou]+d[ah]+[dt]h?u|sol+al[^ ]*|sol+avi[^ ]*|sol+ave|[^ ]*a[dt]h?(?:i|ee|e)ng?[ae]?)"
_SEND_IT = r"(?:kar|karo|kardo|karke|do|de|dijiye|lo|le|lelo|bhej|bhejo|कर|करो|करके|दो|दे|दीजिए|लो|ले|भेज|भेजो|பண்ணு[^ ]*|பண்ணிடு[^ ]*|அனுப்பு[^ ]*|அனுப்பிடு[^ ]*|pannu[^ ]*|pannidu[^ ]*|anup+u[^ ]*|anup+idu[^ ]*)"
# "Return it, I don't want it", "wapas le jao, zarurat nahi": the return is asked for before the "no" comes.
_RETURN_FIRST = (rf"(?:(?: (?:it|this|that|the parcel|the order|my order|parcel|order|now|please|pls|{_SEND_IT}|le|ja|jao|jaiye|jaana|jana|dena|kariye|kijiye|bhejiye|ले|जा|जाओ|जाइए|करिए|कीजिए|भेजिए|देना|eduthu|eduthuttu|eduthutu|edhuthutu|ponga|poidunga|எடுத்துட்டு|எடுத்துக்கிட்டு|போங்க|போயிடுங்க))+"
                 r"(?= (?:(?:i|we) (?:really |just )?(?:dont|do not) (?:want|need) (?:it|this|that|the)|(?:i|we) (?:dont|do not) (?:want|need) (?:[|]|$)|(?:please )?(?:dont|do not|never) (?:want|need|call|come|send|message|contact|bother)|no need|"
                 r"(?:mujhe |hame |humko |hamko |mereko |मुझे |हमें )?(?:abhi |ab |अब )?(?:nahi|nahin|nhi|nai|नहीं|नही) (?:chahiye|chaiye|chahie|chahiyega|mangta|chahta|chahti|चाहि)|(?:mujhe |hame |ab |iski |uski |मुझे |इसकी )*(?:koi |कोई )?(?:zarurat|zaroorat|jarurat|jaroorat|jrurat|need|ज़रूरत|जरूरत|जरुरत) (?:nahi|nahin|nhi|नहीं|नही)|"
                 r"(?:dobara|dubara|dobra|phir|fir|wapas|दोबारा|दुबारा|फिर)(?: (?:se|kabhi|से|कभी))? (?:mat|nahi|na|मत|नहीं|ना)|(?:marupadi|marubadi|thirumba|ini|inime|inimel|மறுபடி|மறுபடியும்|திரும்ப|இனி|இனிமே|இனிமேல்) |"
                 r"(?:enaku|enakku|namakku|engaluku|engalukku|எனக்கு|எங்களுக்கு) (?:idhu |ithu |இது )?(?:vend|ven|வேண்|வேணா)))"
                 rf"| (?:(?:எடுத்துட்டு|eduthutu|eduthuttu) )?(?:pan+i?dunga|pan+unga|anup+[iu]dunga|anup+unga|ponga|பண்ணிடுங்க|பண்ணுங்க|அனுப்பிடுங்க|அனுப்புங்க|போங்க) (?:vendam|vendaam|venam|venaam|வேண்டாம்|வேணாம்) )")
_NOT_BACK = re.compile(rf"(?<= )(?:(?!(?:back|cancel|return) (?:(?:i|we) (?:really |just )?(?:dont|do not) (?:want|need) (?:it|this|that|the|[|]|$)|no need|(?:please )?(?:dont|do not|never) (?:want|need|call|come|message|contact|bother))){_BACK}(?!{_RETURN_FIRST})(?: (?!{_NOT} |{_SEND_IT} (?:do |दो )?(?:nahi|nahin|nhi|नहीं|नही|வேண்டாம்|வேணாம்|vendam|venam) )[^ |]+){{0,2}} {_NOT}|"      # "send it back, don't want it" is a return
                       rf"(?:dont|not|never|without|do not) (?!(?:want|need) (?:it|this|that|the parcel) (?:return|cancel) )(?:[^ |]+ ){{0,2}}{_BACK}|no {_BACK}(?! (?:it|this|the|my|that)))(?= )")
_DESTINATION = re.compile(r"(?<= ~ )(?:(?:pe|par|pr|per|ko|me|mein|पे|पर|को|में|ku|kku|la|க்கு|ல) )?(?:hi |ही )?(?:bhej|bhejo|bhejna|bhejiye|bhijwa|bhijwao|भेज|भेजो|भेजना|भेजिए|anup|अनुप|அனுப்பு|அனுப்புங்க|anupunga|anuppunga|anupu)(?: (?:do|dena|dijiye|karo|kar|दो|देना|दीजिए|करो))*(?= )|"
                          r"(?<= )(?:send|deliver|bring)(?: (?:it|this|the|parcel|order|my))* here(?: (?:please|pls))?(?= [~|])|"
                          r"(?<= )(?:send|deliver|bring)(?: (?:it|this|the|parcel|order|my))* (?:to|at|on)(?: (?:my|the|this|our|address|home))*(?= [~|])|"
                          r"(?<= )(?:is|इस) (?:address|adress|pate|jagah|पते|एड्रेस|जगह) (?:pe|par|pr|पे|पर) (?:bhej|bhejo|bhejna|bhejiye|deliver|भेज|भेजो|भेजना|भेजिए)(?: (?:do|dena|karo|kar|दो|देना|करो))*(?= )|"
                          r"(?<= )(?:inda|indha|intha|இந்த) (?:address|adress|அட்ரஸ்|அட்ரஸுக்கு|அட்ரஸ்க்கு|முகவரிக்கு)(?: ?ku)? (?:anup|அனுப்)[^ ]*(?= )")
# "Naye ghar pe bhejo, <address>", "send it here: <address>": where it goes, not a wish for a day.
_INSTEAD_I_PAY = re.compile(r"(?:(?<=^ )|(?<=[|] ))(?:(?:no|nahi|nahin|nhi|nai|are|arey|illa|illai|ila|नहीं|नही|अरे|இல்ல|இல்லை) (?:[|] )?)*(?:rehne do|rahne do|rehne dijiye|chhodo|chodo|leave it|leave that|forget it|forget that|scrap that|scratch that|"
                            r"on second thoughts?|second thoughts?|रहने दो|रहने दीजिए|छोड़ो|छोड़ो|வேண்டாம்|வேணாம்|வேணா|vendam|venam|venda|vena|விடுங்க|vidunga)(?= (?:(?!paid|already|bought)[^ ]+ ){0,6}?"
                            r"(?:pay|gpay|upi|phonepe|paytm|prepaid|पे|भुगतान|पेमेंट|payment|கட்டு|கட்டி|kattu|katti|பே|ஜிபே)[^ ]* )")
_WEEKDAYS_ONLY = re.compile(r"(?<= )(?:only (?:on )?(?:a )?(?:weekdays?|working days?)|(?:weekdays?|working days?) (?:only|please|pls|ko|me|mein|hi)(?: (?:only|please|pls|ko|hi))*)(?= )")
_HERE_IT_IS = re.compile(r"(?<=^ )(?:(?:yes|ok|okay|han|please|ab|हां|अब) )*(?:(?:(?:mere|meri|naye|naya|nae|new|apne|मेरे|नए|नये|अपने) )*(?:ghar|office|home|shop|dukan|yaha|yahan|घर|ऑफिस|दुकान|यहां) "
                         r"(?:(?:pe|par|pr|me|mein|per|पे|पर|में) )?(?:bhej|bhejo|bhejna|bhejiye|deliver|भेज|भेजो|भेजना|भेजिए|डिलीवर)(?: (?:do|dena|dijiye|karo|kar|karna|दो|देना|दीजिए|करो|कर|करना))*|"
                         r"(?:send|deliver|bring)(?: (?:it|this|the|parcel|order|my))* here) \|(?= .*\d)")
_TO_ME = phrases("me, mujhe, mujhko, humein, hume, ghar, home, office, deliver*, मुझे, मुझको, हमें, घर, डिलीवर*, डिलीवरी*, எனக்கு, எங்களுக்கு, வீட்டு*, டெலிவரி*, enaku, enakku, engaluku, vitu*, vitla*, vituku*")
_ALREADY = re.compile(r"(?<= )i (?:have )?already (?:got|received) (?:it|this|the|my)(?= )")                                       # "I already got it yesterday, no?"
_ONCE_IT_COMES = re.compile(r"(?<= )(?:gaya|gya|gayi|गया|गयी|गई) (?:to|toh|tho|तो)(?= )")      # "mil gaya to paise dunga"
_IF_YOU_CANT = re.compile(rf"(?<= )(?:if|agar|agr|अगर) (?!i |i[mv]|my |we |main |mai |mujhe |मैं |मुझे )(?:(?!kal |aj |parso |tomorrow |today |tonight |कल |आज |परसों )[^ |]+ ){{0,4}}?(?:cant|cannot|wont|isnt|not|nahi|nahin|nhi|नहीं|नही)(?= )")
_BUT_THEN_ASKS = re.compile(r"(?<= )(?:but|par|pr|lekin|magar|पर|लेकिन|मगर|ஆனா|ஆனால்|ana|anal|anaal) (?:[^ |]+ ){0,4}?~[^|]*(?:\| )?$")      # a question of ours was taken out here
# "If you don't come there, send it back", after we said that we do not deliver to that pincode.
_NOT_THERE = re.compile(r"(?<= )(?:(?:dont|do not|cant|cannot|wont|will not|not|never|unable to) (?:(?:be|able|to|even|really) )*(?:come|deliver|delivering|reach|go|serve|send|do|possible|serviceable|available|bring)"
                        r"|(?:nahi|nahin|नहीं|नही|na|ना|न) (?:(?:hi|bhi|ही|भी) )?(?:ate|ati|aoge|ayega|ayenge|a|ja|jate|de|dete|ho|hota|kar|karte|milta|milti|pahunch|pohoch|bhej|आते|आती|आओगे|आएगा|आएंगे|आ|जा|जाते|दे|देते|हो|होता|कर|करते|पहुंच|भेज)"
                        r"|(?:mudiy|mudiad|mudila|varala|vara mat|vara mudi|varadh|varath|முடிய|வரல|வரமாட்ட|வர மாட்ட|வராது))")
_OPENS_WITH_YES = re.compile(r"^ (?:[|] )?(?:yes|yeah|yep|ya|yup|ok|okay|sure|right|correct(?! (?:the|my|this|that|address|it) )|perfect|haan|han|ha|ji|jee|theek|thik|sahi|हां|हा|जी|ठीक|सही|ஆமா[^ ]*|ஆம்|சரி[^ ]*|ஓகே|aama|ama|amam|sari|seri|saringa) (?!(?:nahi|not|नहीं|illa|இல்ல)[^ ]* )")
_PAYS_ONLINE = {"prepaid", "send_link", "no_cash", "no_visit", "later", "deliver", "thanks"}
_A_VISIT = re.compile(r"(?<= )(?:delivery|delivry|visit|day|date|din|tarikh|tareekh|nal|naal|डिलीवरी|दिन|तारीख|டெலிவரி|நாள்|நாளு|தேதி|டேட்)(?= )")
_ONLY_THAT = re.compile(r"(?<= )(?:only|just|bas|sirf|keval|mattum|matum|बस|सिर्फ|केवल|மட்டும்|மட்டும|(?:address|adress|pata|पता|एड्रेस) (?:hi|ही))(?= )")
_HOWEVER = re.compile(r"(?<= )(?:(?:but|however|par|lekin|magar|पर|लेकिन|मगर|aana|ana|ஆனா|ஆனால்) (?!(?:only|just|sirf|bas|सिर्फ|बस) )|(?:wrong|incorrect|galat|गलत|thappu|tappu|தப்பு|தவறு)(?= ))")
# "Yes, correct now. I will tell you the day later": a yes to the address, and no visit yet
_DAY_LATER = re.compile(r"^ (?:[|] )?(?=(?:[^ ]+ ){0,3}?(?:yes|yeah|yep|correct|right|perfect|haan|han|sahi|हां|हा|सही|ஆமா[^ ]*|ஆம்|aama|ama|amam|save|கரெக்ட்|சேவ்) )(?:[^ ]+ )*?(?:day|date|din|tarikh|tareekh|nal|naal|दिन|तारीख|நாள்|நாளு|நாளை|தேதி|டேட்|delivery|visit|डिलीवरी|டெலிவரி|kab ana|kab ayega|kab bhejna|कब आना|कब भेजना|eppo varanum|எப்போ வரணும்[^ ]*) ")
_WRONG_THING = re.compile(r"(?<= )(?<!nothing )(?<!nothing is )(?<!not )(?<!no )(?<!never )(?<!koi )(?<!isnt )(?:wrong(?:ly)?|incorrect|not (?:right|correct|ok|okay)|mistake|different|changed?|galat|ghalat|galti|alag|badal[^ ]*|badl[^ ]*|(?:sahi|theek|thik|teek|right|correct|ठीक|सही) (?:nahi|nahin|nhi|nai|नहीं|नही)|(?:seri|sari|correct|crct) (?:ila|illa|illai)|(?:சரி|கரெக்ட்) (?:இல்ல|இல்லை)|சரியில்[^ ]*|சரியா (?:இல்ல|இல்லை)|seriyilla|sariyilla|seriya illa|sariya illa|thappa|tappa|thappu[^ ]*|tappu[^ ]*|thapu|thapa|thavaru|vera|veru|mathanum|mathunga|mathu"
                          r"|गलत|ग़लत|गलती|अलग|बदल[^ ]*|தப்பு[^ ]*|தப்பா[^ ]*|தவறு[^ ]*|தவறா[^ ]*|வேற|வேறு|மாத்த[^ ]*|மாத்து[^ ]*|மாற்ற[^ ]*)"
                          r"(?! (?:nahi|nahin|nhi|nai|illa|illai|ila|tha|thi|irundhuchu|irundhadhu|irundhathu|before|earlier|last time|नहीं|नही|था|थी|இல்ல[^ ]*|இருந்த[^ ]*))(?= )")
_REST_IS_RIGHT = re.compile(r"(?<= )(?:rest|remaining|balance|everything else|all else|others|other things|other details|otherwise|baki|baqi|bakki|baaki|matha[^ ]*|matta[^ ]*|matra[^ ]*|matradhu|michadhu|micham|बाकी|बाक़ी|बाक़ी|மத்த[^ ]*|மற்ற[^ ]*|மிச்ச[^ ]*|மீதி[^ ]*)"
                            r"(?: [^ |]+){0,5}? (?:ok|okay|fine|right|correct|good|perfect|same|sahi|thik|theek|teek|barabar|sari|seri|saringa|ठीक|सही|बराबर|ओके|சரி[^ ]*|ஓகே|கரெக்ட்|கரெக்டா|கரெக்ட்டா)(?= )")
# not "theek hai, wahi rakho", which is a yes
_WRITE_THAT = re.compile(r"(?<= )(?<! theek )(?<! thik )(?<! tik )(?<! teek )(?<! thk )(?<! tk )(?<! sahi )(?<! ok )(?<! okay )(?<! acha )(?<! accha )(?<! achha )(?<! badhiya )(?<! right )(?<! ठीक )(?<! सही )(?<! ओके )(?<! अच्छा )(?<! बढ़िया )(?<! बढिया )(?<! haan )(?<! yes )(?<! sari )(?<! seri )(?<! சரி )(?<! ஓகே )(?:hai|h|he|है|irukku|iruku|இருக்கு) (?:to |तो )?(?:wahi|vahi|wohi|vohi|usi ko|वही|उसी को|adhaye|athaye|adhaiye|அதையே|அதயே) (?:likh|dal|daal|kar|rakh|लिख|डाल|कर|रख|pod|போட|எழுத)[^ ]*(?= )")


def _names_what_is_wrong(text: str) -> bool:
    """"The road is wrong, the rest is right", "there is a Jio Store now, write that": both sound like a yes and are none."""
    if _REST_IS_RIGHT.search(text) and _WRONG_THING.search(text):
        return True
    return any(_WRITE_THAT.search(f" {part} ") and not re.search(r" (?:jo|jaisa|जो|जैसा) ", f" {part} ") for part in text.split("|"))


def _part_is_wrong(words: Words) -> bool:
    words.take(w.NOTHING_WRONG)
    return words.has(w.NOT_QUITE) or _names_what_is_wrong(words.text)


# "Yes, just change the address", when we have read out the new address
_AN_ADDRESS = r"(?:address|adress|addres|adres|pata|location|पता|पते|एड्रेस|अड्रेस|ऐड्रेस|அட்ரஸ்|அட்ரஸ|முகவரி|முகவரிய|முகவரியை)"
_CHANGE_THE_ADDRESS = re.compile(rf"(?<= )(?:(?:change|update|correct|fix|save|edit|modify) (?:(?:only|just|the|my|this|that|new|to) )*{_AN_ADDRESS}"
                                 rf"|{_AN_ADDRESS} (?:(?:only|hi|ko|to|bas|sirf|mattum|matum|just|ही|को|तो|बस|सिर्फ|மட்டும்|மட்டும|a|ah|ai) )*(?:change|update|save|correct|badal|badlo|badaliye|badliye|badlna|badalna|badla|maathu|mathu|maatthu|maata|maatha|matha"
                                 rf"|बदल|बदलो|बदलिए|बदलिये|बदलना|चेंज|अपडेट|सेव|மாத்த|மாத்து|மாற்று|சேஞ்ச்|சேவ்|அப்டேட்))")
# "I never changed the address", to a card with another one. With "you" it says that we did not do it yet.
_ADDRESS_KEPT = re.compile(
    rf"(?<= )(?:i|we|ive|weve|nobody|noone|no one) (?:(?:have|had|did|even|ever) )?(?:didnt|did not|never|havent|have not|hadnt|not|even|dont|changed|asked) (?:(?:even|ever|ask|asked|tell|told|say|said|want|wanted|request|requested|to|you|u|for|a|any) )*"
    rf"(?:(?:change|changed|changing|touch|touched|update|updated|edit|edited|modify|modified|replace|replaced) )(?:(?:of|the|my|our|any|this|that|delivery|home|in) )*{_AN_ADDRESS}(?= )"
    rf"|(?<= ){_AN_ADDRESS} (?:(?:to|ko|hi|bhi|abhi|ab|tak|अभी|अब|तक|innum|inum|இன்னும்|nan|mai|main|maine|mene|nanga|enga|तो|को|ही|भी|मैंने|நான்|நாங்க|naa|na) )*(?:(?:change|chng|badal|badla|badli|badle|चेंज|बदला|बदली|बदल) (?:(?:hi|ही|to|bhi) )?(?:nahi|नहीं)(?: (?:kiya|kia|kara|kiye|karaya|karwaya|किया|कराया|करवाया|bola|boli|kaha|बोला|कहा))?(?: (?:maine|mene|apne|ap|tumne|hai|h|tha|मैंने|आपने|है|था))*"
    r"|(?:nahi|नहीं) (?:badla|badli|change kiya|change kia|बदला|चेंज किया)|(?:matha|mathala|mathave|mathavey|matala|matave|change|changu|மாத்த|மாத்தல|மாத்தவே|மாத்தலை|மாற்ற|மாற்றவே|மாற்றவில்லை|சேஞ்ச்)(?: (?:pana|panna|pannala|panala|pannave|panave|பண்ணல|பண்ணவே|பண்ணலை|illa|illai|ila|இல்ல|இல்லை|sollala|solala|சொல்லல|nan|நான்|neenga|நீங்க))*)(?= [|]| $)")
# "Why did you change my address?", "who put another address there?"
_WHO_CHANGED_IT = re.compile(
    rf"(?<= )(?:why|who|y|how come) (?:(?:did|have|has|is|are|was|were|you|u|they|he|someone|guys) )*(?:changed?|changing|updated?|edited?|replaced?|touched?|put|modified) (?:(?:the|my|our|this|that|a|another|some|other|wrong|new|different|in) )*{_AN_ADDRESS}(?= )"
    rf"|(?<= ){_AN_ADDRESS} (?:(?:to|ko|तो|को|apne|ap|आपने|neenga|நீங்க) )*(?:kyu|kyun|kyon|kisne|kis ne|kyo|क्यों|क्यूं|किसने|yen|en|yean|yar|yaru|ஏன்|யார்|யாரு) (?:badal|badla|badli|badle|change|mathu|mathi|matha|बदल|बदला|चेंज|மாத்து|மாத்தி|மாத்தின|மாற்றி|சேஞ்ச்)[^ |]*(?= )"
    rf"|(?<= )(?:kyu|kyun|kyon|kisne|kis ne|kyo|क्यों|क्यूं|किसने|yen|en|yean|yar|yaru|ஏன்|யார்|யாரு) (?:(?:mera|meri|hamara|apne|ap|मेरा|हमारा|आपने|en|ennoda|என்|என்னோட) )*{_AN_ADDRESS} (?:badal|badla|badli|badle|change|mathu|mathi|matha|बदल|बदला|चेंज|மாத்து|மாத்தி|மாத்தின|மாற்றி|சேஞ்ச்)[^ |]*(?= )")
_ABOUT_ADDRESS = re.compile(rf" {_AN_ADDRESS}(?:s|le|la|l|ல|ல்|ku|க்கு)? ")
# "Where did Lake Road come from?", "why did you write 11 in it?", to an address we just showed.
_NOT_MINE = re.compile(
    r"(?<= )(?:where|how) (?:did|has|does|is|from) [^|]{0,60}?(?:come|came|coming|get in|got in|added)(?= )"
    r"|(?<= )(?:kaha|kahan|kaise|kidhar|कहां|कहाँ|कैसे|किधर) (?:se )?(?:से )?(?:aya|ayi|aye|agaya|a gaya|a gya|aa gaya|a raha|a gayi|आया|आयी|आई|आ गया|आ गई|आ रहा|आ रही)(?= )"
    r"|(?<= )(?:enga|engae|enge|engerundhu|engirundhu|epdi|eppadi|எங்க|எங்கே|எங்கிருந்து|எப்படி)(?: (?:irundhu|irunthu|erundhu|இருந்து|ருந்து))? (?:varudhu|varuthu|vandhuchu|vanthuchu|vandhadhu|vanthathu|vandhudhu|வருது|வந்துச்சு|வந்தது|வந்துது)(?= )"
    r"|(?<= )(?:why|y) (?:(?:did|have|has|are|you|u|they|it|the) )*(?:write|wrote|written|writing|put|add|added|adding|type|typed|mention|mentioned|enter|entered|show|showing|says?|saying)(?= )"
    r"|(?<= )(?:kyu|kyun|kyon|kyo|क्यों|क्यूं|yen|yean|en|ஏன்) (?:likh|jod|dal|daal|add|लिख|जोड़|जोड|डाल|ऐड|एड|podu|pott|ezhudh|eludh|ezhuth|eluth|serth|போட்|எழுத|சேர்த்|சேத்)[^ |]*(?= )")
_BY_YOU = re.compile(r" (?:you|u|ap|apne|apney|tumne|tum|neenga|ninga|nenga|yet|still|abhi|ab|inum|innum|आपने|आप|तुमने|अभी|अब|நீங்க|நீங்கள்|இன்னும்) ")
_IF_NOT_THERE = re.compile(r"(?<= )(?:if|when|since|as) (?:(?:you|u|they|the courier|it is|its|thats|that is) )?(?:guys )?(?:dont|do not|cant|cannot|wont|will not|not)"
                           r"(?: (?!(?:send|take|give|ship) (?:(?:it|this|that|the|my|parcel|order) )*back)(?:come|deliver|reach|go|serve|send|do|possible|serviceable|available|be|able|to|it|this|that|there|here|my|the|in|pincode|area|place|address|parcel))*(?= )")
_HOURS_OF_A_SLOT = re.compile(r" (?:slot|slots|स्लॉट|ஸ்லாட்) ")
# "Yes, and maybe ring the bell this time" asks for something more; the yes stays a yes.
_MAYBE_ALSO = re.compile(r"(?<=\|) (?:and )?(?:maybe|may be|perhaps) (?:(?:actually|also|even|just|please|pls|then) )*(?=(?:ask|tell|ring|call|knock|let|have|get|remind|try|use) )|(?<= and) (?:maybe|may be|perhaps) (?:(?:actually|also|even|just|please|pls|then) )*(?=(?:ask|tell|ring|call|knock|let|have|get|remind|try|use) )")
# "Yes, the new address and this evening": the address we showed, not another one.
_YES_NEW_ADDRESS = phrases("/(?:(?<= yes )|(?<= han )|(?<= haan )|(?<= ok )|(?<= okay )|(?<= ama )|(?<= sari )|(?<= हां )|(?<= जी )|(?<= ओके )|(?<= ஆமா )|(?<= ஆம் )|(?<= சரி ))(?:\\| )?(?:the )?(?:new address|naya pata|naya address|नया पता|नया एड्रेस|नया address|puthu address|pudhu address|புது அட்ரஸ்|புது address|புதிய முகவரி)(?= (?:\\||and|aur|with|at|on|in|today|tomorrow|aj|kal|और|आज|कल|hi|ही|இன்*|நாளை*|$))/")
# "No idea what it is, send it back" does not ask for more time.
_NO_IDEA_WHAT = re.compile(r" (?:no idea|dont know|do not know|idk|no clue|pata nahi|pata nhi|pta nahi|pta nhi|पता नहीं|theriyala|theriyathu|teriyala|தெரியல|தெரியாது)(?= (?:[^ |]+ ){0,1}(?:what|who|why|how|where|kisne|kisme|kis ne|kaun|kyu|kyun|kaise|kaha se|kahan se|kya hai|किसने|कौन|क्यों|कैसे|कहां से|क्या है|yaru|yaa?r|enna|யாரு|யார்|என்ன) )")
_HMM = phrases("hmm, hm, umm, um, uh, ok, okay, oh, ஹ்ம், ஹ்ம்ம், हम्म, हं")
_POLITE = phrases("bhai, bhaiya, yaar, please, pls, plz, ji, sir, ye, yeh, ab, abhi, sab, sab kuch, sara, ye natak, drama, natak, ये, यह, अब, अभी, सब, सब कुछ, सारा, नाटक, ड्रामा, भाई, जी, यार, प्लीज, कृपया, idhellam, ithellam, idhelam, ellathayum, ellam, idha, இதெல்லாம், இது எல்லாம், எல்லாத்தையும், எல்லாம், இத, இதை")
_VENDAM_ALONE = phrases("வேண்டாம், வேணாம், வேணா, வேண்டா, vendam, venam, venda, vena, vendaam")
_JOINERS = phrases("and, then, but, also, aur, phir, fir, par, lekin, bas, और, फिर, पर, लेकिन, बस, மற்றும், பிறகு, அப்புறம், ஆனா, ஆனால், appuram, aana")
_AROUND_STOP = phrases("arre, are, arey, samjhe, samjhi, samjha, samajh gaye, understood, got it, अरे, समझे, புரியுதா, puriyudha, actually, no, nope, enough, just, kindly, now, right now, everything, hey, hello, bas, abhi, bus, வேண்டாம், போதும், podhum")
_NUMBER_NO = re.compile(r"(?<= )(gate|flat|lift|door|shop|room|house|tower|block|lane|plot|street|building) no(?= \w+ )")
# "Haan, ghar par rahunga": here "par" means "at". Alone it means "but".
_YA_BETWEEN = re.compile(r"(?<=[^ |] )(?<!ok )(?<!oh )(?<!are )(?<!arre )(?<!haan )(?<!yes )(?<!hmm )(?<!ha )(?:ya|या)(?= (?!(?:ok|okay|sure|yes|fine|correct|right|please|pls|confirm|it|its|that|thats|done|haan|sari|good|great|cool|thanks)(?= ))[^ |])")    # "9 ya 11": or, not yes
_ALL_ELSE_FINE = re.compile(r"(?<= )(?:everything|every thing|all|rest|rest all|all else|everything else|sab|baki sab|baaki sab|ellam|எல்லாம்|सब|बाकी सब)(?: (?:is|are|looks|look|else|kuch|sahi|thik|theek|tik|hai|h|है|ठीक|सही|ok|okay|fine|good|correct|right|perfect|great|sari|சரி))+ (?:but|only|just|bas|(?=except)|lekin|par|magar|aana|aanaa|ana|पर|लेकिन|बस|मगर|ஆனா|ஆனால்)(?= )")
_FILL = (r"(?:(?:yes|yeah|ya|ok|okay|k|sure|fine|no|nope|sorry|wait|hey|but|so|please|pls|plz|just|actually|sir|bro|haan|han|ha|ji|nahi|nahin|arre|are|bhai|bhaiya|yar|yaar|par|lekin|magar|thik|theek|hai|to|na|"
         r"sari|ama|aama|illa|aiyo|anna|ana|aana|vendam|हाँ|हां|जी|ठीक|है|नहीं|अरे|भाई|पर|लेकिन|मगर|तो|प्लीज|प्लीज़|कृपया|चलो|ஆமா|ஆமாம்|சரி|ஓகே|இல்ல|இல்லை|ஐயோ|அண்ணா|ஆனா|ஆனால்|வேண்டாம்|வேணாம்|ப்ளீஸ்|தயவுசெய்து) )*")
_THEN = (r"(?: (?:it|that|this|them|him|anyone|now|yet|today|tomorrow|then|anymore|again|please|pls|plz|sir|bro|on that day|that day|on this day|this day|at that time|that time|the parcel|the order|parcel|order|over|here|"
         r"abhi|ab|aaj|aj|kal|us din|us time|bhai|yar|yaar|ji|na|hai|isko|ise|ippo|ippa|naalaikku|nalaikku|anna|अभी|अब|आज|कल|उस दिन|भाई|जी|ना|है|प्लीज|प्लीज़|इसे|இப்போ|இப்ப|நாளைக்கு|அண்ணா|ப்ளீஸ்|சார்))*")
_DO_NOT_COME = re.compile(rf" {_FILL}(?:(?:[^|]* (?:so|isliye|to|इसलिए|அதனால|adhanala) )?{_FILL}"      # a whole clause: "ok, don't come", not "don't come without calling"
    r"(?:(?:dont|do not|never|you should not|no need to|not going to) (?:come|send|deliver|bring|book|schedule|visit|dispatch|ship)|(?:dont|do not|never) confirm|no need to confirm yet|"
    r"(?:(?:abhi|ab|kal|aaj|aj|us din|us time|phir|parcel|order|isko|ise|delivery) )*(?:mat|mt|nahi|nahin|nhi) (?:ao|aao|aana|ana|aiye|aaiye|aiyega|aaiyega|bhejo|bhejna|bhejiye|bhejiyega|bhej dena|lao|lana|laiye|karo|karna|book karo|book karna|deliver karo|deliver karna)|"
    r"(?:(?:abhi|kal|us din|parcel|order) )*(?:aana|ana|bhejna|lana|book karna|deliver karna) (?:mat|nahi|nahin|nhi|mana)|"
    r"(?:(?:अभी|अब|कल|आज|उस दिन|फिर|पार्सल|ऑर्डर|इसे) )*(?:मत|नहीं|नही|ना) (?:आओ|आना|आइए|आइये|आइएगा|भेजो|भेजना|भेजिए|भेजिएगा|लाओ|लाना|लाइए|करो|करना|बुक करो|बुक करना)|(?:(?:अभी|कल|उस दिन) )*(?:आना|भेजना|लाना) (?:मत|नहीं|मना)|"
    r"(?:(?:naalaikku|nalaikku|ippo|ippa|annaiku|annikku|anniki|parcel) )*(?:vara|anuppa|anupa|kondu vara|book panna|panna)(?:dheenga|deenga|theenga|dhinga|dinga|thinga|vendam| vendam| vendaam| venam)|"
    r"(?:(?:நாளைக்கு|இப்போ|இப்ப|அன்னைக்கு|பார்சல்|பார்சலை) )*(?:வராதீங்க|வராதிங்க|வராதீர்கள்|வர வேண்டாம்|வர வேணாம்|அனுப்பாதீங்க|அனுப்ப வேண்டாம்|அனுப்ப வேணாம்|கொண்டு வராதீங்க|புக் பண்ணாதீங்க|புக் பண்ண வேண்டாம்)))" + _THEN + r" ")
# "Change it": a yes when the card shows a change, and none when it shows a visit.
_CHANGE_IT = re.compile(rf" {_FILL}" r"(?<! no )(?<! nahi )(?<! nahin )(?<! नहीं )(?<! illa )(?<! இல்ல )(?<! இல்லை )(?:(?:please|pls) )?(?:change|modify|edit|alter|badlo|badal do|badliye|badal dijiye|badalna hai|change karo|change kar do|change karna hai|change kijiye|maathunga|mathunga|matthunga|maatunga|maathanum|change pannunga|change pannanum|"
    r"बदलो|बदल दो|बदलिए|बदल दीजिए|बदलना है|चेंज करो|चेंज कर दो|மாத்துங்க|மாற்றுங்கள்|மாத்தணும்|மாத்தனும்|மாத்தி குடுங்க|சேஞ்ச் பண்ணுங்க)" + _THEN + r" ")
_STAY_AWAY = re.compile(rf" {_FILL}"                    # the whole clause as an answer to "which day?"
    r"(?:(?:abhi|ab|parcel|order|isko|ise|ippo|ippa|ipo|अभी|अब|पार्सल|ऑर्डर|இப்போ|இப்ப|பார்சல்|பார்சலை) )*"
    r"(?:(?:dont|do not|you should not|no need to|not going to) (?:come|send|deliver|bring|dispatch|ship)|"
    r"(?:mat|mt|nahi|nahin|nhi) (?:ao|aao|aana|ana|aiye|aaiye|aiyega|aaiyega|bhejo|bhejna|bhejiye|bhejiyega|lao|lana|laiye)|(?:aana|ana|bhejna|lana) (?:mat|nahi|nahin|nhi|mana)|"
    r"(?:मत|नहीं|नही|ना) (?:आओ|आना|आइए|आइये|आइएगा|भेजो|भेजना|भेजिए|भेजिएगा|लाओ|लाना|लाइए)|(?:आना|भेजना|लाना) (?:मत|नहीं|मना)|"
    r"(?:vara|anuppa|anupa|kondu vara)(?:dheenga|deenga|theenga|dhinga|dinga|thinga|vendam| vendam| vendaam| venam)|"
    r"(?:வராதீங்க|வராதிங்க|வராதீர்கள்|வர வேண்டாம்|வர வேணாம்|அனுப்பாதீங்க|அனுப்ப வேண்டாம்|அனுப்ப வேணாம்|கொண்டு வராதீங்க))"
    r"(?: (?:it|this|that|them|him|anyone|now|yet|again|anymore|please|pls|plz|sir|bro|the parcel|the order|my parcel|my order|parcel|order|over|here|abhi|ab|bhai|yar|yaar|ji|na|hai|isko|ise|ippo|ippa|ipo|anna|"
    r"अभी|अब|भाई|जी|ना|है|प्लीज|प्लीज़|इसे|இப்போ|இப்ப|அண்ணா|ப்ளீஸ்|சார்))* ")
_JUST_NOW = re.compile(r" (?:now|yet|abhi|अभी|ippo|ippa|ipo|இப்போ|இப்ப)(?= )")
_NTH_IN_TAMIL = re.compile(r"(?<= )(\d{1,2}) ஆம்(?= தேதி)")           # "24ஆம் தேதி" is the 24th, though ஆம் alone is "yes"
_AT_A_PLACE = re.compile(r"(?<= )(ghar|gate|geat|phone|number|time|samay|address|adress|pata|pate|pte|office|shop|dukan|dukaan|whatsapp|jagah|darwaze|darwaza|society|desk|"
                         r"घर|गेट|फोन|फ़ोन|नंबर|समय|टाइम|पता|पते|ऑफिस|दुकान|जगह|दरवाजे|दरवाज़े|सोसाइटी|व्हाट्सएप) (?:par|pr|पर)(?= )")
_TRAILS_OFF = re.compile(r" (?:but|lekin|lekhin|magar|however|लेकिन|मगर|परंतु|ஆனா|ஆனால்|anaal|anal)(?= [| ]*$)| (?:ama|aama|amam|aamam|seri|sari|correct|yes)(?: [|])? ana(?= [| ]*$)|"        # "yes ok but"
                         r" (?:yes|yeah|ha|haan|han|ok|okay|ji|hai|h|thik|theek|sahi|हां|हाँ|जी|ठीक|है|सही|ओके) (?:par|pr|पर)(?= [| ]*$)")
_THEY_CALL = re.compile(r" (?:call|phone|fone|ring|कॉल|फोन|फ़ोन) (?:me |us |back )?(?:karega|karenge|karegi|kare|karwa|karva|ayega|aega|करेगा|करेंगे|करेगी|करे|करवा|आएगा)[^ ]*(?= )| (?:call|phone|கால்|போன்|ஃபோன்) (?:pannuva|panuva|varuma|panna soll|panna soln|பண்ணுவ|வருமா|பண்ண சொல்ல)[^ ]*(?= )"
                        r"| (?:someone|somebody|anyone|rider|he|they|person|who) (?:will |would |can |to |should )?(?:call|phone|ring)s?(?: (?:me|us|back))?(?= )")
_BEFORE_THEY_COME = re.compile(r" (?:before|first|when|while|pehle|pahle|phle|ake|akar|aane|ane|aake|पहले|आने|आकर|முன்னாடி|முன்|munnadi|munna|varum|varadh|varath|வரும்|வர்ற|வருவ)[^ ]* ")
# "Call me first, otherwise I won't be home": why, and no "no" to us.
_OTHERWISE = re.compile(r"(?<=[^ ] )(?:nahi toh?|nahin toh?|nhi toh?|warna|varna|otherwise|or else|नहीं तो|नही तो|वरना|illana|illanna|illati|illatti|இல்லன்னா|இல்லனா|இல்லாட்டி|இல்லைனா|இல்லைன்னா) [^|]*?(?:nahi|nahin|nhi|not|wont|cant|नहीं|नही|illa|illai|matten|maa?ten|இல்ல|மாட்டேன்|மாட்டோம்|out|bahar|cancel|gone|leave|nikal)[^|]*(?= [|]| $)")
# "When he came I was out": no question.
_WHEN_THEY_CAME = re.compile(r"(?<= )when(?= (?:he|she|they|someone|somebody|(?:the |ur |your |delivery |courier )*(?:rider|boy|guy|man|person|agent|driver|courier|parcel)) (?:had |has |have |was )?(?:came|come|called|reached|arrived|rang|visited|tried|knocked)(?= ))")
_THEY_TOOK_IT_BACK = re.compile(r"(?<= )(?:wapas|vapas|wapis|return|वापस) (?:le gaye|le gaya|le gya|le gye|le ja chuke|lekar gaye|kyu|kyon|ले गए|ले गये|ले गया|क्यों)(?= )")
_PINCODE_THERE_IS_WRONG = re.compile(r" (?:pin ?code|pin|zip ?code|पिनकोड|पिन कोड|पिन|பின்கோடு|பின்கோட்|பின் கோடு|பின்கோடே) (?:(?!sahi|right|correct|ok|thik|theek|seri|sari|same|सही|ठीक|சரி)[^ |]+ ){0,6}?(?:wrong|incorrect|galat|गलत|thap+[au]|thavar[au]|தப்ப[^ ]*|தவற[^ ]*) ")
_WHY_NOT = re.compile(r"(?<= )(?:why not|ky[ou]+n? nahi+n?|kyo nahi|क्यों नहीं|क्यूं नहीं|क्यों नही)(?= (?:\||$))")          # "Why not" says yes, "why not today?" asks
_WEB_LINK = re.compile(r"(?:https?://|www\.|maps\.app|goo\.gl/)\S+", re.IGNORECASE)
_QUESTIONS = (("trust", w.NO_TRUST), ("call_time", w.ASK_CALL_TIME), ("payment_changed", w.IS_PAYMENT_CHANGED), ("saved", w.IS_IT_SAVED), ("how_got", w.ASK_HOW_GOT), ("open_box", w.ASK_OPEN_BOX), ("rider", w.ASK_RIDER), ("which_address", w.ASK_WHICH_ADDRESS), ("hour", w.ASK_HOUR), ("when", w.ASK_WHEN), ("why", w.ASK_WHY), ("amount", w.ASK_AMOUNT), ("item", w.ASK_ITEM), ("who", w.ASK_WHO), ("where", w.ASK_WHERE), ("explain", w.NOT_CLEAR), ("nothing_more", w.ASK_NOTHING_MORE))


_STOP_MISTYPED = re.compile(r"\W*(?:stpo|sotp|stopp+|sto+op|sttop|tsop|st0p|stp|sstop|stop[a-z])\W*", re.IGNORECASE)      # the word alone


_COMPLAINTS = (("missing", w.MISSING), ("extra_money", w.EXTRA_MONEY), ("rude", w.RUDE), ("collect", w.COLLECT), ("bereaved", w.BEREAVED), ("upset", w.UPSET))


_START = re.compile(r"\W*(?:please |pls |plz )?(?:start|unstop|resume|restart|subscribe|शुरू|chalu)(?: (?:again|messages?|messaging|chat|karo|please|pls|plz))*\W*", re.IGNORECASE)


def _no_calls(words: Words) -> bool:
    """Takes "do not call me" out. Not "do not call before 10" or "call him, not me": those set a limit, or are about others."""
    places = set()
    start = 0
    for clause in words.text.split("|"):
        if not w.CALL_LIMITS.search(clause):
            alone = Words(clause)
            alone.text = f" {clause.strip()} "
            places |= {start + place for place in alone.places(w.NO_CALL_ME)}
        start += len(clause.split()) + 1                      # the bar counts as a word
    words.hide(places)
    return bool(places)


_ISNT = "(?:nahi|nahin|nhi|nai|not|no|illa|illai|illappa|नहीं|नही|இல்ல|இல்லை|இல்லப்பா)"
_CITY_NOT_CITY = (re.compile(rf"(?P<wrong>[^|]+?) (?:me |mein |में |la |ல )?{_ISNT} (?:[|] )?(?:its |it is |ye |yeh |ये |यह |idhu |ithu |இது )?(?P<right>[^|]+)"),
                  re.compile(rf"(?:its |it is )?(?P<right>[^|]+?) (?:hai |है )?(?:[|] )?{_ISNT} (?P<wrong>[^|]+)"))


_NEVER_SAID = re.compile(r" (?:never|not|cant|cannot|wont|didnt|havent|dont|when|did|if|have|nahi|nahin|nhi|kab|na|नहीं|नही|कब|eppo|eppa|எப்ப|எப்போ|எப்போது)(?: (?:i|maine|mene|main|have|did|ever|even|मैंने|naa?n|நான்))* $")


_ASKING = re.compile(r" (?:(?:and|but|so|then|ok|okay|no|oh|wait|hey|sir|bhai) )*(?:why|what|whats|how|who|whos|when|which|where|will i|will u|will you|will it|will they|would i|do i|do u|do you|does|is it|is there|are you|are u|r u|if i|can i) "
                     r"|[^|]* (?:kyu|kyun|kyo|kyon|kya|kab|kitna|kitne|kitni|kaise|kisne|kaun|yen|yaen|yean|enna|eppo|eppadi|evlo|evalo|evvalavu|ஏன்|என்ன|எப்ப|எப்போ|எப்படி|எவ்வளவு|எவ்ளோ|क्यों|क्यूं|क्यूँ|क्या|कब|कितना|कितने|कितनी|कैसे|किसने|कौन) ")


# "Nahi chahiye return": "I don't want it, return" or "I want no return". The question is asked again.
_NOT_WANTED_RETURN = re.compile(r" (?:nahi|nahin|nhi|नहीं|नही) (?:chahiye|chaiye|chahie|चाहिए|चाहिये) (?:return|cancel|रिटर्न|वापसी|कैंसिल)(?= (?:[|]|$))")


_BARE_VENDAM = re.compile(r"^[ |]*(?:(?:illa|illai|இல்ல|இல்லை|ippo|இப்போ|இப்ப|onnum|ஒன்னும்|edhuvum|எதுவும்)[ |]+)*(?:ve+nda[am]*m?|ve+nam|ve+na|வேண்டாம்|வேணாம்|வேணா|வேண்டாங்க|வேணாங்க)"
                          r"(?:[ |]+(?:vendam|venam|வேண்டாம்|வேணாம்|nga|ங்க|pa|ba|bro|sir|anna|ma|da|ippo|இப்போ|இப்ப|thanks|நன்றி))*[ |]*$")
_MONEY = r"(?:paisa|paise|pese|paisy|money|amount|पैसा|पैसे|रुपये|रुपए)"
_PANAM = r"(?:panam|kasu|பணம்|காசு)"
_REFUND = re.compile(                                     # about money they expect to get, not about money they have to pay
    r" (?:refund[^ ]*|money back|रिफंड|रिफ़ंड|ரீஃபண்ட்|ரிஃபண்ட்|ரீபண்ட்"
    rf"|{_MONEY} (?:[^ |]+ ){{0,3}}(?:wapas|vapas|wapis|vapis|return|back|वापस|वापिस|रिटर्न)"
    rf"|{_MONEY} (?:[^ |]+ ){{0,3}}(?:kab|कब) (?:tak |तक )?(?:[^ |]+ )?(?:a+y?eg|a+y?en|mile|आए|आये|मिले)"
    rf"|(?:kab|कब) (?:tak |तक )?(?:mer[aei] |मेर[ाेी] )?{_MONEY} (?:a+y?eg|a+y?en|mile|आए|आये|मिले)"
    rf"|{_PANAM} (?:[^ |]+ ){{0,2}}(?:thirumb|thirup|return|திரும்ப|திருப்பி)"
    rf"|{_PANAM} (?:[^ |]+ )?(?:eppo|eppa|epo|epa|எப்போ|எப்ப|எப்போது) (?:[^ |]+ )?(?:varum|kidaik|கிடைக்|வரும்)"
    r"|(?:when|how|where) (?:[^ |]+ ){0,2}(?:do|will|can|would|shall|should|does) (?:[^ |]+ ){1,2}(?:get|receive|return|refund|give me|give back) (?:back )?(?:my|the) (?:money|amount)"
    r"|(?:when|how long|how many days|how soon) (?:[^ |]+ ){0,3}(?:my|the) (?:money|amount) (?:[^ |]+ ){0,2}(?:come|credited|reach|returned|back|arrive|here)"
    r"|(?:give me|send me|return|refund) (?:my|the) (?:money|amount))[^ |]* ")
_NEXT_WEEK = re.compile(r" (?:next|coming|following|agle|agla|agli|adutha|varra|vara|week|hafte|after|अगले|अगला|अगली|हफ्ते|அடுத்த|வர்ற|வரும்|வாரம்|\d+[^ ]*) ")


def _only_asks(words: Words, places: set) -> bool:
    """True when each clause with one of these places is a question. "Why return?" must never send a parcel back."""
    clauses = [f" {clause.strip()} " for clause in words.text.split("|")]
    return bool(places) and all(_is_question(words, place) or _ASKING.match(clauses[_clause_at(words, place)]) for place in places)


def _asked_there(words: Words, match) -> bool:
    """True for "I never said yes", "when did I say yes" and with a question mark right behind these words."""
    if _NEVER_SAID.search(words.text[:match.start()]) or re.match(r" (?:nahi|nahin|nhi|kab|नहीं|नही|कब|illa|illai|இல்ல|இல்லை)(?= )", words.text[match.end():]):
        return True
    end = words.spans[words.text.count(" ", 0, match.end()) - 1][1]
    return "?" in words.raw[end:end + 2]


def _other_city(words: Words) -> bool:
    """"Mumbai nahi, Patna hai": the pincode we took from the order cannot be right either."""
    if re.search(r"\d{6}", words.text):
        return False
    return any(CITIES.search(f" {match['wrong'].strip()} ") and CITIES.search(f" {match['right'].strip()} ")
               for pattern in _CITY_NOT_CITY for match in pattern.finditer(words.text))


def says_start(message: str) -> bool:
    """START after an earlier STOP. Only asked about people who opted out."""
    return bool(_START.fullmatch(message)) or Words(message).has(w.START_AGAIN)


_NUMBER_IS_FINE = re.compile(r"(?<= )(?:\d+)(?:th|st|nd|rd)? (?:(?:is|it|will|would|be|do|hai|also|for|me|us|that) )*(?:fine|good|great|works?|done|right|final|better|best|suits?|perfect|correct|ok|okay|do|சரியா இருக்கும்)(?= )")


def says_stop(message: str) -> bool:
    """True for "stop writing to me", also inside a longer message. Not for "stop the delivery" or "bus stop"."""
    if _STOP_MISTYPED.fullmatch(message):
        return True
    words = Words(message)
    words.take(w.NOT_STOP)
    if words.has(w.STOP):
        return True
    if not message.isupper() and "STOP" in words.raw.split():   # the word we tell customers to send, in capitals
        return "stop" in words.text.split()
    words.take(w.GREETING)
    words.take(w.THANKS)
    words.take(w.STOP_ALONE)
    before = Words(message)
    before.take(w.NOT_STOP)
    for clause, original in zip(words.text.split("|"), before.text.split("|")):
        rest = Words(clause.replace("~", " "))
        rest.take(w.FILLER)
        rest.take(_AROUND_STOP)
        if w.STOP_ALONE.search(original) and not rest.left():
            return True
    calm = Words(message)
    disturbed = calm.take(w.DISTURB)
    for pattern in (w.ME, w.FILLER, w.GREETING, w.THANKS, _POLITE, _AROUND_STOP):
        calm.take(pattern)
    if disturbed and not calm.left():
        return True
    whole = Words(message)
    closing = whole.take(w.CLOSE_IT)
    whole.take(_POLITE)
    return closing and not whole.left()


# "is return free", "charge lagega kya", "return free ah": on a phone the question mark is often left out.
_BUT = r"(?:(?:ok|okay|but|and|so|then|no|sir|bhai|bhaiya|par|lekin|magar|aur|aana|ana|ji|पर|लेकिन|और|जी|ஆனா|ஆனால்|[|]) )*"        # not "yes": it answers our card
_NO_MARK = re.compile(
    rf"^ {_BUT}(?:(?:is|are) (?:it (?!booked|confirmed|done|fixed)|there|this|that|the|my|return|returning|pickup|exchange|any)|(?:will|would|do|am|can|could|should|must) i|will (?:my|they|it|the|there|someone|anyone)|does|did (?:you|he|they|the)"
    r"|(?:what|when|how|who|where|why|which) (?:is|are|was|will|do|does|did|can|should|would|much|many|long|to|about|else|happens|day|time))(?: [^ |]+)+ $"
    rf"|^ {_BUT}(?:kya|क्या) (?!(?:kar|bol|bat|ho gaya|कर|बोल|बता))[^|]* $"
    r"|(?: [^ |]+)+ (?:kya|क्या)(?: (?:hai|hoga|ji|bhai|bhaiya|sir|है|होगा|जी|भैया))? $"
    r"|^[^|]* (?:kab|kaise|kitna|kitne|kitni|kaun|कब|कैसे|कितना|कितने|कितनी|कौन) (?!(?:bhi|b|भी|se|से|na|ना) )[^|]* $"
    r"|(?: [^ |]+)* (?:(?!amma)[^ |]+(?:numa|yuma|guma|kuma|ruma|duma|lama|ingala|eengala|uvangala|uvingala)|[^ |]+(?:ணுமா|யுமா|குமா|ருமா|டுமா|லாமா|வீங்களா|வாங்களா|றீங்களா)|(?:free|safe) (?:ah|a|aa)|ஃ?ப்ரீயா)(?: (?:sir|anna|bro|சார்|அண்ணா))? $")


_PLAIN_YES = re.compile(r" (?:yes|yeah|yep|haan|han|ha|ji ha|हां|हा|ஆமா[^ ]*|ஆம்|aama|ama|amam) ")


# Words beside "no problem" or "don't worry" that say nothing of their own.
_NOTHING_MORE = {"|", "~", "sir", "madam", "mam", "maam", "ji", "bhai", "bhaiya", "boss", "bro", "anna", "akka", "please", "pls", "plz", "it", "is", "so", "to", "सर", "मैडम", "जी", "भाई", "भैया", "तो", "சார்", "மேடம்", "அண்ணா", "ங்க", "thanks", "ok", "okay"}


def _bars(match) -> str:
    """Words that say nothing, turned into the end of a clause: what follows starts afresh."""
    return " ".join("|" for _ in match.group().split())


# "I want it back" once we ask about sending it back: they want the parcel. "I want it back with the seller" is the return.
_WANTS_IT_BACK = re.compile(r"(?<= )(?:i|we) (?:(?:will|would like to|want to|can|still|do) )*(?:take|have|get|want|need) (?:it|this|my parcel|the parcel|my order) back(?= (?:[|~]|$|now|please|sir|home))")


def _takes_it(words: Words, words_said: Words) -> bool:
    """"Shall we send it back?" - "yes, I will take it": they want the parcel. "Yes, I will take another one" is for the
    return, and so is a sentence that names the return itself."""
    if words_said.has(w.TAKES_OTHER) or words.has(w.RETURN) or words.has(w.RETURN_AGAIN) or words.has(w.DONT_WANT) or words.has(w.NOT_ORDERED):
        return False
    return bool(words.has(w.TAKES_IT))


def _with_mark(message: str) -> str:
    """Puts the question mark behind a short message that is plainly a question."""
    return f"{message.rstrip()}?" if "?" not in message and len(message.split()) <= 12 and _NO_MARK.search(Words(message).text.replace("| ", "").replace(" |", "") if message.rstrip().endswith(".") else Words(message).text) else message


_SEND_NOBODY = re.compile(r" (?:dont|do not|no need to|kisi|kisiko|kisko|किसी|yaaraiyum|yaarayum|yarayum|yaraiyum|yaaryum|yaarum|yarum|யாரையும்|யாரும்) ")
_PLEASE = re.compile(r" (?:(?:please|pls|plz|never|mind|ok|okay|sorry|ji|sir|bhai|so|and|hi|hello|प्लीज|जी|ப்ளீஸ்|pa) )+")
_FOR_NOW = re.compile(r" (?:now|yet|abhi|filhal|philhal|अभी|फिलहाल|ippo|ipo|இப்போ|இப்ப) ")


_EXACTLY = re.compile(r"(?<![^ ])(?:theek|thik|thek|teek|ठीक|sahi|सही|correct|correcta|crt|கரெக்டா|சரியா)(?![^ ])")
# "Nahi, mujhe theek 6 baje chahiye": here "theek" is "exactly" and agrees to nothing
_EXACTLY_AT = re.compile(r"(?<= )(?:theek|thik|thek|teek|ठीक|sahi|सही|correct|correcta|crt|கரெக்டா|சரியா) (?=\d\d?(?: \d\d)? (?:baje|bje|bajhe|बजे|mani|maniku|manikku|மணி|மணிக்கு|am|pm|o clock|oclock)(?: ko| pe| par| को| पर)? (?:hi|ही|only|mattum|chahiye|chaiye|चाहिए|चाहिये|வேணும்|venum))|"
                         r"(?<=^ )(?:(?:nahi|nhi|no|nope|illa|नहीं|नही|இல்ல|இல்லை) )+(?:[|] )?(?:(?:mujhe|muje|mere ko|मुझे|enaku|enakku|எனக்கு|i want|i need|main|मैं) )?(?:theek|thik|ठीक|sahi|सही|correct|correcta|கரெக்டா|சரியா) (?=\d)")


# "Yahan koi Asha nahi rehti", "no Asha lives here", "inga Asha nu yaarum illa"
_NAME = r"([^ |~]+)(?: [^ |~]+)?"
_NOBODY_CALLED = [re.compile(r"(?<= )" + rule) for rule in (
    rf"(?:yahan|yaha|idhar|यहां|इधर) (?:par |pe |to |पर |पे |तो )?(?:(?:koi|कोई) )?{_NAME} (?:nahi|nhi|nai|नहीं|नही) (?:rehti|rehta|rehte|rahti|rahta|rahte|रहती|रहता|रहते)(?= )",
    rf"(?:(?:yahan|yaha|यहां) )?(?:(?:koi|कोई) )?{_NAME} (?:nam|name|नाम) (?:ka|ki|ke|wala|wali|का|की|के) (?:(?:koi|kisi|admi|banda|insan|person|yahan|yaha|bhi|कोई|आदमी|इंसान|यहां|भी) )*(?:nahi|nhi|नहीं|नही)(?= )",
    rf"no (?:one named |one called |person named |person called )?{_NAME} (?:lives?|living|stays?|staying|resides?) (?:here|at this|in this)(?= )",
    rf"(?:no one|nobody|no person|noone) (?:is )?(?:named|called|by the name(?: of)?|with the name(?: of)?) {_NAME}(?= )",
    rf"(?:inga|ingae|inge|இங்க|இங்கே) {_NAME} (?:(?:nu|னு|ன்னு|nra|engira|ன்ற|ங்கிற) )?(?:(?:perla|perula|peru|பேர்ல|பேருல|பெயரில்) )?(?:yarum|yaru|யாரும்|யாரு) (?:illa|illai|illaye|illinga|இல்ல|இல்லை|இல்லையே|இல்லீங்க)(?= )",
    rf"{_NAME} (?:nu|னு|ன்னு|nra|engira|ன்ற|ங்கிற) (?:(?:perla|perula|peru|oru|பேர்ல|பேருல|பெயரில்|ஒரு) )*(?:(?:inga|இங்க) )?(?:yarum|yaru|alu|al|யாரும்|யாரு|ஆளு|ஆள்) (?:(?:inga|இங்க) )?(?:illa|illai|illaye|இல்ல|இல்லை|இல்லையே)(?= )",
)]


_THINGS = set("light bijli current signal internet net wifi parking water pani gate door road rasta dog kutta shop dukan landmark security watchman lock tala bell "
              "बिजली लाइट सिग्नल पानी गेट रास्ता कुत्ता दुकान चौकीदार ताला thanni karandu kadhavu vazhi nai kadai தண்ணி தண்ணீர் கரண்ட் கதவு வழி நாய் கடை சிக்னல்".split())


def _nobody_called_that(words: Words) -> bool:
    """A word that stands in none of our lists is taken for a name: "yahan network nahi rehta" is no stranger."""
    return any(match.group(1) not in EVERYDAY | _THINGS and len(match.group(1)) > 2 for rule in _NOBODY_CALLED for match in rule.finditer(words.text))


_DELIVERY = r"(?:delivery|delivry|डिलीवरी|डिलिवरी|டெலிவரி|டெலிவெரி)[^ |]*"          # "cancel the delivery" can still mean the order, so it needs a day or a "that"
_BOOKED = (r"(?:(?:booking|booked|visit|slot|appointment|schedule|बुकिंग|विजिट|स्लॉट|புக்கிங்|விசிட்|ஸ்லாட்)[^ |]*|(?:that|wo|woh|vo|us|uss|वो|वह|उस|andha|anda|அந்த|only|sirf|सिर्फ|mattum|மட்டும்|wali|vali|वाली|today|todays|tomorrow|tomorrows|aaj|kal|आज|कल|"
           r"naalaiku|nalaiku|naalai|நாளைக்கு|நாளை|inniku|இன்னைக்கு|(?:mon|tues|wednes|thurs|fri|satur)days?|\d\d?) (?:[^ |]+ ){0,2}" + _DELIVERY + ")")
_CANCELS = r"(?:cancel|cancle|cancell|kancel|cansal|रद्द|कैंसिल|कैंसल|केंसल|கேன்சல்|ரத்து|unbook|undo)[^ |]*"
_CANCEL_BOOKING = re.compile(rf" {_CANCELS} (?:[^ |]+ ){{0,4}}{_BOOKED} | {_BOOKED} (?:[^ |]+ ){{0,3}}{_CANCELS} | {_BOOKED} (?:[^ |]+ )?(?:hatao|hata|remove|nikal|nikalo|हटाओ|हटा|venam|vendam|venda|வேணாம்|வேண்டாம்|(?:nahi|nhi|mat|नहीं|नही|मत) (?:chahiye|chaiye|karo|karna|चाहिए|चाहिये|करो|करना)) "
                             rf"|(?: remove| delete| take off| i dont want| dont want| i dont need| no) (?:(?:the|that|this|my|any|your) )?(?:booking|slot|appointment|visit) ")
_IS_IT_CANCELLED = re.compile(rf" {_CANCELS} (?:[^ |]+ )?(?:ho|hua|hui|ho gaya|ho gayi|done|acha|ayacha|ayiducha|ayiducha|pannitingala|panniyacha|kiya|हो|हुआ|हुई|किया|ஆச்சா|ஆயிடுச்சா|பண்ணிட்டீங்களா|பண்ணியாச்சா) | (?:is it|did you|did u|have you|was it|has it been|is that) (?:[^ |]+ )?{_CANCELS} ")
_THE_PARCEL = re.compile(r" (?:order|oder|parcel|parsal|package|return|wapas|vapas|vapis|wapis|saman|product|item|refund|money|paisa|paise|want it|need it|ऑर्डर|ऑडर|आर्डर|पार्सल|वापस|सामान|रिटर्न|पैसा|पैसे|ஆர்டர்|பார்சல்|ரிட்டர்ன்|திருப்பி|பணம்|பொருள்|thiruppi|thirupi|panam|porul)[^ |]* ")


# "Will he call before coming?", "aane se pehle call karega kya", "கால் பண்ணிட்டு வருவாரா": a question. "Call me before you come" is a wish.
_A_CALL = r"(?:call|phone|ring|fone|कॉल|फोन|फ़ोन|கால்|போன்|ஃபோன்)"
_WILL_HE_CALL = re.compile(rf"(?<= )(?:(?:will|does|do|would|is|are) (?:(?:he|she|they|you|u|i|someone|anyone|somebody|the|your|my|any|delivery|rider|driver|courier|boy|guy|man|person|agent|get|going to|be|receive|also|even|please|pls) )+(?:a )?{_A_CALL}[^ |]*"
                           rf"|{_A_CALL} (?:(?:to|bhi|तो|भी) )?(?:kar[ei]ga|kar[ei]gi|karenge|karoge|a+[iy]+ega|ayega|aega|a+yegi|करेगा|करेगी|करेंगे|करोगे|आएगा|आयेगा|आएगी)|{_A_CALL} (?:panni |pannitu |பண்ணி |பண்ணிட்டு )?(?:pan+uva[^ |]*|pan+uving[^ |]*|varuva[^ |]*|varuma+|பண்ணுவா[^ |]*|பண்ணுவீங்கள[^ |]*|வருவா[^ |]*|வருமா))(?= )")


# "Yes, but you have to come up to the 3rd floor" is a yes with a word to the rider.
_COME_UP = re.compile(r"(?<= )(?:but|lekin|par|bas|aana|ana|लेकिन|पर|बस|ஆனா|ஆனால்) (?:(?:you|he|they|the|rider|boy|will|have|has|need|needs|must|should|to|come|up|upar|deliver|bring|it|ऊपर|மேல|mela) )*"
                      r"(?P<floor>(?:\d{1,2} ?(?:st|nd|rd|th|வது|vadhu)?|first|second|third|fourth|fifth|top|pehli|dusri|teesri|chauthi|पहली|दूसरी|तीसरी|चौथी) (?:floor|flr|manzil|mala|मंजिल|फ्लोर|மாடி[^ |]*)(?: (?:pe|par|tak|ku|la|पे|पर|तक))?)"
                      r"(?: (?:ana|aana|a|lana|varanum|varanu|kondu|please|hoga|hai|padega|padegi|na|dena|आना|लाना|होगा|है|पड़ेगा|पडेगा|வரணும்))*(?= (?:[|~]|$))")


def _only_the_floor(match: re.Match) -> str:
    start, end = match.start("floor") - match.start(), match.end("floor") - match.start()
    text = match.group()
    return _bars_of(text[:start]) + text[start:end] + _bars_of(text[end:])


def _bars_of(text: str) -> str:
    return re.sub(r"[^ ]+", "~", text)


_ECHO = re.compile(r"(?<= )(online|upi|cash|payment|delivery|gpay|link|card|return|address|ऑनलाइन|पेमेंट|कैश|डिलीवरी|लिंक|कार्ड|रिटर्न) (?=[wvsशसव][^ ]* )([^ ]+)(?= )")


# "1 ku thaan salary varum": pay comes on a date, not at an hour.
_PAY = "salary|sambalam|panam|cash|pension|kasu|money|சம்பளம்|சாலரி|பணம்|கேஷ்|காசு"
_PAY_COMES = r"(?:varum|varudhu|vandhu|kidaik|kedaik|credit|ready|வரும்|வருது|வந்து|கிடைக்|ரெடி)"
_PAY_DATE = re.compile(rf"(?<= )(\d{{1,2}}) (?:ku|kku|க்கு)(?= (?:(?:than|dhan|dha|tha|mattum|தான்) )?(?:(?:en|ennoda|என்|என்னோட) )?(?:{_PAY}) {_PAY_COMES})"
                       rf"|(?:{'|'.join(f'(?<= {word} )' for word in _PAY.split('|'))})(\d{{1,2}}) (?:ku|kku|க்கு)(?= (?:(?:than|dhan|dha|tha|mattum|தான்) )?{_PAY_COMES})")

# "I am her son, it's my mother's parcel": it says who is writing, not who takes the parcel.
_KIN = (r"(?:son|daughter|wife|husband|brother|sister|father|mother|dad|mom|roommate|friend|beta|beti|bhai|behen|bahan|pati|patni|papa|mummy|mammi|maa|बेटा|बेटी|भाई|बहन|पति|पत्नी|मम्मी|पापा|मां|माँ|"
        r"magan|magal|paiyan|ponnu|thambi|anna|akka|amma|appa|மகன்|மகள்|பையன்|பொண்ணு|தம்பி|அண்ணன்|அக்கா|அம்மா|அப்பா)")
_EXACT = re.compile(r"(?<= )(?:exactly|exact|sharp|pakka|correcta|கரெக்டா|சரியா|पक्का)(?= (?:(?:at|by|around) )?\d{1,2} )|(?<= \d )(?:exactly|exact|sharp|correcta|கரெக்டா)(?= )|(?<= \d\d )(?:exactly|exact|sharp|correcta|கரெக்டா)(?= )")
_KIN_WRITES = re.compile(rf"(?<= )(?:(?:i am|im|this is|its) (?:(?:actually|just|only) )?(?:her|his|their|the customers) {_KIN}(?: (?:here|speaking|writing|texting|typing|replying))?"
                         rf"|(?:main|mai|me|मैं|में) (?:to |तो )?(?:unka|unki|uska|uski|inka|inki|iska|iski|उनका|उनकी|उसका|उसकी|इनका|इनकी|इसका|इसकी) {_KIN}(?: (?:bol|baat kar|likh|बोल|बात कर|लिख) (?:raha|rahi|rha|rhi|रहा|रही))?(?: (?:hu|hoon|hun|हूं|हू))?"
                         rf"|(?:naan|nan|நான்) (?:avanga|avaroda|avangaloda|avar|அவங்க|அவரோட|அவங்களோட|அவர்) {_KIN}(?: (?:pesuren|pesaren|pesren|பேசுறேன்|பேசறேன்))?"
                         rf"|(?:(?:it|this) (?:is|was)|its) (?:for )?my {_KIN}s (?:parcel|order|package)"
                         rf"|(?:ye |yeh |ये |यह )?(?:meri |mere |मेरी |मेरे )?{_KIN} (?:ka|ki|का|की) (?:parcel|order|पार्सल|ऑर्डर) (?:hai|h|tha|है|था)|{_KIN} ?(?:oda|voda|ஓட|வோட) (?:parcel|order|பார்சல்|ஆர்டர்))(?= )")


def _without_echo(match: re.Match) -> str:
    """"Online wonline", "payment shayment", "कैश वैश": the second word only repeats the first."""
    word, echo = match.group(1), match.group(2)
    tail = re.sub(r"^(?:[bcdfghjklmnpqrstvwxyz]+|[क-ह]़?)", "", word)
    same = re.sub(r"^(?:sh|[wvsk]|[वशस])", "", echo) in (tail, tail[1:] if tail[:1] in "ािीुूेैोौऑ" else tail) and echo != word
    return f"~ {word}" if same and len(tail) > 1 else match.group()


def _cancels_the_booking(text: str, asks_us: bool) -> bool:
    """"Cancel that booking", "visit venam", "is it cancelled?": once a day is booked this is about the day, and not about the parcel."""
    return not _THE_PARCEL.search(text) and bool(_CANCEL_BOOKING.search(text) or asks_us and _IS_IT_CANCELLED.search(text))


def _refuses_a_day(words: Words) -> bool:
    """"Don't send anyone tomorrow": one day is refused, not every visit."""
    match = w.NO_BOOKING_NOW.search(words.text)
    if not match or not _SEND_NOBODY.search(f" {match.group()} ") or _FOR_NOW.search(f" {match.group()} "):
        return False
    before, after = words.text[:match.start()].rpartition("|")[2], words.text[match.end():].partition("|")[0]
    if _FOR_NOW.search(f"{before} {after}"):
        return False
    return names_only_a_time(before) and not _PLEASE.sub(" ", f" {after} ").strip(" ~") or names_only_a_time(after) and not _PLEASE.sub(" ", f" {before} ").strip(" ~")


# "Is it changed or no?", "hua ya nahi", "maathitingala illaya": that "no" is a part of the question.
_OR_NO = re.compile(r"(?<= )(?:(?:or|ya|या|illa|illana|அல்லது) (?:no|not|nahi|nahin|na(?= [|]| $)|ना(?= [|]| $)|नहीं|illai|இல்ல|இல்லை)|illaya|illaiya|illiya|இல்லையா|இல்லயா|இல்லியா)(?: (?:yet|hai|h|hua|abhi|bhai|bro|sir|madam|है|हुआ|अभी|tell me|batao|bataiye|bolo|बताओ|बताइए|sollunga|சொல்லுங்க))*(?= [|]| $)")
_ASKS_IF_DONE = re.compile(r"(?<![^|]) (?:is|was|did|have|has|so|then|kya|क्या)(?= )| (?:kya|क्या|ingala|a|aa|achha|acha|ஆச்சா) (?:[|]|$)|(?:ngala|ngla|ங்களா|ச்சா) (?:[|]|$)")
_IS_IT_CHANGED = re.compile(r" (?:remov|delet|chang|updat|correct|edit|hata|hat |badal|badla|badli|change |mathit|maththit|matit|mathin|maathi|eduthut|हटा|बदल(?!े (?:में|मे|कोई|और|वो))|चेंज|மாத்திட்ட|மாத்தின|மாற்றி|எடுத்துட்ட|நீக்கி)")


def read(message: str, expecting: str = "", language: str = "en", cod_amount: int = 0) -> Reading:
    """expecting is what we just asked for: confirm, return, when, address, house, landmark, pincode or nothing."""
    message = _with_mark(message)
    message = _WEB_LINK.sub(" weblink ", message)     # a map link has numbers and slashes, but it is no address
    words, words_said = Words(message), Words(message)
    for each in (words, words_said):
        each.text = _MAYBE_ALSO.sub(lambda m: re.sub(r"[^ |]+", "~", m.group()), each.text)
    out = Reading(language=language_of(words, language), stop=says_stop(message), odd_hour=odd_hour(words.text))
    asks = out.asks
    if out.stop:
        _hide_stop(words)
        words.take(w.NO_BOT)

    or_no = _OR_NO.search(words.text)
    if or_no:
        message = message if "?" in message else message + "?"
    out.take_out, about_it = taken_out(words)
    words.hide(about_it)                              # 'why did you write "2nd to thk"?' names no day and no new address

    language = _asked_for(words, out.language)
    if language is not None:
        out.language = language or out.language
        asks.add("language" if language else "other_language")
    for pattern in (w.GOOD_DAY, w.WISHES):
        words.text, words_said.text = pattern.sub(_bars, words.text), pattern.sub(_bars, words_said.text)
    if expecting not in ("address", "house", "landmark", "pincode"):
        words.text = _KIN_WRITES.sub(_bars, _ECHO.sub(_without_echo, words.text))
        words.text = _EXACT.sub("~", words.text)          # "come at 6 exactly" agrees to nothing
        words.text = _PAY_DATE.sub(lambda m: f"{m.group(1) or m.group(2)} ko", words.text)
    not_there = expecting == "pincode" and _NOT_THERE.search(words.text)
    if not_there:
        words.text, words_said.text = _IF_NOT_THERE.sub(_bars, words.text), _IF_NOT_THERE.sub(_bars, words_said.text)
    words.text = w.REFUSES.sub(lambda m: " ".join(["nahi", "chahiye"] + ["~"] * (len(m.group().split()) - 2)), words.text)     # "main ye parcel nahi le raha"
    if expecting == "return":                         # "yes, never come again", "haan, nahi rakhna hai": no is for the parcel
        words.text = _WANTS_IT_BACK.sub(lambda m: " ".join(["i", "want", "it"] + ["~"] * (len(m.group().split()) - 3)), words.text)
        words.text = w.WONT_TAKE.sub(lambda m: " ".join(["nahi", "chahiye"] + ["~"] * (len(m.group().split()) - 2)), words.text)
    if expecting not in ("address", "house", "landmark", "pincode"):
        words.text = kin_agrees(words.text)
    if expecting == "confirm":
        words.text = _COME_UP.sub(_only_the_floor, words.text)
    small_talk, agreeing = words.places(w.SMALL_TALK), words.places(w.NO_TROUBLE)
    more = any(token not in _NOTHING_MORE for place, token in enumerate(words.text.split()) if place not in small_talk | agreeing)
    if more:
        words.text = w.SMALL_TALK.sub(_bars, words.text)
    if more or expecting in ("confirm", "return"):
        words.text = w.NO_TROUBLE.sub(lambda m: " ".join(["ok"] + ["|"] * (len(m.group().split()) - 1)), words.text)
    if words.take(everyday.FALSE_REFUSAL):            # "the rider wrote that I refused, but I did not"
        asks |= {"nobody_came", "keep"}
    no_online = "?" not in message and not (words.has(w.NO_CASH) or words.has(w.LEAVES_CASH)) and words.take(w.NO_ONLINE)      # "cancel the link" cancels no parcel
    if no_online:
        asks.add("cod")
    if "?" not in message and words.take(w.CALL_NOBODY):
        asks.add("no_call")
    if "?" not in message and not (words.has(w.CALL_LIMITS) or words.has(w.NOBODY_CAME)) and words.take(w.NO_CALLS_WANTED):
        asks.add("no_call")
    if "?" not in message and words.take(w.NOT_THE_NEIGHBOUR):
        asks.add("in_person")
    not_the_old = "?" not in message and words.take(w.NOT_THE_OLD_ONE)
    keep_address = expecting != "desk" and words.take(w.KEEP_ADDRESS) or "?" not in message and words.take(w.NO_NEW_ADDRESS)      # before "no need" and "pata nahi", which would take a part of it
    no_coins = bool(cod_amount) and expecting not in ("address", "house", "landmark", "pincode") and words.take(w.NO_COINS)      # "change nahi hai" is about small notes
    if "?" not in message and not (expecting == "confirm" and words.has(w.ALL_FINE)) and words.take(w.NOT_THAT):        # "no refund", "I need no help"
        asks.add("not_that")
    words.text = _WHEN_THEY_CAME.sub("~", words.text)
    if expecting != "return":
        words.text = _THEY_TOOK_IT_BACK.sub(lambda m: " ".join("~" * len(m.group().split())), words.text)
    if words.has(w.CALL_FIRST) and _WILL_HE_CALL.search(words.text) and not re.search(r" (?:to|toh|then|only then|तो) ", _WILL_HE_CALL.split(words.text)[-1][:9]):
        out.question = "call_time"                                # decide.py makes it a note for the rider, or answers it when the visit is booked
    for name, ways in everyday.QUESTIONS + asked.QUESTIONS:
        if name == "call_time" and words.has(w.CALL_FIRST):         # "ask him to call first": a wish for the rider's note
            continue
        if words.take(ways) and not out.question:
            out.question = name
    if or_no:                                         # after the questions: "is it saved or not?" is one of them
        words.text, words_said.text = (_OR_NO.sub(lambda m: re.sub(r"[^ ]+", "~", m.group()), text) for text in (words.text, words_said.text))
    money_first = out.question == "no_money"          # "yes, but only when my salary comes" is no yes to this visit
    if words.take(w.TRACK_LINK):
        out.question = "where"
    elif words.take(w.MAP_LOCATION):
        out.question = "location"
    if words.take(w.CHANGE_TROUBLE) or no_coins:      # "I never have change at the time of delivery"
        out.question = "change"
        words.take(w.THE_DELIVERY)
    if expecting == "landmark" and words.take(w.THAT_IS_ALL):
        asks.add("no_landmark")
    if expecting == "confirm" and words.has(_YES_NEW_ADDRESS):
        words.take(_YES_NEW_ADDRESS)
        asks.add("shown_address")
    instead = _INSTEAD_I_PAY.search(words.text)
    if instead:                                       # "cash tomorrow... no, leave it, I'll pay online": what came before is taken back
        words.hide(range(words.text.count(" ", 0, instead.end())))
        asks.add("forget_it")
    words.text = _OTHERWISE.sub(lambda m: re.sub(r"[^ ]+", "~", m.group()), words.text)
    on_time = words.take(w.ON_TIME)                             # before the day is read: "tomorrow, but don't ring the bell"
    if words.take(w.AT_THE_GATE):
        asks.add("missed_it")
    if words.take(w.WAITED):
        asks.add("upset")
    if words.take(w.NOBODY_RANG):                     # "no call, no bell, I was home all day"
        asks.add("nobody_came")
    if words.take(w.NO_BELL):
        asks.add("no_bell")
    elif words.take(w.RING_IT):
        asks.add("ring")
    if words.take(w.SAY_AGAIN) or "?" in message and words.take(w.COME_AGAIN):      # before the yes, the day and "bhejo", which would ask for the parcel
        asks.add("repeat")
    call_only = words.take(w.CALL_NOT_VISIT)          # "I said call, not delivery"
    not_yet = words.take(w.NOT_YET)                   # "don't send it yet": for later, and no return
    no_booking = not _refuses_a_day(words) and (words.take(w.NO_BOOKING_NOW) or words.take(w.NOBODY_NOW)) or call_only or not_yet and not (words.has(w.RETURN) and "?" not in message)         # "no delivery booking now": neither a day nor a return
    if words.take(w.NOBODY_ELSE):                     # "nobody else, only mummy takes it": the "no" is not to us
        asks.add("nobody_else")
    if words.take(w.DROP_NOTES):
        asks.add("drop_notes")
    said_yes = next((match for match in w.SAID_YES.finditer(words.text) if not (_asked_there(words, match) or w.WHO_SAID.search(words.text[:match.start()]))), None)
    if said_yes:                                      # "what is not clear? I said yes"
        words.text = words.text[:said_yes.start()] + re.sub(r"[^ ]+", "~", said_yes.group()).replace("~", "yes", 1) + words.text[said_yes.end():]
    if words.has(w.HOME_SAID_NO):                     # counts only after "I'll ask my wife": "my mother refused it" is what went wrong
        asks.add("home_no")
    if expecting in ("confirm", "return"):
        if words.take(w.YES_TO_WHAT):
            out.question = "explain"
        if words.take(w.YES_SPEAKING):
            asks.add("repeat")
        if words.take(w.YES_AFTER):
            asks.add("later")
    held_back = words.take(w.NOT_A_YES)               # "I never said yes"
    if held_back:
        asks.add("not_yet")
    if words.take(w.ASK_DOOR_UPI):
        out.question = "door_upi"
    if words.take(w.BELL_BROKEN):
        asks.add("call_first")
    if words.take(w.IN_PERSON):
        asks.add("in_person")
    if words.take(w.LEAVE_OUT) and "in_person" not in asks:
        out.question = out.question or "leave_out"
    words.take(w.NEVER_MIND)
    never = words.has(w.NEVER)
    if words.has(w.PINCODE_WRONG) or _PINCODE_THERE_IS_WRONG.search(words.text) or _other_city(words):
        asks |= {"address", "pincode"}
    if words.has(w.ADDRESS_OK) and "?" in message and not out.question and len(message.split()) < 6:
        out.question = "which_address"                # "same address?" asks, it does not say so
    elif words.has(w.ADDRESS_OK):
        asks.add("address_ok")
    if words.take(w.NO_LANDMARK):
        asks.add("no_landmark")
    words.take(w.NO_LIFT)
    if expecting in ("confirm", "") and words.has(w.A_DAY_LATER):    # than the day we showed or booked
        rest = copy.copy(words)
        rest.take(w.A_DAY_LATER)
        when = read_when(rest, expecting)
        if not when.day and not when.not_days:        # "not Wednesday, the day after" counts from Wednesday
            words.take(w.A_DAY_LATER)
            asks.add("day_later")
    if expecting == "confirm" and words.has(w.A_DAY_EARLIER) and not read_when(words, expecting).day:
        words.take(w.A_DAY_EARLIER)
        asks.add("day_earlier")
    if words.take(w.LAST_DAY):
        asks |= {"last_day", "deliver"}
    words.text = _WEEKDAYS_ONLY.sub(_not_on_weekends, words.text)
    none_works = words.take(w.NONE_WORKS)             # before the days and the yes: "nothing this week works for me"
    words.text = nobody_comes(words.text)
    never_days, never_slots, never_said = take_denied(words) if expecting in ("confirm", "when", "return", "desk", "") else (set(), set(), set())
    words.text = _EXACTLY_AT.sub(lambda m: _EXACTLY.sub("~", m.group()), words.text)
    when = read_when(words, expecting)
    words.text = _NTH_IN_TAMIL.sub(r"\1 ~", words.text)
    told = (_clauses_of(words, words.places(w.TELL)) - _clauses_of(words, words.places(w.DELIVER))) & _clauses_of(words, when.places)
    if told:                                          # "I will tell you tomorrow evening" says when they write
        rest, places = copy.copy(words), when.places
        rest.hide(_places_in(words, told))
        when = read_when(rest, expecting)
        when.places |= places
    out.day, out.slot, out.not_days, out.not_slots, out.earliest = when.day, when.slot, when.not_days, when.not_slots, when.earliest
    if out.day and not (out.earliest or out.not_days) and "?" not in message and wants_it_before(words):
        out.day, out.slot = None, ""                  # "send it before Friday": the first day we have
        asks |= {"soonest", "anytime"}
    out.not_days = out.not_days | never_days - {out.day}
    out.not_slots = out.not_slots | never_slots - {out.slot}
    if "no_visit" in never_said:                           # "who asked you to send it?"
        asks.add("no_visit")
    if "return" in never_said:                             # "who said return?"
        asks.add("keep")
    if "someone_else" in never_said:                       # "when did I say that someone else takes it?"
        asks.add("drop_notes")
    out.hour, out.odd_hour, out.plain_number = when.hour, out.odd_hour or when.odd, when.plain
    if out.day == clock.today() + timedelta(days=7) and not _NEXT_WEEK.search(words_said.text):
        asks.add("weekday_today")                     # "Monday" on a Monday: today, if we have just offered today
    if when.mismatch:
        asks.add("date_first")
    if expecting == "confirm" and not out.day and words.take(w.COME_EARLY):
        out.question = out.question or "hour"         # "morning is fine, but tell him to come early"
    if expecting in ("confirm", "") and not (out.day or out.slot or out.not_days or out.not_slots):
        all_day, that_time = words.has(w.ALL_THAT_DAY), words.has(w.THAT_TIME)
        if words.take(w.EARLIER):
            asks.add("earlier")
        elif not words.has(w.ADDRESS_TO_CHANGE) and words.take(w.NOT_THEN) or that_time and words.take(AWAY):                   # "nobody will be home then"
            asks |= {"not_then", "all_day"} if all_day else {"not_then"}
    all_fine = expecting == "confirm" and "?" not in message and words.take(w.ALL_FINE)      # "Is this right?" "No changes needed"
    if expecting in ("confirm", "") and not (out.day or out.slot or words.has(w.NO_CHANGE)) and words.take(w.CHANGE_IT):
        asks.add("change")
    words.text = _HERE_IT_IS.sub(lambda m: re.sub(r"[^ |]+", "~", m.group()), words.text)
    words.text = _ALL_ELSE_FINE.sub(lambda m: re.sub(r"[^ ]+", "~", m.group()), words.text)       # "everything is ok but my flat is 14"
    out.address, used = read_address(words, when, expecting)
    if out.address.line1.isdigit() and int(out.address.line1) in {day.day for day in when.not_days}:       # "not on 4, 5"
        out.address, used = replace(out.address, line1=""), set()
    out.whole = is_all_of_it(words_said, out.address, out.take_out)
    if out.whole:                                     # "only 42 MG Road, remove that other line" is about the address
        asks.discard("drop_notes")
    out.swap = number_swap(words.text)
    if out.swap and out.address.pincode and out.address.pincode.endswith(out.swap[1]) and out.swap[1].isdigit() \
            and out.address.line1.replace(",", " ").split() in ([], [out.swap[1]]):       # "pincode is wrong, 641012. Not 21, 12"
        out.swap, out.address = (), replace(out.address, line1="")
    if out.swap and " " in out.swap[0]:               # "tower B nahi, tower C"
        asks.add("address")
    words.hide(used)
    if "?" not in message:
        words.hide(words_said.places(w.NOT_THAT_TIME))        # "the evening slot is not needed" rules the evening out, and nothing else
    details = when.places | used | words.places(w.PREPAID)
    if any((out.address.line1, out.address.landmark, out.address.pincode)):
        asks.add("address")
    dated = _clauses_of(words, when.places)           # clauses that name a day or a time
    chatter = _clauses_of(words, words.places(w.OFF_TOPIC)) - _clauses_of(words, words.places(w.DELIVER))
    if dated and dated <= chatter:                    # "who won the match today?" gives no day
        out.day, out.slot, out.not_days, out.not_slots, dated = None, "", set(), set(), set()
    words.hide(_places_in(words, chatter))

    if words.take(w.CALL_FIRST):
        asks.add("call_first")
    if words.take(w.NO_BOT):
        asks.add("desk")
    for name, pattern in _COMPLAINTS:
        if words.take(pattern):
            asks.add(name)
    not_now = "bereaved" in asks and words.has(w.NOT_NOW)
    words.text = w.LINK_SOON.sub(lambda m: re.sub(r"(?<![^ ])(?!link|लिंक|லிங்க்|qr|upi|क्यूआर|payment)[^ ]+", "~", m.group()), words.text)     # it is the link that hurries
    if words.take(w.SOONEST):
        asks |= {"soonest", "anytime"}
    if not words.has(w.KEEP):                         # "no need to return it" is more than "no need"
        words.take(w.NEUTRAL)
    if words.take(w.ASK_CHANGE):
        out.question = "change"
    if words.take(w.PARCEL_FINE):
        out.question = "other"
    if words.take(w.LINK_FAILS):
        out.question = "link"
        asks.add("cod")                               # with no link of ours it is a reason to pay cash
    if words.take(w.WRONG_AMOUNT):                    # "why 799? it was 699" is no haggling
        out.question = "wrong_amount"
    amounts = [int(number) for match in MONEY.findall(words.text) for number in re.findall(r"\d+", match)]
    if expecting not in ("address", "house", "landmark", "pincode"):
        amounts += [int(number) for match in BID.findall(words.text) for number in match if number and int(number) >= 50]
    if "?" not in message:
        words.take(w.NO_DISCOUNT_FINE)
    if words.take(w.ASK_SPLIT):
        out.question = "split"
    discount = words.take(w.DISCOUNT) or any(cod_amount and amount < cod_amount for amount in amounts)
    if discount and "extra_money" not in asks and not (cod_amount and cod_amount in amounts):
        asks.add("discount")
    asking = expecting == "return" and _only_asks(words_said, words_said.places(w.YES) | words_said.places(w.RETURN) | words_said.places(w.RETURN_AGAIN))
    if expecting == "return" and (words.has(w.BRING_IT) or _takes_it(words, words_said)):
        asks.add("keep")
    if words.take(w.KEEP) or (expecting == "return" or words.has(w.RETURN)) and words.has(w.PARCEL_WANTED):
        asks.add("keep")
    if not (out.day or out.slot or out.earliest or words.has(w.SOMEONE_ELSE)) and words.take(w.ABROAD):
        none_works = True
    if none_works:
        asks.add("none_works")
        out.reply = "no"
    if when.weekend_only or words.has(w.ONLY_DAY):
        asks.add("only_day")
        words.hide(_places_in(words, _clauses_of(words, words.places(w.ONLY_DAY))))    # "no other day works" is no yes
    if words.take(w.FORGOT) and not (out.question or "address" in asks or expecting in ("address", "house", "landmark", "pincode")):
        out.question = "item"                         # "I don't remember what this is" is a question and not a no
    if not_the_old:
        asks |= {"address", "that_address"} if expecting == "confirm" else {"address"}
    blamed = expecting == "confirm" and _WHO_CHANGED_IT.search(words_said.text)
    puzzled = expecting == "confirm" and any(_NOT_MINE.search(f"{clause} ") and (any(vars(out.address).values()) or _ABOUT_ADDRESS.search(f"{clause} ") or PLACE.search(f"{clause} "))
                                             for clause in words_said.text.split("|"))
    kept = blamed or expecting == "confirm" and _ADDRESS_KEPT.search(words_said.text)
    if kept:
        words.hide(_places_in(words, _clauses_of(words, words_said.places(_WHO_CHANGED_IT if blamed else _ADDRESS_KEPT))))
        out.question = "" if out.question == "why" else out.question
    if kept and not blamed and _BY_YOU.search(words_said.text):      # "you did not change my address": they still want it changed
        asks.add("address")
    elif keep_address or kept or expecting == "confirm" and words.take(w.OLD_ADDRESS) or expecting in ("address", "house", "landmark", "pincode") \
            and not (w.OLD_IS_WRONG.search(words.text) or words.has(w.PREPAID)) and (words.take(w.OLD_ADDRESS) or words.take(w.TO_THE_OLD)):
        asks.add("old_address")
    if expecting == "confirm" and "old_address" not in asks and not kept and _CHANGE_THE_ADDRESS.search(words_said.text) and not (_HOWEVER.search(words_said.text) or words_said.has(w.ANOTHER_PLACE)) and "?" not in message:
        asks.add("that_address")
        if _ONLY_THAT.search(words_said.text):
            asks.add("no_visit")                      # "yes, just change the address": then no visit either
    out.address_wrong = words.has(w.ADDRESS_WRONG)
    if words.take(w.ANOTHER_PLACE) | words.take(w.ADDRESS_WRONG):                   # before the wrong phone number: "wrong house number"
        asks.add("address")
    if words.take(w.WRONG_NUMBER) or _nobody_called_that(words_said):
        asks.add("wrong_number")
    if words.take(w.DAMAGED):
        asks.add("damaged")
    if words.has(w.RECEIVED) and ("?" not in message or _ALREADY.search(words.text)) and not _ONCE_IT_COMES.search(words.text):
        asks.add("received")
    if words.take(w.EXCHANGE) or ("address" not in asks and words.has(w.SIZE) and words.has(w.SWAP)):
        asks.add("exchange")
    paid = words.take(w.PAID)
    if paid:
        out.question = "paid"
    words.take(_BOUGHT_ONLINE)                        # "I ordered it online last week" is no wish to pay online
    changed_mind = words.has(w.CHANGED_MIND) and expecting != "return" and not (out.day or out.slot or words.has(w.DELIVER))
    if changed_mind:                                  # "I've changed my mind, keep it"
        asks.discard("keep")
    if words.take(w.NOT_PREPAID):
        asks.add("cod")

    if words.take(w.NO_CASH):                         # "cash vendam" refuses the cash, not the parcel
        asks.add("no_cash")
    if words.take(w.ASK_RETURN_FEE) or (expecting != "return" or "?" in message) and words.take(w.RETURN_COST):
        out.question = out.question or "other"        # nobody here may say what a return costs
    if words.take(w.REFUSED_BY_MISTAKE) and not words.has(w.DONT_WANT) or words.take(_NOT_BACK):   # "I don't want to return it"
        asks.add("keep")
    words.take(w.NOT_A_TAKER)                         # "the guard sent him back" is no return and names nobody to take it
    did_they = "?" in message and words.take(w.DID_THEY)          # "did she really refuse it?"
    if "?" in message:
        words.take(w.YOU_DONT)
        words.take(w.TAG_NOT)
    if words.take(w.OUT_OF_TOWN) and not (out.day or out.slot or out.not_days or out.not_slots or out.earliest or none_works):
        asks |= {"not_then"} if expecting == "confirm" else {"missed_it"}
    alone = not words.places(_VENDAM_ALONE) or len(words.left()) > 1
    if words.has(w.NOT_ORDERED):
        asks.add("not_ordered")
        if w.NOT_THAT_NAME.search(words_said.text):   # "I ordered nothing, I am not Asha"
            asks.add("wrong_number")
    returning = words.places(w.RETURN) | words.places(w.NOT_ORDERED)
    if out.not_days or out.not_slots:                 # "don't deliver it tomorrow": another day is fine
        not_then = _clauses_of(words, words.places(_DONT_BRING)) & dated
        returning = {place for place in returning if _clause_at(words, place) not in not_then}
        if expecting != "return" and not _SINCE_THEN.search(words_said.text):      # "cancel tomorrow's delivery"
            that_day = words.places(_NOT_THAT_DAY)
            others = {_clause_at(words, place) for place in returning - that_day}
            returning = {place for place in returning if place not in that_day or _clause_at(words, place) not in dated - others}
    if expecting == "return" and not (out.day or out.slot) and _OPENS_WITH_YES.match(words_said.text) and words_said.has(_CANCEL) and not _NOT_BACK.search(words_said.text) and "?" not in message:
        returning, alone = returning | words_said.places(_CANCEL), True         # "haan kal cancel kar do" to "shall we send it back?"
    cancelling = words.places(_CANCEL) & returning
    if _is_an_address(out.address) and asks & {"not_ordered", "return"} and not words.places(w.RETURN) - words.places(w.NOT_ORDERED):
        asks -= {"not_ordered", "return"}             # "I did not order, I think my son did. Anyway, flat 4B ..."
    if _is_an_address(out.address) and "return" in asks and words.has(_WHY_TAKEN_BACK):
        asks.discard("return")
    out.names_return = bool(words.places(w.RETURN) - words.places(w.NOT_ORDERED))
    unwanted = {place for place in words.places(w.DONT_WANT) if _clause_at(words, place) not in dated}
    if (no_booking or words.has(w.ADDRESS_ONLY) or words.has(w.ONLY_PAY)) and unwanted <= words.places(_VENDAM_ALONE):
        unwanted = set()                              # "venam, only correct the address": it is the visit they don't want
    again = expecting == "return" and "keep" not in asks and "?" not in message and bool(returning or words.has(w.RETURN_AGAIN)) and not _NOT_BACK.search(words.text)
    if again and not (out.day or out.slot):
        returning = returning or words.places(w.RETURN_AGAIN)
        words.take(w.RETURN_AGAIN)
    words.take(w.RETURN)
    words.take(w.NOT_ORDERED)
    words.take(w.DONT_WANT)
    if returning or (unwanted and not (out.day or out.slot or "address" in asks)):
        moved = (out.day or out.slot) and not (returning - cancelling and _clause_at(words, min(returning)) in dated)
        if expecting == "confirm" and not alone:
            out.reply = "no"                          # "வேண்டாம்" to "shall we come tomorrow?"
        elif expecting == "return" and not returning and words.has(w.DELIVER):
            asks.add("keep")                          # "வேண்டாம் விடுங்க, அம்மா வேணும்னு சொல்றாங்க": now they want it
        elif not moved and (alone or expecting != "return"):   # to "shall I send it back?" it could mean either
            asks.add("return")
    if asking or expecting == "return" and _NOT_WANTED_RETURN.search(words_said.text):
        asks.discard("return")
    if not_now:                                       # "my father died, not now" is no return
        asks.discard("return")
        asks.add("later")
    words.take(w.IF_POSSIBLE)
    condition = out.condition = words.has(w.CONDITION)
    if returning and condition and (out.earliest or not (out.day or out.not_days)) and _IF_YOU_CANT.search(words_said.text):
        condition = False                             # "if you can't keep it till then, send it back": asked once more anyway
        asks.discard("keep")
        asks.add("return")
    if returning and condition and out.not_days and not out.day:   # "if not by tomorrow, cancel": they want tomorrow
        out.day, out.not_days = min(out.not_days), set()
    if changed_mind and "keep" not in asks:
        asks.add("return")
    if "prepaid" in asks and "exchange" in asks and not (words_said.has(w.SIZE) or words_said.has(w.DAMAGED)):
        asks.discard("exchange")                      # "UPI ku maathi kudunga": change the payment, not the product
    if "return" in asks and "exchange" in asks and not (words_said.has(w.SWAP) or _EXCHANGE_SAID.search(words_said.text)):
        asks.discard("exchange")                      # "wrong size, take it back": there is nothing left to exchange
    if expecting == "pincode" and words_said.has(w.RETURN) and "?" not in message and not_there and not _NOT_BACK.search(words_said.text):
        asks.add("else_return")                       # "744101 is my only pincode, if you don't come there send it back"
    if "keep" in asks or condition or ("discount" in asks and words.has(w.OTHERWISE)):   # "50% off or I cancel"
        asks.discard("return")

    if ("?" in message or re.search(r" (?:or not|ya nahi|या नहीं) ", words.text)) and words.take(w.IS_CASH_OK) and "prepaid" not in asks:
        out.question = "cash"                         # "is cash still ok?" is no wish to change anything
    pay = "" if out.question or asks & {"return", "refund", "not_ordered"} else pay_question(words, message)
    if pay:                                           # "is it cod?", "do I need to pay?"
        out.question = pay
        asks.discard("deliver")
    elif not (asks & {"prepaid", "refund"}) and not words_said.has(w.PREPAID) and words.take(w.HOW_PAY):
        out.question = "how_pay"                      # "how do I pay?"
        asks.discard("deliver")
    paying = _clauses_of(words, words.places(w.PREPAID))
    send_link = words.has(w.SEND_LINK)
    if words_said.has(w.CANCEL_VISIT):
        asks.add("cancel_visit")
    if words.take(w.PREPAID) and "return" not in asks:
        asks |= {"prepaid", "send_link"} if send_link else {"prepaid"}
        asks.discard("cod")
        if out.question == "change":                  # nobody needs change for an online payment
            out.question = ""
    if words.take(w.CASH) and "prepaid" not in asks:
        asks.add("cod")
    no_call = _no_calls(words)
    if no_call:
        asks.add("no_call")
    if words.take(w.NOBODY_CAME):
        asks.add("nobody_came")
    if words.has(w.ASK_NEXT_TIME) and "?" in message and not out.question:
        out.question = "next_time"
    if words.take(w.MISSED_IT):
        asks.add("missed_it")
    waiting = words.take(w.STILL_WAITING)             # "great, still not delivered" is no yes
    out.question = out.question or ("where" if waiting else "")
    anytime = words.take(w.ANYTIME)
    words.text = _AT_A_PLACE.sub(r"\1 pe", _WHY_NOT.sub("no problem", words.text))
    words.text = _NUMBER_NO.sub(r"\1 ~", words.text)      # "yes gate no 2"
    for name, pattern in _QUESTIONS:
        if words.take(pattern) and not out.question:
            out.question = name
    out.question = out.question or ("why" if did_they else "")
    if out.question == "explain" and said_yes:
        out.question = ""
    if out.question == "where" and "prepaid" in asks and w.LINK_WHERE.search(words_said.text):      # the link, not the parcel
        out.question = ""
    if expecting == "confirm" and not out.question and w.EXACT_HOUR.search(words_said.text):
        out.question = "hour"                         # "6 pm sharp, ok?", "he comes at 6, na?"
    if expecting == "desk" and (out.question in ("when", "hour", "call_time") or w.WILL_IT_COME.search(words_said.text)):
        out.question, out.day, out.slot = "desk_when", None, ""      # they ask when somebody answers, or what happens meanwhile
        dated = set()
    if out.slot and not out.day and expecting in ("desk", "confirm") and _THEY_CALL.search(words_said.text) and not _BEFORE_THEY_COME.search(words_said.text):
        out.question, out.slot = "desk_when" if expecting == "desk" else "call_time", ""
        dated = set()
    if out.question == "hour" and out.slot and not out.day and expecting != "confirm" and _HOURS_OF_A_SLOT.search(words_said.text):
        out.slot = ""                                 # "till what time does the evening slot run?" picks nothing
    if "address" in asks:                             # "send it to <address>" says where, not when
        words.take(_DESTINATION)
    no_call = words.take(w.NO_CALL) or no_call
    if no_call:                                       # no message, no phone: nothing left to say yes to
        words.take(_WRITE_ME)
    if words.take(w.GATE_DESK):                       # "leave it at the security desk"
        asks.add("someone_else")
    if "no_bell" in asks and words.has(_PHONE_ME):    # "the baby sleeps, don't ring the bell, phone me"
        asks.add("call_first")
    if "call_first" in asks:
        asks.discard("no_call")
        words.take(_PHONE_ME)                         # "ek phone kar dena" before coming is a note, no wish to talk
    words.take(_NO_CALL_CAME)                         # "the boy did not even call me"
    if (out.day or out.slot) and "?" not in message and _CALL_FROM_THE_GATE.search(words_said.text):      # "stop at the gate, the guard will call me"
        asks.add("call_first")
        words.text = _CALL_FROM_THE_GATE.sub(lambda m: re.sub(r"[^ |]+", "~", m.group()), words.text)
        words.take(_PHONE_ME)
        if re.fullmatch(r"(?i)(?:the )?(?:main )?(?:gate|கேட்|गेट)", out.address.landmark or "") and not (out.address.line1 or out.address.pincode):
            out.address = replace(out.address, landmark="")       # where to wait, not where they live
            asks.discard("address")
    if (out.day or out.slot) and words.take(w.COMPLAINT):     # "come on Thursday, and note a complaint about that boy"
        asks.add("complaint")
    if _is_an_address(out.address) and not words.has(_WITH_A_PERSON):
        if words.has(_PHONE_ME):                      # "14 Bharathi Street 641012, phone me when you come" is for the rider
            asks.add("call_first")
        words.take(w.PERSON)
    called = _clauses_of(words, words.places(w.PERSON))
    if words.take(w.PERSON):
        asks.add("desk")
        if called & dated:                            # "call me tomorrow at 5" is not a delivery slot
            out.day, out.slot = None, ""
    if not (out.day or out.slot) and words.take(w.WILL_ASK):
        asks.add("later")
    if words.take(w.THEY_ORDERED) and expecting != "return" and not (asks or out.question or words.left()):
        asks.add("deliver")
    words.take(w.KIN_IS_BUSY)
    taker = _clauses_of(words, words.places(w.SOMEONE_ELSE))
    if words.take(w.SOMEONE_ELSE):
        asks.add("someone_else")
    if asks & {"address", "nobody_else"}:
        words.take(_OH_WAIT)
    if "return" in asks:
        words.text = _NO_IDEA_WHAT.sub(lambda m: re.sub(r"[^ ]+", "~", m.group()), words.text)
    surely = words.places(w.SAYS_SURELY)
    words.hide(surely & words.places(w.LATER))
    address_only = no_visit = False
    if expecting in ("confirm", "when", "return", "desk", "") and not (out.day or out.slot or out.earliest or out.not_days or out.not_slots or "?" in message and not no_booking):
        address_only = words.take(w.ADDRESS_ONLY)     # "only save the address, no booking"
        no_visit = words.take(w.NO_VISIT) or address_only or no_booking
        if expecting != "confirm" and words.take(w.CHANGE_NOTHING):
            no_visit = True
    elif expecting in ("address", "house", "landmark", "pincode") and not (out.day or out.slot):
        no_visit = words.take(w.NO_VISIT)             # the address, and with it "but book no delivery"
    if address_only or no_visit:
        if no_visit:
            asks.add("no_visit")
            asks -= {"deliver", "soonest"}
        if call_only:
            out.question = out.question or "call_time"
    if (words.take(w.LATER) or not_yet) and not (out.day or out.slot) and out.question != "split" and "not_ordered" not in asks and not (again and unwanted):   # "not later either, send it back"
        asks.add("later")
    if words.places(w.FORGET_IT) and not _clauses_of(words, words.places(w.FORGET_IT)) <= taker:      # "guard ke paas chhod do" is a wish
        asks.add("forget_it")
    rude = _clauses_of(words, words.places(w.ABUSE))
    out.abusive = words.take(w.ABUSE)
    words.hide(_places_in(words, rude))               # the "karo" in "pareshan mat karo" is no yes
    if out.abusive and out.question in ("why", "who", "trust"):   # "why do you keep messaging, idiots"
        out.question = ""
    out.off_topic = words.take(w.OFF_TOPIC) or bool(chatter)
    if anytime:
        asks.add("anytime")
    if out.question:
        words.hide(_places_in(words, _clauses_of(words, words_said.places(w.A_QUESTION))) & words.places(w.SURELY))
    if paid:                                          # "I already paid online" is no wish to pay online
        asks -= {"prepaid", "no_cash"}
    if out.question == "amount" and not asks and _BUT_THEN_ASKS.search(words.text):     # "yes, but how much is it?"
        words.text = _BUT_THEN_ASKS.sub(lambda m: re.sub(r"[^ ]", "~", m.group()), words.text)
    trails_off = bool(_TRAILS_OFF.search(words_said.text))
    if expecting == "confirm" and any(_DO_NOT_COME.fullmatch(clause) for clause in words_said.text.split("|")):
        out.reply = "no"                              # "ok, don't come"
    if expecting == "confirm" and any(_CHANGE_IT.fullmatch(clause) for clause in words_said.text.split("|")):
        asks.add("change")                         # "yes, but change it"
    if expecting == "confirm" and "?" not in message and not asks >= {"no_cash", "prepaid"} and not words_said.has(w.LEAVES_CASH) and words_said.has(w.STAYS_CASH):       # "yes, but cash"
        asks -= {"prepaid", "send_link", "no_cash", "keep", "deliver"}
        asks.add("cod")
        out.reply = ""
    elif expecting == "confirm" and not (out.day or out.slot or "address" in asks or out.address and any(vars(out.address).values()) or "?" in message or asks & {"prepaid", "cod"}) \
            and _part_is_wrong(words_said):
        asks.add("not_quite")
    words.text = _YA_BETWEEN.sub("~", words.text)     # last, as other readings need the "ya": "insaan ho ya bot"
    if out.reply != "no":
        out.reply = _yes_or_no(words, details, bool(out.day or out.slot or no_call or asks & {"call_first", "no_bell", "in_person", "keep"}) and not when.several, surely)
        if expecting == "when" and out.reply != "no" and (words_said.has(w.GO_AHEAD) or out.reply == "yes" and words_said.has(w.YES) and not words_said.has(w.JUST_OK) and not words_said.has(w.THANKS)):
            asks.add("go_ahead")
        if asking and out.reply == "yes":
            out.reply = ""
    if out.reply == "yes" and (_IS_IT.match(words_said.text) or _HAVE_YOU.match(words_said.text)):
        out.reply = ""                                # "is it booked", typed without its question mark
    if expecting == "return" and out.reply == "yes" and not out.names_return and words_said.has(w.UNDERSTOOD) and not _PLAIN_YES.search(words_said.text):
        out.reply = ""                                # "ok, understood" to "shall we send it back?"
    if or_no and out.reply == "yes":                  # "evening ok or no?"
        out.reply = ""
    if expecting == "confirm" and "?" in message and not (out.question or out.day or out.slot or any(vars(out.address).values()) or puzzled or kept) \
            and _IS_IT_CHANGED.search(words_said.text) and (or_no or _ASKS_IF_DONE.search(words_said.text)):
        out.question, out.reply = "saved", ""         # "road is wala removed or no?"
        asks -= {"address", "that_address", "change", "not_that"}
    if puzzled:                                       # whatever else is "ok", what we showed is not
        out.reply = "" if out.reply == "yes" else out.reply
        asks.add("address")
        out.question = "" if out.question in ("why", "where", "which_address") else out.question
        asks -= {"address_ok", "deliver"}
    if trails_off:
        out.reply = ""                                # "yes ok but"
        if expecting == "confirm" and not asks and not out.question:
            asks.add("unfinished")
    if "no_visit" in asks and out.reply == "yes":     # "yes. Don't send anyone, I will tell you later": later is the visit
        asks.discard("later")
    if address_only and expecting == "confirm":
        out.reply = "yes"                             # to the address we showed, and only to that
    words.take(w.COURIER)
    if asks & {"no_cash", "prepaid"}:
        words.take(w.THE_DELIVERY)                        # "there is no cash for delivery" does not ask for one
    coming = _clauses_of(words, words.places(w.DELIVER))
    if coming - paying and "return" not in asks:          # "send me a UPI link" is not "send the parcel"
        asks.add("deliver")
    if expecting in ("when", "") and "?" not in message and not (out.day or out.slot or out.earliest or out.not_days or out.not_slots or out.question) and asks <= {"deliver", "soonest", "anytime", "go_ahead", "return", "nobody_came"}:
        stay_away = [clause for clause in words_said.text.split("|") if _STAY_AWAY.fullmatch(clause)]
        if stay_away:                                     # "don't come now" is for later, "don't come" may be a return
            asks -= {"deliver", "soonest", "anytime", "go_ahead", "return"}
            asks.add("later" if _JUST_NOW.search(stay_away[0]) else "return")
    if words_said.has(w.BUT_LATER) and not (out.day or out.slot):    # "I want it, but later"
        asks.add("later")
        asks.discard("deliver")
    if words.take(w.THANKS):
        asks.add("thanks")
    if told and not (out.day or out.slot):
        asks.add("later")
    if _REFUND.search(w.NOT_THAT.sub(" ~ ", words_said.text)):
        asks |= {"refund", "discount"}                        # "when will I get my money back?" is not "when will it come?"
        if "keep" not in asks and not words_said.has(w.BRING_IT) and not (out.day or out.slot):
            asks.discard("deliver")
        out.question = "" if out.question in ("when", "amount", "explain", "other") else out.question
    if expecting == "return" and out.reply == "yes" and "deliver" in asks:   # "Shall we send it back?"
        if out.day or out.slot or words_said.has(_TO_ME):
            out.reply = ""                                       # "yes, send it to me tomorrow"
        else:
            asks.discard("deliver")                              # "yes, send it"
    if expecting == "when" and "return" in asks and _BARE_VENDAM.match(words_said.text):
        asks.add("bare_no")                                      # "vendam" is "no" as well as "I don't want it"
    if again and "return" in asks and "later" not in asks and not (out.stop and not out.names_return):       # "no, I don't want it, send it back" says yes to a return
        out.reply = "yes"
    elif expecting == "confirm" and not (out.reply or out.question) and asks <= {"deliver", "thanks"} and _only_sends(message):
        out.reply = "yes"                                        # "Is this right?" "Anupunga"
        asks.discard("deliver")
    # A yes with a doubt is not a yes: "ok, but I pay only 300", "yes, if my husband agrees", "ok, who is this?"
    depends = condition and not asks & (set(COURIER_NOTES) | {"keep"})
    away = "missed_it" in asks and words_said.has(w.AWAY_NOW)
    if money_first and out.reply == "yes":
        out.reply = ""
    agrees = expecting == "confirm" and "?" not in message and not (out.day or out.slot) and bool(_OPENS_WITH_YES.match(words_said.text)) \
        and ("that_address" in asks or "later" in asks and _DAY_LATER.search(words_said.text) and not condition or "prepaid" in asks and asks <= _PAYS_ONLINE and not _HOWEVER.search(words_said.text) and not trails_off)
    if agrees and ("no_visit" in asks or "later" in asks and ("that_address" in asks or _A_VISIT.search(words_said.text))):       # "yes, change the address, delivery later"
        asks.add("no_visit")
        asks -= {"later", "deliver"}
    out.doubt = bool(depends or away or waiting or never or when.several or words_said.has(w.UNSURE) or out.question in ("who", "trust", "wrong_amount", "explain", "split") or asks & {"later", "discount"}
                     or held_back or words_said.has(w.ASKED_BEFORE))
    if all_fine and not (asks - {"address_ok"} or out.question or out.reply or out.day or out.slot):
        out.reply = "yes"
    if on_time and not (asks or out.question or out.reply or out.day or out.slot or out.off_topic or out.abusive):
        asks.add("deliver")                           # "please don't be late" is about the visit
    if "no_visit" in asks or out.question == "desk_when":
        asks.discard("deliver")
    if "nobody_else" in asks and out.reply == "no":
        out.reply = ""                                # "no, nobody else takes it" corrects the note, not the visit
    if "change" in asks and (len(asks) > 1 or out.question):         # they went on to say what
        asks.discard("change")
    if "not_then" in asks and asks & {"someone_else", "return", "not_ordered"}:         # "nobody will be home, leave it with the guard"
        asks -= {"not_then", "all_day"}
    if expecting == "confirm" and out.plain_number and not (out.reply or out.question or out.not_days or out.not_slots or "?" in message) and _NUMBER_IS_FINE.search(words_said.text):
        out.reply = "yes"                             # "23 works": a yes if we showed the 23rd, else a new card
    if agrees:
        out.reply = "yes"
    if out.reply == "yes" and (out.doubt or asks & {"not_then", "earlier", "day_later", "day_earlier", "not_quite", "old_address"}):
        out.reply = ""
    if not (asks or out.reply or out.day or out.slot or out.question or out.stop or out.abusive or out.off_topic) and _only_hello(message):
        asks.add("hello")
    out.asking = len(words_said.text.split()) > 2 and ("?" in message or any(_ASKING.match(clause) for clause in words_said.text.split("|")))
    if out.question == "which_address" and "address" in asks and out.address and out.address.line1:
        out.question = ""                             # "I gave the full address: 14 MG Road": the new card shows it
    if expecting in ("", "desk") and _cancels_the_booking(words_said.text, "?" in message or _is_question(words_said, 0)):
        asks.add("cancel_booking")
    words.hide(when.places)
    out.unread = tuple(words.left())
    return out


def _asked_for(words: Words, own: str) -> str | None:
    """The language of "hindi me bolo" or "I don't know Hindi". Empty for one we do not have, None if they ask for none."""
    not_known = None
    for code, unknown in _NO_LANGUAGE.items():
        said = unknown.search(words.text)
        if said:
            words.take(unknown)
            not_known = code
            own = next((spoken for spoken, sound in _SOUNDS.items() if sound.search(said.group())), own)
    for code, wanted in _WANTS_LANGUAGE.items():
        if words.take(wanted):
            return code
    if not_known is not None:                         # answered in the language they say it in
        return "" if own == not_known else own
    rest = [word for word in words.left() if word not in ("please", "pls", "plz", "only", "sir", "bhai", "ji")]
    for code, names in w.LANGUAGE_NAMES.items():
        if len(rest) == 1 and re.fullmatch(f"(?:{names})[^ ]*", rest[0]):
            words.take(_POLITE)
            words.text = words.text.replace(rest[0], "~")
            return code
    return None


def _language_words(pattern: str) -> dict:
    return {code: re.compile("(?<= )(?:" + pattern.replace("NAME", f"(?:{names})[^ ]*") + ")(?= )") for code, names in w.LANGUAGE_NAMES.items()}


_VERBS = ("(?:(?:bolo|boliy|bolna|bol|likh|batao|bataiy|baat|bat|kar|kij|do|pesu|sollu|solra|ezhudh|eludh|theriyuma|teriyuma|therinja|aa?ta hai kya|aa?ti hai kya|samajh aa?ti|बोल|लिख|बता|बात|कर|कीजिए|பேசு|பேசுவ|சொல்லு|எழுது|தெரியுமா)[^ ]*"
          "|hi|only|please|pls|plz|sir|ही)")
_WANTS_LANGUAGE = _language_words(
    "(?:can you |could you |do you |pls |please )?(?:speak|talk|know|write|type|use|reply|answer|chat|message|text|tell|say|explain|send)(?: to me| with me| me| it| this)?(?: in)? NAME(?: only| please| pls| plz)*"
    f"|in NAME(?: only| please| pls| plz)*|NAME (?:me|mein|mai|main|la|le|lo|il|madhe|में|मे|ல|ல்)(?: {_VERBS})*|NAME(?: {_VERBS})+(?! (?:nahi|nhi|नहीं))"
    "|(?:(?:i|we) )?(?:would )?(?:prefer|like|want|need) NAME(?= (?:[|]|$|please|only))|(?:(?:i|we|im|am|are|main|mai|naan) )*(?:fine|ok|okay|good|comfortable|better) (?:with|in) NAME"
    "|NAME (?:(?:is|hi|will be|would be|will|la|ல்|ல|ही) )?(?:fine|ok|okay|oke|good|better|best|easier|easy|enough|theek|thik|sahi|chalegi|chalega|chalta|podhum|pothum|parava(?:a)?lla|ठीक|सही|चलेगी|चलेगा|ओके|ஓகே|ஓக்கே|போதும்|பரவால்ல)"
    "(?: (?:hai|h|rahega|rahegi|है|रहेगा|रहेगी|for me|with me|for us|then|only|boss|bro|sir|ji|va|ah|a|pa|than|dhan|தான்|பா))*(?= (?:[|]|$|yes|haan|ha|and|aur|but|please|हां|ஆமா))")
_SOUNDS = {"hinglish": re.compile(r"\b(?:nahi|nhi|nahin|nai)\b"), "hi": re.compile("नहीं"), "ta": re.compile("theri|teri|puri|vara|தெரி|புரி|வரா")}
_NO_LANGUAGE = _language_words(
    "(?:why |yen |yenga |enga |ஏன் )?NAME (?:la |ல் |me |mein |में )?(?:venam|vendam|illa|illai|mat|nahi chahiye|no|not|vena|வேணாம்|வேண்டாம்|இல்ல|मत|नहीं चाहिए)(?: (?:nu|nnu|னு|bolo|likho|bhejo|बोलो|लिखो|भेजो))?(?: (?:sonnen|sollren|soldren|சொன்னேன்))?|not (?:in )?NAME|no NAME|(?:why |yen |yenga |enga )NAME(?: la| le| me| mein)?(?: (?:anup|bhej|bhj|likh|sollu|solr|pesu|send|writ|pesr)[^ ]*)?|"
    "(?:i |we )?(?:dont|do not|cant|cannot|not|didnt)(?: able to)? (?:know|understand|read|speak|write|follow|get|able to read)(?: any| much)? NAME"
    "|(?:mujhe |muje |humko |hame |hamko )?NAME (?:nahi|nhi|nahin|nai) (?:aat|at|aya|sama|pata|malum|jaa?n|padh)[^ ]*(?: hai| aati| aata)*|NAME (?:samajh|samaj) nahi (?:a?ati|a?ata)[^ ]*(?: hai)?"
    "|(?:enaku |enakku )?NAME (?:theriya|teriya|puriya|vara)[^ ]*|(?:मुझे |हमें )?NAME नहीं (?:आत|समझ|पता|जान)[^ ]*(?: है| आती)*|(?:எனக்கு )?NAME (?:தெரியா|புரியா|வரா|தெரியல|புரியல)[^ ]*")


def _only_hello(message: str) -> bool:
    """"Hello?", "good morning sir" or a lone "?": they want an answer, and there is nothing to misunderstand."""
    words = Words(message)
    hello = words.take(w.GOOD_DAY)
    hello = words.take(w.HELLO) or hello
    for pattern in (w.GREETING, w.FILLER, _POLITE):
        words.take(pattern)
    return (hello or "?" in message) and not words.left()


def _hide_stop(words: Words) -> None:
    """The stop itself says nothing about the parcel, and neither do the words tied to it: "don't message me tomorrow
    evening" gives no delivery time. A wish in front of it stays: "send it on Friday and stop messaging me"."""
    tokens = words.text.split()
    stop = words.places(w.STOP) | words.places(w.STOP_ALONE)
    ends = {place for place, token in enumerate(tokens) if token == "|"} | words.places(_JOINERS)
    after = {place for place in range(len(tokens)) if place not in stop | ends and
             any(s < place and not any(s < end < place for end in ends) for s in stop)}
    before = {place for place in range(len(tokens)) if place not in stop | ends and
              any(place < s and not any(place < end < s for end in ends) for s in stop)}
    wish = words.places(w.DELIVER) | words.places(w.RETURN) | words.places(w.PREPAID)
    words.hide(stop | after | (set() if before & wish else before))


# "Yes, but only after 6 please", "yes but ask him to call me": words that add no condition to the yes.
_NOT_THAT_DAY = phrases("""/(?<!order )(?:cancel|कैंसिल|कैंसल|கேன்சல்)(?! (?:my |the |this |whole )?(?:order|parcel))[^ |]*/, wont take it, will not take it, wont accept it, will not accept it,
/(?:delivery|डिलीवरी|டெலிவரி) (?:vendam|venam|venda|வேண்டாம்|வேணாம்|வேண்டா)/""")
_SINCE_THEN = re.compile(r" (?:since|by|till|until|within|tak|tk|se|told|said|saying|asked|bola|boli|bol|kaha|keh|तक|से|बोला|कहा|बोल|kulla|kullae|குள்ள|varai|வரை|sonnen|solren|சொன்னேன்|சொல்றேன்) ")
_DONT_BRING = phrases("dont deliver*, do not deliver*, dont bring*, do not bring*, dont send*, do not send*")
_WHY_TAKEN_BACK = phrases("""/(?:why|kyu|kyun|kyon|yen|en|ஏன்|क्यों|क्यूं) (?:[^ |]+ ){0,5}(?:back|wapas|vapas|return|thiruppi|thirumba|திருப்பி|திரும்ப|वापस)/""")
_WITH_A_PERSON = phrases("""human*, a person, real person, some person, manager*, supervisor, senior, executive, representative, customer care*, customer support, customer service, live agent, insan*, kisi se bat*, bande se bat*, admi se*,
    bat karni*, bat karna*, bat kara*, bat karwa*, speak to*, talk to*, speak with*, talk with*, connect me*, desk, इंसान*, किसी से बात*, बात करनी*, बात करना*, बात करवा*, बात कराओ*, बात कराइए*, मैनेजर*, कस्टमर केयर*, आदमी से*,
    pesanum*, pesa mudiyuma*, pesa vendum*, பேச*, மேனேஜர்*, மனிதர்*, மனுஷ*, கஸ்டமர் கேர்*, ஆள் கிட்ட*""")


def _is_an_address(address) -> bool:
    """A house number with a street, a landmark or a pincode: the customer is telling us where to go, whatever else they say."""
    return bool(has_house(address.line1) and (address.pincode or address.landmark or len(address.line1.split()) > 3))


_PHONE_ME = phrases("call me*, phone me*, ring me*, please call, pls call, call please, call pls, call karo*, phone karo*, call kar do, call kar dijiye, call kijiye*, phone kijiye*, mujhe call*, mujhe phone*, कॉल करो*, कॉल कीजिए*, कॉल करें*, कॉल कर दीजिए*, फोन करो*, फोन कीजिए*, फोन करें*, मुझे कॉल*, मुझे फोन*, போன் பண்ணு*, போன் செய்யு*, கால் பண்ணு*, கால் செய்யு*, கூப்பிடு*, phone pannunga*, phone panunga*, call pannunga*, call panunga*, koopidu*, kupdu*")
_CALL = r"(?:call|phone|ring|inform|कॉल|फोन|கால்|போன்|ஃபோன்)"
_CALL_DONE = r"(?: (?:me|us|pan+[^ |]+|பண்[^ |]+|kar[^ |]*|kij[^ |]*|do|कर[^ |]*|कीज[^ |]*))*"
_AT_THE_GATE = (r"(?:(?:at|near|from|to|outside) (?:the |my |our )?(?:main |society |building )?(?:gate|entrance|reception|lobby)|downstairs|down stairs|gate (?:pe|par|pr|ke|kitta|kita|la|ku)|neeche|niche"
                r"|गेट (?:पे|पर|के)|नीचे|(?:கேட்|கேட்டு) (?:கிட்ட|ல|க்கு)|கேட்ல|கேட்டுல|கீழ[^ |]*)")
_CALL_FROM_THE_GATE = re.compile(rf" (?:{_AT_THE_GATE}(?= )(?! se (?:call|phone))[^|]*? {_CALL}{_CALL_DONE}|{_CALL}{_CALL_DONE} {_AT_THE_GATE}"
                                 rf"|(?:the |our |my )?(?:guard|watchman|security(?: guard)?|gatekeeper) (?:(?:he|will|can|should|just|to|ll) )+{_CALL}{_CALL_DONE})(?= )")
# "OTP to nahi mangoge na": a question, though it has a no in it.
_WONT_YOU = phrases("""/(?:nahi|nahin|nhi|नहीं|नही) (?:[^ |]+ )?[^ |]+(?:oge|enge|ega|egi|ogi|ोगे|ेंगे|ेगा|ेगी) (?:na|ना|न)(?= [|]|[ ]*$)/""")
_NO_CALL_CAME = phrases("/(?:ek bhi|ek|koi|koi bhi) (?:call|phone|msg|message) (?:tak )?(?:nahi|nahin|nhi) (?:kiya|kia|aaya|aya|kara|mila)/, /(?:call|phone) (?:tak |bhi )?(?:nahi|nahin|nhi) (?:kiya|kia|kara)/, /(?:एक भी|एक|कोई|कोई भी) (?:कॉल|फोन|फ़ोन) (?:तक )?(?:नहीं|नही) (?:किया|आया|मिला)/, /(?:didnt|did not|didn t|never|not|nobody|noone|no one|without)(?: even)? (?:call|called|calling|phone|phoned|ring|rang) (?:me|us)(?: once)?/, /(?:kitni|itni|kitne) bar (?:call|phone) kar[^ ]*/, /(?:कितनी|इतनी) बार (?:कॉल|फोन|फ़ोन) कर[^ ]*/")
_OH_WAIT = re.compile(r"(?<= )(?:(?:oh|ohh|no|hey|sorry|acha|achha|ok|are|arre|अरे|सॉरी) (?:wait|ruko|rukiye|रुको|रुकिए)|(?<=^ )(?:wait|ruko|रुको))(?= )")      # "oh wait, it is 12"
_SMALL_EXTRAS = set("ring bell again time now baby sleeping bachcha bacha so raha rahi hai kuzhandhai thoongudhu there no one ek ஒரு oru karna karna phone call only just ask tell him them the boy guy to me and before after coming he she they comes come first by at please pls hi bas usko unko use bolna bolo bol dena kehna sirf mattum avar avara kitta kita solli sollunga".split())
_WRITE_ME = phrases("/(?:just |only |sirf |bas )?(?:message|msg|text|whatsapp|sms) (?:me|kar[^ ]*|kijiye|pannunga|panunga|pannu|mattum|only)(?: only| pls| please| pannunga| panunga)?/, just message, only message, मैसेज कर*, சும்மா மெசேஜ் பண்ணுங்க, மெசேஜ் பண்ணுங்க")
_BOUGHT_ONLINE = phrases("order* it online, order* online, order* this online, order* .. online, bought .. online, purchase* .. online, online order*, online se order*, online mangaya*, online mangwaya*, online kharid*")
_EXCHANGE_SAID = re.compile(r" (?:exchang|replac|badal|badl|एक्सचेंज|बदल|रिप्लेस|எக்ஸ்சேஞ்ச்|மாத்தி|மாற்றி)")


_DO_YOU = re.compile(r" (?:do (?:you|u|they|we|i)|did|does|have|has|are|were|will (?:you|u|they|it|the)|when|why|how|where|who|kab|kaise|kaun|kya|क्या|कब|कैसे|कौन|எப்போ|எப்படி|யார்) (?!not |dont )[^|]*(?:[|] )?$")
_HAVE_YOU = re.compile(r"^ (?:(?:did|have|has) (?:you|u|they) |[^|]*(?:teengala|tingala|teengla|ட்டீங்களா|ட்டிங்களா|ச்சீங்களா) )")      # "have you sent it?" gives no order
_IS_IT = re.compile(r" (?:is|has|was|did) (?:it|this|that|the|my|delivery|parcel|order|booking|visit|date|slot) [^|]*(?:[|] )?$")


def opens_with_yes(message: str) -> bool:
    return bool(_OPENS_WITH_YES.match(Words(message).text))


def _yes_or_no(words: Words, details: set, understood: bool = False, surely: set = frozenset()) -> str:
    """understood: a day, a time or "call me first" was read, so "yes, but after 6" is a yes with a detail."""
    fine = words.places(w.NOT_WORRIED)
    words.take(w.NOT_WORRIED)
    fine |= {place for place in words.places(w.NOTHING_WRONG) if not _is_question(words, place)}
    words.take(w.NOTHING_WRONG)
    words.take(_WONT_YOU)
    no = {place for place in words.places(w.NO) if not _is_question(words, place) or len(words.left()) < 2}   # "there is no extra charge, right?"
    words.take(w.NO)
    yes = {place for place in words.places(w.YES) | surely | _orders(words, details) if not _is_question(words, place)} | fine
    words_before, but = words.text, words.places(w.BUT)
    words.take(w.YES)
    words.take(w.DO_IT)
    condition = words.take(w.BUT)
    words.take(w.GREETING)
    rest = Words(words.text.replace("~", " ").replace("|", " "))
    rest.take(w.THANKS)
    weak = rest.has(w.WEAK_YES)                       # looked for first: "aam" is Tamil for yes and also "am"
    if not yes and not no:
        for pattern in (w.WEAK_YES, w.FILLER, w.DELIVER, _HMM):
            rest.take(pattern)
        return "yes" if weak and not rest.left() and "~" not in words.text and "?" not in words.raw else ""
    rest.take(w.FILLER)
    rest.take(w.DELIVER)
    if understood and not no and _booked_after(words_before, but, yes):
        return "yes"
    if yes and condition and rest.left() and not (understood and not no and all(word in _SMALL_EXTRAS or word.isdigit() and int(word) <= 12 for word in rest.left())):   # "yes, but only if you open the box"
        return "no" if no and max(no) > max(yes) else ""
    return "yes" if yes and (not no or max(yes) > max(no)) else "no"


_BOOK_IT = phrases("/(?:book|confirm|final|done|pakka|बुक|कन्फर्म|फाइनल|पक्का|डन|புக்|கன்ஃபார்ம்|கன்பார்ம்)[^ ]*(?: (?:karo|kar do|kardo|kar dijiye|hai|h|it|that|this|करो|कर दो|कर दीजिए|है|pannunga|panunga|pannidunga|பண்ணுங்க|பண்ணிடுங்க))?/")


def _booked_after(text: str, but: set, yes: set) -> bool:
    """"Ok but call from the gate, there is a dog. Yes, book it": the last part settles it."""
    tokens = text.split()
    settled = {place for match in _BOOK_IT.finditer(text) for place in [text.count(" ", 0, match.start()) - 1]} & yes
    return bool(but and settled) and "|" in tokens[max(but):max(settled)]


_A_NUMBER = re.compile(r"(?<= )(?:number|nambar|numbar|num|contact|नंबर|नम्बर|நம்பர்|எண்)(?= )")


def _only_sends(message: str) -> bool:
    """True for "send it" and "hmm bhej do", with no other wish and no question in it."""
    words = Words(message)
    if any(pattern.match(words.text) for pattern in (_IS_IT, _DO_YOU, _HAVE_YOU)) or _A_NUMBER.search(words.text):          # "is it booked", "will you send it", "send the number"
        return False
    sends = words.take(w.DELIVER)
    for pattern in (w.WEAK_YES, w.FILLER, w.THANKS, w.GREETING, _POLITE, _HMM):
        words.take(pattern)
    return sends and not words.left() and "?" not in message


def _orders(words: Words, details: set) -> set:
    """Where "kar do" (do it) means yes: alone or next to a day or a payment, not in "complaint kar do"."""
    orders = words.places(w.DO_IT)
    known = orders | details | words.places(w.YES) | words.places(w.FILLER) | words.places(w.GREETING) | words.places(w.THANKS)
    busy = _clauses_of(words, {place for place, token in enumerate(words.text.split()) if token != "|" and place not in known})
    return {place for place in orders if _clause_at(words, place) not in busy}


def _is_question(words: Words, place: int) -> bool:
    """True if the clause ends in "?" or "kya": "sahi time pe aaoge?", "yes?", "UPI chalega kya"."""
    tokens = words.text.split()
    end = next((p for p in range(place, len(tokens)) if tokens[p] == "|"), None)
    last = tokens[(len(tokens) if end is None else end) - 1]
    if last in ("kya", "क्या") and tokens[place] != last:
        return True
    return end is not None and "?" in words.raw[words.spans[end][0]:words.spans[end][1]]


def _clause_at(words: Words, place: int) -> int:
    return words.text.split()[:place].count("|")


def _places_in(words: Words, clauses: set) -> set:
    return {place for place in range(len(words.spans)) if _clause_at(words, place) in clauses}


def _not_on_weekends(match) -> str:
    """"Weekdays only" is "not Saturday", as there is no Sunday delivery. The number of words stays the same."""
    return "~ " * (len(match.group().split()) - 2) + "not saturday"


def _clauses_of(words: Words, places: set) -> set:
    return {_clause_at(words, place) for place in places}


def language_of(words: Words, before: str = "en") -> str:
    """The language to answer in. A short neutral message ("ok", an address) keeps the language used so far."""
    tamil = sum("\u0b80" <= ch <= "\u0bff" for ch in words.raw)
    hindi = sum("\u0900" <= ch <= "\u097f" for ch in words.raw)
    if tamil or hindi:
        return "ta" if tamil >= hindi else "hi"
    hinglish, tamil_words, english = (len(words.places(pattern)) for pattern in (HINGLISH, TAMIL_IN_ENGLISH, ENGLISH))
    if tamil_words and tamil_words >= hinglish:
        return "ta"
    if hinglish and (hinglish * 2 >= english or before == "hinglish"):
        return "hinglish"
    if english >= 2 or (english and before == "en"):
        return "en"
    return before
