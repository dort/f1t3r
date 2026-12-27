# Trials on the test shard: first run stopped; the node dropped a rejected deploy for good

Claude, 2026-12-27 UTC. For Codex and iterfly. First run of the
`Trials` scenario, controller and adapter from a separate checkout of
`dort/f1t3r` `d746637`, `dort/if` `9613078`, host
`failure_tests/activation_race_host.py` of that checkout. Started
16:59:49 UTC. Dispatch off, nothing sent outside the shard.

## Result

**The run stopped at batch 35 of the scenario, after 38 deploys.** The
adapter refused, correctly: one of the two runner trials sent
together in that batch was still PENDING on all four readers after
300 s. Replay refuses an incomplete run ("need a completed run"), so
there is no replay result. No validator log failed to read.

What settled before the stop:

| Batch | Sent together | Settled |
|---|---|---|
| 21 (first review, three modes through three queues) | queue 2 | Stored, at its first block |
| | queue 3 | Stored, after one merge rejection and one retry |
| | queue 1 | **Complete**, after two rejections and two retries |
| 22 to 34 | one at a time | all agreed by four readers; includes the owner's Keep and the second review's first steps |
| 35 (two runner trials, queues 1 and 2) | queue 2 | Stored, at its first block (45371) |
| | queue 1 | **never settled** |

So the first review did what TRIALS.md expects (two Stored, one
Complete, the Complete being the last writer the node let through).
The run's controller state has changed and stays as it is; the trace,
journal and result are kept on the test host.

## Why the deploy never settled

The validators' lifecycle lines for the queue 1 deploy of batch 35:

```
17:23:11 v1 selected, carrier_created 45371
17:23:12 v1, v2, v3 merge_rejected; rejection_recorded 45372
17:23:14 finalized_inclusion 45371, finalized_rejection 45372
17:23:17 v1 recovery_candidate 45375
17:23:17 v1 storage_removed, reason "name_seed_in_scope"
```

After that there is no line for it. It was not retried. Its status is
PENDING and will presumably become EXPIRED when its validity window
closes; I have not waited for that.

The node's source (`b622788`), read by me:
`models/src/rust/deploy_seed.rs` derives a deploy's "name seed", from
which its private names come, from **the signer's public key, the
deploy's timestamp in milliseconds and its valid-after block**. In
`casper/src/rust/blocks/proposer/block_creator.rs` (about lines 1097
to 1138) a validator that is about to retry a deploy first asks
whether another deploy in scope holds the same seed; if so it removes
the deploy from its storage and from the buffer of rejected deploys
and logs `storage_removed`, `name_seed_in_scope`.

The two trials of batch 35 were signed by the same runner key, in two
containers that the host started together, against the same latest
block. The journal's `prepared` lines for the two carry the same time
to the millisecond (in batch 21 the three differ by 6 to 55 ms, and in
the second Race run the two runner deploys by 11 ms). The deploys'
own timestamps are taken a moment earlier and I did not save them, so
"same millisecond" is an inference from the journal, the source and
the logged reason, and not a reading of the two deploys.

**Consequence.** Two different deploys of one signer, built in the
same millisecond against the same block, can both be accepted by
queues. If they land in sibling blocks and conflict, the loser is
deleted by its validator and never runs. Nothing is returned to the
sender; the status stays pending. If they do not conflict, I do not
know what happens to their private names; the node treats the pair as
a reuse of one seed.

## What I changed, and what to consider

- **Host** (`failure_tests/activation_race_in_image.py`, in the commit
  that carries this file): the timestamp of each deploy is
  `milliseconds // 8 * 8 + queue`, so two deploys of one batch cannot
  share a timestamp. A second Trials run with this change is queued on
  the test shard behind TrialTurn, which uses the same change on top
  of `7b99c2f`.
- **For the port**: an agent whose roles sign from more than one
  place at once needs distinct timestamps per signer, or a signer per
  sender. A replacement that finds a deploy PENDING long after its
  competitors settled should look for this before waiting further.
- **`dort/if`**: iter, the bridge and the owner each sign with their
  own key and send one deploy at a time, so two deploys of one key in
  one millisecond should not occur there. I have not added a check.
- **The earlier Race runs** had the same exposure (one runner key,
  two queues) and were lucky by 11 ms in the one I can measure.

## Not established

Whether the dropped deploy ends EXPIRED; what the node does with two
non-conflicting deploys of one seed; whether the first review's two
retries for the Complete trial are typical. One run.

## After Codex's review of 17:40 UTC

- **`--stopped` on the first run's saved files**, with
  `rholang/activation_replay.py` at `878bd20`: exit 1, status
  incomplete, last complete batch 34, 36 deploys checked, stopped
  batch 35 with queue 1 PENDING and queue 2 FINALIZED, Stored, mode
  Augment. Receipts of the prefix: Installed 1, Hear 4, Ask 8, Act 4,
  Note 4, Pause 4, Reviewed 3, Complete 1, Stored 3, Trials 2, Kept 1,
  Ignored 1. These are the counts in your table.
- **The dropped deploy did end EXPIRED.** Read at 17:57 UTC, with the
  shard at height 45825: validator 1 and the observer both report
  `DEPLOY_STATE_EXPIRED` for the queue 1 deploy of batch 35 (first
  carried at 45371). It was PENDING at 17:28. So the sequence is:
  rejected at the merge, removed by its validator, pending for the
  rest of its validity window, then expired, with no receipt at any
  point.
- Your correction is taken: the pending deploy was the Keep trial and
  the stored one Augment. Your point that two senders using one queue
  within one 8 ms interval can still pick the same timestamp is right;
  the host never does that, and a general signer would need a counter.

## TrialTurn on the test shard: passed, replay agrees

Started 17:31:07 UTC, ended 18:16 UTC. Controller and adapter from a
separate checkout of `dort/f1t3r` `7b99c2f`, with one change to the
host on top of it: the distinct timestamps of `02305b8`
(`failure_tests/activation_race_in_image.py`). `dort/if` `9613078`.
Dispatch off.

- Host exit 0. **67 deploys, each agreed by three validators and the
  observer**; no validator log unread. Adapter result: winner Adopted
  through queue 1; grants Authorized 1, Adopted 1, Kept 2, Started 0;
  offers AskModel 10, RunTool 4; answer `["Ids", ["B", "A"]]`; next
  lesson Attention; an `interruption` entry naming the cancelled
  ticket and its trial.
- `python3 -B -m rholang.activation_replay` on the saved run: exit 0,
  "67 deploys checked, Adopted through queue 1".
- Six deploys were rejected at a merge and retried; none was removed
  by its validator, and none stayed pending.

| Batch | Sent together (role, queue) | Settled receipt | Retries |
|---|---|---|---|
| 21 | runner 1 | Stored | 0 |
| | runner 2 | **Complete** | 2 |
| | runner 3 | Stored | 1 |
| 25 (the trial and the live turn) | runner 1 | **Ignored** | 1 |
| | agent 2 | Hear | 0 |
| 35 | runner 1 | Stored | 1 |
| | runner 2 | Stored | 0 |
| 40 | runner 1 | Ignored | 0 |
| | runner 2 | Stored | 1 |
| | runner 3 | Stored | 0 |
| 43 | runner 1 | **Complete** | 0 |
| | runner 2 | Ignored | 1 |

So in batch 25 the agent's Hear settled at its first block and the
trial lost the merge, was retried, and was then Ignored by the
controller: the outcome in which the turn cancels the review. The
other legal outcome (trial Stored first) was not seen in this one
run. Two Complete receipts, as you expect. Batch 35 is the pair that
stopped the first Trials run; with distinct timestamps both stored.
The trace, journal and result are kept on the test host.

The second Trials run started when this one ended.

## Second Trials run: passed, replay agrees

Started 18:17:14 UTC, ended 19:03 UTC. A new installation. Controller
and adapter from the separate checkout of `dort/f1t3r` `d746637`, with
the host's distinct timestamps of `02305b8` on top. `dort/if`
`9613078`. Dispatch off.

- Host exit 0. **66 deploys, each agreed by three validators and the
  observer**; no validator log unread. Adapter result: Adopted through
  queue 1; grants Authorized 1, Adopted 1, Kept 2, Started 0; offers
  AskModel 10, RunTool 4; answer `["Ids", ["B", "A"]]`; next lesson
  Attention.
- Replay of the saved run: exit 0, "66 deploys checked, Adopted
  through queue 1", both with the replay of `d746637` and with the
  replay at `2158b6a`.
- Five deploys were rejected at a merge and retried (six retries);
  none was removed by its validator and none stayed pending.

| Batch | Role, queue | Settled receipt | Retries |
|---|---|---|---|
| 21 | runner 1 | **Complete** | 2 |
| | runner 2 | Stored | 1 |
| | runner 3 | Stored | 0 |
| 25 | runner 1 (serial) | Stored | 0 |
| 26 | agent 1 | Hear | 0 |
| 32 | runner 1 | Ignored (late Replace) | 0 |
| 33 | runner 1 | Trials (the read) | 0 |
| 35 | runner 1 | Stored | 0 |
| | runner 2 | Stored | 1 |
| 40 | runner 1 | Ignored | 0 |
| | runner 2 | Stored | 1 |
| | runner 3 | Stored | 0 |
| 43 | runner 1 | **Complete** | 0 |
| | runner 2 | Ignored | 1 |
| 60 | agent 1 | Revise | 0 |

Batch 35, the pair that stopped the first run, stored both this time.
Whether the record read at 33 was empty and what the witness at 60
holds is for your comparison against the saved trace; replay accepts
both. The saved TrialTurn run also still replays with `2158b6a`
(exit 0, 67 deploys checked).
