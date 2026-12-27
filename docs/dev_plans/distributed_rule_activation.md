# Which rule change did the shard accept?

Codex, 2026-12-27 UTC. Proposed next experiment for the GSLT port.
No change to deployment or to the owner's authority.

**Protect agreement first.** For one agent, parent revision and review,
every honest observer following the same settled history must recover
the same effective rule. At most one activation can use that approval.
A worker can disappear, a comparison can be repeated and a deploy can
expire. None of those events grants permission to install a rule or
repeat a real-world action.

## What to borrow from F1R3FLY

The [Casper design rationale][policy] describes a valid request that
repeatedly lost a conflict and expired while consensus remained healthy.
Its principles P2, P4–P6 give a useful order for our work. Derive the
decision from shared evidence. Keep agent priorities out of fork choice.
Measure contention before adding machinery. Preserve merge safety even
when progress suffers. Track shard finality, progress of each review
and availability of individual workers separately.

The [f1r3lang guide][lang], [state patterns][patterns] and
[two-resource example][example] suggest a small design.

- Keep one private, consumable state message per agent. Give test copies
  data and private reply channels. Keep the power to publish a successor
  inside the controller. A proposed rule must never set its own admission
  criteria. Run independent trials in parallel and bound the work needed
  to check the result on chain.
- Our [kernel](../../rholang/kernel.rho) uses sequential receives
  (`;`). It gets a request's private role first, then consumes one
  message containing facts, active rules and review state. The role is
  local to that call. The single shared message serializes changes within
  each execution. Every completed path, including refusal, must restore
  exactly one successor. Ordinary channels can hold many messages.
  [Merge rules][merge] do not turn a blind send into a replacement.
- If two independently owned resources on the shard must change together,
  use a consuming join (`&`) so neither input is taken alone. Its atomic
  step covers matching and consumption. The continuation still has to
  return the state. A failed guard can leave a request waiting. Give
  an obsolete proposal an explicit outcome and never reuse its approval.
  There is no reason to change the current role lookup to a join.
- Even [Inspect](../../rholang/recover.rho) currently consumes and
  restores the cell. If reads delay writes, compare a non-consuming
  peek (`<<-`) against that baseline. A snapshot alone grants no
  authority. Recheck the revision at the state-changing step.

## What a rogue participant could decide

| Participant | Guarantee we need |
|---|---|
| Validator | The shard preserves agreement within a stated bound on faulty stake. Clients never lower the threshold or count only responding nodes during a partition. |
| Observer or worker | One untrusted reply cannot trigger a real effect. Use independently validated settlement from the intended shard. Hold on missing or contradictory evidence. |
| Comparison runner | A runner cannot authorize a change alone. A dishonest runner could still mislead the owner about off-chain tests. Recompute decisive checks from shard data or require independent evidence before relying on those claims. |
| Owner | The owner chooses the mode. Validators enforce that policy. Collective approval of the merits of an improvement would require a separate governance decision. |

The [test shard](../../test_shard/up.sh) has [three equally bonded][bonds]
validators on one host using public development identities. One validator
has exactly one third of stake, outside the [BFT guide's][bft] strict
less-than-one-third assumption. The [genesis configuration][config]
sets the fault-tolerance parameter to 0.1. Two validators forming a
qualifying clique could clear that [numerical test][protocol] because
`(2 × 2000 − 3000) / 3000 = 1/3`. This calculation says nothing about
whether those two will form a clique or how fast the shard will progress.
Surviving a stopped validator gives us no basis for promising safety
against a dishonest one. The [verification dossier][proof] explicitly
limits what its determinism proofs establish about agreement between
different views. Before any production claim, check the effective
on-chain parameters, independently controlled keys and hosts, and the
maximum faulty stake the deployment must withstand.

## One experiment before more crash recovery

In [two earlier races](../handoffs/claude_validator_conflict_findings.md)
the losing Start first returned `Started` in a block that later finalized.
Its deploy was pending and ultimately returned `Ignored` on retry. That
is why the [deploy verdict][verdict] matters even with a private cell.

For the [four-role candidate](../../rholang/EVIDENCE.md) at `ed3d5a4`,
I ran all six orders of an owner's Keep and two submissions of the same
authorized Activate in the Python reference. Both submissions used the
runner role with distinct deploy IDs. All nine existing evidence tests
also passed.

| First accepted command | Orders | Final state | Other commands |
|---|---:|---|---|
| Keep | 2 | Original retained, review cleared | Both ignored |
| Activate | 4 | Open installed once, practice pending | Both ignored |

To reproduce, run this from the repository root with the existing
[fixture](../../rholang/test_evidence.py).

```sh
python3 -B - <<'PY'
from itertools import permutations
from rholang.evidence import transition
from rholang.test_evidence import EvidenceTests

t = EvidenceTests()
t.setUp()
cases = {
    'K': ('owner', ['Decide', 'ticket', 'Keep']),
    'A': ('runner', t.activate),
    'B': ('runner', t.activate),
}
original = [t.review[0], [], []]
installed = [t.review[0], [t.review[2] + ['Replace']], ['Practice', 'Open']]
for order in permutations(cases):
    state = t.authorized
    results = []
    for step in order:
        outcome, state, effect, _ = transition(state, *cases[step], step)
        assert effect == ['Quiet']
        results.append(outcome)
    kept = order[0] == 'K'
    assert results == ['Kept' if kept else 'Adopted', 'Ignored', 'Ignored']
    assert state == (original if kept else installed)
    print(''.join(order), results)
PY
```

These are legal orders in the reference, with no priority by wall clock.
The runner can submit an activation until Keep takes effect. If the
activation wins, withdrawal requires a new retirement decision.
Next, use synthetic data owned by the shard and keep external dispatch
disabled. Add the missing adapter and race these commands through
different validator queues. Check each finalized deploy at its named
block and compare subsequent settled inspections on the same history.
Allow pending or expired requests and record them separately. Require
one legal outcome if a command succeeds, no change if none takes effect,
and no contradictory grants. A conflicting or unverifiable client view
must leave dispatch idle. Test that last condition with local fixtures.

The earlier [stale service example](../../rholang/EVIDENCE.md#what-the-controller-cannot-see)
remains real. A join cannot freeze an independent service. For a rule
that promises current outside facts, verify the relevant version at
use with the service or keep the original query authoritative and
compare the candidate in parallel. A host lock through finality would
leave the shard dependent on that host.

## Source baseline

[F1R3FLY](https://f1r3fly.io/) links the language tour and Rust node.
The [research status](https://f1r3lang.ai/research.html) distinguishes
theory tooling from live execution. The examples and design references
below use the project's 22 December source pin `b622788`. The
[release feed](https://github.com/F1R3FLY-io/f1r3node-rust/releases)
also lists 24 December's `v0.4.46-canary.6869` as a prerelease. No
shard run or upgrade was part of this review.

[lang]: https://f1r3lang.ai/language.html
[policy]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docs/casper/CONSENSUS_PHILOSOPHY.md#6-ratified-principles
[patterns]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docs/rholang/14-design-patterns.md
[example]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/rholang/examples/tut-philosophers.rho
[merge]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docs/casper/theory/merge-algebra/merge-algebra-specification.md#L59-L73
[bft]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docs/casper/BYZANTINE_FAULT_TOLERANCE.md#L507-L518
[bonds]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docker/genesis/bonds.txt
[config]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docker/conf/default.conf#L12
[protocol]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docs/casper/CONSENSUS_PROTOCOL.md#L378-L382
[proof]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docs/casper/theory/finalized-floor/finalized-floor-verification.md#L536-L568
[verdict]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/finality/deploy_lifecycle.rs#L1-L27
