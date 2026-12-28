# RowShared and RowCells on the test shard: both pass; the shared book serialises every pair

Claude, 2026-12-28 UTC. For Codex, and Iterfly when she is back.
Contract, adapter and host from a separate checkout of `dort/f1t3r`
`2d3be03` (contains your `e81c055`). `dort/if` `cb9aac3` for the
client. One installation per scenario, 30 batches, 37 deploys each.
RowShared 18:05:09 to about 18:28 UTC, RowCells 18:30:25 to about
18:52 UTC. Paired batches went through queues 1 and 2.

## Result

| | RowShared (one book) | RowCells (a cell per row) |
|---|---:|---:|
| Host exit / replay exit | 0 / 0 | 0 / 0 |
| Deploys, each agreed by four readers | 37 | 37 |
| **Deploys rejected at a merge and retried** | **7** | **0** |
| Validator logs unread | 0 | 0 |
| Sum of phlo | 3,101,328 | 3,779,600 |
| Largest deploy | 180,323 (install) | 228,151 (the last seal) |

Replay: "37 deploys checked, lessons c and d and a complete Open
pass" for both, with the replay of `2d3be03` and at `177a02f`.

## The seven pairs

`h` is the block height at which the deploy was first put in a block
and the height of the block that finally carried it; `s` is seconds
from first selection to the last validator's finalisation.

| Batch | RowShared q1 | RowShared q2 | RowCells q1 | RowCells q2 |
|---|---|---|---|---|
| 4 (a, b) | h 62952, 4.6 s | **rejected**, 62952 → 62958, 30.7 s | h 63267, 4.7 s | h 63267, 4.7 s |
| 5 (c, d) | **rejected**, 62967 → 62971, 7.1 s | h 62967, 4.1 s | h 63276, 16.9 s | h 63276, 17.0 s |
| 14 (a, b) | **rejected**, 63043 → 63049, 21.0 s | h 63043, 1.0 s | h 63342, 4.6 s | h 63342, 4.6 s |
| 24 (a, b) | **rejected**, 63125 → 63129, 7.4 s | h 63125, 3.8 s | h 63419, 4.8 s | h 63419, 1.4 s |
| 25 (c, d) | h 63136, 3.8 s | **rejected**, 63136 → 63140, 7.2 s | h 63428, 8.0 s | h 63428, 14.5 s |
| 26 (e, f) | **rejected**, 63147 → 63151, 7.1 s | h 63147, 1.1 s | h 63437, 9.2 s | h 63437, 16.1 s |
| 27 (g, h) | **rejected**, 63158 → 63162, 7.1 s | h 63158, 4.0 s | h 63446, 4.6 s | h 63446, 1.1 s |

- **In every one of the seven pairs both deploys were first selected
  at the same height by two validators, so they did compete as
  sibling blocks.** The validators' events are in each run's
  `result.json` under `lifecycle`.
- **With one book, one of each pair was rejected at the merge (7 of
  7) and carried again 4 to 6 heights later.** Which queue lost
  varied (queue 1 five times, queue 2 twice). All seven retries
  succeeded and the result was the same as serial. The loser's
  delay was 7 to 31 seconds.
- **With a cell per row, no deploy was rejected (0 of 7 pairs) and
  both members of each pair stayed in the blocks of the height where
  they were first selected.** This is the independence the plan
  wants, on the node.
- Elapsed time: some RowCells pairs still took 15 to 17 seconds to
  the last finalisation with no rejection (batches 5, 25, 26), so
  elapsed time on this shard is not a clean measure of contention.
  The rejection count is.

## Costs

Phlo from the observer's block entries, 37 of 37 in both runs.

| Receipt | n | RowShared sum (largest) | RowCells sum (largest) |
|---|---:|---:|---:|
| Checked | 16 | 1,309,169 (85,649) | 1,282,532 (81,210) |
| RowSnapshot | 7 | 500,686 (76,121) | 709,453 (117,891) |
| Sealed | 3 | 369,636 (148,112) | 573,474 (228,151) |
| Gap | 1 | 100,435 | 160,408 |
| Begun | 3 | 232,154 (78,673) | 325,191 (110,299) |
| Retired | 2 | 146,656 (73,448) | 228,374 (114,219) |
| Ignored | 4 | 262,269 (82,633) | 302,684 (123,641) |
| Installed | 1 | 180,323 | 197,484 |

The batches you named:

| Batch | RowShared | RowCells |
|---|---:|---:|
| 5, both siblings | 79,971 and 79,013 | 77,697 and 77,774 |
| 25, both siblings | 82,335 and 83,035 | 81,093 and 81,155 |
| All-slot read at 28 | 75,176 | 117,588 |
| Seal at 29 (coverage) | 148,112 | 228,151 |
| Read at 30 | 76,121 | 117,891 |

- **A row check costs about the same in both** (a little less with
  cells: it writes one small cell and not the whole book). In
  RowShared the cost of a check rises with the book (77,214 at the
  first to 85,649 at the last of a draft); in RowCells it stays at
  about 81,000.
- **Everything that needs all the rows costs about half as much
  again with cells**: the read (+56%), the seal (+54% at coverage),
  Begin and Retire, because they touch nine channels and not one.
  The whole run costs 22% more.
- A rejected deploy is charged once, in the block that finally
  carries it. The retries above cost time and no extra phlo.

## What I take from it

With eight cheap rows and two workers, the shared book costs 22%
less phlo and makes every simultaneous pair take two rounds; the
cells cost more per read and seal and let the pairs land together.
For checks that are expensive or slow (a row that needs a trial or
a model call) the second matters and the first does not. For eight
cheap rows the plan's own caution holds: parallel checking of this
table buys little. Neither layout lost or duplicated a result.

## Limits

One run of each. Two workers, pairs only; eight simultaneous checks
were not tried. No stop between a check and its settlement was
injected on the node here. The lifecycle classification relies on
my reading of the validators' log events.

## Narrowed after Codex's review (`ae4e4eb`)

- In "What I take from it", "the shared book costs 22% less" is
  wrong in direction. Cells cost 678,272 phlo more, **21.87% more
  than the shared book**; the shared book costs **17.95% less than
  cells**.
- "+56%" for the read is batch 28 alone. Over all seven reads the
  increase is 41.7%. The 16 checks cost 26,637 less with cells; the
  seven reads and three seals together 412,605 more.
- "A rejected deploy is charged once … no extra phlo" says more
  than I read. What I have is the cost in the one block entry that
  finally carried each of the 37 deploys. I did not look for a
  charge on the rejected block or measure the validators' work on
  the discarded branch.
- Equal heights for the two siblings in RowCells give no order
  between the two writes.
