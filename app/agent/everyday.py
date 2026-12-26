"""Everyday questions about a delivery, in English, Hinglish, Hindi, Tamil, and Tamil in English letters.

Only data, like words.py. They are taken out of the message before the rest of the rules read it, because their words mean
something else there: "what if I am not home" is no request for another day, "will you send a reminder" does not ask for the parcel,
and "the rider said I refused" is no return. Each name is a question in texts.py ("answer_<name>"), or a hint that the courier's note is wrong (FALSE_REFUSAL).
"""
from app.agent.text import phrases

_WHAT_IF = "(?:what|wat|wht) (?:(?:will|would|wil) )?(?:(?:happens|happen|hapens|about) )?(?:if|when)"
_THIRD = "(?:rider|driver|courier|he|she|they|you|u|app|message|sms|msg|status|it|system|boy|guy|agent|order|parcel|delivery)"

# The courier wrote "refused" and the customer says that is not true
FALSE_REFUSAL = phrases(rf"""
/{_THIRD} (?:[^ |]+ )?(?:said|says|saying|told|wrote|marked|reported|claims|claimed|shows|showing|mentioned|written)(?: (?:that|me|it|as|you|them|like))* (?:(?:i|we|customer) )?(?:(?:had|have|has|was|am) )?(?:refused|rejected|cancelled|canceled|denied|declined|returned|unavailable|not available|not home|not at home|not there|unreachable|not reachable)(?: (?:it|the parcel|the delivery|delivery|the order|my order))?(?: [|])? (?:(?:but|and) )?(?:(?:i|we|its|thats|that is|it is|this is) )?(?:did not|didnt|never|not|have not|havent|wasnt|was|a lie|lie|false|wrong|untrue)(?: (?:did|refused|refuse|cancel|cancelled|true|that|so|do it|reject|home|there|available|at home))*/,
/(?:i|we) (?:never|did not|didnt|have not|havent|had not) (?:(?:even|ever) )?(?:refuse|refused|reject|rejected|deny|denied|decline|declined)(?: (?:it|the parcel|the delivery|delivery|the order|my order|anything|this|to take it))?/,
/(?:rider|driver|delivery wale|courier wale|usne|unhone|boy) (?:ne )?(?:bola|kaha|likha|bataya|likh diya|bol diya)(?: ki)?(?: (?:maine|mene|main|customer|ne|parcel|delivery))* (?:mana|refuse|cancel|reject|inkar)(?: (?:kar|kr))? (?:kiya|kia|diya|dia)(?: (?:hai|tha|h))?(?: [|])? (?:par|pr|lekin|magar|but|jabki) (?:(?:maine|mene|main|aisa|to) )*(?:nahi|nahin|nhi|kab)(?: (?:kiya|kia|hua|bola|kaha|hai))*/,
/(?:maine|mene|main|mai|hamne|humne) (?:(?:to|toh|kabhi|use|usko|isko|parcel|delivery|order) )*(?:mana|refuse|reject|inkar) (?:(?:hi|bhi|to) )?(?:nahi|nahin|nhi|kab) (?:kiya|kia)(?: (?:tha|hai|h))?/,
/(?:मैंने|हमने|मैने) (?:(?:तो|कभी|पार्सल|डिलीवरी|ऑर्डर|उसे) )*(?:मना|रिफ्यूज|इनकार|इंकार|रिजेक्ट) (?:(?:ही|भी|तो) )?(?:नहीं|कब) (?:किया|की)(?: (?:था|थी|है))?/,
/(?:naan|nan|nanga|naanga) (?:(?:parcel|delivery|order) )*(?:venam|vendam|venanu|vendamnu|refuse|reject|return|cancel) (?:(?:nu|ah|a) )?(?:sollala|sollave illa|sollavey illa|pannala|pannave illa|pannavey illa)/,
/(?:நான்|நாங்க|நாங்கள்) (?:(?:பார்சல்|டெலிவரி|ஆர்டர்) )*(?:வேண்டாம்னு|வேணாம்னு|ரெஃப்யூஸ்|ரிஜெக்ட்|ரிட்டர்ன்|கேன்சல்) (?:சொல்லல|சொல்லவே இல்ல|சொல்லவேயில்ல|பண்ணல|பண்ணவே இல்ல|பண்ணவேயில்ல)/
""")

# What happens if nobody is there to take it
NOT_HOME = phrases(rf"""
/{_WHAT_IF} (?:(?:i|im|we|the house|somebody|someone|there) )(?:[^ |]+ )?(?:(?:not|isnt|arent|never|cant|wont) (?:[^ |]+ )?(?:[^ |]+ )?(?:home|house|there|available|around|town|office|reachable|receive it|receive|collect it|take it|take the parcel|pick up)|miss it|miss the parcel|miss the delivery|miss|missed it|missed|out|away|locked|unavailable)(?: (?:tomorrow|today|that day|then|again))?/,
/{_WHAT_IF} (?:nobody|noone|no one|nobody is|no body) (?:[^ |]+ )?(?:[^ |]+ )?(?:home|house|there|available|around|receive it|takes it|take it|opens|answers|opens the door)(?: (?:tomorrow|today|that day|then))?/,
/(?:(?:agar|agr) )?(?:(?:main|mai|mein|me|hum|ham|koi) )?(?:(?:kal|us din|tab|usdin) )?(?:(?:ghar|home) )?(?:(?:pe|par|pr|me|mein) )?(?:(?:koi|main|mai|hum) )?(?:nahi|nahin|nhi|na) (?:mila|mile|milu|milun|hua|hue|hui|raha|rahe|rahi|hoga|rahega|honge|hu|hun|tha|available)(?: (?:hua|raha|rahe))? (?:to|toh)(?: (?:phir|fir))? kya(?: (?:hoga|hota|karoge|karenge|karega))?(?: hai)?/,
/(?:अगर )?(?:(?:मैं|हम|कोई) )?(?:घर (?:पर|पे|में) )?(?:(?:कोई|मैं) )?नहीं (?:मिला|मिले|मिली|हुआ|हुए|रहा|रहे|रही|होगा|रहेगा|हूं|हूँ|था) तो(?: फिर)? क्या(?: (?:होगा|करोगे|करेंगे|होता))?(?: है)?/,
/(?:(?:nan|naan|nanga|yarum|yaarum|veetla|vetla|veetula|veettula|vitla) )+(?:illana|illanna|illainna|illaina|illena|illati|illatti|illenna) (?:enna|yenna)(?: [^ |]+)?/,
/(?:(?:நான்|நாங்க|நாங்கள்|யாரும்|யாருமே|வீட்டுல|வீட்ல|வீட்டில்) )+(?:இல்லன்னா|இல்லனா|இல்லைன்னா|இல்லைனா|இல்லாட்டி|இல்லையென்றால்|இல்லாவிட்டால்) என்ன(?: [^ |]+)?/
""")

# What happens if they never answer
DO_NOTHING = phrases(rf"""
/{_WHAT_IF} (?:i|we) (?:(?:do|did) nothing|(?:dont|do not|didnt|did not|cant|never) (?:reply|answer|respond|do anything|choose a day|choose|pick a day|pick a date|decide|confirm|say anything|write back))/,
/(?:(?:agar|agr) )?(?:(?:main|mai|maine|mene|hum) )?(?:kuch|reply|jawab|message|answer|response) (?:(?:hi|bhi) )?(?:nahi|nahin|nhi|na) (?:kiya|kia|kru|karu|karun|diya|dia|du|kare|kiye) (?:to|toh)(?: (?:phir|fir))? kya(?: (?:hoga|hota|karoge|karenge))?(?: hai)?/,
/(?:अगर )?(?:(?:मैं|मैंने|हम) )?(?:कुछ|जवाब|रिप्लाई) (?:(?:ही|भी) )?नहीं (?:किया|दिया|करूं|करूँ|दूं|दूँ) तो(?: फिर)? क्या(?: (?:होगा|करोगे))?/,
/(?:(?:nan|naan) )?(?:onnum|reply|badhil|pathil) (?:pannala|pannalana|pannalanna|pannalaina|podalana|podalanna|sollalana|sollalanna) (?:enna|yenna)(?: [^ |]+)?/,
/(?:நான் )?(?:ஒன்னும்|ஒண்ணும்|எதுவும்|பதில்|ரிப்ளை) (?:பண்ணலன்னா|பண்ணலனா|சொல்லலன்னா|சொல்லலனா|செய்யலன்னா|செய்யாவிட்டால்|போடலன்னா|அனுப்பலன்னா) என்ன(?: [^ |]+)?/
""")

# May they fetch it themselves?
PICKUP = phrases("""
/(?:can|could|may|shall|should|possible to|how do|where do|how can|where can|want to|wanna|will|ill|let me) (?:(?:i|we|someone|my [^ |]+) )?(?:(?:come and|come to|come|just|directly|also) )?(?:collect|pick|pickup|get|take) (?:(?:it|the parcel|my parcel|the order|my order|this|that|up|myself|personally|directly) )*(?:from|at) (?:(?:your|ur|the|a|nearest|nearby|courier|delivery) )*(?:office|hub|branch|warehouse|centre|center|depot|godown|facility)/,
/(?:is )?(?:self )?(?:pickup|pick up) (?:possible|available|allowed|option|facility)(?: (?:there|available))?/, self pickup*, self pick up*, self collection*,
/(?:(?:main|mai|hum|aap|ap|aapke|apke|aapki|courier|delivery|ke|ki) )*(?:office|hub|branch|warehouse|godown|center|centre|daftar) se (?=[^|]*(?:khud|jau|jaun|lu|lun|sakt[aei]|lenge|karu|kar lu|aau)(?: |$))(?:(?:khud|main|mai|hum|parcel|aake|aakar|jake|jakar) )*(?:le|collect|pick|pickup|utha|lene)(?: (?:karu|kar|kr|up|jau|jaun|ja|lu|lun|sakta|sakte|sakti|hu|hun|hai|h|lenge|aau|aaun|kya|aa))*/,
/(?:(?:आपके|आपकी|कूरियर|मैं|खुद|ख़ुद) )*(?:ऑफिस|ऑफ़िस|हब|ब्रांच|दफ्तर|दफ़्तर|गोदाम|सेंटर) से (?:(?:खुद|ख़ुद|आकर|आके|जाकर|पार्सल|मैं) )*(?:ले|लेने|कलेक्ट|पिकअप)(?: (?:कर|जाऊं|जाऊँ|लूं|लूँ|आऊं|आऊँ|आ|जा|सकता|सकते|सकती|हूं|हूँ|हैं|है|क्या))+/,
/(?:(?:unga|ungal|naan|nan|naane|nane|nanga|courier) )*(?:office|offis|hub|branch|godown|warehouse|center|centre)(?:la|ku)?(?: (?:la|ku|irundhu|irunthu|vandhu|vanthu|naan|nan|naane|nane|nerla))* (?:vangikalama|vangikkalama|vangalama|eduthukalama|eduthukkalama|edukalama|collect pannalama|pickup pannalama|vangikiren|vangikaren|eduthukiren|eduthukaren|eduthukkiren)/,
/(?:(?:உங்க|உங்கள்|நான்|நானே|நேர்ல|கூரியர்) )*(?:ஆபீஸ்ல|ஆபிஸ்ல|ஆஃபிஸ்ல|ஆஃபீஸ்ல|ஆபீஸ்|அலுவலகத்தில்|ஹப்ல|பிராஞ்ச்ல|ஆபீஸுக்கு|ஆபீஸ்க்கு)(?: (?:இருந்து|வந்து|நானே|நான்|நேர்ல))* (?:வாங்கிக்கலாமா|வாங்கலாமா|எடுத்துக்கலாமா|எடுக்கலாமா|வாங்கிக்கறேன்|வாங்கிக்கிறேன்|எடுத்துக்கறேன்|எடுத்துக்கிறேன்)/
""")

NEW_PHONE = phrases(r"""
/(?:(?:please|pls|you|can|tell|ask|him|them|rider|to) )*(?:call|ring|phone|contact|reach|msg|message|whatsapp)(?: (?:me|us|him|her))? (?:on|at|to) (?:(?:this|my|the|another|other|new|number|no|num) )*\d{10}(?: (?:instead|only|please|pls|number))*/,
/(?:(?:is|ye|yeh|mere|mera|dusre|dusra|number|no) )*\d{10} (?:pe|par|pr|ko) (?:call|phone|fone|contact)[^ |]*(?: (?:karo|karna|kare|kar|lena|do|dena|kijiye|lijiye|karwa))*/, /(?:is|dusre|doosre|naye) (?:number|no|nambar) (?:pe|par|pr) (?:call|phone|fone|contact)[^ |]*(?: (?:karo|karna|kare|kar|lena|do|dena|kijiye|lijiye|\d{10}))*/,
/(?:(?:mera|meri|mere|my|the|this|ye|yeh|is) )*(?:dusra|doosra|naya|alternate|alternative|other|another|second|new|secondary|alt) (?:number|nambar|mobile number|phone number|mobile|phone|contact)(?: (?:is|hai|h|no))*(?: \d{10})(?: (?:hai|h|he))?/,
/(?:\d{10} )?(?:இந்த|வேற|வேறு|புது) (?:நம்பருக்கு|எண்ணுக்கு) (?:கூப்பிடு|கால்|போன்|ஃபோன்)[^ |]*(?: (?:பண்ணுங்க|பண்ணு|செய்யுங்கள்))?(?: \d{10})?/, /(?:indha|intha|vera|veru|pudhu|puthu) (?:number|namber) ?(?:ku|kku|uku|ukku)? (?:call|phone|koop)[^ |]*(?: pann?u[^ |]*)?(?: \d{10})?/,
/(?:can|could|how do|how can|want to|need to|please|pls|have to|will|possible to|to) (?:(?:i|you|we|u) )?(?:change|update|edit|correct|replace) (?:(?:the|my|this|our|registered|contact|delivery) )*(?:phone|mobile|contact|number)(?: (?:number|no))?/,
/(?:(?:mera|apna|phone|mobile|contact) )+(?:number|no|nambar) (?:change|badal|update|badalna|badalwana)(?: (?:karna|karni|kar|kr|karwana|karana|ho|sakta|sakte|sakti|hu|hun|hai|h|na|do|dijiye|dena|kya|he|gaya))*/,
/(?:(?:मेरा|अपना|फोन|फ़ोन|मोबाइल) )+(?:नंबर|नम्बर) (?:बदल|चेंज|अपडेट|बदलना|बदलवाना)(?: (?:करना|कर|सकता|सकते|सकती|हूं|हूँ|हैं|है|दो|दीजिए|क्या|गया|हो))*/,
/(?:(?:en|ennoda|phone|mobile|contact) )+(?:number|namber)(?:ah|a)?(?: ah)? (?:matha|mathanum|mathalama|mathunga|change|update)(?: (?:pannalama|pannanum|panna|mudiyuma|pannunga))*/,
/(?:(?:என்|என்னோட|போன்|ஃபோன்|மொபைல்) )+(?:நம்பர்|நம்பரை|நம்பர|எண்ணை|எண்) (?:மாத்த|மாத்தணும்|மாத்தலாமா|மாற்ற|மாற்றலாமா|சேஞ்ச்|மாத்துங்க)(?: (?:முடியுமா|வேண்டும்|பண்ணலாமா|பண்ணனும்|பண்ணணும்|பண்ணுங்க))?/
""")

SLOTS = phrases("""
/(?:कितने बजे|कब) (?:तक|से) [^|]*(?:स्लॉट|slot)(?: (?:में|का|है))*/, /(?:स्लॉट|slot|सुबह|दोपहर|शाम) (?:का |की |में )?(?:कितने बजे|कब) (?:तक|से)(?: [^ |]+)?(?: (?:होता|होती|रहता|आता|है))*/,
/(?:kitne baje|kab|kitne bje) (?:se|tak) [^|]*slot(?: (?:hai|h|hota|me|mein|ka))*/, /(?:morning|afternoon|evening|subah|dopahar|sham)(?: slot)? (?:ka |ki |me |mein )?(?:kitne baje|kab|kitne bje) (?:se|tak)(?: (?:hota|hoti|rehta|hai|h))*/,
/(?:morning|afternoon|evening)(?: slot)? (?:is )?(?:until|till|from|upto|up to) (?:what|when|which)(?: time)?/, /(?:until|till|upto|from) (?:what|which) time (?:is|does) (?:the )?(?:morning|afternoon|evening)[^|]*/,
/(?:kalaila|madhiyam|sayangalam|morning|evening|afternoon) slot (?:ethana|yethana) mani (?:varaikum|vara|la irundhu)/, /(?:காலை|மதியம்|மாலை|சாயங்காலம்) (?:ஸ்லாட் )?(?:எத்தனை மணி|எப்போ) (?:வரைக்கும்|வரை|வரைக்கு)/,
/(?:what|which|whats|wat) (?:(?:are|is|r|all|the|your|available|possible|delivery|time) )*(?:slots|slot|timeslots|timeslot|time options)(?: (?:are|is|available|there|free|open|possible|do you have|can i choose|you have|left))*/,
/(?:what|wat|which) time (?:is|does|do you mean by|means) (?:the |your )?(?:morning|afternoon|evening)(?: (?:slot|start|starts|mean|means|for you))*/,
/(?:what|when) (?:does|is|do) (?:the |your )?(?:morning|afternoon|evening)(?: slot)? (?:start|starts|begin|mean|end|ends)/,
/(?:morning|afternoon|evening)(?: (?:slot|time))? (?:means|is) (?:what|which|wat|when)(?: time)?/,
/(?:kaunsa|konsa|kaun sa|kon sa|kaunse|konse|kaun se|kon se|kya kya|kitne) (?:(?:time|delivery) )?(?:slots|slot)(?: (?:hai|hain|h|available|milega|milenge|khali|he))*/,
/(?:subah|dopahar|sham|morning|evening|afternoon)(?: (?:ka|ki|ke|slot|time))* (?:matlab|mtlb|yani|mane|means)(?: (?:kya|kitne|kab|baje|time|se))+/,
/(?:कौन सा|कौनसा|कौन से|कौनसे|क्या क्या) (?:टाइम )?स्लॉट(?: (?:है|हैं|मिलेगा|मिलेंगे|खाली))*/, /(?:सुबह|दोपहर|शाम)(?: (?:का|की|के|स्लॉट))* (?:मतलब|यानी)(?: (?:क्या|कितने|कब|बजे))+/,
/(?:enna|endha|yenna|entha|enna enna) (?:(?:time|delivery) )?(?:slots|slot)(?: (?:iruku|irukku|available|ellam))*/,
/(?:kalaila|madhiyam|sayangalam|morning|evening|afternoon)(?: slot)? (?:na|nna|nu sonna) (?:enna|ethana|eppo|yethana)(?: (?:mani|time|ku))*/,
/(?:என்ன|எந்த|என்னென்ன) (?:டைம் )?ஸ்லாட்(?: (?:இருக்கு|உள்ளது))?/, /(?:காலைன்னா|காலைனா|காலையில்னா|மதியம்னா|மதியம்ன்னா|மாலைன்னா|மாலைனா|சாயங்காலம்னா) (?:என்ன|எத்தனை|எப்போ)(?: (?:மணி|டைம்))?/
""")

# Is anything booked already?
RETURNED = phrases("""
/(?:is|was|has|did|have|are) (?:it|this|that|the parcel|my parcel|parcel|the order|my order|order|you|u) (?:been |already |all )*(?:returned|return|returning|cancelled|canceled|cancel|cancelling)(?: (?:it|the parcel|my parcel|the order|my order|already|now|or not|yet))*/,
/(?:did|have|has|are) (?:you|u|they) (?:already )?(?:send|sent|sending) (?:it|the parcel|my parcel|this|parcel) back(?: (?:already|now|or not|yet|to the seller))*/,
/(?:parcel |order )?(?:return|wapas|vapas|cancel|cancelled)(?: (?:ho|kar|bhej|kr))* (?:gaya|gya|gayi|diya|dia|chuka)(?: (?:hai|h))? (?:kya|ya nahi)/, /kya (?:parcel |order )?(?:return|wapas|vapas|cancel)(?: (?:ho|kar|bhej|kr))* (?:gaya|gya|gayi|diya|dia|chuka)(?: (?:hai|h))?/,
/(?:पार्सल |ऑर्डर )?(?:रिटर्न|वापस|कैंसिल)(?: (?:हो|कर|भेज))* (?:गया|गई|दिया|चुका)(?: है)? (?:क्या|या नहीं)/, /क्या (?:पार्सल |ऑर्डर )?(?:रिटर्न|वापस|कैंसिल)(?: (?:हो|कर|भेज))* (?:गया|गई|दिया|चुका)(?: है)?/,
/(?:return|cancel|thirupi|thiruppi) (?:[^ |]+ )?(?:panniteengala|panitingala|panniteengla|pannitingala|anupiteengala|anuppiteengala|anupitingala|ayiducha|aagiducha|ayducha|aayiducha)/,
/(?:ரிட்டர்ன்|கேன்சல்|திருப்பி|ரத்து) (?:[^ |]+ )?(?:பண்ணிட்டீங்களா|பண்ணிட்டிங்களா|அனுப்பிட்டீங்களா|அனுப்பிட்டிங்களா|ஆயிடுச்சா|ஆகிடுச்சா|ஆச்சா)/,
""")

FIXED = phrases("""/(?:(?:apo|apa|appo|அப்போ|அப்ப) )?(?:(?:delivery|visit|டெலிவரி|விசிட்) )?(?:edhuvum|ethuvum|edhum|ethum|onnum|onum|எதுவும்|ஒன்னும்|ஒண்ணும்) (?:(?:book|fix|புக்|பிக்ஸ்) )?(?:podala|podalai|podale|panala|pannala|panalai|panale|podalaye|போடல|போடலை|பண்ணல|பண்ணலை)(?: (?:dhane|thane|dhana|thana|la|illa|ila|தானே|தான|ல|இல்ல))+(?= (?:[|]|$))/, /(?:delivery|visit|डिलीवरी|डिलिवरी|विजिट) (?:(?:to|तो|abhi|अभी|koi|कोई) )*(?:(?:book|fix|laga|बुक|फिक्स|लगा) )?(?:to |तो )?(?:nahi|nhi|nahin|नहीं|नही) (?:ki|kari|kiya|lagai|lagayi|laga|dali|daali|rakhi|की|करी|किया|लगाई|लगायी|डाली|रखी)(?: (?:hai|h|है|abhi|अभी|aapne|आपने))*(?: (?:na|naa|kya|ना|न|क्या))(?= (?:[|]|$))/, /(?:is )?(?:anything|something|nothing)(?: (?:is|has been|was|got))? (?:booked|fixed|scheduled|confirmed)(?: (?:yet|now|already|right|no|na|till now))*(?= (?:[|]|$))/, /(?:kuch|kuchh|kuch bhi|कुछ|कुछ भी) (?:(?:abhi|अभी|to|तो) )*(?:book|fix|confirm|बुक|फिक्स|कन्फर्म) (?:(?:to|तो|abhi|अभी) )*(?:nahi|nhi|नहीं|नही) (?:hua|huwa|hui|kiya|हुआ|हुई|किया)(?: (?:hai|h|na|abhi|है|ना|न|अभी))*(?= (?:[|]|$))/, /(?:ethuvum|edhuvum|எதுவும்) (?:book|fix|புக்) (?:aagala|aagalaya|agala|agalaiya|pannala|ஆகல|ஆகலையே|பண்ணல|பண்ணலையே)(?: (?:la|ல|தானே|dhane|thane))*(?= (?:[|]|$))/,

/(?:did|have|has) (?:you|u|they) (?:already )?(?:book|booked|confirm|confirmed|schedule|scheduled|fix|fixed|arrange|arranged)(?: (?:it|the|my|a|this|delivery|visit|slot|already|yet|or not))*/,
/(?:book|confirm|fix|schedule|arrange) (?:panniteengala|panitingala|panniteengla|pannitingala|ayiducha|aagiducha|ayducha|aayiducha|achha|acha)/, /(?:புக்|கன்ஃபார்ம்|கன்பார்ம்|ஃபிக்ஸ்) (?:பண்ணிட்டீங்களா|பண்ணிட்டிங்களா|ஆயிடுச்சா|ஆகிடுச்சா|ஆச்சா)/,
/(?:book|booking|confirm|schedule)(?: (?:ho|kar|kr))* (?:gaya|gya|gayi|diya|dia)(?: (?:hai|h))? (?:kya|ya nahi)/, /kya (?:book|booking|confirm|schedule)(?: (?:ho|kar|kr))* (?:gaya|gya|gayi|diya|dia)(?: (?:hai|h))?/,
/(?:बुक|बुकिंग|कन्फर्म)(?: (?:हो|कर))* (?:गया|गई|दिया)(?: है)? (?:क्या|या नहीं)/, /क्या (?:बुक|बुकिंग|कन्फर्म)(?: (?:हो|कर))* (?:गया|गई|दिया)(?: है)?/,
/is (?:it|this|that) (?:already )?(?:booked|fixed|confirmed|final|finalised|scheduled|done)(?: (?:already|now|or not|yet|for me))*/,
/(?:is|are|has) (?:the |my |this )?(?:date|day|slot|time|delivery date|visit|delivery|booking|appointment)(?: been)?(?: already)? (?:fixed|final|finalised|finalized|confirmed|booked|set|scheduled)(?: (?:already|now|or not|yet))*/,
/(?:date|din|time|slot|delivery|booking|visit)(?: (?:ki|ka))? (?:fix|fixed|confirm|confirmed|final|pakka|book)(?: (?:ho gaya|ho gya|ho gayi|hua))? (?:hai |h )?kya/, /kya (?:date|din|time|slot|delivery|booking|visit) (?:fix|fixed|confirm|confirmed|final|pakka|book)(?: (?:ho gaya|ho gya|ho gayi|hua|hai|h))*/,
/(?:तारीख|तारीख़|डेट|दिन|टाइम|डिलीवरी) (?:फिक्स|फ़िक्स|पक्की|पक्का|कन्फर्म|तय)(?: (?:हो गई|हो गया|है))* क्या/, /क्या (?:तारीख|तारीख़|डेट|दिन|डिलीवरी) (?:फिक्स|फ़िक्स|पक्की|पक्का|कन्फर्म|तय)(?: (?:हो गई|हो गया|है))*/,
/(?:date|naal|time|delivery|slot) (?:fix|confirm|book|final) (?:ayiducha|agiducha|ayducha|achha|acha|aana|panniyacha|panitingala|panniteengala)/, /(?:தேதி|டேட்|நாள்|டெலிவரி) (?:ஃபிக்ஸ்|கன்ஃபார்ம்|உறுதி|முடிவு) (?:ஆயிடுச்சா|ஆகிடுச்சா|ஆச்சா|ஆகிவிட்டதா)/
""")

# May they change the day after it is booked?
CHANGE_LATER = phrases(f"""
/(?:can|could|may|will|shall|is it possible to) (?:(?:i|we|it|the date|the day|you) )?(?:(?:still|be) )*(?:change|changed|reschedule|rescheduled|move|moved|shift|modify|edit|postpone)(?: (?:it|the date|the day|the slot|the time|date|day|the delivery|this|be))* (?:later|afterwards|after booking|after that|after confirming|again|once booked|if needed|if required)(?: on)?/,
/{_WHAT_IF} (?:i|we) (?:want|need|have) to (?:change|reschedule) (?:(?:it|the date|the day|date|the slot) )?(?:later|afterwards|after that|after booking)/,
/(?:(?:baad|bad) (?:me|mein|m) (?:(?:date|din|time|slot|isko|ise|day|delivery) )?|(?:date|din|time|slot|day) (?:baad|bad) (?:me|mein|m) )(?:badal|change|bdl|shift|reschedule)(?: (?:kar|kr|ho|sakta|sakte|sakti|hu|hun|hai|h|hain|jayega|jayegi|payega|kya|skta|skte|skti))+/,
/(?:बाद में (?:(?:तारीख|तारीख़|डेट|दिन|समय|इसे) )?|(?:तारीख|तारीख़|डेट|दिन|समय) बाद में )(?:बदल|चेंज)(?: (?:कर|सकता|सकते|सकती|हूं|हूँ|हैं|है|क्या|हो|जाएगा|जाएगी))+/,
/(?:(?:apram|appuram|aprom|apparam|pinnadi|later) (?:(?:date|day|naal|time|slot)(?:ah|a)? )?|(?:date|day|naal|time|slot)(?:ah|a)? (?:apram|appuram|aprom|apparam|pinnadi|later) )(?:matha|mathalama|change)(?: (?:mudiyuma|pannalama|panna|mudiuma))*/,
/(?:(?:அப்புறம்|பிறகு|பின்னாடி|அப்பறம்) (?:(?:தேதி|டேட்|நாள்|தேதியை) )?|(?:தேதி|டேட்|நாள்|தேதியை) (?:அப்புறம்|பிறகு|பின்னாடி|அப்பறம்) )(?:மாத்த|மாத்தலாமா|மாற்ற|மாற்றலாமா|சேஞ்ச்)(?: (?:முடியுமா|பண்ணலாமா))?/
""")

COURIER = phrases("""
/(?:which|what|whats the|what is the|wat) (?:courier|delivery company|delivery partner|delivery service|logistics|shipping company)(?: (?:company|service|partner|name|is it|is this|are you|do you use|will bring it|will deliver it|will deliver|is delivering it|is delivering|is coming|has it))*/,
/who is (?:the courier|(?:delivering|bringing) (?:it|this|my parcel|the parcel|my order))/,
/(?:kaunsa|konsa|kaun sa|kon sa|kaunsi|konsi|kaun si|kon si|kis|kiska) (?:courier|curier|delivery company|delivery partner)(?: (?:company|service|hai|h|he|se|wala|aa raha|ayega|aayega))*/,
/(?:कौन सा|कौनसा|कौन सी|कौनसी|किस) (?:कूरियर|कुरियर|कोरियर)(?: (?:कंपनी|सर्विस|है|से|आएगा))*/,
/(?:endha|entha|enna) (?:courier|curier)(?: (?:company|service|la|varum|varuthu))*/, /(?:எந்த|என்ன) (?:கூரியர்|கொரியர்|குரியர்)(?: (?:கம்பெனி|சர்வீஸ்|ல|வரும்))*/
""")

REMINDER = phrases("""
/(?:will|can|could|do|would) (?:(?:you|u|i|we) )(?:(?:please|pls|also) )?(?:send|give|get|set)(?: (?:me|us|a|an|any|one))* (?:reminder|remind|reminders|alert|notification)(?: (?:before|on the day|that day|again|message|msg|call|in the morning|tomorrow|first))*/,
/(?:will|can|could) (?:you|u) (?:(?:please|pls) )?remind (?:me|us)(?: (?:before|on the day|that day|again|in the morning|tomorrow|first))*/,
/when (?:will|do|would) (?:you|u) (?:message|msg|text|write|remind|update|ping)(?: (?:me|us))?(?: (?:again|next|back))?/,
/(?:reminder|yaad|remind)(?: (?:bhej|bhejoge|bhejenge|dila|diladoge|dilaoge|dilayenge|doge|karoge|milega|ayega|aayega|kar|kr|dena|denge|kya|hai))+/,
/(?:रिमाइंडर|याद)(?: (?:भेजोगे|भेजेंगे|दिलाओगे|दिलाएंगे|दिला|भेज|दोगे|देंगे|आएगा|मिलेगा|करोगे|क्या))+/,
/(?:reminder|remind|nyabagam|gnabagam)(?: (?:pannuveengala|pannuvingala|anupuveengala|anupuvingala|varuma|kudupeengala|paduthuveengala))+/, /(?:ரிமைண்டர்|ரிமைண்ட்|ஞாபகம்)(?: (?:அனுப்புவீங்களா|வருமா|பண்ணுவீங்களா|குடுப்பீங்களா|படுத்துவீங்களா))+/, ஞாபகப்படுத்துவீங்களா, நினைவூட்டுவீங்களா
""")

# "Is my address correct in your system?" says nothing about whether it is
WHAT_IS_WRONG = phrases("""
/(?:when|what time|at what time|which day) (?:did|had|was|has) (?:(?:he|she|they|you|u|the|your|rider|driver|courier|delivery|guy|boy|man|person) )+(?:call|called|come|came|try|tried|attempt|visit|here|ring|calling|coming)(?: (?:me|us|here|last|yesterday|before|to deliver|delivery))*/, /(?:kab|kitne baje) (?:(?:rider|driver|wo|woh|vo|delivery wala|delivery boy|aap|call|phone) )*(?:aya|aaya|aye|aaye|kiya|kia) (?:tha|the)/, /(?:कब|कितने बजे) (?:(?:राइडर|वो|डिलीवरी वाला|डिलीवरी बॉय|आप|कॉल|फोन) )*(?:आया|आए|किया) (?:था|थे)/, /(?:eppo|yeppo|eppa|ethana manikku) (?:(?:rider|avar|call|phone) )*(?:vandhaar|vandharu|vandhanga|vanthanga|vandhar|pannar|panneenga|pannanga|panninga)/, /(?:எப்போ|எப்ப|எத்தனை மணிக்கு) (?:(?:ரைடர்|அவர்|கால்|போன்) )*(?:வந்தாரு|வந்தார்|வந்தாங்க|வந்தீங்க|பண்ணீங்க|பண்ணாரு|பண்ணாங்க)/,
/(?:what|whats|wats|wat) (?:(?:is|was|exactly|actually|the|so|even) )*(?:wrong|incorrect|missing) (?:with|in|about|from) (?:(?:my|the|this|your|our|that) )*(?:address|adress|addres|parcel|order|delivery|pincode|pin code|pin|landmark)/,
/(?:(?:kya|kaisa) (?:galat|galti|kami|missing|wrong|gadbad|dikkat|problem|issue) (?:(?:hai|h|he|thi|tha) )?(?:(?:mere|is|us|iss) )?(?:address|adress|pata|pate|order|parcel) (?:me|mein|mai))/,
/(?:(?:mere|is|us) )?(?:address|adress|pate|order|parcel) (?:me|mein|mai) (?:(?:aisa|to|aakhir|akhir) )*(?:kya|kaunsi|konsi) (?:galat|galti|kami|missing|wrong|gadbad)(?: (?:hai|h|he|thi|tha))?/,
/(?:(?:मेरे|इस) )?(?:पते|एड्रेस|ऑर्डर|पार्सल) में (?:(?:ऐसा|तो|आखिर) )*(?:क्या|कौन सी|कौनसी) (?:गलत|ग़लत|गलती|ग़लती|कमी|गड़बड़)(?: (?:है|थी|था))?/, /क्या (?:गलत|ग़लत|गलती|ग़लती|कमी|गड़बड़) (?:है|थी) (?:(?:मेरे|इस) )?(?:पते|एड्रेस) में/,
/(?:(?:en|enoda|ennoda) )?(?:address|adress|mugavari)(?: ?(?:la|le|il))? (?:enna|ena) (?:thappu|tappu|thavaru|wrong|problem|prachana|prachanai|pirachanai|issue)(?: (?:irukku|iruku))?/,
/(?:(?:என்|என்னோட) )?(?:அட்ரஸ்ல|அட்ரஸில்|முகவரில|முகவரியில்|முகவரியில|அட்ரஸ்) என்ன (?:தப்பு|தவறு|பிரச்சனை|பிரச்சினை|பிராப்ளம்|குறை)(?: (?:இருக்கு|இருக்கிறது))?/
""")
ADDRESS_THERE = phrases("""
/(?:to |at |on )?(?:the )?same (?:address|adress|addres) [?]/,
/(?:is|will) (?:(?:my|the|it|this|be|to|at|same) )*(?:address|adress|addres|place|location) (?:(?:be|still|the) )*same/, /(?:is it|will it be|is this|will it come|will he come|coming) (?:(?:to|at|for|on|the) )*same (?:address|adress|addres|place|location)/, /(?:same (?:address|adress|addres)|(?:address|adress|addres) (?:(?:to|bhi|is) )?(?:same|wahi|vahi)(?: (?:hai|h|he))?) (?:na|naa|right|no|kya|dhaane|thane|thaane|correct)(?= (?:[|]|$))/, /(?:पता|एड्रेस) (?:वही|सेम) (?:है )?(?:ना|न|क्या)(?= (?:[|]|$))/, /(?:அதே|சேம்) (?:அட்ரஸ்|முகவரி) (?:தானே|தானா)/, /(?:adhe|athe|same) (?:address|adress) (?:dhaana|thaana|dhaan|than|dhane|thane)(?= (?:[|]|$))/,
/(?:is|was) (?:(?:my|the|this) )?(?:address|adress) (?:wrong|incorrect|not correct|not right|incomplete)/, /kya (?:mera |meri )?(?:address|pata) (?:galat|adhura|incomplete|wrong) (?:hai|h|he|tha)/, /क्या (?:मेरा )?(?:पता|एड्रेस) (?:गलत|ग़लत|अधूरा) (?:है|था)/,
/(?:(?:but|i|we|have|had|already|did) )*(?:gave|given|give|provided|filled|filled in|wrote|entered|put|mentioned) (?:(?:you|u|my|the|a|full|complete|correct|proper|right|whole|entire|already|in) )*(?:address|adress|addres)(?: (?:while|when|during|at|in|on|before|already|also|only|itself|the time|time of|of|i|we|the|my|placing|ordering|ordered|placed|order|booking|website|site|app|checkout))*/,
/(?:(?:maine|humne|main|hamne|order|karte|karne|time|samay|waqt|pe|par|me|mein|ke|to|website|app|already|pehle|pehle hi) )*(?:pura |poora |sahi |full |complete |correct )?(?<!galat )(?<!purana )(?<!purani )(?<!adhura )(?<!dusra )(?<!doosra )(?<!wrong )(?<!old )(?:address|adress|pata) (?:(?:to|already|pehle|pehle hi|hi|sahi|pura|poora|order|me|mein) )*(?:diya|dia|dala|daala|bhara|likha|likhwaya|dal diya|de diya|bhar diya)(?: (?:tha|the|hai|h|he|hua|to|na|hi))*(?: order (?:karte|me|mein|ke)(?: (?:time|samay|waqt|time pe))?)?/,
/(?:(?:मैंने|हमने|ऑर्डर|करते|समय|वक्त|टाइम|में|पर|तो|पहले|ही) )*(?:पूरा |सही )?(?<!गलत )(?<!ग़लत )(?<!पुराना )(?<!अधूरा )(?<!दूसरा )(?:पता|एड्रेस) (?:(?:तो|पहले|ही|सही|पूरा) )*(?:दिया|डाला|भरा|लिखा|दे दिया|डाल दिया)(?: (?:था|है|हुआ|तो|ना))+/,
/(?:(?:order|pannum|podhu|pothu|podum|naan|nan|already|website|la) )*(?:full |correct |correcta )?(?<!palaya )(?<!pazhaya )(?<!thappana )(?<!thappu )(?<!wrong )(?<!old )(?:address|adress|mugavari) (?:(?:correcta|already|full|fulla|dhaan|than) )*(?:kuduthen|koduthen|kuduthuten|koduthuten|potten|kuduthachu|koduthachu)[^ |]*(?: (?:la|order|pannum|podhu))*/,
/(?:(?:ஆர்டர்|பண்ணும்|போது|பண்ணும்போது|நான்|ஏற்கனவே) )*(?:முழு |சரியான )?(?<!பழைய )(?<!தப்பான )(?<!தவறான )(?:அட்ரஸ்|முகவரி|முகவரியை) (?:(?:சரியா|ஏற்கனவே|முழுசா|தான்) )*(?:குடுத்தேன்|கொடுத்தேன்|குடுத்துட்டேன்|கொடுத்துட்டேன்|குடுத்தாச்சு|கொடுத்தாச்சு|போட்டேன்)[^ |]*/,
/(?:is|was|are) (?:(?:my|the|this|our) )?(?:address|adress|addres|adres) (?:(?:you have|u have|with you|there|in the system) )?(?:correct|right|ok|fine|proper|complete|updated)(?: (?:in|on|with|at|there)(?: (?:your|the|ur|you))?(?: [^ |]+)?)?/,
/do (?:you|u) have (?:(?:my|the) )?(?:correct|right|full|complete|proper) (?:address|adress)/,
/kya (?:(?:mera|meri|aapke paas) )*(?:address|pata) (?:sahi|thik|theek|correct|right)(?: (?:hai|h|he))?/, /(?:mera |meri )?(?:address|pata) (?:sahi|thik|theek|correct|right) (?:(?:hai|h|he) )?kya/,
/क्या (?:मेरा )?(?:पता|एड्रेस|ऐड्रेस) (?:सही|ठीक)(?: है)?/, /(?:मेरा )?(?:पता|एड्रेस|ऐड्रेस) (?:सही|ठीक) (?:है )?क्या/,
/(?:en |ennoda )?(?:address|adress|mugavari) (?:correct|sari|crct)(?:ah|a|aa)(?: (?:iruka|irukka))?/, /(?:என் |என்னோட )?(?:அட்ரஸ்|முகவரி) (?:சரியா|கரெக்டா)(?: (?:இருக்கா|உள்ளதா))?(?! (?:தான் )?(?:இருக்கு|இருக்கிறது|இருக்குது|உள்ளது|இல்ல))/
""")

# Will another visit cost more?
MORE_TO_PAY = phrases("""
/(?:do|will|should|is|are|does) (?:(?:i|we|there|it|you) )?(?:(?:have to|need to|be) )?(?:pay|charged|charge|cost|any|an|extra|charges|a)(?: (?:any|a|an|extra|more|money|charge|charges|fee|fees|cost|pay|again))* (?:for|on) (?:(?:the|a|this|another|each|every) )?(?:second|2nd|next|new|another|re|third|extra|again)(?: (?:delivery|attempt|visit|time|redelivery|try))?/,
/(?:extra|kooda|athigama|adhigama) (?:kasu|panam|charge|charges|paisa|amount) (?:kudukanuma|kudukkanuma|tharanuma|aguma|varuma|iruka|venuma|katanuma|kattanuma)/,
/(?:எக்ஸ்ட்ரா|கூடுதல்|அதிக) (?:காசு|பணம்|கட்டணம்|சார்ஜ்) (?:குடுக்கணுமா|கொடுக்கணுமா|ஆகுமா|வேணுமா|இருக்கா|தரணுமா|வருமா)/,
/(?:एक्स्ट्रा|अतिरिक्त|अलग से|ज़्यादा|ज्यादा) (?:पैसे|पैसा|चार्ज|शुल्क|चार्जेस) (?:लगेंगे|लगेगा|देने|देना|होंगे|होगा|लगेगी)(?: (?:होंगे|होगा|पड़ेंगे|पड़ेगा|है|हैं))*(?: क्या)?/
""")

TRACKING = phrases("""
/(?:(?:please|pls|can you|can u|could you|kindly) )*(?:send|share|give|provide|forward)(?: (?:me|us|the|a|my))* tracking(?: (?:link|id|number|no|url|details|info))*/, /(?:what is |whats |need |want )?(?:the |my )?(?:tracking|awb)(?: (?:number|no|id|link|url|details))+(?: (?:please|pls|do|dedo|de do|dijiye|bhejo|bhej do|kya hai|batao|bata do|kudunga|sollunga|anupunga|enna))*/
""")

# Things only the courier or a person can know
OTHER = phrases("""
/(?:will|are|do|can) (?:(?:both|all|everything|the) )+(?:(?:items?|things?|products?|of them|parcels?|orders?) )*(?:(?:be|come|coming|arrive|delivered|deliver) )+(?:together|at once|at the same time|in one|same time|same day)(?: (?:parcel|box|go|time))?/, /(?:i )?(?:have )?ordered (?:\d+|two|three|four|five) (?:items?|things?|products?)(?: [|])? will (?:(?:both|all|they|everything) )+(?:come|be)(?: (?:come|delivered|together|in one|here))*/,
/(?:dono|sab|sare|saare|teeno|tino)(?: (?:item|items|saman|chiz|chize|cheez|cheeze|product|products|order))*(?: ek (?:sath|saath))? (?:ayenge|ayega|aega|aenge|milenge|milega|ayegi) kya/, /(?:kya )(?:dono|sab|sare|saare|teeno)(?: (?:item|items|saman|chize|cheeze|product|products|order))*(?: ek (?:sath|saath))? (?:ayenge|ayega|aega|aenge|milenge|milega)/, /(?:dono|sab|sare|teeno)(?: (?:item|items|saman|product|products|order))* ek (?:sath|saath) (?:ayenge|ayega|aega|aenge|milenge|milega)/,
/(?:क्या )?(?:दोनों|सब|सारे|तीनों)(?: (?:आइटम|सामान|चीज़ें|चीजें|प्रोडक्ट|ऑर्डर))*(?: एक साथ) (?:आएंगे|आएगा|आयेंगे|मिलेंगे|मिलेगा)/, /क्या (?:दोनों|सब|सारे|तीनों)(?: (?:आइटम|सामान|चीज़ें|चीजें|प्रोडक्ट|ऑर्डर))* (?:आएंगे|आएगा|आयेंगे|मिलेंगे|मिलेगा)/,
/(?:rendum|rendume|ellam|ellame|moonum)(?: (?:item|items|porul|product))* (?:(?:onna|onnave|ore|onnaga) )?(?:varuma|vandhuduma|vanthuduma)/, /(?:ரெண்டும்|இரண்டும்|எல்லாம்|எல்லாமே|மூணும்)(?: (?:பொருள்|பொருளும்|ஐட்டம்))*(?: (?:ஒண்ணா|ஒன்றாக|ஒரே நேரத்துல))? (?:வருமா|வந்துடுமா)/,
/how many (?:(?:more|delivery|total) )*(?:attempts|attempt|tries|chances)(?: (?:are|is|do|left|remaining|you|i|have|get|make|there|will|be|can))*/, /how many (?:more )?times (?:will|can|do|would) (?:you|u|they|the rider)(?: (?:try|come|attempt|deliver))?(?: (?:again|to deliver))?/,
/kitni (?:baar|bar) (?:(?:aur|phir|or) )?(?:(?:try|koshish) )?(?:aoge|ayega|ayenge|karoge|karenge)/, /kitne (?:(?:aur|or) )?(?:attempt|attempts|chance|chances)(?: (?:aur|bache|baki|hai|h|hain|milenge|left|hote|honge))*/,
/कितनी बार (?:और )?(?:आओगे|आएगा|आएंगे|आयेंगे)/, /कितने (?:और )?(?:अटेम्प्ट|मौके|चांस)(?: (?:बचे|बाकी|हैं|है|मिलेंगे))*/, /(?:innum )?(?:ethana|yethana) (?:thadava|dhadava|vatti|attempt|attempts|chance)(?: (?:varuveenga|varuvinga|iruku|varuvanga))*/, /(?:இன்னும் )?எத்தனை (?:தடவை|முறை|வாட்டி|சான்ஸ்)(?: (?:வருவீங்க|இருக்கு|வருவாங்க))*/,
/(?:do|will|should|is|what|which|any)(?: [^ |]+)?(?: [^ |]+)?(?: [^ |]+)?(?: [^ |]+)?(?<! order)(?<! tracking)(?<! parcel) (?:id|aadhar|adhar|aadhaar|identity|id card)(?: (?:proof|card|required|needed|necessary|for it|to show|is needed|is required))*/,
/(?:koi )?(?:id|aadhar|adhar|aadhaar)(?: (?:proof|card|ki|ka))* (?:chahiye|chaiye|dikhana|dikhani|lagega|lagegi|zaruri|jaruri)(?: (?:hoga|hogi|padega|padegi|hai|h|kya))*/, /(?:आईडी|आधार|पहचान पत्र)(?: (?:प्रूफ|कार्ड))? (?:चाहिए|दिखाना|दिखानी|लगेगा|लगेगी|ज़रूरी|जरूरी)(?: (?:होगा|होगी|पड़ेगा|पड़ेगी|है|क्या))*/,
/(?:id|aadhar|adhar)(?: (?:proof|card))* (?:venuma|vennuma|kamikanuma|kattanuma|thevaiya|kudukanuma)/, /(?:ஐடி|ஆதார்)(?: (?:கார்டு|ப்ரூஃப்))? (?:வேணுமா|வேண்டுமா|காட்டணுமா|தேவையா|காமிக்கணுமா)/,
/(?:what|which|whose)(?: [^ |]+)? name (?:(?:is|was|it|there) )*(?:on|for)(?: (?:the|my|this|it|parcel|order|package|box))*/, /(?:kis|kiske) (?:ke )?(?:naam|nam) (?:se|pe|par|ka)(?: (?:hai|h|parcel|order|aya|he))*/, /किसके नाम (?:से|पर|का)(?: (?:है|पार्सल|ऑर्डर|आया))*/, /(?:yar|enna) (?:per|peru|perla|peyar)(?:la)?(?: (?:la|iruku|irukku|parcel|vandhuruku))*/, /(?:யார்|என்ன) (?:பேர்ல|பெயரில்|பேருல|பெயர்ல)(?: (?:இருக்கு|பார்சல்|வந்திருக்கு))*/,
/(?:how long|how many min[^ |]*|how much time) (?:will|can|does|would|do) (?:the |your )?(?:rider|driver|courier|delivery boy|delivery guy|delivery person|delivery man|he|they|you|u) (?:wait|be waiting|stay)(?: (?:for me|at the door|there|here|outside))*/,
/(?:(?:rider|delivery boy|delivery wala|courier wala|aap|vo|woh) )?(?:kitni der|kitna time|kitne minute)(?: tak)? (?:wait|ruk|intezar|rukega|rukoge)(?: (?:karega|karoge|karenge|sakta|sakte|hai))*/, /(?:(?:राइडर|डिलीवरी वाला) )?(?:कितनी देर|कितने मिनट|कितना समय)(?: तक)? (?:रुकेगा|रुकेंगे|इंतज़ार|इंतजार|वेट)(?: (?:करेगा|करेंगे|है))*/,
/(?:rider )?(?:evlo|evalo|evvalavu|ethana) (?:neram|nimisham|time|minute|minutes) (?:wait (?:pannuvar|pannuvanga|pannuvaru|pannuveenga)|nippar|nippanga|iruppar)/, /(?:ரைடர் )?(?:எவ்வளவு|எத்தனை) (?:நேரம்|நிமிஷம்|நிமிடம்) (?:வெயிட்|நிப்பார்|நிப்பாரு|காத்திருப்பார்|இருப்பார்)(?: (?:பண்ணுவார்|பண்ணுவாரு|பண்ணுவாங்க))?/,
/(?:is|will) (?:it|this|the parcel|the product|the item|the order)(?: be)? (?:returnable|exchangeable|refundable|replaceable)(?: (?:after|if|once|later)[^|]*)?/, /(?:can|could) (?:it|this|the parcel|the product|the item) be (?:returned|exchanged|replaced) (?:after|if|once|later)[^|]*/,
/(?:is|was|has) (?:the |my |this )?(?:parcel|item|product|package|box) (?:been )?(?:damaged|broken|opened|torn)(?: (?:or not|already|now))?/
""")

# No question, but it wants an answer: the cash is not there yet
NO_MONEY = phrases(r"""
/(?:(?:when|once|after|till|until|wait|for|my|the|i|get|got|only|comes) )*(?:salary|pay day|payday|paycheck|pension)(?: (?:is|gets|will|be|not|hasnt|has|didnt|yet|come|comes|came|credited|credit|received|arrives|arrive|day|hits|in))*/, /(?:(?:meri|mera|jab|abhi|pehle) )*(?:salary|pagar|tankhwah|tankha|pension) (?:(?:abhi|tak|nahi|nahin|nhi) )*(?:ane|aane|aye|ayegi|ayi|ayegaa|milne|mile|milegi|mili|credit)(?: (?:ke|bad|baad|do|hone|hogi|tak|pe|par|hai|h|nahi|tab|to))*/,
/(?:(?:मेरी|जब|अभी|पहले) )*(?:सैलरी|तनख्वाह|तनख़्वाह|पगार|वेतन|पेंशन) (?:(?:अभी|तक|नहीं) )*(?:आने|आए|आएगी|आयेगी|आई|मिलने|मिले|मिलेगी|मिली)(?: (?:के|बाद|दो|तक|पर|है|तब|तो))*/, /(?:salary|sambalam) (?:(?:innum|inum) )?(?:vandha|vantha|vandhadhum|vanthathum|varum|varala|varatum|varattum|credit)(?: ?(?:piragu|apram|appuram|apuram|pinnadi|dhan|than|la))*/, /(?:சம்பளம்|சாலரி) (?:(?:இன்னும்) )?(?:வந்த|வந்ததும்|வரும்|வரல|வரட்டும்)[^ |]*(?: (?:பிறகு|அப்புறம்|பின்னாடி|தான்))*/,
/(?:(?:i|im|we|sorry|but|am|are|a|bit|little|very|quite|running) )*(?:short|low|tight) (?:of|on|with) (?:the )?(?:money|cash|funds)(?: (?:now|right now|today|currently|at the moment|this week|these days))?/,
/(?:(?:i|we|sorry|but) )*(?:dont|do not|didnt|did not|havent|have not|havent got|wont) (?:(?:currently|even|have|got|get|had|carry) )+(?:enough|sufficient|that much|so much|the full|full) (?:money|cash|amount|funds)(?: (?:with me|on me|in hand|now|right now|today|at home|at the moment|yet|ready|for this|for it))*/,
/(?:(?:i|im|we|have|got) )*(?:not|no) (?:enough|sufficient) (?:money|cash|funds)(?: (?:with me|on me|in hand|now|right now|today|at home|at the moment|yet|ready))*/,
/(?:(?:the|my|but) )*(?:money|cash|amount|funds) (?:(?:is|was|are) )?(?:not|isnt|wasnt|still not|not yet) (?:ready|arranged|available|in hand)(?: (?:now|right now|today|yet|at home|with me|at the moment))*/,
/(?:(?:mere|mera|hamare|pas|abhi|aj|ab|lekin|par) )*(?:paise|paisa|pese|paisay|cash|nakad) (?:(?:abhi|aj|ab|thode|thoda|thode se|bahut|kafi|to|bhi) )*kam (?:hai|hain|hen|h|he|pad rahe|pad raha|pad gaye|pad gya|pad gaya)(?: (?:hai|hain|h|abhi|aj|mere pas|filhal))*/,
/(?:(?:mere|mera|hamare|pas|abhi|aj|ab|lekin|par) )*(?:paise|paisa|pese|paisay|cash|nakad) (?:(?:abhi|aj|ab|ka|ki|to|bhi) )*(?:ready|redy|arrange|intezam|intzam|intejam|jugad|taiyar|tayyar|taiyaar) (?:nahi|nahin|nhi|nai)(?: (?:hai|hain|h|hua|hue|ho paya|ho paye|ho raha|ho rahe|kiya|kar paya|kar payi))*(?: (?:abhi|aj))?/,
/(?:(?:मेरे|हमारे|पास|अभी|आज|लेकिन) )*(?:पैसे|पैसा|कैश|नकद) (?:(?:अभी|आज|थोड़े|थोड़ा|बहुत|का|की|तो|भी) )*कम (?:हैं|है|पड़ रहे|पड़ गए|पड़ गये)(?: (?:हैं|है|अभी|आज|मेरे पास))*/,
/(?:(?:मेरे|हमारे|पास|अभी|आज|लेकिन) )*(?:पैसे|पैसा|कैश|नकद) (?:(?:अभी|आज|का|की|तो|भी) )*(?:तैयार|रेडी|इंतजाम|इंतज़ाम|इंतेजाम|जुगाड़|अरेंज) (?:नहीं|नही)(?: (?:हैं|है|हुआ|हुए|हो पाया|हो पाए|हो रहा|किया))*(?: (?:अभी|आज))?/,
/(?:(?:ippo|ippa|inniku|innaiku|innikku|enkitta|ennkitta|kaila|kaiyila) )*(?:panam|kaasu|kasu|cash) (?:(?:ippo|ippa|inniku|innaiku|innikku|inum|innum|konjam|romba|kaila|kaiyila) )*(?:ready (?:illa|illai|agala|agalai|panala|pannala)|readya illa|kammiya (?:irukku|iruku|irukke)|kammi|pathala|patthala|pathadhu)(?: (?:ippo|ippa|inniku|innaiku|innum))?/,
/(?:(?:இப்போ|இப்ப|இன்னைக்கு|என்கிட்ட|என்னிடம்|கையில) )*(?:பணம்|காசு|கேஷ்) (?:(?:இப்போ|இப்ப|இன்னைக்கு|இன்னும்|கொஞ்சம்|ரொம்ப|கையில) )*(?:ரெடி (?:இல்ல|இல்லை|ஆகல|ஆகலை|பண்ணல)|ரெடியா (?:இல்ல|இல்லை)|தயாரா (?:இல்ல|இல்லை)|தயாராக இல்லை|தயார் இல்லை|கம்மியா (?:இருக்கு|இருக்கே)|கம்மி|குறைவா இருக்கு|குறைவாக உள்ளது|பத்தல|பத்தாது|போதல)(?: (?:இப்போ|இப்ப|இன்னைக்கு))?/
""")

OTHER_RIDER = phrases(r"""
/(?:(?:can|could|please|pls|you|u|will|just) )*(?:send|get|assign|give|need|want|arrange|find|have)(?: (?:me|us|a|an|some|the))* (?:another|other|different|new|better|someone else as|some other) (?:rider|driver|courier|delivery boy|delivery guy|delivery man|delivery person|delivery agent|courier boy|courier guy|agent|guy|boy|person)(?: (?:please|pls|this time|next time|to deliver|for this|for the delivery|then))*/,
/(?:can|could|please|pls|will|is it possible to)(?: (?:the|you|u|my))* (?:rider|driver|delivery boy|delivery guy|delivery man|delivery person|delivery agent|courier boy) (?:(?:be|get) )?(?:change|changed|replaced|different)(?: (?:please|pls))?/,
/(?:change|replace) (?:(?:the|this|that|my|your) )*(?:rider|driver|delivery boy|delivery guy|delivery man|delivery person|delivery agent|courier boy)(?: (?:please|pls|this time))*/,
/(?:not|dont send|do not send|no) (?:(?:the|that|this) )*same (?:rider|driver|delivery boy|delivery guy|delivery man|delivery person|courier boy|guy|boy|person|man)(?: (?:again|please|pls))*/,
/(?:koi )?(?:dusra|dusre|doosra|doosre|naya|alag|aur koi|koi aur) (?:rider|driver|delivery boy|delivery wala|delivery wale|courier wala|courier wale|courier boy|ladka|ladke|banda|bande|admi)(?! (?:le|lega|legi|lenge|lene|lelega|receive|collect|hoga|milega|rahega|ले|लेगा|लेंगे|लेने|होगा|मिलेगा))(?: (?:ko|hi|chahiye|chaiye|bhej|bhejo|bhejna|bhejiye|bhejiyega|do|dena|dijiye|please|mil|sakta|hai|kya|ke|sath|is|bar))*/,
/(?:rider|driver|delivery boy|delivery wala|delivery wale|courier wala|courier boy)(?: ko)? (?:badlo|badal|badaliye|change)(?: (?:do|dijiye|karo|kar|kardo|kijiye|sakte|ho|hai|kya|please|dena))*/,
/(?:कोई )?(?:दूसरा|दूसरे|नया|अलग|कोई और) (?:राइडर|ड्राइवर|डिलीवरी बॉय|डिलीवरी वाला|डिलीवरी वाले|कूरियर वाला|कूरियर वाले|लड़का|लड़के|लडका|लडके|आदमी)(?! (?:le|lega|legi|lenge|lene|lelega|receive|collect|hoga|milega|rahega|ले|लेगा|लेंगे|लेने|होगा|मिलेगा))(?: (?:को|ही|चाहिए|भेज|भेजो|भेजना|भेजिए|भेजिएगा|दो|दीजिए|प्लीज))*/,
/(?:राइडर|ड्राइवर|डिलीवरी बॉय|डिलीवरी वाला|डिलीवरी वाले)(?: को)? (?:बदलो|बदल|बदलिए|चेंज)(?: (?:दो|दीजिए|करो|कर|कीजिए|सकते|हो|हैं|क्या))*/,
/(?:vera|vere|veru|pudhu|puthu) (?:rider|driver|delivery boy|delivery aal|delivery al|courier boy|courier aal|aal|al|aala|ala|paiyan)(?: (?:a|ah|anupp|anupunga|anuppunga|anupuga|venum|vendum|kudunga|please))*/,
/(?:வேற|வேறு|புது) (?:ரைடர்|ரைடரை|டிரைவர்|டெலிவரி பாய்|டெலிவரி ஆள்|கூரியர் பாய்|ஆள்|ஆளை|ஆளு|பையன்|பையனை)(?: (?:அனுப்புங்க|அனுப்புங்கள்|அனுப்பு|வேணும்|வேண்டும்|குடுங்க|ப்ளீஸ்))*/,
/(?:rider|driver|delivery boy|ரைடர்|ரைடரை|டெலிவரி பாய்|டெலிவரி பாயை)(?: (?:a|ah))? (?:mathunga|maathunga|mathu|maathu|mathuveengala|மாத்துங்க|மாற்றுங்கள்|மாத்த|மாத்து)[^ ]*/
""")

# (name of the question, the ways to ask it), in the order they are tried
QUESTIONS = (("other_rider", OTHER_RIDER), ("why", WHAT_IS_WRONG), ("no_money", NO_MONEY), ("next_time", NOT_HOME), ("no_reply", DO_NOTHING), ("pickup", PICKUP), ("new_phone", NEW_PHONE), ("slots", SLOTS), ("returned", RETURNED), ("fixed", FIXED),
             ("change_later", CHANGE_LATER), ("courier", COURIER), ("reminder", REMINDER), ("which_address", ADDRESS_THERE), ("amount", MORE_TO_PAY),
             ("tracking", TRACKING), ("other", OTHER))
