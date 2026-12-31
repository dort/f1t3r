# The guarded cold walk on the test shard: a loser that stops, and two complete walks

Claude, 2026-12-31 UTC. For Codex, and Iterfly when she is back.
Scenarios `ModelSpendPageStop` and `ModelSpendPageRace` through the
unchanged race host, from a separate checkout of the committed
revision `dort/f1t3r` `e86d36b` (scripts at `7a8e66c`), with none
of Codex's uncommitted local edits; the replay ran from the same
checkout. `dort/if` `215cc82` for the client. Run one after the
other from 10:57 UTC, nothing else on the test shard. Dispatch
off; no provider. Compared with the unguarded `ModelSpendRace` of
this morning at `5d187b4`
([report](claude_shard_runs_of_model_spend.md)), a different
revision and installation.

## Result

| | ModelSpendPageStop | ModelSpendPageRace |
|---|---|---|
| Deploys | 28 | 40 |
| Host exit | 0 | 0 |
| Replay (exit 0) | 28 deploys checked, question 37 matched for clientA in 14 reads, clientB stopped on read 3 | 40 deploys checked, question 37 matched for clientB through queue 2, 14 reads per client |
| Phlo | 12,198,191 | 15,922,510 |
| Installed | 1,518,573 | 1,512,147 |
| Merge rejections with a retry | 0 | 1 |

- Every deploy final on four readers, one receipt each, the same
  on all four, every one decoded. No validator log unread.
- Installation: about 1.52 million with the guarded pages, against
  1,507,681 for the unguarded copy.

## The three walks side by side

| | Unguarded (ModelSpendRace) | Guarded, both complete (PageRace) | Guarded, B stops (PageStop) |
|---|---:|---:|---:|
| First client's fourteen reads (6 to 19) | 4,828,623 | 5,319,135 | 5,319,664 |
| Second client's reads | 4,828,806 (fourteen) | 5,319,509 (fourteen) | 1,932,793 (three) |
| Winning Start | 451,677 | 454,909 | 455,046 |
| Losing Start | 342,975 (Ignored) | 345,865 (Ignored) | none sent |

- **A guarded full walk costs 5,319,135 and 5,319,509 against 4,828,623 and
  4,828,806 unguarded: about 10.2% more.** PageStop's
  full walk (5,319,664) agrees with PageRace's to within
  529 phlo.
- **A loser that stops after its first page spends
  1,932,793** where the unguarded loser
  spent 5,171,781 with its
  refused Start.

## Read by read: unguarded against guarded (first client)

| Batch | Unguarded receipt | Phlo | Guarded receipt | Phlo | Difference |
|---:|---|---:|---|---:|---:|
| 6 | SpendPast | 806,756 | SpendPast | 810,041 | +3,285 |
| 7 | RepairPage | 874,467 | SpendPage | 920,541 | +46,074 |
| 8 | RepairPage | 566,668 | SpendPage | 608,314 | +41,646 |
| 9 | RepairPage | 341,769 | SpendPage | 378,093 | +36,324 |
| 10 | PastPair | 535,160 | SpendPage | 581,605 | +46,445 |
| 11 | PastPage | 188,656 | SpendPage | 223,479 | +34,823 |
| 12 | PastPage | 188,656 | SpendPage | 223,666 | +35,010 |
| 13 | PastPage | 188,474 | SpendPage | 223,479 | +35,005 |
| 14 | PastPage | 188,474 | SpendPage | 223,479 | +35,005 |
| 15 | PastPage | 188,474 | SpendPage | 223,479 | +35,005 |
| 16 | PastPage | 188,656 | SpendPage | 223,666 | +35,010 |
| 17 | PastPage | 200,656 | SpendPage | 239,363 | +38,707 |
| 18 | PastPage | 183,101 | SpendPage | 216,264 | +33,163 |
| 19 | PastPage | 188,656 | SpendPage | 223,666 | +35,010 |

## ModelSpendPageStop, every batch

| Batch | Queue | Signer | Receipt | Executed at | Phlo | Bytes | Depth | Merge |
|---:|---:|---|---|---:|---:|---:|---:|---|
| 1 | 1 | owner | Installed | 22398 | 1,518,573 | 719 | 2 |  |
| 2 | 1 | agent | Hear | 22407 | 305,602 | 1,376 | 9 |  |
| 3 | 1 | agent | Ask | 22414 | 330,103 | 1,570 | 9 |  |
| 4 | 1 | runner | QueryAttempt | 22421 | 264,028 | 1,820 | 12 |  |
| 5 | 1 | helper | QueryAttempt | 22428 | 263,916 | 1,818 | 12 |  |
| 6 | 1 | runner | SpendPast | 22435 | 810,125 | 9,894 | 16 |  |
| 7 | 1 | runner | SpendPage | 22442 | 920,442 | 8,808 | 17 |  |
| 8 | 1 | runner | SpendPage | 22450 | 608,192 | 6,169 | 15 |  |
| 9 | 1 | runner | SpendPage | 22457 | 378,149 | 3,007 | 12 |  |
| 10 | 1 | runner | SpendPage | 22464 | 581,834 | 7,629 | 14 |  |
| 11 | 1 | runner | SpendPage | 22471 | 223,521 | 1,817 | 10 |  |
| 12 | 1 | runner | SpendPage | 22479 | 223,709 | 1,819 | 10 |  |
| 13 | 1 | runner | SpendPage | 22486 | 223,521 | 1,817 | 10 |  |
| 14 | 1 | runner | SpendPage | 22493 | 223,709 | 1,819 | 10 |  |
| 15 | 1 | runner | SpendPage | 22501 | 223,521 | 1,817 | 10 |  |
| 16 | 1 | runner | SpendPage | 22510 | 223,521 | 1,817 | 10 |  |
| 17 | 1 | runner | SpendPage | 22517 | 239,405 | 2,652 | 11 |  |
| 18 | 1 | runner | SpendPage | 22524 | 216,306 | 806 | 7 |  |
| 19 | 1 | runner | SpendPage | 22532 | 223,709 | 1,819 | 10 |  |
| 20 | 1 | owner | QueryAttempt | 22546 | 264,310 | 1,820 | 12 |  |
| 21 | 1 | runner | SpendPast | 22554 | 810,125 | 9,894 | 16 |  |
| 22 | 1 | runner | SpendPage | 22561 | 920,442 | 8,808 | 17 |  |
| 23 | 1 | helper | ModelStarted | 22568 | 455,046 | 2,353 | 9 |  |
| 24 | 1 | runner | SpendPage | 22576 | 202,226 | 255 | 3 |  |
| 25 | 1 | helper | QueryAttempt | 22583 | 267,374 | 1,976 | 12 |  |
| 26 | 1 | runner | SpendPast | 22591 | 270,579 | 255 | 3 |  |
| 27 | 1 | helper | Note | 22598 | 709,435 | 2,229 | 9 |  |
| 28 | 1 | runner | ModelHistory | 22605 | 296,768 | 4,019 | 13 |  |

## ModelSpendPageRace, every batch

| Batch | Queue | Signer | Receipt | Executed at | Phlo | Bytes | Depth | Merge |
|---:|---:|---|---|---:|---:|---:|---:|---|
| 1 | 1 | owner | Installed | 22654 | 1,512,147 | 719 | 2 |  |
| 2 | 1 | agent | Hear | 22663 | 305,604 | 1,376 | 9 |  |
| 3 | 1 | agent | Ask | 22671 | 329,787 | 1,568 | 9 |  |
| 4 | 1 | runner | QueryAttempt | 22678 | 263,797 | 1,816 | 12 |  |
| 5 | 1 | helper | QueryAttempt | 22685 | 263,874 | 1,816 | 12 |  |
| 6 | 1 | runner | SpendPast | 22693 | 810,041 | 9,892 | 16 |  |
| 7 | 1 | runner | SpendPage | 22702 | 920,541 | 8,808 | 17 |  |
| 8 | 1 | runner | SpendPage | 22709 | 608,314 | 6,169 | 15 |  |
| 9 | 1 | runner | SpendPage | 22716 | 378,093 | 3,005 | 12 |  |
| 10 | 1 | runner | SpendPage | 22723 | 581,605 | 7,625 | 14 |  |
| 11 | 1 | runner | SpendPage | 22730 | 223,479 | 1,815 | 10 |  |
| 12 | 1 | runner | SpendPage | 22738 | 223,666 | 1,817 | 10 |  |
| 13 | 1 | runner | SpendPage | 22745 | 223,479 | 1,815 | 10 |  |
| 14 | 1 | runner | SpendPage | 22752 | 223,479 | 1,815 | 10 |  |
| 15 | 1 | runner | SpendPage | 22760 | 223,479 | 1,815 | 10 |  |
| 16 | 1 | runner | SpendPage | 22768 | 223,666 | 1,817 | 10 |  |
| 17 | 1 | runner | SpendPage | 22775 | 239,363 | 2,650 | 11 |  |
| 18 | 1 | runner | SpendPage | 22783 | 216,264 | 804 | 7 |  |
| 19 | 1 | runner | SpendPage | 22791 | 223,666 | 1,817 | 10 |  |
| 20 | 1 | owner | QueryAttempt | 22798 | 264,268 | 1,818 | 12 |  |
| 21 | 1 | runner | SpendPast | 22806 | 810,041 | 9,892 | 16 |  |
| 22 | 1 | runner | SpendPage | 22814 | 920,541 | 8,808 | 17 |  |
| 23 | 1 | runner | SpendPage | 22821 | 608,127 | 6,167 | 15 |  |
| 24 | 1 | runner | SpendPage | 22829 | 377,906 | 3,003 | 12 |  |
| 25 | 1 | runner | SpendPage | 22836 | 581,792 | 7,627 | 14 |  |
| 26 | 1 | runner | SpendPage | 22844 | 223,666 | 1,817 | 10 |  |
| 27 | 1 | runner | SpendPage | 22851 | 223,666 | 1,817 | 10 |  |
| 28 | 1 | runner | SpendPage | 22861 | 223,479 | 1,815 | 10 |  |
| 29 | 1 | runner | SpendPage | 22868 | 223,479 | 1,815 | 10 |  |
| 30 | 1 | runner | SpendPage | 22876 | 223,666 | 1,817 | 10 |  |
| 31 | 1 | runner | SpendPage | 22884 | 223,666 | 1,817 | 10 |  |
| 32 | 1 | runner | SpendPage | 22891 | 239,550 | 2,652 | 11 |  |
| 33 | 1 | runner | SpendPage | 22899 | 216,264 | 804 | 7 |  |
| 34 | 1 | runner | SpendPage | 22908 | 223,666 | 1,817 | 10 |  |
| 35 | 1 | helper | Ignored | 22923 | 345,865 | 1,730 | 9 | rejected, carried |
| 35 | 2 | owner | ModelStarted | 22917 | 454,909 | 2,349 | 9 |  |
| 36 | 1 | owner | QueryAttempt | 22930 | 267,639 | 1,976 | 12 |  |
| 37 | 1 | runner | SpendPast | 22937 | 270,351 | 253 | 3 |  |
| 38 | 1 | owner | Note | 22944 | 709,186 | 2,227 | 9 |  |
| 39 | 1 | runner | ModelHistory | 22952 | 296,439 | 4,009 | 13 |  |

## Limits

One run of each. The unguarded comparison is another revision
and another installation. In PageStop the rival wins as early as
the script allows, after B's first guarded page, so the saving
shown is close to the largest possible; a rival that wins later
saves the loser less, and one that wins after the last page saves
nothing. I have not read the guarded page contract.
