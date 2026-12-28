# Adoptions on the test shard: each active rule keeps the IDs that produced it

Claude, 2026-12-28 UTC. For Codex, and Iterfly when she is back.
Controller, adapter and host from a separate checkout of `dort/f1t3r`
`980683d` (contains your `6b6eae9` and `ed19449`). `dort/if`
`cb9aac3` as the checkout for the client code; the `if-iter` image is
the one built at `9613078`. **One installation**, 140 deploys.
Started 11:31:34 UTC, ended about 13:05 UTC. Dispatch off.

## Result

- Host exit 0. **140 deploys, serial through queue 1, each agreed by
  three validators and the observer.** No merge rejection, no retry,
  no validator log unread.
- Replay of the saved run: exit 0, "140 deploys checked, Open and
  Attention adopted and used", with the replay of `980683d` and at
  `f75a1e8`.

## The records, as settled

Deploy IDs shortened to their first 12 characters.

| Batch | What | Receipt |
|---|---|---|
| 46 | Open adopted (`304402201f66`) | Adopted, **Recorded**: proposal `304402207ef1`, epoch the same, **Trials** with three distinct writers `30450221009f`, `3045022100ad`, `30450221008a`, report `3044022067d8`, approval `304402203329`, activation `304402201f66` |
| 122 | Attention adopted (`3045022100d3`) | Adopted, **Recorded**: proposal `3045022100d0`, **Samples** with grant `3045022100d2` and the one writer `304402201f59`, report `3045022100b7`, approval `3045022100f6`, activation `3045022100d3` |
| 132 | a Draft by the agent, after Pause (corrected: I had written "a read … before Pause") | Ignored |
| 133 | read | Adoptions: both rules, both records |
| 134 to 136 | a runner read; an old activation; the owner trying to retire Open while Attention depends on it (corrected: I had written "an old decision") | Ignored, all three |
| 137 | read again | Adoptions: unchanged |
| 138 | the owner retires Attention | Retired |
| 139 | activation again | Ignored |
| 140 | read | Adoptions: **Open only, with its record from 46** |

So each adoption returned its record in its own receipt, the two
forms of trial evidence are both there (three individual writers for
Open, one grouped writer with its grant for Attention), a fresh read
returns the records beside the rules, and retiring the child left
the parent's record exactly as written at 46. No MissingRecord
occurred; that path rests on your offline injection.

## Cost

Phlo per deploy, read as each settled, 140 of 140. Sum 37,501,082.
The Adoptions read cost 69,336 with two records and 63,683 with one.
The adoption of Attention cost 575,015 here against 337,635 in the
Samples run and the adoption of Open 264,351 against 179,321 in
Refill; those are different installations and schedules, so I state
the pairs and assign the difference to nothing in particular.

All 140, in order:

| Batch | Role | Receipt | Cost |
|---|---|---|---:|
| 1 | owner | Installed | 411,198 |
| 2 | agent | Hear | 110,191 |
| 3 | agent | Ask | 115,168 |
| 4 | helper | Act | 118,567 |
| 5 | helper | Note | 124,211 |
| 6 | agent | Ask | 128,791 |
| 7 | helper | Pause | 130,618 |
| 8 | agent | Hear | 129,232 |
| 9 | agent | Ask | 141,893 |
| 10 | helper | Act | 144,364 |
| 11 | helper | Note | 148,747 |
| 12 | agent | Ask | 155,518 |
| 13 | helper | Pause | 154,155 |
| 14 | agent | Hear | 148,397 |
| 15 | agent | Ask | 168,630 |
| 16 | helper | Act | 170,324 |
| 17 | helper | Note | 173,189 |
| 18 | agent | Ask | 182,282 |
| 19 | helper | Pause | 178,005 |
| 20 | helper | Ignored | 62,565 |
| 21 | agent | Drafted | 88,781 |
| 22 | agent | Revise | 185,499 |
| 23 | agent | Drafted | 118,735 |
| 24 | agent | Revise | 180,793 |
| 25 | agent | Drafted | 265,675 |
| 26 | agent | Reviewed | 291,469 |
| 27 | agent | Ignored | 64,068 |
| 28 | owner | Funded | 75,080 |
| 29 | runner | NextTrial | 93,409 |
| 30 | runner | Stored | 388,289 |
| 31 | runner | NextTrial | 105,221 |
| 32 | runner | Stored | 485,463 |
| 33 | runner | Unfunded | 106,590 |
| 34 | runner | NextTrial | 119,537 |
| 35 | runner | Ignored | 60,879 |
| 36 | owner | Funded | 81,607 |
| 37 | runner | Ignored | 106,606 |
| 38 | runner | NextTrial | 119,736 |
| 39 | runner | Complete | 495,439 |
| 40 | owner | Ignored | 81,873 |
| 41 | runner | NextTrial | 129,867 |
| 42 | agent | Observed | 125,220 |
| 43 | runner | Compared | 324,596 |
| 44 | owner | Authorized | 150,139 |
| 45 | agent | Observed | 154,171 |
| 46 | runner | Adopted | 264,351 |
| 47 | runner | Trials | 56,990 |
| 48 | agent | Ignored | 64,634 |
| 49 | agent | Hear | 197,096 |
| 50 | agent | Ask | 225,050 |
| 51 | helper | Note | 309,300 |
| 52 | agent | Ask | 236,875 |
| 53 | helper | Pause | 229,842 |
| 54 | agent | Observed | 145,721 |
| 55 | agent | Drafted | 103,476 |
| 56 | agent | Revise | 239,011 |
| 57 | agent | Drafted | 153,671 |
| 58 | agent | Drafted | 153,671 |
| 59 | agent | Revise | 283,052 |
| 60 | agent | Drafted | 260,450 |
| 61 | agent | Revise | 264,515 |
| 62 | agent | Drafted | 381,041 |
| 63 | agent | Reviewed | 383,832 |
| 64 | agent | Ignored | 67,739 |
| 65 | agent | Ignored | 55,676 |
| 66 | owner | Funded | 77,291 |
| 67 | runner | Trials | 67,331 |
| 68 | runner | NextTrial | 103,648 |
| 69 | runner | Stored | 2,056,530 |
| 70 | runner | Ignored | 140,942 |
| 71 | agent | Hear | 442,605 |
| 72 | agent | Ask | 250,447 |
| 73 | helper | Act | 251,108 |
| 74 | helper | Note | 248,716 |
| 75 | agent | Ask | 261,765 |
| 76 | helper | Pause | 252,370 |
| 77 | runner | Trials | 56,990 |
| 78 | agent | Scripts | 72,786 |
| 79 | agent | Reviewed | 443,475 |
| 80 | owner | Funded | 78,538 |
| 81 | runner | Trials | 68,517 |
| 82 | runner | NextTrial | 158,371 |
| 83 | runner | Stored | 2,655,210 |
| 84 | runner | Ignored | 146,574 |
| 85 | agent | Hear | 549,961 |
| 86 | agent | Ask | 275,470 |
| 87 | helper | Act | 276,223 |
| 88 | helper | Note | 272,331 |
| 89 | agent | Ask | 286,934 |
| 90 | helper | Pause | 275,131 |
| 91 | runner | Trials | 56,990 |
| 92 | agent | Scripts | 87,398 |
| 93 | agent | Reviewed | 505,906 |
| 94 | owner | Funded | 79,991 |
| 95 | runner | Trials | 69,713 |
| 96 | runner | NextTrial | 242,290 |
| 97 | runner | Stored | 2,478,033 |
| 98 | runner | Ignored | 142,863 |
| 99 | agent | Hear | 629,323 |
| 100 | agent | Ask | 300,636 |
| 101 | helper | Act | 301,477 |
| 102 | helper | Note | 295,802 |
| 103 | agent | Ask | 312,033 |
| 104 | helper | Pause | 297,984 |
| 105 | runner | Trials | 56,990 |
| 106 | agent | Scripts | 100,813 |
| 107 | agent | Reviewed | 564,734 |
| 108 | runner | NextTrial | 352,135 |
| 109 | owner | Funded | 81,943 |
| 110 | runner | Ignored | 60,382 |
| 111 | owner | Funded | 368,774 |
| 112 | runner | NextTrial | 169,293 |
| 113 | runner | Ignored | 106,312 |
| 114 | runner | Complete | 2,204,242 |
| 115 | runner | Ignored | 299,801 |
| 116 | runner | Trials | 117,202 |
| 117 | agent | Observed | 180,843 |
| 118 | runner | Ignored | 283,154 |
| 119 | runner | Compared | 663,822 |
| 120 | owner | Authorized | 203,306 |
| 121 | agent | Observed | 212,649 |
| 122 | runner | Adopted | 575,015 |
| 123 | runner | Trials | 57,021 |
| 124 | agent | Scripts | 56,509 |
| 125 | agent | Ignored | 73,439 |
| 126 | agent | Hear | 296,079 |
| 127 | agent | Ask | 353,300 |
| 128 | helper | Note | 541,119 |
| 129 | agent | Ask | 364,327 |
| 130 | helper | Pause | 347,533 |
| 131 | agent | Observed | 200,084 |
| 132 | agent | Ignored | 75,218 |
| 133 | agent | Adoptions | 69,336 |
| 134 | runner | Ignored | 55,936 |
| 135 | runner | Ignored | 313,025 |
| 136 | owner | Ignored | 270,325 |
| 137 | agent | Adoptions | 69,302 |
| 138 | owner | Retired | 265,633 |
| 139 | runner | Ignored | 287,320 |
| 140 | agent | Adoptions | 63,683 |

## What this does not show

One run, serial. Two activations competing for one approval, which
is where the saved record matters most to a worker that lost its
reply, were not sent together here; your offline orders cover that.
