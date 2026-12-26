"""Finds the day and the time of day a customer wants, and the ones they rule out.

A message can hold several days ("busy tomorrow, come on Friday"), so every day or time found is a
"mention", and the words around it decide whether it is wanted, ruled out or about the past.
"""
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from app import clock
from app.agent.text import Words, phrases
from app.agent.types import SLOTS

DAYS = {
    0: phrases("""/this(?= (?:evening|evng|eve|afternoon)(?: |$))/, today, टुडे, டுடே, tdy, 2day, tonight, aj, aje, aju, आज, आजे, आजु, இன்று*, இன்னைக்*, இன்னிக்*, இன்றைக்*, innaik*, innik*, inniku*, innaki*, iniki*, inike*, inaiku*, inaik*, innek*, indru*"""),
    1: phrases("""tomorrow*, टुमॉरो*, टुमारो*, टुमोरो*, टुमौरो*, டுமாரோ*, டுமாரா*, tmrw*, tmrow, tomo, tmr, tmw, tomm, 2moro, 2mrw, 2morrow, next day, kal, kl, कल, நாளை, நாளைக்கு*, நாளைக்கி*, நாளக்கி*, நாளக்கு*, நாளைக்கே, நாளைய,
        nalai*, nalak*, nalek*, nalik*, nale, naley"""),
    2: phrases("""day after tomorrow*, day after tmrw*, day after tmr, /(?<! any )day after(?! (?:that|it) )/, dayafter*, overmorrow, parso*, parson, parsu, prso*, kal ke bad, kal ke agle din,
        परसों*, परसो*, कल के बाद, நாளைக்கு மறுநாள்*, நாளை மறுநாள்*, நாளைக்கு மறுநாள்*, நாளை மறுதினம்*, மறுநாள்*, நாளன்*, நாளானி*, நாளானை*, நாளான்*, நாளைக்கழித்து*,
        nalai marunal*, nalaiku marunal*, nalaikku marunal*, nalai maru nal*, marunal*, maru nal*, nalanik*, nalannik*, nalaniku*, /nal+[ai]*n+[ai]+k+[ui]?(?:than|dhan)?/, /nal+[ai]*n?[ -]n+[ai]+k+[ui]*(?:than|dhan)?/"""),
    3: phrases("""narso*, tarso*, tarson, नरसों*, तरसों*, नरसो*, तरसो*"""),
    7: phrases("""next week*, agle hafte*, agle week*, अगले हफ्ते*, अगले सप्ताह*, அடுத்த வாரம்*, adutha varam*, coming week"""),
}
WEEKDAYS = [phrases(names) for names in (
    "monday*, mon, மன்டே*, மண்டெ*, soma var*, somwaar*, somvaar*, somwar*, somvar*, सोमवार*, मंडे*, திங்கள்*, திங்களு*, திங்களி*, திங்கக்*, திங்கட்*, மண்டே*, thingal*, thinga*",
    "tuesday*, tue, tues, டியூஸ்டே*, டியூஸ்டெ*, டூஸ்டே*, ட்யூஸ்டே*, ட்யூஸ்டெ*, /मंगल(?= (?:[|]|$|शाम|सुबह|दोपहर|या |तक |के बाद|से पहले))/, मंगलबार*, टुसडे*, ट्यूसडे*, chevvai kizhamai*, chevvai kilamai*, sevvai kizhamai*, sevvai kilamai*, mangalwar*, mangalvar*, manglwar*, manglvar*, mngalwar*, mangal ko, mngl ko, mngal ko, mangl ko, mngl, mngal, /mangal(?= (?:aur )?[^ ]+ dono)/, /मंगल(?= (?:और )?[^ ]+ दोनों)/, मंगलवार*, मंगल को, ट्यूजडे*, செவ்வாய்*, செவ்வாயு*, செவ்வாயி*, sevvai*, sevvay*",
    "wednesday*, wed, weds, வெட்னஸ்டே*, வெட்னெஸ்டே*, வெட்னஸ்டெ*, வெட்நெஸ்டே*, வென்ஸ்டே*, வெனஸ்டே*, बुद्धवार*, बुधबार*, बुद्ध को, वेन्सडे*, वेडनसडे*, budhwar*, budhvar*, budwar*, budvar*, bhudwar*, budhbar*, budh ko, budh, बुधवार*, बुध को, बुध, वेडनेसडे*, புதன்*, புதனு*, புதனே*, புதனன்*, புதனோ*, புதனி*, புதனா*, pudhan*, puthan*, budhan*",
    "thursday*, thu, thur, thurs, தர்ஸ்டே*, தேர்ஸ்டே*, தர்ஸ்டெ*, தேஸ்டே*, தர்ச்டே*, गुरु को, गुरू को, गुरुबार*, बृहस्पत*, बीरवार*, वीर वार*, थर्स्डे*, थरसडे*, jumerat*, jumeraat*, जुमेरात*, beerwar*, birwar*, beervar*, guruwar*, guruvar*, gurvar*, gurwar*, gurubar*, brihaspat*, veervar*, virvar*, brihaspativar*, brihaspatiwar*, गुरुवार*, गुरूवार*, बृहस्पतिवार*, वीरवार*, थर्सडे*, /guru(?= (?:(?:aur )?[^ ]+ )?dono din)/, /गुरु(?= (?:(?:और )?[^ ]+ )?दोनों दिन)/, வியாழன்*, வியாழனு*, வியாழனே*, வியாழனன்*, வியாழனோ*, வியாழனி*, வியாழனா*, வியாழக்*, /v[iy]+a(?:zh|z|l)a[^ ]*/",
    "friday*, fri, பிரைடே*, ப்ரைடே*, ஃபிரைடே*, ஃப்ரைடெ*, வெள்ளிகிழமை*, शुक्र को, शुक्रबार*, शुकरवार*, shukrawar*, shukravar*, shukrwar*, shukrvar*, sukravar*, sukrwar*, sukrvar*, shukarvar*, shukrabar*, shukr ko, shukra ko, shukarwar*, sukrawar*, jumma*, शुक्रवार*, फ्राइडे*, जुम्मे*, வெள்ளி*, ஃப்ரைடே*, velli*",
    "saturday*, sat, சாட்டர்டே*, சாட்டர்டெ*, சேட்டர்டே*, சட்டர்டே*, शनिबार*, सैटर्डे*, सटरडे*, weekend*, वीकेंड*, வீக்கெண்ட்*, shaniwar*, shanivar*, sanivar*, saniwar*, shanibar*, shani ko, शनिवार*, शनि को, सैटरडे*, சனி*, sani, /sani ?k[ie](?:zh|z|l)a[^ ]*/",
    "sunday*, சண்டே*, சன்டே*, சண்டெ*, ஞாயிறு*, ஞாயிற்று*, रविबार*, ऐतवार*, itwar*, itvar*, raviwar*, ravivar*, रविवार*, इतवार*, संडे*, सन्डे*, सनडे*, सण्डे*, sundey*, sundy, sanday*, sundya, sunady, ஞாயிறு*, ஞாயிற்று*, சண்டே*, சன்டே*, ஸண்டே*, சண்டெ*, nayiru*, nyayiru*, gnayiru*",
)]
PLACE_AFTER = re.compile(r"(?= (?:पांडे|पाण्डे|पांडेय|pandey?|bhawan|bhavan|भवन|महल|मंदिर|பகவான்|மஹால்|மகால்|peth|peeth|market|bazar|bazaar|road|nagar|colony|lane|vihar|marg|street|salai|theru|veedhi|veethi|chowk|bhairav|पेठ|बाजार|मार्केट|रोड|नगर|विहार|मार्ग|चौक|सडक|சந்தை|நகர்|வீதி|தெரு|சாலை))")
MONTHS = {name: number for number, names in enumerate(
    ("jan january जनवरी ஜனவரி", "feb february फरवरी பிப்ரவரி", "mar march मार्च மார்ச்", "apr april अप्रैल ஏப்ரல்", "may मई மே", "jun june जून ஜூன்",
     "jul july जुलाई ஜூலை", "aug august अगस्त ஆகஸ்ட்", "sep sept september सितंबर செப்டம்பர்", "oct october अक्टूबर அக்டோபர்",
     "nov november नवंबर நவம்பர்", "dec december दिसंबर டிசம்பர்"), start=1) for name in names.split()}
FESTIVALS = {(12, 24): phrases("christmas eve, xmas eve"), (12, 31): phrases("new year eve, new years eve"),
             (12, 25): phrases("christmas*, xmas*, x mas, क्रिसमस*, கிறிஸ்துமஸ்*, கிறிஸ்மஸ்*"), (1, 1): phrases("new year*, naya sal, naye sal*, नया साल, नए साल*, புத்தாண்டு*"),
             (1, 14): phrases("pongal*, பொங்கல*, makar sankranti, sankranti, मकर संक्रांति, संक्रांति, संक्रान्ति"), (1, 26): phrases("republic day*, गणतंत्र दिवस*")}

SLOT_WORDS = {
    "morning": phrases("""first half,
/(?<!dopahar ke )(?<!dophar ke )(?<!dopeher ke )(?<!raat ke )(?<!rat ke )(?:khane|khana|khaane) (?:se|ke) (?:pehle|pahle|phle|pehele)/, /(?<!दोपहर के )(?<!रात के )(?:खाने|भोजन) (?:से|के) पहले/, /(?<!இரவு )(?<!நைட் )(?<!மதிய )(?<!மதியம் )சாப்பாட்டுக்கு முன்[^ ]*/, /(?<!night )(?<!iravu )(?<!madhiya )(?<!mathiya )sap+a+t+[ui]+k+u mun+a[^ ]*/,
nasht*, breakfast*, नाश्त*, டிபன் .. முடிச்ச*, மார்னிங்*, மாரனிங்*, விடியக்கால*, விடியகால*, விடியற்கால*, காலங்காத்தால*, kalangathala*, kalankathala*, vidiyakala*, vidiyarkala*, मॉर्निंग*, मार्निंग*, तड़के*, भोर*, tadke*, bhor me*,
sbh, sbah, காத்தால*, காலயில*, kathala*, morning*, mrng, mrg, mng, mornin, forenoon, before noon, first half, subah*, subha, suba, subeh, sube, savere*, सुबह*, सुभह*, सुबे, सवेरे*, காலை*, காலைல*, kalai*, kalaila*, kalaiyil*, kalela*"""),
    "afternoon": phrases("""second half, சாப்பாட்டு நேரத்*, சாப்பாடு நேரத்*, சாப்பாட்டு டைம்*, sapattu nerath*, saapattu nerath*, sappattu nerath*, லஞ்சு*, லன்சு*, லஞ்சுக்கு*,
ஆஃப்டர்நூன்*, ஆப்டர்நூன்*, அஃப்டர்நூன்*, அப்டர்நூன்*, மத்தியான*, மத்யான*, உச்சி வெயில்*, mathiyana*, madhiyana*, mathyana*, mattiyana*, आफ्टरनून*, ऑफ्टरनून*, आफ़्टरनून*, लंच टाइम*, dupahar*, dophar*,
afternoon*, afternon*, aftrnoon*, aftn, aftnoon, aftrn, afternn, noon, after noon, midday, lunch*, second half, /d[ou]p[aeh]+r[^ ]*/, दोपहर*, दुपहर*, लंच*, लञ्च*, லஞ்ச்*, லன்ச்*, lunch time*, /(?:दिन में|din (?:me|mein)) (?:करीब |लगभग |karib |kareeb )?(?:12|1|2|3|4|१२|१|२|३|४|बारह|एक|दो|तीन|चार|ek|do|teen|tin|char) (?:बजे|baje|bje)[^ ]*/, மதிய*, பிற்பகல்*, மத்தியா*, மதியா*, /ma[dt]h?[iy]+a[nm][^ ]*/"""),
    "evening": phrases("""
/(?:दफ्तर|दफ़्तर|ऑफिस|ऑफ़िस|आफिस|काम|ड्यूटी|कॉलेज) (?:से )?(?:(?:घर )?(?:आने|लौटने|छूटने|निकलने) )?के बाद/, /(?:daftar|daftr|office|kam|duty|college) (?:se )?(?:(?:ghar )?(?:ane|aane|lautne|chutne|chhutne|nikalne) )?ke bad/,
/(?:after|post|around) (?:the )?(?:sunset|sundown|dusk|dark)/, /suraj (?:dhal|dub|doob|dhul)[^ ]*(?: ke bad)?/, /(?:सूरज|सूर्य) (?:ढल|डूब)[^ ]*(?: के बाद)?/, /(?:suryast|सूर्यास्त)(?: (?:ke|के) (?:bad|बाद))?/, /(?:சூரியன்|சூரியன|சூரியஸ்தமன|சூரிய அஸ்தமன)[^ ]*(?: (?:மறை|சாஞ்ச|சாய)[^ ]*)?/, /so*u*ri[iy]+[ae]n (?:mara|saanj|sanj|say)[^ ]*/, இருட்டின*, இருட்டுன*, iruttin*, irutina*, andhera hone*, अंधेरा होने*,
ஈவினிங்*, ஈவனிங்*, பொழுது சாய*, பொழுது சாஞ்ச*, பொழுது போன*, அந்தி*, அந்திப்பொழுது*, pozhudhu saya*, poludhu saya*, pozhuthu saya*, poluthu saya*, ईवनिंग*, इवनिंग*, नाइट*, सांझ*, संझा*, संध्या*, sanjh*, sanjha*, sandhya ko, sandhya me*,
shm, evening*, evng, evg, eve, evenin, eveng, tonight, night*, nite, nyt, late evening, after office*, after work*, after college*, after duty*, after my office*, after my work*, after my shift*, after my duty*, after my college*, back from work*, back from office*, back from college*, home from work*, home from office*, home from college*, return from work*, return from office*, duty ke bad*, duty se .. bad, kam ke bad*, ड्यूटी के बाद*, काम के बाद*, ட்யூட்டி முடிஞ்ச*, வேலை முடிஞ்ச*, வேலை முடிந்த*, duty mudinj*, velai mudinj*, vela mudinj*, sham, shamko, sham ko, office se .. bad, ऑफिस से .. बाद, ஆபீஸ் .. முடிஞ்ச*, ஆபிஸ் .. முடிஞ்ச*, office .. mudinj*, office .. mudinch*, work .. mudinj*, shyam ko, saam, rat, ratko, ratri, office ke bad*, office se ane*,
        शाम*, साम, सायं*, रात*, ऑफिस के बाद*, மாலை*, மாலைல*, சாயங்கால*, சாயங்கல*, சாய்ந்தர*, சாய்ந்திர*, சாய்ங்கால*, ஈவினிங்*, ஈவ்னிங்*, சாயந்திர*, சாயந்தர*, சாயுங்கால*, இரவு*, ராத்திரி*, நைட்*, ஈவ்னிங்*, ஆபீஸ் முடிஞ்சு*, malai*, malaila*, /say[au]n[dgkt][^ ]*/, iravu*, rathiri*, rathri*, office mudinj*"""),
}
# "Evening Bazaar Lane" and "Good Morning Bakery" are names too.
NAME_AFTER = re.compile(r"(?= (?:peth|peeth|bazar|nagar|colony|lane|vihar|marg|street|salai|bakery|hotel|stores?|cafe|school|sweets|medicals?|बाजार|नगर|கடை|நகர்))")
HOUR_AFTER = re.compile(r"(?= (?:baje|bje|bajey|baj|bajkar|o ?clock|oclock))")          # "saat baje" is seven o'clock, not Saturday
DAYTIME = re.compile(r"(?<= )(?<!\d )(?<!kuch )(?<!kitne )(?<!ek )(?<!do )(?<!teen )(?<!कुछ )(?<!कितने )(?<!एक )(?<!दो )(?<!तीन )(?:din (?:me|mein|ke time|ke samay|ko)|दिन (?:में|के समय|के टाइम|को)|day ?time|during the day|in the day|பகல்[^ ]*|பகலில்[^ ]*)(?= )")
NUMBERS = {word: number for number, words in enumerate((
    "zero shunya sifar शून्य ஜீரோ பூஜ்ஜியம் பூஜ்யம்", "one ek एक ஒன்று ஒன்னு ஒண்ணு onnu ondru", "two do दो இரண்டு ரெண்டு rendu irandu",
    "three teen tin तीन மூன்று மூணு munu moonu mundru", "four char चार நான்கு நாலு nalu nangu", "five panch paanch पांच ஐந்து அஞ்சு anju ainthu",
    "six chhe che chah cheh छह छः छे छै छ ஆறு aru aaru", "seven sat saat सात ஏழு elu ezhu", "eight ath aath आठ எட்டு ettu", "nine nau no9 नौ ஒன்பது ஒம்பது onbathu ombathu",
    "ten das दस பத்து pathu", "eleven gyarah gyara ग्यारह பதினொன்று பதினோரு பதினொன்னு pathinoru", "twelve barah bara बारह பன்னிரண்டு பன்னெண்டு pannendu")) for word in words.split()}

PAST = phrases("""was, were, came, had, did, didnt, couldnt, wasnt, missed, visited, yesterday, tha, thi, thay, aya, ayi, aye the, aye, hui, hua, gaya tha, gaye the, kiya, diya, nahi mila, mila nahi,
    था, थी, थे, आया, आई, आए, आये, हुई, हुआ, गया था, गए थे, किया, दिया, வந்தார்*, வந்தாங்க*, வந்தது*, வந்தீங்க*, வந்தான்*, இருந்தேன்*, இருந்தது*, போயிருந்தேன்*, வரல*, வரவில்லை*, வரலை*, vandhar*, vanthar*, vandhang*, vanthang*, irundhen*, irunthen*, poirunthen*, varala*, varale*""")
SEND = phrases("""/(?:வைங்க|வைங்களேன்|வையுங்க|வெச்சுக்கோங்க|வச்சுக்கோங்க|vainga|vaynga|vechukonga|vachukonga|vachukkonga)/, send*, come*, deliver*, bring*, drop*, reattempt*, retry*, try*, give*, book*, schedule*, reschedule*, please, works, work, better, best, ideal*, prefer*, good, fine, ok, okay, great, perfect, possible, convenient, suits*, available, free, ஃப்ரீ*, ப்ரீ*, ஃபிரீ*, at home, be home, be there, am home, am there, is ok, prefer*, only, confirm*, yes, sure,
    ao, ana, a jao, a jana, a jaiye*, a jaiyega, aiye*, aiyega, ajao, ajana, ajaiye*, ayega, ayenge, bhej*, bhjo, bej*, le ao, le ana, lao, lana, la do, dena, de do, de dena, dijiye*, dijiyega, chahiye*, chaiye*, rakh*, theek*, thik*, sahi, chalega*, kar do, kar dena, karo, kardo, krdo, milunga*, milungi*, rahunga*, rahungi*, rahenge*, hoga, hu, hoon, hun, ghar pe hu*, ghar par hu*, ghar pe hoon, ghar par hoon, le lunga, le lungi, le lenge, haan, han, ho sakta*, sakte*, mil jayega, pakka,
    भेज*, आओ, आना, आइए*, आइये*, आ जाओ, आ जाइए*, आ जाना, आएं, आएगा, लाओ, लाना, लाइए*, ले आओ, ला दो, दे दो, देना, दीजिए*, चाहिए*, रख*, ठीक*, सही, चलेगा*, कर दो, कीजिए*, कर देना, करना, करो, मिलूंगा*, मिलूंगी*, रहूंगा*, रहूंगी*, रहेंगे*, हूं, हां, ले लूंगा*, ले लूंगी*, सकते*, होगा,
    வா, வாங்க*, வாருங்*, வரவும்*, வரலாம்*, வர*, வந்து*, அனுப்பு*, அனுப்பி*, கொண்டு*, எடுத்து*, கொடு*, குடு*, தாருங்*, இருப்பேன்*, இருப்போம்*, இருக்கேன்*, சரி*, ஓகே*, பண்ணு*, பண்ணி*, செய்*, முடியும்*, வேண்டும்*, வேணும்*, பரவாயில்ல*, நல்ல*, டெலிவரி*, டெலிவர்*,
    va, vanga*, varunga*, varavum*, varalam*, vandhu*, vanthu*, anup*, kondu*, eduthu*, kudu*, kodu*, iruppen*, irupen*, irukken*, iruken*, sari*, seri*, pannu*, panidu*, pannidu*, mudiyum*, venum*, vendum*, nalla*, paravalla*""")
RULED_OUT = phrases("""தேவையில்ல*, தேவை இல்ல*, theva illa*, thevai illa*, thevaillai, anupad*, anupath*, anuppad*, anuppath*, pannad*, pannath*, podadh*, podath*, vekkad*, vekkath*, vaikkad*, vaikkath*, vaikad*, vaikath*, பண்ணாதீ*, போடாதீ*, வைக்காதீ*, rehne do, rahne do, rehne dijiye, rehne de, रहने दो, रहने दीजिए, bad for me, bad for us, not suitable, /na (?:bhejo|bheje|bhejen|bhejein|bhejiye|bhejiyega|aaye|aye|ayen|aayen|aae|laye|layen|laaye|lae|karein|kare)/, /ना (?:भेज|आए|आएं|लाए|लाएं)[^ |]*/, varadhing*, varathing*, varading*, cancel*, रद्द*, कैंसिल*, ரத்து*, கேன்சல்*, doesnt, dont, isnt, not possible, not good, not convenient, not fine, not ok, not okay, not suit*, doesnt work, does not work, wont work, will not work, dont come, do not come, dont send, do not send, dont deliver, do not deliver, dont bring, do not bring, dont want*, do not want*, not, cant*, cannot*, can not*, wont*, will not*, no, never, avoid, except, excluding, other than, instead of, rather than, apart from, skip, difficult*, mushkil*,
    nahi*, nahin*, nhi*, nai, mat, mt, na ana, ke alawa, ke siva, ke bajay*, ki jagah*, नहीं*, नही*, मत, न, के अलावा, के सिवा*, के बजाय*, की जगह*, मुश्किल*,
    வேண்டாம்*, வேணாம்*, முடியாது*, முடியல*, இல்லை, இல்ல, இல்லாம*, கூடாது*, வராதீ*, அனுப்பாதீ*, தவிர*, பதில்*, பதிலா*, கஷ்டம்*, vendam*, venam*, mudiyath*, mudiyadh*, illa, illai, ila, varath*, varadh*, thavira*, bathil*, badhil*, kashtam*""")
_LEFT_WITH = re.compile(r" (?:pas|paas|pe|par|me|mein|yaha|yahan|waha|wahan|gate|guard|पास|पे|पर|में|यहां|वहां|गेट|गार्ड)(?: (?:ko|को|hi|ही))? (?:chhod|chod|छोड)[^ ]*")   # "guard ke paas chhod dena"
_SKIP_IT = re.compile(r" (?:chhod|chod|छोड)[^ ]* (?!(?:[|] )?(?:(?:wo|vo|ye|yeh|woh|ise|usko|isko|mera|mere|ab|वो|ये|मेरे|मेरा|अब) )*(?:purana|purane|address|adress|pata|online|upi|cash|return|wapas|पुराना|पुराने|पता|पते|एड्रेस|ऑनलाइन|कैश|वापस) )")
AWAY = phrases("""
house .. closed*, house .. locked*, home .. locked*, home .. closed*, door .. locked*, shop .. closed*, shop .. shut*, store .. closed*, office .. closed*, office .. shut*, ghar .. band*, ghar .. tal*, dukan .. band*, dukaan .. band*, shop .. band*, office .. band*, tala laga*, tala rahe*, tala hoga*, tala hai*,
घर .. बंद*, घर .. ताला*, दुकान .. बंद*, ऑफिस .. बंद*, शॉप .. बंद*, ताला लगा*, ताला रहे*, ताला होगा*, ताला है*, veedu .. poot*, veedu .. put*, veetu .. poot*, veeta .. poot*, veetla .. poot*, kadai .. mood*, kadai .. leav*, office .. leav*, வீடு .. பூட்*, வீட்ட .. பூட்*, வீட்டை .. பூட்*, வீட்ல .. பூட்*, கடை .. மூடி*, கடை .. லீவ*, ஆபீஸ் .. லீவ*,
/(?:hospital|aspathiri|ஆஸ்பத்திரி|மருத்துவமனை|ஹாஸ்பிடல்)[^ |]* (?:la |ல )?(?:iruk+[ei]n|irup+[ei]n|இருக்கேன்|இருப்பேன்)/,
/(?<!guard )(?<!watchman )(?<!security )on duty/, duty hai*, duty h, duty lagi*, duty par*, duty pe, duty rahegi*, ड्यूटी है*, ड्यूटी लगी*, ड्यूटी पर*, ड्यूटी रहेगी*, டூட்டி, ட்யூட்டி, டியூட்டி, டூட்டில*, ட்யூட்டில*, duty iruk*,
no one is home*, no one is at home*, nobody is home*, nobody is at home*, noone is home*, no one will be*, puja me*, pooja me*, पूजा में*,
guests are*, guests will*, guests coming*, have guests*, mehman a*, mehmaan a*, मेहमान आ*, விருந்தாளி*,
/(?:there is|theres|there will be|we have|i have|have|got) (?:a |an |some |one )?(?:small |big |family )?(?:function|wedding|marriage|party|pooja|puja|ceremony|engagement)(?: (?:at|in) (?:home|my home|our home|my place|our place|my house|our house|the house))?/, have to go*, need to go*, got to go*, have work*, have a meeting*, have an exam*, have an appointment*, have a function*, have a wedding*, jana hai*, jana he, jana padega*, jana h, kaam hai*, meeting hai*, exam hai*, i am at college*, im at college*, i am in college*, im in college*, i have college*, i have class*, i have office*, i have work*, i have school*, i have a class*, i work on, i work in the, i work during*, i work till, i work until, i work from, office rehta hu*, office rehta hoon*, office rehti hu*, office rehti hoon*, office rahta hu*, office rahti hu*, office rehta hai*, office rahta hai*, office rehte*, office me rehta*, office mein rehta*, office me rehti*, office mein rehti*, office me hota*, office mein hota*, office me hoti*, office mein hoti*, dukan par rehta*, dukan pe rehta*, college rehta*, college rahta*, school rehta*, school rahta*, class rehti*, class rahti*, class hoti hai*, meeting rehti*, meeting rahti*, kaam rehta*, kam rehta*, kaam rahta*, kam rahta*, ऑफिस रहता*, ऑफिस रहती*, ऑफिस रहते*, ऑफिस में रहता*, ऑफिस में रहती*, ऑफिस में होता*, ऑफिस में होती*, ऑफिस होता*, दुकान पर रहता*, दुकान पर रहती*, कॉलेज रहता*, कॉलेज होता*, स्कूल रहता*, स्कूल होता*, क्लास रहती*, क्लास होती*, मीटिंग रहती*, मीटिंग होती*, काम रहता*, ஆபீஸ் இருக்*, ஆபீஸ்ல இருப்*, ஆஃபீஸ் இருக்*, ஆஃபீஸ்ல இருப்*, ஆபிஸ் இருக்*, ஆபிஸ்ல இருப்*, காலேஜ் இருக்*, ஸ்கூல் இருக்கும்*, கிளாஸ் இருக்*, மீட்டிங் இருக்*, வேலை இருக்கும்*, எக்ஸாம் இருக்*, பரீட்சை இருக்*, office iruku*, office irukk*, office irukum*, officela irup*, office la irup*, college iruku*, college irukk*, college irukum*, class iruku*, class irukum*, meeting iruku*, meeting irukum*, exam iruku*, exam irukk*, velai irukum*, velai irukkum*, shadi hai*, function hai*, hospital me hu*, hospital me rah*, जाना है*, जाना पड़ेगा*, काम है*, मीटिंग है*, परीक्षा है*, शादी है*, अस्पताल में*, போகணும்*, போகனும்*, போக வேண்டும்*, போறேன்*, போகிறேன்*, poganum*, poganam*, poren*, porom*, கல்யாணம்*, kalyanam*,
not in town, not in city, not in the city, not in station, not in delhi, not in mumbai, not in chennai, not in bangalore, not in pune,
busy*, out of station, out of town, out of city, outstation*, travelling*, traveling*, not home, not at home, not be home, not be at home, not be there, not be available, not available, not there, nobody home, nobody at home, nobody will*, no one will*, no one home, no one at home, nobody is there, no one is there, noone is there, nobody there, no one there, out, away, outside, on leave, in office, at office, at work,
    bahar*, busy hu, nahi hu*, nahi hoon*, nahi hun*, nahi rahunga*, nahi rahungi*, nahi rahenge*, nahi milunga*, nahi milungi*, nahi honga*, nahi hoga*, nahi ho paunga*, nahi le paunga*, koi nahi hai*, koi nahi hoga*, koi nahi rahega*, koi nahi milega*, shehar se bahar*, gaon ja*, ja raha*, ja rahi*, office mein*, office me*,
    बाहर*, व्यस्त*, बिजी*, नहीं हूं*, नहीं रहूंगा*, नहीं रहूंगी*, नहीं मिलूंगा*, नहीं मिलूंगी*, नहीं होऊंगा*, नहीं रहेंगे*, कोई नहीं है*, कोई नहीं होगा*, कोई नहीं रहेगा*, कोई नहीं मिलेगा*, जा रहा*, जा रही*,
    வெளியூர்*, வெளிய*, பிஸி*, இருக்க மாட்டேன்*, இருக்கமாட்டேன்*, இருக்க மாட்டோம்*, இருக்க மாட்டாங்க*, வீட்டில் இல்லை*, வீட்ல இல்ல*, யாரும் இல்ல*, யாரும் இருக்க*, யாரும் வீட்ல*, ஊர்ல இல்ல*, ஊரில் இல்லை*, ஊருக்கு*, வேலை இருக்கு*,
    veliyur*, veliya*, bussy*, irukka mat*, iruka mat*, veetla illa*, yarum illa*, yarum irukka*, yarum iruka*, oorla illa*, ooruku*, oorukku*, velai iruk*""")
# These hold a "no" word but mean yes.
FINE = phrases("""dont forget*, பண்ண வரல*, பண்ண வரலை*, panna varala*, dont mind, no problem*, no issue*, why not, mat bhul*, koi dikkat nahi*, koi problem nahi*, koi baat nahi*, koi issue nahi*, मत भूल*, कोई दिक्कत नहीं*, कोई बात नहीं*, कोई परेशानी नहीं*""")
# Somebody else can take the parcel, so "I am away" no longer rules the day out.
RECEIVER = re.compile(r"(?<= )(?:wife|husband|mother|mom|mum|father|dad|brother|sister|son|daughter|roommate|neighbou?r|maid|family|someone|somebody|security|guard|watchman|reception|padosi|"
                      r"mummy|papa|patni|pati|biwi|bhai|behen|maa|ma|gharwale|पत्नी|पति|मम्मी|पापा|मां|भाई|बहन|पड़ोसी|गार्ड|सिक्योरिटी|घरवाले|அம்மா|அப்பா|மனைவி|கணவர்|தம்பி|அண்ணன்|அக்கா|செக்யூரிட்டி|amma|appa|manaivi|thambi)"
                      r"(?: [^ |]+){0,3}? (?:will|can|is|le|lega|legi|lenge|rahe[^ ]*|lengi|hoga|hogi|honge|hongi|hai|hain|lelega|lelegi|collect|receive|take|ले|लेगा|लेगी|लेंगे|लेंगी|रहेगा|रहेगी|रहेंगे|होगा|होगी|होंगे|होंगी|है|हैं|இருப்ப[^ ]*|இருக்க[^ ]*|வாங்கி[^ ]*|irupp?[^ ]*|irukk?[^ ]*|vangi[^ ]*)(?= )")
OR = re.compile(r"(?<= )(?:or|ya|या|அல்லது|இல்லனா|இல்லன்னா|illana|allathu)(?= )")
NEW_CLAUSE = phrases("but, lekin, magar, because, cuz, coz, kyunki, kyuki, isliye, so, लेकिन, मगर, क्योंकि, इसलिए, ஆனா, ஆனால், ஏன்னா, ஏனென்றால், அதனால, அதனால்")
# "I will be back on 2 January": not before that day. "Come back on Monday" is for the courier.
BACK = phrases("""be back*, am back, im back, are back, coming back*, back in town*, returning on, returning by, reach home*, reaching home*, reaching on,
lautunga*, lautungi*, lautenge*, laut raha*, laut rahi*, laut kar*, laut a*, wapas aunga*, wapas aungi*, wapas ayenge*, wapas a raha*, wapas a rahi*, wapas a jaunga*,
लौटूंगा*, लौटूंगी*, लौटेंगे*, लौट रहा*, लौट रही*, लौट कर*, लौटकर*, लौट आ*, वापस आऊंगा*, वापस आऊंगी*, वापस आएंगे*, वापस आ रहा*, वापस आ रही*,
திரும்பி வரு*, திரும்பி வந்*, திரும்ப வரு*, திரும்ப வந்*, thirumbi varu*, thirumbi vandh*, thirumba varu*, thirumbi varen*""")
UNTIL = phrases("until, till, til, upto, up to, by, tak, तक, வரை*, varai*, varaik*, varaikum*")
# "Salary comes on Wednesday, after that" at the end of the message. Not "Wednesday, after that no more messages".
AFTER_THAT = re.compile(r" (?:so |then |only |please )*(?:after (?:that|it|this)|uske (?:bad|baad)|us ke bad|उसके बाद|(?:அதுக்கு|அதற்கு) (?:அப்புறம்?|பிறகு|மேல)[^ |]*|அதுக்கப்புறம்[^ |]*|அதன் பிறகு|a[dt]h?uk+u ?(?:ap+[aou]*r[aou]?m|piragu)|a[dt]h?u?k+a?p+[aou]*r[aou]?m)"
                        r"(?: (?:only|hi|ही|so|please|pls|deliver|send|come|it|bhejna|bhejo|bhej do|ana|aana|a jana|lana|भेजना|भेजो|भेज दो|आना|लाना|தான்|வாங்க|அனுப்புங்க|than|dhan|vanga|anup+unga))*(?: \|)* $")
AFTER = phrases("after, /post(?! (?:office|ofis|box|graduate))/, ke bad*, k bad*, bad mein, के बाद*, அப்புறம்*, பிறகு*, கழித்து*, /மேல(?!மாசி|வீதி|த்தெரு|தெரு|ராஜ|மாட|வெளி)[^ ]*(?! (?:[^ |]+ )?(?:வீதி|தெரு|சாலை|ரோடு|நகர்|வெளி|மாட))/, apram*, appuram*, piragu*, aprom*, mela*, mudinj*, முடிஞ்சு*")
BEFORE = phrases("before, ke pehle, se pehle*, se pahle*, pehle, से पहले*, के पहले*, முன்*, முன்னாடி*, முன்னால*, munnadi*, munnad*, munna*, kulla*, உள்ள*, குள்ள*")
IN_DAYS = re.compile(r"(?<= )(?!do days? after )(?:in |after )?(\d{1,2}|[^ \d]+) (?:days?|din|dino|दिन|दिनों|நாள்[^ ]*|நாட்[^ ]*|nal|nall?ai|naal[^ ]*|nal[^ ]*)(?: (?:later|after|ke bad|bad|में|के बाद|बाद|கழித்து|கழிச்சு|அப்புறம்|பிறகு|la|kalichu|kazhichu|kalithu|kazhithu|apram|appuram))?(?= )")
IN_DAYS_CUE = re.compile(r" (?:in|after|later|bad|बाद|में|கழித்து|கழிச்சு|அப்புறம்|பிறகு|kalichu|kazhichu|kalithu|kazhithu|apram|appuram) ")

_MONTH = "|".join(sorted(MONTHS, key=len, reverse=True))
HOURS = {word: number for word, number in NUMBERS.items() if 1 <= number <= 12} | {
    "dhai": 2, "dhayi": 2, "adhai": 2, "ढाई": 2, "अढाई": 2, "dedh": 1, "ded": 1, "डेढ": 1}      # half past two, half past one
_HOUR = "|".join(sorted(HOURS, key=len, reverse=True))
# Dates said in words: "chaubis tarikh", "twenty fourth", "இருபத்தி நாலாம் தேதி".
DATE_WORDS = {word: number for number, words in {
    13: "terah tera तेरह", 14: "chaudah chauda चौदह", 15: "pandrah pandra pandhra पंद्रह पन्द्रह", 16: "solah sola सोलह", 17: "satrah satra सत्रह",
    18: "atharah athara attharah अठारह", 19: "unnis unis उन्नीस", 20: "bees bis बीस",
    21: "ikkis ikis इक्कीस", 22: "bais bayis baees बाईस बाइस", 23: "teis तेईस तेइस", 24: "chaubis chobis choubis चौबीस", 25: "pachis pacchis pachchis पच्चीस पचीस",
    26: "chabbis chhabbis छब्बीस", 27: "sattais satais सत्ताईस", 28: "atthais athais अट्ठाईस", 29: "untis unatis उनतीस", 30: "tis tees तीस", 31: "ikattis iktis इकतीस इकत्तीस"}.items() for word in words.split()}
_DATE_IN_WORDS = re.compile(rf"(?<= )({'|'.join(sorted(DATE_WORDS, key=len, reverse=True))}) (?:tarikh|tareekh|tarik|taarikh|date|ko|तारीख|को)(?= )")
_TWENTY_NTH = re.compile(r"(?<= )(?:twenty (first|second|third|fourth|forth|fifth|sixth|seventh|eighth|ninth)|"
                         r"இருபத்தி? ?(ஒண்ணாம்|ஒன்றாம்|ரெண்டாம்|இரண்டாம்|மூணாம்|மூன்றாம்|நாலாம்|நான்காம்|அஞ்சாம்|ஐந்தாம்|ஒண்ணு|ஒன்று|ரெண்டு|இரண்டு|மூணு|மூன்று|நாலு|நான்கு|அஞ்சு|ஐந்து) தேதி[^ ]*)(?= )(?! (?:floor|cross|street|main|block|road|sector))")
_NTH = {"first": 1, "second": 2, "third": 3, "fourth": 4, "forth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9,
        "ஒண்ணாம்": 1, "ஒன்றாம்": 1, "ரெண்டாம்": 2, "இரண்டாம்": 2, "மூணாம்": 3, "மூன்றாம்": 3, "நாலாம்": 4, "நான்காம்": 4, "அஞ்சாம்": 5, "ஐந்தாம்": 5,
        "ஒண்ணு": 1, "ஒன்று": 1, "ரெண்டு": 2, "இரண்டு": 2, "மூணு": 3, "மூன்று": 3, "நாலு": 4, "நான்கு": 4, "அஞ்சு": 5, "ஐந்து": 5}
# "Call me, nahi to kal shaam ko": the "nahi" is part of "otherwise" and says nothing about tomorrow.
OTHERWISE = re.compile(r"(?<= )(?:nahi toh?|nahin toh?|nhi toh?|nai toh?|नहीं तो|नही तो|not then|if not)(?= )")
DATES = [
    re.compile(rf"(?<= )(\d{{1,2}})(?: ?(?:st|nd|rd|th))?(?: of)? ({_MONTH})(?: \d{{4}})?(?= )"),                       # 24 dec, 24th of december
    re.compile(rf"(?<= )(?P<month>{_MONTH}) (?P<day>\d{{1,2}})(?: ?(?:st|nd|rd|th))?(?= )"),                            # dec 24
    re.compile(r"(?<= )(\d{1,2})[/.\-](\d{1,2})(?:[/.\-]\d{2,4})?(?= )"),                                                    # 24/12
    re.compile(r"(?<= )(\d{1,2}) ?(?:st|nd|rd|th)(?= )(?! (?!(?:ko|ku|to|i|we|at|near|tak|se|ke|please|la|par|pe|on|the|my|our|and|or|is|will|by|only|for|in|send|come|deliver|not|please|pls) )[^ |\d]+ (?:lane|street|road|rd|cross|gali|avenue)\b)(?! (?:floor|flor|flr|cross|crs|street|st|str|strt|rd|ln|main|block|phase|stage|lane|avenue|road|sector|standard|class|mile|wing|a|b|c)\b)"),  # 24th
    re.compile(r"(?<= )(\d{1,2}) (?:tarikh|tareekh|tarik|taarikh|date|ko|तारीख|को|ஆம் தேதி[^ ]*|ம் தேதி[^ ]*|ந் தேதி[^ ]*|தேதி[^ ]*|அன்னைக்கு|அன்று|ந்தேதி[^ ]*|ம்தேதி[^ ]*|ஆம்தேதி[^ ]*|annaiku|annaikku|(?:(?:am|m|aam|aavadhu|th|n) )?(?:theethi|thethi|thedhi|thaethi|tethi|thethy|dhethi)(?:la|ku|kku|ke)?)(?= )"),        # 24 tarikh
    re.compile(r"(?<= )(\d{1,2})-?(?:ஆம்|ம்|ந்) (?:தேதி[^ ]*)(?= )"),
    re.compile(r"(?<= )(1[3-9]|2\d|3[01]) ?(?:ku|kku|க்கு)(?= )"),                                                               # "23 ku", but "6 ku" is a time
]
CLOCK = re.compile(
    rf"(?<= )(?P<pre>half past |quarter past |quarter to |sadhe |sade |साढ़े |at |by |around |about |after |before |between |from |post (?!office)|till |until )?(?P<h>\d{{1,2}}|{_HOUR})(?:[:.](?P<m>\d\d))?(?:(?: ?- ?| to | se | and | से | முதல் | mudhal )(?:\d{{1,2}}|{_HOUR})(?:[:.]\d\d)?)?"
    r"(?P<unit> ?(?:am(?! (?:th?[ae]*[ei]+dh?t?h?[iy]|தேதி))|pm|ish|o ?clock|oclock|bje|baje|baj|bajay|बजे|बज|மணி[^ ]*|mani|manikk?u?|manik[^ ]*|hrs|kku|க்கு"
    r"|(?<!no \d )(?<!flat \d )(?<!door \d )(?<!house \d )(?<!no \d\d )(?<!flat \d\d )(?<!door \d\d )(?<!house \d\d )(?<!number \d )(?<!number \d\d )ku(?= (?:[|]|$|v[ae]|anup|deliv|come|send|iru|free|ok|seri|sari|mudi|than|dhan|வா|வர|அனுப்|டெலி|இரு|ஓகே|சரி|முடி|தான்))))?(?= )")
# "not tomorrow", "instead of Friday": in English the "no" stands right before the day it rules out.
_ANY_BUT = re.compile(r"((?<= )(?:any ?day|any ?time|anything|every ?day|any other day)) but ")
_SAYING_SINCE = re.compile(r"(?<= )(?:(?:since|from) (?:yesterday|the )?[^ |]+ (?:i am |im |i have been |ive been |we are |i was )?(?:saying|telling|asking)|[^ |]+ (?:se|से) (?:hi |ही )?(?:(?:mai|main|me|मैं) )?(?:bol|bata|keh|kah|बोल|बता|कह)[^ |]* (?:rah|rha|rhi|रह)[^ |]*)(?= )")
# "Messages since morning", "subah se phone aa raha hai", "காலைலேர்ந்து தொல்ல": how long it has gone on, and no time for a visit.
_PART = r"(?:morning|mrng|afternoon|noon|evening|eve|night|subah|subha|savere|dopahar|dupahar|shaam|sham|rat|raat|सुबह|सवेरे|दोपहर|शाम|रात)"
_PART_TAMIL = r"(?:kala[iy]|kala|kalai|madhiyam|mathiyam|sayangal|sayangalam|sayandhiram|malai|nait|night|காலை|மதிய|சாயங்கால|சாயந்திர|மாலை|நைட்)"
_SINCE = re.compile(rf"(?<= )(?:(?P<sure>since (?:the |today |yesterday |last |this |early )*{_PART}(?: itself| only)?)|from (?:the |today |yesterday |last |this |early )*{_PART}"
                    rf"|(?:(?:kal|aj|कल|आज|nethu|netru|நேத்து|நேற்று) )?(?:{_PART} (?:hi |ही )?(?:se|से)|{_PART_TAMIL}[^ |]* (?:irund|irunth|lernd|lernth|இருந்து|லேர்ந்து)[^ |]*"
                    rf"|{_PART_TAMIL}[^ |]*(?:lernd|lernth|lend|irund|irunth|லேர்ந்து|லேந்து|ிருந்து)[^ |]*))(?= )")
_GOES_ON = re.compile(r" (?:(?:m[ea]?s+[ea]?ge?s?|messaging|texting|msgs?|calls?|phones?|fone|मैसेज|मेसेज|संदेश|कॉल|फोन|மெசேஜ்|மெஸேஜ்|கால்|போன்|ஃபோன்)(?! (?:kar(?! (?:rah|rha))|karke|karna|karo|karlena|before|me|pan+unga|pan+itu|कर|करके|करना|करो|பண்ணுங்க|பண்ணிட்டு) )"
                      r"|calling|ringing|baj|pareshan|disturb[^ |]*|troubl[^ |]*|irritat[^ |]*|dimag|tang|wait|waiting|intezar|intzar|intejar|tholl?a[^ |]*|thondh?arav[^ |]*|kathu[^ |]*|kathitu[^ |]*"
                      r"|बज|परेशान|डिस्टर्ब|दिमाग|तंग|इंतजार|इंतज़ार|वेट|தொல்ல[^ |]*|தொந்தரவு|காத்து[^ |]*|வெயிட்) ")
_TA = re.compile(r"(?<= )(\d{1,2}) (ता|ta|tar|tar[iy]k)( [|])?(?= (?:को|ko|ki|की|se|से|shaam|sham|subah|शाम|सुबह|dopahar|दोपहर) )")      # "11 ता. को"
NOT_NEXT = re.compile(r"(?<= )(?:(?:any ?day|any ?time|anything|everyday|any) but|(?:cancel|postpone|call off|hold|hold off|skip)(?: (?:it|this|my|the|a|delivery|visit|booking|slot))*|not|except|excluding|instead of|rather than|other than|apart from|avoid|skip|better than)(?: (?:on|in|the|by|at|for|this|from))*(?= $)")
# In Hindi and Tamil it belongs to what was said before: "kal nahi, parso".
IN_PLACE_OF = re.compile(r"^.* (?:ki jagah|ke jagah|ki jagha|ke bajay|ke bajaye|ke badle|ki bajay|ki bajaye|की जगह|के बजाय|के बजाए|के बदले|பதிலா|பதிலாக|பதில்|badhila|badhilaa|badhilaga|bathila|bathilaa|bathilaga|badila)(?: (?:me|mein|pe|par|में|पर))? $")
SAYS_NO = re.compile(r"(?:(?<= )(?:nahi|nahin|nhi|nai|नहीं|नही|illa|illai|ila|vendam|venam|இல்லை|இல்ல|வேண்டாம்|வேணாம்) )+(?:(?:uske|us ke|iske|उसके|इसके|adhuku|அதுக்கு|yaar|yar|bhai|bhaiya|ji|na|pls|please|sir|madam|beta|anna|akka|pa|nga|यार|भाई|भैया|जी|बेटा|அண்ணா|பா|ங்க) )*$|^(?: no)+ $|^(?: no)+(?= i am saying | i said | i meant | i mean | its | it is | make it )")
BETWEEN = re.compile(r"^ (?:(?:in|the|at|by|around|during|only|ko|ke|ki|me|mein|hi|को|के|की|में|ही|la|அன்று|andru) )*$")

# "9-11", "2-3ish", "7 or 8", "5 se 7" are hours when something next to them says so, and not the house "flat 9-11".
HOUR_RANGE = re.compile(r"(?<= )(\d{1,2})(?:[:.]\d\d)?(?:-| to | or | ya | se | till | and | से | या | முதல் | mudhal | allathu )(\d{1,2})(?:[:.]\d\d)?(?= )")
# "After 12 and before 3"
BETWEEN_HOURS = re.compile(r"(?<= )(?:after 1[12] (?:and|but|aur|\|) (?:before|by) [345]|1[12] (?:baje )?ke bad (?:aur|\|) [345] (?:baje )?(?:se|ke) (?:pehle|phle))(?= )")
_HOURS_AFTER = re.compile(r" (?:vanga|varunga|varavum|வாங்க|வாருங்க|வரவும்|ana|ao|aiye|aiyega|आना|आओ|आइए|anupunga|anuppunga|அனுப்புங்க|bhejna|bhejo|bhej do|भेजना|भेजो|भेज दो|nu|னு|bol|bata|time|baje|slot|ke beech|ish|is best|is good|is fine|is ideal|is ok|would|will|works?|suits|latest|slot|window|tak|only|k?e? ?b[ie]+ch|ke as pas|k as pas|ke around|in the|at night|के बीच|के आसपास|तक|kulla|kku|ku|க்குள்ள?|மணிக்குள்ள?) ")
_HOURS_BEFORE = re.compile(r" (?:come|deliver|visit|between|around|about|anytime|any time|time|timing|slot|from|after|before|by|only|say|maybe|roughly|approx) $")
_NOT_HOURS = re.compile(r" (?:flat|house|door|plot|shop|room|no|number|hno|dno|gali|sector|block|floor|ward|lane|street|cross|main|nagar|road|address|फ्लैट|मकान|गली|सेक्टर|எண்|have|need|ordered|bought|got|last|past|since|for|rs) $")
WORK_HOURS = re.compile(r"(?<= )(?:office|duty|shift|work|job|college|school|ऑफिस|ड्यूटी|ஆபீஸ்|டியூட்டி)(?: (?:time|timing|timings|hours|from|is|hai|ka|ki|का|की|டைம்))* \d{1,2} (?:to|se|से) \d{1,2}(?= )"
                        r"|(?<= )\d{1,2} (?:to|se|से) \d{1,2} (?:office|duty|shift|job|college|school|ऑफिस|ड्यूटी|ஆபீஸ்|டியூட்டி)(?= )")
_FROM_TO = re.compile(r"(?:-| to | se | से | till | முதல் | mudhal )")
# The words around the hours in "ok tell the courier 8 to 11". "Kids sleep 1 to 3" and "4-8 Green Street" are no hours for us.
_TELLING = re.compile(r"(?: |ok|okay|okey|k|theek|thik|thek|tik|actually|sorry|change|possible|send|need|thanks|thank|you|thx|works?|rahega|rahegi|rhega|bich|beech|bech|vaanga|vanga|vandha|vantha|hoga|nandri|भैया|धन्यवाद|शुक्रिया|रहेगा|चलेगा|बीच|आना|भेजो|வாங்க|வரலாம்|நன்றி|yes|ya|yep|yeah|yup|ha|han|haan|ji|hmm|fine|good|sure|done|right|then|so|to|toh|and|but|no|nahi|na|bas|just|only|pls|plz|please|kindly|sir|mam|madam|bhai|bhaiya|bro|ask|tell|inform|let|make|him|her|it|them|the|your|ur|that|courier|driver|rider|boy|guy|man|delivery|delivry|person|agent|wala|wale|walo|"
                      r"ko|se|bol|bolo|bolna|boliye|boldo|do|dena|dijiye|keh|kehna|kaho|bata|batao|batana|i|me|mujhe|want|need|prefer|better|best|suits?|is|be|hi|same|day|today|tomorrow|morning|afternoon|evening|night|subah|dopahar|sham|raat|kal|aj|"
                      r"aama|ama|amam|seri|sari|sariya|solunga|sollunga|sollu|kitta|avar|avarkitta|avaru|than|dhan|la|ku|kku|~|हां|हाँ|जी|ठीक|है|तो|बस|कल|आज|को|से|बोल|बोलो|बोलना|बता|बताना|दो|देना|दीजिए|कह|कहना|उनको|उसको|राइडर|कूरियर|कुरियर|वाले|डिलीवरी|बॉय|सुबह|दोपहर|शाम|"
                      r"ஆமா|ஆமாம்|சரி|ஓகே|சொல்லுங்க|சொல்லு|கிட்ட|அவர்|அவர்கிட்ட|கூரியர்|ரைடர்|டெலிவரி|பாய்|நாளைக்கு|இன்னைக்கு|காலைல|மதியம்|சாயங்காலம்|தான்|மட்டும்|"
                      r"not|nahin|mat|dont|chalega|chalegi|chalta|par|lekin|magar|ana|ao|aiye|come|coming|busy|out|away|am|will|hu|hun|hoon|rehta|rehti|rahunga|rahungi|bahar|in|at|office|home|ghar|pe|there|here|available|free|illa|illai|venam|vendam|varadhinga|iruppen|veetla|नहीं|मत|हूं|हूँ|बाहर|बिजी|फ्री|घर|पर|வேண்டாம்|இல்ல|இல்லை|இருப்பேன்|வீட்ல|வெளிய)*")
_NO_THEN = re.compile(r"(?:^|\|)(?: no)+ $")               # "no, 4 to 8": not the house number 4
_NEXT_BEFORE = re.compile(r" (?:next|agle|agla|agli|अगले|अगला|அடுத்த|adutha) $")
BARE_DATE = re.compile(r"(?<= )(1[3-9]|2\d|3[01])(?= )")
_VISIT_NEXT = re.compile(r" (?:please |pls )?(?:dont|do not|no need to|never) (?:come|send|deliver|bring|let)[^ |]* ")
_VISIT_BEFORE = re.compile(r" (?:come|send|deliver|bring|anyone|someone|rider|boy|guy|man|driver|courier|parcel|order|it) on $")
EITHER_DATE = re.compile(r"(?<= )(1[3-9]|2\d|3[01]) (?:or|ya|या|allathu|alladhu|அல்லது) (1[3-9]|2\d|3[01])(?= )(?! (?:[a-z]*floor|cross|street|main|[a-z]* ?road)\b)")
# "Not on 22, 23 or 24", "22, 23 ko nahi", "24/25 ko": days in a list, when the words around it say that they are days.
_IN_LIST, _LINK = r"(?:1[3-9]|2\d|3[01])(?: ?(?:st|nd|rd|th))?", r"or|and|n|nor|ya|aur|या|और|allathu|alladhu|அல்லது|மற்றும்"
DATE_LIST = re.compile(rf"(?<= ){_IN_LIST}(?:(?: \|)?(?: (?:{_LINK}))? {_IN_LIST}|/{_IN_LIST})+(?= )(?! (?:[a-z]*floor|cross|street|main|[a-z]* ?road|nagar)\b)")
# "22 nahi 24": the first one is wrong
_NOT_THIS_BUT = re.compile(rf"(?<= )({_IN_LIST}) (?:nahi|nahin|nhi|not|no|नहीं|नही|illa|illai|இல்ல|இல்லை)(?: \|)? ({_IN_LIST})(?= )")
_COME = set("come deliver send bring only not aao aana ana bhejo आओ आना भेजो வாங்க vaanga vanga".split())
_LIST_AFTER = re.compile(r" (?:on|not|except|excluding|but|avoid|skip|either|dates?|tarikh|tareekh|तारीख|தேதி) $")
_LIST_BEFORE = re.compile(r" (?:dono |both |the )?(?:ko|dates?|tarikh|tareekh|को|तारीख|தேதி[^ ]*|nahi|nahin|nhi|नहीं|नही|not|no|illa|illai|vendam|venam|இல்ல|இல்லை|வேண்டாம்|வேணாம்|both|dono|दोनों|any|either) ")
LEADS = set("| make it yes ok okay haan han ha ji sari seri sure on for or ya no nahi sorry हां जी ठीक या नहीं ஆம் ஆமா சரி இல்ல அல்லது".split())
SLOT_NEXT = re.compile("|".join(pattern.pattern.replace("(?<= )", "(?: )", 1) for pattern in SLOT_WORDS.values()))
DATES.append(re.compile(rf"(?<= )(1[3-9]|2\d|3[01]) (?:ki|kee|ke|की|के|oda|ஓட)(?={SLOT_NEXT.pattern.replace('(?: )', ' ')})"))      # "24 ki shaam", but "24 ke paas" is a place
_NAMED_DAY = re.compile("|".join(f"(?: {pattern.pattern.replace('(?<= )', '', 1)})" for pattern in WEEKDAYS) + "| (?:~|christmas|xmas)")
NEXT_DAY = phrases("/(?:the )?next day(?! after )/, the day after that, day after that, the day after it, next day after that, next day after those, next day after it, the following day, following day, agle din, agle hi din, अगले दिन, अगले ही दिन, அடுத்த நாள்*, அடுத்தநாள்*, adutha nal*, aduthanal*")
ISO_DATE = re.compile(r"(?<= )(\d{4})-(\d{1,2})-(\d{1,2})(?= )")
# "Out of town for 10 days"
AWAY_FOR = re.compile(r"(?<= )(?:for (?:the )?(?:next )?(?P<n>\d{1,2}|[^ \d|~]+) (?:days?|weeks?))(?= )|"
                      r"(?<= )(?P<m>\d{1,2}|[^ \d|~]+) (?:din|hafte|दिन|हफ्ते|நாளைக்கு|நாள்|வாரம்|வாரத்துக்கு|nalaikku|nalaiku|nal|varam) ?(?:ke liye|k liye|tak|के लिए|तक)?(?= )")
WEEKS = re.compile(r" (?:weeks?|hafte|हफ्ते|வாரம்|வாரத்துக்கு|varam) ")


@dataclass
class Mention:
    """One day, one time of day, or both together ("kal shaam")."""
    start: int
    end: int
    day: date | None = None
    slot: str = ""
    verdict: str = "wanted"      # wanted | ruled_out | ignored
    earliest: bool = False       # "I am out till Monday": not before this day
    week: bool = False           # "this week", with no day named
    hour: int = 0                # "6 baje", with no "am" and no part of the day


@dataclass
class When:
    day: date | None = None
    slot: str = ""
    earliest: bool = False                        # the customer cannot take it before this day
    not_days: set = field(default_factory=set)
    not_slots: set = field(default_factory=set)
    several: bool = False                         # two different days are wanted: "24, no wait, 25"
    hour: int = 0                                 # "6 baje" and nothing that says morning or evening
    mismatch: bool = False                        # "Wednesday 24th", and the 24th is a Thursday
    odd: bool = False                             # "in the morning. At 6": the courier does not start that early
    weekend_only: bool = False                    # "Sunday please, on weekdays I am not at home"
    places: set = field(default_factory=set)      # which words of the message name a day or a time
    plain: str = ""                               # "24" in "24 chalega": it had no "th" and no "baje"


# "I can't type it": the "can't" is about the keyboard and not about the day.
TYPING = phrases("not sure*, not decided*, not confirmed*, sure nahi*, pakka nahi*, confirm nahi*, pata nahi*, पता नहीं*, पक्का नहीं*, theriyala*, theriyalai*, தெரியல*, தெரியவில்லை*, உறுதி இல்ல*, could not pick*, couldnt pick*, did not pick*, didnt pick*, cant pick*, could not answer*, couldnt answer*, could not attend*, couldnt attend*, did not attend*, didnt attend*, could not talk*, couldnt talk*, missed .. call*, missed .. calls*, missed call*, phone nahi utha*, call nahi utha*, fone nahi utha*, phone nahi le*, फोन नहीं उठा*, कॉल नहीं उठा*, फोन नहीं ले*, போன் எடுக்க முடியல*, போன எடுக்க முடியல*, கால் எடுக்க முடியல*, போன் எடுக்கல*, phone edukka mudiyala*, call edukka mudiyala*, phone edukala*, she doesnt know*, he doesnt know*, she does not know*, he does not know*, they dont know*, they do not know*, wife doesnt know*, husband doesnt know*, usko nahi pata*, usko pata nahi*, use nahi pata*, unko nahi pata*, unko pata nahi*, unhe nahi pata*, उसको नहीं पता*, उसको पता नहीं*, उसे नहीं पता*, उनको नहीं पता*, उन्हें नहीं पता*, அவருக்கு தெரியாது*, அவளுக்கு தெரியாது*, அவனுக்கு தெரியாது*, அவங்களுக்கு தெரியாது*, avaruku theriyathu*, avaluku theriyathu*, avangaluku theriyathu*, avaruku theriyadhu*, avangaluku theriyadhu*, type .. varala, type .. mudiyala, type .. theriyala, டைப் .. வரல, டைப் .. வரலை, டைப் .. முடியல, டைப் .. தெரியல, எழுத வரல, எழுத தெரியல, "
                 "type nahi ho*, type karna nahi ata, likhna nahi ata, टाइप नहीं हो*, टाइप करना नहीं आता, लिखना नहीं आता, cant type*, cannot type*, unable to type*")


_HALF_DAY = re.compile(r" ([12]) (?:st|nd) half ")
# "Send it today no," is Indian English for "please do", and no "no".
_PLEA = re.compile(r" (send|come|give|bring) no (?=[|]|$)")
_REASON = re.compile(r" (?:since|because|bcoz|bcz|becoz|cuz|coz|cos|as|kyunki|kyuki|kyonki|kyuki|क्योंकि|yenna|enna|ஏன்னா) (?=(?:i|we|my|im|main|mai|mein|hum|mera|mere|मैं|मेरे|हम|naan|nan|நான்) )")
_CORRECTED = re.compile(r" (?:no|nahi|nahin|nhi|nai|नहीं|नही|illa|illai|ila|இல்ல|இல்லை) (?:sorry|sry|soory|wait|actually|ruko|rukiye|सॉरी|रुको|रुकिए|சாரி|ஸாரி|சொரி|இருங்க) ")
# "24 evening. I am travelling till then": they are away before that time, not at that time.
_TILL_THEN = re.compile(r" (?:till|until|untill|til|upto|up to|before) then | (?:tab|tb) (?:tak|tk) | (?:तब|उस वक्त) तक | (?:அதுவரை|அது வரை|அதுவர|adhuvarai|adhu varai|athu varai|athuvarai)[^ ]* ")
# "11 baje tak koi bhi aaye, le lunga": whoever may come, and not somebody who came.
_WHOEVER = re.compile(r" (?:koi|jo|jab|kabhi|कोई|जो|जब|कभी) (?:bhi|bi|b|भी) (?:aye|aaye|आए|आये|आएं)(?= )")
# "I get back from college around lunch": the time that follows counts, not the usual "back from college".
_BACK_AROUND = re.compile(r" (?:back|home|return|free) from (?:my |the )?(?:work|office|college|school|duty|class|classes) (?=(?:around|by|at|about|before|after|only) )")


# "Morning Star Society", "Evening Bazar": a building or a shop, not a time.
_TIME_IN_NAME = re.compile(r"(?<= )(?:morning|evening|sunday|monday) (?:star|glory|dew|breeze|view|mist|walk|bazar|nagar|lane|colony|bakery)(?= )")


# "कल तक लौटूँगा नहीं तो परसों भेज देना": a "not" and a "so", not an "otherwise".
_NOT_SO = re.compile(r"( (?:tak|तक) (?:[^ |]+ ){0,3}?(?:[^ |]+(?:unga|ungi|enge|ूंगा|ूँगा|ूंगी|ूँगी|ेंगे|एंगे) )(?:nahi|nahin|nhi|नहीं|नही)) (?:to|toh|तो)(?= )")


# "Shaam bola tha": what they said before is what they want. "Rider ne shaam bola tha" is not theirs.
_I_SAID = re.compile(r" (?:(?:ko|ka|ke liye|hi|को|का|के लिए|ही) )?(?:(?:maine|mene|main ne|मैंने|मैने) )?(?:bola|bole|boli|kaha|kha|bataya|likha|likhi|बोला|कहा|बताया|लिखा)(?: (?:tha|thi|hai|h|hu|था|थी|है))?(?: (?:na|naa|ना|न|maine|mene|मैंने))*(?= )")
_SOMEBODY = re.compile(r" (?:usne|unhone|unhon ne|उसने|उन्होंने|he|she|they|you|your|ap ne|apne|tumne|आपने|तुमने|(?:rider|driver|boy|wale|bhai|bhaiya|courier|delivery|agent|राइडर|वाले|भैया|कूरियर) (?:ne|ने)) ")
_YESTERDAY_TOO = re.compile(r" ?(?:kal|kl|kall|parso|parson|कल|परसों) ?")
# "Why Tuesday?", "Tuesday kahan se aaya?": they did not ask for that day.
_WHY_BEFORE = re.compile(r" (?:why|y|who said|who told you|who asked for|kyu|kyun|kyon|kisne bola|kisne kaha|क्यों|क्यूं|किसने कहा|किसने बोला|yen|ஏன்|yaa?ru sonna|yaa?r sonna|யாரு சொன்னா|யார் சொன்னா) (?:(?:is|it|only|the|on|this|for|again) )*$")
_WHY_AFTER = re.compile(r" (?:(?:ko|ka|hi|को|का|ही) )?(?:kyu|kyun|kyon|क्यों|क्यूं|kahan se|kaha se|kidhar se|कहाँ से|कहां से|kisne|किसने|yen|ஏன்|yaa?ru sonn[^ ]*|yaa?r sonn[^ ]*|யாரு? சொன்[^ ]*|enga irundhu|enga irunthu|எங்க இருந்து|எங்கிருந்து)(?= )(?! (?:nahi|nahin|nhi|not|नहीं|illa|இல்ல))")
_ECHO = re.compile(r"(?: (?:phir|fir|se|firse|phirse|again|are|arre|arey|array|ab|now|oh|what|kya|then|फिर|से|अरे|अब|क्या|marubadiyum|marupadiyum|thirumba|thirumbavum|மறுபடியும்|திரும்ப|திரும்பவும்|ena|enna|என்ன|ayyo|ஐயோ|அய்யோ|aiyo))* ")
# "Sunday please. Weekdays I am not at home"
_WEEKDAYS_AWAY = re.compile(r" (?:(?:on|in|during|all) )?(?:the )?(?:weekdays?|week days?|working days?|mon to fri|monday to friday|mon to sat|monday to saturday) (?:[^ |]+ ){0,4}?(?:not|no one|nobody|noone|office|ofc|work|working|busy|away|out|nahi|nhi|nahin|illa|cant|wont|locked|closed)(?: [^ |]+)*(?= )")
_OR_NOT = re.compile(r" (?:or not|or no|ya nahi|ya nahin|ya nhi|या नहीं|illaya|illaiya|illiya|இல்லையா|இல்லயா)(?= )")


def _is_echo(mention: Mention, later: list, text: str, words: Words) -> bool:
    """"Shaam?? Subah bola tha": they repeat with surprise what we showed them."""
    start, end = text.rfind("|", 0, mention.start) + 1, text.find("|", mention.end)
    if end < 0 or not any((m.slot and mention.slot) or (m.day and mention.day) for m in later):
        return False
    place = text.count(" ", 0, end) - 1
    alone = _ECHO.fullmatch(text[start:mention.start]) and not text[mention.end:end].strip()
    return bool(alone) and place < len(words.spans) and "?" in words.raw[words.spans[place][0]:words.spans[place][1]]


# "24 chalega", "yes 5", "6 evening please": a number with only words like these around it is the day or the hour they want.
_BESIDE_NUMBER = set("""
    ask tell him them driver rider boy guy bolo boliye bol kaho kahiye keh kehna aaye aye
    yes yeah yep ok okay okey k fine good great perfect better best right correct confirm confirmed done final sure works work suits suit possible please pls plz sir ji bhai bhaiya bro madam anna
    it is its be will would that this then so instead only also too for me us my to do make i am we are with on by can you come deliver send bring book schedule no not sorry actually date time the th fixed
    haan han ha haa ji nahi nahin nhi hi bhi ko ka ke ki kya na par pe wala vala wale ana ao aiye aiyega ajao ajana a jao jana jaiye bhej bhejo bhejna bhejiye bhejdo de dena dijiye lao lana le kar kardo karo karna krdo
    rakho rakh rakhna rakhiye chalega chalegi chalta theek thik tik sahi badhiya hai he h rahega rhega hoga milunga milungi pakka manzoor manjur tareekh tarikh tareek tarik
    vanga varunga varavum varalam varum varuven vara anupunga anuppunga anupidunga anuppidunga kudunga kodunga pannunga panunga panidunga pannidunga sari seri sariya nalla irukum irukkum podhum pothum venum mattum than dhan va la ah ama aama illa
    हाँ हां जी नहीं आना आओ आइए आइये आइएगा आ जाओ जाना भेजो भेजना भेज भेजिए भेजिये दो देना दीजिए दे लाओ लाना ले कर करो करना रखो रख चलेगा चलेगी ठीक सही है रहेगा होगा ही भी को का की के प्लीज कृपया ओके पक्का वाला तारीख मंजूर मंज़ूर क्या
    ஆமா ஆம் சரி சரியா ஓகே இல்ல இல்லை வாங்க வாருங்கள் வரவும் வரலாம் வா அனுப்புங்க அனுப்புங்கள் அனுப்பிடுங்க கொடுங்க குடுங்க பண்ணுங்க பண்ணிடுங்க ப்ளீஸ் நல்லது இருக்கும் வேணும் வேண்டும் மட்டும் தான் போதும் தேதி
""".split())
_A_PLACE = re.compile(r"(?<= )(?:\d{6}|(?:street|st|road|rd|nagar|colony|lane|gali|galli|marg|salai|theru|cross|block|sector|phase|layout|society|soc|apartments?|apts?|towers?|enclave|vihar|chowk"
                      r"|bazaar|bazar|market|building|bldg|floor|flat|plot|house|makan|near|opposite|opp|behind|landmark|puram|\w+(?:nagar|puram|wadi|pura|pally|palya)|स्ट्रीट|सड़क|रोड|नगर|कॉलोनी|कालोनी|गली|मार्ग"
                      r"|मोहल्ला|सेक्टर|ब्लॉक|अपार्टमेंट|सोसाइटी|सोसायटी|टावर|विहार|चौक|बाज़ार|बाजार|मार्केट|तेरू|फ्लैट|मकान|क्रॉस|फेज|फेज़|लेआउट|எஸ்டேட்|தெரு|சாலை|நகர்|ரோடு|ஸ்ட்ரீட்|காலனி|கிராஸ்|மெயின்|அபார்ட்மெண்ட்|டவர்ஸ்"
                      r"|பிளாட்|மார்க்கெட்|புரம்|\S+(?:நகர்|புரம்)))(?= )")
_OR_NUMBER = set("or ya and aur nahi nahin nhi not allathu alladhu या और नहीं அல்லது இல்ல இல்லை illa".split())


_THETHI = re.compile(r"th?[ae]*[ei]+dh?t?h?[iy]|தேதி")
_DATE_AFTER = re.compile(r"(?:th|st|nd|rd|ko|को|date|tarikh|tareekh|तारीख|தேதி.*)$|" + _THETHI.pattern)
_HOURS_OF = {"morning": range(9, 13), "afternoon": range(1, 5), "evening": range(4, 9)}


def _slot_word(word: str) -> str:
    return next((slot for slot, pattern in SLOT_WORDS.items() if word and pattern.search(f" {word} ")), "")


_A_DATE_WORD = re.compile(r"(?:st|nd|rd|th)(?= |$)|(?:(?:ஆம்|ம்|ந்) )?தேதி")


def _number_said_plainly(text: str, original: str) -> tuple[str, str]:
    """Writes such a number as "24th" or "5:00", and returns it too. 1 to 12 is a day if we can come that day, else an hour."""
    tokens, said, plain, start, other = text.split(" "), original.split(" "), "", 0, False
    if len(tokens) != len(said):
        return text, ""
    near = {(clock.today() + timedelta(days=ahead)).day for ahead in range(4)}
    whole = [word for word in said if word not in ("", "|")]
    for end in [place for place, word in enumerate(said) if word == "|"] + [len(said)]:
        clause = range(start, end)
        start = end + 1
        numbers = [place for place in clause if said[place].isdigit()]
        values = [int(said[place]) for place in numbers]
        pair = len(numbers) == 2 and numbers[1] - numbers[0] == 2 and said[numbers[0] + 1] in _OR_NUMBER
        rest = [said[place] for place in clause if said[place].strip("👍👌🙏✅😊🙂") and place not in numbers and not (pair and place == numbers[0] + 1)]
        slots = f" {' '.join(rest)} "
        for pattern in SLOT_WORDS.values():
            slots = pattern.sub("", slots)
        if any(not 1 <= value <= 31 for value in values) or set(slots.split()) - _BESIDE_NUMBER:
            other = other or bool(re.search(r"\d", " ".join(said[place] for place in clause)))
            continue
        if not numbers or other and not rest:            # "house number 5 nahi, 15"
            continue
        if not "".join(said[numbers[-1] + 1:end]) and _A_PLACE.search(" ".join(said[end:]) + " "):      # "send it to 27, Nehru Street"
            continue
        if len(numbers) > 1 and not (pair and set(values) <= near and max(values) <= 12):
            continue
        for place, value in zip(numbers, values):
            if tokens[place] != said[place]:
                continue
            before, after = said[place - 1], said[place + 1:place + 3]
            if _A_DATE_WORD.match(" ".join(after)):          # "5th" and "5 ஆம் தேதி" are days, not hours
                continue
            if value <= 12 and after[:1] == ["am"] and not after[1:2] == ["i"] and not _THETHI.match(" ".join(after[1:2])):     # "6 am"
                continue
            if value in _HOURS_OF.get(_slot_word(before), ()) and not _DATE_AFTER.match(" ".join(after[:1])):       # "shaam 6"
                tokens[place], plain = f"{value}:00", said[place]
            elif value > 12 or value in near:
                tokens[place], plain = f"{value}th", said[place]
            elif slots.split() == rest and not (value <= 3 and len(whole) == 1) and said[place + 1:place + 2] not in (["ko"], ["को"], ["date"], ["tarikh"], ["tareekh"], ["तारीख"]):
                tokens[place], plain = f"{value}:00", said[place]      # "1" alone may count our choices instead
    return " ".join(tokens), plain


# "Friday evening, and don't call me": that "don't" says nothing about Friday evening.
_SOMETHING_ELSE = re.compile(
    r" (?:(?:pay|paying|(?:pata|पता)(?! (?:nahi|nahin|nhi|nai|na|नहीं|नही|ना) ))(?= )|(?:(?:wapas|wapis|vapas|vapis|waapas|waapis|vaapas|वापस|वापिस)(?! (?:nahi|nahin|nhi|nai|नहीं|नही) (?:a|आ))|return|cancel|refund|exchange|replace|call|phone|fone|kall|ring|bell|ghanti|doorbell|online|upi|gpay|paytm|phonepe|prepaid|cash|kaash|cod|payment|paisa|paise|"
    r"money|change|chutta|address|adress|pincode|otp|parking|lift|elevator|link|message|msg|sms|whatsapp|jaldi|hurry|late|thiruppi|thirupi|thirumba|panam|kasu|mugavari|"
    r"रिटर्न|कैंसिल|रद्द|रिफंड|कॉल|फोन|घंटी|बेल|ऑनलाइन|यूपीआई|कैश|नकद|पेमेंट|पैसे|पैसा|छुट्टे|पते|एड्रेस|पिनकोड|ओटीपी|पार्किंग|लिफ्ट|लिंक|मैसेज|जल्दी|"
    r"ரிட்டர்ன்|திருப்பி|திரும்ப|கேன்சல்|ரத்து|கால்|போன்|ஃபோன்|பெல்|ஆன்லைன்|கேஷ்|பணம்|பணத்த|சில்லறை|அட்ரஸ்|முகவரி|ஓடிபி|பார்க்கிங்|லிஃப்ட்|லிங்க்|மெசேஜ்|லேட்|அவசர)[^ |]*"
    r"|(?:that|this|same|us|uss|usi|wahi|wohi|उस|उसी|वही|andha|antha|anda|அந்த|அதே) (?:[^ |]+ )?(?:guy|boy|man|person|rider|driver|agent|fellow|ladk[^ |]*|aadmi|admi|band[ae]|लड़क[^ |]*|लडक[^ |]*|आदमी|पैय[^ |]*|payyan[^ |]*|paiyan[^ |]*|aal[^ |]*|ஆள[^ |]*|பையன[^ |]*)) ")
_A_NO = re.compile(r" (?:no|not|dont|didnt|doesnt|cant|cannot|wont|never|without|nahi|nahin|nhi|nai|nahee|mat|mt|na|vend[^ |]*|vena[^ |]*|illa[^ |]*|kidayadhu|kidaiyadhu|matt?en|maat?ten|[^ |]*a[dt]h?(?:ing[ae]|eeng[ae]|e|a)|"
                   r"नहीं|नही|मत|ना|न|बिना|வேண்ட[^ |]*|வேணா[^ |]*|இல்ல[^ |]*|மாட்ட[^ |]*|[^ |]*ாதீ[^ |]*|[^ |]*ாதே) ")
_NEXT_PART = re.compile(r"(?<= )(?:[|]|and|aur|or|but|also|plus|lekin|magar|और|लेकिन|मगर|पर|aana|aanal|ஆனா|ஆனால்|மற்றும்)(?= )")


# The same without a comma: "Friday evening don't call me", "kal shaam return mat karna". Not for cash, which may be missing just then.
_RETURN = r"(?:(?:wapas|wapis|vapas|vapis|waapas|waapis|vaapas|वापस|वापिस)(?! (?:nahi|nahin|nhi|nai|नहीं|नही) (?:a|आ))|return|cancel|रिटर्न|कैंसिल|रद्द|ரிட்டர்ன்|திருப்பி|திரும்ப|கேன்சல்|ரத்து|thiruppi|thirupi|thirumba)"
_OTHER = (r"(?:call|phone|fone|ring|bell|ghanti|doorbell|online|upi|gpay|prepaid|address|adress|otp|parking|lift|elevator|link|message|msg|jaldi|late|"
          r"कॉल|फोन|घंटी|बेल|ऑनलाइन|एड्रेस|ओटीपी|पार्किंग|लिफ्ट|लिंक|मैसेज|जल्दी|கால்|போன்|ஃபோன்|பெல்|ஆன்லைன்|அட்ரஸ்|முகவரி|ஓடிபி|பார்க்கிங்|லிஃப்ட்|லிங்க்|மெசேஜ்|லேட்)")
_NO_AFTER = (r"(?:nahi|nahin|nhi|nai|mat|mt|na|vend[^ |]*|vena[^ |]*|pan+a[dt]h[^ |]*|anup+a[dt]h[^ |]*|adik+a[dt]h[^ |]*|नहीं|नही|मत|ना|न|வேண்ட[^ |]*|வேணா[^ |]*|பண்ணாதீ[^ |]*|அனுப்பாதீ[^ |]*|அடிக்காதீ[^ |]*)")
_NO_BEFORE = r"(?:no|dont|do not|cant|cannot|can not|wont|will not|never|no need to|not)(?: (?:to|the|my|me|a|any|give|make|pay|have|want|need|send|do|be|use|share|please|it|for|change))*"


def _pair(topic: str) -> str:
    return rf"(?:{topic}[^ |]*(?: [^ |~]+){{0,2}}? {_NO_AFTER}|{_NO_BEFORE} {topic}[^ |]*)(?= )"


_NO_PAIR = re.compile(rf"(?<= )(?:{_pair(f'(?:{_RETURN}|{_OTHER})')}|(?:dont|do not|never) send (?:that|this|the same|same) [^ |]+(?: [^ |]+)?|(?:us|uss|usi|उस|उसी|andha|antha|அந்த) [^ |]+ (?:ko |को )?(?:mat|nahi|मत|नहीं)(?= ))")
_NO_RETURN_FIRST = re.compile(rf"(?<= ){_pair(_RETURN)}")


# Why the last visit failed says nothing about the next one: "tomorrow evening, sorry I was busy", "kal shaam, rider aaya hi nahi".
_LAST_TIME = re.compile(r"(?<= )(?:(?:sorry|because|coz|bcoz|cause|as|since|actually) )*(?:(?:i|we) (?:was|were|had been|had gone|went)|my (?:phone|mobile) (?:was|had)|(?:your|ur|the|that) (?:rider|guy|driver|boy|man|person|delivery boy|delivery guy|courier|courier guy) (?:was|never|didnt|did not|had|left|went)"
                        r"|(?:nobody|no one|noone) (?:came|come|rang|called|showed|turned))(?:(?! (?:come|bring|deliver|send|make|please|pls|so|now|then|tomorrow)(?= )) [^ |~]+)*(?= )")
_NEXT_TIME = re.compile(r" (?:tomorrow|come|bring|deliver|send|make it|change it|book|schedule|next|day after) ")
_WAS = re.compile(r" (?:tha|thi|the|था|थी|थे|irund?h?t?en|irundhom|irunthom|irundhuch[^ |]*|irunthuch[^ |]*|இருந்தேன்|இருந்தோம்|இருந்துச்சு|இருந்தது|போயிருந்தேன்|poyirundhen|poirundhen) |"
                  r" (?:rider|driver|koi|राइडर|कोई|ரைடர்|யாரும்|yarum|avar|அவர்) (?:[^ |]+ ){0,2}?(?:(?:aya|ayi|aye|आया|आए) (?:hi |ही )?(?:nahi|nahin|nhi|नहीं|नही)|(?:nahi|nahin|nhi|नहीं|नही) (?:aya|aye|आया|आए)|var+[ao]v?e? ?il+a[^ |]*|varal[ae]|வரவே இல்ல[^ |]*|வரல[^ |]*|வரவில்ல[^ |]*) ")


_TAMIL_NEXT = re.compile(r" (?:nal+ai[^ |]*|நாளை[^ |]*|ma+t+h?[ui][^ |]*|மாத்து[^ |]*|மாற்று[^ |]*|vanga|varanga|வாங்க) ")
_TAMIL_LAST_TIME = re.compile(r"(?<= )(?:nan|naan|நான்|rider|ரைடர்|meeting[^ |]*|office[^ |]*|veliyur[^ |]*|veliyoor|மீட்டிங்[^ |]*|ஆபீஸ்[^ |]*|வெளியூர்[^ |]*|phone|போன்|busy|பிஸியா)(?: (?!nal+ai|நாளை)[^ |~]+){0,5}? (?:irund?h?t?h?en|irundhom|irundhuch[^ |]*|irunthuch[^ |]*|இருந்தேன்|இருந்தோம்|இருந்துச்சு|var+[ao]v?e? ?il+a[^ |]*|varal[ae]?|வரவே இல்ல[^ |]*|வரல[^ |]*|வரவில்ல[^ |]*)(?= )")


def _without_last_time(text: str) -> str:
    parts = text.split("|")
    for index, part in enumerate(parts):
        first = _LAST_TIME.search(part)
        if _TAMIL_NEXT.search(part):                  # "naalaiku evening naan busy ah irundhen"
            parts[index] = _TAMIL_LAST_TIME.sub(_tildes, part)
        elif first and (_NEXT_TIME.search(part[:first.start() + 1]) or _NEXT_TIME.match(part[first.end():]) or not _find(part)):
            parts[index] = _LAST_TIME.sub(_tildes, part)
        elif len(parts) > 1 and _WAS.search(part) and not _find(part):
            parts[index] = re.sub(r"[^ ]+", "~", part)
    return "|".join(parts)


def _without_other_noes(text: str) -> str:
    """Hides each part with a "no" about something else, if it names no day and no time itself."""
    ends = [match.start() for match in _NEXT_PART.finditer(text)] + [len(text)]
    start = 0
    for end in ends:
        part = f" {text[start:end].strip()} "
        if _A_NO.search(part) and _SOMETHING_ELSE.search(part) and not AWAY.search(part):
            named = _find(part)
            if not named:
                part = re.sub(r"[^ |]", "~", part)
            else:
                for pattern in (_NO_PAIR, _NO_RETURN_FIRST):
                    pair = pattern.search(part, max(mention.end for mention in named) - 1 if pattern is _NO_PAIR else 0)
                    if pair:
                        part = part[:pair.start()] + re.sub(r"[^ ]", "~", pair.group()) + part[pair.end():]
            left = len(text[start:end]) - len(text[start:end].lstrip())
            body = part.strip()
            text = text[:start + left] + body + text[start + left + len(body):]
        start = end
    return text


# "5 ku mela" is "5 ke bad", and "8 ku maathunga" is "8 ko kar do".
_KU_MELA = re.compile(r"(?<= )((?:1[0-2]|[1-9])(?: [03]0)?) (?:ku|kku|க்கு) (?:mela|mele|melae|mel|apram|appuram|aprom|apparam|மேல|மேலே|மேல்|அப்புறம்|அப்பறம்|பிறகு)(?= )")
_KU_CHANGE = re.compile(r"(?<= )(?<!flat )(?<!door )(?<!house )(?<!no )(?<!number )(?<!block )(?<!floor )(?<!plot )(?<!நம்பர் )(?<!எண் )(\d{1,2}) (?:ku|kku|க்கு) (?:ma+t+h?[aiu][^ |]*|மாத்து[^ |]*|மாத்த[^ |]*|மாற்று[^ |]*|மாத்தி[^ |]*)(?= )")


_KU_BEFORE = re.compile(r"(?<= )((?:1[0-2]|[1-9])(?: [03]0)?) (?:ku|kku|க்கு) (?:munnadi|munnadiye|munnale|munnala|munnadhaga|munna|munnar|mun|முன்னாடி|முன்னாடியே|முன்னால|முன்னாலே|முன்ன|முன்|முன்னர்)(?= )")


def _tamil_ku(text: str) -> str:
    text = _KU_BEFORE.sub(r"\1 se pehle", text)
    return _KU_CHANGE.sub(r"\1 ko kardo", _KU_MELA.sub(r"\1 ke bad", text))


# "11 shaam" is the evening of the 11th: there is no eleven o'clock in the evening. "Any day after 9" is after the 9th.
_NUMBER = r"(?<= )(?<!flat )(?<!door )(?<!house )(?<!no )(?<!number )(?<!block )(?<!floor )(?<!plot )(?<!shop )(?<!road )(?<!gali )(?<!sector )(?<!ward )(?<!नंबर )(?<!फ्लैट )(?<!गली )(?<!नम्बर )(?<!எண் )(?<!நம்பர் )(?P<n>\d\d?)(?!\d)"
_ON_THE_SLOT = {slot: re.compile(rf"{_NUMBER}(?= (?:ki |ke |की |के |in the |oda )?(?:{pattern.pattern.replace('(?<= )', '', 1)}))") for slot, pattern in SLOT_WORDS.items()}
_ANY_DAY = (r"(?:any ?(?:other )?(?:day|date)s?|koi(?: bhi| b)? (?:din|day|date)|kisi bhi din|कोई(?: भी)? (?:दिन|तारीख)|किसी भी दिन|(?:endha|entha|enda) (?:nal|nalum|nalaikum|nalunalum|nalu|date|day)(?:nalum)?"
            r"|(?:எந்த|ஏதாவது) (?:நாள்|நாளும்|நாளா|தேதி|ஒரு நாள்|நாளானாலும்)|edhavadhu (?:oru )?nal)")
_PAST_THE = (re.compile(rf"(?<= ){_ANY_DAY} (?:(?:is|it|its|ok|okay|fine|good|chalega|also|but|only) )*(?:after|post|from) (?:the )?(?<= )(?P<n>\d\d?)(?= )(?! (?:am|pm|a m|p m|baje|bje|bajey|o|oclock|in|th|st|nd|rd|hrs|hours|days?|to|[0-5]\d) )"),
             re.compile(rf"(?<= )(?:after|post) (?:the )?(?<= )(?P<n>\d\d?)(?= (?:(?:[|]|its|is|so|wala|wale) )*{_ANY_DAY} )"),
             re.compile(rf"(?<= )(?P<n>\d\d?)(?= (?:ke bad|k bad|के बाद|bad|बाद|ku mela|ku apram|க்கு அப்புறம்|க்கு மேல|அப்புறம்) (?:(?:[|]|wala|wale|vala|ka|ki|ke|का|की|वाला|वाले|sirf|bas) )*{_ANY_DAY} )"))


def _date_beside(text: str) -> str:
    today = clock.today()
    ahead = {(today + timedelta(days=days)).day for days in range(1, 10)}
    for slot, pattern in _ON_THE_SLOT.items():
        text = pattern.sub(lambda m: f"{m['n']}th" if int(m["n"]) in ahead and int(m["n"]) not in _HOURS_OF[slot] else m["n"], text)
    for pattern in _PAST_THE:
        text = pattern.sub(lambda m: re.sub(rf"(?<= ){m['n']}(?= |$)", f"{m['n']}th", m.group()) if m.group().startswith(m["n"]) is False and int(m["n"]) in ahead
                           else f"{m['n']}th" if int(m["n"]) in ahead else m.group(), text)
    return text


# "aaye" is "came" and "should come". After "tell the rider", "yes" or a rider it is what they want: "haan, rider ko bolo 5 baje aaye"
_SHOULD_COME = re.compile(r"(?:(?<= )(?:bol|bolo|bolna|boliye|boldo|bol do|bol dena|keh do|keh dena|kehna|kahna|kaho|kahiye|kahiyega|batana|bata do|बोल|बोलो|बोलना|बोलिए|बोल दो|कह दो|कहना|कहो|कहिए|बता दो|बताना)"
                          r"|(?<=^ )(?:han|ha|haan|ok|okay|ji|ji han|thik hai|theek hai|हां|हा|जी|ठीक है|ओके)|(?<= )(?:rider|driver|ladka|banda|delivery boy|राइडर|ड्राइवर|लडका|बंदा|डिलीवरी बॉय))"
                          r" (?:(?!(?:koi|kisi|kab|kyu|kyun|kyon|nahi|nahin|nhi|mat|jab|कोई|किसी|कब|क्यों|नहीं|मत|जब) )[^ |]+ ){0,7}?(aye|ajaye|आए|आये|आएं)(?= )(?! (?:the|thay|hi|nahi|nahin|nhi|थे|ही|नहीं|नही|kyu|kyun|kab|क्यों|कब) )")


_SHOULD_COME_TOO = re.compile(r"(?:^ (?:(?!(?:koi|kisi|kab|kyu|kyun|kyon|nahi|nahin|nhi|mat|jab|कोई|किसी|कब|क्यों|नहीं|मत|जब) )[^ |]+ ){1,4}(aye|आए|आये|आएं)(?= (?:[|]|$))|(?<= )(aye|आए|आये|आएं)(?= (?:to|तो) (?:thik|theek|sahi|accha|acha|badhiya|behtar|chalega|ठीक|सही|अच्छा|अछा|बढिया|बेहतर|चलेगा) ))")


def _should_come(text: str) -> str:
    text = _SHOULD_COME_TOO.sub(lambda m: re.sub(r"(?:aye|आए|आये|आएं)$", lambda aye: "aana" if aye.group().isascii() else "आना", m.group()), text)
    return _SHOULD_COME.sub(lambda m: m.group()[:-len(m.group(1))] + ("aana" if m.group(1).isascii() else "आना"), text)


# "papa has dialysis on Monday", "my wedding is on Monday", "Monday ko beti ka exam hai": nobody can open the door then
_BUSY_WITH = re.compile(
    r"(?<!book)(?<!take)(?<!make)(?<!after)(?<!fix)(?<!schedule)(?<! the)(?<! for)"
    r"(?: (?:my|our|the|his|her|a|an|meri|mera|mere|hamari|humari|en|enga|मेरी|मेरा|मेरे|हमारी|என்|எங்க))?"
    r"(?: (?:papa|mummy|mumma|mom|moms|mother|mothers|dad|dads|father|fathers|wife|wifes|husband|husbands|son|sons|daughter|daughters|brother|brothers|sister|sisters|bhai|behen|didi|biwi|pati|patni|beta|beti|bete|dadi|nani|nana|dada|"
    r"amma|appa|akka|anna|thambi|paati|thatha|पापा|मम्मी|मां|मा|पत्नी|पति|भाई|बहन|दीदी|बेटा|बेटी|बेटे|दादी|नानी|அம்மா|அப்பா|அக்கா|அண்ணா|தம்பி|பாட்டி|தாத்தா|மனைவி)[^ |]{0,4}"
    r"(?: (?:ji|जी))?(?: (?:has|have|is having|ka|ki|ke|ko|ku|का|की|के|को|க்கு))?(?: (?:a|an|her|his|the|eye|heart|knee))*)?"
    r" (?:surgery|operation|dialysis|chemo|chemotherapy|checkup|exam|exams|interview|wedding|shadi|marriage|engagement|funeral|nikah|"
    r"ऑपरेशन|सर्जरी|डायलिसिस|चेकअप|एग्जाम|परीक्षा|इंटरव्यू|शादी|सगाई|ஆபரேஷன்|ஆப்ரேஷன்|டயாலிசிஸ்|பரீட்சை|எக்ஸாம்|இண்டர்வியூ|கல்யாணம்|நிச்சயதார்த்தம்)"
    r"(?! (?:hall|halls|hal|palace|lawn|lawns|garden|gardens|center|centre|house|point|bazar|mandap|gift|gifts|dress|card|cards|over|done|se|ke|ka|ki|हॉल|हाल|गार्डन|का|के|की|से|மண்டபம்|மஹால்|ஹால்))(?= )")


# "tomorrow after five", "kal paanch ke baad": an hour in words is read like the digit.
_TWELVE = [word for word, number in NUMBERS.items() if 1 <= number <= 12]
_HOUR_IN_WORDS = re.compile(rf"(?<= )(?:(?P<sign>after|before|by|around|about|at|past|till|until) (?P<english>one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)(?= )"
                            r"(?! (?:(?:or|to) [^ ]+ )?(?:days?|weeks?|months?|minutes?|mins?|hours?|hrs?|times?|attempts?|calls?|messages?|people|persons?|more|of|hundred|thousand|rupees|rs) )"
                            rf"|(?P<other>{'|'.join(sorted((word for word in _TWELVE if word not in ('do', 'ek', 'दो', 'एक')), key=len, reverse=True))})(?= (?:ke (?:bad|baad|pehle|phle)|se (?:pehle|phle)|के बाद|के पहले|से पहले|(?:ku|kku|க்கு) (?:mela|mel|munnadi|மேல|முன்னாடி)) ))")


_NTH_IN_ENGLISH = {word: number for number, word in enumerate(
    "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split(), start=1)} \
    | {f"twenty {word}": 20 + number for word, number in _NTH.items() if word.isascii()} | {"forth": 4, "thirtieth": 30, "thirty first": 31}
_NTH_ENGLISH = "|".join(sorted(_NTH_IN_ENGLISH, key=len, reverse=True))
_NTH_OF_MONTH = re.compile(rf"(?<= )(?:the )?({_NTH_ENGLISH}) (?:of )?(?!may (?:i|we|you|be) )({_MONTH})(?= )")                    # "fourth of january"
_MONTH_NTH = re.compile(rf"(?<= )({_MONTH}) (?:the )?({_NTH_ENGLISH})(?= )(?! (?:week|half|fortnight|floor|cross|street|main|time)\b)")   # "january fifth"
_ON_THE_NTH = re.compile(rf"(?<= )(on(?= the)|by(?= the)|on(?= \d)) (?:the )?({_NTH_ENGLISH}|\d|1[0-2])(?= (?:[|]|$|morning|afternoon|evening|night|please|pls|plz|itself|only) ?)(?! [|] \d)")
_COUNTED = {word: number for word, number in (NUMBERS | DATE_WORDS).items() if number and word not in ("bis", "tis")}
_COUNT = "|".join(sorted(_COUNTED, key=len, reverse=True))
_MONTH_BUT_MAY = "|".join(sorted((name for name in MONTHS if name not in ("may", "mar", "मई", "मार्च", "march", "மே")), key=len, reverse=True))
_COUNT_AND_MONTH = re.compile(rf"(?<= )({_COUNT}) ({_MONTH_BUT_MAY})(?= )|(?<= )({_MONTH_BUT_MAY}) ({_COUNT})(?= )(?! (?:week|weeks|day|days|hafte|din|baje|bje|mani|மணி|बजे|हफ्ते|दिन)\b)")     # "do january", "ஜனவரி நாலு"
_EARLY = r"(?:\d|1[0-2])"
_EARLY_LIST = rf"{_EARLY}(?: (?:[|]|(?:[|] )?(?:and|or|aur|ya|और|या|மற்றும்|allathu|அல்லது)) {_EARLY})+"
_LIST_OF_DATES = re.compile(rf"(?<= )(?<!flat )(?<!no )(?<!number )(?:(?<=on ){_EARLY_LIST}(?= (?:[|]|$|please|pls|because|as|i|we|is|are)(?: |$))|{_EARLY_LIST}(?= (?:ko|को|tarikh|तारीख|thedhi|தேதி|january|jan|जनवरी|ஜனவரி) ))")     # "not on 4, 5", "4 aur 5 ko"
_TARIKH = r"(?:tarikh|tareekh|tarik|taarikh|tareek|तारीख|तारिख)"
_N_TARIKH = re.compile(rf"(?<= )({'|'.join(sorted((word for word in _TWELVE if word not in ('do', 'ek', 'दो', 'एक', 'one', 'two')), key=len, reverse=True))}|pehli|pahli|पहली|"
                       rf"(?:ek|do|एक|दो)(?= {_TARIKH} (?:ko|को|ke|के|ki|की|tak|तक|se|से|subah|sham|shaam|dopahar|सुबह|शाम|दोपहर|[|]|$))) (?={_TARIKH} )")
_NTH_IN_TAMIL = {word: number for number, words in enumerate((
    "unam untram unram ஒன்றாம் ஒண்ணாம் ஒன்னாம்", "rentam irantam இரண்டாம் ரெண்டாம்", "munam munram muntram மூன்றாம் மூணாம்", "nalam nangam nankam நான்காம் நாலாம்", "anjam aintam ஐந்தாம் அஞ்சாம்",
    "aram ஆறாம்", "elam yelam ஏழாம்", "etam எட்டாம்", "unbatam umbatam umpatam ஒன்பதாம் ஒம்பதாம்", "patam பத்தாம்",
    "patinunam patinuram patinunram patinuntram பதினொன்றாம் பதினோராம் பதினொண்ணாம் பதினொன்னாம்", "panentam panirantam panirentam panantam பன்னிரண்டாம் பன்னிரெண்டாம் பன்னெண்டாம்",
    "patimunam patimunram patimuntram patimunu பதிமூன்றாம் பதிமூணாம்", "patinalam patinangam patinankam patinalu பதினான்காம் பதினாலாம்", "patinanjam patinaintam patinanju பதினைந்தாம் பதினஞ்சாம்",
    "patinaram patinaru பதினாறாம்", "patinelam patinelu பதினேழாம்", "patinetam patinetu பதினெட்டாம்", "patumbatam patunbatam patumpatam patumbatu patunbatu பத்தொன்பதாம் பத்தொம்பதாம்",
    "irubatam irupatam iruvatam irubatu irupatu இருபதாம்"), start=1) for word in words.split()}
_THEDHI = re.compile(r"(?<= )(?:((?:iru[bpv]ath?|இருபத்|mup+ath?|முப்பத்)[^ |]*) )?([^ |\d]+) (th?[ae]*[ei]+[dt]h?t?h?[iy]|தேதி)(?=[^ |]*(?: |$))")


def _tamil_nth(word: str) -> int | None:
    """"padhinettaam" and "pathinettam" are both 18: Tamil in English letters has no fixed spelling."""
    if word.isascii():
        for sound, letter in (("zh", "l"), ("dh", "t"), ("th", "t"), ("d", "t"), ("o", "u")):
            word = word.replace(sound, letter)
        word = re.sub(r"(.)\1+", r"\1", word)
    return _NTH_IN_TAMIL.get(word)


def _dates_in_digits(text: str) -> str:
    """"fourth of january", "do tarikh ko" and "naalam thedhi" with the number in digits, as the rules below look for it."""
    text = _NTH_OF_MONTH.sub(lambda m: f"{_NTH_IN_ENGLISH[m.group(1)]} {m.group(2)}", text)
    text = _MONTH_NTH.sub(lambda m: f"{m.group(1)} {_NTH_IN_ENGLISH[m.group(2)]}", text)
    text = _COUNT_AND_MONTH.sub(lambda m: f"{_COUNTED[m.group(1)]} {m.group(2)}" if m.group(1) else f"{m.group(3)} {_COUNTED[m.group(4)]}", text)
    near = {(clock.today() + timedelta(days=ahead)).day for ahead in range(1, 15)}

    def on_the(match: re.Match) -> str:
        number = _NTH_IN_ENGLISH.get(match.group(2)) or int(match.group(2))
        return f"{match.group(1)} {number} th" if number in near else match.group()          # "on 5" in January, but not on the 20th
    text = _LIST_OF_DATES.sub(lambda m: re.sub(r"\d+", r"\g<0> th", re.sub(r" [|](?: (?:and|or))? ", " and ", m.group())) if {int(n) for n in re.findall(r"\d+", m.group())} <= near else m.group(), text)
    text = _ON_THE_NTH.sub(on_the, text)
    text = _N_TARIKH.sub(lambda m: f"{NUMBERS.get(m.group(1), 1)} ", text)

    def thedhi(match: re.Match) -> str:
        tens, number, date_word = match.groups()
        value = _tamil_nth(number)
        if not value:
            return match.group()
        value += 0 if not tens else 20 if tens[0] in "iஇ" else 30
        return f"{value} {'thedhi' if date_word.isascii() else date_word}"
    return _THEDHI.sub(thedhi, text)


def _hours_in_digits(text: str) -> str:
    return _HOUR_IN_WORDS.sub(lambda m: f"{m['sign']} {NUMBERS[m['english']]}" if m["sign"] else str(NUMBERS[m["other"]]), text)


_A_NAMED_DAY = "|".join(f"(?:{pattern.pattern.replace('(?<= )', '', 1).removesuffix('(?= )')})" for pattern in (*WEEKDAYS, *FESTIVALS.values()))
# "Monday pls, not before", "Pongal mudinju marunaal", "kal chhodo Monday subah"
_THEN_NOT_BEFORE = re.compile(rf"(?<= )({_A_NAMED_DAY}|(?:1[3-9]|2\d|3[01])(?:st|nd|rd|th)?) (?:(?:please|pls|plz|only|and|but|[|]) )*not (?:any )?(?:before|earlier)(?: (?:that|then|this|it|please|pls))?(?= (?:[|]|$))")
_THE_DAY_AFTER_IT = re.compile(rf"(?<= )({_A_NAMED_DAY})((?: [^ |]+){{0,2}}?) (?:marunal[^ ]*|maru nal[^ ]*|மறுநாள்[^ ]*|மறு நாள்[^ ]*)(?= )")
_DROP_THAT = re.compile(rf"(?<= )((?:{_A_NAMED_DAY}|kal|aaj|aj|parso|कल|आज|परसों|subah|sham|dopahar|सुबह|शाम|दोपहर|nalaiku|nalaikku|நாளைக்கு|இன்னைக்கு) (?:ko |को )?(?:chh?odo|chh?od do|chh?odiye|rehne do|rahne do|छोड़ो|छोड़ दो|छोड़िए|रहने दो|vidunga|விடுங்க)) (?=[^ |])")


_BEFORE_THAT_DAY = re.compile(rf"(?<! not)(?<! dont)(?<! nothing)(?<! nahi)(?:(?<= any day)|(?<= any morning)|(?<= any evening)|(?<= any afternoon)|(?<! day)(?<! days)(?<! night)(?<! evening)(?<! eve)(?<! morning)(?<! afternoon)) before (?:(?:the|this|next|coming) )?(?:{_A_NAMED_DAY})(?= )"
                              rf"|(?<= )(?:{_A_NAMED_DAY}) (?:(?:se|ke|k|ku|kku|से|के|க்கு) )?(?:pehle|pahle|phle|pehele|पहले|munnadi|munnadiye|munnala|munna|முன்னாடி|முன்னாடியே|முன்னால|முன்பு|முன்)"
                              r"(?! (?:(?:to|bilkul|hi|please|pls|तो) )*(?:mat|na|nahi|nahin|nhi|nai|not|मत|ना|न|नहीं|नही|vendam|venam|vendaam|venaam|varadh|varath|வேண்டாம்|வேணாம்|வராதீங்க|வர))(?= )")


def wants_it_before(words: Words) -> bool:
    """"Send it before Friday": Friday is too late, so the first day we have is the right one to offer."""
    return bool(_BEFORE_THAT_DAY.search(f" {words.text.strip()} "))


_NIGHT_BEFORE_IT = re.compile(rf"(?<= )(?<!any )(evening|night|morning|afternoon) before (?:the )?({_A_NAMED_DAY})(?= )")
_ONE_DAY_BEFORE_IT = re.compile(rf"(?<= )({_A_NAMED_DAY}) (?:(?:(?:se|ke|से|के) )?(?:ek|1|एक) din (?:pehle|pahle|phle)|(?:(?:से|के) )?एक दिन पहले|(?:(?:ku|kku|க்கு) )?(?:mun[dt]h?ina|மு[நன்]+[தத்]+[ிைய]+ன?) (?:nal|naal|நாள்))[^ |]*(?= )")


def _in_our_order(text: str) -> str:
    """Some ways to name a day that the rules below read in another order."""
    text = _ONE_DAY_BEFORE_IT.sub(r"day before \1", _NIGHT_BEFORE_IT.sub(r"day before \2 \1", text))
    return _DROP_THAT.sub(r"\1 | ", _THE_DAY_AFTER_IT.sub(r"\1\2 next day", _THEN_NOT_BEFORE.sub(r"not before \1", text)))


def read_when(words: Words, expecting: str = "") -> When:
    text, plain = _should_come(_tamil_ku(_in_our_order(_hours_in_digits(_dates_in_digits(words.text))))), ""
    if expecting in ("when", "confirm"):
        text, plain = _number_said_plainly(text, _tamil_ku(Words(words.raw).text))
    text = _date_beside(_TA.sub(lambda m: f"{m.group(1)} {'तारीख' if m.group(2) == 'ता' else 'tarikh'}{' ~' if m.group(3) else ''}", text))
    text = TYPING.sub(lambda m: " ".join("|" for _ in m.group().split()), _without_polite_no(text))
    text = _without_other_noes(_NOT_SO.sub(r"\1 |", _without_last_time(text)))
    text = _ANY_BUT.sub(r"\1 not ", text)
    text = _without_since(_SAYING_SINCE.sub(_tildes, text))
    text = _TIME_IN_NAME.sub("~ ~", text)
    text = _BUSY_WITH.sub(lambda match: " busy" + " ~" * (match.group().count(" ") - 1), text)
    for match in OTHERWISE.finditer(text):           # "Friday, if not then Saturday": two choices, the first one counts
        if _find(text[:match.start()]) and _find(" " + text[match.end():].lstrip()):
            text = text[:match.start()] + "~ or" + text[match.end():]
    text = OTHERWISE.sub("| |", text)
    text = _UNTIL_NIGHT.sub(r" \g<1>~ ", _UNTIL_NIGHT_TAK.sub(r" ~ \1 ", text))
    text = _HALF_DAY.sub(lambda m: f" {'first' if m.group(1) == '1' else 'second'} half ~ ", text)
    text = _PLEA.sub(r" \1 ~ ", text)
    text = _REASON.sub(" | ", text)
    text = _CORRECTED.sub(" | | ", text)
    text = _WHOEVER.sub(_tildes, _BACK_AROUND.sub(_tildes, text))
    for match in _TILL_THEN.finditer(text):
        start, end = text.rfind("|", 0, match.start() + 1) + 1, (text.find("|", match.end() - 1) + 1 or len(text) + 1) - 1
        text = text[:start] + _NOT_THERE.sub(_tildes, AWAY.sub(_tildes, text[start:end])) + text[end:]
    text = NEW_CLAUSE.sub(lambda m: " ".join("|" for _ in m.group().split()), text)
    text, weekdays_away = _WEEKDAYS_AWAY.subn(_tildes, _OR_NOT.sub(_tildes, text))
    text = _free_after(text)
    mentions = _join(_find(text, expecting in ("when", "confirm")), text)
    for index, mention in enumerate(mentions):
        before = text[mentions[index - 1].end if index else 0:mention.start]
        after = text[mention.end:mentions[index + 1].start if index + 1 < len(mentions) else len(text)]
        if index + 1 < len(mentions):
            after = NOT_NEXT.sub("", after)
            if after.strip() in ("after", "post"):       # "Wednesday after lunch": the "after" belongs to the lunch
                after = " "
        if index + 1 < len(mentions) and _told_before(mention, mentions[index + 1], after, text):
            after = " "
        if mention.slot in SLOTS and re.match(r"(?:till|until|upto) ", text[mention.start:]) and AFTER_THAT.match(after.replace(" |", "")):
            mention.slot = SLOTS[min(SLOTS.index(mention.slot) + 1, 2)]      # "meetings till 5, after that only"
        if index and _busy_then(mentions[index - 1], mention, before, text):
            before = " "
        clause = before.rsplit("|", 1)[-1]
        if _WHY_BEFORE.search(clause) or _WHY_AFTER.match(after) or expecting == "confirm" and _is_echo(mention, mentions[index + 1:], text, words):
            mention.verdict = "ignored"
            continue
        if not _YESTERDAY_TOO.fullmatch(text[mention.start:mention.end]) and not _SOMEBODY.search(text[:mention.start].rsplit("|", 1)[-1]):
            after = _I_SAID.sub(_tildes, after, count=1) if _I_SAID.match(after) else after
        if index and "|" not in before and _alike(mentions[index - 1], mention):      # "not in the morning, evening"
            before = _WONT_DO_THAT.sub("", before)
        before = _LEAVE_THAT.sub("", _WONT_DO_SO.sub("", before))
        _judge(mention, before.rsplit("|", 1)[-1], after, f" {text[mention.start:mention.end]} ")
    for one, other in zip(mentions, mentions[1:]):     # "today and tomorrow I am out": both days are gone
        if one.day and other.day and one.verdict == "wanted" and other.verdict == "ruled_out" and _AND.fullmatch(text[one.end:other.start]) \
                and not _signals(text[:one.start].rpartition("|")[2]):
            one.verdict = "ruled_out"
    _share_the_not(mentions, text)
    early, named = False, {m.slot for m in mentions if m.slot in SLOTS and not m.hour and m.verdict == "wanted"}
    for mention in mentions:                          # "subah bola hai maine, 6 baje": six in the morning
        if mention.hour and mention.slot == "evening" and named == {"morning"}:
            mention.slot, early = "morning", mention.hour < 8
            mention.hour = 0
    result = When(plain=plain, odd=early, weekend_only=bool(weekdays_away) and any(m.day and m.day.weekday() > 4 for m in mentions))
    for mention in mentions:
        first = text.count(" ", 0, mention.start) - 1
        result.places.update(range(first, first + len(text[mention.start:mention.end].split())))
    for mention in mentions:                          # "din me" means before the evening
        if mention.slot == "daytime":
            if mention.verdict != "ignored":
                result.not_slots |= {"evening"} if mention.verdict == "wanted" else set(SLOTS[:2])
            mention.slot, mention.verdict = "", "wanted" if mention.day and mention.verdict != "ignored" else "ignored"
    for mention in [m for m in mentions if m.week]:     # "not this week" means Monday at the earliest, unless they name a day
        if mention.verdict == "ruled_out" and not any(m.day and m.verdict == "wanted" for m in mentions):
            today = clock.today()
            mention.day, mention.earliest, mention.verdict = today + timedelta(days=7 - today.weekday()), True, "wanted"
        else:
            mention.verdict = "ignored"
    wanted = [m for m in mentions if m.verdict == "wanted"]
    days, slots = [m for m in wanted if m.day], [m for m in wanted if m.slot]
    gone = min((m.day for m in mentions if m.day and m.verdict == "ruled_out"), default=None)
    before_that = [m for m in days if not m.earliest and gone and m.day < gone]
    if before_that and any(m.earliest for m in days):  # "come today, I leave tomorrow for 4 days"
        days = before_that
    result.day = _choose(days, text).day if days else None
    result.several = len({mention.day for mention in days}) > 1
    result.earliest = bool(days) and _choose(days, text).earliest
    result.slot = _choose(slots, text).slot if slots else ""
    result.hour = _choose(slots, text).hour if slots and not named else 0
    for mention in mentions:
        if mention.verdict != "ruled_out":
            continue
        if mention.day and not mention.slot:
            result.not_days.add(mention.day)
        elif mention.slot and (not mention.day or result.day in (None, mention.day)):
            result.day = result.day or mention.day    # "not tomorrow morning" still leaves the rest of tomorrow
            result.not_slots.add(mention.slot)
    if result.day and (not result.earliest or result.slot == "evening") and AFTER_THAT.search(text[mentions[-1].end:]):
        result.day = _next_open_day(result.day)
        if "|" not in text[_choose(days, text).end:mentions[-1].start]:       # "I am back on the 1st at night": that is when they come, and not we
            result.slot, result.hour = "", 0
    result.not_days.discard(result.day)
    result.mismatch = _another_weekday(text, result.day, result.not_days)
    result.not_slots.discard(result.slot)
    return result


# "At the office till 6", "6 baje tak office", "busy till evening": they are free after that.
_UNTIL_THEN = re.compile(
    rf"(?<= )(?<!\d )(?:(?:till|until|til|upto|up to) (?:(?P<h>\d{{1,2}})(?:[:.]\d\d)?(?P<unit> ?(?:am|pm|o ?clock|baje))?(?! ?(?:th|st|nd|rd|{_MONTH}|days?|weeks?|tarikh|date)\b)"
    r"|(?:the |late )?(?P<word>evening|eve|noon|lunch|afternoon|shaam|sham))"
    r"|(?:\d{1,2}(?: baje| बजे| mani| மணி)? (?:se|से|to|mudhal|முதல்) )?(?:(?:shaam|sham|शाम|saayangalam|sayangalam|sayandhiram|சாயங்காலம்|சாயந்திரம்|மாலை) )?(?P<h2>\d{1,2})(?:[:.]\d\d)?(?P<unit2> ?(?:am|pm|baje|bje|baj|बजे|mani|மணி))"
    r" (?:tak|tk|तक|varai[^ ]*|வரை[^ ]*)"
    r"|(?P<word2>shaam|sham|evening|शाम|dopahar|dupahar|दोपहर|saayangalam|sayangalam|sayandhiram|சாயங்காலம்|சாயந்திரம்|மாலை|madhiyam|மதியம்) (?:tak|tk|तक|varai[^ ]*|வரை[^ ]*))(?= )")
_AT_WORK = phrases("""busy*, bussy, bizy, office*, duty*, shift*, work, working, job, college*, school*, class, classes, meeting*, out, away, outside, kaam, kam, bahar*, velai*, veliya*, veliye*,
    ऑफिस*, ड्यूटी*, काम, मीटिंग*, व्यस्त*, बिजी*, बाहर*, कॉलेज*, स्कूल*, क्लास*, ஆபீஸ்*, ஆபிஸ்*, ஆஃபீஸ்*, டியூட்டி*, வேலை*, வெளிய*, மீட்டிங்*, காலேஜ்*, ஸ்கூல்*, கிளாஸ்*, பிஸி*""")
_AT_HOME = phrases("home, free, available, open, ghar*, gharpe, khali*, khula*, veetla*, veetula*, vitla*, घर*, फ्री*, खाली*, खुला*, வீட்ல*, வீட்டில*, வீட்டுல*, ஃப்ரீ*, ப்ரீ*")
_NOT_THERE = phrases("not, wont, cant, cannot, nobody, no one, noone, no, nahi*, nahin*, nhi, नहीं*, नही, illa*, ille, மாட்*, maat*, mat*, இல்ல*, யாரும்*, yarum*")
_BRING = phrases("deliver*, send*, bring*, come*, drop*, bhej*, ao, aao, ana, aana, aaiye*, aiye*, lao, le ao*, le ana*, भेज*, आओ, आना, आइए*, लाओ, ले आ*, anup*, kondu*, vanga*, vaanga*, varalam*, அனுப்*, கொண்டு*, வாங்க*, வரலாம்*")
_AFTERWARDS = phrases("after, afterwards, then, uske bad*, us ke bad*, bad*, baad*, उसके बाद*, के बाद*, बाद*, apram*, appuram*, aprom*, piragu*, pinnadi*, அப்புறம்*, அப்பறம்*, பிறகு*")
_TRAVELS = phrases("station, town, city, village, native, trip, vacation, holiday*, travel*, gaon*, गांव*, ooru*, oorla*, ஊரு*, ஊர்ல*")


_NOW = re.compile(r" (?:now|abhi|turant|immediately|asap|right away|ippo\w*|ippa\w*|ipo\w*|udane|odane|अभी|तुरंत|फौरन|फ़ौरन|इसी वक्त|இப்ப\S*|இப்போ\S*|உடனே\S*)(?= )")


def names(message: str, day: date) -> bool:
    """The message has the weekday or the number of this day."""
    text = f" {Words(message).text.strip()} "
    return bool(WEEKDAYS[day.weekday()].search(text) or re.search(rf"(?<!\d){day.day}(?!\d)", text))


def names_a_festival(message: str) -> bool:
    text = f" {Words(message).text.strip()} "
    return any(pattern.search(text) for pattern in FESTIVALS.values())


def can_mean(message: str, day: date) -> bool:
    """The message has a word that can stand for this day: today, tomorrow, the day after, its weekday or its number. For today, "now" will do."""
    text = f" {Words(message).text.strip()} "
    return any(DAYS[ahead].search(text) for ahead in (0, 1, 2)) or names(message, day) or day == clock.today() and bool(_NOW.search(text))


_BACK = re.compile(r" (?:back|return\w*|laut\w*|(?:wapas|vapas|vapis|wapis) (?:aa|aunga|aaunga|aaungi|aayenge)\w*|लौट\S*|वापस (?:आ|पहुँच|पहुंच)\S*|thirumb\w*|திரும்ப\S*)(?= )")


# "18 night dhaan Chennai varuvom", "18 ki raat ko pahunchenge"
_ARRIVING_AT_NIGHT = re.compile(r" (?:night|nite|iravu|இரவு|ராத்திரி|நைட்|raat|rat|रात) (?:[^ |]+ ){0,4}?(?:varuv[^ ]*|varom|varen|varrom|வருவ[^ ]*|வர்றோம்|வரோம்|வரேன்|pahunch[^ ]*|pohoch[^ ]*|पहुंच[^ ]*|reach[^ ]*|land[^ ]*|arriv[^ ]*) ")


def tells_when_they_are_back(message: str) -> bool:
    """"We are back Thursday night, so Friday is the earliest": the night is not the time of the visit."""
    text = f" {Words(message).text.strip()} "
    return bool(_BACK.search(text) or _ARRIVING_AT_NIGHT.search(text))


def _free_after(text: str) -> str:
    """Puts the time from which they are free in place of the hours in which they are not. The number of words stays the same."""
    for match in _UNTIL_THEN.finditer(text):
        start, end = text.rfind("|", 0, match.start()) + 1, text.find("|", match.end())
        end = end if end > 0 else len(text)
        head, behind, later = text[start:match.start()], text[match.end():end], text[end:]
        clause, slot = f"{head}~{behind}", _slot_from(match)
        busy = _NOT_THERE.search(clause) if _AT_HOME.search(clause) else _AT_WORK.search(clause)
        to_work = _BRING.search(clause) and not _AFTERWARDS.search(clause)         # "deliver it to my office till 6"
        if busy and slot and not to_work and not _TRAVELS.search(clause):
            free = " ".join(["~"] * (len(match.group().split()) - 1) + [slot])
            return text[:start] + _blank(head) + free + _blank(behind) + AFTER_THAT.sub(_tildes, later, count=1)
    return text


def _slot_from(match) -> str:
    """The first part of the day after "till 6"."""
    word, hour = match["word"] or match["word2"], int(match["h"] or match["h2"] or 0)
    unit = (match["unit"] or match["unit2"] or "").strip()
    if word:
        return "afternoon" if word in ("noon", "lunch") else "evening"
    if not 1 <= hour <= 12 or unit == "pm" and 9 <= hour <= 11 or not unit and hour == 9:
        return ""                                    # "till 9" leaves nothing of the day, or all of it
    if unit == "am" or 9 <= hour <= 11:
        return "morning" if hour <= 9 else "afternoon"
    return "afternoon" if hour in (12, 1, 2) else "evening"


def _without_since(text: str) -> str:
    """Takes "since morning" out, when the words around it say what has gone on since then. "From tomorrow morning I am home" stays."""
    for match in reversed(list(_SINCE.finditer(text))):
        before, after = text[:match.start()].rpartition("|")[2].split(), text[match.end():].partition("|")[0].split()
        if match["sure"] or _GOES_ON.search(f" {' '.join(before[-4:])} ~ {' '.join(after[:6])} "):
            text = text[:match.start()] + _tildes(match) + text[match.end():]
    return text


def _blank(text: str) -> str:
    for pattern in (AWAY, _AT_WORK, _AT_HOME, _NOT_THERE, SEND, AFTER_THAT, _AFTERWARDS):
        text = pattern.sub(_tildes, text)
    return text


def _tildes(match) -> str:
    return re.sub(r"[^ ]+", "~", match.group())


def _busy_then(last: Mention, mention: Mention, between: str, text: str) -> bool:
    """"Subah kaam rehta hai dopahar ko": the work is in the morning, so it says nothing against the afternoon."""
    return _away_between(last, mention, between) and not _signals(text[:last.start].rsplit("|", 1)[-1])


def _told_before(mention: Mention, following: Mention, between: str, text: str) -> bool:
    """"Come tomorrow not home friday": the verb comes first, so "not home" is about Friday."""
    return _away_between(mention, following, between) and bool(SEND.search(text[:mention.start].rsplit("|", 1)[-1]))


def _away_between(first: Mention, second: Mention, between: str) -> bool:
    return bool(_alike(first, second) and "|" not in between and AWAY.search(between) and not OR.search(between))


def _alike(first: Mention, second: Mention) -> bool:
    return bool((first.slot and second.slot) or (first.day and second.day))


def _choose(options: list, text: str):
    """The last one said is what they settled on, except in "tomorrow or Friday", where any will do."""
    either = len(options) > 1 and re.search(rf"{OR.pattern}|^/$", text[options[0].end:options[-1].start])
    return options[0] if either else options[-1]


# "I leave at 11", "11 ke baad office nikalna hai": at home until then, away after it.
LEAVE = phrases("i go to office*, i go to work*, i go to college*, office poiduv*, office poyiduv*, office ku poiduv*, office ku poyiduv*, ஆபீஸ் போயிடு*, ஆபீஸ் போய்டு*, ஆபீஸ் போயிருவேன்*, ஆபீஸுக்கு போயிடு*, office chala jata*, office chali jati*, ऑफिस चला जाता*, ऑफिस चली जाती*, i leave, we leave, i have to leave, i need to leave, i will leave, i am leaving, im leaving, leave for work, leave for office, leave for college, leaving for work, leaving for office, office nikal*, ghar se nikal*, nikal jata*, nikal jati*, nikal jaunga*, nikal jaungi*, nikalna hai, nikalna h, ऑफिस निकल*, घर से निकल*, निकल जाता*, निकल जाती*, निकल जाऊ*, निकलना है, office kelamb*, office kilamb*, kelambiduven*, kilambiduven*, ஆபீஸ் கிளம்ப*, கிளம்பிடுவேன்*, கிளம்பிடுவோம்*")
# Said about the visit, and neither a yes nor a no to the day.
_ASIDE = re.compile(r" (?:(?:likhna|likhni|bolna|kehna|kahna|batana|matlab|लिखना|लिखनी|बोलना|कहना|बताना|मतलब) (?:tha|thi|था|थी)|(?:उससे|उस से|usse|us se) (?:पहले|pehle|phle) (?:घर (?:पे|पर) |ghar (?:pe|par) )?(?:कोई |koi )?(?:नहीं|nahi)(?: (?:मिलेगा|रहेगा|होगा|milega|rahega|hoga))?|(?:is |are |was |hai )?(?:my |the |your )?last (?:chance|time|warning)|(?:and |but |please |pls )?(?:do not|dont) (?:be|come|get) late|(?:do not|dont) (?:miss|forget|delay)|late mat (?:karna|hona|ana)|der mat karna|bhul(?:na)? mat|last (?:chance|time)|without fail|(?:my|the|your|ur) last)(?= )")
# "Evening, I am at the office in the morning": the office belongs to the morning.
_OF_THE_NEXT = re.compile(r"^[^|]* (?:in the|during the|on|every|at) $")
# "You remembered me after ten days": how long it took, not when to come.
_REMEMBERED = phrases("remember*, yaad*, yad aa*, yad ay*, yad aya*, woke up, wake up, याद*, ஞாபகம்*, நினைவு*, nyabagam*, nyabaga*, gnabagam*, niyabagam*, nenapu*")
_FUTURE = re.compile(r" (?:tomorrow|tomorow|day after tomorrow|nalai\w*|நாளை\w*|நாளைக்கு) ")


# Between two days of one list. The word is empty for a comma.
_NEXT_IN_LIST = re.compile(rf"(?:/| (?:\| )?(?:(?P<word>{_LINK}) )?(?:(?:on|the) )?)")


_BOTH_DAYS = re.compile(r" (?:\| )?(?:both(?: the| these| of these)? days|dono(?: hi)? din|दोनों(?: ही)? दिन|(?:ரெண்டு|இரண்டு|rendu|irandu|rendu) (?:நாள|naal|nal)[^ ]*) ")


_POLITE = re.compile(r"(?<= )(?:please|pls|plz|sir|ji|bhai|bro|thanks|प्लीज़?|जी|ப்ளீஸ்) (?=(?:[^ ]+ )?$)")


def _share_the_not(mentions: list[Mention], text: str) -> None:
    """ "Not on Tuesday or Wednesday", "away on 22, 23 and 24", "22, 23 nahi": the "not" counts for the whole list."""
    index = 0
    while index < len(mentions):
        chain, words = [mentions[index]], []
        for other in mentions[index + 1:]:
            link = _NEXT_IN_LIST.fullmatch(text[chain[-1].end:other.start])
            if not link or not other.day or not chain[0].day or chain[-1].slot:
                break
            chain.append(other)
            words.append(bool(link["word"]))
        index += len(chain)
        if len(chain) < 2:
            continue
        if _BOTH_DAYS.match(text[chain[-1].end:]) and any(m.verdict == "ruled_out" for m in chain) and not any(m.slot for m in chain):
            for mention in chain:                    # "Tuesday, Wednesday both days I am on duty"
                mention.verdict = "ruled_out"
            continue
        numbers = all(text[m.start].isdigit() for m in chain)
        if chain[-1].verdict == "ruled_out" and numbers and all(m.verdict == "wanted" for m in chain[:-1]):
            ends_with_no = re.match(r" (?:(?:ko|dono|tarikh|tareekh|dates?|को|दोनों|तारीख|தேதி[^ ]*) )*(?:nahi|nahin|nhi|not|no|नहीं|नही|illa|illai|vendam|venam|இல்ல|இல்லை|வேண்டாம்|வேணாம்) ", text[chain[-1].end:])
            if ends_with_no and all(one.day < other.day for one, other in zip(chain, chain[1:])):
                for mention in chain:                # "22, 23 nahi", but not "24, on 23 I am away" or "24, 23 nahi"
                    mention.verdict = "ruled_out"
            continue
        elif chain[0].verdict != "ruled_out" or any(m.verdict != "wanted" or m.slot for m in chain[1:]):
            continue
        elif words[0]:                               # "not today or tomorrow, Thursday"
            shared = chain[:([*words, False]).index(False) + 1]
        elif _LISTED.search(text[:chain[0].start]):
            shared = chain
        elif any(words) and chain[0].day - clock.today() > timedelta(days=1):        # but "not today, Thursday or Friday"
            shared = chain[:len(words) - words[::-1].index(True) + 1]
        else:
            continue
        after = mentions.index(shared[-1]) + 1
        rest = text[shared[-1].end:mentions[after].start if after < len(mentions) else len(text)]
        if not _signals(_POLITE.sub("", rest.partition("|")[0])):     # but "not Tuesday and Wednesday is fine"
            for mention in shared:
                mention.verdict = "ruled_out"


_LISTED = re.compile(r" (?:on|except|excluding|avoid|skip|any day but) $")
_AND = re.compile(r" (?:and|n|aur|ya|या|or|और|மற்றும்|um|yum)? ?")
_IF, _IS_NOT = re.compile(r" (?:if|agar|agr|अगर) $"), re.compile(r"^ (?:(?:tak|तक|ko|को) )?(?:nahi|nahin|nhi|nai|not|नहीं|नही) ")


# "Kal lunch se pehle", "மதிய சாப்பாட்டுக்கு முன்னாடி": here "before" stands behind the time.
_COMES_BEFORE = re.compile(r" (?P<meal>(?:(?:ke|के) (?:khane|khana|khaane|lunch|bhojan|खाने|भोजन|लंच)|சாப்பா[^ ]*|sap+a+t[^ ]*) )?(?:ku |kku |க்கு )?(?:(?:se|ke|से|के) (?:pehle|pahle|phle|pehele|पहले)|முன்[^ ]*|mun+a[^ ]*)(?= )")


_BESIDE_A_TIME = re.compile(r" (?:on|in|at|the|ko|को|ku|kku|க்கு|la|ல|please|pls|plz|never|mind|ok|okay|sorry|ji|hi|also|bhi|sir|bhai|pa) (?=(?:[^ ]+ )*$)")


def names_only_a_time(text: str) -> bool:
    """Is this part of a message a day or a time and nothing else?"""
    text = f" {text.strip()} "
    found = _find(text, True)
    for mention in found:
        text = text[:mention.start] + "~" * (mention.end - mention.start) + text[mention.end:]
    while _BESIDE_A_TIME.search(text):
        text = _BESIDE_A_TIME.sub(" ", text)
    return bool(found) and not text.strip(" ~")


# "Sunday won't work, so Wednesday": the "won't" belongs to the day before it, not to the one after it.
_WONT_DO = (r"(?:(?:nahi|nahin|nhi|nai|नहीं|नही) (?:hoga|hogi|hota|hoti|hua|hui|ho (?:payega|paega|payegi|sakta|sakega|pa raha|pa rahi)|chalega|jamega|होगा|होगी|होता|होती|हुआ|हुई|हो (?:पाएगा|पायेगा|पाएगी|सकता|सकेगा)|चलेगा|जमेगा)"
            r"|not possible|(?:not|wont|doesnt|didnt|cant) (?:work|do|suit)|mudiyadh?u|mudiyathu|mudiyala|mudiyalai|முடியாது|முடியல|முடியலை|முடியாதுங்க|sari ?varadhu|sari ?varathu|சரி ?வராது)")
_WONT_DO_SO = re.compile(rf"^.* {_WONT_DO}(?: [|~])* (?:to|toh|tho|tab|then|so|तो|तब)(?= )")
_WONT_DO_THAT = re.compile(rf"^.* {_WONT_DO}(?: (?:to|toh|phir|fir|then|so|na|naa|तो|फिर|ना|~))*(?= )")
# "No, leave the return, I will pay cash tomorrow": what they turn down is over before the day comes.
_LEAVE_THAT = re.compile(r"^.* (?:nahi|nahin|nhi|no|not|illa|ila|vendam|venam|नहीं|नही|இல்ல|இல்லை|வேண்டாம்|வேணாம்) (?:rehne do|rahne do|rehne dijiye|chhodo|chodo|vidunga|vidungo|vidu|रहने दो|रहने दीजिए|छोडो|விடுங்க|விடுங்கோ|விடு)(?= (?:[^ |]+ ){1,6}$)")


def _judge(mention: Mention, before: str, after: str, spoken: str = "") -> None:
    """Decides what the words around a day say about it. "before" ends at the last clause break."""
    same_clause, _, next_clause = after.partition("|")
    if mention.earliest:
        if _REMEMBERED.search(before + same_clause):
            mention.verdict = "ignored"
        return
    before, after = _ASIDE.sub(" ~", IN_PLACE_OF.sub(" ", before)), _ASIDE.sub(" ~", after)
    same_clause, _, next_clause = after.partition("|")
    if mention.slot in SLOTS and not mention.day and (LEAVE.search(before) or LEAVE.search(same_clause)):
        if re.search(r" before (?:[^ |]+ ){0,5}$", before):                       # "before I leave for work at 11"
            mention.slot = SLOTS[max(SLOTS.index(mention.slot) - 1, 0)]
        else:
            mention.verdict = "ignored"
        return
    if mention.day and (re.search(r" not (?:until|till|before) $", before) or _NOT_BEFORE_IT.match(after)):
        return
    if mention.day and before.endswith(" before ") and AWAY.search(before):      # "no one is home before Tuesday"
        mention.earliest = True
        return
    until = UNTIL.match(after, 1) or re.search(r" (?:until|till|til|upto|up to) $", before)
    if mention.day and until and (AWAY.search(before) or AWAY.search(same_clause)):   # "busy until Friday"
        then = re.search(r" (?:then|that day|usi din|us din|tab|उसी दिन|annaiku) ", f" {next_clause} ")
        if mention.slot:                                                          # "out till evening tomorrow"
            mention.slot, mention.earliest = "evening", True
            return
        mention.day, mention.earliest = mention.day if then else _next_open_day(mention.day), True
        return
    past_it = re.match(r" (?:(?:ku|kku|க்கு) )?", after)
    if mention.day and not mention.slot and (AFTER.match(after, past_it.end() if past_it else 1) or re.search(r" (?:after|post)(?: the)? $", before)):
        mention.day, mention.earliest = _next_open_day(mention.day), True
        return
    before_it = _COMES_BEFORE.match(after)
    if mention.slot in SLOTS and (before_it or not mention.day and BEFORE.match(after, 1)) and re.search(r"\d(?: ?(?:baje|bje|बजे|mani[^ ]*|மணி[^ ]*|o ?clock|pm|am|ku|kku|க்கு))* $", f"{spoken.strip()} "):
        return                                       # "5 baje se pehle", "1 to 3 kulla": the hours were already read as "before 5" and "1 to 3"
    if mention.slot in SLOTS and before_it and not (before_it["meal"] and mention.slot != "afternoon"):
        if not any(answer == "no" for _, answer in _signals(same_clause[before_it.end() - 1:])[:1]):     # "lunch se pehle mat aana"
            mention.slot = SLOTS[max(SLOTS.index(mention.slot) - 1, 0)]
        return
    if mention.slot in SLOTS and before.endswith(" not before "):
        return
    slot_first = mention.slot in SLOTS and (not mention.day or SLOT_WORDS[mention.slot].match(spoken, 1))
    if slot_first and before.endswith(" before ") or mention.slot in SLOTS and not mention.day and BEFORE.match(after, 1):
        mention.slot = SLOTS[max(SLOTS.index(mention.slot) - 1, 0)]
        return
    if mention.day and (BACK.search(before) or BACK.search(same_clause)):
        mention.earliest = True
        return
    receiver = RECEIVER.search(same_clause)
    away = [match.end() for match in AWAY.finditer(before)]
    if not receiver and away and not AWAY.search(same_clause):    # "I am out but my mother is home tomorrow"
        receiver = RECEIVER.search(before, away[-1] - 1)
    if not receiver and (AWAY.search(same_clause) or AWAY.search(before)):    # "I am out tomorrow, but my mother will be there"
        receiver = RECEIVER.search(next_clause)
    if receiver and not RULED_OUT.search(f" {receiver.group()} "):
        return
    if NOT_NEXT.search(before):
        mention.verdict = "ignored" if before.endswith(" than ") and "rather" not in before and "other" not in before else "ruled_out"
        return
    before = SAYS_NO.sub("", before) or " "
    if _IF.search(before) and _IS_NOT.match(same_clause):      # "agar kal nahi aaye to cancel kar dena"
        mention.verdict = "ruled_out"
        return
    past, send = PAST.search(same_clause), SEND.search(same_clause)
    if past and not _FUTURE.search(spoken) and (not send or past.start() < send.start()):
        mention.verdict = "ignored"      # "kal aaye the" is yesterday
        return
    said = _signals(same_clause)[:2]     # Hindi and Tamil put "no" after the verb ("bhejna mat")
    if not said:
        gone = [match.start() for match in PAST.finditer(before)]
        said = _signals(before)[-2:]
        if gone and not _FUTURE.search(spoken) and not any(position > gone[-1] for position, _ in said):
            mention.verdict = "ignored"  # "nobody came kal"
            return
    if not said and not _OF_THE_NEXT.search(next_clause):
        said = _signals(f" {next_clause.partition('|')[0].strip()} ")[:1]
    if any(answer == "no" for _, answer in said):
        mention.verdict = "ruled_out"


# A bare number above 12 is a date and no hour in "23 ke baad" and "not before 24".
_DATE_AS_LIMIT = re.compile(r"(?<= )(?P<n>1[3-9]|2\d|3[01])(?= (?:(?:ke|k|के|ku|kku|க்கு) (?:bad|baad|बाद|apram|appuram|aprom|apparam|அப்புறம்|பிறகு)|(?:se|ke|से|के|ku|kku|க்கு) "
                            r"(?:pehle|pahle|phle|पहले|munnadi|munna|முன்னாடி) (?:mat|na|nahi|nahin|nhi|मत|ना|नहीं|नही|vendam|venam|வேண்டாம்|வேணாம்))(?: |$))"
                            r"|(?:(?<= after )|(?<= not before ))(?P<m>1[3-9]|2\d|3[01])(?= (?:[|]|$|only|please|pls|ok|if))")

# "Thursday se pehle nahi": Thursday is the first day that suits them.
_NOT_BEFORE_IT = re.compile(r" (?:(?:ko|ke|se|ku|kku|से|के|க்கு) )*(?:pehle|pahle|phle|pehele|पहले|munnadi|munnadiye|munnala|munna|முன்னாடி|முன்னாடியே|முன்னால|முன்பு|முன்) (?:(?:to|bilkul|hi|please|pls|तो|please) )*"
                            r"(?:mat|na|nahi|nahin|nhi|nai|not possible|मत|ना|न|नहीं|नही|vendam|venam|vendaam|venaam|varadh[^ |]*|varath[^ |]*|வேண்டாம்|வேணாம்|வராதீங்க|வர வேண்டாம்|வர வேணாம்) ")


# "Don't come in the morning please": the "please" goes with the "don't".
_POLITE_NO = re.compile(r"(?<= )(?:(?:dont|do not|never|cant|cannot|not|no need to|no delivery|no visit) (?:(?:let|come|send|deliver|bring|dispatch|visit|ship|schedule|book|possible|ok|good|free|available)[^ ]* )?(?:(?:in|on|at|the|it|by|this|that|for|me|parcel|order|a|any|your|rider|driver|courier|delivery|boy|guy|man|person|anyone|anybody|someone|somebody|come) )*"
                        r"|(?:mat|nahi|mt|मत|नहीं) (?:aana|ana|aao|ao|aiye|aaiye|bhejo|bhejna|lana|lao|आना|आओ|भेजो|भेजना|लाना) |(?:வராதீங்க|அனுப்பாதீங்க|வேண்டாம்|varadheenga|varadhinga|anuppadheenga|vendam) )"
                        r"(?:[^ |~]+ ){1,2}(?P<polite>please|pls|plz|ok|okay|sir|pa|ப்ளீஸ்|प्लीज|प्लीज़)(?= (?:[|]|$))")


_NO_ANSWER = re.compile(r"(?<= )(?:(?:reply|answer|response|jawab|javab|jawaab|जवाब|रिप्लाई|bathil|badhil|pathil|badhile|pathile|பதில்|பதிலே|ரிப்ளை) (?:(?:hi|bhi|to|ही|भी|तो|ye|e|kuda|கூட) )*(?:nahi|nahin|nhi|नहीं|illa|illai|ila|varala|varale|kudukala|sollala|இல்ல|இல்லை|வரல|வரவில்லை|குடுக்கல|சொல்லல)|(?:no|not any|didnt|did not|never) (?:get |got |give |gave |given |any |a |even )*(?:reply|answer|response|replied|answered))(?= )")


def _without_polite_no(text: str) -> str:
    text = _NO_ANSWER.sub(_tildes, text)
    return _POLITE_NO.sub(lambda m: m.group()[:m.start("polite") - m.start()] + "~" * len(m["polite"]), text)


_WHO_BRINGS_IT = re.compile(r"(?<= )(?:delivery|courier|डिलीवरी|डिलिवरी|டெலிவரி) (?:boys?|guys?|man|men|person|people|partner|agent|executive|wal[aei]|bhaiya|anna|aal|बॉय|वाल[ाेी]|मैन|பாய[^ |]*|ஆள[^ |]*)(?= )")


def _signals(text: str) -> list:
    """(position, "yes" or "no") for each telling word, in order."""
    found = []
    text = _LEFT_WITH.sub(lambda m: " " + "~" * (len(m.group()) - 1), text)
    text = _WHO_BRINGS_IT.sub(lambda m: "~" * len(m.group()), text)      # the "deliver" in "delivery boy" sends nothing
    for pattern, answer in ((FINE, "yes"), (AWAY, "no"), (RULED_OUT, "no"), (_SKIP_IT, "no"), (SEND, "yes")):
        found += [(match.start(), answer) for match in pattern.finditer(text)]
        text = pattern.sub(lambda m: "~" * len(m.group()), text)
    return sorted(found)


# --- Finding the mentions -------------------------------------------------------------------------------------

# "Away till Wednesday night": Wednesday evening is gone too.
_UNTIL_NIGHT = re.compile(r" ((?:till|until|upto) (?:tomorrow |(?:mon|tues?|wed(?:nes)?|thu(?:rs)?|fri|sat(?:ur)?)(?:day)? ))(?:night|nite|nyt) ")
_UNTIL_NIGHT_TAK = re.compile(r" ((?:kal|parso|\S+var|\S+day|कल|परसों|\S+वार)) (?:rat|raat|rath|night|रात) (?=(?:tak|तक) (?!bhej|de|la|pahu|aa?|भेज|दे|ला|पहु|आ))")
def _with_todays_number(text: str, weekday: re.Match, number: int) -> bool:
    """True for "Monday 21" and "21st Monday" on the 21st. In "Thursday 10 baje" the number is an hour."""
    after = re.match(rf" (?:[|] )?(?:the )?(?:(?:{_MONTH}) )?{number} ?(?:st|nd|rd|th)?(?= )(?! ?(?:am|pm|baje|bje|baj|o ?clock|oclock|बजे|மணி|mani|to|se|[.:-]))", text[weekday.end():])
    return bool(after or re.search(rf"(?<! at)(?<! by)(?<! after)(?<! before) {number} ?(?:st|nd|rd|th)?(?: (?:of|tarikh|tareekh|तारीख|தேதி))? $", text[:weekday.start()]))


_NEXT_MONTH = phrases("next month*, agle mahin*, agle mahene*, अगले महीन*, அடுத்த மாச*, அடுத்த மாத*, adutha maas*, adutha mas*, adutha madh*, adutha math*")
# "Out of town till January", "after New Year next year": the first day of it.
_MONTH_NAMES = {number: phrases(names) for number, names in {
    1: "january*, janvari*, janwari*, जनवरी*, ஜனவரி*", 2: "february*, feburary*, farvari*, farwari*, फरवरी*, फ़रवरी*, பிப்ரவரி*", 3: "month of march, march me, march mein, मार्च में, மார்ச்*",
    4: "month of april, in april, april me, april mein, अप्रैल में, ஏப்ரல்*", 5: "month of may, in may, मई में"}.items()}
_NEXT_YEAR = phrases("next year*, agle sal*, agle saal*, अगले साल*, अगले वर्ष*, அடுத்த வருஷ*, அடுத்த வருட*, அடுத்த ஆண்டு*, adutha varush*, adutha varusham*, adutha varud*")
_ROAD_AFTER = re.compile(r"(?= (?:road|street|marg|nagar|chowk|lane|मार्ग|रोड|நகர்))")
_AFTER_IT = re.compile(r" (?:ke bad|k bad|के बाद)")
# "Not possible this week" is about every day of it.
_THIS_WEEK = phrases("this week*, whole week, entire week, full week, this whole week, this entire week, all week, is hafte*, iss hafte*, is week*, iss week*, pura hafta, poora hafta, pure hafte*, poore hafte*, pura week, poora week, इस हफ्ते*, इस हफ़्ते*, इस सप्ताह*, पूरा हफ्ता, पूरे हफ्ते*, "
                     "இந்த வாரம்*, இந்த வாரத்து*, வாரம் முழு*, வாரம் ஃபுல்*, indha varam*, intha varam*, inda varam*, indha vaaram*, intha vaaram*, inda vaaram*, vaaram full*, varam full*")
_WEEKS_ON = re.compile(r"(?<= )(?:(?:in|after|for|another) (?:another )?(?P<n>\d{1,2}|[^ \d|~]+) (?:weeks?|months?)|"
                       r"(?P<m>\d{1,2}|[^ \d|~]+) (?:hafte|haftey|hafton|mahine|हफ्ते|हफ़्ते|हफ्तों|महीने|வாரம்|மாசம்|மாதம்|varam|vaaram|masam|maasam) "
                       r"(?:ke bad|ke baad|bad|baad|me|mein|बाद|के बाद|में|கழிச்சு|கழித்து|kazhichu|kalichu|kazhithu|kalithu))(?= )")
_MONTHS_ON = re.compile(r"month|mahin|महीन|மாச|மாத|masam|maasam")


def _find(text: str, asked_when: bool = False) -> list[Mention]:
    found = []

    def add(match, day=None, slot=""):
        nonlocal text
        found.append(Mention(match.start(), match.end(), day, slot))
        text = text[:match.start()] + re.sub(r"[^ ]", "~", match.group()) + text[match.end():]

    today = clock.today()
    following = list(NEXT_DAY.finditer(text))
    text = NEXT_DAY.sub(lambda m: re.sub(r"[^ ]", "~", m.group()), text)
    for match in ISO_DATE.finditer(text):
        try:
            add(match, date(*map(int, match.groups())))
        except ValueError:                           # "2026-13-45"
            add(match)
    for match in _NEXT_MONTH.finditer(text):
        add(match, (today.replace(day=1) + timedelta(days=32)).replace(day=1))
        found[-1].earliest = True
    for match in _NEXT_YEAR.finditer(text):
        add(match, date(today.year + 1, 1, 1))
        found[-1].earliest = True
    for match in _WEEKS_ON.finditer(text):           # "in three weeks", "2 hafte baad"
        number = match["n"] or match["m"]
        count = int(number) if number.isdigit() else 1 if number in ("a", "an") else NUMBERS.get(number)
        if count:
            add(match, today + timedelta(days=count * (30 if _MONTHS_ON.search(match.group()) else 7)))
            found[-1].earliest = True
    for match in DAYS[7].finditer(text):             # "next week Friday"
        for weekday, pattern in enumerate(WEEKDAYS):
            named = pattern.match(text, match.end() + 1)
            if named:
                text = f"{text[:match.start()]}{'~' * (named.end() - match.start())}{text[named.end():]}"
                found.append(Mention(match.start(), named.end(), today + timedelta(days=7 - today.weekday() + weekday)))
    for match in AWAY_FOR.finditer(text) if AWAY.search(text) else ():
        number = match["n"] or match["m"]
        count = int(number) if number.isdigit() else 1 if number == "a" else NUMBERS.get(number)
        if count:
            add(match, today + timedelta(days=count * (7 if WEEKS.search(f" {match.group()} ") else 1)))
            found[-1].earliest = True
    for match in IN_DAYS.finditer(text):
        word = match.group(1)
        count = int(word) if word.isdigit() else NUMBERS.get(word)
        if count and IN_DAYS_CUE.search(f" {match.group()} ") and not (match.group().endswith("after") and _NAMED_DAY.match(text, match.end())):
            add(match, today + timedelta(days=count))
            found[-1].earliest = count > 3
    for match in _DATE_AS_LIMIT.finditer(text) if asked_when else ():      # "23 ke baad", "24 se pehle nahi"
        part = "n" if match["n"] else "m"
        day = _nearest(int(match[part]), None)
        if day and day - today < timedelta(days=12):
            found.append(Mention(match.start(part), match.end(part), day))
            text = text[:match.start(part)] + "~" * len(match[part]) + text[match.end(part):]
    for match in DATE_LIST.finditer(text):
        before, after = text[:match.start()], text[match.end():]
        days = [_nearest(int(part.group()), None) for part in re.finditer(r"\d+", match.group())]
        said = _LIST_AFTER.search(before) or _LIST_BEFORE.match(after) or AWAY.search(before) or asked_when and not f"{before}{after}".strip(" |")
        if said and all(day and day - today < timedelta(days=12) for day in days) and days == sorted(set(days)):
            found += [Mention(match.start() + part.start(), match.start() + part.end(), day) for part, day in zip(re.finditer(_IN_LIST, match.group()), days)]
            text = before + re.sub(_IN_LIST, lambda m: re.sub(r"[^ ]", "~", m.group()), match.group()) + after
    for match in _NOT_THIS_BUT.finditer(text) if asked_when else ():
        for part in (1, 2):
            found.append(Mention(match.start(part), match.end(part), _nearest(int(re.match(r"\d+", match.group(part)).group()), None)))
        text = text[:match.start()] + "~" * len(match.group(1)) + text[match.end(1):match.start(2)] + "~" * len(match.group(2)) + text[match.end():]
    for match in EITHER_DATE.finditer(text):         # "23 or 24"
        for part in (1, 2):
            found.append(Mention(match.start(part), match.end(part), _nearest(int(match.group(part)), None)))
        text = text[:match.start()] + f"{'~' * len(match.group(1))}{text[match.end(1):match.start(2)]}{'~' * len(match.group(2))}" + text[match.end():]
    for pattern in DATES:
        for match in pattern.finditer(text):
            day = _calendar_date(match)
            if day:
                add(match, day)
    for number, pattern in _MONTH_NAMES.items():
        for match in pattern.finditer(text):
            ahead = (number - today.month) % 12
            if 1 <= ahead <= 4 and not _ROAD_AFTER.match(text, match.end()):    # "I ordered in November" is behind us
                past_it = text[:match.start()].endswith(" after ") or _AFTER_IT.match(text, match.end())
                month = today.month + ahead + bool(past_it)
                add(match, date(today.year + (month - 1) // 12, (month - 1) % 12 + 1, 1))
                found[-1].earliest = True
    for match in BARE_DATE.finditer(text):           # "haan 24 shaam", but not "flat 24" or "5 nahi 24"
        lead, end = text[:match.start()].split()[-1:], text[match.end():].strip(" |")
        if (not lead or lead[0] in LEADS) and (SLOT_NEXT.match(text, match.end()) or (asked_when and not end and not re.search(r"\d", text[:match.start()]))):
            add(match, _nearest(int(match.group(1)), None))
        elif asked_when and lead and lead[0] in _COME and re.match(r" (?:\||$)", text[match.end():]) \
                and not re.search(r"\d", text[:match.start()].rpartition("|")[2]):      # "busy on 23, come 25", but not "door 5/23, not 22"
            add(match, _nearest(int(match.group(1)), None))
        elif lead == ["on"] and (_VISIT_NEXT.match(text, match.end()) or _VISIT_BEFORE.search(text[:match.start()]) and re.match(r" (?:[|~]|$|please |pls )", text[match.end():])):
            add(match, _nearest(int(match.group(1)), None))
    for match in _DATE_IN_WORDS.finditer(text):
        add(match, _nearest(DATE_WORDS[match.group(1)], None))
    for match in _TWENTY_NTH.finditer(text):
        add(match, _nearest(20 + _NTH[match.group(1) or match.group(2)], None))
    dated = any(mention.day for mention in found) or any(pattern.search(text) for pattern in WEEKDAYS)      # "Thursday the 14th, we are home for Pongal"
    for (month, number), pattern in FESTIVALS.items() if not dated else ():
        for match in pattern.finditer(text):
            day = _nearest(number, month)
            late = (month, number) == (1, 14) and day and day.year % 4 in (0, 3)          # Pongal and Sankranti: the 15th in 2027 and 2028
            add(match, day + timedelta(days=1) if late else day)
    for days in (3, 2, 7, 1, 0):                     # "kal ke baad" before "kal"
        for match in DAYS[days].finditer(text):
            if match.group() == "day after" and _NAMED_DAY.match(text, match.end()):
                continue                             # "one day after Thursday" is Friday
            add(match, today + timedelta(days=days), "evening" if match.group() == "tonight" else "")
    for weekday, pattern in enumerate(WEEKDAYS):
        for match in pattern.finditer(text):
            if not PLACE_AFTER.match(text, match.end()) and not (match.group() == "sat" and HOUR_AFTER.match(text, match.end())):
                ahead = (weekday - today.weekday() - 1) % 7 + 1
                if ahead == 7 and _with_todays_number(text, match, today.day):
                    ahead = 0                        # "Monday 21" on Monday the 21st, as we write it ourselves
                following_week = ahead == 1 and _NEXT_BEFORE.search(text[:match.start()])      # nobody calls tomorrow "next Tuesday"
                add(match, today + timedelta(days=8 if following_week else ahead))
    found.sort(key=lambda m: m.start)
    for mention in found:
        lead = re.search(r"(?<= )(?<!any )(?<!any other )(?:(?:the|one|a|1) )?day after (?:the )?$", text[:mention.start])
        if mention.day and lead:
            mention.start, mention.day = lead.start(), mention.day + timedelta(days=1)
        lead = re.search(r"(?<= )(?<!any )(?:(?:the|one|a|1) )?day before (?:the )?$", text[:mention.start])
        if mention.day and lead:
            mention.start, mention.day = lead.start(), mention.day - timedelta(days=1)
    for match in following:                          # "out till Wednesday, come the next day"
        named = [m.day for m in sorted(found, key=lambda m: m.start) if m.day and m.start < match.start()]
        after_what = " after " in match.group() and not named        # "the day after that": the day we showed them stays
        add(match, _next_open_day(named[-1]) if named else None if after_what else today + timedelta(days=1))
    for match in _THIS_WEEK.finditer(text):
        add(match)
        found[-1].week = True
    for slot, pattern in (*SLOT_WORDS.items(), ("daytime", DAYTIME)):
        for match in pattern.finditer(text):
            if not NAME_AFTER.match(text, match.end()):
                add(match, None, slot)
    for match in WORK_HOURS.finditer(text):          # "office is 10 to 6" is neither a delivery time nor an address
        add(match)
    for match in HOUR_RANGE.finditer(text):
        first, last = int(match.group(1)), int(match.group(2))
        before, after = text[:match.start()], text[match.end():]
        alone = asked_when and re.fullmatch(r"[ |]*", before.rpartition("|")[2] + after.partition("|")[0])
        beside = re.search(r"~ (?:(?:at|in|the|around|between|say) )?$", before) or re.match(r" ~", after)
        if not (1 <= first <= 12 and 1 <= last <= 12) or _NOT_HOURS.search(before) and not (asked_when and (_NO_THEN.search(before) or before.endswith(" need "))) or first == last:
            continue
        spoken = asked_when and _FROM_TO.search(match.group()) and _TELLING.fullmatch(before.rpartition("|")[2].strip() + " " + after.partition("|")[0].strip())          # "ok tell him 8 to 11"
        if alone or beside or spoken or _HOURS_BEFORE.search(before) or _HOURS_AFTER.match(after):
            add(match, None, SLOTS[0] if 9 <= first <= 11 or first == 8 and last > 8 else SLOTS[1] if first in (12, 1, 2, 3) else SLOTS[2])
    for match in BETWEEN_HOURS.finditer(text):
        add(match, None, "afternoon")
    for match in CLOCK.finditer(text):
        slot = _slot_of_hour(match, text)
        if slot:
            add(match, None, slot)
            found[-1].hour = int(match["h"]) if match["h"].isdigit() and not re.search(r"[ap]m", match["unit"] or "") else 0
    return sorted(found, key=lambda m: m.start)


_THE_WEEKEND = re.compile(r"(?<= )(?:weekends?|week end|vik ?end|वीकेंड|वीकेन्ड|வீக்கெண்ட்|வீக்எண்ட்|வார இறுதி)[^ |]*(?= )")


def _another_weekday(text: str, day: date | None, not_days: set) -> bool:
    """"Wednesday 24th", and the 24th is a Thursday. Not "Saturday I am away, come on the 24th"."""
    text = _THE_WEEKEND.sub(_tildes, text)
    named = {number for number, pattern in enumerate(WEEKDAYS) if pattern.search(text)} - {other.weekday() for other in not_days}
    return bool(day and named and day.weekday() not in named and len(named) == 1 and re.search(rf" {day.day}(?:st|nd|rd|th)?(?= )", text))


def _join(mentions: list, text: str) -> list:
    """Puts "kal" and "shaam" of "kal shaam" together. In "subah 7 baje" and "7 baje subah" the word wins over the clock."""
    joined, by_clock = [], False
    for mention in mentions:
        last = joined[-1] if joined else None
        if last and last.day and mention.day and last.day != mention.day and BETWEEN.match(text[last.end:mention.start]):
            by_date = [re.search(r"\d", text[one.start:one.end]) is not None for one in (last, mention)]
            if by_date[0] != by_date[1] and any(pattern.search(f" {text[one.start:one.end]} ") for one, dated in zip((last, mention), by_date) if not dated for pattern in WEEKDAYS):
                last.end, last.day, last.slot = mention.end, last.day if by_date[0] else mention.day, last.slot or mention.slot      # "Monday 22nd": the date counts
                continue
        if last and BETWEEN.match(text[last.end:mention.start]) and not (last.day and mention.day) and (mention.day or mention.slot):
            if by_clock and mention.slot and not mention.hour:      # "6 baje subah"
                last.slot, last.hour = mention.slot, 0
            by_clock = by_clock or bool(mention.hour) and not last.slot
            last.end, last.day, last.slot, last.week = mention.end, last.day or mention.day, last.slot or mention.slot, False
        else:
            joined.append(mention)
            by_clock = bool(mention.hour)
    return joined


def _calendar_date(match) -> date | None:
    groups = match.groupdict() or dict(zip(("day", "month"), match.groups()))
    number, month = int(groups["day"]), groups.get("month")
    if month and month.isdigit():                    # 24/12, but 14/2 may be a house number
        day = _nearest(number, int(month)) if 1 <= int(month) <= 12 else None
        return day if day and abs((day - clock.today()).days) <= 10 else None
    return _nearest(number, MONTHS.get(month) if month else None)


def _nearest(number: int, month: int | None) -> date | None:
    """The next date with this number. A date of the last three days stays in the past, so we can say so."""
    today = clock.today()
    for offset in range(-3, 340 if month else 28):
        day = today + timedelta(days=offset)
        if day.day == number and month in (None, day.month) and (offset >= 0 or month):
            return day
    return next((day for day in (today - timedelta(days=ago) for ago in (1, 2, 3)) if day.day == number and not month), None)


def _slot_of_hour(match, text: str) -> str:
    unit, before = (match["unit"] or "").strip(), (match["pre"] or "").strip()
    is_number, rest = match["h"].isdigit(), match.end() + 1
    later = is_number and int(match["h"]) <= 12 and not match["pre"] and (AFTER.match(text, rest) or BEFORE.match(text, rest))   # "kal 6 ke baad"
    if not unit and not re.match(r"half|quarter|sadhe|sade|साढ़े", before) and not (is_number and (before or later or ":" in match.group())):
        return ""
    if not unit and re.match(r"[^ |~]", text[rest:]) and before in ("at", "from", "by"):
        return ""                                    # "at 14 Gandhi Road" is an address
    hour = int(match["h"]) if is_number else HOURS[match["h"]]
    if hour > 23:
        return ""
    if unit == "pm" and hour < 12:
        hour += 12
    elif unit != "am" and 1 <= hour <= 8:            # couriers come between 9 and 9, so "7 baje" is the evening
        hour += 12
    if before in ("after", "post") or AFTER.match(text, rest):
        hour += 1
    elif before in ("before", "by", "till", "until") or BEFORE.match(text, rest) or UNTIL.match(text, rest):
        hour -= 2
    return SLOTS[0] if hour < 12 else SLOTS[1] if hour < 16 else SLOTS[2]


_NIGHT = r"(?:raat|rat|night|nite|रात|இரவு|rathiri|raathiri|iravu)"
_LATE = re.compile(rf"(?<= )(?:(?:(?:1[01]|10[: ]30) ?pm|after 9(?: ?pm| in the night| at night)|{_NIGHT} (?:9|nau|नौ|ஒன்பது) (?:baje|बजे) ke? ?(?:bad|baad|बाद))|(?:{_NIGHT}(?: (?:ko|ke|ku|at))? (?:1[0-2]|das|gyarah|barah|दस|ग्यारह|बारह|பத்து)|(?:1[0-2]|ten|eleven|twelve) (?:baje |o ?clock )?(?:(?:at|in the|ko|ke) )?{_NIGHT})|midnight|aa?dhi raa?t)(?= )")
_EARLY = re.compile(r"(?<= )(?:[3-7] ?am|(?:[3-7]|char|paanch|panch|che|chhe|chah|saa?t|चार|पाँच|पांच|छह|छः|छे|सात|ஐந்து|ஆறு|ஏழு|aa?ru|ezhu) (?:o ?clock|baje|बजे|மணி[^ ]*|mani[^ ]*) (?:(?:in the|ko|ke|को|के) )?(?:morning|subah|subh|सुबह|காலை[^ ]*|kaalai[^ ]*|kalai[^ ]*)|(?:subah|subh|subah subah|सुबह|காலை|kaalai|kalai) (?:(?:exact|exactly|sharp|theek|thik|ठीक|कल|kal|ek dam|ekdam|एकदम|சரியா|sariya) )?(?:[3-7]|char|paanch|panch|che|chhe|chah|saa?t|चार|पाँच|पांच|छह|छः|छे|सात|ஐந்து|ஆறு|ஏழு|aa?ru|ezhu) (?:baje|बजे|மணி[^ ]*|mani[^ ]*)|morning (?:at )?[3-7](?: ?am| o ?clock| mani[^ ]*|(?= \|))|[3-7] (?:o ?clock )?in the morning|[3-7] maniku? (?:kaalaila|kalaila))(?= )")
_BEFORE_IT = re.compile(r" (?:before|by|till|til|until|upto|up to|not at|not after) $")       # "any time before 10 pm" is fine
_UP_TO_IT = re.compile(r"(?: (?:baje|बजे|mani|மணி))? (?:tak|tk|तक|varai|வரை|se pehle|se phle|से पहले|ke pehle)(?= )")


def odd_hour(text: str) -> bool:
    """True for "10 pm" or "subah 5 baje". The slot is still read as evening or morning, and the reply says why."""
    found = _LATE.search(text) or _EARLY.search(text)
    return bool(found) and not _BEFORE_IT.search(text[:found.start()]) and not _UP_TO_IT.match(text[found.end():])


def _next_open_day(day: date) -> date:
    day += timedelta(days=1)
    return day + timedelta(days=1) if day.weekday() == 6 else day
