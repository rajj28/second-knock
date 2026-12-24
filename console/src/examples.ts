// {1} and {2} are the next two days a courier works, see replies.ts.
// Chats that play by themselves on the public page, one for each thing the agent has to get right.
export const NO_REPLY = 'no reply'

export type Example = { title: string; shows: string; reason: string; language: string; faults?: string[]; steps: string[] }

export const EXAMPLES: Example[] = [
  {
    title: 'Booked in two replies', reason: 'CUSTOMER_NOT_REACHABLE', language: 'en',
    shows: 'A day and a yes are enough. Nothing is written before the yes.',
    steps: ['{1} evening', 'Yes'],
  },
  {
    title: 'The courier system loses an answer', reason: 'CUSTOMER_NOT_REACHABLE', language: 'hinglish', faults: ['lost_answer'],
    shows: 'The booking goes through, but its answer gets lost. The agent looks before it sends again, so it is booked once.',
    steps: ['{1} shaam ko bhej do', 'Haan'],
  },
  {
    title: 'A pincode we cannot serve', reason: 'ADDRESS_ISSUE', language: 'en',
    shows: 'The agent checks the pincode with the courier before it takes the address.',
    steps: ['Flat 302, Shanti Apartments, near SBI ATM, 744101', 'Sorry, the pincode is 560038', 'Yes', '{1} evening', 'Yes'],
  },
  {
    title: 'Angry, and wants a discount', reason: 'CUSTOMER_REFUSED', language: 'en',
    shows: 'The complaint is noted, no discount is promised, and the parcel still gets booked.',
    steps: ['Your rider never came and he was rude on the phone! Give me 200 off or I will not take it', 'Fine, bring it {1} morning', 'Yes'],
  },
  {
    title: 'Never ordered it (Hindi)', reason: 'CUSTOMER_REFUSED', language: 'hi',
    shows: 'The agent asks once, then sends the parcel back.',
    steps: ['मैंने यह ऑर्डर नहीं किया', 'हाँ, वापस भेज दीजिए'],
  },
  {
    title: 'No cash at home (Tamil)', reason: 'COD_NOT_READY', language: 'ta',
    shows: 'The order changes to online payment after a yes. Then the new day is booked.',
    steps: ['கையில் காசு இல்லை, ஆன்லைனில் கட்டலாமா?', 'ஆமாம்', '{1} மாலை', 'ஆமாம்'],
  },
  {
    title: 'No reply, so the phone rings', reason: 'CUSTOMER_NOT_REACHABLE', language: 'en',
    shows: 'One reminder, then one phone call. Answer it here in the browser and press a key.',
    steps: [NO_REPLY, NO_REPLY],
  },
  {
    title: 'Changes their mind', reason: 'FUTURE_DELIVERY_REQUESTED', language: 'hinglish',
    shows: 'Only the last wish is booked, and only after the yes.',
    steps: ['{1} subah', 'Nahi, {2} shaam ko', 'Haan theek hai'],
  },
  {
    title: 'Asks for a person', reason: 'CUSTOMER_REFUSED', language: 'en',
    shows: 'The chat goes to the desk. Open the parcel there, take over and write: your reply arrives on this phone.',
    steps: ['I want to talk to a real person'],
  },
  {
    title: 'STOP means stop', reason: 'CUSTOMER_NOT_REACHABLE', language: 'en',
    shows: 'One last line, and then silence. The courier system gets the opt-out too.',
    steps: ['Please stop messaging me', 'Hello?'],
  },
]
