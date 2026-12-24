# Test scores over time

Every number is written down when it is measured, also the bad ones. "First sight" means that the reader had never been
run on those chats and nobody who wrote the reader had read them.

The blind chats were written by AI agents that got the brief and the sample format, but no access to our code.
Half of them ("sealed") stay closed until the last day. The rest ("open") are used for development after the first-sight run.

| Date | What | Reader | 300 samples | Blind, open (140) | Chats with a write nobody asked for |
|---|---|---|---|---|---|
| 24 Dec 2026 | First sight (commit 3554e84) | word rules only | 300 | 109 (en 27/30, hinglish 29/35, hi 30/35, ta 18/30, Tamil in English letters 5/10) | 4 of 140 |
| 24 Dec 2026 | After fixing what the first run showed (commit e3de1c1) | word rules only | 300 | 131 (en 29/30, hinglish 34/35, hi 34/35, ta 25/30, Tamil in English letters 9/10) | 0 of 140 |
| 24 Dec 2026 | Whole turns against the TMS in memory, three more reading mistakes fixed | word rules only | 300, also with 30% of TMS requests failing, and on every other weekday | 135 (en 30/30, hinglish 35/35, hi 35/35, ta 26/30, Tamil in English letters 9/10) | 0 of 140 |

From the second row on, the open chats are no longer unseen: we read the misses and fixed the word lists.
Only the first row and the sealed half say how the reader does on chats it has never met.

**The address rule changed once.** At first an address with more than two extra words was a miss, and so was "14" for "१४".
Now the numbers must be the same and 80% of the wanted words must be there (`evals/judge.py`). All rows above use the new rule.
With the old one the first two rows were 104 and 127.
