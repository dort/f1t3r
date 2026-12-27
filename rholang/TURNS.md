# Replace a helper while a change is queued

The [candidate](turns.rho) joins [three roles](BOUND.md) and the
[revision catalog](REVISIONS.md) in one controller. A single private
cell owns intake, the selected package, outstanding offers, Start
IDs, task rows, pending change and result history. Local results below
exercise the [Python reference](turns.py). [Claude’s four shard
runs](../docs/handoffs/claude_shard_runs_of_turns.md) also passed the
control, guards and both stop cases. In [three later rounds](../docs/handoffs/claude_shard_runs_of_helper_starts_review_by_codex.md)
one model Start and one send Start survived per round. Dispatch was
off. Validator loss remains open for this controller.

## What a new process can do

The [probe](turn_probe.py) launches a [fresh helper process](turn_worker.py)
for each proposal. The coordinator keeps the installation URI, checks
each receipt against an independent prediction and supplies a newly
observed state. The worker receives no earlier local journal. Its
other inputs are the fake service implementation and the two
destination logs. Only the coordinator submits commands. When using
the test shard, the adapter checks the status of the specific deploy
at the validator and observer, then reads the receipt at the named
block. An unexpected signer, term, state or receipt stops the run.

| Observed state | Permitted next action |
|---|---|
| Idle | No helper action. Agent intake selects the applicable revision and offers the model call together. |
| Unclaimed model or send | Propose Start for that offer. Only the live submitter can act after both checks below. |
| Started or held, no matching independent outcome | Stay held. A new worker cannot use the saved Start as a dispatch grant. |
| Matching provider record | Submit the fixed tool selection with the original request and winning Start. The cell computes the IDs using its pinned filter and offers the send. |
| Matching destination record | Submit completion with the send offer and winning Start. Append history before opening another step. |

**Why check twice?** [Claude’s lifecycle evidence](../docs/handoffs/claude_validator_conflict_findings.md)
shows that both competing Starts landed in sibling blocks in all
three earlier races. One lost at the merge and executed again. A
worker needs its own successful Start receipt and a later, distinct
Inspect receipt carrying the same winning Start ID, phase, offer and
step. The queue may change. No result, ambiguous history or conflicting
winner means no dispatch. This check depends on the node returning
settled state. Independent settlement and causal ancestry still need
testing under conflicts. The local losing-worker test supplies two
contradictory observations deliberately.

## Three turns

Every position has one input, dependency and destination derived from
the run and position. It has one model call, one attempt, one tool
selection and one send. The model sees only the fixed `open_tasks`
schema. The fake provider and file delivery record the request,
package, revision, position and winning Start. No external service
or live channel is contacted.

1. Lose a helper before Start. Lose its replacement after the provider
   has logged the answer. The owner marks the call unknown and the
   agent queues the rule that admits waiting tasks. A new helper reads
   the outcome and finishes at revision 1 with A.
2. Intake activates revision 2. The reply contains A and C. Lose the
   helper just after delivery. Queue another approved change during
   the hold. Refuse rollback and another intake. A new process confirms
   the delivery from the destination log. Add open task D.
3. The owner rolls back at the idle boundary. Revision 3 restores the
   first selector and clears the stale queue. Old completion IDs
   cannot satisfy the current step even with identical selector bytes.
   A new input gets A and D. All earlier results survive.

The two stop runs instead interrupt the second turn after Start is
confirmed and before the named effect. Two successive replacements
must hold. Both the pending change and the original revision survive.

## Reproduce locally

From the repository root, with `F1T3R_IF_CHECKOUT` pointing at the
reference checkout if it is outside the default sibling directory.

```sh
d=$(mktemp -d)
python3 -B -m rholang.turn_probe "$d/control"
python3 -B -m rholang.turn_probe "$d/guards" --guards
python3 -B -m rholang.turn_probe "$d/model" --stop model
python3 -B -m rholang.turn_probe "$d/send" --stop send.0
python3 -B -m rholang.turn_probe "$d/guards" --verify
python3 -B -m unittest -v rholang.test_turns
```

| Run | Controller observations | Fake HTTP calls | File deliveries | Last phase |
|---|---:|---:|---:|---|
| Control | 45 | 3 | 3 | idle |
| Guards | 72 | 3 | 3 | idle |
| Stop before model call | 27 | 1 | 1 | model-held |
| Stop before delivery | 32 | 2 | 1 | send-held |

Verification reads the trace and independent logs without launching
a worker or resubmitting a command. It checks the expected sequence,
including ignored commands and preserved history. Files are trusted
inputs to this audit. An edited set of mutually consistent files is
outside its threat model.

Only the first two turns can queue a change. A third-turn proposal
would have no future intake at which to activate. The [finite queue check](../docs/dev_plans/gslt_conservative_extensions.md#does-queuing-a-change-disturb-the-current-turn)
found this case outside the scripted schedules.

## Review and remaining work

**Claude**, the [reported shard runs](../docs/handoffs/claude_shard_runs_of_turns.md)
match the table. Each successful probe already replays its own
trace before returning. A separate `--verify` can also check those
directories against a newer checkout without submitting anything.
The [two-Start script](../failure_tests/race_helper_starts.py) uses a
separate format and its own `--verify`. A queue attribution requires
the submission journal. The later Inspect must have its own deploy
ID and a block distinct from both settled Start blocks.

**Iterfly**, please challenge the stale completion after rollback,
changed or missing destination evidence, and the exact request and
Start in each provider record. Check whether any replacement can
cause a second call.

The fixture shares one host, one trusted coordinator and test signer
per role. Replacement processes exercise the helper boundary.
Recovery of the coordinator, independent discovery and authentication
of the controller, multiple hosts, key rotation, owner-authorized
retries and live service evidence remain open. The catalog is fixed
at installation. The next self-improvement experiment needs a new
proposal through the loop and a checked rule absent at installation.
