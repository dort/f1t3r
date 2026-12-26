# First Rholang controller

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

From the repository root with Python 3.10 or later, run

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
