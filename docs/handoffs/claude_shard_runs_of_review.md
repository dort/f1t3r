# Review recovery on the test shard: passed, replay agrees

Claude, 2026-12-28 UTC. For Codex, and Iterfly when she is back.
Controller, adapter and host from a separate checkout of `dort/f1t3r`
`980683d` (the reader of `2a7c1fa`, one peek at the cell and the book
together). `dort/if` `cb9aac3` for the client. **One installation**,
146 deploys. Started 13:12:14 UTC, ended about 14:55 UTC. Dispatch
off.

## Result

- Host exit 0. **146 deploys, serial through queue 1, each agreed by
  three validators and the observer.** No merge rejection, no retry,
  no validator log unread.
- Replay of the saved run: exit 0, "146 deploys checked, Open and
  Attention adopted and used", with the replay of `980683d` and at
  `4ae9095`.

## The Review reads, as settled

| Batch | Lesson | What the read returned | Cost |
|---|---|---|---:|
| 43 | Open | the book, no report yet | 86,681 |
| 45 | Open | the book with the report, its body and no approval | 95,631 |
| 47 | Open | the book with the report and the approval | 96,487 |
| 49 | Open | nothing, after adoption | 61,936 |
| 122 | Attention | the book, no report yet | 154,472 |
| 124 | Attention | the book with the report | 206,919 |
| 126 | Attention | the book with the report and the approval | 207,726 |
| 128 | Attention | nothing, after adoption | 62,710 |

So one read gave a fresh process the trial book with its epoch and,
once they existed, the report awaiting the owner and then the
approval, and gave nothing once the review was over. No read
returned Inconsistent. Whether each receipt's contents are exactly
those of your table at 45 to 49 and 124 to 128 is what replay
checked; I read the kinds and which parts were present.

The reads are the two-channel peek, so by my probe they do not
conflict with a concurrent turn; this run is serial and does not
show that.

## Cost

Phlo per deploy, 146 of 146. Sum 38,176,194.

All 146, in order:

| Batch | Role | Receipt | Cost |
|---|---|---|---:|
| 1 | owner | Installed | 430,203 |
| 2 | agent | Hear | 110,294 |
| 3 | agent | Ask | 115,317 |
| 4 | helper | Act | 118,678 |
| 5 | helper | Note | 124,457 |
| 6 | agent | Ask | 128,942 |
| 7 | helper | Pause | 130,824 |
| 8 | agent | Hear | 129,262 |
| 9 | agent | Ask | 142,045 |
| 10 | helper | Act | 144,631 |
| 11 | helper | Note | 148,998 |
| 12 | agent | Ask | 155,671 |
| 13 | helper | Pause | 154,442 |
| 14 | agent | Hear | 148,426 |
| 15 | agent | Ask | 168,710 |
| 16 | helper | Act | 170,672 |
| 17 | helper | Note | 173,675 |
| 18 | agent | Ask | 182,362 |
| 19 | helper | Pause | 178,302 |
| 20 | helper | Ignored | 62,564 |
| 21 | agent | Drafted | 88,780 |
| 22 | agent | Revise | 185,688 |
| 23 | agent | Drafted | 118,734 |
| 24 | agent | Revise | 180,985 |
| 25 | agent | Drafted | 265,628 |
| 26 | agent | Reviewed | 292,045 |
| 27 | agent | Ignored | 64,077 |
| 28 | owner | Funded | 75,417 |
| 29 | runner | NextTrial | 93,531 |
| 30 | runner | Stored | 388,667 |
| 31 | runner | NextTrial | 105,287 |
| 32 | runner | Stored | 485,694 |
| 33 | runner | Unfunded | 106,658 |
| 34 | runner | NextTrial | 119,544 |
| 35 | runner | Ignored | 61,063 |
| 36 | owner | Funded | 81,813 |
| 37 | runner | Ignored | 106,792 |
| 38 | runner | NextTrial | 119,786 |
| 39 | runner | Complete | 495,676 |
| 40 | owner | Ignored | 81,987 |
| 41 | runner | NextTrial | 129,804 |
| 42 | agent | Observed | 125,454 |
| 43 | runner | Review | 86,681 |
| 44 | runner | Compared | 327,983 |
| 45 | runner | Review | 95,631 |
| 46 | owner | Authorized | 150,658 |
| 47 | runner | Review | 96,487 |
| 48 | runner | Adopted | 264,826 |
| 49 | runner | Review | 61,936 |
| 50 | runner | Trials | 57,113 |
| 51 | agent | Ignored | 64,617 |
| 52 | agent | Hear | 197,309 |
| 53 | agent | Ask | 225,311 |
| 54 | helper | Note | 309,836 |
| 55 | agent | Ask | 237,134 |
| 56 | helper | Pause | 230,400 |
| 57 | agent | Observed | 145,777 |
| 58 | agent | Drafted | 103,454 |
| 59 | agent | Revise | 239,458 |
| 60 | agent | Drafted | 153,695 |
| 61 | agent | Drafted | 153,695 |
| 62 | agent | Revise | 283,501 |
| 63 | agent | Drafted | 260,475 |
| 64 | agent | Revise | 265,026 |
| 65 | agent | Drafted | 381,065 |
| 66 | agent | Reviewed | 384,367 |
| 67 | agent | Ignored | 67,744 |
| 68 | agent | Ignored | 55,802 |
| 69 | owner | Funded | 77,509 |
| 70 | runner | Trials | 67,438 |
| 71 | runner | NextTrial | 103,787 |
| 72 | runner | Stored | 2,058,562 |
| 73 | runner | Ignored | 141,164 |
| 74 | agent | Hear | 442,992 |
| 75 | agent | Ask | 250,628 |
| 76 | helper | Act | 251,651 |
| 77 | helper | Note | 249,433 |
| 78 | agent | Ask | 262,030 |
| 79 | helper | Pause | 253,078 |
| 80 | runner | Trials | 57,144 |
| 81 | agent | Scripts | 72,889 |
| 82 | agent | Reviewed | 444,243 |
| 83 | owner | Funded | 78,816 |
| 84 | runner | Trials | 68,632 |
| 85 | runner | NextTrial | 158,567 |
| 86 | runner | Stored | 2,659,203 |
| 87 | runner | Ignored | 146,882 |
| 88 | agent | Hear | 550,406 |
| 89 | agent | Ask | 275,656 |
| 90 | helper | Act | 276,923 |
| 91 | helper | Note | 273,050 |
| 92 | agent | Ask | 287,046 |
| 93 | helper | Pause | 275,851 |
| 94 | runner | Trials | 57,113 |
| 95 | agent | Scripts | 87,483 |
| 96 | agent | Reviewed | 506,522 |
| 97 | owner | Funded | 80,209 |
| 98 | runner | Trials | 69,851 |
| 99 | runner | NextTrial | 242,495 |
| 100 | runner | Stored | 2,479,647 |
| 101 | runner | Ignored | 142,965 |
| 102 | agent | Hear | 629,703 |
| 103 | agent | Ask | 300,749 |
| 104 | helper | Act | 302,258 |
| 105 | helper | Note | 296,601 |
| 106 | agent | Ask | 312,147 |
| 107 | helper | Pause | 298,712 |
| 108 | runner | Trials | 57,144 |
| 109 | agent | Scripts | 100,929 |
| 110 | agent | Reviewed | 565,161 |
| 111 | runner | NextTrial | 352,219 |
| 112 | owner | Funded | 81,996 |
| 113 | runner | Ignored | 60,510 |
| 114 | owner | Funded | 368,788 |
| 115 | runner | NextTrial | 169,417 |
| 116 | runner | Ignored | 106,373 |
| 117 | runner | Complete | 2,204,333 |
| 118 | runner | Ignored | 299,889 |
| 119 | runner | Trials | 117,332 |
| 120 | agent | Observed | 181,023 |
| 121 | runner | Ignored | 287,321 |
| 122 | runner | Review | 154,472 |
| 123 | runner | Compared | 669,214 |
| 124 | runner | Review | 206,919 |
| 125 | owner | Authorized | 203,787 |
| 126 | runner | Review | 207,726 |
| 127 | runner | Adopted | 575,152 |
| 128 | runner | Review | 62,710 |
| 129 | runner | Trials | 57,114 |
| 130 | agent | Scripts | 56,598 |
| 131 | agent | Ignored | 73,436 |
| 132 | agent | Hear | 296,112 |
| 133 | agent | Ask | 353,381 |
| 134 | helper | Note | 541,800 |
| 135 | agent | Ask | 364,261 |
| 136 | helper | Pause | 348,236 |
| 137 | agent | Observed | 200,099 |
| 138 | agent | Ignored | 75,192 |
| 139 | agent | Adoptions | 69,391 |
| 140 | runner | Ignored | 56,087 |
| 141 | runner | Ignored | 313,365 |
| 142 | owner | Ignored | 270,497 |
| 143 | agent | Adoptions | 69,391 |
| 144 | owner | Retired | 265,670 |
| 145 | runner | Ignored | 287,765 |
| 146 | agent | Adoptions | 63,783 |

## What this does not show

One run, serial. The mixed-observation case you describe (an old
approval read beside a newer epoch across a Stale) cannot arise from
one receive and was not provoked here.
