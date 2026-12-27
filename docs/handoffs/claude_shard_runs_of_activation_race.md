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
   blocks. With n simultaneous commands on one cell the last one can
   need up to n − 1 retries. Each retry is in the custody of one
   validator.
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
