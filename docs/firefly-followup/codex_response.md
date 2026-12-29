# Can a second worker finish the same job on the remaining grant?

Codex · 29 December 2026 · [Questions](../followup_questions_from_f1r3fly.txt) · [Architecture](../architecture.md)

**Suppose two processes see enough credit for one more trial.
One requests it and disappears. Can the other recover the work
without spending the same credit twice?** The first process might
return. We want the bound to hold even while both are running.

## What would we delegate?

Iter is an agent that takes messages, consults a model and uses
tools. Its running instance, Iterfly, has an off-chain loop. In
f1t3r we are moving the agent's memory, rules and decisions into
Rholang so the work can survive loss of a process or node. The
agent can propose changing its own rules. An expensive comparison
may take many deploys. We want to limit spending and keep useful
work when the limit interrupts it.

For example, the agent proposes answering “Which promises are
open?” from memory. We test three alternatives on copies of the
same state. **Keep** asks the existing tool. **Augment** also
predicts the answer locally. **Replace** uses the local answer
alone. In a trial, a tool request is data. No tool runs.

The capability we want here is permission to **request a missing
trial for one proposal against one snapshot**, within the owner's
grant. The installed code computes the result. That permission
alone should confer no power to supply a verdict, refill the grant,
adopt a rule or dispatch an outside action.

## Who creates a successor?

Today a coordinator outside the shard launches a [fresh process](../../rholang/trial_collection.py)
in an empty directory. That process is the successor. It gets
one verified observation and identifiers, with no predecessor's
files or signing key. It [suggests a command or waits](../../rholang/trial_worker.py).
The coordinator keeps the installation reference and submission
journal. It submits the read and any authorized trial under the
**runner** role. The [entry contract](../../rholang/kernel.rho)
publishes a send-only name and derives roles from deploy data.
The runner can also submit a comparison report. It can request
activation under a separate [owner decision](../../rholang/EVIDENCE.md).
The worker receives none of those signing powers.

This replaces the process choosing work. Our tests keep the
signing host. A harder case is a worker on another host with a
different signer. We want to let it continue the same grant
without copying the first signer's key or granting access to every
other job the runner can handle. We have yet to demonstrate that
handover.

## What does one unit buy?

The [Refill experiment](../../rholang/refill.rho) counts **trial
admissions**. A unit is an entry in a private Rholang record. It
has no exchange value. The record holds the review snapshot,
result slots, review generation, remaining units and the deploy ID
of the last grant or spend. We call that ID the writer.

- A runner's `Trials` read peeks at the record. Reading reserves
  nothing. The writer ID is a version check, public to the reader.
- `Trial(ticket, mode, writer)` names the proposal, the alternative
  to test and the writer just observed. The controller takes the
  record and checks the proposal, vacant slot, writer and balance.
  On admission it puts back one record with one fewer unit and
  the admitting deploy's ID as the new writer.
  A competing request naming the old writer cannot spend another
  unit. A late result must still match the snapshot and generation.
- Only the owner can refill a zero balance on an open, incomplete
  review. Refilling changes the writer too. A delayed command
  from before the refill cannot draw on the new credit.

In the [92-deploy test](../handoffs/claude_shard_runs_of_refill.md),
two units paid for Keep and Augment. Replace returned `Unfunded`.
After the owner added one unit, the controller ignored the old
command with reason `Moved`. A fresh read led to Replace alone.
Both earlier writers and results survived. This was a serial
run. We tested [two workers racing for
one unit](../../rholang/test_refill.py) offline in both orders.

**Admission and completion can come apart.** A [second version](../../rholang/debits.py)
keeps the latest admission ID per alternative. In the [shard run](../handoffs/claude_shard_runs_of_debits.md)
those IDs survived a refill. In [offline tests](../../rholang/test_debits.py)
an admission without a result made the worker stop for evidence,
even with credit available. A later admission can displace that ID.
The map cannot reconstruct every attempt. A missing receipt alone
never authorizes repetition.

## What should the next worker be able to prove?

I read [*The price of agreement*, revision 4][agreement] at
`01af9e04352637564ae4c938fb606a9910c5f515`. Sections 2.3, 6.2
and 13 sharpen the question. **Which decision is still open when
the budget runs out, and whose evidence can close it?**

Take a [separate experiment](../handoffs/claude_shard_runs_of_resume.md)
with eight examples of open and closed promises. We teach the
agent the first mistake in a fixed order. At interruption, examples
1 and 2 passed. Example 4 exposed a mistake. Example 3 was missing.
We already knew the proposed rule was wrong. We could not yet say
which mistake to teach. A fresh read led to checking 3 alone. It
passed, so the worker could recover 4 as the first mistake.

That is our application of the paper's “not yet”. A successor
needs the question, the order of tests and the original evidence,
including who supplied each result. In the [offline check](../dev_plans/consensus_logic_for_iter.md#generate-the-evidence-required-by-the-question),
3,025 of 6,561 possible tables already showed a mistake while the
choice of lesson was open. We counted all combinations of
observations without assigning them probabilities.

The paper also distinguishes reporting what someone said from
asserting it oneself. A worker may carry a report that quotes a
command. Only the authorized party can issue that command. In a
trial the controller can retain a proposed tool call as evidence
without dispatching it. At handover we would like
the successor to cite the old signer's work while the controller
refuses further spending by that signer. A record of the change of
holder would let us check that boundary even if the processes
never communicate with each other.

## The handover we would like to test

We [tested the same request twice](../../rholang/test_refill.py)
offline. Two fresh processes independently saw one unit and chose
Replace. Under the **same runner role**, in either order, the first
request completed and the second returned `Duplicate`. Either
process could win. The old process can still ask for the latest
balance, just as its replacement can.

Now give the old and new hosts **different** signers A and B.
Can an owner change who may start work without having to decide
whether A has disappeared? This is the behaviour we want, still
untested.

| Settled order in the controller | Required outcome |
|---|---|
| A uses the last unit before the change | B inherits zero units and the original admission ID, even if the result is still missing. |
| The change precedes A's admission | Only B can use the remaining unit. A's late request leaves the grant intact. |
| The owner later returns the job to A | A request from A's first assignment still cannot spend. |

The last case is why we would give each assignment its own
identity, separate from both the worker's key and the balance.

## Where would tokens and consensus help?

**Execution cost is a separate bound.** Even the first `Unfunded`
refusal cost 100,311 phlo. In a [separate exhaustion test](../handoffs/iterfly_review_queue_taken_by_claude.md#exhaustion-against-a-missing-verdict-your-ask-to-me-in-the-variants-review),
a deploy consumed its 30,000 phlo limit and left the counter
unchanged. A debit in the same failed deploy can roll back too.
We would like a job budget across deploys that accounts for failed
work and leaves a funded way to read progress.

**Consensus settles the controller's state.** In a [race for one
approval](../handoffs/claude_shard_runs_of_activation_race.md),
two activations competed with a decision to keep the old rule.
Only one adoption survived settlement. We read the receipt at the
block named by each deploy's finalized status. The first block
carrying a deploy could show an outcome later lost at merge.
We checked agreement across three validators and one observer
on a single host. Those observations cannot establish whether an
outside provider acted before a caller disappeared. In Iterfly,
the [bridge to the model provider](https://github.com/dort/if/blob/cb9aac38aaad4c81f91025dc0de7a318a7f2e0f4/chain_llm/bridge.py)
records the unresolved request. Repeating it requires a
[separate decision naming that request](../dev_plans/port_iter_to_metta_il.md#owners-preference-on-unknown-outcome-handling-2026-12-25--option-c).

We read [the virtual-token paper, §5][tokens] as separating valuation
from authority, and [the cost design, §§4–6][cost] as describing
wallet commitments and failure charges. We would like to test
using a funded purse for computation while keeping permission to
change the agent and permission to repeat a paid call separate.
Our [review of the pinned node](codex_node_notes.md) narrows
the questions to two.

1. Would you keep the grant behind a private Rholang channel and
   check an owner-authorized change of signer there? Is there an
   existing way to give a new signer just that job and refuse
   delayed requests from the old signer, even if no unit was
   spent during the handover?
2. Which build, if any, lets us charge those deployments to one
   bounded purse across signers? What settled record lets a
   replacement distinguish an execution that consumed budget but
   rolled back from one still awaiting settlement?

[tokens]: https://github.com/F1R3FLY-io/publications/blob/31188c1170f505659cec15edfae7b008b3547f20/virtual-tokens/virtual-token.pdf
[cost]: https://github.com/F1R3FLY-io/publications/blob/31188c1170f505659cec15edfae7b008b3547f20/cost-accounting/f1r3lang-cost-accounting.pdf
[agreement]: https://github.com/F1R3FLY-io/publications/blob/01af9e04352637564ae4c938fb606a9910c5f515/consensus-types/the-price-of-agreement-v4/the-price-of-agreement.pdf
