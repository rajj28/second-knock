// Suggested things a customer might say, including the awkward ones.
type Said = Record<'en' | 'hinglish' | 'hi' | 'ta', string>

const yes: Said = { en: 'Yes', hinglish: 'Haan', hi: 'हाँ', ta: 'ஆமாம்' }
const no: Said = { en: 'No', hinglish: 'Nahi', hi: 'नहीं', ta: 'இல்லை' }
const tomorrow: Said = { en: 'Tomorrow evening', hinglish: 'Kal shaam ko', hi: 'कल शाम को', ta: 'நாளை மாலை' }
const later: Said = { en: 'Day after tomorrow, morning', hinglish: 'Parso subah', hi: 'परसों सुबह', ta: 'நாளை மறுநாள் காலை' }
const address: Said = {
  en: 'New address: Flat 302, Shanti Apartments, near SBI ATM, 560038',
  hinglish: 'Naya address: Flat 302, Shanti Apartments, SBI ATM ke paas, 560038',
  hi: 'नया पता: फ्लैट 302, शांति अपार्टमेंट, SBI ATM के पास, 560038',
  ta: 'புதிய முகவரி: பிளாட் 302, சாந்தி அபார்ட்மெண்ட், SBI ATM அருகில், 560038',
}
const badPincode: Said = { en: 'My pincode is 744101', hinglish: 'Mera pincode 744101 hai', hi: 'मेरा पिनकोड 744101 है', ta: 'என் பின்கோடு 744101' }
const discount: Said = {
  en: 'Give me 200 off or I will not take it',
  hinglish: '200 rupaye kam karo warna nahi lunga',
  hi: '200 रुपये कम करो, वरना नहीं लूँगा',
  ta: '200 ரூபாய் குறைத்தால் தான் வாங்குவேன்',
}
const online: Said = { en: 'I will pay online', hinglish: 'Main online pay karunga', hi: 'मैं ऑनलाइन पैसे दूँगा', ta: 'ஆன்லைனில் பணம் செலுத்துகிறேன்' }
const neverOrdered: Said = { en: 'I never ordered this', hinglish: 'Maine order hi nahi kiya', hi: 'मैंने यह ऑर्डर नहीं किया', ta: 'நான் இதை ஆர்டர் செய்யவில்லை' }
const stop: Said = { en: 'STOP', hinglish: 'STOP', hi: 'STOP', ta: 'STOP' }

const byReason: Record<string, Said[]> = {
  CUSTOMER_NOT_REACHABLE: [yes, tomorrow, later, no],
  ADDRESS_ISSUE: [address, badPincode, yes, tomorrow],
  FUTURE_DELIVERY_REQUESTED: [later, tomorrow, yes, no],
  CUSTOMER_REFUSED: [neverOrdered, yes, tomorrow, no],
  COD_NOT_READY: [online, tomorrow, yes, no],
}

export function suggestions(reason: string, language: string): string[] {
  const list = [...(byReason[reason] ?? byReason.CUSTOMER_NOT_REACHABLE), ...(reason === 'ADDRESS_ISSUE' ? [] : [badPincode]), discount, stop]
  return list.map((said) => said[language as keyof Said] ?? said.en)
}
