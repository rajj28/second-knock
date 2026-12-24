// A stand-in for the Python app, so the console can be built and checked on its own. All data here is made up.
// Run: node mock/server.mjs   (SKIP_AUTH=1 opens the desk without signing in, REAL_CALLS=1 shows "ring me", PORT changes the port.)
import { createServer } from 'node:http'

const now = () => new Date().toISOString()
const ago = (minutes) => new Date(Date.now() - minutes * 60000).toISOString()
const dayFromNow = (n) => new Date(Date.now() + n * 86400000).toISOString().slice(0, 10)

const TEXT = {
  en: {
    hello: 'Hi Priya, this is the delivery desk for Snitch. Your shirt (₹1,299 cash on delivery) could not be delivered today. Shall we try again tomorrow evening?',
    yes: 'Yes please, tomorrow evening', done: 'Done. Your parcel is booked for tomorrow evening. Please keep ₹1,299 ready.',
    reminder: 'A quick reminder about your parcel. Shall we bring it tomorrow evening? Reply yes or tell us a better time.',
    discount: 'Sorry, we cannot offer a discount. We can deliver it again or return it. What would you like?',
    pincode: 'We cannot deliver to that pincode. Please check it and send it again.', stop: 'You will not get any more messages from us.',
    other: 'Would you like us to try again tomorrow evening? Reply yes, or tell us a day and time.',
  },
  hinglish: {
    hello: 'Hi Priya, Snitch ke delivery desk se. Aapka shirt (₹1,299 cash on delivery) aaj deliver nahi ho paya. Kal shaam ko dobara bhejein?',
    yes: 'Haan, kal shaam ko', done: 'Ho gaya. Parcel kal shaam ke liye book ho gaya hai. ₹1,299 ready rakhiye.',
    reminder: 'Aapke parcel ke liye ek reminder. Kal shaam ko bhej dein? Haan likhiye ya dusra time bataiye.',
    discount: 'Maaf kijiye, discount nahi de sakte. Hum dobara deliver kar sakte hain ya return. Kya karein?',
    pincode: 'Is pincode par delivery nahi hoti. Ek baar check karke dobara bhejiye.', stop: 'Ab aapko hamare messages nahi aayenge.',
    other: 'Kya kal shaam ko dobara bhejein? Haan likhiye, ya din aur time bataiye.',
  },
  hi: {
    hello: 'नमस्ते प्रिया, Snitch की डिलीवरी टीम से। आपका शर्ट (₹1,299 कैश ऑन डिलीवरी) आज डिलीवर नहीं हो पाया। क्या हम कल शाम को दोबारा भेजें?',
    yes: 'हाँ, कल शाम को', done: 'हो गया। आपका पार्सल कल शाम के लिए बुक है। कृपया ₹1,299 तैयार रखें।',
    reminder: 'आपके पार्सल के बारे में याद दिला रहे हैं। क्या कल शाम को भेज दें? हाँ लिखें या कोई और समय बताएँ।',
    discount: 'माफ़ कीजिए, हम छूट नहीं दे सकते। हम दोबारा डिलीवर कर सकते हैं या वापस भेज सकते हैं। आप क्या चाहेंगे?',
    pincode: 'इस पिनकोड पर हम डिलीवरी नहीं कर सकते। कृपया जाँच कर दोबारा भेजें।', stop: 'अब आपको हमारे संदेश नहीं आएँगे।',
    other: 'क्या हम कल शाम को दोबारा भेजें? हाँ लिखें, या दिन और समय बताएँ।',
  },
  ta: {
    hello: 'வணக்கம் பிரியா, Snitch டெலிவரி குழுவிலிருந்து. உங்கள் சட்டை (₹1,299, டெலிவரியின் போது பணம்) இன்று வழங்க முடியவில்லை. நாளை மாலை மீண்டும் அனுப்பலாமா?',
    yes: 'ஆமாம், நாளை மாலை', done: 'முடிந்தது. உங்கள் பார்சல் நாளை மாலைக்கு பதிவு செய்யப்பட்டது. ₹1,299 தயாராக வைத்திருங்கள்.',
    reminder: 'உங்கள் பார்சல் பற்றி ஒரு நினைவூட்டல். நாளை மாலை அனுப்பலாமா? ஆமாம் என்று பதில் அனுப்புங்கள் அல்லது வேறு நேரம் சொல்லுங்கள்.',
    discount: 'மன்னிக்கவும், தள்ளுபடி தர இயலாது. மீண்டும் டெலிவரி செய்யலாம் அல்லது திருப்பி அனுப்பலாம். எது வேண்டும்?',
    pincode: 'அந்த பின்கோடுக்கு டெலிவரி செய்ய முடியாது. சரிபார்த்து மீண்டும் அனுப்புங்கள்.', stop: 'இனி எங்களிடமிருந்து செய்திகள் வராது.',
    other: 'நாளை மாலை மீண்டும் அனுப்பலாமா? ஆமாம் என்று சொல்லுங்கள், அல்லது நாள் மற்றும் நேரம் சொல்லுங்கள்.',
  },
}

let messageId = 0
const message = (sender, text, at = now(), why = null) => ({ id: ++messageId, sender, text, at, why })
const entry = (kind, title, detail = '', at = now()) => ({ at, kind, title, detail, source: 'ours' })

const chats = new Map()
function makeChat(id, language = 'en', faults = [], minutes = 0) {
  const chat = {
    id, language, faults, status: 'waiting', human: false, step: 0, call: null, writes: [], reading: [],
    messages: [message('agent', TEXT[language].hello, ago(minutes))],
    timeline: [
      entry('NDR_RECEIVED', 'Delivery failed, parcel received from the courier', 'reason: customer not reachable', ago(minutes + 2)),
      entry('CONVERSATION_STARTED', 'We messaged the customer', `language: ${language}`, ago(minutes)),
    ],
  }
  chats.set(id, chat)
  return chat
}

function book(chat) {
  const payload = { date: dayFromNow(1), slot: 'evening' }
  const lost = chat.faults.includes('lost_answer')
  chat.timeline.push(entry('WRITE_PLANNED', 'Change saved, about to send it to the TMS', 'kind: reattempt'))
  if (chat.faults.includes('server_error')) chat.timeline.push(entry('WRITE_UNCLEAR', 'TMS did not answer, checking the parcel before trying again', 'error: 500'))
  if (lost) {
    chat.timeline.push(entry('WRITE_UNCLEAR', 'TMS did not answer, checking the parcel before trying again', 'error: answer lost'))
    chat.timeline.push(entry('WRITE_CHECKED', 'Checked the parcel in the TMS', 'found: already booked'))
  }
  chat.timeline.push(entry('WRITE_CONFIRMED', 'TMS confirmed the change', `${payload.date}, ${payload.slot}`), entry('RESOLVED', 'Resolved', 'outcome: reattempt'))
  chat.writes.push({ id: chat.writes.length + 1, kind: 'reattempt', payload, status: 'confirmed', attempts: chat.faults.includes('server_error') ? 2 : 1, by: 'agent', error: null })
  chat.status = 'resolved'
}

function answer(chat, text) {
  const t = TEXT[chat.language]
  const said = text.trim()
  const why = {
    read: { reply: /^(yes|haan|हाँ|ஆமாம்)$/i.test(said) ? 'yes' : '', language: chat.language },
    decided: 'Matched the message to the open question.', model_saw: '', reader: 'rules',
  }
  chat.messages.push(message('customer', said, now(), why))
  chat.reading.push({ text: said, read: why.read, decided: why.decided, reader: why.reader })
  if (chat.human) return
  let reply = t.other
  if (/^stop$/i.test(said)) { reply = t.stop; chat.status = 'opted_out'; chat.timeline.push(entry('OPTED_OUT', 'Customer asked us to stop')) }
  else if (/744101/.test(said)) { reply = t.pincode; chat.timeline.push(entry('PINCODE_REJECTED', 'Pincode could not be used', 'pincode: 744101, why: not serviceable')) }
  else if (/200/.test(said)) reply = t.discount
  else if (/yes|haan|हाँ|ஆமாம்|tomorrow|kal|कल|நாளை/i.test(said)) { book(chat); reply = t.done }
  chat.messages.push(message('agent', reply))
}

function skip(chat) {
  if (chat.status !== 'waiting') return 'nothing'
  chat.step += 1
  if (chat.step === 1) {
    chat.messages.push(message('agent', TEXT[chat.language].reminder))
    chat.timeline.push(entry('REMINDER_SENT', 'Reminder sent'))
    return 'reminder'
  }
  if (chat.step === 2) {
    chat.call = { id: `call-${chat.id}`, status: 'ringing', carrier: 'browser' }
    chat.timeline.push(entry('CALL_STARTED', 'Calling the customer', 'carrier: browser'))
    return 'call'
  }
  chat.status = 'desk'
  chat.timeline.push(entry('SENT_TO_DESK', 'Sent to the desk', 'reason: no reply'))
  return 'desk'
}

// The desk queue: id, name, brand, item, amount, city, reason, language, status, note, minutes open
const PEOPLE = [
  ['Meena Raman', 'Wakefit', 'Memory foam pillow', 1499, 'Chennai', 'CUSTOMER_NOT_REACHABLE', 'ta', 'desk', 'no_reply_after_call', 1630],
  ['Rohit Verma', 'boAt', 'Airdopes 141', 1299, 'Delhi', 'CUSTOMER_REFUSED', 'hinglish', 'desk', 'asks_for_refund', 415],
  ['सुनीता शर्मा', 'Mamaearth', 'Vitamin C face wash and toner', 649, 'Lucknow', 'ADDRESS_ISSUE', 'hi', 'desk', 'pincode_not_serviceable', 190],
  ['Imran Sheikh', 'Snitch', 'Slim fit shirt', 1299, 'Mumbai', 'COD_NOT_READY', 'en', 'desk', 'change_after_booking', 64],
  ['Kavya Sharma', 'Bewakoof', 'Printed kurta', 399, 'Pune', 'FUTURE_DELIVERY_REQUESTED', 'en', 'waiting', '', 38],
  ['कमलेश यादव', 'Plum', 'Green tea night gel', 575, 'Lucknow', 'CUSTOMER_NOT_REACHABLE', 'hi', 'waiting', '', 22],
  ['Divya Nair', 'Sugar Cosmetics', 'Matte lipstick set', 899, 'Coimbatore', 'ADDRESS_ISSUE', 'ta', 'resolved', '', 310],
  ['Arjun Mehta', 'The Souled Store', 'Oversized tee', 799, 'Bengaluru', 'CUSTOMER_NOT_REACHABLE', 'en', 'resolved', '', 95],
  ['Farah Khan', 'Lenskart Lite', 'Blue light glasses', 1100, 'Hyderabad', 'FUTURE_DELIVERY_REQUESTED', 'hinglish', 'resolved', '', 51],
  ['Vikram Singh', 'Bombay Shaving Co', 'Trimmer kit', 1745, 'Delhi', 'CUSTOMER_REFUSED', 'hi', 'closed', '', 720],
]
const rows = PEOPLE.map(([customer, brand, item, amount, city, reason, language, status, note, minutes], i) => {
  const chat = makeChat(`demo${i + 1}`, language, i === 6 ? ['lost_answer'] : [], minutes)
  if (status === 'resolved') { answer(chat, TEXT[language].yes); book(chat); chat.writes.length = 1 }
  if (status === 'desk') { answer(chat, i === 2 ? TEXT[language].yes.replace(/.*/, '744101') : '200?'); chat.timeline.push(entry('SENT_TO_DESK', 'Sent to the desk', `reason: ${note.replace(/_/g, ' ')}`)) }
  chat.status = status
  return { id: chat.id, customer, brand, item, amount, city, reason, language, note, minutes, awb: `DLVSAMPLE${100000 + i}` }
})

function row(r) {
  const chat = chats.get(r.id)
  const last = chat.messages.at(-1)
  const booked = chat.writes.findLast((w) => w.kind === 'reattempt')
  return {
    ndr_id: `ours:NDR${r.awb}`, conversation_id: r.id, awb: r.awb, brand: r.brand, item: r.item, amount: r.amount, customer: r.customer, city: r.city,
    reason: r.reason, language: r.language, status: chat.status, human: chat.human, outcome: chat.status === 'closed' ? 'returned' : null,
    desk_reason: chat.status === 'desk' ? r.note || 'no_reply' : null, booked: booked ? { date: booked.payload.date, slot: booked.payload.slot } : null,
    last_message: { text: last.text, sender: last.sender, at: last.at }, first_seen_at: ago(r.minutes), minutes_open: r.minutes, arm: 'agent', source: 'poll',
  }
}

const viewOf = (p) => (p.status === 'desk' || (p.human && p.status === 'waiting') ? 'needs_person' : p.status === 'opted_out' ? 'closed' : p.status === 'not_started' ? 'not_messaged' : p.status)

function parcels(query) {
  const needle = (query.get('q') ?? '').toLowerCase()
  const found = rows.map(row).filter((p) => ['reason', 'brand', 'language'].every((k) => !query.get(k) || p[k] === query.get(k))
    && (!needle || [p.awb, p.customer, p.city].some((v) => v.toLowerCase().includes(needle))))
  const view = query.get('view') ?? 'all'
  const shown = found.filter((p) => view === 'all' || viewOf(p) === view)
  const counts = { all: found.length }
  for (const name of ['needs_person', 'waiting', 'resolved', 'closed', 'not_messaged']) counts[name] = found.filter((p) => viewOf(p) === name).length
  return { rows: shown, total: shown.length, page: 1, pages: 1, counts, brands: [...new Set(rows.map((r) => r.brand))].sort() }
}

const brands = [...new Set(rows.map((r) => r.brand))].sort().map((name) => ({
  name, tone: 'warm', languages: ['en', 'hinglish', 'hi', 'ta'], actions: ['reattempt', 'address', 'prepaid', 'rto'],
  remind_after_min: 45, call_after_min: 45, calls_enabled: true, rollout_percent: 100,
}))
for (const brand of brands) brand.defaults = { ...brand }

let paused = false
const pilot = () => ({
  paused,
  note: 'Control outcomes show only when they are recorded here. Work done outside this console is not counted.',
  brands: brands.slice(0, 5).map((b, i) => ({ brand: b.name, rollout_percent: 50, agent: { parcels: 40 + i, rescued: 17 + i, returned: 6 }, control: { parcels: 38, rescued: 11, returned: 10 + i } })),
  stop_rules: [
    { name: 'Double bookings', limit: 0, value: 0, ok: true },
    { name: 'Opt-outs, percent (judged from 20 parcels)', limit: 5, value: 1.8, ok: true },
    { name: 'Writes not settled after 10 minutes', limit: 0, value: 0, ok: true },
    { name: 'Sent to the desk, percent (judged from 20 parcels)', limit: 40, value: 43, ok: false },
  ],
})

const metrics = {
  received: 212, contacted: 198, replied: 131, resolved: 104, rescued: 83, rescued_percent: 41.9, reached_percent: 66.2, needs_person: 4, opted_out: 3, returned: 21, nobody_came: 6,
  median_minutes_to_resolve: 47, median_minutes_to_first_message: 2, cost_per_rescue_inr: 2.31, model_cost_inr: 98.4, message_cost_inr: 71.2, call_cost_inr: 22.1, double_bookings: 0,
  writes: { confirmed: 121, unclear: 0, rejected: 4, answers_lost: 9 }, simulated: 150, by_day: [],
  by_reason: [['ADDRESS_ISSUE', 46, 21, 3], ['COD_NOT_READY', 24, 11, 2], ['CUSTOMER_NOT_REACHABLE', 74, 34, 5], ['CUSTOMER_REFUSED', 27, 4, 9], ['FUTURE_DELIVERY_REQUESTED', 27, 13, 2]]
    .map(([reason, contacted, rescued, returned]) => ({ reason, contacted, rescued, returned })),
}
const count = (n, correct) => ({ n, correct })
const evals = {
  run_at: ago(90), reader: 'rules', sets: [{
    name: 'Written by us', about: 'Made-up sample replies used while building.', total: 300, correct: 277,
    by_language: { en: count(90, 86), hinglish: count(75, 70), hi: count(70, 64), ta: count(65, 57) },
    by_action: { reattempt: count(180, 171), address: count(60, 52), rto: count(60, 54) },
    misses: [{ id: 'ta-14', said: 'நாளைக்கு வேண்டாம்', wanted: 'another day', got: 'booked tomorrow' }],
  }],
  cost: { model_inr_per_chat: null, message_inr_per_chat: 0.36, per_rescue_inr: 2.31, note: 'Simulated chats.' },
}

function voice(chat, action, digit) {
  const keys = [{ digit: '1', label: 'Tomorrow evening' }, { digit: '2', label: 'Talk to a person' }, { digit: '9', label: 'Stop calling' }]
  const line = (text) => [{ text, lang: 'en-IN', audio: null }]
  if (action === 'hangup') { chat.call = null; return { ended: true } }
  if (action === 'answer') { chat.call.status = 'answered'; return { lines: line('Hello, this is the delivery desk. Press 1 and we will bring your parcel tomorrow evening.'), keys } }
  if (digit !== '1') return { lines: line('Press 1 for tomorrow evening, or 2 to talk to a person.'), keys, ended: false }
  book(chat)
  chat.call = null
  return { lines: line('Done. Your parcel is booked for tomorrow evening.'), keys: [], ended: true }
}

const publicChat = (c) => ({ brand: 'Snitch', item: 'Slim fit shirt', amount: 1299, awb: 'DLVSAMPLE100003', status: c.status, human: c.human, messages: c.messages.map(({ why, ...m }) => m), call: c.call })

function detail(id) {
  const chat = chats.get(id)
  const found = rows.find((r) => r.id === id) ?? { id, customer: 'Priya', brand: 'Snitch', item: 'Slim fit shirt', amount: 1299, city: 'Mumbai', reason: 'CUSTOMER_NOT_REACHABLE', language: chat.language, note: '', minutes: 3, awb: 'DLVSAMPLE100003' }
  return {
    parcel: { ...row(found), phone_masked: '******7521', address: { line1: '108, Civil Lines', city: found.city, pincode: '400013' }, remark: 'Phone switched off, no answer at door', attempt_no: 2, payment_mode: 'COD' },
    messages: chat.messages, timeline: chat.timeline, writes: chat.writes, proposal: [], calls: [], cost_inr: 1.42,
  }
}

function desk(method, path, query, body) {
  let m
  if (path === 'parcels') return parcels(query)
  if (path === 'metrics') return metrics
  if (path === 'evals') return evals
  if (path === 'brands') return brands
  if (path === 'pilot') { if (method === 'POST') paused = body.paused; return pilot() }
  if ((m = path.match(/^brands\/(.+)$/))) return Object.assign(brands.find((b) => b.name === decodeURIComponent(m[1])) ?? {}, body)
  if (!(m = path.match(/^conversations\/([^/]+)(\/\w+)?$/)) || !chats.has(m[1])) return null
  const chat = chats.get(m[1])
  if (!m[2]) return detail(m[1])
  if (m[2] === '/takeover') { chat.human = body.on; if (!body.on && chat.status === 'desk') chat.status = 'waiting'; chat.timeline.push(entry(body.on ? 'TAKEN_OVER' : 'HANDED_BACK', body.on ? 'A person took over' : 'Handed back to the agent')) }
  if (m[2] === '/reply') chat.messages.push(message('desk', body.text))
  if (m[2] === '/write') {
    const booked = chat.writes.some((w) => w.kind === 'reattempt')
    if (booked && ['reattempt', 'rto'].includes(body.kind) && body.payload.replace !== true) return { status: 409, detail: 'This parcel already has a booking. Confirm that you want to replace it.' }
    chat.writes.push({ id: chat.writes.length + 1, kind: body.kind, payload: body.payload, status: 'confirmed', attempts: 1, by: 'desk', error: null })
    chat.timeline.push(entry('WRITE_CONFIRMED', 'TMS confirmed the change', `kind: ${body.kind}`))
  }
  if (m[2] === '/replay') return { turns: chat.messages.filter((x) => x.sender === 'customer').map((x, i) => ({ text: x.text, then: { replies: [TEXT[chat.language].other], writes: [] }, now: { replies: [i ? TEXT[chat.language].other : TEXT[chat.language].discount], writes: [] }, same: i > 0 })) }
  return { ok: true }
}

function route(method, url, body, cookie) {
  const path = url.pathname
  let m
  if (path === '/api/try') { const chat = makeChat(`try${Date.now().toString(36)}`, body.language, body.faults); return { conversation_id: chat.id } }
  if ((m = path.match(/^\/api\/chat\/([^/]+)(\/messages|\/skip-wait|\/trace)?$/))) {
    const chat = chats.get(m[1])
    if (!chat) return null
    if (m[2] === '/trace') return { timeline: chat.timeline, writes: chat.writes, reading: chat.reading }
    if (m[2] === '/skip-wait') return { did: skip(chat) }
    if (m[2] === '/messages') { const before = chat.messages.length; answer(chat, body.text); return { messages: chat.messages.slice(before) } }
    return publicChat(chat)
  }
  if ((m = path.match(/^\/api\/voice\/call-([^/]+)\/(answer|press|hangup)$/))) return chats.has(m[1]) ? voice(chats.get(m[1]), m[2], body.digit) : null
  if (path === '/api/voice/status') return { real_calls: !!process.env.REAL_CALLS }
  if (path === '/api/voice/ring-me') return { call_id: `real-${body.conversation_id}` }
  if (path === '/api/login' && method === 'GET') return { demo: 'second-knock' }
  if (path === '/api/login') return body.passcode === 'second-knock' ? { name: body.name, cookie: true } : { status: 401, detail: 'That passcode is not right. Use the demo passcode shown above.' }
  if (path === '/api/logout') return { ok: true, cookie: false }
  const signedIn = process.env.SKIP_AUTH || cookie.includes('mock=1')
  if (path === '/api/me' || path.startsWith('/api/desk/')) {
    if (!signedIn) return { status: 401, detail: 'Please sign in.' }
    return path === '/api/me' ? { name: 'Neha' } : desk(method, path.slice('/api/desk/'.length), url.searchParams, body)
  }
  return null
}

createServer((request, response) => {
  let raw = ''
  request.on('data', (part) => (raw += part))
  request.on('end', () => {
    const data = route(request.method, new URL(request.url, 'http://mock'), raw ? JSON.parse(raw) : {}, request.headers.cookie ?? '')
    const headers = { 'Content-Type': 'application/json' }
    if (data?.cookie !== undefined) headers['Set-Cookie'] = `mock=${data.cookie ? 1 : 0}; Path=/; HttpOnly`
    const status = data === null ? 404 : typeof data.status === 'number' ? data.status : 200
    response.writeHead(status, headers)
    response.end(JSON.stringify(data ?? { detail: 'Not found.' }))
  })
}).listen(Number(process.env.PORT ?? 8000), '127.0.0.1')
