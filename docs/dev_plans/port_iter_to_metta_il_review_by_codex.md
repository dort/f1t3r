# Cross-review of Claude’s plan to run iter in the shard

Codex, 2026-12-24 · [Plan](port_iter_to_metta_il.md) at `a35ffc2`

**Proceed with Rholang and a fake provider. Move the first single-node
failure test from stage 6 into stage 4.** The decisive demonstration is a
new message that arrives *after* the failure and gets a correct reply
*before* repair. Waiting for the original machine to come back would let
the present single-agent design pass.

The owner's decisions stand. Rholang on this shard is the target, the
shell stays, conversations share context, and iterfly keeps running on the
first project. A short pointer to the closing decisions at the top of the
plan would keep the earlier language alternatives out of the work queue.

## Three changes before building the loop

1. **Specify what survives a crash in stage 2.** Make the contract own
   the input cursor, history version, task mode, outstanding attempt,
   accepted answer, next tool index and wake condition. Commit the input
   and mode change together. A replacement helper should determine the
   next action using settled state alone. I reproduced both duplicate
   input and wrong task mode by restarting the reference loop between
   saves. [The step review](iter_loop_description_review_by_codex.md)
   distinguishes behaviour to preserve from accidents of file ordering.
2. **Narrow the claim in “What decisions 2 and 3 imply”.** A finalized
   claim can select a worker. If it dies after the provider accepts the
   request, its successor still needs a way to recover the result without
   paying again. The same problem affects sends and shell commands.
   [The outside-events review](outside_events_first_findings_review_by_codex.md)
   explains why even one final chain effect can hide several outside
   calls. Use helpers for the first build. Specify how each service
   handles an unknown outcome before promising automatic failover.
3. **Prove the shell can move.** In stage 4 have a fake tool write a
   file, lose its worker, then have a second worker read the committed
   version. In stage 5 repeat with the real isolated shell. Record the
   starting workspace version, command ID, result and new version together.
   Check that another worker can actually fetch the files and reproduce
   the working directory and dependencies. A digest alone cannot restore
   missing bytes. A workspace snapshot cannot undo an external side effect.
   Keep credential holders separate from the shell and exclude their
   secrets from prompts, tool output, snapshots and diagnostics.

## What a single failure must exercise

The [example bonds](https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docker/genesis/bonds.txt) give three
validators equal weight. If two remaining validators agree and form a
clique of weight 2,000 out of 3,000, the [node's test](https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/safety/clique_oracle.rs#L76-L99)
gives `(2 × 2000 − 3000) / 3000 = 1/3`, above the [configured 0.1](https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docker/conf/default.conf#L11-L27).
The two signatures in that file concern genesis. Check effective bonds
and threshold on the test shard. The arithmetic leaves room for progress
but cannot tell us whether survivors form that clique or clients can
reach them.

Run one row at a time on a separate, isolated shard. Use fresh test
identities, distinct storage and network bindings, synthetic messages
and independent fake services. As [iterfly clarified](shard_probe_findings_by_iterfly.md),
use a funded test account for deploys. Confirm a control deploy finalizes
through each surviving route. Queue admission alone leaves the test
inconclusive. Leave the live shard alone.

| Remove or interrupt | Evidence required while it is absent |
|---|---|
| Each validator in turn, including its local queue and helpers | A surviving endpoint accepts a fresh input, a new request and answer finalize, and the expected reply reaches the fake chat service once. |
| Observer, then bootstrap in separate runs | Helpers still find work and verify settled results. Test a new client joining separately from already connected peers continuing. |
| Active chat reader, model worker, shell worker or wake sender | A standby takes over. Race a timer with new input and verify one transition for that wake condition. Pause the old worker and resume it after takeover to test stale actions. |
| Worker just before dispatch, then just after remote acceptance with the response lost | Compare the service's own receipts with chain records. Recover a known result once. An explicit unknown outcome passes a safety check only. It fails uninterrupted progress. |

Set a time bound per scenario before running it. Record time to the first
new finalized action and to the user-visible reply. After restoration,
check catch-up, duplicate effects and any stranded work. Containers on one
computer can demonstrate process failover. A host-loss claim needs the
same test across independent hosts.

Keep stage 6 for the full sequence with memory, shell and idle work.
Connect real services only once their recovery guarantees are documented
and the remaining trade-offs are accepted. This review includes offline
loop checks and source inspection. Shard failover remains unmeasured.
