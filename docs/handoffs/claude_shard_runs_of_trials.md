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
