# Second Knock

When a cash-on-delivery parcel cannot be delivered, Second Knock writes to the customer in their own language, agrees on a fix, and books it in the courier's system exactly once. The delivery desk sees every conversation and can step in at any time.

Built for Dellivery's failed-delivery (NDR) desk: AccioJob India AI Open, Round 2, Forward Deployed Engineer.

**Live:** https://second-knock.fly.dev (desk: [/desk](https://second-knock.fly.dev/desk), then **Open the demo desk**; test login: passcode `second-knock`)

## See it in three minutes
1. Open the live link and press one of the ten examples. It plays by itself on a real test parcel in the TMS sandbox. Beside the chat you see every request to the TMS and what the agent understood.
2. Now be the customer: pick a reason and a language, press **Start the chat**, and answer in English, Hinglish, हिन्दी or தமிழ்.
3. Play **"The courier system loses an answer"**. The TMS books, its answer gets lost, and the parcel is still booked once.
4. Press **"Customer does not reply: skip the wait"** to go through the reminder, the phone call (it rings in your browser: keys 1, 2, 3, 9) and the hand-over to the desk.
5. Follow the link under the chat to the same parcel on the delivery desk. Take over, answer in English and have it translated, book, hand back. **Results** shows the way from message to booking, where it works and where not, the pilot switch and the test scores.

Most conversations on the live desk come from *simulated customers*, who answer with lines from the 300 sample chats. They show that the system runs, not how real people behave, and the console says so.

## Test logins
| Page | How to get in |
|---|---|
| [Customer page](https://second-knock.fly.dev) | No login |
| [Delivery desk](https://second-knock.fly.dev/desk) | Press **Open the demo desk**, or type any name and the passcode `second-knock` |
| Test hooks | No login. They take your own TMS sandbox key |

All parcels and customers there are made up.

## Test hooks
```bash
curl -X POST $URL/api/eval/conversations -H 'content-type: application/json' \
     -d '{"awb": "DLV...", "tms_api_key": "..."}'
# {"conversation_id": "...", "messages": [{"text": "..."}]}

curl -X POST $URL/api/eval/conversations/$ID/messages -H 'content-type: application/json' \
     -d '{"text": "kal shaam ko bhej do"}'
# {"messages": [{"text": "..."}]}
```
The answer comes after the write to the TMS is settled. If the TMS stays silent for 56 seconds, the answer says that we are still confirming, and the write goes on in the background. An empty `text` means that the customer stays silent: you get the next reminder. If a message does not show the customer's language, the first question comes in two languages.

The hooks exist only with `EVAL_HOOKS=1`. They work with the tester's own TMS key, at any hour, with the standard brand settings, and ignore pilot and quiet hours.

## Feature status
| Asked for | State | Where | Proof |
|---|---|---|---|
| M1 Discovery note | done | [docs/discovery.md](docs/discovery.md) | two pages |
| M2 TMS client: retries, limit, paging, no double booking | done | `app/tms/` | `test_client.py`, `test_writer.py` (600 random fault runs) |
| M3 Conversation per reason, four languages, read-back, one reminder, polite end | done | `app/agent/`, `app/followup.py` | `test_reader.py`, `test_edge_cases.py`, `evals/` |
| M4 Write-back and timeline | done | `app/tms/writer.py`, desk view | `test_turn.py`, `test_desk.py` |
| M5 Console: list, filters, takeover, replies in the customer's language, metrics, CSV | done | `console/`, `app/api/desk.py`, `app/metrics.py` | `test_desk.py`, `test_api.py` |
| M6 Masking, no promises, STOP | done | `app/safety.py` | `test_safety.py`, `test_texts.py` |
| Card numbers, OTPs and passwords taken out before a message is saved | done | `app/safety.py` | `test_safety.py` |
| Our bookings compared with the TMS every two minutes | done | `app/audit.py`, `app/jobs.py` | `test_audit.py` |
| G1 Test runner and cost per rescue | done | `evals/run.py`, `evals/ablation.py` | [evals/HISTORY.md](evals/HISTORY.md) |
| G2 Settings per brand | done | desk → Brands | `test_desk.py` |
| Bonus: pincode check | done | `app/agent/turn.py`, `app/tms/client.py` | `test_turn.py` |
| Bonus: replies in Hindi and Tamil script | done | `app/agent/texts.py` | `test_texts.py`; **not yet read by a native speaker** |
| Bonus: voice call when nobody answers | done: the call rings in the browser, and an Indian voice (Sarvam) speaks English, Hindi and Tamil. Without a `SARVAM_API_KEY` the browser's own voice reads | `app/voice/` | `test_voice.py` |
| Real phone calls (Twilio) | works on a trial line that rings only our own test phone. Tried on 26 December: 41 seconds, key 1 pressed, slot booked once. Not used for customers: in India that needs a registered company, an approved number and consent | `app/voice/twilio.py` | `test_voice.py` and that one call |
| Real WhatsApp | not built | | the chat page stands in for it |
| Pilot: share, control group, stop rules | done | `app/pilot.py`, desk → Results | `test_desk.py` |

The longer list, one line per sentence of the brief: [docs/requirements.md](docs/requirements.md).

## Scores
A chat counts only if the TMS holds the right thing at the end, and nothing else.

| Chats | Right | Writes nobody asked for | Booked twice |
|---|---|---|---|
| 300 samples from the brief | 300 | 0 | 0 |
| The same, with 30% of TMS requests failing | 300 | 0 | 0 |
| 140 new chats, **at first sight** | 109 (78%) | 4 | 0 |
| 280 more, **at first sight** | 232 (83%) | 10 | 0 |
| 120 more, **at first sight** | 79 (66%) with the labels as written, 113 (94%) after we corrected 35 labels | 1 | 0 |
| 80 more, **at first sight** | 73 (91%) | 3 | 0 |
| The same 80 with Gemini reading every message too, **at first sight** | 72 (90%) | 2 | 0 |
| 120 more, **at first sight** | 115 (96%) | 1 | 0 |
| 120 more, written the way a judge would test us, **at first sight** | 111 (93%) | 3 | 0 |
| 140 more, by a new writer who was asked to trip us up, **at first sight** | 120 (86%) | 2 | 0 |
| 200 more, in the style of the brief's samples, **at first sight** | 187 (94%) | 8 | 0 |
| 240 more, by writers playing a judge who tries to catch us out, **at first sight** | 213 (89%) | 10 | 0 |
| 240 more, by four writers, one for each language, **at first sight** | 217 (90%) | 9 | 0 |
| 200 more, by four new writers, **at first sight** | 191 (96%) | 3 | 0 |
| The same 200 the way the live link reads, with Gemini where the rules need help, **at first sight** | 190 (95%) | 4 | 0 |
| 96 customers played live, answering what we say, **at first sight** | 72 (75%) | 12 | 0 |
| 80 more, played live after fixing what the 96 showed, **at first sight** | 68 (85%) | 2 | 0 |
| 60 more, played live after fixing what the 80 showed, **at first sight** | 55 (92%) | 2 | 0 |
| 60 more, played live after fixing what the 60 showed, **at first sight** | 53 (88%) | 4 | 0 |
| 60 more, played live after the next fixes, **at first sight** | 55 (92%) | 3 | 0 |
| 60 more, now with the AI reading too, **at first sight** | 56 (93%) | 1 | 0 |
| 60 more, played live after the last fixes, AI reading too, **at first sight** | 56 (93%) | 0 | 0 |
| 40 more on 26 December, played live, AI reading too, **at first sight** | 40 (100%) | 0 | 0 |
| **140 sealed chats, opened once on 26 December on finished code, at first sight** | **114 (81%)** | 3 | 0 |
| **The same 140 the way the live link reads, with Gemma 4, at first sight** | **119 (85%)** | 3 | 0 |
| All 2,020 written chats after we fixed what they showed | 2,005 | 2 | 0 |

These are the word rules alone, unless the row says otherwise. On the live link Gemma 4 (hosted by Sarvam, with Gemini 3.5 Flash-Lite as the backup) also reads about three messages in five, and every write still needs the customer's yes. On 480 messages nobody had tuned anything on, the rules alone read 371 right (77%) and rules with Gemma 428 (89%). On 200 more on 26 December: 146 (73%) and 183 (91.5%); with Sarvam's own 105B model in Gemma's place 175 (87.5%), so Gemma stays. The samples were used to write the rules, so 300 of 300 says little; the first-sight rows say more. About the 35 labels: the writer had marked chats where nothing should be written as "close politely", which our judge keeps for insults. We saw that only after the run, so both numbers stand here. The sealed chats showed our most serious gap: ways to say STOP that the word rules did not know. It is fixed, and written up with the rest. Addresses buried in a lot of talk remain the weakest point: 47% exactly right at first sight, which is why each one is read back before it is saved. All results, also the bad ones: [evals/HISTORY.md](evals/HISTORY.md).

**A real outage.** On 26 December the contest's sandbox refused every change from about 8 AM to 5 PM. Customers who wrote were told that it was noted but not confirmed yet.
Six changes waited, and we tried them again all day with the same keys. When the sandbox came back, all six went through, none twice, and the customers got their confirmation.

**What stops double bookings.** The 300 samples again with 30% of TMS requests failing, each time with one protection taken away (`python -m evals.ablation`):

| How a lost answer is handled | Right | Booked twice | Told "booked", but it is not | Booked, but not told |
|---|---|---|---|---|
| **As built:** same key, and we read the parcel before we send again | 300 | 0 | 0 | 0 |
| Same key, sent again without reading | 292 | 5 | 0 | 0 |
| Reading only, a new key each time | 300 | 0 | 0 | 0 |
| Neither | 263 | 17 | 0 | 0 |
| No second try: a lost answer counts as a failure | 286 | 0 | 0 | 16 |
| A lost answer counts as a success | 286 | 0 | 6 | 0 |

So reading the parcel does most of the work. The key alone fails when the TMS forgets it, a fault we added to our test TMS and have not seen in the real one. We keep both.

**Cost per rescued parcel:** about ₹3 to ₹6. ₹5.80 if 20% of the customers reply, ₹4.50 if 35% do, ₹2.60 if 60% do. This covers messages at the WhatsApp price and calls at a Twilio price. Reading a message with the AI adds about ₹0.05. How many people reply and pick up is a guess, to be measured in week 1.

## Setup
You need Python 3.11, Node 22 and a TMS sandbox key. On Windows, use Git Bash or WSL for these commands.
```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
(cd console && npm ci && npm run build)
cp .env.example .env                              # fill in TMS_API_KEY; every setting is explained in the file
set -a && . ./.env && set +a
python -m app.main                                # http://localhost:8000
```
```bash
python -m pytest                                  # about 4,800 tests, no network needed
(cd console && npm test)                          # the public page: its examples and suggested replies
python -m evals.run --show 10                     # the scores above, and ten misses
python -m evals.live https://second-knock.fly.dev  # ten customers over the live test hooks, then a look into the TMS (needs TMS_API_KEY)
docker build -t second-knock . && docker run --env-file .env -p 8000:8000 second-knock
```

## AI usage log
Claude Code wrote most of the code and texts. I chose the track, the scope and the order of work, and I answer for every line. In the product, an AI only reads messages and translates for the desk; plain code decides and writes. The full log, with every place where AI was wrong and how we noticed: [docs/ai-log.md](docs/ai-log.md).

## More
[ARCHITECTURE.md](ARCHITECTURE.md): how it works and why · [docs/runbook.md](docs/runbook.md): when something breaks · [docs/client-note.md](docs/client-note.md): one page for Ritu's team
