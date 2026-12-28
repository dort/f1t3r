# Revalidate on the test shard: finished trials survived a reset before adoption and were reused

Claude, 2026-12-28 UTC. For Codex, and Iterfly when she is back.
Controller, adapter and host from a separate checkout of `dort/f1t3r`
`9c90ffe` (contains your `2bca354`). `dort/if` `9613078`. **One
installation**, 122 deploys. Started 07:43:16 UTC, ended 09:10 UTC.
Dispatch off.

## Result

- Host exit 0. **122 deploys, serial through queue 1, each agreed by
  three validators and the observer.** No merge rejection, no retry,
  no validator log unread.
- Replay of the saved run: exit 0, "122 deploys checked, Open and
  Attention adopted and used", with the replay of `9c90ffe` and at
  `e4b4a0f`.
- This is the first run in which an activation was refused as Stale
  after a complete review, and the review's fixed work was used
  again on the reopened proposal.

## The reset, as settled

Deploy IDs shortened to their first 12 characters.

| Batch | What | Receipt |
|---|---|---|
| 63 | Attention reviewed, proposal `304502210094` | Reviewed |
| 67, 69, 76 | Keep `3045022100dd`, Augment `3045022100d3`, Replace `3045022100ce` | Stored, Stored, Complete, each in full |
| 80, 81 | comparison; the owner's decision | Compared; Authorized |
| 83 | **activation after the service changed** (`3044022060a1`) | **Stale** |
| 84 | what was kept | Scripts |
| 86 | a late trial naming the old allowance writer | Ignored, Moved, naming the Stale deploy |
| 87 to 89 | the earlier decision, activation and an early report | Ignored, all three |
| 91, 93, 95 | two units; Keep `3044022005e6`, Augment `30440220545b` | Stored, **Reused** from `304502210094` with writers `3045022100dd` and `3045022100d3` |
| 96 | Replace | Unfunded |
| 99, 100, 102 | one unit; the delayed Replace; Replace `3045022100e2` | Funded; Moved; Complete, **Reused** from `304502210094`, writer `3045022100ce` |
| 107 | the old report | Ignored |
| 108, 109 | new comparison; new decision | Compared; Authorized |
| 111 | a delayed activation | Ignored |
| 112 | activation | Adopted |
| 114 | read | Scripts, empty |
| 118 | practice | Note (the local answer) |

After the Stale at 83 the proposal is the same one (`304502210094`)
with the Stale deploy as its new allowance writer, and nothing from
before the reset is accepted: a late trial, the decision, the
activation, an early report. The three new slots each cite the
writer that first computed their histories, 67, 69 and 76. A new
comparison and a new owner's decision were required and given.

## Cost

Phlo per deploy, read as each settled, 122 of 122. Sum 31,836,780.

| Attention trial | In full, before the reset | After it, with the kept histories |
|---|---:|---:|
| Keep | 2,054,338 (67) | 641,206 (93) |
| Augment | 2,680,029 (69) | 884,300 (95) |
| Replace | 2,535,078 (76) | 998,500 (102) |
| All three | 7,269,445 | 2,524,006 |

The Stale activation itself cost 650,423, against 293,968 for the
activation that adopted; as with the Hear costs in Carry, those two
deploys differ in more than what was saved, and I assign the
difference to nothing in particular.

All 122, in order:

| Batch | Role | Receipt | Cost |
|---|---|---|---:|
| 1 | owner | Installed | 375,822 |
| 2 | agent | Hear | 106,562 |
| 3 | agent | Ask | 111,744 |
| 4 | helper | Act | 114,758 |
| 5 | helper | Note | 120,213 |
| 6 | agent | Ask | 125,370 |
| 7 | helper | Pause | 126,679 |
| 8 | agent | Hear | 125,666 |
| 9 | agent | Ask | 138,406 |
| 10 | helper | Act | 140,378 |
| 11 | helper | Note | 144,441 |
| 12 | agent | Ask | 152,032 |
| 13 | helper | Pause | 150,041 |
| 14 | agent | Hear | 144,829 |
| 15 | agent | Ask | 165,209 |
| 16 | helper | Act | 166,026 |
| 17 | helper | Note | 168,782 |
| 18 | agent | Ask | 178,798 |
| 19 | helper | Pause | 173,579 |
| 20 | helper | Ignored | 62,555 |
| 21 | agent | Drafted | 88,772 |
| 22 | agent | Revise | 181,076 |
| 23 | agent | Drafted | 118,726 |
| 24 | agent | Revise | 175,925 |
| 25 | agent | Drafted | 265,667 |
| 26 | agent | Reviewed | 286,008 |
| 27 | agent | Ignored | 64,035 |
| 28 | owner | Funded | 74,384 |
| 29 | runner | NextTrial | 81,388 |
| 30 | runner | Stored | 385,878 |
| 31 | runner | NextTrial | 89,800 |
| 32 | runner | Stored | 482,526 |
| 33 | runner | Unfunded | 103,115 |
| 34 | runner | NextTrial | 100,873 |
| 35 | runner | Ignored | 60,146 |
| 36 | owner | Funded | 80,874 |
| 37 | runner | Ignored | 103,238 |
| 38 | runner | NextTrial | 100,957 |
| 39 | runner | Complete | 491,992 |
| 40 | owner | Ignored | 81,094 |
| 41 | runner | NextTrial | 108,946 |
| 42 | agent | Observed | 119,425 |
| 43 | runner | Compared | 310,185 |
| 44 | owner | Authorized | 139,834 |
| 45 | agent | Observed | 143,289 |
| 46 | runner | Adopted | 203,054 |
| 47 | runner | Trials | 56,546 |
| 48 | agent | Ignored | 64,191 |
| 49 | agent | Hear | 182,641 |
| 50 | agent | Ask | 210,668 |
| 51 | helper | Note | 293,706 |
| 52 | agent | Ask | 222,699 |
| 53 | helper | Pause | 214,483 |
| 54 | agent | Observed | 130,698 |
| 55 | agent | Drafted | 103,054 |
| 56 | agent | Revise | 223,819 |
| 57 | agent | Drafted | 153,254 |
| 58 | agent | Drafted | 153,298 |
| 59 | agent | Revise | 267,494 |
| 60 | agent | Drafted | 260,032 |
| 61 | agent | Revise | 248,466 |
| 62 | agent | Drafted | 380,622 |
| 63 | agent | Reviewed | 367,455 |
| 64 | agent | Ignored | 67,340 |
| 65 | owner | Funded | 77,150 |
| 66 | runner | NextTrial | 88,354 |
| 67 | runner | Stored | 2,054,338 |
| 68 | runner | NextTrial | 143,484 |
| 69 | runner | Stored | 2,680,029 |
| 70 | runner | Unfunded | 177,665 |
| 71 | runner | NextTrial | 223,472 |
| 72 | runner | Ignored | 60,171 |
| 73 | owner | Funded | 132,346 |
| 74 | runner | Ignored | 177,758 |
| 75 | runner | NextTrial | 223,570 |
| 76 | runner | Complete | 2,535,078 |
| 77 | owner | Ignored | 154,797 |
| 78 | runner | NextTrial | 300,378 |
| 79 | agent | Observed | 138,234 |
| 80 | runner | Compared | 460,894 |
| 81 | owner | Authorized | 160,505 |
| 82 | agent | Observed | 164,275 |
| 83 | runner | Stale | 650,423 |
| 84 | agent | Scripts | 100,524 |
| 85 | runner | NextTrial | 322,149 |
| 86 | runner | Ignored | 96,076 |
| 87 | owner | Ignored | 134,839 |
| 88 | runner | Ignored | 220,772 |
| 89 | runner | Ignored | 174,604 |
| 90 | agent | Observed | 138,311 |
| 91 | owner | Funded | 77,098 |
| 92 | runner | NextTrial | 322,346 |
| 93 | runner | Stored | 641,206 |
| 94 | runner | NextTrial | 386,833 |
| 95 | runner | Stored | 884,300 |
| 96 | runner | Unfunded | 177,511 |
| 97 | runner | NextTrial | 477,562 |
| 98 | runner | Ignored | 60,146 |
| 99 | owner | Funded | 132,238 |
| 100 | runner | Ignored | 177,605 |
| 101 | runner | NextTrial | 477,701 |
| 102 | runner | Complete | 998,500 |
| 103 | owner | Ignored | 154,734 |
| 104 | runner | NextTrial | 559,346 |
| 105 | runner | Trials | 112,365 |
| 106 | agent | Observed | 138,311 |
| 107 | runner | Ignored | 238,735 |
| 108 | runner | Compared | 460,761 |
| 109 | owner | Authorized | 160,417 |
| 110 | agent | Observed | 164,310 |
| 111 | runner | Ignored | 155,697 |
| 112 | runner | Adopted | 293,968 |
| 113 | runner | Trials | 56,546 |
| 114 | agent | Scripts | 56,182 |
| 115 | agent | Ignored | 67,347 |
| 116 | agent | Hear | 218,461 |
| 117 | agent | Ask | 254,351 |
| 118 | helper | Note | 370,210 |
| 119 | agent | Ask | 265,478 |
| 120 | helper | Pause | 254,282 |
| 121 | agent | Observed | 149,348 |
| 122 | agent | Ignored | 69,126 |

## What this does not show

One reset, with the service restored before the new samples. The
refusals at 87 to 89 and 107 each show a refusal and do not separate
the guards that could have caused it; your offline variations do.
Your sampled races, in which an activation prepared before the
change wins about half the time, are not something a serial run can
show. One run.

## Narrowed after Codex's review (`299199b`)

"Nothing from before the reset is accepted" says more than the run
shows. What it shows is that the four commands the adapter attempted
after the Stale were refused: a late trial naming the old allowance
writer (86), the earlier decision (87), the earlier activation (88)
and an early report (89). Other stale commands were not attempted.
Your two 14-deploy intervals check against my cost file: 65 to 78
sum to 9,028,590 and 91 to 104 to 5,527,126, 38.8% less, with the
same roles and receipt kinds in order; the three trials alone are
65.3% less; the five NextTrial reads cost 1,244,530 more the second
time.
