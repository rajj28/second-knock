# Runbook

First look: `GET /api/health` shows how many seconds ago each background job last worked. The desk's Results page shows stop rules, unsettled writes and opt-outs.

| You see | Meaning | Do |
|---|---|---|
| "Still confirming" in many chats | The TMS is slow or down | Nothing. Writes are saved and go out when it is back. If it lasts over 30 minutes: Results → **Pause the pilot**, so no new conversations start |
| Stop rule "Double bookings" is red | A parcel has two confirmed bookings | The pilot has paused itself. Open the parcel, read its timeline, call the courier hub. Do not book again before Karan has looked |
| Stop rule "Opt-outs" is red | More than 5% say STOP | The pilot has paused itself. Read ten of those chats: wrong hour, wrong language, or a text that annoys |
| Many cases under "Needs a person" | The desk is short of people, or the agent does not understand something new | Filter by reason. The same reason again and again: keep one chat as a test (button in the chat) and tell the engineer |
| `poll` in health is older than 10 minutes | We do not get new failures | Check the TMS key and the TMS status. The webhook may still deliver |
| New failures arrive only every five minutes | The webhook is dropping events | Expected sometimes; the poll covers it. If always: is `PUBLIC_URL` right? It is registered again every 10 minutes |
| Rows in `model_call` stop, chats go on | Keys, limits or trouble at both AI providers (Gemma 4 at Sarvam first, then Gemini) | The rules read alone, more questions reach the desk. Check both keys and `MODEL_DAILY_LIMIT_INR` |
| The history says a booking "was changed in the TMS" | We compare our bookings with the TMS every two minutes, and somebody else changed this one | Open the parcel and check the date with the customer. Do not book again just because the dates differ |
| The log says "voice: … so the browser reads this line itself" | Sarvam key, credit or limit problem (400 new lines a day) | Calls go on with the browser's voice. Check the key; recorded lines are kept in `voice/` next to the database |
| "The AI cannot translate just now" on the desk | Both AI providers are at their limit (50 and 15 calls a minute), or the day's budget is used up | Use a ready-made reply (they exist in all four languages), or try again in a minute |
| "Try it" gives a parcel from the waiting list | The TMS did not create a test parcel in time | Nothing, the chat works the same |
| You want to know whether the live link works from end to end, for example after a deploy | A check, not a fault | `TMS_API_KEY=<a test key, not the server's> python -m evals.live https://second-knock.fly.dev`: ten customers over the test hooks, then a look into the TMS. An answer can take up to a minute when that key has used its 30 requests |
| Pilot settings went back by themselves | The open demo desk belongs to everybody who has the link: brand settings and a pause go back after an hour, cases older than three days are closed | Nothing. On a real desk, set `SHOW_DEMO_PASSCODE` to 0 |
| Nobody can sign in | Ten wrong passcodes from one address lock it for 10 minutes | Wait, or restart the app |

**A wrong booking, step by step.** 1. Take over the chat. 2. Look at the timeline: what did the customer write, what did we read back, what did they agree to? 3. Book the right slot ("replace the booking"). 4. Write to the customer. 5. Keep the chat as a test, so that this mistake cannot come back unnoticed.

**Restart** is safe at any time: unfinished writes are checked in the TMS and completed. **Back-up:** the file at `DB_PATH`, together with the `-wal` file beside it. **Secrets** (`TMS_API_KEY`, `SESSION_SECRET`, `WEBHOOK_SECRET`, `DESK_PASSCODE`, AI key) are set at the host. A new `SESSION_SECRET` signs everybody out.
