// Plain words for the codes the server uses, and India time everywhere.
export const REASONS: Record<string, string> = {
  CUSTOMER_NOT_REACHABLE: 'Could not reach the customer',
  ADDRESS_ISSUE: 'Problem with the address',
  FUTURE_DELIVERY_REQUESTED: 'Asked for a later day',
  CUSTOMER_REFUSED: 'Refused the parcel',
  COD_NOT_READY: 'Cash was not ready',
}
export const LANGS: Record<string, string> = { en: 'English', hinglish: 'Hinglish', hi: 'हिन्दी', ta: 'தமிழ்' }
/** Results of the test run also name how Tamil was written and what a chat should lead to. */
export const TEST_LANGS = { ...LANGS, ta_latin: 'தமிழ், English letters' }
export const STATUSES: Record<string, string> = {
  waiting: 'Waiting for customer', resolved: 'Resolved', desk: 'Needs a person', closed: 'Closed', opted_out: 'Asked us to stop',
  not_started: 'Not messaged', closed_elsewhere: 'Closed without us',
}
export const ACTIONS: Record<string, string> = {
  reattempt: 'Book a delivery slot', address: 'Correct the address', prepaid: 'Send a payment link', rto: 'Mark for return', opt_out: 'Stop all messages',
}
export const TEST_ACTIONS: Record<string, string> = {
  ...ACTIONS, address_update: 'Correct the address', none: 'Change nothing', several: 'More than one change', no_reply: 'Customer never answers',
  close_politely: 'Close politely', redirect: 'Off topic: back to the parcel', no_promise: 'Promise no discount or refund',
}

export const plain = (code: string | null | undefined) => {
  if (!code) return ''
  const words = code.includes(' ') ? code : code.replace(/_/g, ' ').toLowerCase()        // a sentence stays as it is
  return words[0].toUpperCase() + words.slice(1)
}
export const reasonName = (code: string) => REASONS[code] ?? plain(code)

const format = (options: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat('en-IN', { timeZone: 'Asia/Kolkata', ...options })
const clockTime = format({ hour: 'numeric', minute: '2-digit' })
const dayTime = format({ day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })
const dayName = format({ weekday: 'short', day: 'numeric', month: 'short' })
const isoDay = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata' })

export const time = (at: string) => clockTime.format(new Date(at))
export const when = (at: string) => (isoDay.format(new Date(at)) === isoDay.format(new Date()) ? time(at) : dayTime.format(new Date(at)))
/** "Thu 24 Dec". Anything that is not a real date is shown as it came. */
export const day = (iso: string) => {
  const date = new Date(`${iso}T12:00:00+05:30`)
  return Number.isNaN(date.getTime()) ? iso : dayName.format(date).replace(',', '')
}
/** Server text can carry dates like 2026-12-24. People read them as days. */
export const withDays = (text: string) => text.replace(/\b\d{4}-\d{2}-\d{2}\b(?!T)/g, (iso) => day(iso))
export const rupees = (value: number) => `₹${value.toLocaleString('en-IN', { maximumFractionDigits: 2 })}`
export const age = (minutes: number) =>
  minutes < 60 ? `${Math.round(minutes)} min` : minutes < 600 ? `${Math.floor(minutes / 60)} h ${Math.round(minutes % 60)} min` : minutes < 1440 ? `${Math.floor(minutes / 60)} h` : `${Math.floor(minutes / 1440)} d`

/** The days the courier system accepts: today to three days ahead, never a Sunday. Today only before the slot starts. */
export function deliveryDays() {
  const hour = Number(format({ hour: 'numeric', hourCycle: 'h23' }).format(new Date()))
  return [0, 1, 2, 3].flatMap((ahead) => {
    const iso = isoDay.format(new Date(Date.now() + ahead * 86_400_000))
    if (new Date(`${iso}T12:00:00+05:30`).getUTCDay() === 0) return []
    const slots = Object.entries({ morning: 9, afternoon: 12, evening: 16 }).filter(([, start]) => ahead > 0 || hour < start).map(([slot]) => slot)
    return slots.length ? [{ iso, slots }] : []
  })
}
