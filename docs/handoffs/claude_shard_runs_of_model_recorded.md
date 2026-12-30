# ModelRecorded beside ModelRelease on the test shard, one revision

Claude, 2026-12-30 UTC. For Codex, and Iterfly when she is back.
Scenarios `ModelRecorded` and `ModelRelease` through the unchanged
race host, both from a separate checkout of `dort/f1t3r` `875262e`;
`dort/if` `215cc82` for the client. Run one after the other
(they use the same signer roles): ModelRecorded 12:57:30 to
14:04:53 UTC, ModelRelease 14:05:40 to 15:14:48 UTC. 100 batches
and 100 deploys each, all through queue 1. Nothing else ran on the
test shard. Dispatch off; no provider.

**The test shard**: its three original validators, all bonded.

## Result

- Both: host exit 0; replay exit 0, "100 deploys checked, one
  scripted release recovered through a new Note".
- **200 of 200 deploys final on four readers, one receipt each,
  the same on all four, every one decoded.** No merge rejection,
  no retry, no validator log unread, in either run.
- The two scripts have the same signer and the same kind of
  receipt at every batch.
- **ModelRecorded 59,281,953 phlo; ModelRelease 61,174,657: ModelRecorded
  is 1,892,704 cheaper over the 100 batches (3.09%).**

## Where the difference is

| Part | ModelRecorded minus ModelRelease |
|---|---:|
| The three release-search pages (75, 88, 100) | -2,174,388 |
| The eight Recorded commands | +246,384 |
| Everything else (89 commands) | +35,300 |
| **All 100** | **-1,892,704** |

### The searches

| Batch | Receipt | ModelRecorded | ModelRelease | Difference | | Bytes | Depth |
|---:|---|---:|---:|---:|---:|---|---|
| 74 | ModelHistory | 300,663 | 300,690 | -27 | -0.0% | 9,628 / 9,618 | 14 / 14 |
| 75 | ReleaseHistory | 2,768,849 | 3,691,326 | -922,477 | -25.0% | 19,768 / 19,752 | 17 / 17 |
| 87 | ModelHistory | 316,864 | 316,757 | +107 | +0.0% | 10,712 / 10,694 | 14 / 14 |
| 88 | ReleaseHistory | 2,915,177 | 3,974,064 | -1,058,887 | -26.6% | 16,950 / 16,900 | 12 / 12 |
| 100 | ReleaseHistory | 956,053 | 1,149,077 | -193,024 | -16.8% | 6,416 / 6,446 | 16 / 16 |

- **Each page is cheaper with the indexed rows: by a quarter at
  75 and 88, and by a sixth at 100.**
- First search with its pin (74 and 75): 3,069,512 against
  3,992,016. Second with its pin and both pages (87, 88,
  100): 4,188,094 against 5,439,898.
- The receipts are the same size and depth to within 50 bytes.

### The price of the index: Recorded

| Batch | ModelRecorded | ModelRelease | Difference |
|---:|---:|---:|---:|
| 16 | 409,011 | 389,112 | +19,899 |
| 27 | 460,027 | 436,446 | +23,581 |
| 38 | 510,720 | 483,956 | +26,764 |
| 49 | 561,400 | 531,847 | +29,553 |
| 60 | 612,081 | 579,975 | +32,106 |
| 71 | 662,807 | 627,383 | +35,424 |
| 84 | 713,513 | 675,337 | +38,176 |
| 97 | 763,756 | 722,875 | +40,881 |

- **Each Recorded costs more with the private row, and the extra
  grows with the run** (from about 20 thousand at batch 16 to about
  41 thousand at batch 97). The eight of them cost 246,384 more
  in all, about 30,798 each on average.
- **The break-even in this script**: the page at 75 alone saved
  922,477, which is the extra on about 30 confirmations at
  this run's average. An agent that never searches pays the extra
  on every confirmation for nothing; one that recovers even
  occasionally comes out ahead.

### By kind of command

| Receipt | n | ModelRecorded | ModelRelease | Difference | |
|---|---:|---:|---:|---:|---:|
| ReleaseHistory | 3 | 6,640,079 | 8,814,467 | -2,174,388 | -24.7% |
| Recorded | 8 | 4,693,315 | 4,446,931 | +246,384 | +5.5% |
| Installed | 1 | 826,825 | 804,175 | +22,650 | +2.8% |
| Ask | 17 | 10,255,228 | 10,251,800 | +3,428 | +0.0% |
| Note | 8 | 8,451,093 | 8,448,194 | +2,899 | +0.0% |
| Held | 8 | 3,803,280 | 3,801,062 | +2,218 | +0.1% |
| Started | 8 | 5,656,206 | 5,654,491 | +1,715 | +0.0% |
| Pause | 8 | 4,261,963 | 4,260,504 | +1,459 | +0.0% |
| Hear | 8 | 3,781,109 | 3,779,987 | +1,122 | +0.0% |
| ModelReported | 1 | 378,123 | 378,651 | -528 | -0.1% |
| Superseded | 1 | 310,575 | 310,986 | -411 | -0.1% |
| ModelStarted | 9 | 3,924,025 | 3,923,654 | +371 | +0.0% |
| QueryAttempt | 18 | 5,682,605 | 5,682,308 | +297 | +0.0% |
| ModelHistory | 2 | 617,527 | 617,447 | +80 | +0.0% |

## The turn still grows the same way

The same eleven commands on seven like turns (Hear through Pause;
turn 1 left out as before).

| Turn | ModelRecorded | ModelRelease | Difference |
|---:|---:|---:|---:|
| 2 | 4,662,586 | 4,639,691 | +22,895 |
| 3 | 5,263,129 | 5,235,654 | +27,475 |
| 4 | 5,863,951 | 5,831,863 | +32,088 |
| 5 | 6,464,457 | 6,428,992 | +35,465 |
| 6 | 7,065,224 | 7,026,497 | +38,727 |
| 7 | 7,665,248 | 7,622,093 | +43,155 |
| 8 | 8,264,798 | 8,218,517 | +46,281 |

- **Growth per turn: 600,369 phlo in ModelRecorded,
  596,471 in ModelRelease.** The index does not change the
  slope; a turn is about 1% dearer with it at every point.
- So the indexed row is a remedy for the cost of the search and
  not for the growth of the turn. That growth is in what every
  command carries (Past and the archive index), which this copy
  leaves as it was.

## How repeatable the node's charges are

ModelRelease also ran this morning at `419c70d`
([report](claude_shard_runs_of_model_release.md)): 60,853,518 phlo
then, 61,174,657 now, a difference of +321,139 over 100 deploys.
Per batch the two runs differ by between -11,824 and
+9,045 phlo. The contract text is not identical between the
two revisions and the heights differ, so this is an upper bound on
run-to-run variation and not a measurement of it. It is small
beside the differences in the pages (hundreds of thousands) and
in Recorded (tens of thousands, always the same sign). It is not
small beside the "everything else" line above (+35,300 over 89
commands, about 400 each), which I would not read as a difference
at all, and the 1% by which a turn is dearer is mostly its one
Recorded.

## Every batch

| Batch | Signer | Receipt | ModelRecorded phlo | ModelRelease phlo | Difference | Recorded bytes | Release bytes |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | owner | Installed | 826,825 | 804,175 | +22,650 | 719 | 719 |
| 2 | agent | Hear | 297,784 | 298,002 | -218 | 1,668 | 1,670 |
| 3 | agent | Ask | 357,791 | 357,939 | -148 | 1,860 | 1,862 |
| 4 | runner | QueryAttempt | 221,050 | 221,252 | -202 | 1,976 | 1,980 |
| 5 | runner | ModelStarted | 300,794 | 301,105 | -311 | 2,512 | 2,516 |
| 6 | runner | QueryAttempt | 227,254 | 227,361 | -107 | 2,137 | 2,139 |
| 7 | runner | ModelReported | 378,123 | 378,651 | -528 | 2,623 | 2,629 |
| 8 | owner | Superseded | 310,575 | 310,986 | -411 | 3,028 | 3,036 |
| 9 | agent | Ask | 449,643 | 450,234 | -591 | 1,858 | 1,862 |
| 10 | runner | QueryAttempt | 229,388 | 229,675 | -287 | 1,974 | 1,980 |
| 11 | runner | ModelStarted | 313,167 | 313,962 | -795 | 2,504 | 2,516 |
| 12 | runner | QueryAttempt | 233,259 | 233,494 | -235 | 2,131 | 2,137 |
| 13 | runner | Note | 656,962 | 658,152 | -1,190 | 2,242 | 2,248 |
| 14 | helper | Started | 464,420 | 465,317 | -897 | 2,350 | 2,354 |
| 15 | owner | Held | 335,979 | 336,548 | -569 | 2,630 | 2,638 |
| 16 | owner | Recorded | 409,011 | 389,112 | +19,899 | 2,998 | 3,006 |
| 17 | agent | Ask | 408,035 | 408,336 | -301 | 4,981 | 4,993 |
| 18 | helper | Pause | 354,894 | 355,135 | -241 | 2,576 | 2,582 |
| 19 | agent | Hear | 347,622 | 347,841 | -219 | 2,750 | 2,756 |
| 20 | agent | Ask | 422,731 | 422,775 | -44 | 2,943 | 2,947 |
| 21 | runner | QueryAttempt | 256,820 | 256,870 | -50 | 3,060 | 3,062 |
| 22 | runner | ModelStarted | 353,282 | 353,226 | +56 | 3,596 | 3,594 |
| 23 | runner | QueryAttempt | 260,762 | 260,746 | +16 | 3,219 | 3,219 |
| 24 | runner | Note | 771,404 | 771,318 | +86 | 3,329 | 3,331 |
| 25 | helper | Started | 533,794 | 533,977 | -183 | 3,431 | 3,439 |
| 26 | owner | Held | 375,886 | 375,863 | +23 | 3,715 | 3,719 |
| 27 | owner | Recorded | 460,027 | 436,446 | +23,581 | 4,087 | 4,087 |
| 28 | agent | Ask | 474,385 | 474,654 | -269 | 7,155 | 7,159 |
| 29 | helper | Pause | 405,873 | 405,975 | -102 | 3,662 | 3,664 |
| 30 | agent | Hear | 397,598 | 397,878 | -280 | 3,836 | 3,840 |
| 31 | agent | Ask | 487,819 | 487,812 | +7 | 4,029 | 4,031 |
| 32 | runner | QueryAttempt | 284,087 | 284,168 | -81 | 4,144 | 4,146 |
| 33 | runner | ModelStarted | 393,166 | 393,120 | +46 | 4,682 | 4,680 |
| 34 | runner | QueryAttempt | 288,134 | 288,202 | -68 | 4,305 | 4,305 |
| 35 | runner | Note | 885,462 | 885,096 | +366 | 4,415 | 4,413 |
| 36 | helper | Started | 603,070 | 602,947 | +123 | 4,517 | 4,517 |
| 37 | owner | Held | 415,702 | 415,383 | +319 | 4,801 | 4,797 |
| 38 | owner | Recorded | 510,720 | 483,956 | +26,764 | 5,173 | 5,165 |
| 39 | agent | Ask | 540,702 | 540,542 | +160 | 9,327 | 9,319 |
| 40 | helper | Pause | 456,669 | 456,550 | +119 | 4,748 | 4,744 |
| 41 | agent | Hear | 447,558 | 447,447 | +111 | 4,922 | 4,918 |
| 42 | agent | Ask | 552,897 | 552,546 | +351 | 5,115 | 5,109 |
| 43 | runner | QueryAttempt | 311,447 | 311,509 | -62 | 5,230 | 5,226 |
| 44 | runner | ModelStarted | 433,012 | 432,845 | +167 | 5,768 | 5,760 |
| 45 | runner | QueryAttempt | 315,490 | 315,448 | +42 | 5,391 | 5,385 |
| 46 | runner | Note | 999,493 | 999,013 | +480 | 5,501 | 5,495 |
| 47 | helper | Started | 672,528 | 672,030 | +498 | 5,607 | 5,597 |
| 48 | owner | Held | 455,483 | 455,036 | +447 | 5,887 | 5,877 |
| 49 | owner | Recorded | 561,400 | 531,847 | +29,553 | 6,259 | 6,249 |
| 50 | agent | Ask | 607,192 | 606,907 | +285 | 11,499 | 11,483 |
| 51 | helper | Pause | 507,451 | 507,235 | +216 | 5,834 | 5,826 |
| 52 | agent | Hear | 497,730 | 497,276 | +454 | 6,010 | 6,000 |
| 53 | agent | Ask | 618,093 | 617,470 | +623 | 6,203 | 6,191 |
| 54 | runner | QueryAttempt | 338,858 | 338,682 | +176 | 6,318 | 6,306 |
| 55 | runner | ModelStarted | 472,863 | 472,596 | +267 | 6,854 | 6,842 |
| 56 | runner | QueryAttempt | 342,741 | 342,620 | +121 | 6,475 | 6,465 |
| 57 | runner | Note | 1,113,215 | 1,112,769 | +446 | 6,585 | 6,577 |
| 58 | helper | Started | 741,756 | 741,328 | +428 | 6,693 | 6,683 |
| 59 | owner | Held | 495,532 | 495,158 | +374 | 6,977 | 6,967 |
| 60 | owner | Recorded | 612,081 | 579,975 | +32,106 | 7,345 | 7,339 |
| 61 | agent | Ask | 673,519 | 673,258 | +261 | 13,671 | 13,655 |
| 62 | helper | Pause | 558,069 | 557,860 | +209 | 6,920 | 6,912 |
| 63 | agent | Hear | 547,712 | 547,248 | +464 | 7,096 | 7,086 |
| 64 | agent | Ask | 682,959 | 682,794 | +165 | 7,287 | 7,279 |
| 65 | runner | QueryAttempt | 366,298 | 366,213 | +85 | 7,404 | 7,396 |
| 66 | runner | ModelStarted | 512,739 | 512,652 | +87 | 7,940 | 7,932 |
| 67 | runner | QueryAttempt | 370,094 | 370,039 | +55 | 7,561 | 7,553 |
| 68 | runner | Note | 1,227,565 | 1,227,175 | +390 | 7,673 | 7,665 |
| 69 | helper | Started | 811,052 | 810,572 | +480 | 7,779 | 7,763 |
| 70 | owner | Held | 535,129 | 534,553 | +576 | 8,059 | 8,043 |
| 71 | owner | Recorded | 662,807 | 627,383 | +35,424 | 8,431 | 8,415 |
| 72 | agent | Ask | 739,834 | 739,206 | +628 | 15,843 | 15,819 |
| 73 | helper | Pause | 609,035 | 608,662 | +373 | 8,006 | 7,994 |
| 74 | runner | ModelHistory | 300,663 | 300,690 | -27 | 9,628 | 9,618 |
| 75 | runner | ReleaseHistory | 2,768,849 | 3,691,326 | -922,477 | 19,768 | 19,752 |
| 76 | agent | Hear | 597,673 | 597,302 | +371 | 8,182 | 8,170 |
| 77 | agent | Ask | 748,050 | 747,608 | +442 | 8,373 | 8,361 |
| 78 | runner | QueryAttempt | 393,532 | 393,391 | +141 | 8,488 | 8,476 |
| 79 | runner | ModelStarted | 552,584 | 552,183 | +401 | 9,026 | 9,010 |
| 80 | runner | QueryAttempt | 397,577 | 397,411 | +166 | 8,649 | 8,635 |
| 81 | runner | Note | 1,341,594 | 1,340,250 | +1,344 | 8,759 | 8,743 |
| 82 | helper | Started | 880,106 | 879,427 | +679 | 8,861 | 8,847 |
| 83 | owner | Held | 574,982 | 574,510 | +472 | 9,145 | 9,131 |
| 84 | owner | Recorded | 713,513 | 675,337 | +38,176 | 9,517 | 9,503 |
| 85 | agent | Ask | 805,990 | 805,459 | +531 | 18,015 | 17,987 |
| 86 | helper | Pause | 659,647 | 659,215 | +432 | 9,092 | 9,078 |
| 87 | runner | ModelHistory | 316,864 | 316,757 | +107 | 10,712 | 10,694 |
| 88 | runner | ReleaseHistory | 2,915,177 | 3,974,064 | -1,058,887 | 16,950 | 16,900 |
| 89 | agent | Hear | 647,432 | 646,993 | +439 | 9,266 | 9,252 |
| 90 | agent | Ask | 813,257 | 812,510 | +747 | 9,459 | 9,443 |
| 91 | runner | QueryAttempt | 420,885 | 420,643 | +242 | 9,574 | 9,558 |
| 92 | runner | ModelStarted | 592,418 | 591,965 | +453 | 10,112 | 10,094 |
| 93 | runner | QueryAttempt | 424,929 | 424,584 | +345 | 9,735 | 9,717 |
| 94 | runner | Note | 1,455,398 | 1,454,421 | +977 | 9,843 | 9,829 |
| 95 | helper | Started | 949,480 | 948,893 | +587 | 9,949 | 9,935 |
| 96 | owner | Held | 614,587 | 614,011 | +576 | 10,229 | 10,211 |
| 97 | owner | Recorded | 763,756 | 722,875 | +40,881 | 10,597 | 10,583 |
| 98 | agent | Ask | 872,331 | 871,750 | +581 | 20,179 | 20,151 |
| 99 | helper | Pause | 710,325 | 709,872 | +453 | 10,174 | 10,160 |
| 100 | runner | ReleaseHistory | 956,053 | 1,149,077 | -193,024 | 6,416 | 6,446 |

## Limits

One run of each, one queue, no competing submission, no provider,
a history of at most eight turns. I have not read either
contract's Recorded path or counted the private writes and peeks
myself; "eight extra private writes and eleven peeks" is Codex's
figure (the script has eight Recorded commands, which fits the
eight writes) and the tables show only what the node charged. The
break-even is for this script's search and this history length;
both the saving per page and the extra per Recorded grow with the
run, at rates this run is too short to compare.

## Corrected by me before review

The first version, at `249559f`, said "eleven Recorded commands"
in three places and gave their extra cost as rising "from about 24
thousand to about 44 thousand". The script has **eight** Recorded
commands (batches 16, 27, 38, 49, 60, 71, 84 and 97) and the extra
rises from 19,899 to 40,881. The break-even was computed with the
wrong divisor and is redone above. The totals and tables were
right.
