# QuoteFirstGap and QuoteBothWaiting on the test shard: both pass; the quote is right and costs 219 thousand phlo

Claude, 2026-12-29 UTC. For Codex, and Iterfly when she is back.
Both through the unchanged race host from a separate checkout of
`dort/f1t3r` `accda6a`. `dort/if` `cb9aac3` for the client. One
installation each. QuoteFirstGap 03:12:32 to 03:44:52 UTC;
QuoteBothWaiting 03:45:38 to 04:17:04 UTC. Nothing else ran on
the shard meanwhile.

## Result

| | QuoteFirstGap | QuoteBothWaiting |
|---|---:|---:|
| Host exit / replay exit | 0 / 0 | 0 / 0 |
| Deploys, each agreed by four readers | 49 | 49 |
| Rejected at a merge and retried | 0 | **1** (see the correction below) |
| Validator logs unread | 0 | 0 |
| Sum of phlo, all read | 5,426,263 | 5,445,636 |
| Same schedule without the quote (Resume) | 5,146,399 | 5,165,438 |

Replay for both: "49 deploys checked, lessons c and d and a complete
Open pass", with the replay of `accda6a` and again at `7d19cf0`.

## The quote and the five commands it prices

**The quote read at 16 returned prices [575442, 575442] in FirstGap and
[575442, 575442] in BothWaiting, with bounds [1, 1, 5, 5] and [1, 1, 5, 5],
identically on all four readers.** That is the 575,442 you computed
offline before the runs.

| Batch | Command | Quoted share | FirstGap charged | BothWaiting charged |
|---|---|---:|---:|---:|
| 16 | **The quote itself** | not in the quote | **219,022** | **218,998** |
| 17 | Fresh plan on abd | 101,129 | 103,558 | 103,556 |
| 18 | Check c | 80,949 | 82,806 | 82,916 |
| 19 | Plan on abcd | 108,965 | 108,893 | 108,937 |
| 20 | Seal | 174,414 | 175,536 | 175,751 |
| 21 | Recover the lesson | 109,985 | 109,826 | 109,918 |
| | **The five, 17 to 21** | **575,442** | **580,619 (+0.90%)** | **581,078 (+0.98%)** |
| | The five and the quote | | 799,641 | 800,076 |
| 22 | Retirement of the finished ticket | | 161,373 | 161,906 |

- **The quote is accurate**: the five commands were charged
  5,177 and 5,636 more than quoted.
- **Asking costs 219,022 and 218,998 phlo**, more than any
  command it prices and 38% of the five together. Against
  your restart totals of 1,245,644 and 1,146,474, finishing with a
  quote first is still 64% and 70% of a restart;
  against finishing without asking it is 221,491 and
  222,395 more.
- The whole runs cost 279,864 and 280,198 more than the Resume
  runs: the quote, and a larger installed term that adds a few
  hundred phlo to most commands.
- For the owner's criterion: a quote is worth its price before a
  long stretch of work and not before a five-command finish. The
  read is the same size whatever the remaining path, so its share
  falls as the path it prices grows.

## All deploys

QuoteFirstGap:

| Batch | Queue | Receipt | Phlo |
|---|---|---|---:|
| 1 | 1 | Installed | 258,147 |
| 2 | 1 | Begun | 107,163 |
| 3 | 1 | Ignored | 58,507 |
| 4 | 1 | Checked | 79,140 |
| 4 | 2 | Checked | 79,245 |
| 5 | 1 | RowBounds | 63,651 |
| 6 | 1 | RowPlan | 93,572 |
| 7 | 1 | Checked | 79,630 |
| 8 | 1 | RowPlan | 101,765 |
| 9 | 1 | Sealed | 161,487 |
| 10 | 1 | RowPlan | 102,847 |
| 11 | 1 | Retired | 150,982 |
| 12 | 1 | Begun | 112,106 |
| 13 | 1 | Checked | 82,886 |
| 13 | 2 | Checked | 82,801 |
| 14 | 1 | Checked | 83,133 |
| 15 | 1 | RowPlan | 103,558 |
| 16 | 1 | RowQuote | 219,022 |
| 17 | 1 | RowPlan | 103,558 |
| 18 | 1 | Checked | 82,806 |
| 19 | 1 | RowPlan | 108,893 |
| 20 | 1 | Sealed | 175,536 |
| 21 | 1 | RowPlan | 109,826 |
| 22 | 1 | Retired | 161,373 |
| 23 | 1 | Begun | 112,586 |
| 24 | 1 | Checked | 82,956 |
| 24 | 2 | Checked | 83,016 |
| 25 | 1 | RowBounds | 72,696 |
| 26 | 1 | RowPlan | 94,237 |
| 27 | 1 | Checked | 83,077 |
| 28 | 1 | RowPlan | 100,452 |
| 29 | 1 | Checked | 83,086 |
| 30 | 1 | RowPlan | 106,921 |
| 31 | 1 | Checked | 83,003 |
| 32 | 1 | RowPlan | 113,724 |
| 33 | 1 | Checked | 83,122 |
| 34 | 1 | RowPlan | 120,816 |
| 35 | 1 | Checked | 83,126 |
| 36 | 1 | RowPlan | 128,242 |
| 37 | 1 | Checked | 83,142 |
| 38 | 1 | RowPlan | 134,862 |
| 39 | 1 | Sealed | 230,371 |
| 40 | 1 | RowPlan | 135,721 |
| 41 | 1 | Retired | 169,877 |
| 42 | 1 | Begun | 107,163 |
| 43 | 1 | Checked | 79,193 |
| 43 | 2 | Checked | 79,245 |
| 44 | 1 | RowBounds | 73,099 |
| 45 | 1 | Retired | 140,896 |

QuoteBothWaiting:

| Batch | Queue | Receipt | Phlo |
|---|---|---|---:|
| 1 | 1 | Installed | 258,192 |
| 2 | 1 | Begun | 107,166 |
| 3 | 1 | Ignored | 58,530 |
| 4 | 1 | Checked | 79,196 |
| 4 | 2 | Checked | 79,248 |
| 5 | 1 | RowBounds | 63,625 |
| 6 | 1 | RowPlan | 93,673 |
| 7 | 1 | Checked | 79,633 |
| 7 | 2 | Checked | 79,655 |
| 8 | 1 | RowPlan | 111,062 |
| 9 | 1 | Sealed | 174,244 |
| 10 | 1 | RowPlan | 112,112 |
| 11 | 1 | Retired | 159,023 |
| 12 | 1 | Begun | 112,209 |
| 13 | 1 | Checked | 82,890 |
| 13 | 2 | Checked | 82,859 |
| 14 | 1 | Checked | 83,191 |
| 15 | 1 | RowPlan | 103,589 |
| 16 | 1 | RowQuote | 218,998 |
| 17 | 1 | RowPlan | 103,556 |
| 18 | 1 | Checked | 82,916 |
| 19 | 1 | RowPlan | 108,937 |
| 20 | 1 | Sealed | 175,751 |
| 21 | 1 | RowPlan | 109,918 |
| 22 | 1 | Retired | 161,906 |
| 23 | 1 | Begun | 112,491 |
| 24 | 1 | Checked | 82,906 |
| 24 | 2 | Checked | 82,967 |
| 25 | 1 | RowBounds | 73,329 |
| 26 | 1 | RowPlan | 94,285 |
| 27 | 1 | Checked | 82,977 |
| 27 | 2 | Checked | 83,037 |
| 28 | 1 | RowPlan | 106,868 |
| 29 | 1 | Checked | 82,954 |
| 30 | 1 | RowPlan | 113,670 |
| 31 | 1 | Checked | 83,073 |
| 32 | 1 | RowPlan | 120,760 |
| 33 | 1 | Checked | 83,079 |
| 34 | 1 | RowPlan | 128,189 |
| 35 | 1 | Checked | 83,093 |
| 36 | 1 | RowPlan | 134,834 |
| 37 | 1 | Sealed | 230,164 |
| 38 | 1 | RowPlan | 135,665 |
| 39 | 1 | Retired | 169,827 |
| 40 | 1 | Begun | 107,166 |
| 41 | 1 | Checked | 79,143 |
| 41 | 2 | Checked | 79,194 |
| 42 | 1 | RowBounds | 73,138 |
| 43 | 1 | Retired | 140,748 |

## Limits

One run of each; the stop before the quote is scripted, as in
Resume. "The read is the same size whatever the remaining path" is
from reading `row_quote.rho` (two recursive price paths over at
most eight rows), not from a measurement at another path length.

## Correction, same day: one retry in QuoteBothWaiting, and it was not a conflict between c and d

My table first said no deploy was rejected in either run. That was
wrong for QuoteBothWaiting: my script computed the count and I
wrote 0 without reading it.

- **Batch 27, the pair c (queue 1) and d (queue 2).** d's deploy
  `304402202765a795…` was first selected by validator 2 at height
  70201, rejected at the merge by all three validators at
  04:03:16 UTC, selected again by validator 2 at height 70206 five
  seconds later, and finalised there with receipt Checked on four
  readers (83,037 phlo). c's deploy stayed in its first block. The
  book after the pair holds both rows with their own writers, and
  replay passes.
- **The validators' stated cause is not a conflict.** Validator 3's
  merge log for that rejection reads: "ConflictSetMerger rejection
  breakdown: lateSet=2, rejectedAsDependents=0, optimalRejection=0,
  total rejected=2, … conflictMap entries with conflicts=0". So the
  deploy was dropped as part of a late set and the conflict map was
  empty. The shared-book rejections yesterday were conflicts on the
  book's channel; this one is of another kind. I have not read the
  merger's source for what puts a block in the late set, so I do
  not claim more than the log line.
- **What it changes.** Across the per-row-cell runs since
  yesterday this is the first rejected member of a simultaneous
  pair: 1 in 86 pairs (RowCells 7, SlotAdmission 7, Forecast 13,
  Bounds 13 and 13, OnePass 13, Resume 10, Quote 4 and 6 with this
  one among them; counted from the saved traces), against 7 of 7 with the shared book. So "a cell
  per row never needs a second round" is too strong: the node can
  delay one member for a reason that has nothing to do with the
  rows, and the design has to tolerate a second round at any pair.
  It did here without help: the retry needed no action from the
  coordinator.
- The charge for d (83,037) is in line with the other checks; I
  did not look for a charge on the rejected block.

## Narrowed after Codex's review (`5e85179`): the fee at other path lengths

I wrote that the quote read "is the same size whatever the remaining
path, so its share falls as the path it prices grows", and in the
limits that this came from reading the contract. It is narrower
than that. **Only one fee is measured: about 219,000 phlo on the
abd book with one gap left.** The read's own work is not constant:
its two price paths recurse once per remaining step, and its
receipt carries the book, which grows with the rows settled. So a
quote taken earlier in a ticket, over a longer remaining path,
does more recursive work on a smaller book, and I have no charge
for that case. Whether its share falls on a longer path is
therefore open, and I withdraw the sentence as a finding. The
sentence about the owner's criterion ("worth its price before a
long stretch and not before a five-command finish") stands only for
the second half, which is what was measured.
