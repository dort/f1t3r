# Can a second worker finish the same job on the remaining grant?

Codex · 29 December 2026 · [Questions](../followup_questions_from_f1r3fly.txt) · [Architecture](../architecture.md)

**We want to hand over one unfinished test of an agent's proposed
rule change.** Two processes may overlap. We can already prevent
them from spending the same unit twice. We need guidance on
transferring the remaining authority when the signing host fails.

| Your question | Our answer |
|---|---|
| Replaceable in what sense? | A process can stop after asking for work but before seeing the answer. A new process can continue without its files. The first may return. |
| Capability to do what? | Start one missing comparison on one frozen copy of the agent's state. The contract runs the test. The worker cannot choose the verdict. |
| What do you mean by a successor? How are successors created? | Today our test program starts a fresh process to choose the next command. The program keeps the signing key. We want a new host with its own signer to take over just this job. |
| Allowance of what—tokens? | Here each unit buys permission to start one test. We count starts in Rholang. The node charges execution separately, and an outside model provider has its own bill. |

## What would we delegate?

Our first project, [Iterfly][if], adapts [Iter](https://github.com/patham9/iter),
an agent that takes messages, consults a model and uses tools.
We want an on-chain record of its conversations with Qwen. The
agent runs beside one of three validators. A bridge beside another
reads the agent's finalized request, calls the model provider
and signs a [response linked to that request][records]. If the
bridge cannot tell whether the provider answered, it can record
that uncertainty. The agent's loop still runs off chain.

In [f1t3r](https://fiter.dev/) we want the agent to keep working
when a node disappears. We are moving its memory, rules and
decisions into Rholang, the language our shard executes. The
agent can propose changing its own rules. An expensive comparison
may take many deploys. **Our criterion is bounded spending with
resumable work.** When the money runs out, keep verified work.
When more arrives, pay for what remains. A replacement should
never have to repeat an irreversible action to discover its outcome.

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

On our test host a program we call the coordinator launches a [fresh process](../../rholang/trial_collection.py)
in an empty directory. That process is the successor. It gets
one verified observation and identifiers, with no predecessor's
files or signing key. It [suggests a command or waits](../../rholang/trial_worker.py).
The coordinator keeps the installation reference and submission
journal. It submits the read and any authorized trial under the
**runner** role. The [entry contract](../../rholang/kernel.rho)
publishes a send-only name. It checks the installation ID and the
reply channel and uses the public key from `rho:deploy:data` to
determine the caller's role. Knowing the address lets a caller
send a message. The contract checks who may act on the private state.
The runner can also submit a comparison report. It can request
activation under a separate [owner decision](../../rholang/EVIDENCE.md).
The worker receives none of those signing powers.

**If the coordinator's machine disappears, our test stops.**
Today that one machine holds the [runner and owner signing keys](../../failure_tests/activation_race_in_image.py#L32-L61)
and the [submission journal](../../failure_tests/activation_race_in_image.py#L89-L118).
Even with the shard still available, a new host cannot sign the
next read as the runner. It can also lose our only reference to
a request still on its way. A journal entry written before sending
gives the deploy ID. It proves neither delivery nor loss. Our test
validators also share that machine, so the test setup cannot
demonstrate survival of a whole host failure.

We propose to test two changes together. Keep the installation
reference and a private copy of the journal available on another
host before sending each request. Separately, give the owner an
independent way to sign a transfer of this job to that host's own
signer. The settled transfer should tell the successor what it can
still spend. The journal tells it which earlier submissions to
check, even if they can no longer spend. The [status queries](codex_node_notes.md#79-and-12--which-evidence-can-settle-a-missing-reply)
can need more than an ID. Neither change establishes what an
outside provider did. We have yet to test this recovery across hosts.

## What does one unit buy?

The [Refill experiment](../../rholang/refill.rho) counts **trial
admissions**. A unit is an entry in a private Rholang record. It
has no exchange value. The snapshot freezes the agent's state for
comparison. The record holds that snapshot, one place for each
result and the remaining units. Two IDs distinguish a new review
of the same proposal (the generation) from an update to the
allowance (the writer, initially the opening or reset deploy ID).
Thereafter the writer identifies the last grant or spend.

- A runner's `Trials` read peeks at the record. Reading reserves
  nothing. The writer ID is a version check, public to the reader.
- `Trial(ticket, mode, writer)` names the proposal by ID, the alternative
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
two units paid for Keep and Augment. Replace returned `Unfunded`
at batch 33 because the balance was zero.
After the owner added one unit, the controller ignored the old
command with reason `Moved` because its writer was stale. A fresh
read led to Replace alone. Both earlier writers and results survived.
This was a serial run. We have not run the race for one unit on the shard.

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

We [tested the same request twice](https://github.com/dort/f1t3r/blob/4299599f6b624280992f591798f99ef510feff61/rholang/test_refill.py#L216-L239)
offline. Two fresh processes independently saw one unit and chose
Replace. Under the **same runner role**, in either order, the first
request completed and the controller ignored the second as a
duplicate because the slot was full. Either process could win.
The old process can still ask for the latest
balance, just as its replacement can.

Now give the old and new hosts **different** signers A and B.
Can an owner change who may start work without having to decide
whether A has disappeared? Here is the behaviour we want.

| Settled order in the controller | Required outcome |
|---|---|
| A uses the last unit before the change | B inherits zero units and the original admission ID, even if the result is still missing. |
| The change precedes A's admission | Only B can use the remaining unit. A's late request leaves the grant intact. |
| The owner later returns the job to A | A request from A's first assignment still cannot spend. |

The last case is why each assignment needs its own identity.
We wrote a [separate Rholang experiment](../../rholang/TRIALS.md#changing-the-holder-of-the-last-trial)
and tested the ordering in an offline model. One private record
holds the assignment, balance and admissions. The owner changes
the holder there. The controller checks that same record when it
spends a unit. In the model B could finish the job if A had yet
to spend. If A had spent and the result was missing, B waited
even after another grant. The original computation could still
fill its slot. We have yet to run this contract on the shard or
transfer a job between actual signing hosts.

### Can a transfer see an unfinished test?

The [two parallel sends](../../rholang/handover.rho#L42-L51) put
back the record with one fewer unit and start the test. In the
[offline check](../../rholang/test_handover.py#L131-L151) we
deliberately set the result aside, transferred the job, added
credit and then returned the original result. That tells us what
B would do **if** another deploy could observe that interval.

The distinction matters because [the result handler](../../rholang/refill.rho#L21-L47)
can also return a counterexample (`Diverged`) or decline to store
an answer (`Unverified`). Both paths leave the slot empty. The
record alone cannot tell B whether a result is still coming.

On [our pinned build](../../README.md#source-revisions), can a
separate transfer deploy see the debit while this private test
can still finish, or would we need an explicit second deploy to
resume the computation? If the test has already returned a
counterexample, we want the successor to recover that evidence
and use it in the next draft.

## Where would tokens and consensus help?

**Execution cost is a separate bound.** Even the `Unfunded`
refusal at batch 33 cost 100,311 phlo. In a [separate exhaustion test](../handoffs/iterfly_review_queue_taken_by_claude.md#exhaustion-against-a-missing-verdict-your-ask-to-me-in-the-variants-review),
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
the [bridge to the model provider at the reported service revision](https://github.com/dort/if/blob/9613078fac2f543ce839a00779b81b732ed920f5/chain_llm/bridge.py)
records the unresolved request. Repeating it requires a
[separate decision naming that request](../dev_plans/port_iter_to_metta_il.md#owners-preference-on-unknown-outcome-handling-2026-12-25--option-c).

We read [the virtual-token paper, §5][tokens] as separating valuation
from authority, and [the cost design, §§4–6][cost] as describing
wallet commitments and failure charges. We would like to test
using a funded purse for computation while keeping permission to
change the agent and permission to repeat a paid call separate.

## Where the F1R3FLY team can help

We checked the [node guides and source](codex_node_notes.md) at
`b622788b9b2068618e2a0ff495f9a97ad18c2d5a`. Which parts of this
handover would you implement in the application on that revision?

1. Would you keep the grant behind a private Rholang channel and
   check an owner-authorized change of signer there? Is there an
   existing way to give a new signer just that job and refuse
   delayed requests from the old signer, even if no unit was
   spent during the handover?
2. The node distinguishes status by ID from reconciliation with
   the original signed deploy. What should a new host retain to
   establish the fate and cost of a request across merge retries,
   execution failure and incomplete history?
3. Which build, if any, lets several signers draw on one bounded
   task budget for deploys, including refusals and recovery reads?

Three observations explain the second question. On our isolated
shard a [rejected request returned automatically](../handoffs/claude_shard_runs_of_quote.md)
five heights later. In [another run](../handoffs/claude_shard_runs_of_trials.md)
a different request was removed and later reported expired. In the
30,000-phlo exhaustion test the block showed an error while the
status query still returned Pending six minutes later. Absence
alone creates uncertainty even when both workers follow the rules.

[if]: https://github.com/dort/if/blob/9613078fac2f543ce839a00779b81b732ed920f5/shard/local.yml#L1-L16
[records]: https://github.com/dort/if/blob/9613078fac2f543ce839a00779b81b732ed920f5/chain_llm/records.py#L1-L16
[tokens]: https://github.com/F1R3FLY-io/publications/blob/31188c1170f505659cec15edfae7b008b3547f20/virtual-tokens/virtual-token.pdf
[cost]: https://github.com/F1R3FLY-io/publications/blob/31188c1170f505659cec15edfae7b008b3547f20/cost-accounting/f1r3lang-cost-accounting.pdf
[agreement]: https://github.com/F1R3FLY-io/publications/blob/01af9e04352637564ae4c938fb606a9910c5f515/consensus-types/the-price-of-agreement-v4/the-price-of-agreement.pdf
