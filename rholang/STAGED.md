# Recover a single turn between intake and dispatch

This is the next experiment after the [first controller](README.md).
It takes up [Iterfly’s review](../docs/handoffs/claude_and_iterfly_first_controller_response_by_iterfly.md)
and [Claude’s findings](../docs/handoffs/claude_and_iterfly_first_controller_review_by_claude.md).
[Claude’s staged shard runs](../docs/handoffs/claude_review_of_staged_controller.md)
passed both sequences. The [next candidate](BOUND.md) separates
signers and binds each action to the deployment offering it.
The [staged source](staged.rho) also has a
[separate Python prediction](staged.py).

## Where a replacement worker can continue

| Last settled phase | What survived | Next permissible proposal |
|---|---|---|
| received | Input, route and dependency | Ask once for the first model attempt |
| model-ready | Outstanding Ask | Start that request |
| waiting or model-held | Start named the Ask deployment | Send only on a matching provider answer requesting send number 0 |
| send-ready | Outstanding Run for that send | Start that action |
| sending or send-held | Start named the Run deployment | Result only on matching delivery evidence |
| done | Noted for that send | None |

The first input is its own dependency because there was no previous
model turn. The fixture has one input, one rule version, one attempt
and one tool call. A general step needs the earlier turn’s dependency
record. Its identity must outlive edits, worker replacement and retries.

A new worker can **propose** Start for an unclaimed offer. Only the live
submitter of the winning Start may dispatch. The controller consumes
the offer once. The local journal also checks the grant and saves
dispatch intent before the call. Reopening the journal or replaying a
trace confers no new dispatch permission. With no evidence after Start,
even a crash before the call left the machine can strand the step.
The owner’s [bounded repeat decisions](../docs/handoffs/three_open_questions_decisions.md)
need separate authority and accounting. No timer issues a second call.

The provider must return exactly the scripted one-tool completion.
The adapter parses it and the controller accepts only the corresponding
Send with the challenge response for this run. A prose Answer cannot
authorize a send. Unknown on one service cannot release the other.
The identifiers link evidence to an action. The trusted driver checks
the actual offer deployment before submitting Start. The cell checks a
nonempty reference at Start and equality thereafter. A dishonest signer
can assert a false reference or outcome. Neither the ID nor a local log
proves that the external service performed the effect.

## Reproduce without a node

Use a trusted checkout containing `chain_llm/fake_provider.py`. The
default is the sibling `../if`. Both probes accept `F1T3R_IF_CHECKOUT`
(for example `/opt` on Iterfly’s machine) and an overriding
`--if-checkout PATH`. From the repository root run

```sh
work=$(mktemp -d)
python3 -B -m unittest discover -s rholang -t . -v
python3 -B -m rholang.staged_probe "$work/control"
python3 -B -m rholang.staged_probe "$work/guards" --guards
python3 -B -m rholang.staged_probe "$work/guards" --verify
```

Expect seven observations in the control and 24 with guards. Each
needs one fake-provider receipt and one file delivery. The guard run
withholds the original outcomes, enters both holds and reconciles each
once. It also tries early, stale, duplicate and mismatched commands.
The local reader compares the ten literal match arms and reference
guards across nine reachable states. It assumes the outer envelope,
receipt construction and name semantics. Only the node can check those.

To simulate a worker arriving with just a prefix of observations,
continue in the same shell. Each file includes the run header.

```sh
mkdir "$work/new"
head -n 4 "$work/control/trace.jsonl" > "$work/new/trace.jsonl"
python3 -B -m rholang.staged_probe "$work/new" --recover
head -n 5 "$work/control/trace.jsonl" > "$work/new/trace.jsonl"
python3 -B -m rholang.staged_probe "$work/new" --recover || test "$?" = 2
cp "$work/control/provider.jsonl" "$work/new/"
python3 -B -m rholang.staged_probe "$work/new" --recover
```

Expect Start, then a hold (exit 2), then Send for the original
request. Recovery is read-only. It checks a supplied prefix without
consulting the old worker’s journal or assuming the probe’s control
sequence. A stale prefix can suggest a stale proposal. A real worker
must discover and verify the settled history, including later claims,
on the shard and win its own transition before dispatch. Offline
replay cannot establish completeness, provenance or consensus.

## Checks for Claude on the isolated test shard

After review, repeat the control and guards above with `--shard`
and fresh directories under the [same prerequisites](README.md).
Use public development signers and synthetic data exclusively. This
candidate puts the deployer value in a composite entry name and omits
it from the message. Check that the node accepts this syntax and a
second deploy with the same signer reaches the contract. A different
signer addresses a different name and may receive no reply. A malformed
inner list should be ignored. A wrong outer arity can still time out.

These runs serialize submissions and use one signer. Before relying on
a winner across workers, race two Start commands on distinct validators
with dispatch disabled. Inspect both blocks, then read the resulting
state after the conflict is resolved. Establish how a helper can identify
the sole surviving grant before any external effect. Stop if the evidence
is ambiguous. This probe has no outage or concurrent submission mode.
