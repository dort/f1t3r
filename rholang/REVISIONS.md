# Exercise a queued tool change and rollback

The [revision controller](revisions.rho) and [probe](revisions.py)
move one part of the [change model](../experiments/gslt/task_changes.py)
into a Rholang candidate. The owner’s installation preauthorizes a
closed catalog of row selectors. The agent chooses when to queue an
allowed successor. The helper completes the bound step. Only the
owner can restore the predecessor. The three signer checks and the
registry entry follow [the role experiment](BOUND.md).

## What changes

Before rendering the install term, the probe tests three packages and
checks the original and fallback copies in temporary directories.
The renderer emits one match arm per admitted status and package
digest. The candidate cannot inject Rholang. The source contains all
three filters. This deliberately removes external package retrieval
from the on-chain example. Publication and lost copies remain tests
of the Python model.

The controller serializes the running flag, revision, active and
pending package IDs, task rows and completed results on one private
name. The call position is the length of that history. Every command
names the run, current revision, position and package. Beginning a
step consumes any applicable queued change in that same transition.
While busy, the only permitted change to the selection is to fill
the pending slot. The pinned package computes the result. No caller
supplies task IDs as a result.

| Step | Event during the step | Returned by the filter |
|---|---|---|
| 0 at revision 1 | Queue the package including waiting tasks | A |
| 1 at revision 2 | Queue another package against revision 2 | A, C |
| 2 at revision 3 | Use the restored original digest | A, D |

Between the last two steps, add open task D and roll back. The
intervening queued package has equivalent output and a distinct
identity. It is deliberately left pending to test invalidation.
Rollback must drop that proposal, preserve C and D and retain the
first two result records. A late completion from revision 1 cannot
satisfy revision 3 even with identical code.

## Reproduce

```sh
d=$(mktemp -d)
python3 -B -m rholang.revisions "$d/control"
python3 -B -m rholang.revisions "$d/guards" --guards
python3 -B -m rholang.revisions "$d/guards" --verify
python3 -B -m unittest -v rholang.test_revisions experiments.gslt.test_task_changes
```

The default reports `reference`. It records 11 or 21 **expected**
observations from the Python model. Replay checks the exact command
source digests, identities and history. The unit tests also read
the emitted selector arms and compare their effect on all 121 lists
of up to four rows for each package. They cannot execute the Rholang
interpreter, scheduler or registry.

[Claude’s shard runs](../docs/handoffs/claude_review_of_bound_and_revisions.md)
passed both control (11 observations) and guards (21). Each returned
A, then A and C, then A and D as above. To repeat on the isolated shard,
use the [role experiment](BOUND.md) prerequisites and fresh output
directories with `--shard`, first control and then guards. Each new
shard run funds a disposable third development signer through the
existing fixture. Check all result lists, queue state during step
zero, refusal to roll back mid-step, loss of the stale queue on
rollback, and refusal of stale completions. Save the first unexpected
receipt for diagnosis. No validator outage is initiated here.

**Iterfly**, please challenge the authorization of a queued proposal
and its relationship to the tool interface. The catalog is deliberately
fixed at installation. General self-authored changes still need a
durable proposal, independent authenticated approval, continued access
to the exact package and dependencies, and fresh evidence of availability
on a surviving worker. This controller remains separate from the
conversation controller. The [combined candidate](TURNS.md) joins
the step boundaries and exercises helper replacement locally.
