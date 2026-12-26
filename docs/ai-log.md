# How AI was used

**Tools.** Claude Code with Claude Opus 5.6 (plan, design, most of the code and texts, review) and Claude Sonnet 5.6 and Haiku 5.5 helpers (first versions of the TMS writer, desk API, console, voice, follow-ups; blind test chats; research). JetBrains Junie was tried and wrote nothing that is in this repository.

**My part.** I chose the contest track, the scope (all three bonuses, a web chat instead of real WhatsApp) and the order of work, and I answer for every line.

**Other people's work.** We read public entries of this contest to learn which problems they met. We took ideas and measurements, and no code or text.

**Dates.** The commits of 24 December are close together because the work was planned and researched first and then built in one long run. No date was changed.

## Where AI was wrong, and how it showed
| What went wrong | How we noticed | What we did |
|---|---|---|
| Word rules tuned on the 300 samples got 300 of 300 and looked finished | 140 chats, written by helpers that had not seen our code: 109 right, and **4 chats wrote something nobody had asked for** | Fixed the reading mistakes, count unasked writes separately, keep 140 more chats closed until the end |
| "Yes if you give me 100 off" was read as an address, "I will think about it" as nothing | Our own awkward test chats | A doubt or a condition now cancels any yes, also one that the AI reader reports |
| A booking made by the desk could be overwritten by the agent | Reading the design again: nothing looked at the parcel before the first booking | The writer reads the parcel before every booking or return |
| The TMS replays an old answer when a key is used for another parcel | Trying it on the sandbox | Keys are built from parcel and decision, and the answer is checked |
| Our own background reading used up the 30 requests a minute; a key press on the call took 20 seconds | Trying the running app by hand, after all tests were green | Background work may use 12 of 28 requests; a caller waits 8 seconds at most |
| We expected the AI to read better than our word rules, and asked it about every message | 80 new chats, played with and without it: 73 right without, 72 with | The AI is asked only when the rules find nothing or the message is long |
| Later we saw that this result came from chats much like the ones the rules grew up with | 480 messages written the way people really type: rules alone 371 right, with Gemma 4 428 | The AI reads about three messages in five. It leads in long messages and fills gaps in short ones |
| We blamed the largest model we tried (Sarvam 105B) for reading worse than our word rules | Asking why a strong model should fail, and going through its mistakes one by one | It was our question and the code that joins the two readings. With a better question it reads 175 of 200 new messages right, Gemma 4 183. Gemma stays, and the repaired joining code is live |
| The contest hooks would have been silent at night and for parcels in the control group | Going through the brief line by line | The hooks always talk, and a test holds that |
| "Not before 8 AM" and "within 30 minutes" cannot both be true: 45% of failures are logged at night | Counting the hours in the data | The target is now "30 minutes, or by 8:30 AM" |
| After a customer had switched to online payment, the recap still said "keep cash ready". All tests were green | Playing the Tamil payment example in the browser | The conversation knows about the switch, no text asks for cash after it, and a test holds that |
| Our own safety table looked as if the idempotency key did the work | Taking the protections away one at a time | Reading the parcel does most of it. README says so |
| "Nobody will be home that day", said to the visit we showed, was read as a yes and booked it. So was "kitne baje aayega exactly" | Typing about 150 more likely replies to one shown visit. No chat set had them | A refusal or a question in the same breath is never a yes. All 150 are tests now |
| A test of the simulated customers passed or failed by chance | It failed on the second run | Fixed random seed, a looser threshold |
| A phone number typed in groups ("9876 5432 10") went to the AI unmasked. So did UPI ids and names in capitals | An AI reviewer that was told to break our privacy rules | Numbers are masked in any grouping, in digits or words. UPI ids and links are masked whole |
| "Not on 22 or 23" was read as "come on the 23rd" | A test sentence for the fix above failed for another reason | One "not" counts for the whole list of days. 56 ways to say it are tests now |
| Ring-me could call a number that had said STOP in a chat. My first fix compared "+91..." with ten digits and would never have matched | Looked at how the TMS stores numbers before trusting the fix | Both forms are compared, with a test |
| One incomplete change from the desk stopped the check of all unclear writes | Same reviewer | The desk refuses incomplete changes, and one bad row no longer stops the others |
| The agent added a visit for tomorrow morning when a customer only gave a new address, and one yes confirmed both. In an earlier round we had changed four labels to fit that | Three of the ninth round's writers expected the address alone | A change without a day is saved alone, then we ask for the day. The four labels are back to what their writers wrote |
| The written chats were at 99%, so the agent looked done | Helpers who played customers live and answered back: 72 of 96 right | Fixed what they ran into, then 80 new customers: 68 right, then 60 more: 55 right. The lower numbers are on the Results page too |
| "I dont want whatsapp updates from you" stopped the messages and also sent the parcel back | Tenth round of unseen chats | "Don't want" about messages is a STOP and nothing else |
| "Leave it with the guard" was read as "never mind" and dropped the chosen time. "Nobody rang the bell" told the courier not to ring | AI players who answered back live, one message at a time. Written chats had not shown it | Wishes for the courier are read first, and a note can be taken back |

## The last check
The 140 chats we had kept closed were opened once, on 26 December: 114 right with the rules alone, 119 with the AI. They showed that the rules did not know many ways to say STOP: of 75 we then wrote, 45 were missed. All our own tests had been green.
The fix and the tests for it came after the count, and the first number stays in the table.

## What was not checked by a person yet
The Hindi and Tamil texts have not been read by a native speaker. One real phone has been called: my own, on 26 December, over a trial line.
