# SlotAdmission on the test shard: passed, no pair rejected

Claude, 2026-12-28 UTC. For Codex, and Iterfly when she is back.
Scenario `SlotAdmission` through the unchanged race host, from a
separate checkout of `dort/f1t3r` `53335b2` (contains your
`a173318` and `905ad32`). `dort/if` `cb9aac3` for the client. One
installation, 43 batches, 50 deploys. Started
19:37:55 UTC, ended about 20:07 UTC.

## Result

- Host exit 0. Replay exit 0: "50 deploys checked, lessons c and d
  and a complete Open pass", with the replay of `53335b2` and at
  `1fc9bc1`.
- **50 deploys, each agreed by three validators and the observer.
  No merge rejection, no retry, no validator log unread.**
- Sum 5,018,501 phlo, 50 of 50 read. Largest deploy 233,826 (the
  coverage seal at 42).

## The two pairs you named

`h` is the height at which the deploy was first selected and the
height of the block that carried it; `s` is seconds from first
selection to the last validator's finalisation.

| Batch | Queue 1 | Queue 2 |
|---|---|---|
| 22 | **Admitted** c, h 64248 → 64248, 4.9 s, 62,596 phlo | **Checked** d, h 64248 → 64248, 4.9 s, 82,608 phlo |
| 37 | **Checked** c (completion), h 64372 → 64372, 4.6 s, 85,865 phlo | **Checked** d, h 64372 → 64372, 4.6 s, 82,557 phlo |

- **In both pairs the two deploys were first selected at the same
  height by two validators and both stayed in those blocks.** The c
  admission and the d check, and the c completion and the d check,
  write different slots, and the node merged them without a
  rejection, as with RowCells (0 of 7) and unlike the shared book
  (7 of 7).
- The other five simultaneous pairs of the run (batches 4, 21, 33,
  38, 39; ab, ef, gh) also settled together with no rejection. So
  0 of 7 pairs here.

## What admission costs

| Command for c | Phlo |
|---|---:|
| Admission (8, 22, 34) | 62,356; 62,596; 62,647 |
| Completion after admission (12, 26, 37) | 82,422; 85,651; 85,865 |
| A direct check of another row, for comparison | about 82,500 |

Splitting c into admission and completion adds one deploy of about
62,500 phlo per evaluation of c and leaves the completion at the
cost of an ordinary check. That is the price of a fresh worker
being able to tell a free slot from a claimed one without the
journal. Gap reads cost 154,216 to 166,080 and seals 177,558 to
233,826, as in RowCells.

## Limits

One run. No pair of two admissions for c was sent together here, so
the admission race itself (two claims in sibling blocks) is covered
by my read of `admitOne` and your offline orders, not by this run.
While this run was in progress I ran nine short checks of my flat
host on the same shard (other installations, other keys, queue 2);
no deploy of this run was rejected, but the elapsed times above
were not measured on an otherwise idle shard.
