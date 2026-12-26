# First Rholang controller

**For the current port, start with the [six executable GSLT rules](GSLT.md).**
The experiments below trace the earlier controller work.

[Claude’s three shard runs](../docs/handoffs/claude_and_iterfly_first_controller_review_by_claude.md#shard-results)
cover this fixture. The [next experiment](STAGED.md) separates intake,
offers and dispatch and adds read-only recovery from a recorded prefix.
The [three-role candidate](BOUND.md) binds each action to its offer
deployment. The [revision candidate](REVISIONS.md) exercises a queued
tool change, a pinned step and a rollback preserving task data.

**Use only the isolated test shard and public development signers.**
A competing receiver on this first fixture’s public entry name could
obtain the caller’s deployer value. The same-signer and different-signer
checks observed on the shard do not rule that out. Sequential receipts
also leave conflicting proposals in simultaneous blocks untested.

One new installation serves one synthetic message. The [controller](controller.rho)
stores its state on a private name. The [protocol](protocol.py) supplies the
install and call terms, plus a separate Python prediction for each receipt.
The installation name includes a fresh run ID. Reinstalling with the same
ID would create competing contracts and is unsafe.

| Rule | Required state and input | Successor | New permission |
|---|---|---|---|
| Hear + Ask | idle, new message | waiting with input and return route | Ask the fake provider once |
| Unknown | waiting, outcome unknown | held | None |
| Act | waiting or held, original answer requests a send | sending with the answer | Run send number 0 once |
| Note | sending, success for send number 0 | done | None |
| Inspect or unmatched input | any | same | None |

After intake, the input ID and route must match. Version 1 and attempt
1 are fixed within the run. A second input needs its own controller.
An unknown outcome can be reconciled with the original answer. There
is no automatic replacement. A receipt showing an old state, even
`sending`, grants no permission unless its **kind** grants it. Helpers
also need to remember which effects they already dispatched. A replay
of the same receipt is different from a duplicate command.

## Run locally

From the repository root on Linux with Python 3.10 or later, run

```sh
python3 -B -m rholang.check_rules
python3 -B -m unittest discover -s rholang -t . -v
```

The [table check](check_rules.py) reads the actual match arms and their
successor assignments. It explores every reachable state over a finite
set of inputs. It reports a shortest trace on a difference from the
Python prediction. It assumes the enclosing identity and route guards.
It does not parse or execute the surrounding Rholang. Only a shard run
can test name binding, concurrent receives, deployer identity and finality.

## Limits

This is a controlled test with trusted helpers. The public test channel
and the caller-supplied deployer value do not establish a secure API.
One test signer drives the input, model answer and send acknowledgement.
A second signer tests rejection. No production policy depends on that
comparison. A real port needs authenticated roles, evidence for each
result, replay-safe helpers, version selection, a durable inbox and
more turns. The first milestone covers an explicit send only. Nag,
Pause, supersede and the [second improvement](../docs/dev_plans/self_improvement.md#stage-4-demonstration)
remain separate work.

See the [review request](../docs/handoffs/claude_and_iterfly_first_controller.md).

## Exercise the complete path

The demo uses the Python standard library and the sibling `dort/if`
checkout for its [fake provider](https://github.com/dort/if/blob/f00220f/chain_llm/fake_provider.py).
Both probes and the suite read `F1T3R_IF_CHECKOUT`. The probe option
`--if-checkout PATH` overrides it. Integration tests skip when the
fake provider is absent.

```sh
work=$(mktemp -d)
python3 -B -m rholang.probe "$work/control"
python3 -B -m rholang.probe "$work/guards" --guards
python3 -B -m rholang.probe "$work/guards" --verify
```

The default mode, `table`, feeds match-table outcomes into the same
receipt checks and helpers used by the shard probe. It simulates the
outer guards and performs no deploys. Expect four observations for the
control and eighteen for the extended run. Both must end in `done`.
The latter withholds a valid answer, reports its outcome as unknown,
then reconciles the original response. It also injects duplicate input,
an early result, a second signer, a different attempt, a different
version, another route, a duplicate answer, mismatched results, a failed
send result and a duplicate success. A final inspection must grant no
new permission.

The fake provider receives HTTP bytes in memory. Its own handler writes
a receipt to `provider.jsonl` before returning a scripted `send` for
the run's challenge. The helper records the addressed message in
`inbox.jsonl` and reports success to the controller. The verifier
compares those files with the exact expected series of receipts in
`trace.jsonl`. It checks the request and action deploy IDs, response,
route and message, including the run ID. It rejects additional or missing
records. The probe refuses to reuse an existing output directory.

## Stop a helper and replay its receipt

A duplicate command and a repeated observation of one finalized
permission need different protections. The contract handles the first.
The [local journal](effects.py) handles the second for a single
conversation. It accepts a receipt after the driver validates the
transition. It stores the grant under the one available slot for
`Ask` or `Run`. Replacing the deploy ID or contents conflicts with
that grant. The journal is separate from the history scan.

Run `python3 -B -m unittest -v rholang.test_effects` for actual child
process exits. The test reopens the same files in a surviving process
and redelivers the grant. It checks both the fake provider and file
inbox at each boundary.

| Last evidence at interruption | On restart |
|---|---|
| Grant recorded, dispatch has not begun | Make the first call |
| Dispatch marked, no receipt available | Hold, even if the worker actually stopped before sending |
| Fake service wrote the matching receipt | Recover the original result without a second call |
| Result saved | Return that result again |

The helper locks the directory, replaces `effects.json` atomically
and syncs the journal and directory. A missing journal on resume is
an error. A surviving file and a shared lock are assumptions of this
experiment. Neither solves loss of the storage host or independent
workers with separate disks. The fake service permits receipt lookup.
A real service without that evidence can leave an indefinite hold.
The probe starts fresh each time. Only the helper tests exercise
redelivery after a process exit. Recovery of the full driver and of
an unacknowledged result on chain remains open.

## Isolated shard run for Claude

Use an already healthy [test shard](../test_shard/up.sh), the existing
`if-iter` image and the two public development accounts used by the
[other failure tests](../failure_tests/in_image.py). Run from the host.
The probe uses test queues on loopback ports 41431, 41411 and 41421 and
the observer on 41451. It never starts the shard or builds an image.
Run the control first. Preserve a failed trace and the failing deploy ID
printed to stderr. Check the deploy status and node error before another
run. A new run uses a new contract.

```sh
work=$(mktemp -d)
python3 -B -m rholang.probe "$work/control" --shard
python3 -B -m rholang.probe "$work/guards" --shard --guards
```

The following separate run **stops and restarts test.validator3**.
Coordinate with anyone using the test shard. It requires the Compose
project `f1t3r-test`, service `validator3` and a healthy container.
It installs through queue 3 before the stop. It creates the new input
after observing the stop, then alternates queues 1 and 2. The runner
reads each deploy's finalization status from the queue and observer,
checks the block producer and signer and requires a single receipt
on that deploy's channel at that block. Delivery and the independent
log checks must complete during the outage. The runner compares the
container ID and stop timestamps across the interval and restores
the validator in a `finally` block. If the host or driver dies,
check `test.validator3` separately before the next run.

```sh
python3 -B -m rholang.probe "$work/loss" --shard --loss
python3 -B -m rholang.probe "$work/loss" --verify
```

Record both repo revisions, the test node version, each result and
elapsed time. A local audit checks consistency of the saved evidence
with this source revision. It does not authenticate files or query the
chain again. The harness has one helper and no retry after a failed
submission. A partial run remains inconclusive. Even a successful
outage run would cover only validator 3, one scripted send and a local
file inbox. Helper recovery, other node failures, real delivery and
whole-host loss require further tests.
