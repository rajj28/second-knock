# Test scores over time

Every number is written down when it is measured, also the bad ones. "First sight" means that the reader had never been
run on those chats and nobody who wrote the reader had read them.

The blind chats were written by AI agents that got the brief and the sample format, but no access to our code.
Half of them ("sealed") stayed closed until 26 December (see [The sealed chats](#the-sealed-chats-26-december)). The rest ("open") are used for development after the first-sight run.

| Date | What | Reader | 300 samples | Blind, open (140) | Chats with a write nobody asked for |
|---|---|---|---|---|---|
| 24 Dec 2026 | First sight (commit 3554e84) | word rules only | 300 | 109 (en 27/30, hinglish 29/35, hi 30/35, ta 18/30, Tamil in English letters 5/10) | 4 of 140 |
| 24 Dec 2026 | After fixing what the first run showed (commit e3de1c1) | word rules only | 300 | 131 (en 29/30, hinglish 34/35, hi 34/35, ta 25/30, Tamil in English letters 9/10) | 0 of 140 |
| 24 Dec 2026 | Whole turns against the TMS in memory, three more reading mistakes fixed | word rules only | 300, also with 30% of TMS requests failing, and on every other weekday | 135 (en 30/30, hinglish 35/35, hi 35/35, ta 26/30, Tamil in English letters 9/10) | 0 of 140 |
| 24 Dec 2026 | Edge cases in four languages (commit 0d32d5f) | word rules only | 300, same checks | 137 (en 30/30, hinglish 35/35, hi 35/35, ta 28/30, Tamil in English letters 9/10) | 0 of 140 |

From the second row on, the open chats are no longer unseen: we read the misses and fixed the word lists.
Only the first row, and the sealed half further down, say how the reader does on chats it has never met.

**The address rule changed once.** At first an address with more than two extra words was a miss, and so was "14" for "१४".
Now the numbers must be the same and 80% of the wanted words must be there (`evals/judge.py`). All rows above use the new rule.
With the old one the first two rows were 104 and 127.

## Later chats (`evals/fresh/`)
More rounds, each written by AI agents that did not see our code, each played once before anything was fixed.

| Round | Chats | At first sight | Now |
|---|---|---|---|
| Mixed topics | 100 | 83 | 99 |
| Dialect, slang, typos, mixed languages | 180 | 149 (83%) | 178 |
| Second round, after the first fixes | 120 | 79 with the labels as written, 113 with corrected labels | 120 |
| Third round, with short and odd wordings | 80 | 73 (91%) | 79 |
| Fourth round, half of it Hindi and Tamil | 120 | 115 (96%) | 120 |
| Fifth round, written the way a judge would test us | 120 | 111 (93%) | 120 |
| Sixth round, by a new writer who was asked to trip us up | 140 | 120 (86%) | 140 |
| Seventh round, in the style of the brief's samples | 200 | 187 (94%) | 200 |
| Eighth round, by writers playing a judge who tries to catch us out | 240 | 213 (89%) | 237 |
| Ninth round, four writers, one for each language, asked for ordinary people with awkward wishes | 240 | 217 (90%) | 240 |
| Tenth round, four new writers with the same task | 200 | 191 (96%) | 200 |

**The label problem in the second round.** 35 chats that should end without any write were labelled `close_politely`. Our judge keeps that
label for insults and then wants the closing line. The earlier rounds used `none` for such chats, so we changed the 35 labels to `none`.
We did that after seeing the misses, so both numbers are here. The 85 chats whose labels we did not touch: 79 right (93%).

**What the score does not see.** For `none` the judge checks only that nothing was written, not that the answer makes sense. We read the
answers of the second round and found about eleven that count as right and still miss the point, for example "I'll tell you tomorrow"
answered with "shall we come tomorrow?". Those are fixed and are now tests (`tests/phrases/meanings.txt`).

**What the judge forgives.** In addresses it ignores the city name, words such as "next" and the way a letter is written ("6बी" is "6B"),
because the pincode, which must match exactly, already says which city it is.

**Ten of the 1,880 written chats are still wrong,** three of the blind ones and seven of the later ones. We leave them. In some we follow the client's rule and
not the label: who insists that they never ordered gets a return, and a day named before the switch to online payment is still shown and booked after a yes. Four are
Tamil chats in which an address is corrected in the customer's own words. `python -m evals.run --show 10` lists them.

**Fourth round (24 December, code at 1471e17).** English 30 of 30, Hinglish 30 of 30, Hindi 28 of 30, Tamil 27 of 30, one change nobody asked
for, none booked twice. What was wrong: "in the afternoon, I am at the office in the morning" gave the morning (twice); "I bought it from a shop"
and "the function is over, what for now?" were not read as returns; "give it to the watchman" in Tamil became a landmark. The writer of these
chats was a language model too, and had seen only a description of the task. Real customers will be harder.

**Fifth round (24 December, code at 05c4440).** The writer was asked to test us like a judge: changes of mind, two wishes in one message, corrections.
English 27 of 30, Hinglish 29 of 30, Hindi 27 of 30, Tamil 28 of 30, three changes nobody asked for, none booked twice. The worst miss:
"nothing this week works for me" at the read-back was taken as "works for me" and booked. Now it is a no: we name the last day we can book and call
a person. The others: "yes, but how much is it?" lost the yes; "the landmark is not the bus stand, write water tank" kept the bus stand;
"24, not 42" "24, not 42" kept both numbers; "in January" was not understood as too far away.

**Sixth round (24 December, evening).** A new writer, asked to trip us up: slips corrected halfway, slang, mixed scripts. English 30 of 35, Hinglish
28 of 35, Hindi 29 of 35, Tamil 33 of 35, two changes nobody asked for, none booked twice. What was not read: "24 ki shaam", days written in another
script, "jahan se aaya wahi bhej do" (a return), "done kardo" (a yes), a pincode corrected in the same line ("400021, not 400013"). The score is lower
than in the two rounds before it, so a new kind of customer still costs us: expect roughly one chat in ten to need a second look in the first weeks.

**Seventh round (24 December, night).** 200 chats by new writers who were asked for chats like the samples in the brief. English 45 of 50, Hinglish 48 of
50, Hindi 47 of 50, Tamil 47 of 50, eight changes nobody asked for, none booked twice. The worst find was our own typing-mistake fixer: it turned "any
chance of this evening?" into "any cancel of this evening?" and the parcel would have gone back after the next yes. We then ran the fixer over 16,767
ordinary words and took the harmful changes out. Also misread: "Anna Salai" lost its "Anna" (a way to address someone), "फोन पे समझाऊंगा" (I will
explain on the phone) was read as PhonePe, "cash tomorrow... no, I will pay online now" kept the visit for tomorrow, and "5/23, not 22" replaced the
whole street and not just the number.

**Eighth round (24 December, late).** 240 chats by writers who played a judge looking for mistakes. English 53 of 60, Hinglish 54 of 60, Hindi 52 of 60,
Tamil 54 of 60, ten changes nobody asked for, none booked twice. The worst find: "22 nahi 24, galti se likh diya. time wahi" (not the 22nd, the 24th) was
taken as a yes to the 22nd, because "wahi" (the same) is a yes elsewhere. A corrected date is now shown again and never booked from the same message. Also
fixed: "2nd cross nahi, 12th cross" and "B illa D-12" now change only that part of the address, "guard ke paas chhod dena" (leave it with the guard) was
read as "do not come", "no idea what it is, send it back" was taken as asking for time, "message मत करो" (Hindi inside English) was not a stop, and a
customer who gives up on cash because of the change no longer gets the visit that was planned for the cash. A reason code we do not know used to be
greeted with "we could not reach you"; now we say that no clear reason was noted.

We changed four labels after seeing the misses: the customer said one yes to a new address and a visit shown together, and the label had only the
address. The 213 is from before that change. On 25 December we put the writers' own labels back and changed the program instead (see the ninth round). Four chats stay wrong and are left as they are: in two the parcel's remark makes us ask for one more
detail than the script answers, in one "the day after that" can be read in two ways, and in one an "ok" follows a visit we had just shown.

**The ninth round (25 December).** 23 of 240 went wrong at first sight and nine of them changed something nobody had asked for; nothing was booked
twice. What it showed, and what we fixed: "before lunch" was read as the afternoon, "after office" was not read as the evening, "UPI is not working,
I will pay cash" was offered an online payment again, "not to the house, send it to the office" in Tamil was read as a return, "the latest day you
can" got the first day, and "third floor, Sun Towers" did not count as a place a courier can find, so the old street stayed next to the new landmark.

The most useful finding was about our own behaviour. When a customer only gave a new address, we added a visit for tomorrow morning that they had
never mentioned, and one yes confirmed both. Three writers, who did not know of each other, expected only the address to change. Now the address is
saved on its own and then we ask for the day. In the eighth round we had changed four labels to fit the old behaviour; those have the writers' own
labels again.

**The tenth round (25 December).** Nine of 200 went wrong at first sight, three of them with a change nobody had asked for. The worst one: "Unsubscribe.
I dont want whatsapp updates from you" stopped the messages, as it should, but it also sent the parcel back. The others: a house number corrected in
the same message ("210... sorry, 201"), "B2, no, B4" which became "BB4", "landmark temple, and the lane in front of it" which replaced the street,
"your man had no change either" which was read as an address, and "leave the cash, I will pay online" which kept the visit that was meant for the cash.

## Customers who answer back (25 December)

A written chat cannot react to what we say. So four players, one for each language, played 96 customers live against the agent, word rules only.
Each had a card with what the customer wants and wrote one message at a time after reading our answer. The players were language models too.

| | Chats | The TMS says exactly what the card says | Players' own verdict: got what they wanted |
|---|---|---|---|
| English | 24 | 16 | 19, 5 unsure |
| Hinglish | 24 | 18 | 20, 2 unsure |
| Hindi | 24 | 22 | 22, 1 unsure |
| Tamil | 24 | 16 | 21 |
| **All, at first sight** | **96** | **72 (75%)** | **82** |

This is our lowest number since the third round, and the most useful one. 12 chats ended with a change the card did not have. In 10 of them the customer had
agreed to what we showed (a visit after a new address, for example). The other two were our fault: we booked a visit after
"no!! only save the address", and we offered a visit so often that one customer wrote STOP. None was booked twice. What the players ran into, now fixed and covered by tests:

- "I never said yes" and "who said that?" were taken for agreement.
- "Nobody rang the bell" became the note "do not ring the bell", and it could not be taken back. Notes can be removed now.
- "Only save the address" kept getting the question for a day.
- "Leave it with the guard" was read as "leave it", which means never mind. "Leave it at the gate" got no answer.
- An address in pieces ("house 14, road no 3", then "Shivaji Nagar, 800012") lost its first piece.
- "How did you get my number?" and "Will I be charged if I send it back?" got no answer.

We do not give a score after the fixes: the customers' next lines answered our old replies, so playing the same lines again proves little. New customers do:

**Second round, after those fixes (25 December, 80 new customers, four new players).**

| | Chats | The TMS says exactly what the card says | Players' own verdict: got what they wanted |
|---|---|---|---|
| English | 20 | 18 | 19 |
| Hinglish | 20 | 19 | 19 |
| Hindi | 20 | 14 | 15, 1 unsure |
| Tamil | 20 | 17 | 16, 3 unsure |
| **All, at first sight** | **80** | **68 (85%)** | **69** |

None was booked twice. Two chats ended with a change the card did not have: one customer agreed to a visit we showed, one asked for no more messages. In one
of the twelve misses the address is right, but the card has it in English letters and the customer wrote Tamil. The disk of the test laptop was full during this round,
so some first messages were saved twice; we did not take those chats out. The real faults, now fixed and covered by tests:

- "Nobody else, I will take it myself" did not remove the note about someone else.
- "Is cash fine?" and "7 pm sharp, right?" got no real answer.
- "What did you say? Tell me again" was not understood. We now repeat the last message.
- "How long will they take?", asked while waiting for a person, was answered with a new offer of a visit.
- An area sent after the street ("14 Bharathi Street", then "Gandhipuram") replaced the street. "47 B, not A" and "remove those words" did not repair an address.
- Typed Hindi with common misspellings (नही, हु) was read worse than correct Hindi.

**Third round, after those fixes (25 December, 60 new customers, four new players).**

| | Chats | The TMS says exactly what the card says | Players' own verdict: got what they wanted |
|---|---|---|---|
| English | 15 | 14 | 13, 1 unsure |
| Hinglish | 15 | 14 | 13, 2 unsure |
| Hindi | 15 | 14 | 14, 1 unsure |
| Tamil | 15 | 13 | 11, 2 unsure |
| **All, at first sight** | **60** | **55 (92%)** | **51** |

None was booked twice. Two chats ended with a change nobody wanted, both in Tamil and both the same fault: after fixing only the address or the payment, the customer
said "venam" (no) to a visit, we took it as "I don't want the parcel" and asked about a return, and then read "no, don't send it back" as a yes. The faults, now fixed
and covered by tests:

- That return. A bare "no" after a saved address or payment is now only a no, and a question or a "no" next to "send back" never confirms a return.
- "Yes ok but" was booked at once. We now ask what should change.
- One customer wanted another day after the booking. A person does that, on purpose: the TMS has no way to move a booking. One player asked for an address that was not on the card.

After this round we tried nearly 500 short sentences at the two moments where a yes changes the TMS. "Is it booked", typed without its question mark, had
booked a visit, and "did you send it back" had confirmed a return. Both lists are tests now: `tests/phrases/not_a_yes.txt` and `tests/phrases/a_yes.txt`. We also asked it 93
everyday questions ("which courier?", "what if I am not home?", "can I collect it?"); more than a third got no answer, a wrong one or the wrong language. They are in `tests/test_everyday.py`.

**Fourth round (25 December, 60 new customers, four new players, dated 5 January).**

| | Chats | The TMS says exactly what the card says | Players' own verdict: got what they wanted |
|---|---|---|---|
| English | 15 | 14 | 14 |
| Hinglish | 15 | 14 | 13, 1 unsure |
| Hindi | 15 | 13 | 13 |
| Tamil | 15 | 12 | 13 |
| **All, at first sight** | **60** | **53 (88%)** | **53** |

None was booked twice. Three of the seven wanted another day after the booking, which a person does. The other four were changes nobody asked for:

- "I don't want anything, stop messaging me" opted the customer out and also sent the parcel back. STOP now only stops the messages. The parcel goes back only when the customer says so in words, and the desk sees that the customer refused it.
- "Use my old address", after a new one was refused, wrote the old address again as if it were new.
- "Ok, I understand", answered to "Shall we send it back?", counted as a yes.

After the fixes 57 of the 60 are right, and the other three are the day changes. Then we stopped collecting sentences and generated them: a day and an evening, plus a "no" about something else ("Friday evening, don't call me"),
1,980 of them, and nearly 5,000 ways to turn down online payment. Of those 5,000, 3,190 got a wrong answer: "link venam" (no link needed) was often taken for "I don't want the parcel", and we asked whether to send it back; others showed the online payment again. Nothing would have been written
without a yes, but it was the wrong question. One shared pattern now reads "no X" for a call, a refund, a time slot, an address or a way of paying (`_refused` in `app/agent/words.py`), and 12 of the 5,000 are left.
The short version is in `tests/test_what_no_means.py`.

**The other way round: what a yes means.** We ask "Shall we send it back?" and the customer writes "yes, I will take the parcel". That yes is for the
parcel, and we read it as a yes to the return. No chat of ours had this answer in it. We found it by writing 4,959 of them in five ways of writing (yes, ok, haan, aama,
followed by "I will take it", "I will pay", "I will be home", "try again"): 2,191 sent the parcel back. Now none does. We also went the other way, as a fix like this
easily goes too far: of 479 real agreements such as "yes, I won't take it", 362 were carried out before and 426 now. The rest get one more question.
"Yes, but …" on the other cards had smaller faults: "yes, I will pay online" booked the visit and lost the payment. Both are now shown on one card first.
Tests: `tests/test_yes_i_will_take_it.py`, `tests/test_yes_but.py`.

**The day a customer does not want.** "Kal rider mat bhejna" (don't send the rider tomorrow) and "cancel tomorrow's delivery" name a day only to refuse it. We wrote 1,135 such
sentences for the first wording and 602 for the second, in English, Hinglish, Hindi and Tamil. We misread 496 and 128 of them: we offered that very day, or asked whether to send the parcel back. Nothing would have been
written without a yes, but the customer has to say no twice. Now 4 and 0 are left. In the other direction, "cancel the order" and "since Monday I am saying cancel it" still lead to the return question.
Tests: `tests/test_not_that_day.py`.

**Fifth round (25 December, 60 new customers, four new players, dated 8 January).**

| | Chats | The TMS says exactly what the card says | Players' own verdict: got what they wanted |
|---|---|---|---|
| English | 15 | 14 | 15 |
| Hinglish | 15 | 12 | 14 |
| Hindi | 15 | 14 | 14 |
| Tamil | 15 | 15 | 15 |
| **All, at first sight** | **60** | **55 (92%)** | **58** |

Three of the five were changes nobody asked for: a payment link for somebody who had only asked whether they could pay online, a visit on the 9th for somebody who had insisted on six o'clock ("9" was the date to us), and a parcel
sent back for a customer who wrote "not mine, send it back or do whatever, just don't message me", where the card had only the STOP. After this round we generated sentences again, for each kind of mistake the players had met:

| What the customer means | Sentences tried | Read wrong before | After |
|---|---|---|---|
| "Nobody is home now" is not a wish for another day | 1,668 | 590 | 0 |
| "Not now, but tomorrow evening" is one | 3,600 | 282 | 20 |
| "My brother will take it" (somebody else at the door) | 1,146 | 973 | 6 |
| Questions about paying: "UPI at the door?", "which app?" | 701 | 592 | 5 |
| Everyday questions: "who is this?", "what did I order?" | 7,038 | 1,623 | 188 |
| Plain approvals: "go ahead", "seri", "theek hai kar do" | 1,323 | 62 | 17 |

These are sentences we generated ourselves, so the last column is a check and no score. The score is on 1,664 everyday questions that a language model wrote and nobody had tuned anything on. They came in three
parts, and we fixed what each showed before we opened the next: 334 of 520 right (64%), then 425 of 624 (68%), then 425 of 520 (82%).

**Sixth round (25 December, 60 new customers, four new players, dated 30 December).** From here on Gemma 4 reads next to the word rules, as on the live link.

| | Chats | The TMS says exactly what the card says | Players' own verdict: got what they wanted |
|---|---|---|---|
| English | 15 | 14 | 14 |
| Hinglish | 15 | 15 | 15 |
| Hindi | 15 | 15 | 15 |
| Tamil | 15 | 12 | 13 |
| **All, at first sight** | **60** | **56 (93%)** | **57** |

Two wanted another day after the booking, which a person does. One address was first saved with the customer's own chat words in it ("vera veetuku maariten", I moved house) and was right
only after the customer had complained. One customer agreed to a visit and then said STOP; the card had only the STOP.

**Seventh round (26 December, 60 new customers, four new players, dated Saturday 2 January, so that a Sunday lies between the days).**

| | Chats | The TMS says exactly what the card says | Players' own verdict: got what they wanted |
|---|---|---|---|
| English | 15 | 14 | 14, 1 unsure |
| Hinglish | 15 | 15 | 15 |
| Hindi | 15 | 13 | 13, 1 unsure |
| Tamil | 15 | 14 | 13, 2 unsure |
| **All, at first sight** | **60** | **56 (93%)** | **55** |

No change nobody asked for in this round. Three of the four misses are addresses: a landmark lost when the customer typed the address again, a place name written twice, and "khali 18" (only 18) saved
with the "khali". In rounds five to seven, as before, an address counts as right when it is the one on the card in another script.

**Talk inside an address, our weakest point (26 December).** So we had two sets of 240 addresses written that are buried in talk ("he should ring, the lift is broken, it is plot 58, next to the supermarket, sorry, no name board yet"),
and 80 corrections of an address we had shown. Rules written from the first set took the second, which we had not read, from 81 to 113 right (34% to 47%), and the corrections from 22 to 49 of 80. That is a strict count, where one extra word
is a miss. After we had read those misses too it is 147 and 75, which is no first-sight number. This is why every address is shown and saved only on a yes, and why one that stays unclear goes to a person.

**Eighth round (26 December, 40 new customers, four new players, dated 29 December, with a quarter of the TMS requests failing).** All 40 ended with exactly
the entry the customer wanted (10 of 10 in each language), none booked twice. The players would order again in 37 cases and were unsure in 3. The chats were
right but not smooth, so we fixed what we saw:

- A relative was only mentioned ("papa is asleep, call me"), and the booking got the note "someone else will receive the parcel". Nobody had asked for that note.
- "1 to 3 kulla" (between 1 and 3) did not count as the afternoon.
- An address sent in pieces was not joined when the house number was written in words.
- "Is it online now or not?" and "when will the link come?" got the summary again instead of an answer.

Forty is a small number: with 40 of 40, the true rate could still be about 91%.

## Does the AI help? (24 and 25 December)
The third round was played twice before any fix: with the word rules alone, and with Gemini 3.5 Flash-Lite reading every message as well.

| Reader | Right at first sight | Changes nobody asked for | Booked twice |
|---|---|---|---|
| Rules alone | 73 of 80 | 3 | 0 |
| Rules and Gemini on every message | 72 of 80 | 2 | 0 |

Gemini repaired one chat and broke two (customers who said twice that they never ordered). One call took 2.0 to 2.5 seconds in the middle, 6.6 at
worst, and the free plan refuses more than 15 calls a minute. So we asked when it is worth calling. The same 80 chats after the fixes, with saved answers:

| The AI is asked | Calls for 185 messages | Right |
|---|---|---|
| never | 0 | 77 |
| on every message, except a plain yes | 152 | 76 |
| when the rules find nothing | 5 | 77 |
| **when the rules find nothing or the message has more than 12 words** | **20** | **77** |

We took the last one. These chats do not prove that the AI adds anything: none of the 80 needs it. We keep it for wordings that nobody
here thought of. 80 chats are few, and the 77 are no longer first sight.

The tenth round was played both ways as well, now with the rule we took: Gemini is asked only when the rules find nothing or the message is long.

| Reader | Right at first sight | Changes nobody asked for | Booked twice |
|---|---|---|---|
| Rules alone | 191 of 200 | 3 | 0 |
| As the live link reads | 190 of 200 | 4 | 0 |

It was called 41 times, 1.4 seconds in the middle and 5.4 at worst. It repaired none of the nine and broke one: for "leave it, the ATM is far, I will
pay by gpay, drop the cash" it ticked both cash and online. Now the rules decide when the AI ticks both. So on 280 unseen chats the AI has not
earned its place: 262 right with it, 264 without. We keep it for wordings nobody here thought of, and because it
writes the desk's English view. It can misread a message, as this chat shows, but it cannot book alone: every change still needs the customer's yes to what we show.
Only a STOP needs no yes. Switching it off costs nothing: remove the key.

**The other question: messages nobody tuned anything on (25 December).** The chats above are written much like the ones the rules grew up with. So we had 480
more messages written, by a language model, the way people really type them: 160 long ones (a story, two wishes, a wish inside a complaint) and 320 short ones in slang and half sentences. We labelled
them first, and then read them once with each reader. The AI was asked for every long message and for the short ones the rules did not understand.

| Reader | 160 long | 320 short | All 480 | Dangerous readings (a wish they did not have) |
|---|---|---|---|---|
| Rules alone | 110 | 261 | 371 (77%) | 5 |
| **Rules and Gemma 4 (31B, hosted by Sarvam)** | **139** | **289** | **428 (89%)** | **4** |
| Rules and DeepSeek v4.1 Flash | 132 | 286 | 418 (87%) | 5 |
| Rules and Sarvam 105B | 82 | 274 | 356 (74%) | 8 |

Why did Sarvam's own 105B model, by far the largest, come last? At first we blamed the model. It was mostly our question; the section "Why did the strong model fail?" below has the answer.

Gemini 3.5 Flash-Lite read 140 of the 160 long ones; we did not run it on the short ones, because its free plan allows 15 calls a minute. Here the AI earns its place, so the live link now
asks Gemma 4 first and Gemini if Gemma fails. Gemma took about half a second in the middle and 4.5 at worst in 1,820 calls, and costs about ₹0.05 for each message.

The mistakes showed who should lead. In long messages, where the two disagreed about a day or a time, the AI was right 20 times and the rules twice. In short answers it is the other way round:
at the moment where we ask "is this right?", a day that only the AI saw was wrong 62 times out of 64. So now the AI leads in long messages and only fills gaps in short ones.
That gives 449 of the 480 (94%), but the rule was chosen on these same messages, so it is no first-sight number. Rounds six and seven above and the sealed chats below are.

On all 1,880 written chats the rules alone reach 1,872 and rules with Gemma, before that last change, 1,862: on chats the rules already know, the AI breaks a few and repairs none.

**The AI may take a yes back, but never give one.** "Who said yes?", "should I write yes?" and "haan ya na, kya likhu?" (yes or no, what do I write?) all contain a yes. We wrote 308 such messages and
406 real agreements. Before, 20 of the 308 booked the visit; now 3 do ("accha" alone in two scripts, and "ok, how much is it?" in Tamil, which we take as agreement on purpose). All 406 real ones still count.
Part of that is new word rules. The rest is a second look: when a yes to a booking or a return has unread words around it, the AI is asked, and it can only take the yes back. Tests: `tests/test_second_look.py`, `tests/test_approvals.py`.

## Why did the strong model fail? (26 December)
A model of 105 billion parameters should not lose against our word rules. We read its mistakes one by one. Five causes were ours: four in the question we asked, one in our own code.

1. **No room to think.** Our form allowed only labels, so the model had to decide with its first word. One short note before the labels costs about 0.1 seconds.
2. **We gave it our work.** It had to look up dates in a calendar that shows two Saturdays. Code does that better: the model only has to say "Saturday, the next one".
3. **A rule of ours was hidden in the question.** "Yes" meant "yes, and nothing else is open". That is a decision. The model should only say what was written ("yes, but ..."), and code decides what counts.
4. **Labels without a way out.** Two labels could fit one message, and there was none for "I am not sure", so it guessed.
5. **Our own joining code.** Where the rules had already read the right day, a weaker reading of the AI could replace it. This fix helps every model, and it is live.

We wrote a new question without the first four. Then we had 200 new messages written (120 long, 80 short, four languages), labelled them first, and read them once with each reader, through the same code that runs live:

| Reader | 120 long | 80 short | All 200 |
|---|---|---|---|
| Rules alone | 74 | 72 | 146 (73%) |
| **Rules and Gemma 4, as the live link asks it** | **107** | **76** | **183 (91.5%)** |
| Rules and Gemma 4, with the new question | 105 | 76 | 181 (90.5%) |
| Rules and Sarvam 105B, with the new question | 100 | 75 | 175 (87.5%) |

So the strong model went from worst to close behind, and it is fast (0.3 seconds in the middle, 0.5 for 95 of 100). We had set the rule before we looked: change the model only if the other one is at least as good. It is not, so Gemma 4 stays.
Sarvam's model still said yes to "first tell me what is in the parcel", for example. Most of Gemma's 17 mistakes came from our rules and the joining code. The worst: "not on 4th and 5th please" was read as "come on the 5th",
"4th" as an answer was read as four o'clock, and "fourth of January" was not a date. They are fixed and in `tests/phrases/dates.txt`. After that Gemma has 188 of the 200, which are no longer unseen.

## The sealed chats (26 December)
140 blind chats stayed closed for the whole contest. We opened them once, on 26 December, on code that was finished and already live (commit c8220ef).

| Reader | Chats | Right at first sight | English | Hinglish | Hindi | Tamil | Tamil in English letters | Changes nobody asked for | Booked twice |
|---|---|---|---|---|---|---|---|---|---|
| Rules alone | 140 | 114 (81%) | 26/30 | 29/35 | 29/35 | 22/30 | 8/10 | 3 | 0 |
| **Rules and Gemma 4, as the live link reads** | 140 | **119 (85%)** | 27/30 | 30/35 | 29/35 | 24/30 | 9/10 | 3 | 0 |

The open half had 109 of 140 (78%) at first sight, two days earlier. We had hoped for more. On chats we had read, the same rules had 1,872 of 1,880. The distance between the two is what tuning on known chats hides, and
the reason why we count first sight only. Here the AI repaired five chats and broke none.

**What they showed.** Two Tamil customers said STOP in words we did not know ("stop doing WhatsApp to this number", and "msg panatheenga", don't message), and the rules missed both. The AI found both, but a STOP must not depend on the AI. So we wrote 75 more ways to say it, in four languages: the rules missed
45 of them. That was the most serious gap of the whole week, and none of our earlier chats had shown it. After the fix we wrote 43 others: 8 were missed at first, and now none is. All of them are in
`tests/phrases/stop.txt`, next to the sentences that only look like a STOP ("stop near the temple and message me"). One chat got a payment link after "no, leave it, I will give cash", because we knew "I will give cash" in Tamil only with other endings. The other misses were "if not that day, then Friday", "call me from the gate" and landmarks such as "the medical shop below the building".

After the fixes the rules alone have 133 of the 140. They are no longer unseen, so the 81% and 85% above are the numbers to remember.

## What does each protection against double booking do? (24 December)

The 300 sample chats, while three in ten TMS requests fail, each time with one protection taken away (`python -m evals.ablation`).

| How a lost answer is handled | Right | Booked twice | Told "booked", but it is not | Booked, but not told |
|---|---|---|---|---|
| As built: same key, and the parcel is read before sending again | 300 | 0 | 0 | 0 |
| Same key, sent again without reading | 292 | 5 | 0 | 0 |
| Reading only, a new key each time | 300 | 0 | 0 | 0 |
| Neither | 263 | 17 | 0 | 0 |
| No second try: a lost answer counts as a failure | 286 | 0 | 0 | 16 |
| A lost answer counts as a success | 286 | 0 | 6 | 0 |

We had expected the key to do most of the work. It is the reading. The key alone fails only when the TMS forgets keys. Our test TMS does
that on purpose; we have not seen the sandbox do it.

## A real outage (26 December)
From about 8 AM to 5 PM the contest's sandbox answered every change with an error (500), while reading still worked. We had not planned this test.

- Six changes from chats on the live link waited. They were tried again all day, one of them 1,287 times, always with the same key and after reading the parcel.
- At 5:01 PM the sandbox took changes again. All six were confirmed within about a minute, and the customers got the message. Booked twice: 0.
- It also showed a mistake of ours: every try added two lines to the parcel's timeline, and each counted as a "lost answer recovered" on the Results page (4,726 instead of 10). Now an outage is logged once for each change, and a lost answer counts once, when the change is confirmed.
- After that, `python -m evals.live` on the live link: 10 of 10.
