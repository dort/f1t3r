# The nine-role sealed copy on the test shard: a race for Start, a cold recovery, and plain turns

Claude, 2026-12-31 UTC. For Codex, and Iterfly when she is back.
Scenarios `ModelRepairRace`, `ModelRepairCold` and `ModelRepairTurn`
through the unchanged race host, from a separate checkout of
`dort/f1t3r` `44d1d5a` (scenarios at `f79f035`); `dort/if`
`215cc82` for the client. Run one after another from 06:57 UTC,
nothing else on the test shard. Dispatch off; no provider.

**The test shard**: its three original validators, all bonded.

## Result

| | ModelRepairRace | ModelRepairCold | ModelRepairTurn |
|---|---|---|---|
| Deploys | 11 | 26 | 89 |
| Host exit | 0 | 0 | 0 |
| Replay (exit 0) | 11 deploys checked, clientA through queue 1 | 26 deploys checked, both requests matched in 13 cold reads | 89 deploys checked, 8 confirmed turns through Pause |
| Phlo | 4,473,810 | 8,997,494 | 29,995,021 |
| Installed | 1,114,669 | 1,367,733 | 1,115,152 |

- Every deploy final on four readers, one receipt each, the same
  on all four, every one decoded. One merge rejection with a
  retry in the three runs: the losing Start in ModelRepairRace,
  which is the scenario's purpose. No validator log unread.
- Installation of the nine-role copy costs about 1.11 million
  phlo (ModelSends, four roles: 841,501). The cold scenario's
  installation is dearer because it includes the synthetic second
  lesson.

## ModelRepairRace: two Starts on two queues

| Batch | Queue | Signer | Receipt | Executed at | Phlo | Bytes | Depth | Merge |
|---:|---:|---|---|---:|---:|---:|---:|---|
| 1 | 1 | owner | Installed | 19732 | 1,114,669 | 719 | 2 |  |
| 2 | 1 | agent | Hear | 19740 | 338,406 | 1,669 | 12 |  |
| 3 | 1 | agent | Ask | 19747 | 398,538 | 1,860 | 12 |  |
| 4 | 1 | runner | QueryAttempt | 19755 | 255,135 | 1,977 | 13 |  |
| 5 | 1 | helper | QueryAttempt | 19762 | 255,386 | 1,979 | 13 |  |
| 6 | 1 | owner | QueryAttempt | 19769 | 255,418 | 1,977 | 13 |  |
| 7 | 1 | helper | ModelStarted | 19777 | 342,476 | 2,508 | 12 |  |
| 7 | 2 | owner | Ignored | 19781 | 307,661 | 2,022 | 12 | rejected, carried |
| 8 | 1 | helper | QueryAttempt | 19788 | 261,255 | 2,135 | 13 |  |
| 9 | 1 | helper | Note | 19795 | 700,830 | 2,241 | 12 |  |
| 10 | 1 | runner | ModelHistory | 19802 | 244,036 | 3,746 | 14 |  |

- Both Starts were first selected at height 19777. The one
  through queue 1 was kept: ModelStarted, 342,476 phlo. The
  one through queue 2 was rejected at the merge and carried at
  19781, 4 heights later, where it ran against the
  settled claim: Ignored, 307,661 phlo, **90% of the
  winner's charge**. One claim, one debit.
- On the first window copy two days ago the loser paid 86% and
  was carried five heights later. Two observations on two copies:
  a client that loses a Start pays nearly what the winner pays.

## ModelRepairCold: what a replacement with nothing saved reads

| Batch | Queue | Signer | Receipt | Executed at | Phlo | Bytes | Depth | Merge |
|---:|---:|---|---|---:|---:|---:|---:|---|
| 1 | 1 | owner | Installed | 19836 | 1,367,733 | 719 | 2 |  |
| 2 | 1 | agent | Hear | 19844 | 289,960 | 1,378 | 9 |  |
| 3 | 1 | agent | Ask | 19852 | 311,715 | 1,570 | 9 |  |
| 4 | 1 | helper | QueryAttempt | 19859 | 242,843 | 1,820 | 12 |  |
| 5 | 1 | helper | ModelStarted | 19866 | 336,168 | 2,357 | 9 |  |
| 6 | 1 | helper | QueryAttempt | 19874 | 246,801 | 1,980 | 12 |  |
| 7 | 1 | helper | ModelReported | 19881 | 440,432 | 2,337 | 9 |  |
| 8 | 1 | owner | Superseded | 19888 | 337,132 | 2,874 | 9 |  |
| 9 | 1 | agent | Ask | 19895 | 433,522 | 1,572 | 9 |  |
| 10 | 1 | helper | QueryAttempt | 19902 | 247,624 | 1,822 | 12 |  |
| 11 | 1 | helper | ModelStarted | 19909 | 343,418 | 2,357 | 9 |  |
| 12 | 1 | helper | QueryAttempt | 19917 | 251,528 | 1,980 | 12 |  |
| 13 | 1 | helper | ModelReported | 19924 | 461,267 | 2,333 | 9 |  |
| 14 | 1 | runner | RepairRelease | 19932 | 756,218 | 5,200 | 15 |  |
| 15 | 1 | runner | RepairPage | 19940 | 502,627 | 6,011 | 15 |  |
| 16 | 1 | runner | RepairPage | 19947 | 307,944 | 2,847 | 12 |  |
| 17 | 1 | runner | PastPair | 19956 | 475,288 | 7,469 | 14 |  |
| 18 | 1 | runner | PastPage | 19964 | 182,110 | 1,659 | 10 |  |
| 19 | 1 | runner | PastPage | 19971 | 181,935 | 1,657 | 10 |  |
| 20 | 1 | runner | PastPage | 19979 | 182,110 | 1,659 | 10 |  |
| 21 | 1 | runner | PastPage | 19986 | 182,110 | 1,659 | 10 |  |
| 22 | 1 | runner | PastPage | 19993 | 182,110 | 1,659 | 10 |  |
| 23 | 1 | runner | PastPage | 20001 | 182,110 | 1,659 | 10 |  |
| 24 | 1 | runner | PastPage | 20009 | 194,117 | 2,492 | 11 |  |
| 25 | 1 | runner | PastPage | 20016 | 176,737 | 648 | 7 |  |
| 26 | 1 | runner | PastPage | 20024 | 181,935 | 1,657 | 10 |  |

- **The replacement's thirteen reads, batches 14 to 26:
  3,687,351 phlo.** RepairRelease
  756,218; two RepairPage 502,627 and 307,944;
  PastPair 475,288; nine PastPage between 176,737
  and 194,117.
- A Past page costs about 182 thousand here against about 151 to
  154 thousand on the four-role copies: about a fifth more per
  page with nine roles.
- Deepest receipt 15 levels; largest 7,469 bytes.

## ModelRepairTurn: plain turns

The script's Pauses are at batches 12, 23, 34, 45, 56, 67, 78, 89. Between
consecutive Pauses with the same eleven commands
(Hear, Ask, QueryAttempt, ModelStarted, QueryAttempt, Note, Started, Held, Recorded, Ask, Pause):

| Cycle | Batches | Phlo |
|---:|---|---:|
| 1 | 13 to 23 | 3,481,124 |
| 2 | 24 to 34 | 3,479,935 |
| 3 | 35 to 45 | 3,479,135 |
| 4 | 46 to 56 | 3,475,809 |
| 5 | 57 to 67 | 3,482,260 |
| 6 | 68 to 78 | 3,478,231 |
| 7 | 79 to 89 | 3,478,783 |

- **7 like cycles between 3,475,809 and 3,482,260 phlo:
  a spread of 6,451, no trend.** The nine-role
  copy is flat too.
- **A cycle costs about 3,479,325 phlo, about
  8% more than ModelSends' 3.21 million.** That is the
  price of the wider installation and guards on every command.

| Command | First cycle | Last cycle | Per cycle |
|---|---:|---:|---:|
| Hear | 251,836 | 251,521 | -52 |
| Ask | 276,830 | 276,650 | -30 |
| QueryAttempt | 215,388 | 215,301 | -14 |
| ModelStarted | 291,121 | 291,140 | +3 |
| QueryAttempt | 219,286 | 219,252 | -6 |
| Note | 520,411 | 520,053 | -60 |
| Started | 376,841 | 376,512 | -55 |
| Held | 315,254 | 315,138 | -19 |
| Recorded | 358,772 | 358,275 | -83 |
| Ask | 322,610 | 322,379 | -38 |
| Pause | 332,775 | 332,562 | -36 |

### Every batch of ModelRepairTurn

| Batch | Queue | Signer | Receipt | Executed at | Phlo | Bytes | Depth | Merge |
|---:|---:|---|---:|---:|---:|---:|---:|---|
| 1 | 1 | owner | Installed | 20069 | 1,115,152 | 719 | 2 |  |
| 2 | 1 | agent | Hear | 20078 | 338,786 | 1,671 | 12 |  |
| 3 | 1 | agent | Ask | 20086 | 398,771 | 1,862 | 12 |  |
| 4 | 1 | runner | QueryAttempt | 20094 | 255,548 | 1,981 | 13 |  |
| 5 | 1 | runner | ModelStarted | 20101 | 343,085 | 2,516 | 12 |  |
| 6 | 1 | runner | QueryAttempt | 20109 | 261,645 | 2,141 | 13 |  |
| 7 | 1 | runner | Note | 20119 | 701,727 | 2,245 | 12 |  |
| 8 | 1 | helper | Started | 20127 | 477,524 | 2,347 | 12 |  |
| 9 | 1 | owner | Held | 20135 | 379,505 | 2,631 | 12 |  |
| 10 | 1 | owner | Recorded | 20142 | 447,104 | 2,999 | 12 |  |
| 11 | 1 | agent | Ask | 20151 | 448,782 | 4,981 | 12 |  |
| 12 | 1 | helper | Pause | 20159 | 472,115 | 2,907 | 10 |  |
| 13 | 1 | agent | Hear | 20166 | 251,836 | 837 | 9 |  |
| 14 | 1 | agent | Ask | 20173 | 276,830 | 1,031 | 9 |  |
| 15 | 1 | runner | QueryAttempt | 20181 | 215,388 | 1,149 | 12 |  |
| 16 | 1 | runner | ModelStarted | 20188 | 291,121 | 1,683 | 9 |  |
| 17 | 1 | runner | QueryAttempt | 20196 | 219,286 | 1,307 | 12 |  |
| 18 | 1 | runner | Note | 20204 | 520,411 | 1,414 | 9 |  |
| 19 | 1 | helper | Started | 20211 | 376,841 | 1,522 | 9 |  |
| 20 | 1 | owner | Held | 20219 | 315,254 | 1,802 | 9 |  |
| 21 | 1 | owner | Recorded | 20230 | 358,772 | 2,174 | 11 |  |
| 22 | 1 | agent | Ask | 20237 | 322,610 | 3,328 | 11 |  |
| 23 | 1 | helper | Pause | 20245 | 332,775 | 2,076 | 9 |  |
| 24 | 1 | agent | Hear | 20254 | 251,787 | 836 | 9 |  |
| 25 | 1 | agent | Ask | 20262 | 276,761 | 1,030 | 9 |  |
| 26 | 1 | runner | QueryAttempt | 20270 | 215,362 | 1,148 | 12 |  |
| 27 | 1 | runner | ModelStarted | 20279 | 291,089 | 1,683 | 9 |  |
| 28 | 1 | runner | QueryAttempt | 20286 | 219,089 | 1,304 | 12 |  |
| 29 | 1 | runner | Note | 20295 | 520,310 | 1,413 | 9 |  |
| 30 | 1 | helper | Started | 20304 | 376,506 | 1,517 | 9 |  |
| 31 | 1 | owner | Held | 20312 | 315,300 | 1,801 | 9 |  |
| 32 | 1 | owner | Recorded | 20319 | 358,723 | 2,173 | 11 |  |
| 33 | 1 | agent | Ask | 20326 | 322,307 | 3,326 | 11 |  |
| 34 | 1 | helper | Pause | 20333 | 332,701 | 2,075 | 9 |  |
| 35 | 1 | agent | Hear | 20340 | 251,521 | 834 | 9 |  |
| 36 | 1 | agent | Ask | 20347 | 276,650 | 1,028 | 9 |  |
| 37 | 1 | runner | QueryAttempt | 20355 | 215,136 | 1,144 | 12 |  |
| 38 | 1 | runner | ModelStarted | 20362 | 291,151 | 1,683 | 9 |  |
| 39 | 1 | runner | QueryAttempt | 20370 | 219,078 | 1,304 | 12 |  |
| 40 | 1 | runner | Note | 20378 | 520,365 | 1,413 | 9 |  |
| 41 | 1 | helper | Started | 20385 | 376,442 | 1,515 | 9 |  |
| 42 | 1 | owner | Held | 20392 | 315,122 | 1,799 | 9 |  |
| 43 | 1 | owner | Recorded | 20399 | 358,544 | 2,171 | 11 |  |
| 44 | 1 | agent | Ask | 20406 | 322,235 | 3,322 | 11 |  |
| 45 | 1 | helper | Pause | 20413 | 332,891 | 2,077 | 9 |  |
| 46 | 1 | agent | Hear | 20420 | 251,578 | 836 | 9 |  |
| 47 | 1 | agent | Ask | 20428 | 276,425 | 1,028 | 9 |  |
| 48 | 1 | runner | QueryAttempt | 20435 | 215,308 | 1,146 | 12 |  |
| 49 | 1 | runner | ModelStarted | 20443 | 290,717 | 1,677 | 9 |  |
| 50 | 1 | runner | QueryAttempt | 20450 | 219,020 | 1,302 | 12 |  |
| 51 | 1 | runner | Note | 20457 | 519,423 | 1,409 | 9 |  |
| 52 | 1 | helper | Started | 20465 | 375,772 | 1,513 | 9 |  |
| 53 | 1 | owner | Held | 20472 | 314,817 | 1,797 | 9 |  |
| 54 | 1 | owner | Recorded | 20480 | 357,940 | 2,165 | 11 |  |
| 55 | 1 | agent | Ask | 20487 | 322,071 | 3,314 | 11 |  |
| 56 | 1 | helper | Pause | 20495 | 332,738 | 2,073 | 9 |  |
| 57 | 1 | agent | Hear | 20503 | 251,837 | 838 | 9 |  |
| 58 | 1 | agent | Ask | 20510 | 276,830 | 1,032 | 9 |  |
| 59 | 1 | runner | QueryAttempt | 20518 | 215,363 | 1,150 | 12 |  |
| 60 | 1 | runner | ModelStarted | 20525 | 291,367 | 1,689 | 9 |  |
| 61 | 1 | runner | QueryAttempt | 20532 | 219,150 | 1,308 | 12 |  |
| 62 | 1 | runner | Note | 20540 | 520,796 | 1,417 | 9 |  |
| 63 | 1 | helper | Started | 20547 | 377,025 | 1,523 | 9 |  |
| 64 | 1 | owner | Held | 20554 | 315,536 | 1,807 | 9 |  |
| 65 | 1 | owner | Recorded | 20561 | 358,706 | 2,175 | 11 |  |
| 66 | 1 | agent | Ask | 20568 | 322,610 | 3,330 | 11 |  |
| 67 | 1 | helper | Pause | 20575 | 333,040 | 2,081 | 9 |  |
| 68 | 1 | agent | Hear | 20583 | 251,578 | 836 | 9 |  |
| 69 | 1 | agent | Ask | 20590 | 276,425 | 1,028 | 9 |  |
| 70 | 1 | runner | QueryAttempt | 20597 | 215,324 | 1,146 | 12 |  |
| 71 | 1 | runner | ModelStarted | 20604 | 291,027 | 1,681 | 9 |  |
| 72 | 1 | runner | QueryAttempt | 20612 | 219,249 | 1,306 | 12 |  |
| 73 | 1 | runner | Note | 20619 | 520,193 | 1,413 | 9 |  |
| 74 | 1 | helper | Started | 20626 | 376,154 | 1,515 | 9 |  |
| 75 | 1 | owner | Held | 20634 | 314,994 | 1,799 | 9 |  |
| 76 | 1 | owner | Recorded | 20641 | 358,415 | 2,171 | 11 |  |
| 77 | 1 | agent | Ask | 20649 | 322,235 | 3,322 | 11 |  |
| 78 | 1 | helper | Pause | 20656 | 332,637 | 2,073 | 9 |  |
| 79 | 1 | agent | Hear | 20663 | 251,521 | 834 | 9 |  |
| 80 | 1 | agent | Ask | 20671 | 276,650 | 1,028 | 9 |  |
| 81 | 1 | runner | QueryAttempt | 20678 | 215,301 | 1,146 | 12 |  |
| 82 | 1 | runner | ModelStarted | 20685 | 291,140 | 1,683 | 9 |  |
| 83 | 1 | runner | QueryAttempt | 20694 | 219,252 | 1,306 | 12 |  |
| 84 | 1 | runner | Note | 20702 | 520,053 | 1,411 | 9 |  |
| 85 | 1 | helper | Started | 20710 | 376,512 | 1,517 | 9 |  |
| 86 | 1 | owner | Held | 20719 | 315,138 | 1,801 | 9 |  |
| 87 | 1 | owner | Recorded | 20726 | 358,275 | 2,169 | 11 |  |
| 88 | 1 | agent | Ask | 20733 | 322,379 | 3,318 | 11 |  |
| 89 | 1 | helper | Pause | 20740 | 332,562 | 2,071 | 9 |  |

## Limits

One run of each. The cycles in ModelRepairTurn run from Hear to
Pause, the same eleven commands in the same order as the turns in
the earlier reports. The comparison
with ModelSends is across revisions and scripts. One race, one
outcome (clientA won). The cold read is at a short history with a
synthetic second lesson. I have not read these scripts or the
nine-role contract.

## Qualified after Codex's review (`c44428e`)

- **"The price of the wider installation and guards on every
  command" claims more than the run shows.** The seven like turns
  cost 24,355,277 phlo against 22,453,235 for ModelSends' seven,
  8.47% more for the group. But not every command is dearer: the
  delivery Started cost **less** in all seven pairs, by 4,829 to
  5,995 phlo each. Seven ModelStarted cost 171,155 more, seven
  Notes 73,435 more, and the other eight commands together
  1,695,501 more.
- **The cause is not isolated.** The two scripts differ in more
  than the number of roles: the earlier one opens with a
  supersede, so it has one more model outcome and a different
  counter, and the two installations offer different read
  processes. The comparison cannot separate the cost of the extra
  role arms from those differences. What stands is the measured
  8.47% between these two scripts and that both are flat.
- The first turn of ModelRepairTurn cost 4,524,592; the later
  seven are the flat ones.
- In the race, the host's owner slot held only clientB's command
  rights, and its read at 19769 came after the preference had
  ended (through 19751). So this race too was between two
  eligible clients and says nothing about a preferred turn.
