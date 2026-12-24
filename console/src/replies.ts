// Suggested replies: answers to what the agent just asked, and a few awkward ones.
type Said = Record<'en' | 'hinglish' | 'hi' | 'ta', string>

// Tomorrow, the day after, Monday, Tuesday
const DAYS: Record<string, string[]> = {
  en: ['tomorrow', 'day after tomorrow', 'Monday', 'Tuesday'], hinglish: ['kal', 'parso', 'Somvar', 'Mangalvar'],
  hi: ['कल', 'परसों', 'सोमवार', 'मंगलवार'], ta: ['நாளை', 'நாளை மறுநாள்', 'திங்கட்கிழமை', 'செவ்வாய்க்கிழமை'],
}

/** Fills in {1} and {2}, the next two days a courier works. On a Saturday "tomorrow" would be a Sunday, which nobody can book.
    A line that starts with a day gets a capital. Every other line stays exactly as it is, also the "no reply" of an example. */
export function withDays(line: string, language: string): string {
  const today = new Date().toLocaleDateString('en', { weekday: 'short', timeZone: 'Asia/Kolkata' })
  const [tomorrow, dayAfter, monday, tuesday] = DAYS[language] ?? DAYS.en
  const first = today === 'Sat' ? monday : tomorrow
  const second = today === 'Sat' ? tuesday : today === 'Fri' ? monday : dayAfter
  const filled = line.replace('{1}', first).replace('{2}', second)
  return line.startsWith('{') ? filled[0].toUpperCase() + filled.slice(1) : filled
}

const yes: Said = { en: 'Yes', hinglish: 'Haan', hi: 'हाँ', ta: 'ஆமாம்' }
const no: Said = { en: 'No', hinglish: 'Nahi', hi: 'नहीं', ta: 'இல்லை' }
const tomorrow: Said = { en: '{1} evening', hinglish: '{1} shaam ko', hi: '{1} शाम को', ta: '{1} மாலை' }
const later: Said = { en: '{2}, morning', hinglish: '{2} subah', hi: '{2} सुबह', ta: '{2} காலை' }
const away: Said = { en: 'I am away till next month', hinglish: 'Main agle mahine tak bahar hoon', hi: 'मैं अगले महीने तक बाहर हूँ', ta: 'அடுத்த மாசம் வரை ஊர்ல இல்ல' }
const morning: Said = { en: 'No, in the morning', hinglish: 'Nahi, subah aana', hi: 'नहीं, सुबह आना', ta: 'இல்லை, காலையில் வாங்க' }
const address: Said = {
  en: 'Flat 302, Shanti Apartments, near SBI ATM, 560038',
  hinglish: 'Flat 302, Shanti Apartments, SBI ATM ke paas, 560038',
  hi: 'फ्लैट 302, शांति अपार्टमेंट, SBI ATM के पास, 560038',
  ta: 'பிளாட் 302, சாந்தி அபார்ட்மெண்ட், SBI ATM அருகில், 560038',
}
const goodPincode: Said = { en: '560038', hinglish: '560038', hi: '560038', ta: '560038' }
const badPincode: Said = { en: 'My pincode is 744101', hinglish: 'Mera pincode 744101 hai', hi: 'मेरा पिनकोड 744101 है', ta: 'என் பின்கோடு 744101' }
const discount: Said = {
  en: 'Give me 200 off or I will not take it',
  hinglish: '200 rupaye kam karo warna nahi lunga',
  hi: '200 रुपये कम करो, वरना नहीं लूँगा',
  ta: '200 ரூபாய் குறைத்தால் தான் வாங்குவேன்',
}
const linkFails: Said = { en: 'The payment link does not open', hinglish: 'Link nahi khul raha', hi: 'लिंक नहीं खुल रहा', ta: 'லிங்க் ஓபன் ஆகல' }
const online: Said = { en: 'I will pay online', hinglish: 'Main online pay karunga', hi: 'मैं ऑनलाइन पैसे दूँगा', ta: 'ஆன்லைனில் பணம் செலுத்துகிறேன்' }
const neverOrdered: Said = { en: 'I never ordered this', hinglish: 'Maine order hi nahi kiya', hi: 'मैंने यह ऑर्डर नहीं किया', ta: 'நான் இதை ஆர்டர் செய்யவில்லை' }
const keep: Said = { en: 'No, I want it', hinglish: 'Nahi, mujhe chahiye', hi: 'नहीं, मुझे चाहिए', ta: 'இல்லை, எனக்கு வேணும்' }
const nobodyCame: Said = { en: 'Nobody came!', hinglish: 'Koi aaya hi nahi!', hi: 'कोई आया ही नहीं!', ta: 'யாரும் வரவே இல்ல!' }
const change: Said = { en: 'Change it to the morning', hinglish: 'Subah kar do', hi: 'सुबह कर दीजिए', ta: 'காலையில் மாத்துங்க' }
const changeToEvening: Said = { en: 'Change it to the evening', hinglish: 'Shaam ko kar do', hi: 'शाम को कर दीजिए', ta: 'சாயங்காலம் மாத்துங்க' }
const wantItNow: Said = { en: 'I changed my mind, I want it', hinglish: 'Mann badal gaya, mujhe chahiye', hi: 'मेरा मन बदल गया, मुझे चाहिए', ta: 'மனசு மாறிடுச்சு, எனக்கு வேணும்' }
const thanks: Said = { en: 'Thank you', hinglish: 'Thank you ji', hi: 'धन्यवाद', ta: 'நன்றி' }
const hello: Said = { en: 'Hello?', hinglish: 'Hello?', hi: 'हैलो?', ta: 'ஹலோ?' }
const start: Said = { en: 'START', hinglish: 'START', hi: 'START', ta: 'START' }
const isBot: Said = { en: 'Are you a bot?', hinglish: 'Kya aap bot ho?', hi: 'क्या आप बॉट हैं?', ta: 'நீங்க ரோபோவா?' }
const person: Said = { en: 'Can I talk to a person?', hinglish: 'Kisi insaan se baat karni hai', hi: 'किसी इंसान से बात करनी है', ta: 'ஒரு ஆளிடம் பேச வேண்டும்' }
const stop: Said = { en: 'STOP', hinglish: 'STOP', hi: 'STOP', ta: 'STOP' }

const ANSWERS: Record<string, Said[]> = {
  when: [tomorrow, later, away],
  confirm: [yes, morning, no],
  address: [address, badPincode],
  house: [address],
  pincode: [goodPincode, badPincode],
  return: [yes, keep],
}
const AWKWARD: Record<string, Said[]> = {
  CUSTOMER_REFUSED: [neverOrdered],
  COD_NOT_READY: [online],
  ADDRESS_ISSUE: [],
}

/** What the courier system already holds for this parcel. */
export type Settled = { stopped: boolean; returned: boolean; slot: string }

/** asking: the question the agent is waiting on. Empty when it waits for nothing, for example after a booking. */
export function suggestions(asking: string, reason: string, language: string, paysOnline: boolean, settled: Settled): string[] {
  const answers = ANSWERS[asking] ?? (settled.slot ? [settled.slot === 'morning' ? changeToEvening : change, isBot] : [tomorrow, later, isBot])
  const awkward = asking === 'return' ? [person] : [...(AWKWARD[reason] ?? [nobodyCame]), discount, person]
  const fitting = settled.stopped ? [hello, start] : settled.returned ? [wantItNow, thanks, person, stop] : [...answers, ...awkward, stop]
  return fitting.map((said) => (paysOnline && said === online ? linkFails : said)).map((said) => withDays(said[language as keyof Said] ?? said.en, language))
}
