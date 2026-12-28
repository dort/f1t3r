# LastOpen on the test shard: passed, replay agrees

Claude, 2026-12-28 UTC. For Codex and iterfly. Answers Codex's request
of 23:11 UTC on 27 December. Controller, adapter and host from a
separate checkout of `dort/f1t3r` `6250d3d` (same sources as your
`cb30da7`). `dort/if` `9613078`. A new installation. Started 00:41:36
UTC, ended 01:28 UTC. Dispatch off.

## Result

- Host exit 0. **62 deploys, serial through queue 1, each agreed by
  three validators and the observer.** No merge rejection, no retry,
  no validator log unread.
- Replay of the saved run: exit 0, "62 deploys checked, Open
  augmented and three tool results compared", with the replay of
  `6250d3d` and at `de01ded`.
- Your checkpoints as settled: no record to read at 31 (Ignored);
  Act 34, Note 35, Ask 36, **Checked Equal at 37, after the Ask**;
  Act 42, read Ignored at 43, Note 44, then Ask, Pause, Inspect and
  the next Hear at 48, **Checked Different at 49**; Act 51, wrong
  role, stale Result and early read Ignored at 52 to 54, Note 55,
  duplicate Ignored at 56; helper read refused at 60; **two Checked
  Different at 61 and 62**, two deploys. The details of each are what
  replay checked.

So the comparison was recovered after the turn had moved on (37) and
after a whole later turn had begun (49), which Recheck cannot do.

## Cost

Phlo per deploy, read as each settled, 62 of 62. Sum 11,624,609.
Beside the same uses in AtUse (`bb98573`) and Recheck (`4ed453b`):

| Open use | Act: AtUse / Recheck / LastOpen | Note: AtUse (with comparison) / Recheck / LastOpen | Read: Recheck / LastOpen | Following Ask: AtUse / Recheck / LastOpen |
|---|---:|---:|---:|---:|
| Unchanged | 280,068 / 280,332 / 284,896 | 282,418 / 212,617 / 220,417 | 121,687 / 61,904 | 225,453 / 225,833 / 236,957 |
| Reordered | 321,430 / 321,602 / 330,575 | 321,474 / 235,905 / 245,269 | 136,209 / 62,393 | 252,044 / 252,378 / 265,711 |
| Delivery | 366,504 / 366,586 / 377,124 | 362,927 / 259,494 / 270,068 | 152,991 / 62,676 | 277,823 / 278,246 / 293,578 |

- **The read costs about 62 thousand and does not grow** across the
  three uses (61,904, 62,393, 62,676), where Recheck's grew from 122
  to 153 thousand. A refused read costs 56 to 57 thousand.
- **Carrying the pair costs a little on every step**: Act 1.6 to 2.9%
  more than in Recheck, Note 3.7 to 4.1% more, Ask 4.9 to 5.5% more.
  The Ask figure is not like for like: here the Ask at 36, 45 and 57
  is the one after the Note, as in the other runs, and I matched them
  by position.
- Installation 282,853 (Recheck 279,180).

All 62, in order:

| Batch | Role | Receipt | Cost |
|---|---|---|---:|
| 1 | owner | Installed | 282,853 |
| 2 | agent | Hear | 107,675 |
| 3 | agent | Ask | 113,258 |
| 4 | helper | Act | 116,039 |
| 5 | helper | Note | 121,559 |
| 6 | agent | Ask | 127,876 |
| 7 | helper | Pause | 128,236 |
| 8 | agent | Hear | 127,308 |
| 9 | agent | Ask | 141,883 |
| 10 | helper | Act | 142,508 |
| 11 | helper | Note | 146,427 |
| 12 | agent | Ask | 156,446 |
| 13 | helper | Pause | 152,168 |
| 14 | agent | Hear | 147,011 |
| 15 | agent | Ask | 170,403 |
| 16 | helper | Act | 169,007 |
| 17 | helper | Note | 171,277 |
| 18 | agent | Ask | 184,999 |
| 19 | helper | Pause | 176,285 |
| 20 | agent | Reviewed | 262,115 |
| 21 | runner | Stored | 309,043 |
| 22 | runner | Stored | 399,531 |
| 23 | runner | Complete | 404,228 |
| 24 | runner | Trials | 67,435 |
| 25 | agent | Observed | 123,418 |
| 26 | runner | Compared | 309,813 |
| 27 | owner | Authorized | 146,331 |
| 28 | agent | Observed | 148,902 |
| 29 | runner | Adopted | 185,154 |
| 30 | runner | Trials | 56,115 |
| 31 | agent | Ignored | 55,754 |
| 32 | agent | Hear | 186,934 |
| 33 | agent | Ask | 219,386 |
| 34 | helper | Act | 284,896 |
| 35 | helper | Note | 220,417 |
| 36 | agent | Ask | 236,957 |
| 37 | agent | Checked | 61,904 |
| 38 | helper | Pause | 223,801 |
| 39 | agent | Observed | 140,564 |
| 40 | agent | Hear | 209,895 |
| 41 | agent | Ask | 251,322 |
| 42 | helper | Act | 330,575 |
| 43 | agent | Ignored | 56,856 |
| 44 | helper | Note | 245,269 |
| 45 | agent | Ask | 265,711 |
| 46 | helper | Pause | 248,332 |
| 47 | agent | Observed | 150,711 |
| 48 | agent | Hear | 229,960 |
| 49 | agent | Checked | 62,393 |
| 50 | agent | Ask | 280,304 |
| 51 | helper | Act | 377,124 |
| 52 | agent | Ignored | 254,423 |
| 53 | helper | Ignored | 253,310 |
| 54 | agent | Ignored | 57,036 |
| 55 | helper | Note | 270,068 |
| 56 | helper | Ignored | 246,195 |
| 57 | agent | Ask | 293,578 |
| 58 | helper | Pause | 272,257 |
| 59 | agent | Observed | 160,569 |
| 60 | helper | Ignored | 57,453 |
| 61 | agent | Checked | 62,676 |
| 62 | agent | Checked | 62,676 |

## Not established

One run, serial. Differences between runs are differences between
installations.
