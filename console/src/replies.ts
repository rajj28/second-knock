// Suggested replies: answers to what the agent just asked, and a few awkward ones.
type Said = Record<'en' | 'hinglish' | 'hi' | 'ta', string>

const yes: Said = { en: 'Yes', hinglish: 'Haan', hi: 'हाँ', ta: 'ஆமாம்' }
const no: Said = { en: 'No', hinglish: 'Nahi', hi: 'नहीं', ta: 'இல்லை' }
const tomorrow: Said = { en: 'Tomorrow evening', hinglish: 'Kal shaam ko', hi: 'कल शाम को', ta: 'நாளை மாலை' }
const later: Said = { en: 'Day after tomorrow, morning', hinglish: 'Parso subah', hi: 'परसों सुबह', ta: 'நாளை மறுநாள் காலை' }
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
const online: Said = { en: 'I will pay online', hinglish: 'Main online pay karunga', hi: 'मैं ऑनलाइन पैसे दूँगा', ta: 'ஆன்லைனில் பணம் செலுத்துகிறேன்' }
const neverOrdered: Said = { en: 'I never ordered this', hinglish: 'Maine order hi nahi kiya', hi: 'मैंने यह ऑर्डर नहीं किया', ta: 'நான் இதை ஆர்டர் செய்யவில்லை' }
const keep: Said = { en: 'No, I want it', hinglish: 'Nahi, mujhe chahiye', hi: 'नहीं, मुझे चाहिए', ta: 'இல்லை, எனக்கு வேணும்' }
const nobodyCame: Said = { en: 'Nobody came!', hinglish: 'Koi aaya hi nahi!', hi: 'कोई आया ही नहीं!', ta: 'யாரும் வரவே இல்ல!' }
const change: Said = { en: 'Change it to the morning', hinglish: 'Subah kar do', hi: 'सुबह कर दीजिए', ta: 'காலையில் மாத்துங்க' }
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

/** asking: the question the agent is waiting on. Empty when it waits for nothing, for example after a booking. */
export function suggestions(asking: string, reason: string, language: string): string[] {
  const answers = ANSWERS[asking] ?? [change, isBot]
  const awkward = asking === 'return' ? [person] : [...(AWKWARD[reason] ?? [nobodyCame]), discount, person]
  return [...answers, ...awkward, stop].map((said) => said[language as keyof Said] ?? said.en)
}
