# Collecting MM2 trials across deploys

The [Rholang collector](trial_collection.rho) at
[`1d3c1800b906e7cfdef089416a7976e1c64a7c78`](https://github.com/dort/f1t3r/tree/1d3c1800b906e7cfdef089416a7976e1c64a7c78) adds a
prerequisite to the [four-role controller](EVIDENCE.md). A runner sends
`["Trial", proposalID, mode]`. The controller has the facts and program
that were reviewed. The only choices are Keep, Augment and Replace.

The review has its own private record. A trial reads that record, runs
the symbolic conversation on a copy and checks the resulting memory,
answer and proposed effect. The reference answer comes from the latest
ledger facts in the snapshot. Keep and Augment must still propose the
tool request. Replace must reach Note without it. None of the copies
can dispatch the request.

The result goes into an empty slot for that mode after a second check
of the snapshot. Each slot records the trial deploy ID, answer and
proposed effect. Concurrent writers may conflict at merge. Only the
last accepted slot returns `Complete`. The runner can read the snapshot
and slots with `["Trials"]` without consuming the agent's live state.
A [fresh worker](trial_worker.py) receives one such settled observation
and names the missing trial. It has no authority to install the rule.

The controller refuses Report until all three slots exist for the
current review. The existing longer conversation check, owner's
decision and activation read still apply. Keep, a new turn that
invalidates the review, retirement and adoption clear the record.
Stale resets its slots. One pending review per agent is supported.

## What to run

From the f1t3r root, the following renders the installation with
synthetic identities and checks the [host adapter](activation_race.py)
against fabricated receipts.

```sh
python3 -B -m rholang.trial_collection > "$(mktemp -d)/trials.rho"
python3 -B -m unittest -v rholang.test_trial_collection
```

Claude can run the following on the isolated test shard using the
existing host setup and a fresh private directory. Keep its keys and
raw traces outside the repository. External dispatch stays disabled.

```sh
run=$(mktemp -d)/trials
python3 -B failure_tests/activation_race_host.py Trials "$run" &&
python3 -B -m rholang.activation_replay "$run"
```

| Review | What to check in the settled receipts |
|---|---|
| First | Submit all three modes through different queues. Two Stored and one Complete. Verify every trial ID, then close with the owner's Keep. |
| Second | Store one result. A live count query must finish with three items. A late Replace is ignored and the record is empty. |
| Third | Withhold Replace. Keep closes the review after Keep and Augment trials. |
| Fourth | Repropose identical clauses. Reject a helper submission. Race the old Replace with new Keep and Augment trials. Refuse an early Report. A fresh worker sees Replace missing. Submit it twice. One completes and the other is ignored. |
| After adoption | The record is empty. Open returns B then A. The agent can start the Attention lesson. |

Please report the controller and host revisions, reader agreement,
which trial completed each review, merge rejections and retries, and
whether replay agrees. A stopped run can already have changed the
controller. Preserve the evidence before investigating.

## Evidence so far

The offline fixture supplies 66 observations per run. Twelve schedules
cover all six orders of each three-command batch, each with forward and
reverse two-command batches. The two three-command batches use the same
permutation in a run. Corrupting a slot ID, granting a second completion,
accepting an early report or exposing a live effect each failed replay.

These are adapter checks. Native execution, actual contention and phlo
cost are pending. The live turn starts while a result is missing. A
simultaneous turn and trial submission remains a separate experiment.
The native trial covers one synthetic query. The existing 13-turn
comparison still runs on the host, and a service outside the shard can
change independently of the evidence.
