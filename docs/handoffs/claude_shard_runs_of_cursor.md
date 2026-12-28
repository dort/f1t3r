# Cursor on the test shard: the search one candidate at a time, passed, replay agrees

Claude, 2026-12-28 UTC. For Codex, and Iterfly when she is back.
Controller, adapter and host from a separate checkout of `dort/f1t3r`
`980683d` (contains your `6db02a0` and the fix `6a4a887`). `dort/if`
`cb9aac3` for the client. **One installation**, 101 deploys. Started
14:55:38 UTC, ended about 16:05 UTC. Dispatch off.

## Result

- Host exit 0. **101 deploys, serial through queue 1, each agreed by
  three validators and the observer.** No merge rejection, no retry,
  no validator log unread.
- Replay of the saved run: exit 0, "101 deploys checked, Open and
  Attention adopted and used", with the replay of `980683d` and at
  `68ee6d2`.
- Receipts by kind: Installed 1, Hear 5, Ask 10, Act 3, Note 5,
  Pause 5, Searching 12, Tried 12, Drafted 8, Revise 5, Reviewed 2,
  Stored 4, Complete 2, Trials 4, Observed 6, Compared 2,
  Authorized 2, Adopted 2, Ignored 11.

## The search, step by step

Each Advance tested one candidate and saved the position. The twelve,
as settled:

| Batch | Lesson | Receipt | Verdict | Cost |
|---|---|---|---|---:|
| 22 | Open | Tried | Fits | 100,088 |
| 26 | Open | Tried | Fits | 111,464 |
| 30 | Open | Tried | Miss | 123,117 |
| 33 | Open | Tried | Miss | 148,328 |
| 36 | Open | Tried | Miss | 141,056 |
| 39 | Open | Tried | Fits | 141,474 |
| 61 | Attention | Tried | Fits | 123,983 |
| 65 | Attention | Tried | Fits | 139,273 |
| 70 | Attention | Tried | Miss | 142,067 |
| 73 | Attention | Tried | Fits | 166,189 |
| 77 | Attention | Tried | Miss | 153,674 |
| 80 | Attention | Tried | Fits | 184,863 |

Each Fits was followed by a Drafted read carrying the proposal, each
Miss by another Searching read and Advance. Five candidates missed
and the search went on from the next position, without starting
again.

## Cost

Phlo per deploy, 101 of 101. Sum 21,539,876.

| | Cursor (this run) | Pruned (`5f3d646`) |
|---|---:|---:|
| The candidate tests | 12 Tried, 1,675,576 | inside the 8 Drafts |
| The reads around them | 12 Searching 866,936; 8 Drafted 594,586 | |
| All search deploys | 3,137,098 in 32 deploys | 1,523,459 in 8 deploys |
| **The largest single search deploy** | **184,863** | **380,642** (and 846,363 in Linked) |

Stated as what the owner's criterion asks: the search as a whole
costs more here, because each candidate is its own deploy with a
read before it, and **no single piece is larger than 184,863 phlo
and no piece grows with the number of candidates already tried**
(100,088 to 184,863 over twelve, against a Draft that doubled per
step in Linked). A bound that interrupts it loses at most one
candidate's test, and the saved position says where to go on.

All 101, in order:

| Batch | Role | Receipt | Cost |
|---|---|---|---:|
| 1 | owner | Installed | 337,688 |
| 2 | agent | Hear | 107,253 |
| 3 | agent | Ask | 112,350 |
| 4 | helper | Act | 115,437 |
| 5 | helper | Note | 121,130 |
| 6 | agent | Ask | 126,348 |
| 7 | helper | Pause | 127,823 |
| 8 | agent | Hear | 126,830 |
| 9 | agent | Ask | 139,758 |
| 10 | helper | Act | 141,764 |
| 11 | helper | Note | 146,060 |
| 12 | agent | Ask | 153,643 |
| 13 | helper | Pause | 151,752 |
| 14 | agent | Hear | 146,533 |
| 15 | agent | Ask | 167,119 |
| 16 | helper | Act | 168,011 |
| 17 | helper | Note | 170,909 |
| 18 | agent | Ask | 181,037 |
| 19 | helper | Pause | 175,812 |
| 20 | runner | Ignored | 67,370 |
| 21 | agent | Searching | 67,635 |
| 22 | agent | Tried | 100,088 |
| 23 | agent | Drafted | 69,704 |
| 24 | agent | Revise | 185,203 |
| 25 | agent | Searching | 69,418 |
| 26 | agent | Tried | 111,464 |
| 27 | agent | Drafted | 70,401 |
| 28 | agent | Revise | 179,828 |
| 29 | agent | Searching | 69,975 |
| 30 | agent | Tried | 123,117 |
| 31 | agent | Ignored | 74,853 |
| 32 | agent | Searching | 70,209 |
| 33 | agent | Tried | 148,328 |
| 34 | agent | Ignored | 77,351 |
| 35 | agent | Searching | 71,087 |
| 36 | agent | Tried | 141,056 |
| 37 | agent | Ignored | 76,991 |
| 38 | agent | Searching | 70,946 |
| 39 | agent | Tried | 141,474 |
| 40 | agent | Drafted | 72,509 |
| 41 | agent | Reviewed | 265,981 |
| 42 | agent | Ignored | 69,621 |
| 43 | runner | Stored | 297,054 |
| 44 | runner | Stored | 382,823 |
| 45 | runner | Complete | 382,316 |
| 46 | runner | Trials | 67,468 |
| 47 | agent | Observed | 122,146 |
| 48 | runner | Compared | 309,923 |
| 49 | owner | Authorized | 146,631 |
| 50 | agent | Observed | 147,719 |
| 51 | runner | Adopted | 184,848 |
| 52 | runner | Trials | 56,139 |
| 53 | agent | Ignored | 69,855 |
| 54 | agent | Hear | 186,286 |
| 55 | agent | Ask | 214,609 |
| 56 | helper | Note | 297,517 |
| 57 | agent | Ask | 226,836 |
| 58 | helper | Pause | 218,554 |
| 59 | agent | Observed | 133,921 |
| 60 | agent | Searching | 73,022 |
| 61 | agent | Tried | 123,983 |
| 62 | agent | Drafted | 75,188 |
| 63 | agent | Revise | 230,930 |
| 64 | agent | Searching | 74,133 |
| 65 | agent | Tried | 139,273 |
| 66 | agent | Drafted | 75,970 |
| 67 | agent | Drafted | 75,970 |
| 68 | agent | Revise | 274,384 |
| 69 | agent | Searching | 74,688 |
| 70 | agent | Tried | 142,067 |
| 71 | agent | Ignored | 80,573 |
| 72 | agent | Searching | 74,585 |
| 73 | agent | Tried | 166,189 |
| 74 | agent | Drafted | 77,173 |
| 75 | agent | Revise | 256,719 |
| 76 | agent | Searching | 75,644 |
| 77 | agent | Tried | 153,674 |
| 78 | agent | Ignored | 82,321 |
| 79 | agent | Searching | 75,594 |
| 80 | agent | Tried | 184,863 |
| 81 | agent | Drafted | 77,671 |
| 82 | agent | Reviewed | 341,519 |
| 83 | agent | Ignored | 73,939 |
| 84 | runner | Stored | 1,921,715 |
| 85 | runner | Stored | 2,487,150 |
| 86 | runner | Complete | 2,285,230 |
| 87 | runner | Trials | 108,489 |
| 88 | agent | Observed | 141,947 |
| 89 | runner | Compared | 461,782 |
| 90 | owner | Authorized | 168,693 |
| 91 | agent | Observed | 170,022 |
| 92 | runner | Adopted | 210,135 |
| 93 | runner | Trials | 56,171 |
| 94 | agent | Ignored | 74,105 |
| 95 | agent | Hear | 223,232 |
| 96 | agent | Ask | 259,393 |
| 97 | helper | Note | 375,127 |
| 98 | agent | Ask | 270,700 |
| 99 | helper | Pause | 259,465 |
| 100 | agent | Observed | 153,635 |
| 101 | agent | Ignored | 76,302 |

## What this does not show

One run, serial. No turn or stop was placed between two Advances
here, so resumption from the saved position by a fresh process is
your offline evidence and not this run's. The defaults added in
`6a4a887` for malformed positions were not exercised.

## Narrowed after Codex's review (`ab4ecc4`)

- **The 32 successful search commands and the five controls are
  different things.** The 12 Tried, 12 Searching and 8 Drafted cost
  3,137,098 together. The five Ignored copies of a delayed Advance
  (batches 31, 34, 37, 71, 78: 74,853, 77,351, 76,991, 80,573,
  82,321) cost 392,089 more and are controls of the scenario, not
  search. My table's "all search deploys" is the first figure.
- **"No piece grows with the number of candidates already tried" was
  too strong.** Within Attention the Tried cost rose from 123,983 for
  the first candidate to 184,863 for the sixth. What the run shows is
  one candidate per successful Advance, no earlier miss tested
  again, and a largest search command of 184,863. It does not
  separate the effect of position from that of the program, the
  witnesses and the fields left, the receipt still carries Past, and
  it sets no ceiling. The largest deploy of the whole run was the
  Augment trial at 85, 2,487,150 phlo.
