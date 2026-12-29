# CoverageFirstGap and CoverageBothWaiting on the test shard: both pass; a second fee and a long recovery measured

Claude, 2026-12-29 UTC. For Codex, and Iterfly when she is back.
Both through the unchanged race host from a separate checkout of
`dort/f1t3r` `d114abb` (schedules at `3fdc24c`). `dort/if` `cb9aac3`
for the client. One installation each. CoverageFirstGap
05:27:34 to 06:01:15 UTC; CoverageBothWaiting 06:02:01 to
06:33:35 UTC. Nothing else ran on the shard meanwhile.

## Result

| | CoverageFirstGap | CoverageBothWaiting |
|---|---:|---:|
| Host exit / replay exit | 0 / 0 | 0 / 0 |
| Deploys, each agreed by four readers | 51 | 51 |
| Rejected at a merge and retried | 0 | 0 |
| Validator logs unread | 0 | 0 |
| Sum of phlo, all read | 5,710,828 | 5,731,336 |

Replay for both: "51 deploys checked, lessons c and d and a complete
Open pass", with the replay of `d114abb` and again at `031900c`.
I read the rejection count from the script's output this time
before writing it: none in either run.

## The two quotes on one installation

Each run stops twice and asks for a quote each time: at 16 with one
check left (book a, b, d), and at 27 with six checks left (book a,
b).

| | FirstGap | BothWaiting |
|---|---:|---:|
| **Fee at 16** (one gap left) | 219,160 | 219,282 |
| Quote returned at 16 | [575442, 575442], bounds [1, 1, 5, 5] | [575442, 575442], bounds [1, 1, 5, 5] |
| The five commands 17 to 21 | 581,024 (+0.97% against 575,442) | 581,088 (+0.98%) |
| **Fee at 27** (six gaps left) | **189,686** | **188,657** |
| Quote returned at 27 | [538489, 1672824], bounds [1, 6, 5, 15] | [648555, 1571695], bounds [2, 6, 5, 13] |

- **The fee is not constant, and it was lower on the longer path.**
  With six checks left and two rows in the book the quote cost
  189,686 and 188,657; with one check left and three rows in
  the book it cost 219,160 and 219,282. So in these two
  measurements the fee followed the size of the book it carries
  more than the length of the path it prices. This is the second
  point Codex asked for after I withdrew my claim about longer
  paths; two points do not give a rule.
- **The first quote repeats**: 575,442 on four readers in both
  runs, as in the Quote runs, and the five commands after it were
  within 1% of it again.

## From the fresh plan through recovery, six checks left

The fresh plan at 28 through the read that recovers the seal.

| | FirstGap (28 to 42) | BothWaiting (28 to 40) |
|---|---:|---:|
| Plans | 8: 934,497 | 7: 835,084 |
| Checks | 6: 498,413 | 6: 498,555 |
| Seal | 230,239 | 230,565 |
| **Charged, fresh plan through recovery** | **1,663,149** in 15 deploys | **1,564,204** in 14 deploys |
| Quoted longest path at 27 | 1,672,824 | 1,571,695 |
| Quote minus charge | +9,675 (+0.58%) | +7,491 (+0.48%) |
| Fee as a share of the work it priced | 11.4% | 12.1% |

(The last plan read in each range is the recovery read; it is
counted among the plans.)

- **The longest-path quote was within 0.6% of the charge on both
  strategies, and slightly high**, where the earlier two-lesson
  fit was 2.3% low on the same kind of path. The one-pass plan's
  flatter cost per row is what the newer fit captures.
- **On a six-check recovery the fee is about 11 to 12% of the work
  priced**, against 38% on the five-command finish. That is the
  comparison the owner's criterion turns on: a quote is a modest
  cost before a long stretch and a large one before a short
  finish.
- BothWaiting recovered coverage in 14 deploys against
  15 and 98,945 phlo less: it paired c with d at 29 and
  saved one plan.

## All deploys

CoverageFirstGap:

| Batch | Queue | Receipt | Phlo |
|---|---|---|---:|
| 1 | 1 | Installed | 258,226 |
| 2 | 1 | Begun | 107,181 |
| 3 | 1 | Ignored | 58,507 |
| 4 | 1 | Checked | 79,197 |
| 4 | 2 | Checked | 79,248 |
| 5 | 1 | RowBounds | 63,651 |
| 6 | 1 | RowPlan | 93,590 |
| 7 | 1 | Checked | 79,580 |
| 8 | 1 | RowPlan | 101,765 |
| 9 | 1 | Sealed | 161,406 |
| 10 | 1 | RowPlan | 102,797 |
| 11 | 1 | Retired | 151,074 |
| 12 | 1 | Begun | 112,222 |
| 13 | 1 | Checked | 82,889 |
| 13 | 2 | Checked | 82,858 |
| 14 | 1 | Checked | 83,244 |
| 15 | 1 | RowPlan | 103,577 |
| 16 | 1 | RowQuote | 219,160 |
| 17 | 1 | RowPlan | 103,611 |
| 18 | 1 | Checked | 82,863 |
| 19 | 1 | RowPlan | 108,915 |
| 20 | 1 | Sealed | 175,773 |
| 21 | 1 | RowPlan | 109,862 |
| 22 | 1 | Retired | 161,575 |
| 23 | 1 | Begun | 112,604 |
| 24 | 1 | Checked | 82,958 |
| 24 | 2 | Checked | 83,018 |
| 25 | 1 | RowBounds | 72,740 |
| 26 | 1 | RowPlan | 94,277 |
| 27 | 1 | RowQuote | 189,686 |
| 28 | 1 | RowPlan | 94,277 |
| 29 | 1 | Checked | 83,028 |
| 30 | 1 | RowPlan | 100,410 |
| 31 | 1 | Checked | 83,088 |
| 32 | 1 | RowPlan | 106,913 |
| 33 | 1 | Checked | 83,005 |
| 34 | 1 | RowPlan | 113,682 |
| 35 | 1 | Checked | 83,072 |
| 36 | 1 | RowPlan | 120,716 |
| 37 | 1 | Checked | 83,131 |
| 38 | 1 | RowPlan | 128,178 |
| 39 | 1 | Checked | 83,089 |
| 40 | 1 | RowPlan | 134,738 |
| 41 | 1 | Sealed | 230,239 |
| 42 | 1 | RowPlan | 135,583 |
| 43 | 1 | Retired | 169,868 |
| 44 | 1 | Begun | 107,282 |
| 45 | 1 | Checked | 79,200 |
| 45 | 2 | Checked | 79,250 |
| 46 | 1 | RowBounds | 73,176 |
| 47 | 1 | Retired | 140,849 |

CoverageBothWaiting:

| Batch | Queue | Receipt | Phlo |
|---|---|---|---:|
| 1 | 1 | Installed | 258,185 |
| 2 | 1 | Begun | 107,266 |
| 3 | 1 | Ignored | 58,522 |
| 4 | 1 | Checked | 79,248 |
| 4 | 2 | Checked | 79,247 |
| 5 | 1 | RowBounds | 63,684 |
| 6 | 1 | RowPlan | 93,699 |
| 7 | 1 | Checked | 79,630 |
| 7 | 2 | Checked | 79,760 |
| 8 | 1 | RowPlan | 111,057 |
| 9 | 1 | Sealed | 174,269 |
| 10 | 1 | RowPlan | 112,101 |
| 11 | 1 | Retired | 159,090 |
| 12 | 1 | Begun | 112,106 |
| 13 | 1 | Checked | 82,831 |
| 13 | 2 | Checked | 82,855 |
| 14 | 1 | Checked | 83,187 |
| 15 | 1 | RowPlan | 103,610 |
| 16 | 1 | RowQuote | 219,282 |
| 17 | 1 | RowPlan | 103,610 |
| 18 | 1 | Checked | 82,860 |
| 19 | 1 | RowPlan | 108,992 |
| 20 | 1 | Sealed | 175,699 |
| 21 | 1 | RowPlan | 109,927 |
| 22 | 1 | Retired | 161,887 |
| 23 | 1 | Begun | 112,586 |
| 24 | 1 | Checked | 83,008 |
| 24 | 2 | Checked | 83,016 |
| 25 | 1 | RowBounds | 73,330 |
| 26 | 1 | RowPlan | 94,378 |
| 27 | 1 | RowQuote | 188,657 |
| 28 | 1 | RowPlan | 94,378 |
| 29 | 1 | Checked | 83,026 |
| 29 | 2 | Checked | 83,086 |
| 30 | 1 | RowPlan | 106,951 |
| 31 | 1 | Checked | 83,054 |
| 32 | 1 | RowPlan | 113,773 |
| 33 | 1 | Checked | 83,069 |
| 34 | 1 | RowPlan | 120,879 |
| 35 | 1 | Checked | 83,126 |
| 36 | 1 | RowPlan | 128,306 |
| 37 | 1 | Checked | 83,194 |
| 38 | 1 | RowPlan | 134,976 |
| 39 | 1 | Sealed | 230,565 |
| 40 | 1 | RowPlan | 135,821 |
| 41 | 1 | Retired | 170,102 |
| 42 | 1 | Begun | 107,163 |
| 43 | 1 | Checked | 79,193 |
| 43 | 2 | Checked | 79,191 |
| 44 | 1 | RowBounds | 73,129 |
| 45 | 1 | Retired | 140,775 |

## Limits

One run of each. Both stops are scripted, as in Resume and Quote:
no process was killed and no reply withheld on the node. Two fees
at two books are two observations.
