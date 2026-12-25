# Discovery note: Second Knock, an NDR rescue pilot for Dellivery

*Sources: Ritu's client brief, the kick-off call, the TMS sandbox and its 2,000 failed deliveries. Our own assumptions are marked (A).*

## The problem
About 18% of cash-on-delivery parcels fail at the first attempt. The desk calls these customers from a spreadsheet and reaches about 35%, usually after the parcel is already marked for return. A return costs the brand ₹150–200. **Speed is the gap, more than reach.** Bringing returns from 31% to 24% means saving about 23% of them. At 70% re-attempt success that takes about 32% of these customers answering *in time*, close to what the desk reaches today, but too late.

## Users
| Who | What they need |
|---|---|
| **Customer** (Hindi, Hinglish, Tamil, English) | Fix the delivery in a minute, in their own language, without repeating themselves |
| **Fatima's NDR desk** (40 people, Gurugram) | Only the cases that need a person, with the whole story on one screen |
| **Ritu, head of last-mile ops** | How many were rescued, how fast, at what cost, and a way to stop it |
| **Karan (TMS), brands, couriers** | No double bookings, no flood of requests, no promises about money |

## Today
Attempt fails → row in the TMS → spreadsheet → a call, often too late → result typed into the TMS → no answer means return. In the 2,000 sandbox failures: not reachable 38%, address problem 23%, asked for a later date 13.5%, refused 13%, cash not ready 12%. **51% are already second attempts. 45% were logged between 9 PM and 8 AM.** 31% have no preferred language.

## Success metrics
| Metric | Today | Target, 4 weeks | How we measure it |
|---|---|---|---|
| RTO rate, pilot brands | 31% | below 24% | Agent parcels against a control group the desk handles as before |
| Re-attempt success | not given | above 70% | Delivered ÷ re-attempted. **Needs a "delivered" event, which the sandbox does not send** |
| Median time to resolve | not given | under 2 hours | From the failed attempt to the confirmed outcome |
| First message | after hours | within 30 min; by 8:30 AM if it failed at night | From the failed attempt; we do not write to people between 9 PM and 8 AM |
| Double bookings | has happened | **0** | Our writes compared with the TMS |
| Cost per rescued parcel | not known | below ₹10 | AI + messages + call minutes ÷ rescued |

Until deliveries are reported, "rescued" on the console means *contacted and re-attempt confirmed in the TMS*, not *delivered*.

## Scope of the five days
**In:** chat in four languages for all five failure reasons; new slot, address with pincode check, prepaid, return; one reminder, one call, then the desk; exactly-once writes; console with takeover; brand settings; pilot share, control group and stop rules; test runner with cost.

**Out, and why**
- **Real WhatsApp.** Business verification and template approval take longer than the placement. The chat page stands in for it.
- **Moving a booked slot without a person.** The TMS would overwrite the first booking, which is the accident couriers get penalised for. The desk does it with one click.
- **Payments, refunds, complaints.** The TMS sends the payment link; the rest goes to the desk.

## Rollout
Week 1: one brand, 20% of its failures; the rest stays with the desk as the control group. Then 50%, then all pilot brands, only while the stop rules hold: **0 double bookings, under 5% opt-outs, under 40% sent to the desk, no write unsettled for 10 minutes.** Any breach pauses new conversations by itself; Ritu's team can pause them with one button too.

**What I would watch in week 1:** time to first message, share of customers who answer (by language and hour), share sent to the desk and why, unclear writes and how each ended, opt-outs, and 50 conversations a day read by Fatima's team. The return rate needs three to four weeks, because the parcels must finish their journey first.

## Risks
| Risk | What we do |
|---|---|
| **A retry books twice** (it happened with a vendor) | Save before sending, fixed key, read the parcel before sending again, one live booking per failure enforced by the database |
| **Customers do not answer** | Reminder, then a call. At 20% answering, a rescue costs about ₹6 (A) |
| **The agent misreads or sounds wrong** | Nothing but a STOP is written without a "yes" to an exact read-back; unclear three times → a person. Native speakers on the desk read all Hindi and Tamil texts before the first real customer |
| **Personal data** | Names, phones and addresses are masked for the AI and never logged. The DPDP Rules' main duties start about 13 May 2027 [1]: consent text, retention and deletion are needed before full rollout |
| **Channel rules** | WhatsApp: opt-in, approved templates, an easy way to a person [2], about ₹0.12 per message [3]. Calls: senders must declare automated calls [4]; needs an Indian provider and company KYC |
| **30 requests a minute** | A rescue costs two to four requests, so 7 to 14 rescues a minute. Fine for a pilot, not for all brands |

## Questions for Ritu and Karan
1. 18% of parcels fail, yet 31% are returned. 31% of which parcels?
2. Is `attempted_at` the moment at the door, or when the scan was uploaded? Many are at night.
3. Can we get a "delivered" event, and a "change booking" call?
4. When a customer changes their mind after booking, may the agent move the slot itself?

[1] https://www.dpdpa.com/DPDP_Rules_2025_English_only.pdf (rules 3, 5–16, 22 and 23: 18 months after 13 Nov 2025)
[2] https://whatsappbusiness.com/policy/
[3] https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing (India, utility)
[4] https://www.trai.gov.in/sites/default/files/2026-09/Regulation_18092026.pdf
