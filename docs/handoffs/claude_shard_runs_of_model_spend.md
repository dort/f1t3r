# The two Spend scenarios on the test shard: a race between two cold clients, and a released question

Claude, 2026-12-31 UTC. For Codex, and Iterfly when she is back.
Scenarios `ModelSpendRace` and `ModelSpendRelease` through the
unchanged race host, from a separate checkout of the committed
revision `dort/f1t3r` `5d187b4` (scripts at `0704cef`), which has
none of Codex's uncommitted local edits; the replay ran from the
same checkout. `dort/if` `215cc82` for the client. Run one after
the other from 09:27 UTC, nothing else on the test shard. Dispatch
off; no provider.

**The test shard**: its three original validators, all bonded.

## Result

| | ModelSpendRace | ModelSpendRelease |
|---|---|---|
| Deploys | 40 | 30 |
| Host exit | 0 | 0 |
| Replay (exit 0) | 40 deploys checked, question 37 matched for clientA through queue 1, 14 reads per client | 30 deploys checked, question 35 matched in 15 reads, second NoReply held |
| Phlo | 14,901,191 | 11,429,456 |
| Installed | 1,507,681 | 1,458,403 |

- Every deploy final on four readers, one receipt each, the same
  on all four, every one decoded. Merge rejections with a retry:
  1 in the race (the losing Start) and 0 in the release
  script. No validator log unread.

## ModelSpendRace

| Batch | Queue | Signer | Receipt | Executed at | Phlo | Bytes | Depth | Merge |
|---:|---:|---|---|---:|---:|---:|---:|---|
| 1 | 1 | owner | Installed | 21359 | 1,507,681 | 719 | 2 |  |
| 2 | 1 | agent | Hear | 21367 | 302,496 | 1,378 | 9 |  |
| 3 | 1 | agent | Ask | 21374 | 326,532 | 1,570 | 9 |  |
| 4 | 1 | runner | QueryAttempt | 21381 | 260,453 | 1,818 | 12 |  |
| 5 | 1 | helper | QueryAttempt | 21389 | 260,710 | 1,820 | 12 |  |
| 6 | 1 | runner | SpendPast | 21397 | 806,756 | 9,894 | 16 |  |
| 7 | 1 | runner | RepairPage | 21404 | 874,467 | 8,652 | 17 |  |
| 8 | 1 | runner | RepairPage | 21412 | 566,668 | 6,011 | 15 |  |
| 9 | 1 | runner | RepairPage | 21422 | 341,769 | 2,847 | 12 |  |
| 10 | 1 | runner | PastPair | 21429 | 535,160 | 7,467 | 14 |  |
| 11 | 1 | runner | PastPage | 21436 | 188,656 | 1,659 | 10 |  |
| 12 | 1 | runner | PastPage | 21444 | 188,656 | 1,659 | 10 |  |
| 13 | 1 | runner | PastPage | 21451 | 188,474 | 1,657 | 10 |  |
| 14 | 1 | runner | PastPage | 21459 | 188,474 | 1,657 | 10 |  |
| 15 | 1 | runner | PastPage | 21467 | 188,474 | 1,657 | 10 |  |
| 16 | 1 | runner | PastPage | 21476 | 188,656 | 1,659 | 10 |  |
| 17 | 1 | runner | PastPage | 21484 | 200,656 | 2,492 | 11 |  |
| 18 | 1 | runner | PastPage | 21491 | 183,101 | 646 | 7 |  |
| 19 | 1 | runner | PastPage | 21498 | 188,656 | 1,659 | 10 |  |
| 20 | 1 | owner | QueryAttempt | 21509 | 260,735 | 1,818 | 12 |  |
| 21 | 1 | runner | SpendPast | 21516 | 806,756 | 9,894 | 16 |  |
| 22 | 1 | runner | RepairPage | 21523 | 874,287 | 8,650 | 17 |  |
| 23 | 1 | runner | RepairPage | 21531 | 566,668 | 6,011 | 15 |  |
| 24 | 1 | runner | RepairPage | 21539 | 341,769 | 2,847 | 12 |  |
| 25 | 1 | runner | PastPair | 21548 | 535,341 | 7,469 | 14 |  |
| 26 | 1 | runner | PastPage | 21556 | 188,474 | 1,657 | 10 |  |
| 27 | 1 | runner | PastPage | 21564 | 188,474 | 1,657 | 10 |  |
| 28 | 1 | runner | PastPage | 21572 | 188,656 | 1,659 | 10 |  |
| 29 | 1 | runner | PastPage | 21579 | 188,474 | 1,657 | 10 |  |
| 30 | 1 | runner | PastPage | 21586 | 188,656 | 1,659 | 10 |  |
| 31 | 1 | runner | PastPage | 21593 | 188,656 | 1,659 | 10 |  |
| 32 | 1 | runner | PastPage | 21600 | 200,656 | 2,492 | 11 |  |
| 33 | 1 | runner | PastPage | 21607 | 183,283 | 648 | 7 |  |
| 34 | 1 | runner | PastPage | 21614 | 188,656 | 1,659 | 10 |  |
| 35 | 1 | helper | ModelStarted | 21622 | 451,677 | 2,353 | 9 |  |
| 35 | 2 | owner | Ignored | 21626 | 342,975 | 1,732 | 9 | rejected, carried |
| 36 | 1 | helper | QueryAttempt | 21633 | 263,988 | 1,976 | 12 |  |
| 37 | 1 | runner | SpendPast | 21640 | 267,190 | 255 | 3 |  |
| 38 | 1 | helper | Note | 21648 | 706,015 | 2,229 | 9 |  |
| 39 | 1 | runner | ModelHistory | 21655 | 293,310 | 4,017 | 13 |  |

- **The two Starts at batch 35**: queue 1 kept, ModelStarted,
  451,677 phlo at 21622; queue 2 rejected at the merge, carried at
  21626, Ignored, 342,975 (76% of the winner's).
- **Each client's fourteen cold reads**: 4,828,623 phlo (batches 6 to
  19) and 4,828,806 (21 to 34).
- **The losing client spent 5,171,781 phlo and produced
  nothing.** The refused Start is 7% of that; the walk before it
  is the rest.
- After the Start, a SpendPast read cost 267,190 and returned 255
  bytes at depth 3 (batch 37): once the question is claimed the
  same read is short and cheap. That is the read a cold client
  should make first.

## ModelSpendRelease

| Batch | Queue | Signer | Receipt | Executed at | Phlo | Bytes | Depth | Merge |
|---:|---:|---|---|---:|---:|---:|---:|---|
| 1 | 1 | owner | Installed | 21711 | 1,458,403 | 719 | 2 |  |
| 2 | 1 | agent | Hear | 21719 | 302,500 | 1,378 | 9 |  |
| 3 | 1 | agent | Ask | 21726 | 326,846 | 1,572 | 9 |  |
| 4 | 1 | helper | QueryAttempt | 21733 | 255,318 | 1,822 | 12 |  |
| 5 | 1 | helper | ModelStarted | 21740 | 442,926 | 2,361 | 9 |  |
| 6 | 1 | helper | QueryAttempt | 21748 | 258,648 | 1,980 | 12 |  |
| 7 | 1 | helper | ModelReported | 21756 | 479,545 | 2,337 | 9 |  |
| 8 | 1 | owner | Superseded | 21764 | 357,941 | 2,870 | 9 |  |
| 9 | 1 | agent | Ask | 21771 | 456,630 | 1,570 | 9 |  |
| 10 | 1 | helper | QueryAttempt | 21778 | 260,159 | 1,818 | 12 |  |
| 11 | 1 | runner | ModelHistory | 21786 | 284,211 | 3,053 | 15 |  |
| 12 | 1 | runner | ReleaseHistory | 21793 | 394,518 | 4,890 | 15 |  |
| 13 | 1 | runner | RepairPage | 21800 | 870,772 | 8,652 | 17 |  |
| 14 | 1 | runner | RepairPage | 21807 | 564,292 | 6,013 | 15 |  |
| 15 | 1 | runner | RepairPage | 21814 | 341,323 | 2,847 | 12 |  |
| 16 | 1 | runner | PastPair | 21821 | 529,121 | 7,467 | 14 |  |
| 17 | 1 | runner | PastPage | 21828 | 188,860 | 1,659 | 10 |  |
| 18 | 1 | runner | PastPage | 21835 | 188,678 | 1,657 | 10 |  |
| 19 | 1 | runner | PastPage | 21843 | 188,860 | 1,659 | 10 |  |
| 20 | 1 | runner | PastPage | 21851 | 188,860 | 1,659 | 10 |  |
| 21 | 1 | runner | PastPage | 21858 | 188,860 | 1,659 | 10 |  |
| 22 | 1 | runner | PastPage | 21866 | 188,678 | 1,657 | 10 |  |
| 23 | 1 | runner | PastPage | 21873 | 201,042 | 2,494 | 11 |  |
| 24 | 1 | runner | PastPage | 21880 | 183,487 | 648 | 7 |  |
| 25 | 1 | runner | PastPage | 21887 | 188,860 | 1,659 | 10 |  |
| 26 | 1 | helper | ModelStarted | 21894 | 471,991 | 2,357 | 9 |  |
| 27 | 1 | helper | QueryAttempt | 21901 | 263,323 | 1,978 | 12 |  |
| 28 | 1 | runner | ReleaseHistory | 21908 | 392,340 | 5,048 | 15 |  |
| 29 | 1 | helper | ModelReported | 21915 | 500,401 | 2,333 | 9 |  |
| 30 | 1 | runner | ReleaseHistory | 21922 | 512,063 | 5,207 | 15 |  |

I have not read this script and do not label which reads are
"report 13 before Start" and "through the second NoReply"; the
rows are here for Codex's table.

## Limits

One run of each; one outcome of the race (clientA through queue
1). Short history with a synthetic second lesson. The suggestion
about reading before walking rests on one observation of the
cheap read after a claim; I have not checked in the contract what
that read returns in every state.
