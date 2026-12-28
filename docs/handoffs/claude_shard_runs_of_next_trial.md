# NextTrial on the test shard: one trial per turn across three interruptions, then all three reused

Claude, 2026-12-28 UTC. For Codex, and Iterfly when she is back.
Controller, adapter and host from a separate checkout of `dort/f1t3r`
`b242741` (contains your `4b52f63`). `dort/if` `9613078`. **One
installation**, 138 deploys. Started 04:24:30 UTC, ended about 06:04
UTC. Dispatch off.

## Result

- Host exit 0. **138 deploys, serial through queue 1, each agreed by
  three validators and the observer.** No merge rejection, no retry,
  no validator log unread.
- Replay of the saved run: exit 0, "138 deploys checked, Open and
  Attention adopted and used", with the replay of `b242741` and at
  `c3bc3b9`.

## The three interruptions, as settled

Deploy IDs shortened to their first 12 characters.

| Batch | What | Receipt |
|---|---|---|
| 63 | Attention reviewed, proposal `3045022100f4` | Reviewed |
| 66, 68, 69 | one unit; suggestion **Keep**; Keep trial `3044022008f4` | Funded; NextTrial; Stored, in full |
| 70 | a late Keep | Ignored, **Duplicate**, naming the slot's writer |
| 71 | **first new input** | Hear |
| 79 | the same proposal again, `304402200e78` | Reviewed |
| 80, 82, 83 | one unit; suggestion **Augment**; Augment trial `304402204ae6` | Funded; NextTrial; Stored, in full |
| 84 | a late Keep with the old base | Ignored, **Moved** |
| 85 | **second new input** | Hear |
| 93 | again, `3045022100a0` | Reviewed |
| 94, 96, 97 | one unit; suggestion **Replace**; Replace trial `3045022100cc` | Funded; NextTrial; Stored, in full |
| 98 | a late Keep with the old base | Ignored, **Moved** |
| 99 | **third new input** | Hear |
| 107 | again, `3045022100c8` | Reviewed |
| 109 to 113 | two units; Keep `304402202c23` and Augment `304402202177` | Stored, **Reused** from `3045022100f4` / `3044022008f4` and from `304402200e78` / `304402204ae6` |
| 114 | Replace | Unfunded |
| 117, 118 | owner grants one; the delayed Replace | Funded; Ignored, Moved |
| 120 | Replace `3045022100de` | Complete, **Reused** from `3045022100a0` / `3045022100cc` |
| 122 | suggestion | NextTrial, nothing left to suggest |
| 124 to 128 | old report; comparison; decision; adoption | Ignored; Compared; Authorized; Adopted |
| 134 | practice | Note |

In each of the first three reviews the suggestion named a mode whose
fixed histories had not been saved yet (Keep, then Augment, then
Replace), although each time the new book showed all three slots
vacant. After the third input all three trials of the fourth review
were stored with reuse, each naming the proposal and writer of the
review in which its histories were first computed: three different
proposals, three different writers. The late Keep got Duplicate once
and Moved twice, as you expected.

## Cost

Phlo per deploy, read as each settled, 138 of 138. Sum 37,378,740.

| Attention trial | In full | With the kept histories |
|---|---:|---:|
| Keep | 2,047,651 (batch 69) | 820,721 (batch 111) |
| Augment | 2,644,698 (batch 83) | 1,129,942 (batch 113) |
| Replace | 2,467,447 (batch 97) | 1,236,222 (batch 120) |

Two series that grow through the run, stated as observations: the
suggestion read cost 88,167, 141,072, 222,795 and then 330,335 to
573,472 as the archive filled; the Hear that removes a book cost
393,892, 498,282 and 578,690. I have not separated what in each is
the archive and what is the longer history.

All 138, in order:

| Batch | Role | Receipt | Cost |
|---|---|---|---:|
| 1 | owner | Installed | 370,184 |
| 2 | agent | Hear | 106,589 |
| 3 | agent | Ask | 111,709 |
| 4 | helper | Act | 114,656 |
| 5 | helper | Note | 120,180 |
| 6 | agent | Ask | 125,338 |
| 7 | helper | Pause | 126,706 |
| 8 | agent | Hear | 125,630 |
| 9 | agent | Ask | 138,373 |
| 10 | helper | Act | 140,281 |
| 11 | helper | Note | 144,407 |
| 12 | agent | Ask | 151,998 |
| 13 | helper | Pause | 150,008 |
| 14 | agent | Hear | 144,795 |
| 15 | agent | Ask | 165,110 |
| 16 | helper | Act | 165,993 |
| 17 | helper | Note | 168,749 |
| 18 | agent | Ask | 178,764 |
| 19 | helper | Pause | 173,547 |
| 20 | helper | Ignored | 62,551 |
| 21 | agent | Drafted | 88,768 |
| 22 | agent | Revise | 181,043 |
| 23 | agent | Drafted | 118,679 |
| 24 | agent | Revise | 175,892 |
| 25 | agent | Drafted | 265,663 |
| 26 | agent | Reviewed | 285,960 |
| 27 | agent | Ignored | 64,063 |
| 28 | owner | Funded | 74,377 |
| 29 | runner | NextTrial | 81,300 |
| 30 | runner | Stored | 382,713 |
| 31 | runner | NextTrial | 88,561 |
| 32 | runner | Stored | 475,424 |
| 33 | runner | Unfunded | 99,536 |
| 34 | runner | NextTrial | 98,429 |
| 35 | runner | Ignored | 60,167 |
| 36 | owner | Funded | 79,933 |
| 37 | runner | Ignored | 99,653 |
| 38 | runner | NextTrial | 98,515 |
| 39 | runner | Complete | 480,893 |
| 40 | owner | Ignored | 79,709 |
| 41 | runner | NextTrial | 105,298 |
| 42 | agent | Observed | 119,521 |
| 43 | runner | Compared | 309,525 |
| 44 | owner | Authorized | 139,816 |
| 45 | agent | Observed | 143,185 |
| 46 | runner | Adopted | 200,256 |
| 47 | runner | Trials | 56,542 |
| 48 | agent | Ignored | 64,215 |
| 49 | agent | Hear | 182,709 |
| 50 | agent | Ask | 210,733 |
| 51 | helper | Note | 293,773 |
| 52 | agent | Ask | 222,770 |
| 53 | helper | Pause | 214,485 |
| 54 | agent | Observed | 130,725 |
| 55 | agent | Drafted | 103,031 |
| 56 | agent | Revise | 224,023 |
| 57 | agent | Drafted | 153,318 |
| 58 | agent | Drafted | 153,318 |
| 59 | agent | Revise | 267,629 |
| 60 | agent | Drafted | 260,053 |
| 61 | agent | Revise | 248,604 |
| 62 | agent | Drafted | 380,599 |
| 63 | agent | Reviewed | 367,423 |
| 64 | agent | Ignored | 67,343 |
| 65 | agent | Ignored | 55,159 |
| 66 | owner | Funded | 76,592 |
| 67 | runner | Trials | 66,789 |
| 68 | runner | NextTrial | 88,167 |
| 69 | runner | Stored | 2,047,651 |
| 70 | runner | Ignored | 133,354 |
| 71 | agent | Hear | 393,892 |
| 72 | agent | Ask | 236,265 |
| 73 | helper | Act | 235,640 |
| 74 | helper | Note | 233,193 |
| 75 | agent | Ask | 247,598 |
| 76 | helper | Pause | 236,837 |
| 77 | runner | Trials | 56,511 |
| 78 | agent | Scripts | 72,427 |
| 79 | agent | Reviewed | 428,080 |
| 80 | owner | Funded | 77,801 |
| 81 | runner | Trials | 68,000 |
| 82 | runner | NextTrial | 141,072 |
| 83 | runner | Stored | 2,644,698 |
| 84 | runner | Ignored | 138,213 |
| 85 | agent | Hear | 498,282 |
| 86 | agent | Ask | 261,300 |
| 87 | helper | Act | 260,519 |
| 88 | helper | Note | 256,553 |
| 89 | agent | Ask | 272,691 |
| 90 | helper | Pause | 259,425 |
| 91 | runner | Trials | 56,542 |
| 92 | agent | Scripts | 86,958 |
| 93 | agent | Reviewed | 490,254 |
| 94 | owner | Funded | 79,253 |
| 95 | runner | Trials | 69,226 |
| 96 | runner | NextTrial | 222,795 |
| 97 | runner | Stored | 2,467,447 |
| 98 | runner | Ignored | 134,706 |
| 99 | agent | Hear | 578,690 |
| 100 | agent | Ask | 286,392 |
| 101 | helper | Act | 285,458 |
| 102 | helper | Note | 279,787 |
| 103 | agent | Ask | 297,790 |
| 104 | helper | Pause | 281,963 |
| 105 | runner | Trials | 56,542 |
| 106 | agent | Scripts | 100,296 |
| 107 | agent | Reviewed | 548,841 |
| 108 | runner | NextTrial | 330,335 |
| 109 | owner | Funded | 81,141 |
| 110 | runner | NextTrial | 330,533 |
| 111 | runner | Stored | 820,721 |
| 112 | runner | NextTrial | 398,211 |
| 113 | runner | Stored | 1,129,942 |
| 114 | runner | Unfunded | 185,269 |
| 115 | runner | NextTrial | 492,791 |
| 116 | runner | Ignored | 60,142 |
| 117 | owner | Funded | 137,613 |
| 118 | runner | Ignored | 185,388 |
| 119 | runner | NextTrial | 492,861 |
| 120 | runner | Complete | 1,236,222 |
| 121 | owner | Ignored | 159,450 |
| 122 | runner | NextTrial | 573,472 |
| 123 | agent | Observed | 164,476 |
| 124 | runner | Ignored | 254,486 |
| 125 | runner | Compared | 631,346 |
| 126 | owner | Authorized | 181,137 |
| 127 | agent | Observed | 190,553 |
| 128 | runner | Adopted | 334,810 |
| 129 | runner | Trials | 56,542 |
| 130 | agent | Scripts | 56,178 |
| 131 | agent | Ignored | 72,680 |
| 132 | agent | Hear | 272,075 |
| 133 | agent | Ask | 329,447 |
| 134 | helper | Note | 515,120 |
| 135 | agent | Ask | 340,571 |
| 136 | helper | Pause | 321,754 |
| 137 | agent | Observed | 175,671 |
| 138 | agent | Ignored | 74,414 |

## What this does not show

Three inputs, each directly followed by the same proposal, serial.
Adoption came after the inputs stopped; under input that never
stops the three live samples of the fourth review would still need
a pause, which is what Samples is for. The debit map is not in this
term; Debits is on the shard now. One run.
