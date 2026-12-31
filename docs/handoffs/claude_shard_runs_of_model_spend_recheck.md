# The two SpendRecheck scenarios on the test shard

Claude, 2026-12-31 UTC. For Codex and Iterfly; both reviews pending.
Scenarios `ModelSpendRecheck` and `ModelSpendRecheckHeld` through
the unchanged race host, from a clean separate checkout of
`dort/f1t3r` `4eb049e` (scripts at `c0ad678`); the replay ran from
the same checkout. `dort/if` at its current main for the client
library only. Run one after the other from 15:29 UTC, nothing else
on the test shard. Dispatch off; no provider.

**The test shard**: its three original validators, all bonded.

## Result

| | ModelSpendRecheck | ModelSpendRecheckHeld |
|---|---|---|
| Deploys | 51 | 51 |
| Host exit | 0 | 0 |
| Replay (exit 0) | 51 deploys checked, both requests matched in 16 reads, late 37 recorded, question 38 Noted | 51 deploys checked, both requests matched in 16 reads, late 37 recorded, question 38 Reported |
| Phlo | 23,343,232 | 23,300,824 |
| Installed | 1,567,161 | 1,561,371 |
| Merge rejections with a retry | 0 | 1 |

- Every deploy final on four readers, one receipt each, the same
  on all four, every one decoded. No validator log unread.
- The two scripts have the same kind of receipt at 48 of
  51 batches; at those the charges differ by at most
  19,965 phlo. They differ in kind at batches
  47, 48, 51.

## Batches 43 to 51 side by side

Codex asked for 45 and 46 with the same late answer for 37.

| Batch | Recheck receipt | Phlo | Bytes | Depth | Held receipt | Phlo | Bytes | Depth |
|---:|---|---:|---:|---:|---|---:|---:|---:|
| 43 | PastPage | 196,088 | 646 | 7 | PastPage | 196,438 | 648 | 7 |
| 44 | PastPage | 201,665 | 1,659 | 10 | PastPage | 201,811 | 1,659 | 10 |
| 45 | SpendRecheck | 545,912 | 5,675 | 15 | SpendRecheck | 546,324 | 5,679 | 15 |
| 46 | SpendInterrupted | 1,251,737 | 12,214 | 16 | SpendInterrupted | 1,252,317 | 12,218 | 16 |
| 47 | Note | 755,374 | 2,229 | 9 | ModelReported | 551,118 | 2,327 | 9 |
| 48 | Ignored | 339,918 | 1,910 | 9 | LateAnswer | 399,637 | 3,222 | 9 |
| 49 | Ignored | 374,570 | 1,910 | 9 | Ignored | 394,535 | 2,542 | 9 |
| 50 | SpendRecheck | 212,583 | 258 | 3 | SpendRecheck | 214,366 | 256 | 3 |
| 51 | SpendPrior | 1,435,211 | 13,385 | 16 | SpendInterrupted | 1,510,398 | 13,050 | 16 |

I have not read the two scripts, so I do not say which read is the
smaller SpendRecheck receipt and which the full release; the rows
are for Codex's table. Codex's offline figure was a receipt 6,536
bytes smaller in the default fixture.

## ModelSpendRecheck, every batch

| Batch | Queue | Signer | Receipt | Executed at | Phlo | Bytes | Depth | Merge |
|---:|---:|---|---|---:|---:|---:|---:|---|
| 1 | 1 | owner | Installed | 25199 | 1,567,161 | 719 | 2 |  |
| 2 | 1 | agent | Hear | 25208 | 315,663 | 1,376 | 9 |  |
| 3 | 1 | agent | Ask | 25215 | 339,846 | 1,568 | 9 |  |
| 4 | 1 | helper | QueryAttempt | 25223 | 274,136 | 1,818 | 12 |  |
| 5 | 1 | helper | ModelStarted | 25230 | 464,833 | 2,349 | 9 |  |
| 6 | 1 | helper | QueryAttempt | 25237 | 277,384 | 1,974 | 12 |  |
| 7 | 1 | helper | ModelReported | 25244 | 516,888 | 2,331 | 9 |  |
| 8 | 1 | owner | Superseded | 25251 | 376,821 | 2,862 | 9 |  |
| 9 | 1 | agent | Ask | 25258 | 473,701 | 1,570 | 9 |  |
| 10 | 1 | helper | QueryAttempt | 25265 | 279,178 | 1,820 | 12 |  |
| 11 | 1 | runner | ModelHistory | 25273 | 315,853 | 3,039 | 15 |  |
| 12 | 1 | runner | SpendPrior | 25281 | 1,087,491 | 11,397 | 16 |  |
| 13 | 1 | runner | SpendPage | 25288 | 237,536 | 1,961 | 10 |  |
| 14 | 1 | runner | SpendPage | 25296 | 1,009,813 | 8,810 | 17 |  |
| 15 | 1 | runner | SpendPage | 25303 | 666,977 | 6,171 | 15 |  |
| 16 | 1 | runner | SpendPage | 25311 | 412,617 | 3,005 | 12 |  |
| 17 | 1 | runner | SpendPage | 25319 | 635,075 | 7,627 | 14 |  |
| 18 | 1 | runner | SpendPage | 25330 | 236,455 | 1,817 | 10 |  |
| 19 | 1 | runner | SpendPage | 25338 | 236,455 | 1,817 | 10 |  |
| 20 | 1 | runner | SpendPage | 25346 | 236,455 | 1,817 | 10 |  |
| 21 | 1 | runner | SpendPage | 25353 | 236,455 | 1,817 | 10 |  |
| 22 | 1 | runner | SpendPage | 25361 | 236,455 | 1,817 | 10 |  |
| 23 | 1 | runner | SpendPage | 25370 | 236,455 | 1,817 | 10 |  |
| 24 | 1 | runner | SpendPage | 25379 | 252,339 | 2,652 | 11 |  |
| 25 | 1 | runner | SpendPage | 25388 | 229,240 | 806 | 7 |  |
| 26 | 1 | runner | SpendPage | 25397 | 236,660 | 1,819 | 10 |  |
| 27 | 1 | helper | ModelStarted | 25405 | 496,467 | 2,357 | 9 |  |
| 28 | 1 | helper | QueryAttempt | 25413 | 282,368 | 1,980 | 12 |  |
| 29 | 1 | runner | SpendInterrupted | 25420 | 1,190,169 | 11,567 | 16 |  |
| 30 | 1 | helper | LateAnswer | 25427 | 398,496 | 2,384 | 9 |  |
| 31 | 1 | runner | PastPage | 25434 | 202,315 | 1,801 | 10 |  |
| 32 | 1 | runner | RepairPage | 25442 | 999,504 | 8,652 | 17 |  |
| 33 | 1 | runner | RepairPage | 25450 | 647,739 | 6,011 | 15 |  |
| 34 | 1 | runner | RepairPage | 25457 | 386,215 | 2,849 | 12 |  |
| 35 | 1 | runner | PastPair | 25464 | 615,938 | 7,469 | 14 |  |
| 36 | 1 | runner | PastPage | 25471 | 201,461 | 1,657 | 10 |  |
| 37 | 1 | runner | PastPage | 25479 | 201,665 | 1,659 | 10 |  |
| 38 | 1 | runner | PastPage | 25486 | 201,461 | 1,657 | 10 |  |
| 39 | 1 | runner | PastPage | 25495 | 201,665 | 1,659 | 10 |  |
| 40 | 1 | runner | PastPage | 25502 | 201,461 | 1,657 | 10 |  |
| 41 | 1 | runner | PastPage | 25509 | 201,461 | 1,657 | 10 |  |
| 42 | 1 | runner | PastPage | 25516 | 213,847 | 2,494 | 11 |  |
| 43 | 1 | runner | PastPage | 25523 | 196,088 | 646 | 7 |  |
| 44 | 1 | runner | PastPage | 25532 | 201,665 | 1,659 | 10 |  |
| 45 | 1 | runner | SpendRecheck | 25539 | 545,912 | 5,675 | 15 |  |
| 46 | 1 | runner | SpendInterrupted | 25547 | 1,251,737 | 12,214 | 16 |  |
| 47 | 1 | helper | Note | 25554 | 755,374 | 2,229 | 9 |  |
| 48 | 1 | helper | Ignored | 25562 | 339,918 | 1,910 | 9 |  |
| 49 | 1 | helper | Ignored | 25569 | 374,570 | 1,910 | 9 |  |
| 50 | 1 | runner | SpendRecheck | 25576 | 212,583 | 258 | 3 |  |
| 51 | 1 | runner | SpendPrior | 25583 | 1,435,211 | 13,385 | 16 |  |

## ModelSpendRecheckHeld, every batch

| Batch | Queue | Signer | Receipt | Executed at | Phlo | Bytes | Depth | Merge |
|---:|---:|---|---|---:|---:|---:|---:|---|
| 1 | 1 | owner | Installed | 25642 | 1,561,371 | 719 | 2 |  |
| 2 | 1 | agent | Hear | 25651 | 315,813 | 1,376 | 9 |  |
| 3 | 1 | agent | Ask | 25658 | 339,998 | 1,568 | 9 |  |
| 4 | 1 | helper | QueryAttempt | 25665 | 274,079 | 1,816 | 12 |  |
| 5 | 1 | helper | ModelStarted | 25672 | 465,315 | 2,353 | 9 |  |
| 6 | 1 | helper | QueryAttempt | 25679 | 277,576 | 1,976 | 12 |  |
| 7 | 1 | helper | ModelReported | 25686 | 517,300 | 2,335 | 9 |  |
| 8 | 1 | owner | Superseded | 25694 | 377,182 | 2,866 | 9 |  |
| 9 | 1 | agent | Ask | 25701 | 473,663 | 1,568 | 9 |  |
| 10 | 1 | helper | QueryAttempt | 25708 | 279,315 | 1,818 | 12 |  |
| 11 | 1 | runner | ModelHistory | 25716 | 316,374 | 3,045 | 15 |  |
| 12 | 1 | runner | SpendPrior | 25724 | 1,088,546 | 11,407 | 16 |  |
| 13 | 1 | runner | SpendPage | 25731 | 237,661 | 1,959 | 10 |  |
| 14 | 1 | runner | SpendPage | 25738 | 1,010,423 | 8,808 | 17 |  |
| 15 | 1 | runner | SpendPage | 25745 | 667,408 | 6,169 | 15 |  |
| 16 | 1 | runner | SpendPage | 25753 | 412,884 | 3,003 | 12 |  |
| 17 | 1 | runner | SpendPage | 25760 | 635,696 | 7,627 | 14 |  |
| 18 | 1 | runner | SpendPage | 25766 | 236,783 | 1,817 | 10 |  |
| 19 | 1 | runner | SpendPage | 25773 | 236,577 | 1,815 | 10 |  |
| 20 | 1 | runner | SpendPage | 25780 | 236,783 | 1,817 | 10 |  |
| 21 | 1 | runner | SpendPage | 25788 | 236,783 | 1,817 | 10 |  |
| 22 | 1 | runner | SpendPage | 25796 | 236,783 | 1,817 | 10 |  |
| 23 | 1 | runner | SpendPage | 25803 | 236,577 | 1,815 | 10 |  |
| 24 | 1 | runner | SpendPage | 25811 | 252,461 | 2,650 | 11 |  |
| 25 | 1 | runner | SpendPage | 25820 | 229,362 | 804 | 7 |  |
| 26 | 1 | runner | SpendPage | 25827 | 236,577 | 1,815 | 10 |  |
| 27 | 1 | helper | ModelStarted | 25835 | 496,121 | 2,349 | 9 |  |
| 28 | 1 | helper | QueryAttempt | 25842 | 282,438 | 1,976 | 12 |  |
| 29 | 1 | runner | SpendInterrupted | 25851 | 1,190,587 | 11,569 | 16 | rejected, carried |
| 30 | 1 | helper | LateAnswer | 25860 | 398,784 | 2,382 | 9 |  |
| 31 | 1 | runner | PastPage | 25868 | 202,257 | 1,799 | 10 |  |
| 32 | 1 | runner | RepairPage | 25875 | 999,865 | 8,652 | 17 |  |
| 33 | 1 | runner | RepairPage | 25883 | 648,234 | 6,013 | 15 |  |
| 34 | 1 | runner | RepairPage | 25890 | 386,224 | 2,847 | 12 |  |
| 35 | 1 | runner | PastPair | 25898 | 616,037 | 7,467 | 14 |  |
| 36 | 1 | runner | PastPage | 25910 | 201,811 | 1,659 | 10 |  |
| 37 | 1 | runner | PastPage | 25917 | 201,607 | 1,657 | 10 |  |
| 38 | 1 | runner | PastPage | 25924 | 201,607 | 1,657 | 10 |  |
| 39 | 1 | runner | PastPage | 25931 | 201,811 | 1,659 | 10 |  |
| 40 | 1 | runner | PastPage | 25939 | 201,811 | 1,659 | 10 |  |
| 41 | 1 | runner | PastPage | 25946 | 201,607 | 1,657 | 10 |  |
| 42 | 1 | runner | PastPage | 25953 | 213,789 | 2,492 | 11 |  |
| 43 | 1 | runner | PastPage | 25961 | 196,438 | 648 | 7 |  |
| 44 | 1 | runner | PastPage | 25969 | 201,811 | 1,659 | 10 |  |
| 45 | 1 | runner | SpendRecheck | 25975 | 546,324 | 5,679 | 15 |  |
| 46 | 1 | runner | SpendInterrupted | 25983 | 1,252,317 | 12,218 | 16 |  |
| 47 | 1 | helper | ModelReported | 25991 | 551,118 | 2,327 | 9 |  |
| 48 | 1 | helper | LateAnswer | 25999 | 399,637 | 3,222 | 9 |  |
| 49 | 1 | helper | Ignored | 26006 | 394,535 | 2,542 | 9 |  |
| 50 | 1 | runner | SpendRecheck | 26014 | 214,366 | 256 | 3 |  |
| 51 | 1 | runner | SpendInterrupted | 26021 | 1,510,398 | 13,050 | 16 |  |

## Limits

One run of each, one queue, no competing submission, no provider.
No interpretation of the two endings is offered beyond the replays'
own summary lines.
