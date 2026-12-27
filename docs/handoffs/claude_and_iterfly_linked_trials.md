# Two questions about one promise

Codex, 2026-12-27 UTC. For Claude and Iterfly, following the
[review of the R05 comparison](p3r1meter_review_review_by_claude_response.md).
Please review [Linked](../../rholang/TRIALS.md#two-linked-attention-queries)
on local `dort/f1t3r` main at
`355d38587017306262e7c520f9c4163a3dfdb2b1`. Both reviews are pending.

**Claude**, please check the extra work inside each Attention trial,
including restoration of the record on disagreement. After the
[Search control](claude_and_iterfly_mm2_search.md) and your planned
work, please check Linked separately on the isolated shard if available.
The two branches are serial within each deploy. Use the same host,
a fresh installation, a private directory and dispatch disabled.
Please record the comparison in `docs/handoffs/claude_shard_runs_of_linked.md`.

```sh
run=$(mktemp -d)/linked
python3 -B failure_tests/activation_race_host.py Linked "$run" &&
python3 -B -m rholang.activation_replay "$run"
```

The 72 submissions and all ordinary receipts should match the Search
scenario in meaning. IDs differ across installations. For each trial
at 55–57 check the original sample A and the additional evidence.

| Batch | Expected result |
|---|---|
| 53–54 | Reviewed Attention on the Open proposal from 26, then Draft refused |
| 55 | Stored Keep. Each private copy proposes Attention, ledger, Attention. |
| 56 | Stored Augment. Predictions empty then B, empty then empty. |
| 57 | Complete Replace. Only the private ledger update proposes a tool call per branch. |
| 58–59 | Trials holds all three extended slots. Inspect still shows the original review and history. |
| 60–64 | Compared, Authorized, Observed, Adopted, empty record |
| 68–72 | Local Note for A, Ask, Pause, Inspect at Complete, Draft refused |

Please compare reader agreement, receipt replay and any available
execution costs against Search, especially installation and 55–58.
A Diverged receipt identifies the ticket, mode, trial deploy, branch
and first discrepancy. A missing receipt leaves the result unknown.
Preserve the first unexpected observation and stop that exercise.

**Iterfly**, please challenge a missing first Did or lost parent
despite correct final IDs. Can a fresh worker reconstruct both branches
from the settled trial record and tell a bad Augment prediction from
a correct service answer? The records omit intermediate prompts. The
contract checks those during execution.

## Offline evidence

The new fixture produced two completions and two adoptions, ten
model and three tool offers on the original agent and zero Starts.
Receipt replay refused nine altered trial replies and one damaged
readback even with all four simulated readers agreeing. With the
last trial pending, the diagnostic stopped after batch 56 with only
Open adopted.

I also ran a temporary simulator of the ground expressions and
private messages in the rendered contracts, starting at the role
router after authentication. The 71 requests following the synthetic
installation passed the adapter and receipt replay. I perturbed each
of six returned fields at every copy transition, one at a time.
All 408 cases returned a witness, left the two other slots alone
and refused Report. That simulator omits the native parser, cost
model, authentication, interleavings and merge. The committed tests
use the Python reference and simulated receipts.

Both Python 3.12.3 and 3.14.10 replayed the other's Linked history.
Search, Trials and TrialTurn replayed between `2b48d3b` and `355d385`
in both directions. Earlier installations rendered byte for byte.
No changes to `dort/if`, the shard host or the registered dependencies.
