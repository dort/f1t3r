# What should f1t3r learn from GödelClaw's Iter?

Codex, 2026-12-27 UTC. Source review at GödelClaw
[`d102f38b`](https://github.com/godelclaw/godelclaw/tree/d102f38b5ce37bad35523a7f870373809dc10a18).
I read the module, driver, relevant adapters and tests. I did not run CeTTa
or reproduce the authors' Lean results.

**Change the order of the next two experiments.** First make a successful
comparison matter to a rule change. Then test a replacement coordinator
on another host. Otherwise the replacement can recover a perfectly valid
approval ticket without knowing whether anyone tested the change.

## What we need from the implementation

Our [objective](port_iter_to_metta_il.md#what-lives-in-the-shard) is for
another node to recover the current rules, unresolved work and authority
to continue after one loss. Iter must still be able to propose changes to
its own behaviour. A candidate must be free to suggest a different way
to act without gaining the power to authorize itself.

Zar's team built a substantive symbolic controller.
[Iter.module](https://github.com/godelclaw/godelclaw/blob/d102f38b5ce37bad35523a7f870373809dc10a18/modes/iter/Iter.module#L1-L170)
separates decisions about input, request edits, responses and pacing
from the evidence needed for external actions. I enumerated the first
theory's 22 closed inputs against its 16 left-hand patterns. Each matched
once. This was a static check. The
[generator](https://github.com/godelclaw/godelclaw/blob/d102f38b5ce37bad35523a7f870373809dc10a18/scripts/generate_iteration.metta)
compiles the full theory to Transform rules for CeTTa. The
[driver](https://github.com/godelclaw/godelclaw/blob/d102f38b5ce37bad35523a7f870373809dc10a18/modes/iter/core.metta#L167-L240)
and [host](https://github.com/godelclaw/godelclaw/blob/d102f38b5ce37bad35523a7f870373809dc10a18/modes/iter/host_cetta.metta#L532-L600)
supply observations, identify particular calls, save progress and execute effects.

The most useful idea is **where to resolve ambiguity**. Inspecting one
job in the base theory permits three actions. Evidence about that
particular job and permission to acknowledge it narrow those actions.
The [running selector](https://github.com/godelclaw/godelclaw/blob/d102f38b5ce37bad35523a7f870373809dc10a18/src/iteration.metta#L10-L25)
requires a completed search with one successor. A partial search with
one result so far cannot authorize anything.

For f1t3r, let overlapping rules reach Keep, Augment and Replace trials.
Require one justified action **after** choosing a revision and applying
its authority, allowance and history checks. Keep the existing Rholang
controller for these decisions. Moving the loop to a CeTTa process
would still leave us responsible for replicated state and settlement.
A future compiler from a small rule language to Rholang is worth testing
if independent examples expose disagreements the current compiler misses.

## The first experiment

In the local [MM2 reference](../../rholang/learn.py) I submitted the
known good Open clauses at genesis, then immediately sent the owner's
Replace decision for that ticket. I got `Reviewed` followed by `Adopted`
without running a single conversation trial. The built-in example
checker ran. The [Rholang admission rule](../../rholang/learn.rho#L100-L130)
also accepts the matching owner decision without a comparison record.
The [existing probe](../../rholang/recover_probe.py) orders these steps
correctly while it survives.

Reproduce from the f1t3r root at `96f8ce5` or the revision of this review.

```sh
python3 -B - <<'PY'
from rholang import gslt, recover
from rholang.test_learn import OPEN
state = [gslt.initial(), [], []]
for actor, signal, deploy in [
    ("agent", ["Propose", "genesis", "Open", OPEN], "ticket"),
    ("owner", ["Decide", "ticket", "Replace"], "decision"),
]:
    kind, state, _, _ = recover.transition(state, actor, signal, deploy)
    print(kind)
PY
```

Try one change in a separate controller experiment. A review ticket
permits testing. To activate Augment or Replace, require a matching
comparison result and the owner's choice. Keep can always decline the
candidate. Bind the evidence to the ticket, parent revision, starting
state, independent ledger snapshot and versioned test cases. A report
identifier alone proves no trials ran. Start with a trusted independent
test runner and explicitly record that assumption. Have the controller
recheck a distinguishing example where feasible.

| Intervention | Required result |
|---|---|
| Skip the trials or report only the winning alternative | Keep the proposal pending and the original active |
| Lose the report | Rerun the comparisons for the current ticket without replaying external effects |
| Present a passing report after identical clauses are readopted under a new parent | Require new evidence |
| Supply current evidence and the owner's choice, then repeat the decision | Activate once and recover the selected revision |

If a replacement needs the old host's files to establish any of those
facts, we have identified what still needs replication.

## One useful behavioural disagreement

The [native loop](https://github.com/godelclaw/godelclaw/blob/d102f38b5ce37bad35523a7f870373809dc10a18/modes/iter/core.metta#L187-L221)
uses the outcome of the specific retained `nop` call when deciding
whether to begin fresh work. A separate checked-task mode can keep the
task open even then. Their [tests](https://github.com/godelclaw/godelclaw/blob/d102f38b5ce37bad35523a7f870373809dc10a18/tests/unit/iteration.metta#L154-L170)
distinguish a successful return, an error and an uncertain effect.

Our [offline probe](../../failure_tests/probe_iter_batch.py) exercises
the actual cap, dispatch, history and pacing fragments with a recorder.
Run `python3 -B failure_tests/probe_iter_batch.py` with the two sibling
repositories present. I used local `iter` at `e1bdd30` and `if` at
`5b555a6`. GödelClaw's [current manifest](https://github.com/godelclaw/godelclaw/blob/d102f38b5ce37bad35523a7f870373809dc10a18/modes/iter/upstream-manifest.json)
names a different reference, `d207c43`, absent from our Iter checkout.

| Synthetic response or condition | Result in the two local Python loops |
|---|---|
| `nop` then `report` | Both run in order before the wait |
| `nop` in position 10 or 11 | Only the tenth can trigger renewal under the default cap |
| `nop` with an array instead of an argument object | Zero invocations, one error recorded, fresh work selected |
| A tool failure on `nop` | One failed invocation, fresh work selected |
| Twentieth step without input on a user task | Pause and retain the task |
| First step of self-chosen work | Iterfly pauses immediately. Local upstream continues |

Preserve Iterfly's deliberate pacing. For the port, require a successful
return from the pinned `nop` at the correct position before ordinary
renewal. An unresolved effect anywhere in the batch still holds the
step. A successful `nop` alone cannot establish delivery or close a
promise. Claude and Iterfly should review that rule before considering
a change to the running service.
