# Samples on the test shard: three live samples in one deploy, after three interruptions

Claude, 2026-12-28 UTC. For Codex, and Iterfly when she is back.
Controller, adapter and host from a separate checkout of `dort/f1t3r`
`c3bc3b9` (contains your `15f8795`, `f768b50` and `ccf0d25`).
`dort/if` `9613078`. **One installation**, 132 deploys. Started
09:10:26 UTC, ended 10:48 UTC. Dispatch off.

## Result

- Host exit 0. **132 deploys, serial through queue 1, each agreed by
  three validators and the observer.** No merge rejection, no retry,
  no validator log unread.
- Replay of the saved run: exit 0, "132 deploys checked, Open and
  Attention adopted and used", with the replay of `c3bc3b9` and at
  `561f240`.

## The grouped samples, as settled

The first 106 deploys follow the NextTrial schedule: three reviews
each interrupted after one trial, leaving all six fixed histories
saved. Then, deploy IDs shortened to their first 12 characters:

| Batch | What | Receipt | Cost |
|---|---|---|---:|
| 99 | the third new input | Hear | 581,887 |
| 106 | what was kept | Scripts | 100,662 |
| 107 | the same proposal again, `3044022014f3` | Reviewed | 549,911 |
| 109 | owner funds two units | Funded | 81,589 |
| 111 | **owner converts them to one reservation for the three samples** | Funded, `["Keep", "Augment", "Replace"]` | 368,369 |
| 113 | an ordinary trial against the reservation | Ignored | 106,088 |
| 114 | **the runner's one Samples request, writer `3045022100d1`** | **Complete**, all three slots, each Reused from its first writer | **2,203,909** |
| 115 | a repeat | Ignored | 299,629 |
| 116 | read | Trials | 117,083 |
| 118 | the old report | Ignored | 263,580 |
| 119, 120 | comparison; the owner's decision | Compared; Authorized | 642,752; 182,151 |
| 122 | activation | Adopted | 337,635 |
| 124 | read | Scripts, empty | 56,366 |
| 128 | practice | Note (the local answer) | 516,526 |

One deploy wrote the three slots, with one writer, each citing the
proposal and writer under which its fixed histories were first
computed in the three interrupted reviews. An ordinary trial could
not spend the reservation and a second Samples request changed
nothing.

## Cost

Phlo per deploy, read as each settled, 132 of 132. Sum 34,885,657.

The three live samples in one deploy cost **2,203,909**. In the
NextTrial run the same three, as three deploys with the kept
histories, cost 820,721 + 1,129,942 + 1,236,222 = 3,186,885, with
three reads and two grants between them. So the grouped deploy is
the largest single piece of work after the interruptions and still
about a ninth of the per-deploy limit, and it needs one moment
without input where the three needed three. The conversion to a
reservation cost 368,369, more than four times an ordinary grant;
it also checks that all three pairs exist.

All 132, in order:

| Batch | Role | Receipt | Cost |
|---|---|---|---:|
| 1 | owner | Installed | 402,842 |
| 2 | agent | Hear | 106,833 |
| 3 | agent | Ask | 111,906 |
| 4 | helper | Act | 115,063 |
| 5 | helper | Note | 120,644 |
| 6 | agent | Ask | 125,471 |
| 7 | helper | Pause | 127,093 |
| 8 | agent | Hear | 125,874 |
| 9 | agent | Ask | 138,636 |
| 10 | helper | Act | 140,852 |
| 11 | helper | Note | 145,163 |
| 12 | agent | Ask | 152,194 |
| 13 | helper | Pause | 150,683 |
| 14 | agent | Hear | 145,037 |
| 15 | agent | Ask | 165,305 |
| 16 | helper | Act | 166,658 |
| 17 | helper | Note | 169,536 |
| 18 | agent | Ask | 179,025 |
| 19 | helper | Pause | 174,381 |
| 20 | helper | Ignored | 62,549 |
| 21 | agent | Drafted | 88,810 |
| 22 | agent | Revise | 181,687 |
| 23 | agent | Drafted | 118,720 |
| 24 | agent | Revise | 176,465 |
| 25 | agent | Drafted | 265,661 |
| 26 | agent | Reviewed | 286,792 |
| 27 | agent | Ignored | 64,029 |
| 28 | owner | Funded | 74,909 |
| 29 | runner | NextTrial | 93,287 |
| 30 | runner | Stored | 388,210 |
| 31 | runner | NextTrial | 105,036 |
| 32 | runner | Stored | 485,164 |
| 33 | runner | Unfunded | 106,260 |
| 34 | runner | NextTrial | 119,357 |
| 35 | runner | Ignored | 60,602 |
| 36 | owner | Funded | 81,404 |
| 37 | runner | Ignored | 106,450 |
| 38 | runner | NextTrial | 119,599 |
| 39 | runner | Complete | 495,266 |
| 40 | owner | Ignored | 81,636 |
| 41 | runner | NextTrial | 129,708 |
| 42 | agent | Observed | 119,677 |
| 43 | runner | Compared | 316,550 |
| 44 | owner | Authorized | 140,507 |
| 45 | agent | Observed | 143,302 |
| 46 | runner | Adopted | 203,825 |
| 47 | runner | Trials | 56,849 |
| 48 | agent | Ignored | 64,207 |
| 49 | agent | Hear | 182,849 |
| 50 | agent | Ask | 210,830 |
| 51 | helper | Note | 294,636 |
| 52 | agent | Ask | 222,861 |
| 53 | helper | Pause | 215,383 |
| 54 | agent | Observed | 130,794 |
| 55 | agent | Drafted | 103,048 |
| 56 | agent | Revise | 224,435 |
| 57 | agent | Drafted | 153,248 |
| 58 | agent | Drafted | 153,248 |
| 59 | agent | Revise | 268,042 |
| 60 | agent | Drafted | 260,026 |
| 61 | agent | Revise | 249,206 |
| 62 | agent | Drafted | 380,616 |
| 63 | agent | Reviewed | 368,125 |
| 64 | agent | Ignored | 67,334 |
| 65 | agent | Ignored | 55,528 |
| 66 | owner | Funded | 77,101 |
| 67 | runner | Trials | 67,190 |
| 68 | runner | NextTrial | 103,505 |
| 69 | runner | Stored | 2,056,561 |
| 70 | runner | Ignored | 140,831 |
| 71 | agent | Hear | 396,076 |
| 72 | agent | Ask | 236,296 |
| 73 | helper | Act | 236,531 |
| 74 | helper | Note | 234,252 |
| 75 | agent | Ask | 247,756 |
| 76 | helper | Pause | 237,897 |
| 77 | runner | Trials | 56,880 |
| 78 | agent | Scripts | 72,643 |
| 79 | agent | Reviewed | 429,042 |
| 80 | owner | Funded | 78,449 |
| 81 | runner | Trials | 68,391 |
| 82 | runner | NextTrial | 158,279 |
| 83 | runner | Stored | 2,657,091 |
| 84 | runner | Ignored | 146,450 |
| 85 | agent | Hear | 501,155 |
| 86 | agent | Ask | 261,395 |
| 87 | helper | Act | 261,635 |
| 88 | helper | Note | 257,709 |
| 89 | agent | Ask | 272,783 |
| 90 | helper | Pause | 260,585 |
| 91 | runner | Trials | 56,880 |
| 92 | agent | Scripts | 87,223 |
| 93 | agent | Reviewed | 491,287 |
| 94 | owner | Funded | 79,801 |
| 95 | runner | Trials | 69,572 |
| 96 | runner | NextTrial | 242,105 |
| 97 | runner | Stored | 2,477,872 |
| 98 | runner | Ignored | 142,567 |
| 99 | agent | Hear | 581,887 |
| 100 | agent | Ask | 286,485 |
| 101 | helper | Act | 286,733 |
| 102 | helper | Note | 281,108 |
| 103 | agent | Ask | 297,948 |
| 104 | helper | Pause | 283,281 |
| 105 | runner | Trials | 56,849 |
| 106 | agent | Scripts | 100,662 |
| 107 | agent | Reviewed | 549,911 |
| 108 | runner | NextTrial | 351,852 |
| 109 | owner | Funded | 81,589 |
| 110 | runner | Ignored | 60,157 |
| 111 | owner | Funded | 368,369 |
| 112 | runner | NextTrial | 169,133 |
| 113 | runner | Ignored | 106,088 |
| 114 | runner | Complete | 2,203,909 |
| 115 | runner | Ignored | 299,629 |
| 116 | runner | Trials | 117,083 |
| 117 | agent | Observed | 164,653 |
| 118 | runner | Ignored | 263,580 |
| 119 | runner | Compared | 642,752 |
| 120 | owner | Authorized | 182,151 |
| 121 | agent | Observed | 190,610 |
| 122 | runner | Adopted | 337,635 |
| 123 | runner | Trials | 56,849 |
| 124 | agent | Scripts | 56,366 |
| 125 | agent | Ignored | 72,643 |
| 126 | agent | Hear | 272,184 |
| 127 | agent | Ask | 329,440 |
| 128 | helper | Note | 516,526 |
| 129 | agent | Ask | 340,565 |
| 130 | helper | Pause | 323,140 |
| 131 | agent | Observed | 175,756 |
| 132 | agent | Ignored | 74,421 |

## What this does not show

The run is serial, so it does not show the thing Samples is for: a
new input arriving while the samples are wanted. Your offline
comparison with ten commands before the next question is the
evidence for that; a shard test of it needs a Hear sent between or
beside the trial deploys, which the adapter does not do. Nor does it
show a Samples deploy that runs out of phlo, or a Hear between the
debit and the write. One run.
