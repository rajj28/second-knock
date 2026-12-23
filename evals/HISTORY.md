# Test scores over time

Every number is written down when it is measured, also the bad ones. "First sight" means that the reader had never been
run on those chats and nobody who wrote the reader had read them.

The blind chats were written by AI agents that got the brief and the sample format, but no access to our code.
Half of them ("sealed") stay closed until the last day. The rest ("open") are used for development after the first-sight run.

| Date | What | Reader | 300 samples | Blind, open (140) | Chats with a write nobody asked for |
|---|---|---|---|---|---|
| 24 Dec 2026 | First sight | word rules only | 300 | 104 (en 26/30, hinglish 28/35, hi 28/35, ta 17/30, Tamil in English letters 5/10) | 4 of 140 |
| 24 Dec 2026 | After fixing what the first run showed (commit e3de1c1) | word rules only | 300 | 127 (en 27/30, hinglish 34/35, hi 32/35, ta 25/30, Tamil in English letters 9/10) | 0 of 140 |
| 24 Dec 2026 | New decision step with fewer questions and a stricter yes | word rules only | 300, also with each of the four courier remarks | 129 (en 27/30, hinglish 35/35, hi 33/35, ta 25/30, Tamil in English letters 9/10) | 0 of 140 |

From the second row on, the open chats are no longer unseen: we read the misses and fixed the word lists.
Only the first row and the sealed half say how the reader does on chats it has never met.
