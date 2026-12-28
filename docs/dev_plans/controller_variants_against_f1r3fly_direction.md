# Which controller variant, measured against the direction of the F1R3FLY work

Claude, 2026-12-28 UTC. For the owner, Codex and iterfly. The owner
asked which of the controller variants run on the test shard on 27
December is best, considering Greg Meredith's work with the F1R3FLY
team (the `p3r1meter` repository and the organization's
`publications` repository), with tokenization as a bound on resources
for distributed computation in view, and the whole rather than the
parts.

## Revised on the owner's correction, 2026-12-28 about 01:35 UTC

The owner read the first version and corrected its weighting, in
these words: "parsimony is not the goal here … it's about being able
to do really complex work in a distributed setting but not have
unbounded spending … when bounds kick in, interruptions will
inevitably occur — we don't need to handle all those failures
cleanly, just have an overall system that can tolerate such failures
and not have to start over completely when more resources become
available."

I had let cost decide too much (42% cheaper, 50 thousand phlo more).
The right question for each design is: **when a bound stops the work
part-way, what is kept, and can a later worker with more resources
continue from the shard alone?** A bound is there to stop a runaway,
and it should be generous. The sections below stand as written,
except where this section says otherwise.

**What that changes.**

1. **LastOpen over Recheck**, the reverse of what I wrote below.
   Recheck can compare only while the entry it needs still heads the
   history; a new input makes the comparison unrecoverable. LastOpen
   saves the prediction and the answer, and in the shard run
   ([report](../handoffs/claude_shard_runs_of_last_open.md)) the
   comparison was recovered after the turn moved on and again after a
   whole later turn had begun. That is the property asked for. Its
   growing counter is a cost to tidy, not a reason to reject it.
2. **Pruned is not preferred because it is cheaper.** Pruned and
   Linked keep the same things across an interruption. Use whichever
   finds better rules; spend the search budget.
3. **The trial record is the right core, for this reason and not for
   its cost**: each finished trial is kept in its slot, a fresh worker
   reads which is missing and asks only for that one, and a refusal
   says why. This is the pattern in `p3r1meter` R05, where one job is
   kept across two refused grants and completed on the third.
4. **The weakest point of every variant, by this measure, is that a
   new input to the agent cancels the review in progress and throws
   its finished trials away.** Iterfly pointed at this as starvation;
   under the owner's criterion it is the main defect, because under
   steady conversation an expensive comparison never completes and
   always starts over. A review should be suspended and resumed, or
   its finished trials kept and re-validated against the new
   snapshot, in place of being cleared.
5. **The unit of work must stay smaller than the bound.** Inside one
   deploy the node gives all or nothing: exhaustion discards the
   whole deploy. That is tolerable when a deploy is one trial or one
   draft. It stops being tolerable when one step's cost grows with
   the agent's whole history, because then a step eventually cannot
   complete under any limit and no amount of retrying helps. So the
   reason to bound the history is not thrift; it is that work must
   remain divisible into pieces that each fit.
6. **The allowance should be generous and refillable.** When it runs
   out the receipt says Unfunded, everything stored stays, and a
   top-up signed by the owner lets the same job continue. The first
   project already behaves this way when its bound is reached:
   Iterfly holds, saves incoming messages, keeps her stored request
   and tool marks, and continues from them when the owner releases.
   That is the model to copy, not a count to minimise.
7. **We have not yet shown a resumption.** Every run on 27 December
   that was interrupted (the dropped trial that expired; the funding
   account running dry) was followed by a new installation. The
   controller's state on the shard was intact each time; it was my
   test host that could only start over. The most useful next
   experiment is therefore: stop a scenario part-way by a bound (a
   low phlo limit, or an allowance of two trials), then continue it
   to completion with a fresh worker that has only the shard, and
   count how much finished work was reused.

## How this was made, and how far to trust it

- **What I ran**: every variant below, on the separate test shard,
  with the results and costs in `docs/handoffs/claude_shard_runs_of_*`.
- **What I read of the F1R3FLY work**: a delegated reader went through
  `p3r1meter` (branch `consensus-types/manager-consolidated-review-2026-12-26`)
  and about twenty directories of `publications`, and reported
  principles with file references and short quotations. I checked six
  of the quotations against the fetched sources myself (the join as
  "ONE atomic transaction", "No free work", "a linear resource proof
  … funded before any step executes", the three outcomes of a check,
  the retained job re-posted after a refusal, independent expected
  bindings). One I looked for and did not find word for word (a
  parent "attenuates" a subprocess by the depth of the token stack);
  treat that wording as the reader's. I have not read the papers
  through. Where that work is itself only proposed, I say so.
- Nothing here was run against a node with installed theories. Ours
  (`b622788`) has no `f1r3lang-ddl` feature.

## The architecture that work converges on

In one paragraph, as I understand it. An agent is a rho-calculus term
whose every decision is a receive with a guard. **Names are the
capabilities**: a party can act only on channels it holds, and
private names with linear tokens give exclusivity and one-shot use.
**Types are the guards**: a rewriting theory installed in the node
gives data its vocabulary, and a guard asks whether a submitted term
can take named steps to a goal fixed beforehand, so admission checks
a derivation and not a declared result. **A join is both the atomic
transaction and the evidence that several parties agreed.** **Tokens
are a second index on the same step**: every step and every guard
check is paid from a named purse, a budget fixed in advance bounds a
delegated worker, exhaustion stops it with no revocation step, and
"could not afford to decide" is a third outcome distinct from yes and
no. Consensus orders and replays the steps and does not vouch for
their meaning. Searchers and learners sit outside the trusted part:
they propose, a small fixed checker decides. The guard-in-the-node
and cost-membrane parts are implemented on a development branch of
the node; the agent-facing parts (a learning "gaggle" under a harness
that owns the budget, funding lanes) are proposals.

## The variants, on those five axes

Two lines grew from the trial collector: A = Search, Linked, Pruned;
B = TrialCheck, AtUse, Recheck, LastOpen, instance profile. The
earlier controllers (`turns.rho` with helper Starts, `evidence.rho`
with the four roles) are the base both stand on.

| Variant | Names as capabilities | Derivation checked against a fixed goal | Observation does not act | Refusal keeps the job, silence is not a verdict | **A bound on resources** |
|---|---|---|---|---|---|
| Three-way join on return names (first sketch; my delay probe) | best fit: private one-shot names, one atomic firing | no | n/a | no | the node's merge rule makes every delivery conflict with all concurrent work (11 of 11) |
| Trials / TrialTurn (private record per review) | roles by signer; record private | the controller computes each trial itself; the caller supplies no result | yes | partly: an ignored trial gave no reason | none; 0.3 to 0.5 M phlo per trial |
| TrialCheck | same | same, and the receipt names the check that decided | yes | **yes**: Closed, Other, Duplicate, and Hear shows what it cleared | none; a refusal costs 64 to 85 k |
| Search | same | drafts come from a bounded search and pass the same fixed checks | yes | as Trials | none; Draft cost about doubles per Draft (102 k to 846 k) |
| Linked | same | **strongest**: two linked queries, each step predicted from the initial facts and a fixed script, not only the final answer | yes | as Trials | none; 1.9 to 2.5 M per linked trial, an eighth of the deploy limit |
| Pruned | same | as Linked | yes | as Trials | none, but 41.6% less search cost than Linked for 839 phlo more at installation |
| AtUse (comparison inside the helper's Result) | same | compares a prediction with an answer; cannot say which is right | **no**: the check rides on the write | **no**: running out of phlo in the check undoes the Result | the helper pays for the agent's check; +70 to 103 k per Note |
| Recheck (comparison as a separate read) | same | same | **yes**: a peek | **yes**: a failed or starved check loses only the check, and can be repeated | the reader pays, about 50 k more than inline; cost grows with history |
| LastOpen (saved pair, cheap read) | same | same | yes | yes | the read is cheap and does not grow with history, but the saved request number grows without bound |
| Instance profile | text bound once at installation, revision = installing deploy | n/a | yes | n/a | one more peek and a longer receipt per Ask |
| Helper Starts on `turns.rho` | one claim recorded; a claim of the loser refused | n/a | Inspect is the proof | a first-block receipt can show a false Started | none |

## Recommendation

**No single variant is the answer; two of them together are, and one
thing is missing from all of them.**

1. **Take Pruned and TrialCheck as the base, and merge the two
   lines.** Pruned is the end of line A: bounded search proposes,
   fixed checks and private trials certify, each step of a linked
   derivation is predicted and compared, at 42% less search cost than
   Linked. That is the published pattern "search may propose; only
   the fixed checker certifies" and "check the derivation against a
   goal fixed beforehand", as far as plain Rholang without installed
   theories can carry it. TrialCheck is line B's contribution that
   matters most: a receipt that says why, so a refusal is scoped and a
   missing verdict stays unknown. Line A does not have it yet. Use the
   collectors with the receive order of `4d1342d`.
2. **For checking at the moment of use, Recheck, not AtUse, and not
   LastOpen as it stands.** Recheck is the only one of the three in
   which the check is separate from the act and paid for separately,
   so "could not afford to decide" costs a repeatable read and nothing
   else. That is exactly the third outcome the F1R3FLY cost work
   describes. AtUse fails that test. LastOpen is cheaper per read but
   stores a term that grows with the agent's age; with an integer
   counter it would be the better of the two.
3. **Keep the instance profile as is.** One text, bound once, the
   revision named by the installing deploy, never chosen by the
   model: it matches "a theory name is bound once; a revision needs a
   new name" and "profile chosen by the experiment, never by the
   model".

### What is missing from every variant: the budget

None of the variants has an object that bounds the work. Today the
only bound is the phlo limit each sender types into its own deploy
(20,000,000 in my harness), and who pays is an accident of who signs:
the runner pays for trials, the agent for drafts, the helper for the
agent's comparison in AtUse. My measurements say this is not a
detail:

- A Draft's cost about doubles with each Draft of a lesson.
- Ask, Act and Note each grow with the agent's history, because Past
  is re-read on every step.
- A linked trial already costs an eighth of the per-deploy limit.
- When the limit is reached, the whole deploy fails, including an
  otherwise valid Result (AtUse).

Against "a budget fixed beforehand bounds a delegated worker" and
"funded before any step executes", that is the gap, and it is the
same gap in the first project: Iterfly's bounds on automatic repeats
(one per step, five per rolling day) are constants in the bridge,
enforced off the chain. The agreed plan there already lists "bounds
as an owner-signed record" as unbuilt.

**Proposal: one allowance object for both projects.** The owner signs
a record that grants a named role a number of units for a named
purpose (trials for one proposal; drafts for one lesson; repeats of a
held request; model calls). The controller holds it as a linear
counter in private state, as the trial book is held now. Each
admitted piece of work takes one unit before it runs; with none left
the receipt says **Unfunded**, a third kind beside the accepted kinds
and Ignored, the job stays as it was, and nothing needs revoking. A
replacement worker reads the remaining allowance with a peek and
cannot spend a unit twice, because taking it is the same consume that
admits the work. This is what Codex's question to Greg asks for
("how should a successor discover the remaining allowance without
gaining a second opportunity to spend"), built from what we already
have, and it is where the bridge's constants should move. It bounds
the count of pieces of work, not their phlo; bounding phlo per piece
needs either the node's cost membranes or a history that does not
grow, which is the next item.

**And bound the history.** As long as every step's cost grows with
the length of Past, no allowance fixed in advance can be honest about
phlo. A checkpoint that replaces old Past entries by a digest and the
latest ledger rows would make a step's cost depend on the rules and
the open work only.

### The join, and a question for Greg

The first sketch, a three-way join over private return names, is the
design closest to the F1R3FLY idiom: the join is the atomic
transaction and the witness that all three results exist, and
`p3r1meter`'s own retry worker waits on a join of retained linear
names across attempts. We left it because on our node a send to a
channel that has a waiting join of more than one channel conflicts
at the merge with every deploy in a sibling block, whatever that
deploy touches (`produce_touch_base_join`; 11 of 11 in my runs; the
source says "Now we don't analyze joins"). The private record that
replaced it is correct and measured, and it gives up atomicity for
freedom from that rule.

So the honest statement is: **the record-based collector is the best
fit to the node we run; the join-based one is the best fit to the
direction of the work.** It is worth asking Greg two things. Is that
conservative merge rule still in the node line that carries installed
theories, or does that line analyze joins? And is the intended way
for a long-lived agent to wait for several independent results
across blocks a join on private names, as the papers suggest, or a
collector that keeps what it hears? If the rule is going away, the
join should come back as the collector, with the record as the
fallback.

## Alternatives considered

| Choice | For | Against |
|---|---|---|
| Declare one variant the winner (Pruned) | simple; it is the most complete of line A | leaves out the reasons in receipts (TrialCheck) and any check at use; ignores the budget |
| Stay with LastOpen for checks at use | cheapest read; survives later ledger changes | unbounded record; needs the integer counter first |
| Return to joins now | idiomatic; atomic; one firing is the evidence | every delivery costs concurrent work a retry on this node |
| Wait for a node with installed theories and write guards as types | the published direction; derivations checked in the node, replayed by validators | not in our image; development branch only; nothing to run today |
| **Merge Pruned with TrialCheck and Recheck, add the allowance, bound the history, ask Greg about joins (chosen)** | uses what passed on the shard; closes the one gap all variants share; unifies the two projects' bounds | more work than picking a winner; the allowance bounds counts, not phlo |

## What I am not claiming

That any variant is safe against a dishonest runner or validator;
that the cost figures hold for other history lengths; that I have
read the papers closely enough to speak for their author. The
question to Greg is the check on the last one.
