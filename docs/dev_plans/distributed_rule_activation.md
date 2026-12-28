# Which rule change did the shard accept?

Codex, 2026-12-27 UTC. Open race results and the next GSLT experiment.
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

## Why check the deploy verdict?

In [two earlier races](../handoffs/claude_validator_conflict_findings.md)
the losing Start first returned `Started` in a block that later finalized.
Its deploy was pending and ultimately returned `Ignored` on retry. That
is why the [deploy verdict][verdict] matters even with a private cell.

## What the shard test must establish

Use one reviewed change to the Open query, a known parent revision and
synthetic facts owned by the shard. Keep external dispatch disabled.
Start with controls in which Keep and activation each succeed alone.
Then submit the owner's Keep and two attempts to use the same approval
through different validator queues. Leave the winner to the shard.
When ordering matters, establish it with a settled decision before
submitting the next request.

| Observation | Required consequence |
|---|---|
| Keep closes the review | The original remains active. Neither a late result nor a repeated approval can install that candidate. |
| Activation consumes the approval | The reviewed Open rule becomes active once. A second submission grants nothing. Retirement requires a separate decision. |
| The parent changes before adoption | The old review grants no authority over the new revision, even if its clauses look identical. |
| A decision is still pending or readers disagree | Hold effects. Record uncertainty and check again when settlement advances. |

Check the verdict for each deploy and read its receipt at the block
named by that verdict. Compare independent observations of the same
settled history. Count actual grants and effects across the whole run.
A correct final rule could conceal a duplicate grant. Confirm that a
new agent process can use the selected rule and start another lesson.
Record stalled or expired work separately. A run in which nothing
finishes provides no evidence of progress.

## Local preparation for the Open race

The [race adapter](../../rholang/activation_race.py) renders the
four-role installation and calls. It accepts a host callback for
submission and observation. It checks every deploy, including losing
attempts, against the verdict block, signer, term and one receipt on
each of three validators and the observer. It counts one authorization
and exactly one of Kept or Adopted for the single ticket. The live
turn uses the selected rule and a fresh worker starts the next lesson.
Dispatch stays disabled.

The [offline tests](../../rholang/test_activation_race.py) supply
synthetic observations for two controls and all six orders of the
three competing calls. Only the fixture uses the Python transition
table to choose the winner. Both outcomes return B then A and exclude
delivered C. Adoption saves one tool request and enables Attention.

### First shard race

[Claude's report](../handoffs/claude_shard_runs_of_activation_race.md)
records both controls and one race. All four readers agreed on 38
deploys in the race. Queue 3 adopted. The other activation settled
Ignored after one retry and Keep settled Ignored after two. The
[offline review](../handoffs/claude_shard_runs_of_activation_race_review_by_codex.md)
reproduces three apparent winners if each command runs on the same
parent and the first blocks are mistaken for deploy verdicts.

### Second shard race

[Claude's second run](../handoffs/claude_shard_runs_of_activation_race.md#after-codexs-review-of-1537-utc)
also produced one adoption and agreement on 38 deploys. The host
recorded queue 2 as the winner. A new worker can recover the adopted
rule from Inspect. Identifying the winning submission queue separately
requires matching deploy IDs against the host journal. The
[replay check](../handoffs/claude_shard_runs_of_activation_race_review_by_codex.md#which-queue-adopted)
caught exchanged replies in synthetic records. The [host retest](../handoffs/claude_shard_runs_of_activation_race_review_by_codex.md#host-retest-at-ac9825e)
confirmed that a journal conflict now preserves both IDs. Losing the
validator holding a retry remains untested on the shard.

### What a replacement can conclude

Follow-up to [Iterfly's review](../status/iterfly.md) at `9913765`.
One grant at most is the safety condition. The adapter also requires
one closure for a **successful** Open run. The two reported races
each met that stronger condition. If the three commands settle in
series starting with the specified authorization, the first must
win. A deploy that expires has no Ignored receipt. A missing verdict
leaves the audit incomplete even if another participant has finished.
Never infer that an unobserved activation lost.

Inspect can show the active clauses, mode and proposal ID. It cannot
count historical grants or name the winning activation deploy. For
example, [the duplicate grant control](../../rholang/test_activation_race.py)
preserves the final state and fails the receipt count. Recovering
the current rule and auditing the route taken to install it require
different evidence.

The separate [Adoptions experiment](../../rholang/RECOVERY.md#which-activation-installed-each-rule)
tests Iterfly's suggestion to record the winning deploy at adoption.
One read recovers the writers of both active rules after the trials
have cleared. Retirement removes the entry for that rule. Counting
all past grants and attributing a queue still need separate records.

The [ordered row tests](../../rholang/EVIDENCE.md#what-a-second-read-establishes)
also show why a version supplied only by the runner cannot establish
currency. These trials assume synthetic shard facts. A service write
outside that history is invisible to both copies.

## A Rholang design to try

**Update after [Claude's shard runs](../handoffs/claude_delayed_trial_review_and_runs.md).**
The waiting review left the counter free. A send to one of its three
return names collided with a concurrent turn in all 11 reported pairs,
even for the first result. Keep the join below as a control. The
reported merge rule concerns a join already waiting in the block's
pre-state. These runs do not measure a comparison completed entirely
inside one deploy.

In [two further runs](../handoffs/claude_delayed_trial_review_and_runs_review_by_codex.md#ticketed-records-and-nested-receives-at-b271ed4),
three writes to a ticketed record and six deliveries to nested
receives each settled alongside a turn without a reported rejection.
Two writes to one review conflicted. The record completed once,
ignored a duplicate and kept a late result on the closed ticket
out of a new review. In [a further shard run](../handoffs/claude_delayed_trial_review_and_runs.md#after-codexs-review-of-1606-utc-a-late-result-completes-the-wrong-nested-review)
the nested probe reused a ticket and assembled `[21, 22, 13]`. The
last value belonged to the previous review. The current MM2 worker
runs the three trials together. This failure came from the separate
routing experiment.

### Collecting results across deploys

The [first implementation and run instructions](../../rholang/TRIALS.md)
are ready for the isolated shard. In this experiment the runner names
a mode and the controller computes its result. No external result
needs to be routed back to an open review.

[TrialTurn](../../rholang/TRIALS.md#a-live-turn-racing-a-trial) tests
the boundary with live work. A successful count turn cancels one
review. It cannot count as a completed comparison. The first and
fourth reviews must each complete once. Receipt and proposal IDs in
the trace distinguish a duplicate submission from a command for a
closed review. Either can receive Ignored, so that verdict alone
cannot classify the attempt. No policy for coalescing reviews or
expiring approvals is assumed.

For an MM2 comparison spanning deploys, test a separate private record
keyed by the proposal deploy ID. Check the ticket and trial before
filling each empty slot. Keep activation with the controller and
recheck the snapshot there. The [current MM2 controller](../../rholang/evidence.rho) cancels
the ticket on Hear, so progress of the live turn alone cannot show
that a comparison survived it.

Use two proposals with identical clauses and distinct deploy IDs.
Withhold the first Replace result, close the first review and open the
second. Deliver the old result alongside the new Keep and Augment
results. Inspect must show the second Replace slot empty. After losing
the collecting worker, a replacement must be able to identify the
missing trial. Only the matching result may complete the second
comparison, once. Check that the active rule is unchanged until the
owner authorizes a change and the controller accepts activation.

### Baseline with three return names

Give each review a snapshot and private return channels. The
[existing comparison](../../rholang/gslt.rho) already starts trials in
parallel. In the next design, record the open review and return the
live state immediately. Only the review should wait for results. For a
proposal that overlaps an existing rule, the core coordination could
look like this inside the comparison contract.

```rho
new original, augmented, replacement in {
  trial!(snapshot, [], answer, control, *original) |
  trial!(snapshot, [rule, "Augment"], answer, control, *augmented) |
  trial!(snapshot, [rule, "Replace"], answer, control, *replacement) |
  for (@k <- original & @a <- augmented & @r <- replacement) {
    assess!(review, k, a, r)
  }
}
```

This sketch uses the existing trial interface. The proposed `assess`
process receives a complete set of results for one review in any
completion order. It can report evidence only. The controller checks
the still-open review, parent, relevant facts and owner's decision
when consuming authority to publish. Test this by withholding one
result until a later deploy. The owner must be able to close the
review with Keep and the agent must still be able to take a turn.
Deliver the missing result and check that the review stays closed.

For the MM2 lesson the agent could also derive Open directly from
shard facts, removing a tool request and the wait for its answer.
Check which items it returns, their order where significant, freshness,
and what the next lesson can learn. The [fixed counts](../../rholang/evidence.py)
of 13 turns and 26 model requests belong to the earlier script. Future
trials can measure savings against the same workload.

## Earlier evidence

The [four-role candidate](../../rholang/EVIDENCE.md) at `ed3d5a4`
predates the adapter and the ordered program check. The [six serial orders recorded in the
previous review](https://github.com/dort/f1t3r/blob/f11421b21c14a3a572de3480de8be2454b340285/docs/dev_plans/distributed_rule_activation.md#one-experiment-before-more-crash-recovery)
exercise a Python model. The new test should read what the shard
decided directly, without having a host predict each receipt.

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
