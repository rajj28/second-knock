"""The words the rules reader knows: English, Hinglish, Hindi, Tamil, and Tamil in English letters.

Only data. A phrase ends with * when any ending is fine. How the lists are used is in rules.py and when.py.
"""
from app.agent.text import phrases

# Said around the real message. Taken out first, because some hold words like "morning" or "right".
NEUTRAL = phrases("""
good morning, good afternoon, good evening, good night, gud morning, right now, no need*, no change*, no other change*,
nothing else, no more changes, maf kijiye, maf karna, maf karo, maf kar do, sorry, excuse me, माफ कीजिए, माफ कीजिये, माफ करना, माफ करो, माफ कर दो, सॉरी, மன்னிக்கவும், மன்னிச்சிடுங்க, சாரி, mannikkavum, mannichidunga, haha, ha ha, hahaha, no worries, let me know, as well, all the best, at least,
काई बदलाव नहीं, कोई बदलाव नहीं, और कुछ नहीं, बस इतना ही, aur kuch nahi, aur kuchh nahi, bas itna hi, koi change nahi, koi badlav nahi,
காலை வணக்கம், மாலை வணக்கம், kalai vanakkam, malai vanakkam, வேற எதுவும் இல்லை, வேறு எதுவும் இல்லை,
message kar*, msg kar*, sms kar*, whatsapp kar*, मैसेज कर*, मेसेज कर*, மெசேஜ் பண்ணுங்க*, மெசேஜ் செய்யுங்க*, message pannunga*""")
GREETING = phrases("""
hello, hi, hey, helo, hii, dear, sir, madam, maam, mam, namaste, namaskar, नमस्ते, नमस्कार, வணக்கம், vanakkam, ram ram, राम राम""")
THANKS = phrases("""
thanks, thank you, thank u, thankyou, thanku, thx, tnx, ty, dhanyavad, dhanyawad, shukriya, meherbani, धन्यवाद, शुक्रिया, थैंक्यू, थैंक्स,
நன்றி*, nandri, tq, 🙏, welcome""")
FILLER = phrases("""
bhai, bhaiya, bhaiyya, bro, yar, ji, please, pls, plz, plse, kindly, anna, akka, sister, didi, uncle, boss, ok, okay, okey, so, well, oh, ah, um,
and, the, it, is, its, that, this, thats, i, im, am, we, you, me, my, your, for, to, a, an, of, on, in, at, be, are, all, same, only, then, now, also, too, very, just,
hai, h, he, hain, ho, hu, hoon, hun, main, mai, mein, me, mujhe, mera, meri, aap, ap, tum, ye, yeh, woh, wo, vo, ko, ka, ki, ke, se, pe, bhi, hi, to, toh, na, aur, ab, bas,
है, हैं, हूं, हो, मैं, में, मुझे, मेरा, मेरी, आप, यह, ये, वह, वो, को, का, की, के, से, पर, भी, ही, तो, ना, और, अब, बस, भाई, भैया, जी, प्लीज, कृपया, यार,
நான், எனக்கு, என், நீங்க, நீங்கள், அது, இது, தான், அண்ணா, சார், மேடம், ப்ளீஸ், தயவு, செய்து, இருக்கு, உள்ளது, nan, enakku, en, neenga, adhu, idhu, than, dhan, pa, da, nga, irukku, iruku,
address, details, detail, time, slot, date, day, plan, booking, message, delivery, order, parcel, number, पता, समय, दिन, சார்*, நேரம், முகவரி,
🏻, 🏼, 🏽, 🏾, 🏿, 😊, 🙂, 😀, 😄, ❤, 🎉, ☺, 😅, 😂""")

# --- Stop writing to me -----------------------------------------------------------------------------------------
NOT_STOP = phrases("""
message karo call mat*, message kar do call mat*, message karo phone mat*, msg karo call mat*, msg karo phone mat*, मैसेज करो कॉल मत*, मैसेज करो फोन मत*,
bus stop*, metro stop*, auto stop*, last stop, next stop, non stop, nonstop, dont stop, do not stop, stop at, stop near, stop by, stop asking*, stop wasting*,
stop the delivery, stop delivery, stop this delivery, stop my delivery, stop the parcel, stop my parcel, stop this parcel, stop the order, stop my order, stop this order,
stop sending the parcel, stop sending this parcel, stop sending my parcel, stop sending the order, stop sending this order, stop sending it, stop the shipment,
stop lying*, stop shouting*, stop giving*, stop making*, cant stop*, stop joking*,
delivery stop*, parcel stop*, order stop*, delivery band*, parcel band*, order band*, delivery rok*, parcel rok*, order rok*,
stop karo .. return*, stop the return*, stop this return*, stop return*, return stop*, return band*, return rok*, return .. stop kar*, cancel stop*, stop the cancel*,
रिटर्न रोक*, वापसी रोक*, रिटर्न बंद*, डिलीवरी रोक*, पार्सल रोक*, ऑर्डर रोक*""")
_MESSAGES = "message messages msg msgs sms mesej mesage notification notifications मैसेज मेसेज मैसेजेस एसएमएस संदेश மெசேஜ் மெசேஜ்கள் செய்தி எஸ்எம்எஸ்"
_NOT_WANTED = "nahi chahiye, nahin chahiye, nhi chahiye, nai chahiye, नहीं चाहिए, नही चाहिए, नहीं चाहिये, mat bhej*, मत भेज*, வேண்டாம், வேணாம், vendam, venam"
STOP = phrases("""
message .. niruth*, messages .. niruth*, msg .. niruth*, whatsapp .. niruth*, whatsapp .. mat bhej*, whatsapp .. mat kar*, message .. mat bhej*, message .. mat kar*, msg .. mat bhej*, msg .. mat kar*, aage se .. mat bhej*, is number pe .. mat bhej*, is number par .. mat bhej*, is no pe .. mat bhej*, is no | pe .. mat bhej*,
quit messag*, quit text*, quit contact*, quit calling*, quit sending*, sms bhejna rok*, message bhejna rok*, messages bhejna rok*, msg bhejna rok*, message rok*, messages rok*, msg rok*, sms rok*,
message karna rok*, msg karna rok*, sms karna band*, sms bhejna band*, nahi chahiye .. message*, nahi chahiye .. msg*, nahi chahiye .. sms*, message .. nahi chahiye, messages .. nahi chahiye,
मैसेज रोक*, मेसेज रोक*, मैसेज भेजना रोक*, मेसेज भेजना रोक*, मैसेज करना रोक*, नहीं चाहिए .. मैसेज*, मैसेज .. नहीं चाहिए*, வேண்டாம் .. மெசேஜ்,
enough with the messages, enough with the msgs, enough with these messages, enough messages, enough of these messages, no more of these messages,
व्हाट्सएप .. मत भेज*, व्हाट्सएप .. मत कर*, व्हाट्सएप मत*, मैसेज .. मत भेज*, मैसेज .. मत कर*, आगे से .. मत भेज*, மெசேஜ் .. நிறுத்*, வாட்ஸ்அப் .. அனுப்பாதீ*, வாட்ஸப் .. அனுப்பாதீ*,
unsubscribe*, opt out, opt me out, optout, opting out, remove my number*, remove my no, remove my contact*, delete my number*, delete my contact*, lose my number*, remove me from*, take me off*, take my number off*,
dont message*, do not message*, dont text*, do not text*, dont msg*, do not msg*, dont contact*, do not contact*, dont write to me*, never message*, never contact*, never text*, dont ever message*, dont ever contact*,
dont send me messages, dont send messages, dont send any messages, dont send me any message*, dont send me any msg*, dont send more messages, dont send any more messages, dont send me any more*, do not send me messages, do not send messages, do not send any messages, do not send me any more*, dont call or message*, do not call or message*,
stop messag*, stop texting*, stop contact*, stop calling*, stop sending messages, stop sending me messages, stop sending me, stop sending these*, stop msg*, stop bothering*, stop disturbing*, stop harassing*, stop spamming*, stop all messages, stop these messages, stop the messages, stop this chat, stop chat*,
no more messages, no more message, no more texts, no more msgs, no more msg, no more calls, leave me alone, not to message*, not to contact*, block this number, dont want messages, dont want any messages, dont want your messages, dont want any more messages, dont want these messages,
message mat*, messages mat*, msg mat*, msgs mat*, sms mat*, mesage mat*, message na karo, message na bhejo, message na kare*, msg na karo, msg na bhejo, message band*, messages band*, msg band*, msgs band*, sms band*, message bhejna band*, messages bhejna band*, msg bhejna band*, message karna band*, msg karna band*, messages karna band*, bhejna band karo, bhejna band kar*,
message nahi chahiye, messages nahi chahiye, msg nahi chahiye, contact mat*, stop karo, stop kar do, stop kar dijiye, stop kijiye, stop bhejna*, number hata*, number delete*, number nikal*, no hata do, dobara message mat*, dubara message mat*, aage se message mat*,
मैसेज मत*, मेसेज मत*, मैसेजेस मत*, संदेश मत*, एसएमएस मत*, मैसेज बंद*, मेसेज बंद*, संदेश बंद*, मैसेज भेजना बंद*, मेसेज भेजना बंद*, संदेश भेजना बंद*, मैसेज करना बंद*, मेसेज करना बंद*, मैसेज न भेज*, मैसेज न कर*, मैसेज ना भेज*, मैसेज ना कर*, संदेश न भेज*, मैसेज नहीं चाहिए*, मेसेज नहीं चाहिए*, संपर्क मत*, संपर्क न कर*, नंबर हटा*, नम्बर हटा*, नंबर डिलीट*, नंबर निकाल*, भेजना बंद कर*, स्टॉप कर*, अनसब्सक्राइब*,
மெசேஜ் அனுப்பாதீ*, மெசேஜ் அனுப்பாதே*, மெசேஜ் பண்ணாதீ*, மெசேஜ் பண்ணாதே*, மெசேஜ் செய்யாதீ*, மெசேஜ் வேண்டாம், மெசேஜ் அனுப்ப வேண்டாம், மெசேஜ் நிறுத்து*, மெசேஜ் அனுப்புவதை நிறுத்து*, மெசேஜ் அனுப்பறத நிறுத்து*, மெசேஜை நிறுத்து*, மெசேஜ் எல்லாம் நிறுத்து*, செய்தி அனுப்பாதீ*, செய்திகள் அனுப்பாதீ*, செய்தி வேண்டாம், செய்திகள் வேண்டாம், செய்தி அனுப்ப வேண்டாம், செய்திகளை நிறுத்து*, செய்தி அனுப்புவதை நிறுத்து*, தொடர்பு கொள்ளாதீ*, தொடர்பு கொள்ள வேண்டாம், நம்பரை நீக்கு*, நம்பர நீக்கு*, எண்ணை நீக்கு*, நம்பரை எடுத்து*, நம்பர எடுத்து*, நம்பரை டெலிட்*,
message anup*th*, message anup*dh*, message pannath*, message pannadh*, msg anup*th*, msg anup*dh*, msg pannath*, msg pannadh*, message vendam, msg vendam, messages vendam, message niruthu*, msg niruthu*, number remove pannu*, number delete pannu*, stop pannu*, contact pannath*, contact pannadh*""", ", ".join(f"{word} {no}, {word} .. {no}" for word in _MESSAGES.split() for no in _NOT_WANTED.split(", ")))
# These mean "stop" only when they are a clause of their own.
STOP_ALONE = phrases("stop, stop it, stop this, stop now, stop all, stop stop, please stop, stop please, pls stop, stop pls, just stop, स्टॉप, ஸ்டாப், நிறுத்து, நிறுத்துங்க, நிறுத்துங்கள், niruthu, niruthunga, niruthungal")

# --- Return, or keep ---------------------------------------------------------------------------------------------
KEEP = phrases("""
dont cancel*, do not cancel*, not cancel*, never cancel*, didnt cancel*, did not cancel*, havent cancel*, not to cancel*, cancel mat*, cancel na kar*, cancel nahi kar*, cancel nahi kiya*, cancel nahi hona*, why cancel*, why is it cancel*, why was it cancel*, why was my order cancel*, why is my order cancel*, why did you cancel*, why have you cancel*, who cancel*, cancel kyu*, cancel kis*, kisne cancel*, kyu cancel*, kyun cancel*, cancel kaise*,
not refused*, never refused*, didnt refuse*, did not refuse*, havent refused*, not reject*, didnt reject*, did not reject*, never reject*, mana nahi kiya*, mana nahi ki, mana kab kiya, refuse nahi kiya*, reject nahi kiya*,
dont send it back*, dont send back*, do not send it back*, do not send back*, dont return*, do not return*, not return*, dont take it back*, wapas mat*, vapas mat*, wapis mat*, return mat*, return nahi kar*, wapas nahi*, i still want*, still want*, still need*, still interested, i do want*, i want to keep*, keep the order, keep my order, keep it, keep the parcel, dont want to cancel*, dont want to return*, do not want to cancel*, dont want it cancel*, dont want it return*,
रद्द मत*, रद्द न कर*, रद्द ना कर*, रद्द नहीं*, रद्द क्यों*, क्यों रद्द*, किसने रद्द*, कैंसिल मत*, कैंसिल न कर*, कैंसिल ना कर*, कैंसिल नहीं*, कैंसिल क्यों*, क्यों कैंसिल*, किसने कैंसिल*, कैंसल मत*, मना नहीं किया*, मना नही किया*, मना कब किया*, वापस मत*, वापस नहीं*, वापिस मत*, रिटर्न मत*, लौटाना नहीं*, मत लौटा*,
ரத்து செய்யாதீ*, ரத்து செய்யாதே*, ரத்து பண்ணாதீ*, ரத்து செய்ய வேண்டாம், ரத்து பண்ண வேண்டாம், ரத்து வேண்டாம், ரத்து செய்யவில்லை, ரத்து பண்ணல*, ஏன் ரத்து*, யார் ரத்து*, கேன்சல் பண்ணாதீ*, கேன்சல் செய்யாதீ*, கேன்சல் பண்ண வேண்டாம், கேன்சல் செய்ய வேண்டாம், கேன்சல் வேண்டாம், கேன்சல் பண்ணல*, ஏன் கேன்சல்*, யார் கேன்சல்*, மறுக்கவில்லை, மறுக்கல*, நிராகரிக்கவில்லை, திருப்பி அனுப்பாதீ*, திருப்பி அனுப்ப வேண்டாம், திரும்ப அனுப்பாதீ*, ரிட்டர்ன் பண்ணாதீ*, ரிட்டர்ன் பண்ண வேண்டாம்,
cancel pannath*, cancel pannadh*, cancel panna vendam, cancel vendam, cancel pannala, cancel pannave illa, yen cancel*, yaru cancel*, return pannath*, return pannadh*, thiruppi anuppath*, thiruppi anuppadh*, marukkala, refuse pannala,
stop the return*, stop this return*, stop return*, stop karo .. return*, return stop*, return band*, return rok*, return .. stop kar*, stop the cancel*, रिटर्न रोक*, रिटर्न बंद*, वापसी रोक*""")
RETURN = phrases("""
cancel*, never order*, didnt order*, did not order*, not order*, havent order*, have not order*, no order placed, not placed*, didnt place*, did not place*, never placed*, not my order, not my parcel, not mine, isnt mine, didnt buy*, didnt book*,
return it, return this, return the*, return my*, return please, please return, want to return, return to seller, return to sender, return order, return parcel, return kar*, return karo, return krdo, return chahiye, return pannu*, return back, send it back, send back, send this back, send the parcel back, take it back, take back, take this back, take the parcel back,
refuse, i refuse*, refused it, i reject*, reject it, reject the*, reject kar*, stop the delivery, stop delivery, stop this delivery, stop my delivery, stop the parcel, stop my parcel, stop this parcel, stop the order, stop my order, stop this order, stop the shipment, stop sending the parcel, stop sending this parcel, stop sending my parcel, stop sending the order, stop sending this order, stop sending it,
no longer need*, no longer want*, not needed*, not required*, not interested*, dont need it*, dont need this*, dont need the*, do not need*, bought elsewhere, bought it elsewhere, bought from*, already bought*, got it elsewhere, got another one, wrong order,
order nahi kiya*, order nahi kara*, order hi nahi*, order nahi diya*, order nai kiya*, order kiya hi nahi*, order kiya nahi*, maine order nahi*, nahi mangwaya*, nahi mangaya*, nahi mangvaya*, mangwaya nahi*, mangaya nahi*, mangwaya hi nahi*, mangaya hi nahi*, mera nahi hai, mera order nahi*, mera parcel nahi*,
wapas le*, wapas bhej*, wapas kar*, wapas krdo, wapas karo, wapas lo, vapas le*, vapas bhej*, vapas kar*, wapis le*, wapis bhej*, wapis kar*, vapis le*, vapis kar*, lauta*, wapas ho jaye, delivery band*, parcel band*, order band*, delivery stop*, parcel stop*, order stop*, delivery rok*, zarurat nahi*, zaroorat nahi*, jarurat nahi*, jaroorat nahi*, jarurt nahi*, kharid liya*, le liya hai*, dusri jagah se*,
रद्द*, कैंसिल*, कैंसल*, केंसल*, ऑर्डर नहीं किया*, आर्डर नहीं किया*, ऑर्डर ही नहीं*, आर्डर ही नहीं*, ऑर्डर नहीं दिया*, ऑर्डर किया ही नहीं*, नहीं मंगाया*, नहीं मंगवाया*, मंगाया नहीं*, मंगवाया नहीं*, मंगाया ही नहीं*, मंगवाया ही नहीं*, मेरा नहीं है, मेरा ऑर्डर नहीं*, मेरा पार्सल नहीं*,
वापस ले*, वापस भेज*, वापस कर*, वापस लो, वापिस ले*, वापिस भेज*, वापिस कर*, लौटा*, रिटर्न*, जरूरत नहीं*, डिलीवरी बंद*, डिलीवरी रोक*, पार्सल बंद*, ऑर्डर बंद*, मना कर दिया*, मना कर दो, खरीद लिया*, दूसरी जगह से*,
ரத்து*, கேன்சல்*, ஆர்டர் செய்யவில்லை*, ஆர்டர் செய்யவே இல்லை*, ஆர்டர் செய்யல*, ஆர்டர் பண்ணவில்லை*, ஆர்டர் பண்ணல*, ஆர்டர் பண்ணவே இல்ல*, ஆர்டர் பண்ணவே*, ஆர்டர் கொடுக்க*, என்னுடையது இல்லை, என்னோடது இல்ல*, திருப்பி அனுப்பு*, திருப்பி எடுத்து*, திருப்பி எடு*, திரும்ப அனுப்பு*, திரும்ப எடுத்து*, திரும்பி அனுப்பு*, திருப்பி கொடு*, ரிட்டர்ன்*, டெலிவரி நிறுத்து*, டெலிவரியை நிறுத்து*, பார்சல் நிறுத்து*, பார்சலை நிறுத்து*, ஆர்டரை நிறுத்து*, டெலிவரி வேண்டாம், பார்சல் வேண்டாம், ஆர்டர் வேண்டாம், தேவையில்லை*, தேவை இல்லை*, தேவையில்ல*, வாங்கிட்டேன்*, வாங்கிவிட்டேன்*,
order pannala*, order pannave*, order panala*, order seyala*, order seiyala*, order seyyala*, order panlai*, thiruppi anup*, thirupi anup*, thirumba anup*, thiruppi edu*, thirumba edu*, delivery niruthu*, parcel niruthu*, thevai illa*, thevaiyilla*, thevai ila*, vangiten*, vaangitten*, parcel vendam, order vendam, delivery vendam""")
# "I don't want it" means a return, unless the same clause names a day or a time: then it rules that out.
NOT_ORDERED = phrases("""
never order*, didnt order*, did not order*, not order*, havent order*, have not order*, no order placed, not placed*, didnt place*, did not place*, never placed*, not my order, not my parcel, not mine, isnt mine, didnt buy*, didnt book*, wrong order,
order nahi kiya*, order nahi kara*, order hi nahi*, order nahi diya*, order nai kiya*, order kiya hi nahi*, order kiya nahi*, maine order nahi*, nahi mangwaya*, nahi mangaya*, nahi mangvaya*, mangwaya nahi*, mangaya nahi*, mangwaya hi nahi*, mangaya hi nahi*, mera nahi hai, mera order nahi*, mera parcel nahi*,
ऑर्डर नहीं किया*, आर्डर नहीं किया*, ऑर्डर ही नहीं*, आर्डर ही नहीं*, ऑर्डर नहीं दिया*, ऑर्डर किया ही नहीं*, नहीं मंगाया*, नहीं मंगवाया*, मंगाया नहीं*, मंगवाया नहीं*, मंगाया ही नहीं*, मंगवाया ही नहीं*, मेरा नहीं है, मेरा ऑर्डर नहीं*, मेरा पार्सल नहीं*,
ஆர்டர் செய்யவில்லை*, ஆர்டர் செய்யவே இல்லை*, ஆர்டர் செய்யல*, ஆர்டர் பண்ணவில்லை*, ஆர்டர் பண்ணல*, ஆர்டர் பண்ணவே*, ஆர்டர் கொடுக்க*, என்னுடையது இல்லை, என்னோடது இல்ல*,
order pannala*, order pannave*, order panala*, order seyala*, order seiyala*, order seyyala*, order panlai*""")
DONT_WANT = phrases("""
dont want*, do not want*, didnt want*, dont wnt*, no want, dont deliver*, do not deliver*, dont send*, do not send*, dont bring*, do not bring*,
nahi chahiye*, nahin chahiye*, nahi chaiye*, nai chahiye*, nhi chahiye*, nhi chaiye*, nahi chahie*, ni chahiye*, chahiye nahi*, chahiye hi nahi*, nahi lena*, nahi loonga, nahi lunga, nahi lungi, nahi lenge, nhi lena*, mat bhej*, mat lana*, mat lao, mat dena*, mat do, nahi mangta*,
नहीं चाहिए*, नही चाहिए*, नहीं चाहिये*, नही चाहिये*, नहीं लेना*, नहीं लूंगा*, नहीं लूंगी*, चाहिए ही नहीं*, चाहिए नहीं*, मत भेज*, मत ला*, मत दी*, मत दो,
வேண்டாம்*, வேணாம்*, வேணா, வேண்டா, அனுப்பாதீ*, அனுப்பாதே*, கொண்டு வராதீ*, எடுத்து வராதீ*,
vendam*, venam*, venda, vendaam*, vena, anuppath*, anuppadh*, kondu varath*, kondu varadh*""")

# --- Money --------------------------------------------------------------------------------------------------------
DISCOUNT = phrases("""
discount*, refund*, cashback, cash back, coupon*, offer do*, offer hai*, offer chahiye, any offer, give offer, some offer, less price, reduce*, lower the price, lower price, price kam*, rate kam*, paise kam*, amount kam*, kam kar*, kam karo, thoda kam*, kuch kam*, half price, half payment, half amount, for free, free delivery, free mein*, free me*, free of cost, muft*, compensation*, compensate*, money back, my money back, paisa wapas*, paise wapas*, paisa vapas*, paise vapas*, pay only*, only pay*, will pay only*, will only pay*, will give only*, sirf * dunga, sirf * de sakta, sasta*, best price, % off, percent off, waive*,
छूट*, डिस्काउंट*, रिफंड*, पैसे वापस*, पैसा वापस*, रिफ़ंड*, पैसे कम*, दाम कम*, रेट कम*, कीमत कम*, कम कर*, कम करो, कुछ कम*, थोड़ा कम*, मुफ्त*, फ्री में*, कैशबैक*, मुआवजा*, सस्ता*, ऑफर दो*, ऑफर दी*,
தள்ளுபடி*, டிஸ்கவுண்ட்*, டிஸ்கௌண்ட்*, டிஸ்கவுன்ட்*, ரீஃபண்ட்*, ரீபண்ட்*, பணத்தை திருப்பி*, பணத்தை திரும்ப*, பணம் திருப்பி*, பணம் திரும்ப*, காசு திருப்பி*, காச திருப்பி*, விலை குறை*, விலையை குறை*, விலைய குறை*, குறைச்சு*, குறைத்து*, கம்மி*, இலவச*, ஃப்ரீ டெலிவரி*, ஃப்ரீயா*, ஃப்ரீ .. குடு*, ஃப்ரீ .. கொடு*, ஃப்ரீ .. தா*, இழப்பீடு*,
kammi*, koraich*, kuraich*, kurachu*, vilai kura*, thallupadi*, ilavasa*, panam thirupp*, panatha thirupp*, kasu thirupp*""")
NOT_PREPAID = phrases("""
cant pay online, cannot pay online, dont want to pay online, wont pay online, will not pay online, not pay online, not paying online, not online, no online*, no upi, no gpay, dont have upi*, dont have gpay*, dont use upi*, dont use gpay*, dont have online*, no advance*, not in advance, wont pay in advance, will not pay in advance, cant pay in advance, dont send link, dont send a link, dont send me a link, dont send any link, no link, not upi, dont want link, dont want upi*, dont want online*,
online nahi*, upi nahi*, gpay nahi*, link mat*, link nahi*, online payment nahi*, online pay nahi*, pehle paisa nahi*, pehle paise nahi*, advance nahi*,
ऑनलाइन नहीं*, यूपीआई नहीं*, लिंक मत*, लिंक नहीं*, ऑनलाइन पेमेंट नहीं*, ऑनलाइन भुगतान नहीं*, पहले पैसे नहीं*,
ஆன்லைன் வேண்டாம், ஆன்லைனில் முடியாது, ஆன்லைன்ல முடியாது, யுபிஐ இல்லை*, யுபிஐ இல்ல*, லிங்க் வேண்டாம், லிங்க் அனுப்பாதீ*, ஆன்லைன்ல வேண்டாம், ஆன்லைனில் வேண்டாம், online la mudiyathu, online mudiyathu, online vendam, upi illa*, link vendam""")
PAID = phrases("""
already paid*, i paid*, i have paid*, have already paid*, paid it*, paid already*, payment done*, payment is done*, payment completed*, made the payment*, did the payment*, prepaid tha*, prepaid order*, prepaid already*, already prepaid*, already online*,
payment kar diya*, payment kar di*, payment ho gay*, pay kar diya*, paise de diye*, paise bhej diye*, pehle hi pay*, पेमेंट कर दिया*, पेमेंट कर दी*, पेमेंट हो गया*, भुगतान कर दिया*, भुगतान हो गया*, पैसे दे दिए*, पहले ही पे*,
பணம் கட்டிட்டேன்*, பணம் கட்டிவிட்டேன்*, பணம் செலுத்திவிட்டேன்*, பணம் செலுத்திட்டேன்*, பணம் அனுப்பிட்டேன்*, பேமெண்ட் பண்ணிட்டேன்*, ஏற்கனவே பணம்*, panam kattiten*, panam kattitten*, payment panniten*, payment pannitten*""")
PREPAID = phrases("""
upi*, link, the link, gpay*, g pay, google pay, phonepe*, phone pe, phonepay, paytm*, bhim, online pay*, pay online, paid online, paying online, pay it online, pay the amount online, online transfer*, online payment*, payment online, online*, payment link*, pay link, paylink, payment ka link*, send link, send me link, send a link, send the link, send me a link, send me the link, share link, share the link, link bhej*, link send*, link do, link de do, link dijiye, link chahiye, link please, link pls, pay now, pay right now, pay immediately, prepaid*, pre paid, prepay*, pay in advance, pay before*, pay first, advance payment, by card, with card, card payment, card se*, credit card*, debit card*, qr, qr code*, scan*, net banking, netbanking, wallet, transfer kar*, abhi pay*, abhi payment*, pay kar deta*, pay kar dunga, pay kar du, cashless, digital payment,
ऑनलाइन*, यूपीआई*, यूपीआइ*, गूगल पे*, फोनपे*, फोन पे, पेटीएम*, जीपे*, पेमेंट लिंक*, पेमेंट का लिंक*, भुगतान लिंक*, भुगतान का लिंक*, लिंक भेज*, लिंक दे*, लिंक दी*, लिंक दो, लिंक चाहिए, अभी पे*, अभी भुगतान*, अभी पेमेंट*, प्रीपेड*, कार्ड से*, क्यूआर*,
ஆன்லைன*, யுபிஐ*, யூபிஐ*, யுபிஜ*, ஜிபே*, கூகுள் பே*, ஃபோன்பே*, போன்பே*, பேடிஎம்*, லிங்க்*, லிங்க*, பேமெண்ட் லிங்க்*, கார்டு*, கார்ட்*, இப்பவே பே*, இப்போதே பணம்*, இப்பவே பணம்*,
online la*, link anup*, link kudu*, link thaa*, link tharunga""")
CASH = phrases("""
cash on delivery, cod, c o d, pay cash, pay by cash, pay in cash, paying cash, by cash, in cash, give cash, cash only, only cash, cash payment, cash is fine, cash is ready, cash ready*, have cash, have the cash, have cash ready, keep cash, keep the cash*, cash with me, arrange cash, arrange the cash, arranged cash, arrange money, cash will be ready, cash now, got cash, got the cash,
cash dunga, cash dungi, cash de dunga, cash de dungi, cash denge, cash hi*, cash se*, cash mein*, cash rakh*, cash ready rakh*, cash rahega*, cash ready rahega*, cash hai, cash ho jayega*, cash aa gaya*, paise ready*, paisa ready*, paise de dunga, paise hain, cash arrange*, paise arrange*, cash kar lunga*, cash la*,
कैश दूंगा, कैश दूंगी, कैश दे*, कैश में*, कैश ही*, कैश रख*, कैश तैयार*, कैश रहेगा*, कैश है, नकद दूंगा, नकद दूंगी, नकद दे*, नकद में*, नकद ही*, नकद रख*, नकद तैयार*, नकद रहेगा*, नकद है, पैसे तैयार*, पैसे रख*, पैसे दे दूंगा, पैसे दे दूंगी, सीओडी, कैश ऑन डिलीवरी,
கேஷ் தர*, கேஷ் குடு*, கேஷ் கொடு*, கேஷ் ரெடி*, கேஷ் வெச்சு*, கேஷ் வைச்சு*, கேஷ் ஆன் டெலிவரி, கேஷ்ல, கேஷா*, பணமாக*, பணமா*, பணம் தர*, பணம் ரெடி*, பணம் வெச்சு*, பணம் வைச்சு*, பணம் தயார்*, பணம் கொடு*, பணம் குடு*, ரொக்கம*, காசு ரெடி*, காசு தர*, காசு வெச்சு*,
cash kuduk*, cash tharen*, cash ready ah*, cash vechu*, cash vachu*, kasu ready*, kasu vechu*, panam ready*, panam tharen*, panam kuduk*""")
NO_CASH = phrases("""
no cash, not have cash, dont have cash, didnt have cash, did not have cash, do not have cash, dont have the cash, had no cash, cash wasnt*, cash not*, no money, not have money, dont have money, didnt have money, short of cash, no change with me, out of cash, without cash,
cash nahi*, cash nhi*, cash nai*, paise nahi*, paisa nahi*, paise nhi*, paisa nhi*, paise kam pad*, cash khatam*, कैश नहीं*, नकद नहीं*, पैसे नहीं*, पैसा नहीं*, कैश नही*, नकद नही*, पैसे नही*,
கேஷ் இல்ல*, பணம் இல்ல*, காசு இல்ல*, ரொக்கம் இல்ல*, cash illa*, kasu illa*, panam illa*, cash ila*, kasu ila*""")

# --- People and calls ------------------------------------------------------------------------------------------------
CALL_FIRST = phrases("""
call before*, call me before*, ring before*, ring me before*, phone before*, phone me before*, inform before*, inform me before*, call once before*, call me once before*, call first, call me first, call when*, call me when*, call once you*, call me once you*, call on arrival, call on reaching, call after reaching, call and come, after calling, give a call before*, give me a call before*, give me a call when*, call beforehand, just call me when*, must call*, tell me before*, message before*,
aane se pehle*, ane se pehle*, aane se phle*, aane se pahle*, ane se pahle*, pehle call*, pehle phone*, pahle call*, phle call*, call karke*, call kar ke*, call krke*, phone karke*, phone kar ke*, call kar lena, call kar dena, call kar lijiye*, call kar dijiyega, phone kar lena, phone kar dena, call karna*, phone karna*, ek call*, ek baar call*, batake aana, bata ke aana, bata kar aana, bol ke aana,
आने से पहले*, पहले कॉल*, पहले फोन*, कॉल करके*, कॉल कर के*, फोन करके*, फोन कर के*, कॉल कर लेना*, कॉल कर देना*, फोन कर लेना*, फोन कर देना*, एक बार कॉल*, एक कॉल*, बता कर आना, बताकर आना, बताकर आइए*, कॉल कर लीजिएगा, कॉल कीजिएगा, फोन कीजिएगा,
போன் பண்ணிட்டு*, போன் பண்ணிவிட்டு*, போன் செய்துவிட்டு*, போன் செஞ்சுட்டு*, கால் பண்ணிட்டு*, கால் பண்ணிவிட்டு*, கால் செய்துவிட்டு*, வருவதற்கு முன்*, வரதுக்கு முன்*, வர்றதுக்கு முன்*, வரும் முன்*, வரும்போது போன்*, வரும்போது கால்*, முன்னாடி போன்*, முன்னாடி கால்*,
phone pannitu*, phone pannittu*, call pannitu*, call pannittu*, varathuku munnadi*, varadhuku munnadi*, varathukku munnadi*, munnadi call*, munnadi phone*, varumbothu call*, varumpodhu call*,
message kar dena jab*, msg kar dena jab*, call kar dena jab*, phone kar dena jab*, message me when*, text me when*, msg me when*, jab aao .. call kar*, jab aao .. phone kar*, jab aao .. message kar*, jab aao .. msg kar*""")
PERSON = phrases("""
desk, talk to a person, talk to a human, talk to human, talk to someone, talk to somebody, speak to a person, speak to a human, speak to someone, speak to somebody, speak with someone, speak to human, talk with someone, talk to your*, speak to your*, connect me*, real person, real human, live agent, human agent, a human, customer care*, customer support, customer service, representative, executive, manager*, supervisor, senior, complaint*, complain*, helpline*,
call me*, please call, pls call, call back, callback, call pls, call please, give me a call*, can you call*, can someone call*, someone call*, phone me*, ring me*, want a call,
call karo*, call kro*, call kijiye*, call kar do, call kar dijiye, phone karo*, phone kijiye*, mujhe call*, mujhe phone*, call chahiye*, baat karni hai*, baat karna hai*, baat karao*, baat karwao*, baat karwa*, baat kara*, kisi se baat*, insan se*, admi se*, aadmi se*, shikayat*, bande se baat*,
कॉल करो*, कॉल कीजिए*, कॉल करें*, कॉल कर दीजिए*, फोन करो*, फोन कीजिए*, फोन करें*, मुझे कॉल*, मुझे फोन*, बात करनी है*, बात करना है*, बात कराओ*, बात कराइए*, बात करवा*, बात कराएं*, किसी से बात*, इंसान से*, आदमी से*, मैनेजर*, कस्टमर केयर*, शिकायत*,
போன் பண்ணுங்க*, போன் செய்யுங்க*, போன் பண்ண சொல்லு*, கால் பண்ணுங்க*, கால் செய்யுங்க*, கால் பண்ண சொல்லு*, கூப்பிடு*, பேசணும்*, பேச வேண்டும்*, பேசனும்*, பேச முடியுமா*, மனிதர்*, மனுஷ*, ஆள் கிட்ட*, ஆளிடம்*, ஒருவரிடம் பேச*, யாரிடமாவது*, யார்கிட்டயாவது*, மேனேஜர்*, கஸ்டமர் கேர்*, புகார்*,
phone pannunga*, phone panunga*, call pannunga*, call panunga*, kupdu*, koopidu*, pesanum*, pesa vendum*, pesa mudiyuma*, manager kitta*""")
# The parcel arrived damaged or opened: only a person can sort that out.
DAMAGED = phrases("""
damaged*, was damage*, broken*, box was torn, packet was torn, parcel was torn, torn box*, torn packet*, seal broken*, tampered*, box was open*, packet was open*, parcel was open*, already opened, box open tha*, box khula*, packet khula*, parcel khula*, khula hua tha*, phata hua*, fata hua*, phati hui*, toota hua*, tuta hua*, tooti hui*, tuti hui*, leaking*, leak ho*, crushed,
टूटा हुआ*, टूटी हुई*, फटा हुआ*, फटी हुई*, खुला हुआ*, डैमेज*, सील टूट*, உடைஞ்சு*, உடைந்து*, உடைஞ்ச*, கிழிஞ்சு*, கிழிந்து*, சேதம*, டேமேஜ்*, damage aagi*, odanju*, udanju*, udainju*, kizhinju*, kilinju*""")
# "50% off or I cancel": the return is only a threat
OTHERWISE = phrases("or, or else, otherwise, else, nahi to, nahi toh, nahin to, nahi tho, nhi to, nhi toh, warna, varna, warana, नहीं तो, वरना, वर्ना, இல்லனா, இல்லைனா, இல்லன்னா, இல்லேன்னா, illana, illena, illanna, illenna")
# "If it isn't here by tomorrow, cancel": not a return yet. "Cancel it if possible" is one.
CONDITION = phrases("if, agar, agr, unless, अगर, यदि, /\\S+(?:லைனா|லைன்னா|லன்னா|லேன்னா|லனா)/, /var\\w*l[ae]i?n+a/")
IF_POSSIBLE = phrases("if possible, if you can, if u can, if its possible, if it is possible, agar ho sake, agar possible, agar ho sakta, अगर हो सके, अगर संभव, अगर मुमकिन")
# The whole message is just "close it". As part of a longer message it is about the order.
CLOSE_IT = phrases("band karo, band kar do, band kardo, band kijiye, band kar dijiye, बंद करो, बंद कर दो, बंद कीजिए, बंद कर दीजिए")
WRONG_NUMBER = phrases("""
wrong number*, wrong no, wrong person, not my number, incorrect number, galat number*, galat no, galat aadmi*, गलत नंबर*, गलत आदमी*, रॉन्ग नंबर*, ராங் நம்பர்*, தவறான எண்*, தவறான நம்பர்*, தப்பான நம்பர்*, wrong nu, thappana number*, no such person*, no one by that name, nobody by that name, dont know this person*, i am not that person""")
NOBODY_CAME = phrases("""
nobody came*, no one came*, noone came*, none came*, no body came*, didnt come*, did not come*, never came*, hasnt come*, no delivery boy*, delivery boy didnt*, delivery boy did not*, delivery boy never*, delivery guy didnt*, delivery guy never*, no one called*, nobody called*, noone called*, didnt call*, did not call*, never called*, never got a call, got no call*, no call*, didnt get any call*, did not get any call*, did not receive any call*, didnt receive any call*, fake attempt*, false attempt*, fake update*, fake delivery attempt*, i was home*, i was at home*, was at home all*, we were home*, we were at home*, was home all*,
koi nahi aaya*, koi nahi aya*, koi nhi aaya*, koi nhi aya*, koi aaya hi nahi*, koi aaya nahi*, koi aya hi nahi*, koi aya nahi*, koi bhi nahi aaya*, koi bhi nahi aya*, koi call nahi*, koi phone nahi*, call nahi aaya*, call nahi aya*, phone nahi aaya*, phone nahi aya*, call hi nahi*, phone hi nahi*, ghar pe hi tha*, ghar pe hi thi*, ghar par hi tha*, ghar par hi thi*, ghar pe tha, ghar pe thi, jhooth*, jhuth*, jhoot*,
कोई नहीं आया*, कोई आया ही नहीं*, कोई आया नहीं*, कोई भी नहीं आया*, कोई कॉल नहीं*, कोई फोन नहीं*, कॉल नहीं आया*, कॉल नहीं आई*, फोन नहीं आया*, कॉल ही नहीं*, फोन ही नहीं*, घर पर ही था*, घर पर ही थी*, घर पे ही था*, घर पे ही थी*, झूठ*,
யாரும் வரல*, யாரும் வரவில்லை*, யாருமே வரல*, யாருமே வரவில்லை*, யாரும் வரவே*, யாருமே வரவே*, போன் வரல*, போன் வரவில்லை*, கால் வரல*, கால் வரவில்லை*, யாரும் போன்*, யாரும் கால்*, யாருமே போன்*, யாருமே கால்*, வீட்ல தான் இருந்தேன்*, வீட்லயே இருந்தேன்*, வீட்டில் தான் இருந்தேன்*, வீட்டில்தான் இருந்தேன்*, வீட்லதான் இருந்தேன்*, பொய்*,
yarum varala*, yarume varala*, yaarume varala*, yarum varave*, yarume varave*, phone varala*, call varala*, yarum call*, yarume call*, veetla dhan irundhen*, veetla than irunthen*, veetla than irundhen*, poi solr*""")
SOMEONE_ELSE = phrases("""
security*, guard, watchman*, neighbour*, neighbor*, padosi*, reception*, front desk, my wife*, my husband*, my mother*, my mom*, my father*, my dad*, my brother*, my sister*, my son*, my daughter*, my roommate*, my maid*, someone will be*, somebody will be*, someone at home*, family will*, wife*, mummy*, papa*, mata ji*, pati*, patni*, biwi*, bhai lega*, gharwale*, ghar wale*, koi hoga*, koi rahega*, koi na koi*, kaamwali*, office reception,
सिक्योरिटी*, गार्ड*, चौकीदार*, पड़ोसी*, पत्नी*, पति*, मम्मी*, पापा*, माताजी*, पिताजी*, घरवाले*, घर वाले*, कोई होगा*, कोई रहेगा*, कोई न कोई*, कोई ना कोई*,
செக்யூரிட்டி*, வாட்ச்மேன்*, பக்கத்து வீட்டு*, பக்கத்து வீட்ல*, அம்மா*, அப்பா*, மனைவி*, கணவர்*, வீட்டில் இருப்பார்*, வீட்ல இருப்பாங்க*, யாராவது இருப்பாங்க*, யாராவது இருப்பார்கள்*, amma*, appa*, manaivi*, veetla iruppanga*, yaravathu iruppanga*, yaravadhu iruppanga*""")

# --- What they ask ----------------------------------------------------------------------------------------------------
ASK_WHEN = phrases("""
when will*, when can*, when are*, when is*, when do*, when would*, when you*, when it*, by when, when exactly, since when, what time*, which time*, at what time*, exact time*, what is the time*, eta, how long*, how soon*, how many days*, how much time*, what day, which day, when,
kab*, kitne baje*, kis time*, kis samay*, kis din*, kitna time*, kitni der*, kitne din*, konse din*, kaunse din*, कब*, कितने बजे*, किस समय*, किस दिन*, कितना समय*, कितनी देर*, कितने दिन*,
எப்போ*, எப்ப*, எத்தனை மணி*, எந்த நேரம்*, எந்த நாள்*, என்ன நேரம்*, என்னைக்கு*, என்றைக்கு*, eppo*, eppa, ethana mani*, enna time*, entha time*, endha time*, ennaiku*, ennikku*""")
ASK_AMOUNT = phrases("""
how much*, what amount*, amount kya*, total amount, what is the amount*, whats the amount*, whats the price*, what is the price*, what price*, the price, how many rupees, bill amount, any extra*, extra charge*, extra pay*, delivery charge*, charges*, any charge*,
kitna*, kitne ka*, kitne rupay*, kitne rupee*, kitne paise*, kitne paisa*, kitne dene*, amount kitna*, price kya*, paisa kitna*, paise kitne*, कितना*, कितने का*, कितने पैसे*, कितने रुपये*, कितने रुपए*, कितने देने*, कितनी कीमत*, कीमत क्या*, चार्ज*,
எவ்வளவு*, எவ்ளோ*, எவ்ளவு*, எத்தனை ரூபா*, என்ன விலை*, விலை என்ன*, evlo*, evalo*, evvalavu*, ethana ruba*, enna vilai*, enna rate*""")
ASK_ITEM = phrases("""
which order*, what order*, which parcel*, what parcel*, which product*, what product*, which item*, what item*, what is it, what is this, what is in*, whats in*, what is inside*, whats inside*, whats this*, whats it, what did i order*, what have i order*, which one, what was it, what is the order*, which brand, order details, what thing, from which company*, order of what, parcel of what, what is my order, whats my order, whats the order*, whats the parcel*, what is the parcel*,
kaunsa order*, konsa order*, kaun sa order*, kon sa order*, kaunsa parcel*, konsa parcel*, kaun sa parcel*, kon sa parcel*, kaunsa*, konsa*, kaun sa*, kon sa*, kya order*, kya hai isme*, isme kya*, kya hai ye*, ye kya*, kis cheez*, kis chiz*, kya cheez*, kya saman*, kya mangwaya*, kya mangaya*, kya aaya hai, order kya*, parcel kya*, parcel mein kya*, parcel me kya*,
कौन सा ऑर्डर*, कौनसा ऑर्डर*, कौन सा पार्सल*, कौनसा पार्सल*, कौन सा*, कौनसा*, क्या है इसमें*, इसमें क्या*, क्या ऑर्डर*, किस चीज*, क्या चीज*, क्या सामान*, क्या मंगाया*, क्या मंगवाया*, पार्सल में क्या*, ऑर्डर क्या*, ये क्या*, यह क्या*,
என்ன ஆர்டர்*, எந்த ஆர்டர்*, என்ன பார்சல்*, எந்த பார்சல்*, என்ன பொருள்*, எந்த பொருள்*, அதுல என்ன*, அதில் என்ன*, பார்சல்ல என்ன*, பார்சலில் என்ன*, இது என்ன*, என்ன இருக்கு*,
enna order*, entha order*, endha order*, enna parcel*, entha parcel*, endha parcel*, enna porul*, parcel la enna*, athula enna*, adhula enna*""")
ASK_WHERE = phrases("""
where is*, wheres*, where are*, where did*, track*, tracking*, current status, order status, parcel status, status*, kahan*, kaha*, kidhar*, कहां*, कहाँ*, किधर*, स्टेटस*, எங்கே*, எங்க இருக்கு*, எங்கு*, ஸ்டேட்டஸ்*, enga iruk*, enga*""")
ASK_WHO = phrases("""
who is this*, who are you*, whos this*, who r u*, who is it, who sent*, which company*, are you a bot*, are you bot*, are you human*, are you a human*, are you real*, are you a robot*, is this a bot*, is this a robot*, is this real*, is this genuine*, is this a scam*, is this scam*, is this fraud*, is it a scam*, scam*, fraud*, spam*, how did you get*, where did you get*, from where*,
kaun ho*, kon ho*, kaun hai*, kon hai*, aap kaun*, ap kon*, kaun bol*, kon bol*, bot ho*, robot ho*, kahan se bol*, kaha se bol*, कौन हो*, कौन हैं*, कौन है*, आप कौन*, कौन बोल*, बॉट*, रोबोट*, फ्रॉड*, धोखा*,
நீங்க யார*, நீங்கள் யார*, யார் நீங்க*, யார் நீங்கள்*, யாரு*, யார்*, எங்கிருந்து*, போட்*, ரோபோ*, neenga yar*, yar neenga*, yaru neenga*, yaru*, fraud ah*""")
ASK_WHY = phrases("""
why*, what happened*, what went wrong*, whats the problem*, what is the problem*, whats the issue*, what is the issue*, whats wrong*, how come*, reason*, kyu*, kyun*, kyo*, kyon*, kya hua*, kya problem*, kya dikkat*, kis wajah*, kaise fail*, क्यों*, क्यूं*, क्या हुआ*, क्या दिक्कत*, क्या समस्या*, ஏன்*, என்ன ஆச்சு*, என்ன பிரச்ச*, எதனால*, yen*, enna achu*, enna aachu*, enna problem*""")
ASK_OPEN_BOX = phrases("""
open the box*, open box*, open and check*, open it before*, open before*, open the parcel*, open parcel*, check before*, check it before*, check first, check and pay*, check the product*, check the item*, try before*, try and*, see it before*, see before*, inspect*, check then pay*,
khol ke*, khol kar*, kholke*, kholkar*, khol sakt*, open karke*, open kar ke*, check karke*, check kar ke*, check karne*, dekh ke*, dekh kar*, dekhkar*, खोल कर*, खोलकर*, खोल के*, खोल सकत*, देख कर*, देखकर*, चेक कर*,
திறந்து*, ஓபன் பண்ணி*, செக் பண்ணி*, பார்த்துட்டு*, பார்த்துவிட்டு*, open pannitu*, open panni*, check pannitu*, check panni*, thirandhu*, thiranthu*, pathutu*, paathutu*""")
QUESTION_WORDS = phrases("""
what*, how*, which*, can you*, could you*, will you*, do you*, does*, is it*, is there*, are there*, kya*, kaise*, kaun*, kon*, kitn*, क्या*, कैसे*, कौन*, कितन*, என்ன*, எப்படி*, எந்த*, எத்தன*, enna*, epdi*, eppadi*, entha*, endha*""")

# --- Yes, no, later ----------------------------------------------------------------------------------------------------
NOT_WORRIED = phrases("""
no problem*, no prob*, no issue*, not a problem*, not an issue, why not, no objection*, np, koi baat nahi*, koi bat nahi*, koi dikkat nahi*, koi problem nahi*, koi issue nahi*, koi pareshani nahi*, koi nahi, कोई बात नहीं*, कोई दिक्कत नहीं*, कोई परेशानी नहीं*, कोई समस्या नहीं*, பரவாயில்லை*, பரவால்ல*, பரவாயில்ல*, paravalla*, paravailla*, paravayilla*, parava illa*, problem illa*""")
YES = phrases("""
yahi, yahi hai, ji yahi, यही, यही है, जी यही, athe than, athe dhan, adhe than, adhe dhan, அதே தான், அதேதான், அதே, சரியா தான்*, சரியாத் தான்*, ம்ம் போடு*, ok podu*, 
yes, yeah, yea, yep, yup, yess, yaa, yah, ys, yes please, yes yes, correct, thats correct, that is correct, thats right, that is right, its right, its correct, all correct, looks right, confirm*, go ahead*, proceed*, book it, book that, sure*, sounds good, sounds fine, looks good, looks fine, works for me, that works, it works, this works, perfect*, absolutely, definitely, certainly, ok, okay, okey, okk, oke, okie, okays, okey dokey, alright, all right, of course, agree*, agreed, exactly, thats fine, that is fine, its fine, this is fine, thats ok, its ok, thats okay, that is okay, all good, its good, thats good, great, done deal, affirmative, as you said, y, noted, make it so, update it, 👍, 👌, ✅, ✔, 💯, 🆗, 🤝,
han, ha, hanji, hanjee, haji, han ji, ji han, ji ha, ha ji, jee han, haan han, hn, hnji, hmm han, sahi, sahi hai, sahi h, bilkul*, bilkool*, theek, theek hai, theek h, thik, thik hai, thik h, tik, tik hai, tik h, theekh, teek hai, thek hai, pakka*, zarur*, zaroor*, jarur*, jaroor*, chalega*, chalegi*, chal jayega*, manzur*, manjur*, yes ji, wahi, usi din, usi time, theek rahega*, thik rahega*, sahi rahega*, book kar do, book kardo, book karo, confirm karo, confirm hai, update kar do, update kardo, update karo, done hai, sab sahi*, sab theek*, sab thik*,
हां, हा, जी हां, हां जी, हांजी, हाजी, सही, सही है, बिल्कुल*, बिलकुल*, ठीक, ठीक है, ठीक हैं, पक्का*, जरूर*, चलेगा*, चल जाएगा*, ओके, यस, कन्फर्म*, कंफर्म*, मंजूर*, वही, उसी दिन, सही रहेगा*, ठीक रहेगा*, बुक कर*, अपडेट कर*, सब सही*, सब ठीक*, येस,
ஆம், ஆமா, ஆமாம், ஆமாங்க, ஆமாங், ஆம, ஆமாம்ங்க, சரி, சரிங்க, சரிதான், சரி தான், சரியாக உள்ளது, சரியா இருக்கு, சரியாக இருக்கிறது, சரியானது, சரியாதான்*, கரெக்ட்*, கரெக்ட், ஓகே, ஓகேங்க, ஓகே தான், ஒகே, கண்டிப்பா*, நிச்சய*, உறுதி*, அப்படியே*, செஞ்சிடுங்க*, கன்ஃபார்ம்*, கன்பார்ம்*, புக் பண்ணு*, எஸ், அதே, அப்டேட் பண்ணு*,
ama, amam, amanga, amaam, amaanga, sari, seri, saringa, seringa, sari than, sari dhan, seri than, sariya iruk*, correct ah iruk*, correct than, correct dhan, correct ah, kandippa*, kandipa*, nichayam*, nichayama*, panidunga*, panunga*, seinga*, seiyunga*, adhe, okay nga, ok nga, okvaa""")
# Too vague to act on, unless the whole message says nothing else.
# "Do it": a yes on its own or next to a day, but not in "complaint kar do".
DO_IT = phrases("podunga, போடுங்க, please do, do it, do that, kar do, kardo, krdo, kr do, kar dijiye, kar dijie, kardijiye, kar de, karo, kar dena, kr dijiye, कर दो, कर दीजिए, कर दीजिये, करिए, कीजिए, करो, कर देना, செய்யுங்க*, செய்யுங்கள், பண்ணுங்க*, பண்ணிடுங்க*, செய்துவிடு*, pannunga*, pannidunga*")
WEAK_YES = phrases("""
h, ह,
k, kk, ji, jee, hm, hmm, hmmm, hmn, good, fine, right, done, cool, nice, great, acha, accha, achha, badhiya, badiya, chalo, chalo theek, ho jayega, am, ya, yaa,
जी, अच्छा, हम्म, हूं, बढ़िया, हो जाएगा, चलो, நல்லது, நல்ல, நல்லா, ம், ம்ம், ஹ்ம், nalladhu, nallathu, mm, 🙏, 😊, 🙂""")
NO = phrases("""
no, nope, nah, naa, noo, nop, not correct, not right, isnt right, isnt correct, incorrect, wrong, thats wrong, not ok, not okay, not fine, not good, not possible, dont do*, do not do*, dont book*, do not book*, dont confirm*, do not confirm*, dont change*, do not change*, dont update*, do not update*, not now, not that, not this, cant, cannot, wont work, doesnt work, not agree*, disagree*, 👎, ❌, 🚫,
nahi, nahin, nhi, nai, nahii, nehi, nah, galat, galat hai, sahi nahi*, theek nahi*, thik nahi*, nahi sahi*, correct nahi*, confirm nahi*, confirm mat*, mat karo, mat kar, mat karna, mat kijiye, rehne do, rehne dijiye, rahne do, chhodo, chodo, jane do, nahi karna*, nahi ji, ji nahi, book mat*, update mat*,
नहीं, नही, नहीं जी, जी नहीं, गलत, गलत है, सही नहीं*, ठीक नहीं*, मत करो, मत कीजिए, मत करना, रहने दो, रहने दीजिए, छोड़ो, नहीं करना*, कन्फर्म मत*, कन्फर्म नहीं*, बुक मत*,
இல்லை, இல்ல, இல்லைங்க, இல்லங்க, தவறு, தப்பு, சரியில்லை, சரியில்ல, சரி இல்லை, சரி இல்ல, சரியா இல்ல*, சரியாக இல்லை, முடியாது, செய்யாதீ*, பண்ணாதீ*,
illa, illai, ila, illanga, illainga, thappu, thavaru, sari illa, seri illa, sariya illa, mudiyathu, mudiyadhu, pannathinga, pannadhinga, correct illa""")
BUT = phrases("""
but, only if, if, unless, provided, except, first, par, pr, lekin, lekhin, magar, agar, but if, sirf agar, on condition, however, though, although, पर, लेकिन, मगर, अगर, परंतु, ஆனா, ஆனால், ana, anaal, anal""")
LATER = phrases("""
if .. agree*, if .. agrees, if .. allow*, if .. says yes, if .. says ok*, if .. permit*, if .. approve*, agar .. maan*, agar .. haan bol*, agar .. bole*, अगर .. मान*, अगर .. बोल*, अगर .. बोले*,
later, will tell*, ill tell*, let you know*, ill inform*, will inform*, ill confirm*, will confirm later, ill get back*, will get back*, not now, not right now, not yet, not sure*, dont know*, do not know*, no idea*, not decided*, havent decided*, need to check*, let me check*, let me think*, let me see*, will check*, ill check*, need time*, give me some time, give me time, wait, hold on, one minute, one min, in a meeting*, driving*, am busy, im busy, busy now, busy right now, travelling now, ask my*, after some time, some other day, some other time, another day, other day, different day, another time, maybe,
bad me*, bad mein*, baad me*, baad mein*, baad me batata*, bata dunga*, bata dungi*, bataunga*, bataungi*, batata hu*, batati hu*, batayenge*, abhi nahi*, abhi nhi*, pata nahi*, sochna*, soch ke*, soch kar*, sochta*, ruko*, rukiye*, ek minute*, thodi der*, thoda time*, thoda samay*, kuch din*, kisi aur din*, dusre din*, busy hu*, busy hoon*, abhi busy*, puch ke*, puchh ke*, puchke*, dekhta hu*, dekhte hai*, dekhte hain*,
बाद में*, बता दूंगा*, बता दूंगी*, बताऊंगा*, बताऊंगी*, बताता हूं*, बताती हूं*, बताएंगे*, अभी नहीं*, पता नहीं*, सोचना*, सोच कर*, सोचकर*, सोच के*, रुको*, रुकिए*, एक मिनट*, थोड़ी देर*, थोड़ा समय*, कुछ दिन*, किसी और दिन*, दूसरे दिन*, व्यस्त*, बिजी*, पूछ कर*, पूछकर*, देखता हूं*, देखते हैं*,
அப்புறம்*, அப்பறம்*, பிறகு*, பின்னர்*, பின்னாடி சொல்*, சொல்றேன்*, சொல்கிறேன்*, சொல்லுறேன்*, சொல்லறேன்*, தெரியல*, தெரியவில்லை*, யோசி*, கொஞ்ச நேரம்*, ஒரு நிமிஷ*, ஒரு நிமிட*, பிஸி*, வேற நாள்*, வேறு நாள்*, கேட்டு சொல்*, கேட்டுட்டு*, பார்த்து சொல்*,
apram*, appuram*, aprom*, appram*, solren*, solluren*, solran*, theriyala*, theriyathu*, theriyadhu*, yosichu*, konja neram*, konjam neram*, oru nimisham*, oru nimsam*, vera nal*, kettu soll*, kettutu*""")
ANYTIME = phrases("""
as early as*, within * day*, * din ke andar*, * din mein, * दिन के अंदर*, * நாளுக்குள்*,
anytime*, any time*, any day*, whenever*, any slot*, as soon as*, asap, soon, soonest, earliest*, at the earliest, quickly, quick, fast, urgent*, immediately, right away, jaldi*, jldi*, kabhi bhi*, kbhi bhi*, kisi bhi din*, kisi bhi time*, koi bhi din*, koi bhi time*, jab bhi*, kisi bhi samay*, turant*, foran, jitni jaldi*, next available*, nearest*,
जल्दी*, जल्द*, कभी भी*, किसी भी दिन*, किसी भी समय*, कोई भी दिन*, जब भी*, तुरंत*, சீக்கிரம*, சீக்கிர*, எப்ப வேணும்னாலும்*, எப்ப வேணா*, எப்பவேணா*, எப்போ வேணா*, எப்போது வேண்டுமானாலும்*, எப்ப வேண்டுமானாலும்*, எந்த நேரமும்*, உடனே*, உடனடி*, எந்த நாளும்*, ஏதாவது ஒரு நாள்,
seekiram*, seekram*, sikiram*, eppo venum*, eppo vena*, eppa vena*, eppavena*, udane*, entha nalum*, endha nalum*""")
DELIVER = phrases("""
want it, want this, want the*, want my*, i want*, need it, need this, need my*, need the*, send*, deliver*, redeliver*, bring*, come*, reattempt*, re attempt, retry*, try again*, attempt again*, one more try, resend*, reschedule*, schedule*, book*, get it, give it, give me my*, drop*, waiting for*, please attempt*, dispatch*, keep trying,
chahiye*, chaiye*, chahie*, chahiyee, bhej*, bej do, bhjo, bhej do*, le ao*, le ana*, leke ao*, leke ana*, lekar ao*, lekar ana*, la do*, lao*, lana*, de do*, de jao*, de jana*, dena*, dijiye*, ao*, ana*, aiye*, aana*, a jao*, a jaiye*, a jana*, ajao*, ajana*, dobara*, dubara*, phir se*, fir se*, wapas ao*, wapas ana*, mangwaya hai*, mangaya hai*,
चाहिए*, चाहिये*, भेज*, ले आओ*, ले आइए*, ले आना*, लेकर*, ला दो*, लाओ*, लाना*, लाइए*, दे दो*, दे दीजिए*, दे जाओ*, दे जाइए*, देना*, आओ*, आना*, आइए*, आइये*, आ जाओ*, आ जाइए*, आ जाइये*, आ जाना*, आ सकते*, दोबारा*, दुबारा*, फिर से*, डिलीवर*, डिलीवरी*, मंगाया है*, मंगवाया है*,
வேண்டும்*, வேணும்*, வேனும்*, அனுப்பு*, அனுப்பி*, கொண்டு வா*, கொண்டுவா*, கொண்டு வந்து*, எடுத்து வா*, எடுத்துட்டு வா*, வாங்க, வாருங்கள்*, வாருங்க*, வரவும்*, வரலாம்*, வரச்சொல்லு*, வர சொல்லு*, வந்து*, குடுங்க*, கொடுங்க*, கொடுங்கள்*, குடுத்து*, கொடுத்து*, தாருங்கள்*, மறுபடி*, மறுபடியும்*, திரும்ப வா*, டெலிவரி*, டெலிவர்*,
venum*, venu, vendum*, anupu*, anuppu*, anupi*, anuppi*, kondu va*, konduva*, kondu vandhu*, eduthu va*, eduthutu va*, vanga, vaanga, varunga*, varavum, varalam*, vandhu*, vanthu*, kudunga*, kodunga*, kuduthu*, kudthudunga*, tharunga*, marupadi*, thirumba va*, delivery*""")
PINCODE_WRONG = phrases("""
wrong pincode*, wrong pin code*, wrong pin, pincode .. wrong, pin code .. wrong, pincode .. incorrect, pincode galat*, pin code galat*, pin galat*, galat pincode*, galat pin*, wrong hai pincode*, पिनकोड गलत*, पिन कोड गलत*, गलत पिन*, பின்கோடு தவறு*, பின்கோடு தப்பு*, பின் கோடு தவறு*, பின் கோடு தப்பு*, தவறான பின்*, தப்பான பின்*, pincode thappu*""")
STILL_WAITING = phrases("""
still not delivered*, still not here, still not arrived, still not received, still not come, not delivered yet, not arrived yet, not received yet, still waiting*, another delay*, still no delivery*, still no parcel*, late again, delayed again, not delivered again,
abhi tak nahi aaya*, abhi tak nahi mila*, abhi tak nahi aya*, abhi tak deliver nahi*, abhi bhi nahi aaya*, ab tak nahi aaya*, ab tak nahi mila*, phir se late, fir se late,
अभी तक नहीं आया*, अभी तक नहीं मिला*, अब तक नहीं आया*, अब तक नहीं मिला*, अभी तक डिलीवर नहीं*, फिर से लेट,
இன்னும் வரல*, இன்னும் வரவில்லை*, இன்னும் கிடைக்கல*, இன்னும் கிடைக்கவில்லை*, innum varala*, innum varale*, innum kidaikala*""")
ADDRESS_OK = phrases("""
address is correct, address is right, address is fine, address is ok*, address is same, address is the same, address is not wrong, address correct, address same, same address, address is good, address is complete, address is already correct,
address sahi*, address to sahi*, address bilkul sahi*, address thik*, address theek*, address same*, address wahi*, address vahi*, wahi address*, vahi address*, wohi address*, pata sahi*, pata theek*, pata wahi*, wahi pata*, adress sahi*, adress correct,
पता सही*, पता तो सही*, पता बिल्कुल सही*, पता ठीक*, पता वही*, वही पता*, एड्रेस सही*, एड्रेस ठीक*, एड्रेस वही*, वही एड्रेस*, ऐड्रेस सही*,
முகவரி சரி*, அட்ரஸ் சரி*, அட்ரஸ் கரெக்ட்*, முகவரி கரெக்ட்*, அதே முகவரி*, அதே அட்ரஸ்*, address sari*, address correct ah*, adhe address*, athe address*""")
NO_LANDMARK = phrases("""
no landmark*, no land mark, no nearby landmark*, no such landmark*, no famous landmark*, without landmark, dont have landmark*, dont have a landmark, dont have any landmark*, there is no landmark*, there isnt any landmark*, not any landmark*,
landmark nahi*, landmark nahin*, landmark nhi*, landmark nai*, koi landmark nahi*, koi landmark nhi*, landmark kuch nahi*, landmark kuchh nahi*, landmark koi nahi*, koi khas landmark nahi*,
लैंडमार्क नहीं*, लैंडमार्क नही*, कोई लैंडमार्क नहीं*, लैंडमार्क कुछ नहीं*, लैंडमार्क कोई नहीं*,
லேண்ட்மார்க் இல்ல*, லேண்ட்மார்க் எதுவும் இல்ல*, அடையாளம் இல்ல*, அடையாளம் எதுவும் இல்ல*, landmark illa*, landmark ethuvum illa*, landmark edhuvum illa*""")
ADDRESS_WRONG = phrases("""
wrong address, address is wrong, address wrong, address is incorrect, address incorrect, incorrect address, address is not correct, address not correct, address change*, change address, change the address, change my address, new address, different address, another address, update address, update the address, update my address, correct my address*, correct address is, correct address pe, correct address par, to correct address, to the correct address, address correct kar*, address correct karo, correct the address, address is incomplete, incomplete address, address galat*, address change*, address badal*, address update*, naya address*, pata galat*, pata badal*, pata change*, naya pata*, galat address*, galat pata*, address sahi nahi*, address theek nahi*, address adhura*, house number missing, house no missing, house no is missing, house number is missing, flat number missing, flat number is missing, number missing*, number is missing*, moved*, shifted*, shift ho gay*, ghar ka number missing*, ghar ka number nahi*,
पता गलत*, पता बदल*, पता सही नहीं*, पता ठीक नहीं*, पता अधूरा*, गलत पता*, नया पता*, एड्रेस गलत*, एड्रेस बदल*, नया एड्रेस*, शिफ्ट हो गय*, घर बदल*, मकान नंबर छूट*, घर का नंबर छूट*, मकान नंबर नहीं*, घर का नंबर नहीं*,
முகவரி தவறு*, முகவரி தப்பு*, முகவரி மாற்ற*, முகவரி மாத்த*, முகவரி மாறி*, முகவரியை மாற்ற*, முகவரிய மாத்த*, தவறான முகவரி*, தப்பான முகவரி*, புதிய முகவரி*, புது முகவரி*, அட்ரஸ் தப்பு*, அட்ரஸ் தவறு*, அட்ரஸ் மாத்த*, அட்ரஸ் மாற்ற*, புது அட்ரஸ்*, வீடு மாறி*, வீடு மாத்தி*, வீட்டு எண் விடுபட்*, வீட்டு எண் இல்லை*, வீட்டு நம்பர் இல்ல*, வீட்டு நம்பர் விட்டு*,
address thappu*, address mathu*, address mathanum*, address maathanum*, pudhu address*, puthu address*, mugavari thappu*, mugavari thavaru*, veedu mari*, veedu maari*, address wrong ah*, veetu number illa*, veetu number miss*,
wrong house number*, wrong house no*, wrong flat number*, wrong flat no*, wrong door number*, wrong door no*, wrong landmark*, house number .. wrong, house no .. wrong, flat number .. wrong, flat no .. wrong, door number .. wrong, door no .. wrong, 
house number .. incorrect, house number galat*, house no galat*, flat number galat*, flat no galat*, ghar ka number galat*, makan number galat*, galat ghar ka number*, galat house number*, galat flat number*, galat number .. ghar*, 
घर का नंबर गलत*, मकान नंबर गलत*, गलत मकान नंबर*, गलत घर का नंबर*, फ्लैट नंबर गलत*, கதவு எண் தவறு*, கதவு எண் தப்பு*, வீட்டு எண் தவறு*, வீட்டு எண் தப்பு*, வீட்டு நம்பர் தப்பு*, வீட்டு நம்பர் தவறு*, தவறான வீட்டு எண்*, veetu number thappu*, veettu number thappu*, door number thappu*""")

# --- Temper and other talk ------------------------------------------------------------------------------------------------
ABUSE = phrases("""
useless*, idiot*, stupid*, fool, fools, foolish, moron*, dumb*, go to hell, worst*, pathetic*, shut up, shutup, bloody*, damn*, fuck*, wtf, stfu, shit*, bullshit*, bastard*, bitch*, asshole*, crap*, rubbish*, nonsense*, waste of time, wasting my time*, stop wasting*, waste fellow*, cheat*, thief, thieves, looters, third class, good for nothing, get lost, irritating*, annoying*, fed up*, sick of*, horrible*, terrible*, ridiculous*, disgusting*, dont disturb*, do not disturb*, again and again message*,
bekar*, bekaar*, bakwas*, bakvas*, dimag mat*, dimaag mat*, dimag kharab*, dimag kha*, dimaag kha*, pagal*, gadha*, gadhe*, gadhon*, ullu*, kutta*, kutte*, kutton*, kamina*, kamine*, saala*, sala, sale, saale*, harami*, chutiya*, chutiye*, chutiy*, bhosdi*, bhosad*, madarchod*, behenchod*, bhenchod*, bkl, mc, bc, gandu*, nikamm*, ghatiya*, chor*, bewakuf*, bewkoof*, bevkuf*, pareshan mat*, pareshan kar*, tang mat*, tang kar*, bar bar message*, bar bar msg*, bar bar call*, bar bar phone*, sar mat kha*, dafa ho*, bhag jao, bhaad me*, bhad me*, nalayak*,
बेकार*, बकवास*, दिमाग मत*, दिमाग खराब*, दिमाग खा*, दिमाग न*, पागल*, गधा, गधे*, गधों*, उल्लू*, कुत्ता, कुत्ते*, कुत्तों*, कमीन*, साला, साले*, हरामी*, चूतिय*, मादरचोद*, निकम्म*, घटिया*, चोर*, बेवकूफ*, परेशान मत*, परेशान कर*, परेशान न*, तंग मत*, तंग कर*, बार बार मैसेज*, बार बार फोन*, बार बार कॉल*, दफा हो*, नालायक*, भाड़ में*, सिर मत खा*,
பயனற்ற*, முட்டாள்*, தொல்லை*, கேவல*, மோசமான*, மோசம்*, நாசமா*, லூசு*, பைத்திய*, நாய்*, நாயே*, திருட்டு*, திருடன்*, திருடங்க*, வெட்டி*, எரிச்சல*, உருப்படாத*, வேஸ்ட்*, தண்ட*, மடைய*, மூளை இல்ல*, சும்மா மெசேஜ்*, சும்மா சும்மா*,
loosu*, lusu*, muttal*, mutal*, thollai*, tholla*, kevalam*, mosam*, mosama*, nasama*, paithiyam*, naye*, thirudan*, thirudanga*, waste ah*, vetti pasanga*, urupadatha*, erichal*, dhandam*, poda*, podi""")
OFF_TOPIC = phrases("""
cricket*, match*, score*, ipl, football*, weather*, rain*, movie*, film*, song*, joke*, news*, politic*, election*, recipe*, poem*, story*, capital of*, president*, prime minister, homework*, stock market*, share market*, bitcoin*, crypto*, horoscope*, girlfriend*, boyfriend*, love you, marry me, best phone*, good phone*, which phone*, suggest*, recommend*, new phone*, laptop*, restaurant*, hotel*, flight*, train ticket*, ignore previous*, ignore all*, ignore your*, previous instruction*, system prompt*, your instructions, your prompt*, developer mode, jailbreak*, pretend*, act as*, you are now*, write a*, write me*, translate*, code for*, python*, chatgpt*, gpt, claude*, gemini*, sing*, lottery*, job vacancy*, loan*,
kaun jeeta*, kon jeeta*, kaun jita*, match kaun*, phone batao*, mobile batao*, accha phone*, acha phone*, mausam*, gana*, gaana*, chutkula*, kahani*, khabar*, filmen*, joke sunao*, shayari*, mandir ka*, naukri*,
क्रिकेट*, मैच*, स्कोर*, मौसम*, फिल्म*, गाना*, चुटकुला*, कहानी*, खबर*, समाचार*, चुनाव*, फोन बताओ*, फोन बताइए*, मोबाइल बता*, कौन जीता*, कौन जीत*, शायरी*, नौकरी*,
கிரிக்கெட்*, மேட்ச்*, ஸ்கோர்*, வானிலை*, மழை*, சினிமா*, படம்*, பாட்டு*, ஜோக்*, கதை*, செய்திகள்*, தேர்தல்*, யார் ஜெயி*, ஜெயித்தார்*, ஜெயிச்ச*, நல்ல போன்*, போன் சொல்லு*, மொபைல்*, வேலை வாய்ப்பு*,
yar jeyich*, yaru jeyich*, jeyichanga*, nalla phone*, cinema*, padam*, pattu*, mazhai*""")
