"""Every word the voice call says, in English, Hindi and Tamil. Both phones (browser and Twilio) use this."""
from datetime import date

LOCALE = {"en": "en-IN", "hi": "hi-IN", "ta": "ta-IN"}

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
DAY = {"en": "{weekday}, {day} {month}", "hi": "{weekday}, {day} {month}", "ta": "{weekday}, {month} {day}"}
SLOT = {
    "en": {"morning": "morning", "afternoon": "afternoon", "evening": "evening"},
    "hi": {"morning": "सुबह", "afternoon": "दोपहर", "evening": "शाम"},
    "ta": {"morning": "காலை", "afternoon": "மதியம்", "evening": "மாலை"},
}

LINES = {
    "en": {
        "intro": "Hello. This is an automated call from the delivery desk for {brand}.",
        "failed": "We could not deliver your parcel.",
        "offer": "Press {digit} for delivery on {when}.",
        "rest": "Press 3 to talk to a person. Press 9 to stop all messages and calls.",
        "again": "Sorry, we did not get that.",
        "goodbye": "We did not get a choice. You can reply in the chat at any time. Goodbye.",
        "booked": "Your delivery is booked for {when}. Goodbye.",
        "confirming": "We have noted your choice. We will send you a message once it is confirmed. Goodbye.",
        "desk": "A person from our team will contact you. Goodbye.",
        "opted_out": "We will not send you any more messages or calls. Goodbye.",
        "unknown": "We could not confirm that just now. Please check the chat for a message. Goodbye.",
        "done": "There is nothing to change on this call. Please check the chat. Goodbye.",
        "key_slot": "{when}", "key_person": "Talk to a person", "key_stop": "Stop messages and calls",
    },
    "hi": {
        "intro": "नमस्ते। यह {brand} के डिलीवरी डेस्क से एक स्वचालित कॉल है।",
        "failed": "हम आपका पार्सल डिलीवर नहीं कर पाए।",
        "offer": "{when} को डिलीवरी के लिए {digit} दबाएँ।",
        "rest": "किसी व्यक्ति से बात करने के लिए 3 दबाएँ। सभी मैसेज और कॉल बंद करने के लिए 9 दबाएँ।",
        "again": "माफ़ कीजिए, हमें आपका जवाब नहीं मिला।",
        "goodbye": "हमें कोई विकल्प नहीं मिला। आप कभी भी चैट में जवाब दे सकते हैं। नमस्ते।",
        "booked": "आपकी डिलीवरी {when} के लिए बुक हो गई है। नमस्ते।",
        "confirming": "हमने आपकी पसंद लिख ली है। पक्का होने पर हम आपको मैसेज भेजेंगे। नमस्ते।",
        "desk": "हमारी टीम का एक व्यक्ति आपसे संपर्क करेगा। नमस्ते।",
        "opted_out": "अब हम आपको कोई मैसेज या कॉल नहीं करेंगे। नमस्ते।",
        "unknown": "हम अभी इसे पक्का नहीं कर पाए। कृपया चैट में हमारा मैसेज देखें। नमस्ते।",
        "done": "इस कॉल पर बदलने के लिए कुछ नहीं है। कृपया चैट देखें। नमस्ते।",
        "key_slot": "{when}", "key_person": "किसी व्यक्ति से बात करें", "key_stop": "मैसेज और कॉल बंद करें",
    },
    "ta": {
        "intro": "வணக்கம். இது {brand} டெலிவரி பிரிவில் இருந்து வரும் தானியங்கி அழைப்பு.",
        "failed": "உங்கள் பார்சலை டெலிவரி செய்ய முடியவில்லை.",
        "offer": "{when} டெலிவரிக்கு {digit} ஐ அழுத்தவும்.",
        "rest": "ஒருவரிடம் பேச 3 ஐ அழுத்தவும். எல்லா செய்திகளையும் அழைப்புகளையும் நிறுத்த 9 ஐ அழுத்தவும்.",
        "again": "மன்னிக்கவும், உங்கள் பதில் கிடைக்கவில்லை.",
        "goodbye": "எந்தத் தேர்வும் கிடைக்கவில்லை. நீங்கள் எப்போது வேண்டுமானாலும் சாட்டில் பதில் அளிக்கலாம். வணக்கம்.",
        "booked": "உங்கள் டெலிவரி {when} அன்று பதிவு செய்யப்பட்டது. வணக்கம்.",
        "confirming": "உங்கள் விருப்பத்தைக் குறித்துக்கொண்டோம். உறுதியானதும் உங்களுக்குச் செய்தி அனுப்புவோம். வணக்கம்.",
        "desk": "எங்கள் குழுவில் ஒருவர் உங்களைத் தொடர்புகொள்வார். வணக்கம்.",
        "opted_out": "இனி உங்களுக்கு செய்திகளோ அழைப்புகளோ வராது. வணக்கம்.",
        "unknown": "இப்போது இதை உறுதி செய்ய முடியவில்லை. சாட்டில் எங்கள் செய்தியைப் பார்க்கவும். வணக்கம்.",
        "done": "இந்த அழைப்பில் மாற்ற எதுவும் இல்லை. சாட்டைப் பார்க்கவும். வணக்கம்.",
        "key_slot": "{when}", "key_person": "ஒருவரிடம் பேச", "key_stop": "செய்திகளையும் அழைப்புகளையும் நிறுத்த",
    },
}


def voice_language(language: str) -> str:
    """Hinglish is Hindi in Latin letters, so those customers hear Hindi."""
    language = "hi" if language == "hinglish" else language
    return language if language in LINES else "en"


def when(offer: dict, language: str) -> str:
    """The day and part of day as spoken. Never clock hours: the TMS gives none."""
    day = date.fromisoformat(offer["date"])
    spoken = DAY[language].format(weekday=WEEKDAYS[language][day.weekday()], day=day.day,
                                  month=MONTHS[language][day.month - 1])
    return f"{spoken}, {SLOT[language][offer['slot']]}"


def say(key: str, language: str, **words) -> dict:
    """One line of the call, in the shape the browser phone expects."""
    return {"text": LINES[language][key].format(**words), "lang": LOCALE[language], "audio": None}


def menu(offers: list[dict], language: str) -> list[dict]:
    lines = [say("offer", language, digit=n, when=when(offer, language)) for n, offer in enumerate(offers, 1)]
    return lines + [say("rest", language)]


def keys(offers: list[dict], language: str) -> list[dict]:
    words = LINES[language]
    slots = [{"digit": str(n), "label": words["key_slot"].format(when=when(offer, language))}
             for n, offer in enumerate(offers, 1)]
    return slots + [{"digit": "3", "label": words["key_person"]}, {"digit": "9", "label": words["key_stop"]}]


def closing(result: str, language: str, offer: dict | None = None) -> dict:
    """The last line, picked by what turn.press really did. "booked" is only for the result "booked"."""
    if result == "booked" and offer:
        return say("booked", language, when=when(offer, language))
    known = result in ("confirming", "desk", "opted_out", "done")
    return say(result if known else "unknown", language)
