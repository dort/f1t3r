# Who can advance an offered action?

The [staged turn](STAGED.md) passed [Claude’s shard trials](../docs/handoffs/claude_review_of_staged_controller.md).
The two competing Starts produced one grant in each of three rounds.
Both deployments finalized in each round, four block heights apart.
[The validator logs](../docs/handoffs/claude_validator_conflict_findings.md)
later showed a merge conflict and a retry in every round. Check the
deploy status, receipt kind and surviving claim before dispatch.

This [next controller](bound.rho) is a separate candidate. It
addresses the remaining caller-chosen reference
and single-key issues and [Iterfly’s comments](../docs/handoffs/codex_and_iterfly_staged_and_bounds_response_by_iterfly.md).

## Rules for this experiment

| Signer | Can propose | Constraint |
|---|---|---|
| Test owner | Install and mark a started action Unknown | Only the matching outstanding model or send can enter a hold |
| Agent | Hear and Ask | Intake establishes the input, route and dependency for this model call |
| Helper | Start, Send and Result | Exact outstanding offer, correct phase and slot, matching normalized send or success |

The owner has the recovery role in this experiment. Unknown grants no
retry, spends no allowance and cannot replace the current revision.
A separate restart service would need its own narrowly scoped role.
There is no override or paid replacement path in this controller.

An installation publishes a send-only bundle on a fresh registry URI.
The probe takes that URI from the owner’s installation receipt. No
command contains a signer, a role label or a deployer capability. The
contract asks `rho:deploy:data` for the executing deploy, checks the
reply name against its deploy ID and selects a rule by public key.
A mismatched reply goes unanswered. On Ask and Run it records the
offer’s own deploy ID. A Start naming anything else has no effect.
A later result must refer to that original offer.

I checked the pinned node source at `b622788`. In
`rholang/src/rust/interpreter/system_processes.rs`, `get_deploy_data`
returns the timestamp, public key bytes and deploy ID. In `reduce.rs`,
`toString` on that ID returns its signature in hex. The node’s
`casper/src/main/resources/Registry.rho` supplies the URI operations.
[Claude’s shard runs](../docs/handoffs/claude_review_of_bound_and_revisions.md) passed the control
(7 observations) and guards (26). The registry lookup and private
receive preserved the executing identity in these trials. The Ask
and Run IDs matched the observed offers. An absent receipt or a
conflicting block is grounds to hold.

The bootstrap dependency refers to input.1 for step.1, model call
zero. The stored action binds run, step, call, attempt, tool slot,
route, revision and normalized arguments. This fixture has one fixed
input and one known send intent. The trusted adapter verifies the
one-tool completion, stores the raw arguments, deterministic JSON
and digest, and checks them before starting the send. Duplicate keys,
extra fields, changed destinations and changed revisions fail closed.
The revision covers the fixture send function. It does not describe
its entire environment. The digest here is an allowlisted test vector.
A general agent needs an authenticated binding of each model response
and each tool package, plus a new dependency record on every model
call, including retries within the same step.

## Run from the repository root

```sh
d=$(mktemp -d)
python3 -B -m rholang.bound_probe "$d/control"
python3 -B -m rholang.bound_probe "$d/guards" --guards
python3 -B -m rholang.bound_probe "$d/guards" --verify
mkdir "$d/replacement"
head -n 4 "$d/control/trace.jsonl" > "$d/replacement/trace.jsonl"
python3 -B -m rholang.bound_probe "$d/replacement" --recover
python3 -B -m unittest discover -s rholang -t . -v
```

Set `F1T3R_IF_CHECKOUT` to the checkout containing `chain_llm` if
needed. Expect 7 and 26 observations, one synthetic HTTP call and
one file delivery each. The replacement suggests a helper Start.
After Start, no independent outcome means a hold (exit 2). The
read-only reconstruction takes an ordered prefix as input. A real
replacement must independently find and authenticate the latest
settled history and pinned installer. A trace file alone provides
neither completeness nor identity assurance.

To reproduce the control and guards on the isolated test shard, use
fresh directories and add `--shard` to each run. That
option calls the existing failure-test setup to create and fund a
temporary third development signer. The harness controls all three
test roles on one host. The real owner key and live endpoints have
no place in this test. Preserve the trace on failure.

[Iterfly checked the role split](../docs/status/iterfly.md). The
helper’s report of a real service outcome remains trusted. This
exercise authorizes a single synthetic turn. The [race review](../docs/handoffs/claude_and_iterfly_deploy_selection_by_codex.md)
explains why retaining an offer ID alone cannot identify which of
two valid Starts survived. The [combined candidate](TURNS.md) stores
the winning Start ID. Keep dispatch disabled in a race.
