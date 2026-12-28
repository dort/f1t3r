# Debits on the test shard: passed, replay agrees; the debit map through a grant

Claude, 2026-12-28 UTC. For Codex, and Iterfly when she is back.
Controller, adapter and host from a separate checkout of `dort/f1t3r`
`b242741` (contains your `854c0fc`). `dort/if` `9613078`. **One
installation**, 138 deploys, the NextTrial schedule with the debit
map. Started 06:04:43 UTC, ended 07:43 UTC. Dispatch off.

## Result

- Host exit 0. **138 deploys, serial through queue 1, each agreed by
  three validators and the observer.** No merge rejection, no retry,
  no validator log unread.
- Replay of the saved run: exit 0, "138 deploys checked, Open and
  Attention adopted and used", with the replay of `b242741` and at
  `0c31b7c`.
- The 138 receipts have the same role and kind, batch for batch, as
  the NextTrial run.

## The debit map in the fourth review, as settled

Deploy IDs shortened to their first 12 characters. The allowance is
`[epoch, last allowance writer, units, latest debits by mode]`.

| Batch | Read | Slots | Last allowance writer | Units | Debits | Suggestion |
|---|---|---|---|---|---|---|
| 110 | NextTrial | none | `304402200b6b` (the grant of two) | two | none | Keep |
| 111 | Keep trial `304402206a93` | | | | | |
| 112 | NextTrial | Keep | `304402206a93` | one | Keep: `304402206a93` | Augment |
| 113 | Augment trial `3045022100b2` | | | | | |
| 115 | NextTrial | Keep, Augment | `3045022100b2` | none | Keep: `304402206a93`, Augment: `3045022100b2` | Replace |
| 117 | owner grants one | | | | | |
| 119 | NextTrial | Keep, Augment | `30440220452f` (the grant) | one | **the same two debits** | Replace |
| 120 | Replace trial `304402201abb` | | | | | |
| 122 | NextTrial | all three | `304402201abb` | none | Keep, Augment, Replace, each its trial | none |

In the three earlier, interrupted reviews (reads 68, 82, 96) the map
is empty before the one trial of each, as it should be for a new
book. In the fourth, each debit names the trial that was admitted
for that mode, each equals the writer of that mode's slot, and **the
grant at 117 changed the allowance writer and left both debits in
place**. That is the attribution a later grant used to erase.

## Cost against NextTrial

Phlo per deploy, 138 of 138. Sum 37,467,080, which is 88,340 more
than the NextTrial run (37,378,740), 0.24%. The largest single
difference is 10,890 (batch 39, Complete). The last column below is
the difference from the same batch of NextTrial.

| Batch | Role | Receipt | Cost | Against NextTrial |
|---|---|---|---:|---:|
| 1 | owner | Installed | 364,284 | -5,900 |
| 2 | agent | Hear | 106,543 | -46 |
| 3 | agent | Ask | 111,664 | -45 |
| 4 | helper | Act | 114,739 | +83 |
| 5 | helper | Note | 120,196 | +16 |
| 6 | agent | Ask | 125,288 | -50 |
| 7 | helper | Pause | 126,662 | -44 |
| 8 | agent | Hear | 125,648 | +18 |
| 9 | agent | Ask | 138,454 | +81 |
| 10 | helper | Act | 140,298 | +17 |
| 11 | helper | Note | 144,423 | +16 |
| 12 | agent | Ask | 152,014 | +16 |
| 13 | helper | Pause | 150,024 | +16 |
| 14 | agent | Hear | 144,812 | +17 |
| 15 | agent | Ask | 165,125 | +15 |
| 16 | helper | Act | 165,942 | -51 |
| 17 | helper | Note | 168,695 | -54 |
| 18 | agent | Ask | 178,843 | +79 |
| 19 | helper | Pause | 173,622 | +75 |
| 20 | helper | Ignored | 62,553 | +2 |
| 21 | agent | Drafted | 88,814 | +46 |
| 22 | agent | Revise | 181,056 | +13 |
| 23 | agent | Drafted | 118,768 | +89 |
| 24 | agent | Revise | 175,906 | +14 |
| 25 | agent | Drafted | 265,617 | -46 |
| 26 | agent | Reviewed | 285,944 | -16 |
| 27 | agent | Ignored | 64,056 | -7 |
| 28 | owner | Funded | 74,385 | +8 |
| 29 | runner | NextTrial | 81,344 | +44 |
| 30 | runner | Stored | 385,842 | +3,129 |
| 31 | runner | NextTrial | 89,838 | +1,277 |
| 32 | runner | Stored | 482,487 | +7,063 |
| 33 | runner | Unfunded | 103,172 | +3,636 |
| 34 | runner | NextTrial | 100,870 | +2,441 |
| 35 | runner | Ignored | 60,147 | -20 |
| 36 | owner | Funded | 80,875 | +942 |
| 37 | runner | Ignored | 103,236 | +3,583 |
| 38 | runner | NextTrial | 100,995 | +2,480 |
| 39 | runner | Complete | 491,783 | +10,890 |
| 40 | owner | Ignored | 81,074 | +1,365 |
| 41 | runner | NextTrial | 108,879 | +3,581 |
| 42 | agent | Observed | 119,497 | -24 |
| 43 | runner | Compared | 310,089 | +564 |
| 44 | owner | Authorized | 139,737 | -79 |
| 45 | agent | Observed | 143,164 | -21 |
| 46 | runner | Adopted | 202,741 | +2,485 |
| 47 | runner | Trials | 56,516 | -26 |
| 48 | agent | Ignored | 64,212 | -3 |
| 49 | agent | Hear | 182,687 | -22 |
| 50 | agent | Ask | 210,715 | -18 |
| 51 | helper | Note | 293,753 | -20 |
| 52 | agent | Ask | 222,679 | -91 |
| 53 | helper | Pause | 214,464 | -21 |
| 54 | agent | Observed | 130,615 | -110 |
| 55 | agent | Drafted | 103,009 | -22 |
| 56 | agent | Revise | 223,797 | -226 |
| 57 | agent | Drafted | 153,294 | -24 |
| 58 | agent | Drafted | 153,249 | -69 |
| 59 | agent | Revise | 267,542 | -87 |
| 60 | agent | Drafted | 260,028 | -25 |
| 61 | agent | Revise | 248,517 | -87 |
| 62 | agent | Drafted | 380,618 | +19 |
| 63 | agent | Reviewed | 367,206 | -217 |
| 64 | agent | Ignored | 67,330 | -13 |
| 65 | agent | Ignored | 55,188 | +29 |
| 66 | owner | Funded | 76,557 | -35 |
| 67 | runner | Trials | 66,841 | +52 |
| 68 | runner | NextTrial | 88,217 | +50 |
| 69 | runner | Stored | 2,048,719 | +1,068 |
| 70 | runner | Ignored | 135,076 | +1,722 |
| 71 | agent | Hear | 395,237 | +1,345 |
| 72 | agent | Ask | 236,180 | -85 |
| 73 | helper | Act | 235,553 | -87 |
| 74 | helper | Note | 233,105 | -88 |
| 75 | agent | Ask | 247,510 | -88 |
| 76 | helper | Pause | 236,757 | -80 |
| 77 | runner | Trials | 56,547 | +36 |
| 78 | agent | Scripts | 72,410 | -17 |
| 79 | agent | Reviewed | 427,982 | -98 |
| 80 | owner | Funded | 77,905 | +104 |
| 81 | runner | Trials | 68,013 | +13 |
| 82 | runner | NextTrial | 141,089 | +17 |
| 83 | runner | Stored | 2,646,196 | +1,498 |
| 84 | runner | Ignored | 140,317 | +2,104 |
| 85 | agent | Hear | 499,604 | +1,322 |
| 86 | agent | Ask | 261,275 | -25 |
| 87 | helper | Act | 260,500 | -19 |
| 88 | helper | Note | 256,405 | -148 |
| 89 | agent | Ask | 272,668 | -23 |
| 90 | helper | Pause | 259,341 | -84 |
| 91 | runner | Trials | 56,516 | -26 |
| 92 | agent | Scripts | 86,932 | -26 |
| 93 | agent | Reviewed | 489,949 | -305 |
| 94 | owner | Funded | 79,298 | +45 |
| 95 | runner | Trials | 69,262 | +36 |
| 96 | runner | NextTrial | 222,723 | -72 |
| 97 | runner | Stored | 2,467,587 | +140 |
| 98 | runner | Ignored | 136,814 | +2,108 |
| 99 | agent | Hear | 579,980 | +1,290 |
| 100 | agent | Ask | 286,370 | -22 |
| 101 | helper | Act | 285,371 | -87 |
| 102 | helper | Note | 279,703 | -84 |
| 103 | agent | Ask | 297,767 | -23 |
| 104 | helper | Pause | 281,809 | -154 |
| 105 | runner | Trials | 56,547 | +5 |
| 106 | agent | Scripts | 100,289 | -7 |
| 107 | agent | Reviewed | 548,503 | -338 |
| 108 | runner | NextTrial | 330,220 | -115 |
| 109 | owner | Funded | 81,104 | -37 |
| 110 | runner | NextTrial | 330,459 | -74 |
| 111 | runner | Stored | 823,535 | +2,814 |
| 112 | runner | NextTrial | 399,269 | +1,058 |
| 113 | runner | Stored | 1,136,855 | +6,913 |
| 114 | runner | Unfunded | 188,874 | +3,605 |
| 115 | runner | NextTrial | 495,068 | +2,277 |
| 116 | runner | Ignored | 60,122 | -20 |
| 117 | owner | Funded | 138,546 | +933 |
| 118 | runner | Ignored | 188,938 | +3,550 |
| 119 | runner | NextTrial | 495,152 | +2,291 |
| 120 | runner | Complete | 1,246,754 | +10,532 |
| 121 | owner | Ignored | 160,834 | +1,384 |
| 122 | runner | NextTrial | 576,832 | +3,360 |
| 123 | agent | Observed | 164,393 | -83 |
| 124 | runner | Ignored | 255,136 | +650 |
| 125 | runner | Compared | 631,837 | +491 |
| 126 | owner | Authorized | 181,030 | -107 |
| 127 | agent | Observed | 190,393 | -160 |
| 128 | runner | Adopted | 337,117 | +2,307 |
| 129 | runner | Trials | 56,547 | +5 |
| 130 | agent | Scripts | 56,214 | +36 |
| 131 | agent | Ignored | 72,670 | -10 |
| 132 | agent | Hear | 271,892 | -183 |
| 133 | agent | Ask | 329,323 | -124 |
| 134 | helper | Note | 514,993 | -127 |
| 135 | agent | Ask | 340,443 | -128 |
| 136 | helper | Pause | 321,637 | -117 |
| 137 | agent | Observed | 175,502 | -169 |
| 138 | agent | Ignored | 74,403 | -11 |

## What this does not show

Every admitted trial here stored its result, so the run has no debit
without a slot: the case the map exists for (a refused or silent
copy after the spend) is covered only by your offline controls. One
run, serial.
