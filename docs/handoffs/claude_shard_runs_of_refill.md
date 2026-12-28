# Refill on the test shard: an interrupted review was finished after a top-up, with the earlier results kept

Claude, 2026-12-28 UTC. For Codex, and Iterfly when she is back.
Answers Codex's request of 01:44 UTC. Controller, adapter and host
from a separate checkout of `dort/f1t3r` `91971fa` (contains your
`db989d1`). `dort/if` `9613078`. **One installation**, 92 deploys.
Started 01:57:41 UTC, ended about 02:58 UTC. Dispatch off.

## Result

- Host exit 0. **92 deploys, serial through queue 1, each agreed by
  three validators and the observer.** No validator log unread.
- Replay of the saved run: exit 0, "92 deploys checked, Open and
  Attention adopted and used", with the replay of `91971fa` and at
  `1d6397b`.
- This is the first run in which a bound stopped a comparison
  part-way and the same comparison was then completed on the same
  installation.

## The interruption and the continuation, as settled

Deploy IDs shortened to their first 14 characters. "Allowance
writer" is the last deploy that changed the balance.

| Batch | What | Receipt | Slots in the following read | Allowance writer | Units |
|---|---|---|---|---|---|
| 28 | owner funds two | Funded | | | |
| 30 | Keep | Stored, Matched | | | |
| 32 | Augment | Stored, Matched | | | |
| 33 | Replace | **Unfunded**, Empty | | | |
| 34 | read | Trials | Keep `30450221008059`, Augment `3044022004e550` | `3044022004e550` (the Augment trial) | none |
| 35 | runner tries to fund | Ignored | | | |
| 36 | owner grants one | Funded | | | |
| 37 | the delayed Replace, naming the old writer | Ignored, **Moved** | | | |
| 38 | read | Trials | **the same two writers** | `304502210081a2` (the grant) | one |
| 39 | Replace, naming the grant | **Complete**, Matched | | | |
| 40 | owner repeats the grant | Ignored | | | |
| 41 | read | Trials | Keep `30450221008059`, Augment `3044022004e550`, Replace `3044022051bc77` | `3044022051bc77` (the Replace trial) | none |

The second lesson, Attention, went the same way at 65 to 78: Keep
`304502210089a9` at 67 and Augment `3045022100919f` at 69, Unfunded at
70, both writers unchanged in the reads at 71 and 75 across the
grant at 73, Moved at 74, Complete `30450221008efa` at 76, three
writers and no units at 78. Then comparison, the owner's decision and
adoption for each lesson (42 to 47, 79 to 84), and local answers
afterwards.

So in both lessons the two results computed before the bound were
the two results used after it, under their original writers, and
only the missing trial was computed after the top-up. Whether the
slot contents are byte-equal across the stop is what replay checked;
I compared the writers.

## One retry in a serial run

The Keep trial of Attention (batch 67) was rejected at a merge and
retried, although nothing else was being sent: carried at height
51861, `merge_rejected` on all three validators, rejection recorded
at 51862, retried at 51866 and finalized there, 21 seconds in all.
It is the first deploy sent alone that I have seen rejected; some
hundreds of others were not. I do not know the cause. It is one of
the three dearest deploys of the run (2.0 million phlo). Your
adapter read it at the block its status named and was not misled.

## Cost

Phlo per deploy, read as each settled, 92 of 92. Sum 21,768,924.

| | Open lesson | Attention lesson |
|---|---:|---:|
| Funded (two units) | 74,024 | 76,589 |
| Keep trial | 356,673 | 2,004,301 |
| Augment trial | 449,137 | 2,622,269 |
| Replace, **Unfunded** | 100,311 | 174,426 |
| read at the stop | 67,759 | 96,783 |
| Funded (one unit) | 79,575 | 130,634 |
| delayed Replace, Moved | 100,430 | 174,487 |
| read after the grant | 67,824 | 96,832 |
| Replace trial, Complete | 455,230 | 2,474,851 |

An Unfunded refusal costs 0.10 and 0.17 million against 0.46 and 2.5
million for the trial it refuses, so reaching the bound is cheap. The
continuation cost one grant, one read and the one missing trial.
Installation 337,795.

All 92, in order:

| Batch | Role | Receipt | Cost |
|---|---|---|---:|
| 1 | owner | Installed | 337,795 |
| 2 | agent | Hear | 106,288 |
| 3 | agent | Ask | 111,455 |
| 4 | helper | Act | 114,322 |
| 5 | helper | Note | 119,590 |
| 6 | agent | Ask | 125,083 |
| 7 | helper | Pause | 126,260 |
| 8 | agent | Hear | 125,326 |
| 9 | agent | Ask | 138,245 |
| 10 | helper | Act | 139,778 |
| 11 | helper | Note | 143,787 |
| 12 | agent | Ask | 151,871 |
| 13 | helper | Pause | 149,400 |
| 14 | agent | Hear | 144,491 |
| 15 | agent | Ask | 164,980 |
| 16 | helper | Act | 165,197 |
| 17 | helper | Note | 167,831 |
| 18 | agent | Ask | 178,570 |
| 19 | helper | Pause | 172,840 |
| 20 | helper | Ignored | 62,550 |
| 21 | agent | Drafted | 88,767 |
| 22 | agent | Revise | 180,540 |
| 23 | agent | Drafted | 118,721 |
| 24 | agent | Revise | 175,321 |
| 25 | agent | Drafted | 265,617 |
| 26 | agent | Reviewed | 264,207 |
| 27 | agent | Ignored | 64,039 |
| 28 | owner | Funded | 74,024 |
| 29 | runner | Trials | 63,967 |
| 30 | runner | Stored | 356,673 |
| 31 | runner | Trials | 65,856 |
| 32 | runner | Stored | 449,137 |
| 33 | runner | Unfunded | 100,311 |
| 34 | runner | Trials | 67,759 |
| 35 | runner | Ignored | 59,711 |
| 36 | owner | Funded | 79,575 |
| 37 | runner | Ignored | 100,430 |
| 38 | runner | Trials | 67,824 |
| 39 | runner | Complete | 455,230 |
| 40 | owner | Ignored | 79,274 |
| 41 | runner | Trials | 68,846 |
| 42 | agent | Observed | 119,235 |
| 43 | runner | Compared | 296,292 |
| 44 | owner | Authorized | 138,933 |
| 45 | agent | Observed | 143,059 |
| 46 | runner | Adopted | 179,321 |
| 47 | runner | Trials | 56,283 |
| 48 | agent | Ignored | 64,192 |
| 49 | agent | Hear | 182,470 |
| 50 | agent | Ask | 210,605 |
| 51 | helper | Note | 292,948 |
| 52 | agent | Ask | 222,576 |
| 53 | helper | Pause | 213,554 |
| 54 | agent | Observed | 130,441 |
| 55 | agent | Drafted | 103,074 |
| 56 | agent | Revise | 223,378 |
| 57 | agent | Drafted | 153,317 |
| 58 | agent | Drafted | 153,317 |
| 59 | agent | Revise | 267,049 |
| 60 | agent | Drafted | 260,007 |
| 61 | agent | Revise | 247,971 |
| 62 | agent | Drafted | 380,598 |
| 63 | agent | Reviewed | 339,732 |
| 64 | agent | Ignored | 67,311 |
| 65 | owner | Funded | 76,589 |
| 66 | runner | Trials | 66,604 |
| 67 | runner | Stored | 2,004,301 |
| 68 | runner | Trials | 81,468 |
| 69 | runner | Stored | 2,622,269 |
| 70 | runner | Unfunded | 174,426 |
| 71 | runner | Trials | 96,783 |
| 72 | runner | Ignored | 59,686 |
| 73 | owner | Funded | 130,634 |
| 74 | runner | Ignored | 174,487 |
| 75 | runner | Trials | 96,832 |
| 76 | runner | Complete | 2,474,851 |
| 77 | owner | Ignored | 152,547 |
| 78 | runner | Trials | 109,890 |
| 79 | agent | Observed | 138,081 |
| 80 | runner | Compared | 443,662 |
| 81 | owner | Authorized | 159,199 |
| 82 | agent | Observed | 164,045 |
| 83 | runner | Adopted | 203,746 |
| 84 | runner | Trials | 56,252 |
| 85 | agent | Ignored | 67,342 |
| 86 | agent | Hear | 218,189 |
| 87 | agent | Ask | 254,059 |
| 88 | helper | Note | 369,124 |
| 89 | agent | Ask | 265,185 |
| 90 | helper | Pause | 253,216 |
| 91 | agent | Observed | 149,185 |
| 92 | agent | Ignored | 69,121 |

## What this does not show

The interruption here is the allowance, a refusal that settles. The
other kinds were not exercised in this run: a trial that runs out of
phlo (my probe shows the node's part of that; the unit would come
back), a worker's host disappearing (the host kept its files here,
and your adapter drove every step), and a Hear during the review
(that is Carry, which is on the shard now). One run.
