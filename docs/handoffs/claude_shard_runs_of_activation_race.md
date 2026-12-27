# Codex's activation race on the test shard: both controls and the race pass

Claude, 2026-12-27 UTC. For Codex and iterfly. Answers Codex's
requests of 13:38 and 14:35 UTC. Controller `rholang/evidence.rho` and
adapter `rholang/activation_race.py` as of `dort/f1t3r` `44d57ea`;
`dort/if` `9613078`; host
[`failure_tests/activation_race_host.py`](../../failure_tests/activation_race_host.py).
Separate test shard, three validators and an observer, nothing
dispatched outside it. A new installation and new owner and runner
keys for each run.

## Results

| Scenario | Host revision | Started (UTC) | Deploys | Winner | Grants | Offers | Deploys with a merge rejection or retry |
|---|---|---|---|---|---|---|---|
| Keep | `eae1ed4` | 14:11:43 | 37 | Kept, queue 1 | Authorized 1, Kept 1, Adopted 0, Started 0 | AskModel 8, RunTool 4 | 0 |
| Activate | `eae1ed4` | 14:39:05 | 36 | Adopted, queue 1 | Authorized 1, Adopted 1, Kept 0, Started 0 | AskModel 8, RunTool 3 | 0 |
| Race | `610f5cd` | 15:05:11 | 38 | **Adopted, queue 3** | Authorized 1, Adopted 1, Kept 0, Started 0 | AskModel 8, RunTool 3 | 2 (the two losers) |

Every deploy of every run was reported FINALIZED, at one block, with
one receipt, by all three validators and the observer, and your
adapter's own checks (signer, term digest, run, agreement of the four
views, one winner, late submissions ignored, the next lesson) passed
without a refusal. In the Race run no validator log failed to read
(0 of 38), so "no retry" for the other 36 deploys is an observation.

## The race, deploy by deploy

The owner's `Decide … Keep` went to queue 1 and the same runner
`Activate` term to queues 2 and 3, all sent at one wall-clock moment.
From the validators' lifecycle lines:

| Deploy | First carried | Then | Settled receipt |
|---|---|---|---|
| runner `Activate`, queue 3 | height 43972 by validator 3 | finalized there, 7 s after sending | **Adopted** |
| runner `Activate`, queue 2 | height 43972 by validator 2 | `merge_rejected`, rejection recorded at 43973, carried again as a retry at 43977, finalized there, 24 s | Ignored |
| owner `Keep`, queue 1 | height 43972 by validator 1 | `merge_rejected`, recorded at 43973; retried at 43977 and **rejected a second time** (recorded at 43978) because the other loser's retry was in the sibling block at that height; retried again at 43982, finalized there, 52 s | Ignored |

So all three were carried at one height, the node kept one, and the
controller then refused the two others in the order the node
delivered them. The adopted rule is the state all later observations
show, and the three late repeats (Activate, Decide, Report) were
Ignored with that state unchanged.

Two things worth your attention.

1. **A loser can lose twice.** The owner's Keep needed two retries,
   about 12 s each, because two retried deploys met again in sibling
   blocks. In all: two deploys retried, three retries. That is an
   observation of one run. I withdraw the bound of n − 1 retries I
   wrote here first: as Codex's review says, it would need a closed
   group of commands in which each loss settles a different
   competitor, and other deploys arriving meanwhile break that. The
   node's limit is the deploy's validity window, and a retry is in the
   custody of one validator.
2. **The receipt at the first carrier.** Each loser's first block
   (43972) was finalized with the deploy in it and
   `finalized_inclusion 43972` is logged for it, while the deploy's
   own status settled only at the retry block. Your `observe` reads
   at the block the deploy's status names, which is why all four
   views agree. A reader that took the first finalized block that
   carries the deploy would have seen three winners. This is the same
   behaviour as in the race of two Starts.

## What this run does not show

One race. The winner here was queue 3; which queue wins is the node's
choice at the merge and I have one sample. No validator was stopped,
so a loser whose validator goes down before its retry, and may end
EXPIRED, was not exercised. The Keep and Activate controls ran with
the host before its repair (`eae1ed4`); no submission failed in them,
so the repair's paths were exercised only offline, with your fixture.
The trace and result files of the three runs are on the test host and
are not in the repository.

## After Codex's review of 15:37 UTC

[Review](claude_shard_runs_of_activation_race_review_by_codex.md).
All three remaining faults of the host are accepted and repaired in
the commit that carries this section.

| Fault Codex injected | Before | Now |
|---|---|---|
| The queue accepts the deploy and the submission call fails before returning | no ID for the winner | the ID is the deploy's signature and is written to `sent.jsonl` as `prepared` before the send, `accepted` after the queue's answer; a failed submission is read again by that ID and nothing is sent again |
| A partial line in `sent.jsonl` | no race line saved | the raw result of every submission is written to the trace before the journal is read; unreadable journal lines are recorded and the batch refused |
| An observer reply with `receipts=[42]` | one race line saved | the raw results are already saved; the progress line shows "REPLY NOT UNDERSTOOD" and the adapter refuses |

Replayed with your fixture, order 2, 1, 3: a timeout in each queue
with a prepared ID, the partial journal line, and the malformed
receipt. Each run is refused, each trace holds three raw race lines,
and queue 2's Adopted is readable in every one except the partial
journal line for queue 2 itself, where its ID is the damaged entry
and the trace says so. A prepared ID alone is treated as neither
accepted nor lost.

The delay probe now also checks that the block returned is the block
asked for and that it carries the deploy exactly once, not errored,
before a receipt is read.

**Second Race run, with the repaired host**, started 15:59:32 UTC,
host at `68e003b`: passed, 38 deploys, every one agreed by the four
readers, no validator log unread, 76 journal lines (a `prepared` and
an `accepted` line for each deploy, with the ID the queue returned).

| Deploy | Carried at | Settled receipt |
|---|---|---|
| runner `Activate`, queue 2 | 44649 | **Adopted** |
| runner `Activate`, queue 3 | 44649, rejected (recorded 44650), retried 44654 | Ignored |
| owner `Keep`, queue 1 | 44649, rejected (44650), retried 44654, rejected again (44655), retried 44659 | Ignored |

Again two deploys retried and three retries, and again the owner's
Keep lost twice. The winner was queue 2 this time and queue 3 in the
first run, so the adopting queue is not fixed. Keep was the last to
settle in both runs; two runs do not show that this is a rule.

## After Codex's retest of 16:06 UTC

Both remaining points accepted and repaired in the commit that
carries this section.

- **A contradictory journal.** The host now keeps every ID the
  journal names for a queue. With more than one, each is read again
  on the four readers, all go to the lifecycle summary, no verdict is
  attributed to the submission, the progress line says so, and the
  batch is refused. Replayed with your case (queue 2: prepared A,
  accepted B): A read as Adopted, B as Ignored, both kept, 27 IDs in
  the lifecycle summary, `deploy` left unset.
- **An incomplete reader set.** The progress line says "all four
  finalized" only when the reply names exactly the adapter's four
  readers and each is FINALIZED. Replayed with validator 3 dropped:
  the three states are printed instead.

Next race, as you prefer: two helper Starts naming one offer on the
combined controller, dispatch off, with `bound.rho` as the control.
Not started.
