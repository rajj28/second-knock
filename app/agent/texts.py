"""Every sentence the agent can send, in the four languages, in this order: English, Hinglish, Hindi, Tamil.

The AI never writes to a customer. It only reads; the words below are the only ones that go out."""
from datetime import date

WEEKDAYS = {  # Monday first, as in date.weekday()
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "hi": ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"],
    "ta": ["திங்கட்கிழமை", "செவ்வாய்க்கிழமை", "புதன்கிழமை", "வியாழக்கிழமை", "வெள்ளிக்கிழமை", "சனிக்கிழமை",
           "ஞாயிற்றுக்கிழமை"],
}
MONTHS = {
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December"],
    "hi": ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"],
    "ta": ["ஜனவரி", "பிப்ரவரி", "மார்ச்", "ஏப்ரல்", "மே", "ஜூன்", "ஜூலை", "ஆகஸ்ட்", "செப்டம்பர்", "அக்டோபர்",
           "நவம்பர்", "டிசம்பர்"],
}
SLOTS = {
    "en": {"morning": "morning", "afternoon": "afternoon", "evening": "evening"},
    "hinglish": {"morning": "subah", "afternoon": "dopahar", "evening": "shaam"},
    "hi": {"morning": "सुबह", "afternoon": "दोपहर", "evening": "शाम"},
    "ta": {"morning": "காலை", "afternoon": "மதியம்", "evening": "மாலை"},
}


def weekday(day: date, language: str) -> str:
    return WEEKDAYS.get(language, WEEKDAYS["en"])[day.weekday()]


def day_text(day: date, language: str) -> str:
    """Tuesday, 22 December. Hinglish uses the English names."""
    month = MONTHS.get(language, MONTHS["en"])[day.month - 1]
    return f"{weekday(day, language)}, " + (f"{month} {day.day}" if language == "ta" else f"{day.day} {month}")


def when(offer: dict, language: str) -> str:
    """The day and part of the day. Never clock hours: the TMS gives none."""
    return f"{day_text(date.fromisoformat(offer['date']), language)}, {SLOTS[language][offer['slot']]}"


TEXTS = {
    # --- The first message ------------------------------------------------------------------------------------
    "hello": (
        "Hi{name}! This is the automated assistant of the {brand} delivery desk.",
        "Hi{name}! Yeh {brand} delivery desk ka automated assistant hai.",
        "नमस्ते{name}! यह {brand} डिलीवरी डेस्क का ऑटोमेटेड असिस्टेंट है।",
        "வணக்கம்{name}! இது {brand} டெலிவரி பிரிவின் தானியங்கி உதவியாளர்."),
    "hello_formal": (
        "Hello{name}. This is the automated assistant of the {brand} delivery desk.",
        "Namaste{name}. Yeh {brand} delivery desk ka automated assistant hai.",
        "नमस्कार{name}। यह {brand} डिलीवरी डेस्क का ऑटोमेटेड असिस्टेंट है।",
        "வணக்கம்{name}. இது {brand} டெலிவரி பிரிவின் தானியங்கி உதவியாளர்."),
    "not_delivered": (
        "We could not deliver your parcel.",
        "Aapka parcel deliver nahi ho paya.",
        "आपका पार्सल डिलीवर नहीं हो पाया।",
        "உங்கள் பார்சலை டெலிவரி செய்ய முடியவில்லை."),
    "why_CUSTOMER_NOT_REACHABLE": (
        "The courier noted that they could not reach you.",
        "Courier ne likha hai ki aapse contact nahi ho paya.",
        "कूरियर ने लिखा है कि आपसे संपर्क नहीं हो पाया।",
        "உங்களைத் தொடர்புகொள்ள முடியவில்லை என்று கூரியர் குறிப்பிட்டுள்ளார்."),
    "why_ADDRESS_ISSUE": (
        "The courier noted a problem with the address.",
        "Courier ne likha hai ki address mein dikkat thi.",
        "कूरियर ने लिखा है कि पते में दिक्कत थी।",
        "முகவரியில் சிக்கல் இருந்ததாகக் கூரியர் குறிப்பிட்டுள்ளார்."),
    "why_COD_NOT_READY": (
        "The courier noted that the cash was not ready.",
        "Courier ne likha hai ki cash ready nahi tha.",
        "कूरियर ने लिखा है कि नकद तैयार नहीं था।",
        "பணம் தயாராக இல்லை என்று கூரியர் குறிப்பிட்டுள்ளார்."),
    "why_CUSTOMER_REFUSED": (
        "The courier noted that the parcel was not accepted at the door.",
        "Courier ne likha hai ki parcel door par accept nahi hua.",
        "कूरियर ने लिखा है कि दरवाज़े पर पार्सल नहीं लिया गया।",
        "பார்சல் வாசலில் ஏற்கப்படவில்லை என்று கூரியர் குறிப்பிட்டுள்ளார்."),
    "why_OTHER": (
        "The courier did not note a clear reason.",
        "Courier ne saaf reason nahi likha hai.",
        "कूरियर ने साफ़ वजह नहीं लिखी है।",
        "கூரியர் தெளிவான காரணத்தைக் குறிப்பிடவில்லை."),
    "why_FUTURE_DELIVERY_REQUESTED": (
        "The courier noted that you asked for another day.",
        "Courier ne likha hai ki aapne kisi aur din ke liye kaha tha.",
        "कूरियर ने लिखा है कि आपने किसी और दिन के लिए कहा था।",
        "வேறொரு நாளில் வரச் சொன்னீர்கள் என்று கூரியர் குறிப்பிட்டுள்ளார்."),
    "open_CUSTOMER_NOT_REACHABLE": (
        "When should we come again? Tell us a day, and morning, afternoon or evening.",
        "Dobara kab aayein? Din batayein, aur subah, dopahar ya shaam.",
        "दोबारा कब आएँ? दिन बताइए, और सुबह, दोपहर या शाम।",
        "மீண்டும் எப்போது வரலாம்? நாள், காலை, மதியம் அல்லது மாலை என்று சொல்லுங்கள்."),
    "open_OTHER": (
        "When should we come again? Tell us a day, and morning, afternoon or evening.",
        "Dobara kab aayein? Din batayein, aur subah, dopahar ya shaam.",
        "दोबारा कब आएँ? दिन बताइए, और सुबह, दोपहर या शाम।",
        "மீண்டும் எப்போது வரலாம்? நாள், காலை, மதியம் அல்லது மாலை என்று சொல்லுங்கள்."),
    "open_FUTURE_DELIVERY_REQUESTED": (
        "Which day suits you? Tell us the day, and morning, afternoon or evening.",
        "Kaun sa din theek rahega? Din batayein, aur subah, dopahar ya shaam.",
        "कौन सा दिन ठीक रहेगा? दिन बताइए, और सुबह, दोपहर या शाम।",
        "எந்த நாள் வசதியாக இருக்கும்? நாள், காலை, மதியம் அல்லது மாலை என்று சொல்லுங்கள்."),
    "open_COD_NOT_READY": (
        "You can pay online instead, or tell us a day when the cash will be ready. Which do you prefer?",
        "Aap online pay kar sakte hain, ya batayein cash kis din ready hoga. Aap kya chahenge?",
        "आप ऑनलाइन भुगतान कर सकते हैं, या बताइए कि नकद किस दिन तैयार रहेगा। आप क्या चाहेंगे?",
        "நீங்கள் ஆன்லைனில் செலுத்தலாம், அல்லது பணம் எந்த நாளில் தயாராக இருக்கும் என்று சொல்லுங்கள். எது வசதி?"),
    "open_cash_only": (
        "Which day will the cash be ready? Tell us the day, and morning, afternoon or evening.",
        "Cash kis din ready hoga? Din batayein, aur subah, dopahar ya shaam.",
        "नकद किस दिन तैयार रहेगा? दिन बताइए, और सुबह, दोपहर या शाम।",
        "பணம் எந்த நாளில் தயாராக இருக்கும்? நாள், காலை, மதியம் அல்லது மாலை என்று சொல்லுங்கள்."),
    "open_CUSTOMER_REFUSED": (
        "Do you still want it? If yes, tell us a day. If not, we can send it back.",
        "Kya aapko parcel abhi bhi chahiye? Agar haan, to din batayein. Agar nahi, to hum ise wapas bhej sakte hain.",
        "क्या आपको पार्सल अब भी चाहिए? अगर हाँ, तो दिन बताइए। अगर नहीं, तो हम इसे वापस भेज सकते हैं।",
        "உங்களுக்கு இந்தப் பார்சல் இன்னும் வேண்டுமா? வேண்டும் என்றால் ஒரு நாளைச் சொல்லுங்கள். வேண்டாம் என்றால் திருப்பி அனுப்பலாம்."),
    "open_end": (
        "Parcel: {items}, number ending {tail}{cash}.\n"
        "Reply STOP and we will not message you again. We never ask for an OTP or card details.",
        "Parcel: {items}, number ke aakhri ank {tail}{cash}.\n"
        "STOP likhein to hum dobara message nahi karenge. Hum kabhi OTP ya card details nahi maangte.",
        "पार्सल: {items}, नंबर के आख़िरी अंक {tail}{cash}।\n"
        "STOP लिखिए तो हम दोबारा मैसेज नहीं करेंगे। हम कभी OTP या कार्ड की जानकारी नहीं माँगते।",
        "பார்சல்: {items}, எண்ணின் கடைசி இலக்கங்கள் {tail}{cash}.\n"
        "STOP என்று பதில் அனுப்பினால் மீண்டும் செய்தி அனுப்ப மாட்டோம். OTP அல்லது கார்டு விவரங்களை நாங்கள் ஒருபோதும் கேட்க மாட்டோம்."),
    "open_cash": (
        ", ₹{amount} cash on delivery", ", ₹{amount} cash on delivery", ", डिलीवरी पर ₹{amount} नकद",
        ", டெலிவரியின்போது ₹{amount} பணம்"),
    "reminder": (
        "A reminder: your parcel is still waiting for your answer.",
        "Yaad dilane ke liye: aapka parcel abhi aapke jawab ka intezaar kar raha hai.",
        "याद दिलाने के लिए: आपका पार्सल अभी आपके जवाब का इंतज़ार कर रहा है।",
        "நினைவூட்டல்: உங்கள் பார்சல் இன்னும் உங்கள் பதிலுக்காகக் காத்திருக்கிறது."),
    # --- Questions --------------------------------------------------------------------------------------------
    "ask_when": (
        "Which day should we come? We can come on {days}. Tell us the day, and morning, afternoon or evening.",
        "Kis din aayein? Hum {days} ko aa sakte hain. Din batayein, aur subah, dopahar ya shaam.",
        "किस दिन आएँ? हम {days} को आ सकते हैं। दिन बताइए, और सुबह, दोपहर या शाम।",
        "எந்த நாள் வரலாம்? {days} ஆகிய நாட்களில் வர முடியும். நாள், காலை, மதியம் அல்லது மாலை என்று சொல்லுங்கள்."),
    "ask_address": (
        "Please send the full address: house or flat number with the street, a nearby landmark and the pincode.",
        "Please poora address bhejein: house ya flat number aur gali, paas ka landmark aur pincode.",
        "कृपया पूरा पता भेजिए: मकान या फ़्लैट नंबर और गली, पास का लैंडमार्क और पिनकोड।",
        "முழு முகவரியை அனுப்புங்கள்: வீட்டு எண், தெரு, அருகில் உள்ள அடையாளம், பின்கோடு."),
    "ask_house": (
        "What is your house or flat number, and the street?",
        "Aapka house ya flat number aur gali kya hai?",
        "आपका मकान या फ़्लैट नंबर और गली क्या है?",
        "உங்கள் வீட்டு எண், தெரு என்ன?"),
    "ask_pincode": (
        "Please send your 6-digit pincode.",
        "Please apna 6 digit ka pincode bhejein.",
        "कृपया अपना 6 अंकों का पिनकोड भेजिए।",
        "உங்கள் 6 இலக்கப் பின்கோடை அனுப்புங்கள்."),
    "ask_return": (
        "Should we send the parcel back to the seller? This can't be undone. "
        "Reply YES to send it back, or tell us a day to deliver it.",
        "Kya hum parcel seller ko wapas bhej dein? Iske baad ise badla nahi ja sakta. "
        "Wapas bhejne ke liye HAAN likhein, ya delivery ke liye din batayein.",
        "क्या हम पार्सल विक्रेता को वापस भेज दें? इसके बाद इसे बदला नहीं जा सकता। "
        "वापस भेजने के लिए हाँ लिखिए, या डिलीवरी के लिए दिन बताइए।",
        "பார்சலை விற்பனையாளருக்குத் திருப்பி அனுப்பவா? அதன் பிறகு இதை மாற்ற முடியாது. "
        "திருப்பி அனுப்ப ஆம் என்று பதில் அனுப்புங்கள், அல்லது டெலிவரிக்கு ஒரு நாளைச் சொல்லுங்கள்."),
    "ask_desk": (
        "A person on our team will write to you here. You can keep writing in this chat.",
        "Hamari team ka ek person aapko yahin likhega. Aap isi chat mein likhte rah sakte hain.",
        "हमारी टीम का एक व्यक्ति आपको यहीं लिखेगा। आप इसी चैट में लिखते रह सकते हैं।",
        "எங்கள் குழுவில் ஒருவர் உங்களுக்கு இங்கேயே எழுதுவார். நீங்கள் இதே சாட்டில் தொடர்ந்து எழுதலாம்."),
    # --- "Is this right?" -------------------------------------------------------------------------------------
    "confirm_start": ("Please check this:", "Ek baar check kar lein:", "एक बार देख लीजिए:", "ஒருமுறை சரிபாருங்கள்:"),
    "confirm_address": ("Address: {address}", "Address: {address}", "पता: {address}", "முகவரி: {address}"),
    "check_pincode": (
        "The pincode is from your order, so please check it too.",
        "Pincode aapke order se liya hai, isliye use bhi check kar lein.",
        "पिनकोड आपके ऑर्डर से लिया है, इसलिए उसे भी देख लीजिए।",
        "பின்கோடு உங்கள் ஆர்டரில் இருந்து எடுத்தது, அதையும் சரிபாருங்கள்."),
    "add_landmark": (
        "If there is a landmark nearby, please add it, for example: near City Hospital.",
        "Agar paas mein koi landmark hai, to woh bhi likhein, jaise: City Hospital ke paas.",
        "अगर पास में कोई लैंडमार्क है, तो वह भी लिखिए, जैसे: सिटी हॉस्पिटल के पास।",
        "அருகில் ஏதாவது அடையாளம் இருந்தால் அதையும் எழுதுங்கள், உதாரணமாக: சிட்டி ஹாஸ்பிடல் அருகில்."),
    "confirm_prepaid": (
        "Payment: online instead of cash. We will send a payment link.",
        "Payment: cash ki jagah online. Hum payment link bhejenge.",
        "भुगतान: नकद की जगह ऑनलाइन। हम पेमेंट लिंक भेजेंगे।",
        "கட்டணம்: பணத்திற்குப் பதிலாக ஆன்லைன். கட்டண இணைப்பை அனுப்புவோம்."),
    "confirm_reattempt": ("Delivery: {when}", "Delivery: {when}", "डिलीवरी: {when}", "டெலிவரி: {when}"),
    "confirm_cash": (
        "Cash to keep ready: ₹{amount}", "Cash ready rakhein: ₹{amount}", "नकद तैयार रखिए: ₹{amount}",
        "தயாராக வைக்க வேண்டிய பணம்: ₹{amount}"),
    "call_first": (
        "Note for the courier: please call before coming",
        "Courier ke liye note: aane se pehle call karein",
        "कूरियर के लिए नोट: आने से पहले कॉल करें",
        "கூரியருக்குக் குறிப்பு: வருவதற்கு முன் அழைக்கவும்"),
    "someone_else": (
        "Note for the courier: someone else will receive the parcel",
        "Courier ke liye note: parcel koi aur lega",
        "कूरियर के लिए नोट: पार्सल कोई और लेगा",
        "கூரியருக்குக் குறிப்பு: வேறொருவர் பார்சலைப் பெறுவார்"),
    "no_bell": (
        "Note for the courier: please do not ring the bell",
        "Courier ke liye note: ghanti na bajayein",
        "कूरियर के लिए नोट: घंटी न बजाएँ",
        "கூரியருக்குக் குறிப்பு: மணி அடிக்க வேண்டாம்"),
    "in_person": (
        "Note for the courier: hand it over in person, do not leave it anywhere",
        "Courier ke liye note: parcel haath mein hi dein, kahin chhod kar na jayein",
        "कूरियर के लिए नोट: पार्सल हाथ में ही दें, कहीं छोड़कर न जाएँ",
        "கூரியருக்குக் குறிப்பு: பார்சலை நேரில் கொடுக்கவும், எங்கும் வைத்துச் செல்ல வேண்டாம்"),
    "no_call": (
        "Note for the courier: please do not call",
        "Courier ke liye note: call na karein",
        "कूरियर के लिए नोट: कॉल न करें",
        "கூரியருக்குக் குறிப்பு: அழைக்க வேண்டாம்"),
    "no_call_ok": (
        "We will not call you about this parcel. If you want no messages either, reply STOP.",
        "Hum is parcel ke liye aapko call nahi karenge. Message bhi nahi chahiye to STOP likhein.",
        "हम इस पार्सल के लिए आपको कॉल नहीं करेंगे। मैसेज भी नहीं चाहिए तो STOP लिखिए।",
        "இந்த பார்சலுக்காக உங்களை அழைக்க மாட்டோம். மெசேஜும் வேண்டாம் என்றால் STOP என்று எழுதுங்கள்."),
    "confirm_end": (
        "Is this right? Reply YES, or tell us what to change.",
        "Kya yeh sahi hai? HAAN likhein, ya batayein kya badalna hai.",
        "क्या यह सही है? हाँ लिखिए, या बताइए क्या बदलना है।",
        "இது சரியா? ஆம் என்று பதில் அனுப்புங்கள், அல்லது எதை மாற்ற வேண்டும் என்று சொல்லுங்கள்."),
    # --- Results ----------------------------------------------------------------------------------------------
    "booked": (
        "Done! Your delivery is booked: {when}. Thank you.",
        "Ho gaya! Aapki delivery book ho gayi hai: {when}. Dhanyavaad.",
        "हो गया! आपकी डिलीवरी बुक हो गई है: {when}। धन्यवाद।",
        "முடிந்தது! உங்கள் டெலிவரி பதிவாகிவிட்டது: {when}. நன்றி."),
    "booked_formal": (
        "Your delivery is booked: {when}. Thank you.",
        "Aapki delivery book ho gayi hai: {when}. Dhanyavaad.",
        "आपकी डिलीवरी बुक हो गई है: {when}। धन्यवाद।",
        "உங்கள் டெலிவரி பதிவாகிவிட்டது: {when}. நன்றி."),
    "already_booked": (
        "Your delivery is booked: {when}.",
        "Aapki delivery book hai: {when}.",
        "आपकी डिलीवरी बुक है: {when}।",
        "உங்கள் டெலிவரி பதிவாகியுள்ளது: {when}."),
    "wish_booked": (
        "Your delivery stays booked: {when}. We have passed your wish on to our team. They will write to you here.",
        "Aapki delivery book hai: {when}. Aapki baat humne apni team ko de di hai. Woh aapko yahin likhenge.",
        "आपकी डिलीवरी बुक है: {when}। आपकी बात हमने अपनी टीम को दे दी है। वे आपको यहीं लिखेंगे।",
        "உங்கள் டெலிவரி பதிவாகியுள்ளது: {when}. உங்கள் வேண்டுகோளை எங்கள் குழுவிடம் கொடுத்துள்ளோம். அவர்கள் உங்களுக்கு இங்கேயே எழுதுவார்கள்."),
    "change_noted": (
        "Your delivery is still booked: {when}. You asked for: {wish}. Only a person can move a booked delivery, so we have "
        "passed this on. They will write to you here.",
        "Aapki delivery abhi bhi book hai: {when}. Aapne kaha: {wish}. Booked delivery ko sirf ek person badal sakta hai, "
        "isliye humne yeh aage de diya hai. Woh aapko yahin likhenge.",
        "आपकी डिलीवरी अभी भी बुक है: {when}। आपने कहा: {wish}। बुक हो चुकी डिलीवरी को सिर्फ़ एक व्यक्ति बदल सकता है, "
        "इसलिए हमने यह आगे दे दिया है। वे आपको यहीं लिखेंगे।",
        "உங்கள் டெலிவரி இன்னும் பதிவில் உள்ளது: {when}. நீங்கள் கேட்டது: {wish}. பதிவான டெலிவரியை ஒருவரால் மட்டுமே மாற்ற "
        "முடியும், அதனால் இதை எங்கள் குழுவிடம் ஒப்படைத்துள்ளோம். அவர்கள் உங்களுக்கு இங்கேயே எழுதுவார்கள்."),
    "cancel_booked": (
        "Your delivery is still booked: {when}. Only a person can cancel a booked delivery, so we have passed this on. "
        "They will write to you here.",
        "Aapki delivery abhi bhi book hai: {when}. Booked delivery ko sirf ek person cancel kar sakta hai, isliye humne yeh "
        "aage de diya hai. Woh aapko yahin likhenge.",
        "आपकी डिलीवरी अभी भी बुक है: {when}। बुक हो चुकी डिलीवरी को सिर्फ़ एक व्यक्ति रद्द कर सकता है, इसलिए हमने यह आगे दे "
        "दिया है। वे आपको यहीं लिखेंगे।",
        "உங்கள் டெலிவரி இன்னும் பதிவில் உள்ளது: {when}. பதிவான டெலிவரியை ஒருவரால் மட்டுமே ரத்து செய்ய முடியும், அதனால் இதை "
        "எங்கள் குழுவிடம் ஒப்படைத்துள்ளோம். அவர்கள் உங்களுக்கு இங்கேயே எழுதுவார்கள்."),
    "change_booked": (
        "Your delivery is booked: {when}. Only a person can move a booked delivery, so we have passed this on. "
        "They will write to you here.",
        "Aapki delivery book hai: {when}. Booked delivery ko sirf ek person badal sakta hai, isliye humne yeh aage de "
        "diya hai. Woh aapko yahin likhenge.",
        "आपकी डिलीवरी बुक है: {when}। बुक हो चुकी डिलीवरी को सिर्फ़ एक व्यक्ति बदल सकता है, इसलिए हमने यह आगे दे दिया है। "
        "वे आपको यहीं लिखेंगे।",
        "உங்கள் டெலிவரி பதிவாகியுள்ளது: {when}. பதிவான டெலிவரியை ஒருவரால் மட்டுமே மாற்ற முடியும், அதனால் இதை எங்கள் குழுவிடம் "
        "ஒப்படைத்துள்ளோம். அவர்கள் உங்களுக்கு இங்கேயே எழுதுவார்கள்."),
    "address_saved": (
        "Your new address is saved.", "Aapka naya address save ho gaya hai.", "आपका नया पता सेव हो गया है।",
        "உங்கள் புதிய முகவரி சேமிக்கப்பட்டது."),
    "prepaid_sent": (
        "Your order is changed to online payment. You can pay here: {link}",
        "Aapka order ab online payment par hai. Yahan pay karein: {link}",
        "आपका ऑर्डर अब ऑनलाइन भुगतान पर है। यहाँ भुगतान कीजिए: {link}",
        "உங்கள் ஆர்டர் ஆன்லைன் கட்டணத்திற்கு மாற்றப்பட்டது. இங்கே செலுத்துங்கள்: {link}"),
    "link_after_yes": (
        "The payment link comes here in this chat, right after your YES.",
        "Payment link isi chat mein aayega, aapke YES likhte hi.",
        "पेमेंट लिंक इसी चैट में आएगा, आपके हाँ लिखते ही।",
        "நீங்கள் ஆம் என்று பதில் அனுப்பியதும், கட்டண இணைப்பு இந்த சாட்டிலேயே வரும்."),
    "prepaid_noted": (
        "Your order is changed to online payment.",
        "Aapka order ab online payment par hai.",
        "आपका ऑर्डर अब ऑनलाइन भुगतान पर है।",
        "உங்கள் ஆர்டர் ஆன்லைன் கட்டணத்திற்கு மாற்றப்பட்டது."),
    "pay_link_again": (
        "Here is your payment link: {link}\nIf it does not work, reply DESK and a person will help.",
        "Yeh raha aapka payment link: {link}\nAgar link na chale, to DESK likhein, ek person madad karega.",
        "यह रहा आपका पेमेंट लिंक: {link}\nअगर लिंक न चले, तो DESK लिखिए, एक व्यक्ति मदद करेगा।",
        "இதோ உங்கள் கட்டண இணைப்பு: {link}\nஇணைப்பு வேலை செய்யவில்லை என்றால் DESK என்று பதில் அனுப்புங்கள், ஒருவர் உதவுவார்."),
    "amount_online": (
        "₹{amount}, to pay online with the link we sent. No cash is needed at the door.",
        "₹{amount}, jo hamare bheje link se online dena hai. Delivery par cash ki zaroorat nahi hai.",
        "₹{amount}, जो हमारे भेजे लिंक से ऑनलाइन देने हैं। डिलीवरी पर कैश की ज़रूरत नहीं है।",
        "₹{amount}, நாங்கள் அனுப்பிய இணைப்பு மூலம் ஆன்லைனில் செலுத்த வேண்டும். டெலிவரியின்போது பணம் தேவையில்லை."),
    "paid_online": (
        "Thank you. Your order is on online payment, so no cash is needed at the door. I cannot see payments here, so please keep your receipt.",
        "Dhanyavaad. Aapka order online payment par hai, delivery par cash nahi dena hai. Yahan payment nahi dikhta, "
        "isliye receipt sambhal kar rakhein.",
        "धन्यवाद। आपका ऑर्डर ऑनलाइन भुगतान पर है, डिलीवरी पर कैश नहीं देना है। यहाँ भुगतान नहीं दिखता, इसलिए रसीद संभाल कर रखिए।",
        "நன்றி. உங்கள் ஆர்டர் ஆன்லைன் கட்டணத்தில் உள்ளது, டெலிவரியின்போது பணம் தேவையில்லை. இங்கே கட்டண விவரம் தெரியாது, "
        "எனவே ரசீதை வைத்திருங்கள்."),
    "cash_after_link": (
        "Your order is already on online payment, and it cannot go to cash on delivery again from here. If cash is the only way for you, reply DESK and a person will help.",
        "Aapka order ab online payment par hai, ise yahan se wapas cash par nahi kiya ja sakta. Agar sirf cash de sakte hain, to DESK likhein, "
        "ek person madad karega.",
        "आपका ऑर्डर अब ऑनलाइन भुगतान पर है, इसे यहाँ से वापस कैश पर नहीं किया जा सकता। अगर सिर्फ़ कैश दे सकते हैं, तो DESK लिखिए, "
        "एक व्यक्ति मदद करेगा।",
        "உங்கள் ஆர்டர் இப்போது ஆன்லைன் கட்டணத்தில் உள்ளது, இங்கிருந்து மீண்டும் பணமாக மாற்ற முடியாது. பணமாக மட்டுமே செலுத்த முடியும் "
        "என்றால் DESK என்று பதில் அனுப்புங்கள், ஒருவர் உதவுவார்."),
    "returned": (
        "The parcel will go back to the seller. You don't need to do anything.",
        "Parcel seller ko wapas jayega. Aapko kuch karne ki zaroorat nahi hai.",
        "पार्सल विक्रेता को वापस जाएगा। आपको कुछ करने की ज़रूरत नहीं है।",
        "பார்சல் விற்பனையாளருக்குத் திரும்பிச் செல்லும். நீங்கள் எதுவும் செய்ய வேண்டாம்."),
    "returned_already": (
        "The return of this parcel is already booked.",
        "Is parcel ka return pehle se book hai.",
        "इस पार्सल की वापसी पहले से बुक है।",
        "இந்தப் பார்சலைத் திருப்பி அனுப்புவது ஏற்கனவே பதிவாகிவிட்டது."),
    "ask_confirming": (
        "We have noted this, but the delivery system is slow and has not confirmed it yet. "
        "We will write here as soon as it does. You don't need to do anything.",
        "Humne yeh note kar liya hai, par delivery system slow hai aur abhi confirm nahi hua hai. "
        "Confirm hote hi hum yahin likhenge. Aapko kuch karne ki zaroorat nahi hai.",
        "हमने यह लिख लिया है, पर डिलीवरी सिस्टम धीमा है और अभी पक्का नहीं हुआ है। "
        "पक्का होते ही हम यहीं लिखेंगे। आपको कुछ करने की ज़रूरत नहीं है।",
        "இதைக் குறித்துக்கொண்டோம், ஆனால் டெலிவரி சிஸ்டம் மெதுவாக உள்ளது, இன்னும் உறுதியாகவில்லை. "
        "உறுதியானதும் இங்கேயே எழுதுவோம். நீங்கள் எதுவும் செய்ய வேண்டாம்."),
    "stopped": (
        "Done. We will not message you again.",
        "Ho gaya. Ab hum aapko message nahi karenge.",
        "हो गया। अब हम आपको मैसेज नहीं करेंगे।",
        "சரி. இனி உங்களுக்குச் செய்தி அனுப்ப மாட்டோம்."),
    # --- When something is not possible -----------------------------------------------------------------------
    "unserviceable": (
        "Sorry, we can't deliver to pincode {pincode}. Please check the number, or give an address in another area.",
        "Maaf kijiye, hum pincode {pincode} par delivery nahi kar sakte. Number check karein, ya kisi aur area ka "
        "address dein.",
        "माफ़ कीजिए, हम पिनकोड {pincode} पर डिलीवरी नहीं कर सकते। नंबर जाँचिए, या किसी और इलाके का पता दीजिए।",
        "மன்னிக்கவும், {pincode} என்ற பின்கோடுக்கு எங்களால் டெலிவரி செய்ய முடியாது. எண்ணைச் சரிபாருங்கள், அல்லது வேறு பகுதியின் "
        "முகவரியைத் தாருங்கள்."),
    "bad_pincode": (
        "{pincode} is not a valid pincode.", "{pincode} sahi pincode nahi hai.", "{pincode} सही पिनकोड नहीं है।",
        "{pincode} சரியான பின்கோடு இல்லை."),
    "sunday": (
        "We don't deliver on Sundays. The nearest day is {day}.",
        "Hum Sunday ko delivery nahi karte. Sabse paas ka din {day} hai.",
        "हम रविवार को डिलीवरी नहीं करते। सबसे पास का दिन {day} है।",
        "ஞாயிற்றுக்கிழமை டெலிவரி இல்லை. அருகில் உள்ள நாள் {day}."),
    "too_far": (
        "We can't book that far ahead. The nearest day we have is {day}.",
        "Hum itne aage ki booking nahi kar sakte. Sabse paas ka din {day} hai.",
        "हम इतने आगे की बुकिंग नहीं कर सकते। सबसे पास का दिन {day} है।",
        "அவ்வளவு நாட்களுக்கு முன்பே பதிவு செய்ய முடியாது. அருகில் உள்ள நாள் {day}."),
    "slot_gone": (
        "That time is no longer open, so here is the next one.",
        "Woh samay ab available nahi hai, yeh agla samay hai.",
        "वह समय अब उपलब्ध नहीं है, यह अगला समय है।",
        "அந்த நேரம் இப்போது இல்லை, இது அடுத்த நேரம்."),
    "no_such_hour": (
        "I can't promise that hour. The courier comes in the morning, afternoon or evening.",
        "Us samay ka pakka nahi keh sakte. Courier subah, dopahar ya shaam ko aata hai.",
        "उस समय का पक्का नहीं कह सकते। कूरियर सुबह, दोपहर या शाम को आता है।",
        "அந்த நேரத்தை உறுதியாகச் சொல்ல முடியாது. கூரியர் காலை, மதியம் அல்லது மாலையில் வருவார்."),
    "slot_refused": (
        "The courier can't come at that time.", "Courier us samay nahi aa sakta.", "कूरियर उस समय नहीं आ सकता।",
        "அந்த நேரத்தில் கூரியர் வர முடியாது."),
    "refund_nothing_paid": (
        "This is a cash on delivery order and no payment is marked on it. If you have paid, reply DESK and a person will check.",
        "Yeh cash on delivery order hai aur ismein koi payment darj nahi hai. Agar aapne pay kiya hai, to DESK likhein, ek person check karega.",
        "यह कैश ऑन डिलीवरी ऑर्डर है और इसमें कोई भुगतान दर्ज नहीं है। अगर आपने भुगतान किया है, तो DESK लिखिए, हमारी टीम जाँच करेगी।",
        "இது டெலிவரியின் போது பணம் செலுத்தும் ஆர்டர். இதில் எந்தக் கட்டணமும் பதிவாகவில்லை. நீங்கள் பணம் செலுத்தியிருந்தால் DESK என்று எழுதுங்கள், எங்கள் குழு சரிபார்க்கும்."),
    "refund_not_ours": (
        "We can't promise a refund or a date for it here. Reply DESK and a person will check it for you.",
        "Hum yahan refund ya uski date ka vaada nahi kar sakte. DESK likhein, ek person aapke liye check karega.",
        "हम यहाँ रिफ़ंड या उसकी तारीख़ का वादा नहीं कर सकते। DESK लिखिए, हमारी टीम आपके लिए जाँच करेगी।",
        "பணம் திரும்பக் கிடைக்கும் என்றோ எந்த நாளில் என்றோ இங்கே எங்களால் உறுதி அளிக்க முடியாது. DESK என்று எழுதுங்கள், எங்கள் குழு சரிபார்க்கும்."),
    "no_discount": (
        "Sorry, we can't change the price of this order or promise any money back.",
        "Maaf kijiye, hum is order ki keemat nahi badal sakte aur paise wapas karne ka vaada nahi kar sakte.",
        "माफ़ कीजिए, हम इस ऑर्डर की कीमत नहीं बदल सकते और पैसे वापस करने का वादा नहीं कर सकते।",
        "மன்னிக்கவும், இந்த ஆர்டரின் விலையை மாற்றவோ, பணத்தைத் திருப்பித் தருவதாக உறுதி அளிக்கவோ எங்களால் முடியாது."),
    "redirect": (
        "Sorry, we can only help with this delivery here.",
        "Maaf kijiye, hum yahan sirf is delivery mein madad kar sakte hain.",
        "माफ़ कीजिए, हम यहाँ सिर्फ़ इस डिलीवरी में मदद कर सकते हैं।",
        "மன்னிக்கவும், இங்கே இந்த டெலிவரிக்கு மட்டுமே உதவ முடியும்."),
    "not_understood": (
        "Sorry, we did not understand that.",
        "Maaf kijiye, hum samajh nahi paaye.",
        "माफ़ कीजिए, हम समझ नहीं पाए।",
        "மன்னிக்கவும், எங்களுக்குப் புரியவில்லை."),
    "no_secrets": (
        "Please don't send OTPs or card numbers here. We never need them, and we have hidden yours.",
        "Please yahan OTP ya card number na bhejein. Humein inki zaroorat nahi hoti, aur humne ise chhupa diya hai.",
        "कृपया यहाँ OTP या कार्ड नंबर न भेजिए। हमें इनकी ज़रूरत नहीं होती, और हमने इसे छिपा दिया है।",
        "இங்கே OTP அல்லது கார்டு எண்ணை அனுப்ப வேண்டாம். அவை எங்களுக்குத் தேவையில்லை, நீங்கள் அனுப்பியதை மறைத்துவிட்டோம்."),
    # --- Answers to questions ---------------------------------------------------------------------------------
    "answer_amount": (
        "₹{amount} is due on delivery.", "Delivery par ₹{amount} dena hai.", "डिलीवरी पर ₹{amount} देने हैं।",
        "டெலிவரியின்போது ₹{amount} செலுத்த வேண்டும்."),
    "amount_wrong": (
        "Our record says ₹{amount} is due on delivery. We can't change it here. If it looks wrong, reply DESK and a person will check.",
        "Hamare record mein delivery par ₹{amount} dena hai. Hum ise yahan badal nahi sakte. Galat lage to DESK likhein, ek person check karega.",
        "हमारे रिकॉर्ड में डिलीवरी पर ₹{amount} देने हैं। हम इसे यहाँ बदल नहीं सकते। गलत लगे तो DESK लिखिए, एक व्यक्ति जाँच करेगा।",
        "எங்கள் பதிவின்படி டெலிவரியின்போது ₹{amount} செலுத்த வேண்டும். இதை இங்கே மாற்ற முடியாது. தவறாக இருந்தால் DESK என்று எழுதுங்கள், ஒருவர் சரிபார்ப்பார்."),
    "answer_explain": (
        "In short: the courier could not deliver your parcel ({items}). We can bring it again.",
        "Seedhi baat: courier aapka parcel ({items}) deliver nahi kar paaya. Hum ise dobara la sakte hain.",
        "सीधी बात: कूरियर आपका पार्सल ({items}) नहीं पहुँचा पाया। हम इसे दोबारा ला सकते हैं।",
        "சுருக்கமாக: கூரியரால் உங்கள் பார்சலை ({items}) டெலிவரி செய்ய முடியவில்லை. நாங்கள் மீண்டும் கொண்டு வரலாம்."),
    "language_ok": (
        "Sure, we will write in English.", "Theek hai, ab hum Hinglish mein likhenge.", "ज़रूर, अब हम हिंदी में लिखेंगे।",
        "சரி, இனி தமிழில் எழுதுகிறோம்."),
    "other_language": (
        "Sorry, we can only write in English, Hindi or Tamil here. For another language, reply DESK and a person will help.",
        "Maaf kijiye, yahan hum sirf English, Hindi ya Tamil mein likh sakte hain. Kisi aur bhasha ke liye DESK likhein, ek person madad karega.",
        "माफ़ कीजिए, यहाँ हम सिर्फ़ अंग्रेज़ी, हिंदी या तमिल में लिख सकते हैं। किसी और भाषा के लिए DESK लिखिए, एक व्यक्ति मदद करेगा।",
        "மன்னிக்கவும், இங்கே ஆங்கிலம், இந்தி அல்லது தமிழில் மட்டுமே எழுத முடியும். வேறு மொழிக்கு DESK என்று எழுதுங்கள், ஒருவர் உதவுவார்."),
    "earliest": (
        "That is the earliest we can come.", "Isse pehle hum nahi aa sakte.", "इससे पहले हम नहीं आ सकते।", "இதற்கு முன் எங்களால் வர முடியாது."),
    "answer_paid": (
        "There is nothing to pay on delivery for this order.",
        "Is order mein delivery par kuch nahi dena hai.",
        "इस ऑर्डर में डिलीवरी पर कुछ नहीं देना है।",
        "இந்த ஆர்டருக்கு டெலிவரியின்போது எதுவும் செலுத்த வேண்டியதில்லை."),
    "paid_check": (
        "Our record says ₹{amount} is still due on delivery. If you have already paid, reply DESK and a person will check.",
        "Hamare record mein delivery par ₹{amount} abhi baaki hai. Agar aap pay kar chuke hain, to DESK likhein, ek "
        "person check karega.",
        "हमारे रिकॉर्ड में डिलीवरी पर ₹{amount} अभी बाकी है। अगर आप भुगतान कर चुके हैं, तो DESK लिखिए, एक व्यक्ति जाँच करेगा।",
        "எங்கள் பதிவில் டெலிவரியின்போது ₹{amount} இன்னும் செலுத்த வேண்டியுள்ளது. ஏற்கனவே செலுத்தியிருந்தால் DESK என்று பதில் "
        "அனுப்புங்கள், ஒருவர் சரிபார்ப்பார்."),
    "answer_item": (
        "The parcel is from {brand}: {items}.",
        "Yeh {brand} ka parcel hai: {items}.",
        "यह {brand} का पार्सल है: {items}।",
        "இது {brand} பார்சல்: {items}."),
    "answer_trust": (
        "Good that you ask. This is the automated assistant of the {brand} delivery desk, about your order: {items}. We never ask for an OTP, a PIN or card details in this chat.",
        "Achha kiya aapne poocha. Yeh {brand} delivery desk ka automated assistant hai, aapke order ke baare mein: {items}. Hum is chat mein kabhi OTP, PIN ya card details nahi maangte.",
        "अच्छा किया आपने पूछा। यह {brand} डिलीवरी डेस्क का ऑटोमेटेड असिस्टेंट है, आपके ऑर्डर के बारे में: {items}। हम इस चैट में कभी OTP, PIN या कार्ड की जानकारी नहीं माँगते।",
        "கேட்டது நல்லது. இது {brand} டெலிவரி பிரிவின் தானியங்கி உதவியாளர், உங்கள் ஆர்டர் பற்றி: {items}. இந்த சாட்டில் நாங்கள் ஒருபோதும் OTP, PIN அல்லது கார்டு விவரங்களைக் கேட்க மாட்டோம்."),
    "answer_who": (
        "This is the automated assistant of the {brand} delivery desk. We are writing about a parcel for this number.",
        "Yeh {brand} delivery desk ka automated assistant hai. Is number ke ek parcel ke baare mein hum likh rahe hain.",
        "यह {brand} डिलीवरी डेस्क का ऑटोमेटेड असिस्टेंट है। हम इस नंबर के एक पार्सल के बारे में लिख रहे हैं।",
        "இது {brand} டெலிவரி பிரிவின் தானியங்கி உதவியாளர். இந்த எண்ணுக்கான ஒரு பார்சல் பற்றி எழுதுகிறோம்."),
    "answer_open_box": (
        "We don't know if the box can be opened before you pay. Reply DESK and a person will tell you.",
        "Payment se pehle box khol sakte hain ya nahi, yeh humein pata nahi. DESK likhein, ek person aapko batayega.",
        "भुगतान से पहले बॉक्स खोल सकते हैं या नहीं, यह हमें पता नहीं। DESK लिखिए, एक व्यक्ति आपको बताएगा।",
        "பணம் செலுத்தும் முன் பெட்டியைத் திறக்கலாமா என்று எங்களுக்குத் தெரியாது. DESK என்று பதில் அனுப்புங்கள், ஒருவர் சொல்வார்."),
    "answer_where": (
        "The parcel is with our delivery team. It goes out again on the day you choose.",
        "Parcel hamari delivery team ke paas hai. Jo din aap chunenge, us din yeh dobara niklega.",
        "पार्सल हमारी डिलीवरी टीम के पास है। जो दिन आप चुनेंगे, उस दिन यह दोबारा निकलेगा।",
        "பார்சல் எங்கள் டெலிவரி குழுவிடம் உள்ளது. நீங்கள் தேர்ந்தெடுக்கும் நாளில் மீண்டும் அனுப்பப்படும்."),
    "answer_where_set": (
        "The parcel is with our delivery team.",
        "Parcel hamari delivery team ke paas hai.",
        "पार्सल हमारी डिलीवरी टीम के पास है।",
        "பார்சல் எங்கள் டெலிவரி குழுவிடம் உள்ளது."),
    "answer_how_pay": (
        "You can pay ₹{amount} in cash at the door. Or reply ONLINE and we will send a payment link here.",
        "Aap delivery par ₹{amount} cash de sakte hain. Ya ONLINE likhein, hum yahan payment link bhej denge.",
        "आप डिलीवरी पर ₹{amount} नकद दे सकते हैं। या ONLINE लिखिए, हम यहाँ पेमेंट लिंक भेज देंगे।",
        "டெலிவரியின் போது ₹{amount} பணமாகக் கொடுக்கலாம். அல்லது ONLINE என்று எழுதுங்கள், இங்கே கட்டண இணைப்பை அனுப்புவோம்."),
    "answer_cash": (
        "Yes, cash on delivery is fine. Please keep ₹{amount} ready.",
        "Haan, cash de sakte hain. ₹{amount} ready rakhein.",
        "हाँ, कैश दे सकते हैं। ₹{amount} तैयार रखिए।",
        "ஆம், பணமாகக் கொடுக்கலாம். ₹{amount} தயாராக வைத்திருங்கள்."),
    "answer_desk_when": (
        "They will write to you in this chat. I can't promise a time. Until then nothing changes.",
        "Woh aapko isi chat mein likhenge. Kab tak, yeh main pakka nahi bata sakta. Tab tak kuch nahi badlega.",
        "वे आपको इसी चैट में लिखेंगे। कब तक, यह मैं पक्का नहीं बता सकता। तब तक कुछ नहीं बदलेगा।",
        "அவர்கள் இந்த சாட்டிலேயே எழுதுவார்கள். எப்போது என்று உறுதியாகச் சொல்ல முடியாது. அதுவரை எதுவும் மாறாது."),
    "answer_change": (
        "Please keep ₹{amount} ready. We don't know if the rider has change.",
        "₹{amount} ready rakhein. Rider ke paas change hoga ya nahi, yeh humein pata nahi.",
        "₹{amount} तैयार रखिए। राइडर के पास छुट्टे होंगे या नहीं, यह हमें पता नहीं।",
        "₹{amount} தயாராக வைத்திருங்கள். ரைடரிடம் சில்லறை இருக்குமா என்று எங்களுக்குத் தெரியாது."),
    "answer_hour": (
        "We can only book a part of the day, not an exact time.",
        "Hum sirf din ka hissa book kar sakte hain, exact time nahi.",
        "हम सिर्फ़ दिन का हिस्सा बुक कर सकते हैं, ठीक समय नहीं।",
        "நாளின் ஒரு பகுதியை மட்டுமே பதிவு செய்ய முடியும், சரியான நேரத்தை அல்ல."),
    "answer_other_rider": (
        "The courier company decides who brings it, so we can't promise another rider. If there was a problem with the rider, tell us here and a person will look into it.",
        "Kaun aayega, yeh courier company tay karti hai, isliye dusre rider ka vaada nahi kar sakte. Rider se koi dikkat hui ho to yahin likhein, ek person dekhega.",
        "कौन आएगा, यह कूरियर कंपनी तय करती है, इसलिए दूसरे राइडर का वादा नहीं कर सकते। राइडर से कोई परेशानी हुई हो तो यहीं लिखिए, एक व्यक्ति देखेगा।",
        "யார் வருவார் என்பதை கூரியர் நிறுவனம் முடிவு செய்யும், அதனால் வேறு ரைடரை உறுதி சொல்ல முடியாது. ரைடரால் பிரச்சனை இருந்தால் இங்கே எழுதுங்கள், ஒருவர் பார்ப்பார்."),
    "answer_rider": (
        "We don't have the rider's name or number here.", "Rider ka naam ya number hamare paas nahi hai.",
        "राइडर का नाम या नंबर हमारे पास नहीं है।", "ரைடரின் பெயரோ எண்ணோ எங்களிடம் இல்லை."),
    "answer_door_upi": (
        "We can't say here if the rider can take UPI or a card. Please keep the cash ready, or reply ONLINE to pay before the visit.",
        "Rider UPI ya card le payega ya nahi, yeh hum yahan nahi bata sakte. Cash ready rakhein, ya delivery se pehle pay karne ke liye ONLINE likhein.",
        "राइडर UPI या कार्ड ले पाएगा या नहीं, यह हम यहाँ नहीं बता सकते। नकद तैयार रखें, या डिलीवरी से पहले भुगतान के लिए ONLINE लिखें।",
        "ரைடரால் UPI அல்லது கார்டு வாங்க முடியுமா என்று இங்கே சொல்ல முடியாது. பணத்தை தயாராக வைத்திருங்கள், அல்லது டெலிவரிக்கு முன்பே செலுத்த ONLINE என்று அனுப்புங்கள்."),
    "answer_call_time": (
        "We can't promise a call or its time. Everything can be settled here in this chat.",
        "Call kab aayega, yeh hum pakka nahi bata sakte. Sab kuch isi chat mein ho sakta hai.",
        "कॉल कब आएगा, यह हम पक्का नहीं बता सकते। सब कुछ इसी चैट में हो सकता है।",
        "அழைப்பு எப்போது வரும் என்று உறுதியாகச் சொல்ல முடியாது. எல்லாவற்றையும் இந்த சாட்டிலேயே முடிக்கலாம்."),
    "answer_not_saved": (
        "Not yet. We save it once you reply YES.",
        "Abhi nahi. Aapke HAAN likhne par save hoga.",
        "अभी नहीं। आपके हाँ लिखने पर सेव होगा।",
        "இன்னும் இல்லை. நீங்கள் ஆம் என்று அனுப்பியதும் சேமிப்போம்."),
    "answer_how_got": (
        "Your number and address came with your {brand} order. We use them only to bring you this parcel.",
        "Aapka number aur address aapke {brand} order ke saath aaye hain. Hum inhe sirf yeh parcel pahunchane ke liye use karte hain.",
        "आपका नंबर और पता आपके {brand} ऑर्डर के साथ आए हैं। हम इन्हें सिर्फ़ यह पार्सल पहुँचाने के लिए इस्तेमाल करते हैं।",
        "உங்கள் எண்ணும் முகவரியும் {brand} ஆர்டருடன் வந்தவை. இந்த பார்சலைக் கொண்டு வர மட்டுமே பயன்படுத்துகிறோம்."),
    "answer_leave_out": (
        "We can't promise that the courier leaves it without a person. Someone should be there to take it: you, a neighbour or a guard.",
        "Courier parcel ko bina kisi ko diye chhod dega, yeh hum pakka nahi keh sakte. Lene ke liye koi hona chahiye: aap, padosi ya guard.",
        "कूरियर पार्सल को बिना किसी को दिए छोड़ देगा, यह हम पक्का नहीं कह सकते। लेने के लिए कोई होना चाहिए: आप, पड़ोसी या गार्ड।",
        "யாரும் இல்லாமல் கூரியர் பார்சலை வைத்துவிட்டுச் செல்வார் என்று உறுதி சொல்ல முடியாது. வாங்க ஒருவர் இருக்க வேண்டும்: நீங்கள், பக்கத்து வீட்டார் அல்லது காவலாளி."),
    "answer_nothing_more": (
        "No, nothing more is needed from you.",
        "Nahi, aapko aur kuch nahi karna hai.",
        "नहीं, आपको और कुछ नहीं करना है।",
        "இல்லை, நீங்கள் வேறு எதுவும் செய்ய வேண்டாம்."),
    "answer_split": (
        "Sorry, the amount cannot be paid in parts. You can pay all of it online now, or all of it in cash when the parcel comes.",
        "Maaf kijiye, paisa hisson mein nahi diya ja sakta. Aap poora abhi online de sakte hain, ya parcel aane par poora cash.",
        "माफ़ कीजिए, रकम हिस्सों में नहीं दी जा सकती। आप पूरी रकम अभी ऑनलाइन दे सकते हैं, या पार्सल आने पर पूरी नकद।",
        "மன்னிக்கவும், தொகையைப் பகுதியாகக் கட்ட முடியாது. முழுத் தொகையையும் இப்போது ஆன்லைனில் கட்டலாம், அல்லது பார்சல் வரும்போது முழுவதும் பணமாகக் கொடுக்கலாம்."),
    "answer_next_time": (
        "If nobody can take the parcel, it may go back to the seller. If your plans change, write to us here before the delivery.",
        "Agar koi parcel nahi le paya, to woh seller ke paas wapas ja sakta hai. Plan badle to delivery se pehle yahin likh dein.",
        "अगर कोई पार्सल नहीं ले पाया, तो वह विक्रेता के पास वापस जा सकता है। योजना बदले तो डिलीवरी से पहले यहीं लिख दीजिए।",
        "யாரும் பார்சலை வாங்க முடியாவிட்டால், அது விற்பனையாளருக்குத் திரும்பிப் போகலாம். திட்டம் மாறினால், டெலிவரிக்கு முன் இங்கேயே எழுதுங்கள்."),
    "answer_no_reply": (
        "If we don't agree on a day, the parcel may go back to the seller.",
        "Agar koi din tay nahi hua, to parcel seller ke paas wapas ja sakta hai.",
        "अगर कोई दिन तय नहीं हुआ, तो पार्सल विक्रेता के पास वापस जा सकता है।",
        "எந்த நாளும் முடிவாகாவிட்டால், பார்சல் விற்பனையாளருக்குத் திரும்பிப் போகலாம்."),
    "answer_pickup": (
        "We can't arrange a pickup here. Reply DESK and a person will tell you if it is possible.",
        "Pickup hum yahan tay nahi kar sakte. DESK likhein, ek person batayega ki yeh ho sakta hai ya nahi.",
        "पिकअप हम यहाँ तय नहीं कर सकते। DESK लिखिए, हमारी टीम बताएगी कि यह हो सकता है या नहीं।",
        "நேரில் வந்து வாங்குவதை இங்கே ஏற்பாடு செய்ய முடியாது. DESK என்று எழுதுங்கள், அது முடியுமா என்று எங்கள் குழு சொல்லும்."),
    "answer_new_phone": (
        "We can't change the phone number here. Reply DESK and a person will help you.",
        "Phone number hum yahan nahi badal sakte. DESK likhein, ek person aapki madad karega.",
        "फ़ोन नंबर हम यहाँ नहीं बदल सकते। DESK लिखिए, हमारी टीम आपकी मदद करेगी।",
        "தொலைபேசி எண்ணை இங்கே மாற்ற முடியாது. DESK என்று எழுதுங்கள், எங்கள் குழு உதவும்."),
    "answer_slots": (
        "We come in the morning, afternoon or evening. We can't give an exact time.",
        "Hum subah, dopahar ya shaam ko aate hain. Exact time nahi bata sakte.",
        "हम सुबह, दोपहर या शाम को आते हैं। ठीक समय नहीं बता सकते।",
        "நாங்கள் காலை, மதியம் அல்லது மாலையில் வருவோம். சரியான நேரத்தைச் சொல்ல முடியாது."),
    "answer_fixed": (
        "No visit is booked yet. We book one only after you say yes to it.",
        "Abhi koi delivery book nahi hui hai. Aapke haan kehne ke baad hi hum book karte hain.",
        "अभी कोई डिलीवरी बुक नहीं हुई है। आपके हाँ कहने के बाद ही हम बुक करते हैं।",
        "இன்னும் எந்த டெலிவரியும் பதிவாகவில்லை. நீங்கள் சரி என்று சொன்ன பிறகுதான் பதிவு செய்வோம்."),
    "answer_returned": (
        "No, the parcel is still with us. We send it back only after you say yes to that.",
        "Nahi, parcel abhi hamare paas hai. Aapke haan kehne ke baad hi hum use wapas bhejte hain.",
        "नहीं, पार्सल अभी हमारे पास है। आपके हाँ कहने के बाद ही हम उसे वापस भेजते हैं।",
        "இல்லை, பார்சல் இன்னும் எங்களிடம்தான் உள்ளது. நீங்கள் சரி என்று சொன்ன பிறகுதான் அதைத் திருப்பி அனுப்புவோம்."),
    "answer_change_later": (
        "Once a day is booked, a person has to change it for you. So please choose a day that suits you.",
        "Ek baar din book ho gaya, to use badalne ke liye humari team se baat karni hogi. Isliye wahi din chunein jo aapko theek lage.",
        "एक बार दिन बुक हो गया, तो उसे बदलने के लिए हमारी टीम से बात करनी होगी। इसलिए वही दिन चुनिए जो आपको ठीक लगे।",
        "ஒரு நாள் பதிவான பிறகு, அதை மாற்ற எங்கள் குழுவிடம் பேச வேண்டும். அதனால் உங்களுக்கு வசதியான நாளைத் தேர்ந்தெடுங்கள்."),
    "answer_change_booked": (
        "To change the booked day, reply DESK and a person will help you.",
        "Book kiya hua din badalna ho, to DESK likhein, ek person aapki madad karega.",
        "बुक किया हुआ दिन बदलना हो, तो DESK लिखिए, हमारी टीम आपकी मदद करेगी।",
        "பதிவான நாளை மாற்ற வேண்டுமென்றால், DESK என்று எழுதுங்கள், எங்கள் குழு உதவும்."),
    "answer_courier": (
        "Dellivery delivers this parcel for {brand}.",
        "Yeh parcel {brand} ke liye Dellivery deliver karta hai.",
        "यह पार्सल {brand} के लिए Dellivery डिलीवर करता है।",
        "இந்தப் பார்சலை {brand} நிறுவனத்துக்காக Dellivery டெலிவரி செய்கிறது."),
    "answer_reminder": (
        "We don't send a reminder on the delivery day, so please note the day you choose.",
        "Delivery ke din hum reminder nahi bhejte, isliye jo din aap chunein use yaad rakhein.",
        "डिलीवरी के दिन हम रिमाइंडर नहीं भेजते, इसलिए जो दिन आप चुनें उसे याद रखिए।",
        "டெலிவரி நாளில் நாங்கள் நினைவூட்டல் அனுப்புவதில்லை, அதனால் நீங்கள் தேர்ந்தெடுக்கும் நாளைக் குறித்துக் கொள்ளுங்கள்."),
    "answer_no_money": (
        "No problem. You can pay online instead: reply ONLINE. Or choose a day when the cash is ready.",
        "Koi baat nahi. Aap online pay kar sakte hain: ONLINE likhein. Ya woh din batayein jab cash ready ho.",
        "कोई बात नहीं। आप ऑनलाइन भुगतान कर सकते हैं: ONLINE लिखिए। या वह दिन बताइए जब नकद तैयार हो।",
        "பரவாயில்லை. ஆன்லைனில் பணம் செலுத்தலாம்: ONLINE என்று எழுதுங்கள். அல்லது பணம் தயாராக இருக்கும் நாளைச் சொல்லுங்கள்."),
    "answer_no_money_day": (
        "No problem. Choose a day when the cash is ready.", "Koi baat nahi. Woh din batayein jab cash ready ho.",
        "कोई बात नहीं। वह दिन बताइए जब नकद तैयार हो।", "பரவாயில்லை. பணம் தயாராக இருக்கும் நாளைச் சொல்லுங்கள்."),
    "answer_tracking": (
        "The tracking number ends in {tail}. We can't send a tracking link here.",
        "Tracking number ke aakhri char akshar {tail} hain. Tracking link hum yahan nahi bhej sakte.",
        "ट्रैकिंग नंबर के आख़िरी चार अक्षर {tail} हैं। ट्रैकिंग लिंक हम यहाँ नहीं भेज सकते।",
        "டிராக்கிங் எண்ணின் கடைசி நான்கு எழுத்துகள் {tail}. டிராக்கிங் லிங்க்கை இங்கே அனுப்ப முடியாது."),
    "answer_saved_address": (
        "The courier has this address: {address}. If it is right, reply SAME ADDRESS. If not, send the full address with the pincode.",
        "Courier ke paas yeh address hai: {address}. Sahi hai to SAME ADDRESS likhein. Nahi to pincode ke saath poora address bhejein.",
        "कूरियर के पास यह पता है: {address}. सही है तो \"पता सही है\" लिखिए। नहीं तो पिनकोड के साथ पूरा पता भेजिए।",
        "கூரியரிடம் உள்ள முகவரி: {address}. சரியாக இருந்தால் \"முகவரி சரி\" என்று எழுதுங்கள். இல்லையென்றால் பின்கோடுடன் முழு முகவரியை அனுப்புங்கள்."),
    "address_is_saved": (
        "This address is saved: {address}. If it should be another one, send the full address with the pincode.",
        "Yeh address save hai: {address}. Koi aur address chahiye to pincode ke saath poora address bhejein.",
        "यह पता सेव है: {address}. कोई और पता चाहिए तो पिनकोड के साथ पूरा पता भेजिए।",
        "இந்த முகவரி சேமிக்கப்பட்டுள்ளது: {address}. வேறு முகவரி வேண்டுமென்றால் பின்கோடுடன் முழு முகவரியை அனுப்புங்கள்."),
    "answer_location": (
        "We can't open a map or a location here. Please write the address in words.",
        "Hum yahan map ya location nahi khol sakte. Address likh kar bhejein.",
        "हम यहाँ मैप या लोकेशन नहीं खोल सकते। पता लिखकर भेजिए।",
        "இங்கே மேப் அல்லது லொகேஷனைத் திறக்க முடியாது. முகவரியை எழுதி அனுப்புங்கள்."),
    "answer_which_address": (
        "To protect your privacy, we don't write the address here. If it has changed, send the full new address with the pincode.",
        "Aapki privacy ke liye hum address yahan nahi likhte. Agar address badal gaya hai, to pincode ke saath poora naya address bhejein.",
        "आपकी निजता के लिए हम पता यहाँ नहीं लिखते। अगर पता बदल गया है, तो पिनकोड के साथ पूरा नया पता भेजिए।",
        "உங்கள் தனியுரிமைக்காக முகவரியை இங்கே எழுதுவதில்லை. முகவரி மாறியிருந்தால், பின்கோடுடன் முழு புதிய முகவரியை அனுப்புங்கள்."),
    "answer_other": (
        "We can't answer that here. Reply DESK and a person will write to you.",
        "Iska jawab hum yahan nahi de sakte. DESK likhein, ek person aapko likhega.",
        "इसका जवाब हम यहाँ नहीं दे सकते। DESK लिखिए, एक व्यक्ति आपको लिखेगा।",
        "இதற்கு இங்கே பதில் சொல்ல முடியாது. DESK என்று பதில் அனுப்புங்கள், ஒருவர் உங்களுக்கு எழுதுவார்."),
    "missing": (
        "Sorry about that. You should have the parcel, and you don't. A person on our team will check this with the courier and write to you here.",
        "Iske liye maaf kijiye. Parcel aapke paas hona chahiye tha, par nahi hai. Hamari team ka ek person courier se check karke aapko yahin likhega.",
        "इसके लिए माफ़ कीजिए। पार्सल आपके पास होना चाहिए था, पर नहीं है। हमारी टीम का एक व्यक्ति कूरियर से जाँच करके आपको यहीं लिखेगा।",
        "இதற்கு மன்னிக்கவும். பார்சல் உங்களிடம் இருக்க வேண்டும், ஆனால் இல்லை. எங்கள் குழுவில் ஒருவர் கூரியரிடம் சரிபார்த்து உங்களுக்கு இங்கேயே எழுதுவார்."),
    "extra_money": (
        "Sorry about that. Please don't pay the rider anything on top of the order amount. We have noted this for our team.",
        "Iske liye maaf kijiye. Order ki keemat ke upar rider ko kuch bhi mat dijiye. Humne yeh apni team ke liye note kar liya hai.",
        "इसके लिए माफ़ कीजिए। ऑर्डर की कीमत के ऊपर राइडर को कुछ भी मत दीजिए। हमने यह अपनी टीम के लिए दर्ज कर लिया है।",
        "இதற்கு மன்னிக்கவும். ஆர்டர் தொகைக்கு மேல் ரைடருக்கு எதுவும் கொடுக்க வேண்டாம். இதை எங்கள் குழுவுக்காகக் குறித்துக்கொண்டோம்."),
    "complaint": (
        "We have noted your complaint for our team.", "Aapki shikayat humne apni team ke liye note kar li hai.",
        "आपकी शिकायत हमने अपनी टीम के लिए नोट कर ली है।", "உங்கள் புகாரை எங்கள் குழுவுக்காகக் குறித்துக்கொண்டோம்."),
    "rude": (
        "Sorry about that. Nobody should speak to you like that. We have noted it for our team.",
        "Iske liye maaf kijiye. Aapse aise baat nahi honi chahiye thi. Humne yeh apni team ke liye note kar liya hai.",
        "इसके लिए माफ़ कीजिए। आपसे ऐसे बात नहीं होनी चाहिए थी। हमने यह अपनी टीम के लिए दर्ज कर लिया है।",
        "இதற்கு மன்னிக்கவும். உங்களிடம் அப்படிப் பேசியிருக்கக் கூடாது. இதை எங்கள் குழுவுக்காகக் குறித்துக்கொண்டோம்."),
    "collect": (
        "Sorry about that. You don't have to collect the parcel yourself. The courier brings it to your address.",
        "Iske liye maaf kijiye. Aapko parcel khud lene jaane ki zaroorat nahi hai. Courier use aapke address par laata hai.",
        "इसके लिए माफ़ कीजिए। आपको पार्सल ख़ुद लेने जाने की ज़रूरत नहीं है। कूरियर उसे आपके पते पर लाता है।",
        "இதற்கு மன்னிக்கவும். பார்சலை நீங்களே சென்று வாங்க வேண்டியதில்லை. கூரியர் அதை உங்கள் முகவரிக்குக் கொண்டு வருவார்."),
    "sorry_trouble": (
        "We are sorry for the trouble this has caused you.", "Aapko jo pareshani hui, uske liye maaf kijiye.",
        "आपको जो परेशानी हुई, उसके लिए माफ़ कीजिए।", "உங்களுக்கு ஏற்பட்ட சிரமத்திற்கு மன்னிக்கவும்."),
    "sorry_loss": (
        "We are very sorry for your loss.", "Aapke dukh mein hum aapke saath hain.",
        "आपके दुख में हम आपके साथ हैं।", "உங்கள் இழப்புக்கு எங்கள் ஆழ்ந்த இரங்கல்."),
    "condolence": (
        "We are very sorry for your loss. We won't ask you anything more about this parcel for now. A person on our team will look after it, and you can write here at any time.",
        "Aapke dukh mein hum aapke saath hain. Abhi hum is parcel ke baare mein aur kuch nahi poochhenge. Hamari team ka ek person ise dekhega, aur aap kabhi bhi yahin likh sakte hain.",
        "आपके दुख में हम आपके साथ हैं। अभी हम इस पार्सल के बारे में और कुछ नहीं पूछेंगे। हमारी टीम का एक व्यक्ति इसे देखेगा, और आप कभी भी यहीं लिख सकते हैं।",
        "உங்கள் இழப்புக்கு எங்கள் ஆழ்ந்த இரங்கல். இப்போது இந்த பார்சலைப் பற்றி வேறு எதுவும் கேட்க மாட்டோம். எங்கள் குழுவில் ஒருவர் இதைக் கவனித்துக்கொள்வார், நீங்கள் எப்போது வேண்டுமானாலும் இங்கேயே எழுதலாம்."),
    "away": (
        "The last day we can book is {day}. If someone else can take the parcel by then, write the day here. A person on our team will also look at this.",
        "Hum zyada se zyada {day} tak ki booking kar sakte hain. Agar tab tak koi aur parcel le sakta hai, to din yahin likh dein. Hamari team ka ek person bhi ise dekhega.",
        "हम ज़्यादा से ज़्यादा {day} तक की बुकिंग कर सकते हैं। अगर तब तक कोई और पार्सल ले सकता है, तो दिन यहीं लिख दीजिए। हमारी टीम का एक व्यक्ति भी इसे देखेगा।",
        "அதிகபட்சம் {day} வரை மட்டுமே பதிவு செய்ய முடியும். அதற்குள் வேறு யாராவது பார்சலை வாங்க முடிந்தால், நாளை இங்கேயே எழுதுங்கள். எங்கள் குழுவில் ஒருவரும் இதைப் பார்ப்பார்."),
    "nobody_came": (
        "Sorry about that. The courier's note says something else, so we have marked this to be checked.",
        "Iske liye maaf kijiye. Courier ke note mein kuch aur likha hai, isliye humne ise check ke liye mark kiya hai.",
        "इसके लिए माफ़ कीजिए। कूरियर के नोट में कुछ और लिखा है, इसलिए हमने इसे जाँच के लिए दर्ज किया है।",
        "இதற்கு மன்னிக்கவும். கூரியரின் குறிப்பில் வேறு விதமாக உள்ளது, அதனால் இதைச் சரிபார்க்கக் குறித்துள்ளோம்."),
    "missed_ok": (
        "No problem, we can come again.", "Koi baat nahi, hum dobara aa sakte hain.", "कोई बात नहीं, हम दोबारा आ सकते हैं।",
        "பரவாயில்லை, நாங்கள் மீண்டும் வர முடியும்."),
    "hello_again": ("Hello!", "Namaste!", "नमस्ते!", "வணக்கம்!"),
    # --- Small replies ----------------------------------------------------------------------------------------
    "kept": (
        "OK, we will not send the parcel back.", "Theek hai, parcel wapas nahi bheja jayega.",
        "ठीक है, पार्सल वापस नहीं भेजा जाएगा।", "சரி, பார்சல் திருப்பி அனுப்பப்படாது."),
    "go_on": (
        "Sure, what should we change?", "Zaroor, kya badalna hai?", "ज़रूर, क्या बदलना है?", "சரி, எதை மாற்ற வேண்டும்?"),
    "date_first": (
        "The day and the date you wrote do not match, so please check this.",
        "Din aur tareekh mel nahi khate, isliye ise dhyan se dekh lein.",
        "दिन और तारीख मेल नहीं खाते, इसलिए इसे ध्यान से देख लीजिए।",
        "நீங்கள் எழுதிய கிழமையும் தேதியும் பொருந்தவில்லை, எனவே இதைச் சரிபார்க்கவும்."),
    "nothing_changed": (
        "OK, nothing has been changed.", "Theek hai, kuch badla nahi gaya hai.", "ठीक है, कुछ बदला नहीं गया है।",
        "சரி, எதுவும் மாற்றப்படவில்லை."),
    "not_then": (
        "OK, we will not come at that time.", "Theek hai, us samay nahi aayenge.", "ठीक है, उस समय नहीं आएँगे।",
        "சரி, அந்த நேரத்தில் வர மாட்டோம்."),
    "later_ok": (
        "No problem. Write here when you know. We can come on {days}.",
        "Koi baat nahi. Jab pata ho, yahin likh dein. Hum {days} ko aa sakte hain.",
        "कोई बात नहीं। जब पता हो, यहीं लिख दीजिए। हम {days} को आ सकते हैं।",
        "பரவாயில்லை. தெரிந்ததும் இங்கேயே எழுதுங்கள். {days} ஆகிய நாட்களில் வர முடியும்."),
    "welcome": ("You're welcome.", "Aapka swagat hai.", "आपका स्वागत है।", "நன்றி."),
    "abuse_close": (
        "We understand that you are upset, and we will leave it here. If you want help with this parcel, reply DESK and a "
        "person will write to you.",
        "Hum samajhte hain ki aap pareshan hain, isliye hum yahin rukte hain. Is parcel mein madad chahiye to DESK "
        "likhein, ek person aapko likhega.",
        "हम समझते हैं कि आप परेशान हैं, इसलिए हम यहीं रुकते हैं। इस पार्सल में मदद चाहिए तो DESK लिखिए, एक व्यक्ति आपको लिखेगा।",
        "உங்கள் வருத்தம் எங்களுக்குப் புரிகிறது, இத்துடன் நிறுத்திக்கொள்கிறோம். இந்தப் பார்சலுக்கு உதவி வேண்டும் என்றால் DESK என்று பதில் "
        "அனுப்புங்கள், ஒருவர் உங்களுக்கு எழுதுவார்."),
    # --- Over to a person -------------------------------------------------------------------------------------
    "desk": (
        "We are passing this to a person on our team. They will write to you here.",
        "Yeh hum apni team ke ek person ko de rahe hain. Woh aapko yahin likhenge.",
        "यह हम अपनी टीम के एक व्यक्ति को दे रहे हैं। वे आपको यहीं लिखेंगे।",
        "இதை எங்கள் குழுவில் ஒருவரிடம் ஒப்படைக்கிறோம். அவர் உங்களுக்கு இங்கேயே எழுதுவார்."),
    "failed": (
        "The delivery system did not accept this change. A person on our team will check it and write to you here.",
        "Delivery system ne yeh change accept nahi kiya. Hamari team ka ek person ise check karke aapko yahin likhega.",
        "डिलीवरी सिस्टम ने यह बदलाव स्वीकार नहीं किया। हमारी टीम का एक व्यक्ति इसे जाँचकर आपको यहीं लिखेगा।",
        "டெலிவரி சிஸ்டம் இந்த மாற்றத்தை ஏற்கவில்லை. எங்கள் குழுவில் ஒருவர் சரிபார்த்து உங்களுக்கு இங்கேயே எழுதுவார்."),
    "wrong_number": (
        "Sorry for the trouble. A person on our team will check this number. You don't need to do anything.",
        "Pareshani ke liye maaf kijiye. Hamari team ka ek person yeh number check karega. Aapko kuch karne ki zaroorat "
        "nahi hai.",
        "परेशानी के लिए माफ़ कीजिए। हमारी टीम का एक व्यक्ति यह नंबर जाँचेगा। आपको कुछ करने की ज़रूरत नहीं है।",
        "சிரமத்திற்கு மன்னிக்கவும். எங்கள் குழுவில் ஒருவர் இந்த எண்ணைச் சரிபார்ப்பார். நீங்கள் எதுவும் செய்ய வேண்டாம்."),
    "other_parcel": (
        "This chat is only about the parcel ending {tail}, so nothing was changed. A person on our team will look at the "
        "other parcel and write to you here.",
        "Yeh chat sirf us parcel ke baare mein hai jiske aakhri ank {tail} hain, isliye kuch badla nahi gaya. Doosra "
        "parcel hamari team ka ek person dekhega aur aapko yahin likhega.",
        "यह चैट सिर्फ़ उस पार्सल के बारे में है जिसके आख़िरी अंक {tail} हैं, इसलिए कुछ बदला नहीं गया। दूसरा पार्सल हमारी टीम का एक "
        "व्यक्ति देखेगा और आपको यहीं लिखेगा।",
        "இந்த சாட் {tail} என்று முடியும் பார்சலுக்கு மட்டுமே, அதனால் எதுவும் மாற்றப்படவில்லை. மற்ற பார்சலை எங்கள் குழுவில் ஒருவர் பார்த்து "
        "உங்களுக்கு இங்கேயே எழுதுவார்."),
}

# --- Ready-made replies for a person on the desk: a label, then the four languages. They can change them before sending ---
DESK_REPLIES = {
    "I am looking into it": (
        "Hello, this is the delivery team. We have read your messages and are looking into it now.",
        "Namaste, hum delivery team se hain. Aapke messages padh liye hain, abhi dekh rahe hain.",
        "नमस्ते, हम डिलीवरी टीम से हैं। आपके मैसेज पढ़ लिए हैं, अभी देख रहे हैं।",
        "வணக்கம், நாங்கள் டெலிவரி குழு. உங்கள் செய்திகளைப் படித்தோம், இப்போது பார்க்கிறோம்."),
    "Ask for a day": (
        "Which day suits you, and should we come in the morning, afternoon or evening?",
        "Kaunsa din theek rahega, aur subah, dopahar ya shaam?",
        "कौन सा दिन ठीक रहेगा, और सुबह, दोपहर या शाम?",
        "எந்த நாள் வசதி, காலையா, மதியமா, மாலையா?"),
    "Ask for a landmark": (
        "Could you tell us a landmark near your home, so that the rider finds it easily?",
        "Ghar ke paas ka koi landmark bata dijiye, taaki rider ko aasani ho.",
        "घर के पास का कोई लैंडमार्क बता दीजिए, ताकि राइडर को आसानी हो।",
        "வீட்டுக்கு அருகில் உள்ள ஒரு அடையாளத்தைச் சொல்லுங்கள், டெலிவரி செய்பவருக்கு எளிதாக இருக்கும்."),
    "Say sorry": (
        "We are sorry for the trouble. We have noted what happened and will check it with the courier.",
        "Pareshani ke liye maaf kijiye. Humne note kar liya hai aur courier se check karenge.",
        "परेशानी के लिए माफ़ कीजिए। हमने नोट कर लिया है और कूरियर से पता करेंगे।",
        "சிரமத்துக்கு மன்னிக்கவும். நடந்ததைக் குறித்துக்கொண்டோம், கூரியரிடம் விசாரிப்போம்."),
    "Anything else?": (
        "Is there anything else we can help you with?",
        "Kya hum aapki aur koi madad kar sakte hain?",
        "क्या हम आपकी और कोई मदद कर सकते हैं?",
        "வேறு ஏதாவது உதவி வேண்டுமா?"),
}
