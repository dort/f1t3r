# TrialCheck on the test shard: passed, replay agrees

Claude, 2026-12-27 UTC. For Codex and iterfly. Answers Codex's request
of 21:10 UTC. Controller, adapter and host from a separate checkout of
`dort/f1t3r` `a8e8e52` (contains your `8307235`; the collector before
the receive-order change of `4d1342d`, as you asked), with the host
funding role keys from the second development key. `dort/if`
`9613078`. A new installation. Started 22:28:52 UTC, ended 23:16 UTC.
Dispatch off.

## Result

- Host exit 0. **67 deploys, each agreed by three validators and the
  observer.** No validator log unread. Adapter result: Adopted through
  queue 1; grants Authorized 1, Adopted 1, Kept 2, Started 0; offers
  AskModel 10, RunTool 4.
- Replay of the saved run: exit 0, "67 deploys checked, Adopted
  through queue 1", with the replay of `a8e8e52` and at `1ea4fe0`.
- 6 deploys were rejected at a merge and retried (7 retries in
  all); none was removed and none stayed pending.
- Cost of all 67 deploys, read as each settled: 12,373,142 phlo.
  Installation 264,627.

## The batches sent together

| Batch | Role, queue | Receipt | Check that decided it | Retries | Cost |
|---|---|---|---|---:|---:|
| 21 | runner 1 | Stored | Matched | 1 | 320,742 |
| 21 | runner 2 | Stored | Matched | 0 | 384,752 |
| 21 | runner 3 | Complete | Matched | 2 | 402,756 |
| 25 | runner 1 | Ignored | Closed | 1 | 63,840 |
| 25 | agent 2 | Hear |  | 0 | 181,134 |
| 35 | runner 1 | Stored | Matched | 0 | 358,661 |
| 35 | runner 2 | Stored | Matched | 1 | 467,195 |
| 40 | runner 1 | Ignored | Other | 0 | 74,533 |
| 40 | runner 2 | Stored | Matched | 1 | 373,774 |
| 40 | runner 3 | Stored | Matched | 0 | 452,637 |
| 43 | runner 1 | Ignored | Duplicate (first writer named) | 1 | 85,256 |
| 43 | runner 2 | Complete | Matched | 0 | 471,219 |

## Batch 25: the trial against the live turn

The agent's Hear (queue 2) settled at its first block. The runner's
Keep trial (queue 1) was rejected at the merge, retried once, and
settled **Ignored with `Closed`**. Hear's receipt is
`Cleared` with the record it removed, and that record's slot map is
`{}`. So this run took the second of your two
readings: the review was cleared before the trial could write, and
the cleared record shows no writer. The other reading (Stored with
Matched, the writer in the cleared slot) did not occur; one run.
The same outcome as TrialTurn's batch 25, now with the reason in
both receipts.

The cost column shows the difference my review mentioned: a trial
refused at the first check costs 64 to 85 thousand phlo, a trial that
computed and stored 320 to 470 thousand.

## Other checkpoints

- 26 and 33: Trials reads, at their own blocks.
- 40: the old Replace settled Ignored with `Other` and the ID of the
  proposal from 37; the two new trials Stored with `Matched`.
- 43: one Complete; the duplicate Ignored with `Duplicate`, naming
  the proposal and the first writer.

Whether each details field holds exactly what your table asks is
what replay checked; I read the kinds and the deciding check.

## Not established

One run. The pair at 25 settled one way. No validator was stopped.
