# Architecture

One Python process (FastAPI), one SQLite file, one React console. No queue, no agent framework.
The hard part of this job is not the chat. It is to never book twice while the TMS fails, and to never write something the customer did not say.

```mermaid
flowchart LR
  TMS[(Dellivery TMS)]
  subgraph app [one process]
    IN[intake.py<br/>webhook + poll] --> TURN
    HOOKS[api/hooks.py<br/>contest test hooks] --> TURN
    CHAT[api/chat.py<br/>customer chat] --> TURN
    CALL[voice/<br/>phone keys 1 2 3 9] --> TURN
    DESK[api/desk.py<br/>console] --> TURN
    LADDER[followup.py<br/>reminder, call, desk] --> TURN
    TURN[agent/turn.py<br/>one turn] --> READ[agent/reader.py<br/>what did they say?]
    READ --> RULES[rules.py] & MODEL[model.py<br/>Gemma 4, Gemini as backup]
    TURN --> DECIDE[agent/decide.py<br/>what do we do?]
    TURN --> WRITER[tms/writer.py<br/>exactly once]
    WRITER --> CLIENT[tms/client.py<br/>limit, retries]
    TURN --> DB[(SQLite)]
  end
  CLIENT <--> TMS
  TMS -- ndr.created --> IN
```

## One customer message
1. **Save** it, with OTPs, passwords and card numbers already hidden. A STOP counts from this moment, even if the rest is slow.
2. **Read** it (`reader.py`). Word rules read every message. Then the AI reads it too (when a key is set), in a fixed form: wishes, day, slot, question, stop, abuse. It is not asked when the rules have already found a STOP, or used every word of the message. In a message of more than 12 words, or when the rules found nothing, the AI's reading leads. In a short message that the rules understood, it only fills gaps. When a customer says yes to a booking or a return with other words around the yes, the AI gets a second look, and it can only take the yes back ("who said yes?"). Addresses come from the rules, because the AI sees the text with addresses, names and numbers hidden. It never writes to anyone.
3. **Decide** (`decide.py`). A plain function: state + reading → new state, texts to send, writes to make. No network, no database, no clock of its own, so every rule can be tested in a millisecond.
4. **Write** (`writer.py`). The writes are saved first, then sent.
5. **Answer.** The text says what the TMS really did: booked, refused, or still being checked. We never say "booked" before the TMS has confirmed it.

The chat, the phone keys, the console and the contest hooks all use this same path, so what is tested is what runs.

## The rule behind the conversation
Nothing is written without a yes to exactly what we showed. "Yes, but only after 6", "yes if you give me 100 off" and "hmm" are not a yes. When details come together with a yes, we show the new version and ask again.
The exceptions are asked for by the brief: STOP is written at once, and so is a clear wish in the same message as the STOP.

What else the conversation holds to:
- A question gets its answer first, then the open question again. We answer only what we know: amount, brand, item, days, slots. For the rest, such as "can I open the box first?", we say that we do not know and offer a person.
- An upset customer gets one apology and help. If they are upset a second time, a person takes over. Rude riders, a demand for extra money, "marked as delivered" and "nobody came" are kept as events and counted on Results.
- "At 9 PM" or "at 6 in the morning" is outside the three slots. We say so and offer the nearest one.
- After the switch to online payment no text asks for cash any more. The link can be sent again. We cannot see whether it was paid, and say so.
- Three messages in a row that nobody understands → a person. While a person has the chat, the agent is silent; after the hand-back it answers what was written meanwhile.

## Exactly-once writes
The TMS sometimes does the work and loses the answer. A blind retry then books twice; giving up leaves the customer without a delivery.

```mermaid
stateDiagram-v2
  [*] --> planned: saved with a fixed key, before anything is sent
  planned --> unclear: marked just before the request leaves
  unclear --> confirmed: the TMS answered, or the parcel shows the change
  unclear --> unclear: parcel does not show it, send again with the same key
  unclear --> rejected: the TMS said no (bad pincode, opted out ...)
  planned --> superseded: the customer changed their mind before it was sent
  confirmed --> superseded: a person on the desk replaced the booking
```

- A write is marked `unclear` *before* the request leaves. If the process dies in between, the restart knows that it must look first.
- After a lost answer we **read the parcel** before sending again, always with the same `Idempotency-Key`.
- Bookings and returns are checked before the first send too, because the TMS accepts a second booking and overwrites the first.
- The TMS remembers keys for the whole account and replays the *first* answer, even for another parcel. So our key is made from the parcel and the decision, and we check that the answer is about our parcel.
- The database allows only **one live re-attempt per failed delivery** (a unique index), whatever the code above it does.
- A background job settles whatever a turn could not finish, and the customer is then told once.

Tested with 600 random fault runs, two threads sending the same write, and all 300 sample chats with 30% of the requests failing: no double booking (`tests/test_writer.py`, `evals/run.py`). `evals/ablation.py` takes the protections away one at a time: without the key and the reading, 17 of the 300 chats are booked twice.

## TMS client
Kept-open connections; reads are retried with growing, random waits and obey `Retry-After`; writes are sent once and the writer decides about the next try. The limit is 30 requests a minute per key: we stop at 28, and background work may use only 12 of them, so a customer who is chatting never waits for a bulk read. Paging reads the newest pages every five minutes and everything once an hour, because the webhook drops events.

## The customer who does not answer
45 minutes → one reminder → 45 minutes → one call → the desk. The times are set per brand. No reminder, call or first message between 9 PM and 8 AM. Before each of them we read the parcel: if the customer told the call centre to stop, or a person already settled it, nothing goes out. If the TMS does not answer, we wait. The call in the browser is read by the browser's own voice, or, with a Sarvam key, from recordings: each line is recorded once, kept next to the database, and the lines that may follow a key press are ready before it is pressed. Sarvam gets the brand name and the offered days, never a name, number or address. The call reads out two slots: 1 or 2 books, 3 asks for a person, 9 is STOP. **In this demo the call rings in the browser.** A real phone rings through `voice/twilio.py`: Twilio plays the same recordings and sends us the key. A recording that is not ready within a second is read by Twilio's voice, and a write that takes more than four seconds is confirmed in the chat, because Twilio waits only a few seconds for an answer. Our Twilio line is a trial, so `TWILIO_ONLY_TO` lets it ring only our own test phone.

## Data model
| Table | What it holds |
|---|---|
| `tenant` | One per TMS key: ours, and one per tester |
| `ndr` | Failed deliveries copied from the TMS |
| `conversation`, `message` | The state of the chat (JSON) and every message |
| `tms_write` | Every change we want in the TMS and how it ended |
| `event` | The timeline of each parcel |
| `call`, `opt_out`, `brand` | Calls, people who said STOP, settings per brand |
| `model_call` | Tokens, time and cost of each AI call and each recorded line of the phone call, without the message |
| `saved_case` | Conversations that the desk kept as tests |

## Safety
- `safety.py` hides names, phones, emails, addresses and pincodes before the AI sees a message, and takes phone numbers, emails and keys out of every log line, also inside error traces. We never log a name, an address or what a customer wrote. The AI's mask finds names by rules (the name on the parcel, words after "my name is", unknown words with a capital), so a rare name in small letters can slip through.
- What the agent says is fixed templates in four languages. The AI never answers a customer, so it cannot promise anything. A person's reply on the console passes a word filter for money promises before it goes out. The filter can miss unusual wording.
- The desk can use the AI to translate: the customer's messages into English, and its own reply into the customer's language. Customer messages are masked first. A reply that holds a name, a phone number or an address is refused, not masked. A translation in which a number changed is thrown away, and a person reads every translated reply before sending it.
- The CSV download holds no names, phones or addresses.
- STOP never depends on the AI. Word rules look for it in every message, before anything else, with about 150 tested ways to say it. The AI can only find one more that the rules missed; it can never overrule one. A STOP stops the messages and nothing else: "I want nothing, stop" sends no parcel back, "send it back and stop" does both, except from somebody who says it is not their parcel: they are only opted out. After it: one confirmation, then silence, for that phone number on all its parcels. If they write again, even START, a person sees it; the TMS has no way to undo an opt-out.

## Trade-offs: why it is built this way
| Choice | Instead of | Because |
|---|---|---|
| Plain Python for the steps | LangChain, LangGraph | They offer saved state, steps, retries and human takeover. We have these in a table, a function and the writer, and exactly-once writes would still be our job. The AI has one task here: read a message |
| Fixed texts | AI-written replies | Brands are billed for loose promises. The price: we sound less free |
| Rules and AI both read; who leads depends on the message | Rules alone, or the AI alone | Measured on 480 messages that neither had seen: rules alone 371 right, with Gemma 4 428. On the 140 sealed chats: 114 and 119. On chats the rules were tuned on, the AI adds nothing. Dates in short answers ("4 no 5 yes") are read better by the rules: when only the AI saw a day there, it was wrong 62 times of 64. So the rules lead in short messages, the AI in long ones. About three messages in five go to the AI, half a second each, about ₹0.05. More in `evals/HISTORY.md` |
| Gemma 4 (31B), hosted by Sarvam | A larger model | Measured on 200 new messages: Gemma 183 right, Sarvam's own 105B model 175, rules alone 146. The first time the larger model did far worse, and the cause was our question, not the model: `evals/HISTORY.md`. Changing it is one setting (`MODEL`) |
| SQLite, one process | Postgres, workers, a queue | 2,000 parcels and 30 requests a minute. The price: one machine, and a few seconds' break on each deploy |
| Threads and plain functions | async everywhere | One turn reads from top to bottom |
| Polling in the console (every few seconds) | WebSockets | One thing less that can break |

## When something fails
| What | What happens |
|---|---|
| TMS slow or down | The turn waits up to 20 s, then says that we are still confirming; the job finishes it and tells the customer |
| TMS answer lost | Read the parcel, then decide |
| Webhook dropped | The poll finds the failure within five minutes |
| AI slow, wrong form, no budget | The second provider is asked (Gemini after Gemma), then the rules read alone. After two failures a provider rests for 20 seconds |
| The voice service is slow, refuses or has used up its day | The browser reads the call with its own voice; the call goes on |
| Our process restarts | Saved writes go on where they stopped; the ladder reads its times from the database |
| Two messages at once | One turn at a time per conversation |
| Two chats about one parcel | One booking; the later one learns of it |
| The TMS shows another booking than ours | Every two minutes a job reads finished bookings back from the TMS timeline. Differences show on Results |
| No test parcel can be made for a visitor | "Try it" uses a waiting parcel with the same reason |

## Known limits
- "Rescued" means that the TMS confirmed the new attempt. The sandbox never reports a delivery.
- The locks live in memory, so this runs as **one** process. More machines need Postgres and database locks.
- The key that a tester sends to the hooks is stored in our database unencrypted, because an unfinished write must be finished after a restart. It is never shown or logged.
- Whether an online payment arrived is not in the TMS sandbox. The agent sends the link and cannot confirm the payment.
- A customer who wants another day *after* the booking goes to the desk. The agent does not move bookings by itself.
- The control group is compared by what is in our database. We do not see how the desk's own calls ended.
- Without an AI key the word rules read alone. They know many ways to say a thing, not all: see the first-sight rows in `evals/HISTORY.md`.
- The Hindi and Tamil texts were written with AI and have not been read by a native speaker yet.
