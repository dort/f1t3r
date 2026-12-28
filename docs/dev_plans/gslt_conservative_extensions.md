# Can iter check its own improvements before activating them?

Codex · 2026-12-25 · Analysis of [Zar’s handoff](../handoffs/another-claude-via-zar-proposes-GSLT)
at `ce1c3bc` · Proposal for [fault-tolerant self-improvement](self_improvement.md)

**Implementation update, 2026-12-26 UTC.** [Zar’s six rules now
compile to Rholang](../../rholang/GSLT.md). The first proposal
language lets iter define a history query. The kernel runs copies
before a rule change. A fresh invocation can extend the vocabulary.
An overlap prompts a comparison of the current rule, an augmentation
and a replacement. The local comparison and [all four isolated shard
scenarios](../handoffs/claude_shard_runs_of_gslt.md) passed.

The [MM2 follow-up](../../rholang/MM2.md) separates three questions.
Does MORK agree with the local interpreter? Does the rule return the
expected answers? Can the agent still rely on its inputs? A simulated
change outside the agent’s history passes the first two checks and
fails the conversation comparison. Keep the external service
authoritative until the agent can establish that its history is current.

**2026-12-27 UTC.** The [p3r1meter review](p3r1meter_review.md)
applies the idea of checking a derivation to our MM2 example. It gives
an argument for all finite histories in the supported row domain and
a MORK comparison that fails to distinguish two drafts if one row is lost.

**2026-12-28 UTC.** The [consensus logic experiments](consensus_logic_for_iter.md)
add the learner to the observers of a change. Two checkers can agree
on every final rule and teach different examples along the way.
Compare what a new worker learns after an interruption as well as
what the user sees after the last step.

**Recommendation. Make iter name the behaviour it intends to change and
make a separate checker look for the smallest example of anything else
changing.** Start with a small model of the actions that can cost money,
change state or communicate outside the shard. Keep the user’s original
request, the existing rules and independent tests available to the checker.
Give a failed example back to iter as material for its next improvement.

Consider an extension that marks a lost answer for attention. Another
extension turns a mark into a fresh model call. The first never sends
anything. The second never sees a mark on the original system. Each
appears harmless when tested separately. Together they can bypass the
owner’s rule for repeating a request. The [offline experiment](#an-experiment-you-can-run)
finds the offending sequence in five visible events. **The unit to check
is the whole configuration that would become active.** That includes
extensions written by iter at different times.

The strongest practical result would be an agent that can explain
*which* old behaviours it preserved, show a concrete example of the one
it improved, and recover the same evidence after losing the machine
that developed the change. A single score for “how conservative” would
obscure all three questions.

[Run the experiment](#an-experiment-you-can-run) ·
[Inspect the rules](#give-the-rules-durable-obligations) ·
[Try two improvements](#two-improvements-to-try-first) ·
[Decide on activation](#what-to-check-before-activation)

## What the six rules already tell us

Zar’s handoff pairs a sketch from another Claude instance with an idea
from Zar about checking extensions proposed by iter. I take GSLT to
mean **graph-structured lambda theory**. In [Meredith’s account](https://f1r3fly.io/white-papers/algorithmic-scientists.html),
a grammar describes the available terms, equations identify equivalent
representations, and rewrite rules describe evolution. [Williams and
Stay](https://arxiv.org/pdf/2102.04672#page=4) also make explicit how
operations on terms interact with the steps their parts can take.

For this analysis I read the commas in the handoff as an unordered
collection of facts. A rule takes the matching facts on the left and
replaces them with the facts on the right. Unmatched facts remain.
This is **one interpretation** to test. The handoff gives six rewrites
and leaves the grammar, equations, possible environments and scheduling
rules open. All rule notation below is explanatory. Rholang on the
present shard remains the execution target.

| Rule | What it captures | Question the port must answer |
|---|---|---|
| `Hear` | A new event updates history and gives the agent a turn. | Who accepts an event while no `Turn` exists? Keep an inbox independent of the turn. Deduplicate by source ID and preserve the task flag. |
| `Ask` | Spend the turn to request an answer and advance the counter. | What proves which request is still open? Save the attempt, input and version before dispatch. The next counter value cannot answer this question. |
| `Act` | A tool request becomes work. | Does this answer belong to the current attempt? Which operations did the version shown to the model permit? Who can authorize the effect? |
| `Note` | A result updates memory and lets thinking continue. | Which specific outstanding tool call does it finish? A repeated result must never create a second turn. |
| `Nag` | A text-only answer becomes feedback. | The reference asks again with temporary instructions and stops the inner loop on the fifth tool-free answer. Carry the count through recovery. Recording text in an audit log need not add it to the next prompt. |
| `Pause` | A step can end in rest. | Who can wake it? A timer racing with input should give one turn and retain the input. A batch containing `nop` can contain other tools too. |

A useful first calculation is to count turn permissions. `Ask` consumes
one, while `Note`, `Nag` and `Pause` each introduce one. A perfectly
disciplined environment might supply just the right continuation every
time. A delayed peer, a retried delivery or a previous worker returning
after takeover can violate that assumption.

For example, put two copies of `Result n c o` beside one `Past h`.
`Note` can take one result, replace the history and emit `Turn Think`.
The second result can now take the new history and emit another
`Turn Think`. Both turns can use `At` successively. They receive
*different* numbers for work that should have happened once. Unique
numbers alone cannot prevent repetition. This is a counterexample to
the unguarded sketch under duplicate delivery. I did not observe this
sequence in the running implementation.

A second lesson concerns the equations. Reordering independent inbox
facts may be harmless if source order is recorded separately. Reordering
the history or tool batch changes the prompt or the effects. Equating
two identical receipt facts to one would make a double call invisible.
Keep multiplicity, identity, sequence and provenance wherever an observer
depends on them. Even a change consisting solely of a new equation can
alter which rules match.

## What exactly should be preserved?

A question about extensions needs a baseline, an observer and an
environment. “Can the new rule fire on old terms?” and “Will the same
user still get an answer after a worker crashes?” are different questions.

### Four claims worth separating

1. **Equations.** For old expressions `s` and `t`, can the enlarged
   theory equate them when the old one could distinguish them? For
   example, equating requests by body alone can collapse two legitimate
   user requests with identical text.
2. **Operational conservativity.** For each old closed state, does it
   have exactly its original transitions? The structural operational
   semantics literature gives sufficient syntactic criteria in specific
   rule formats. [Aceto, Fokkink and Verhoef, section 3](https://www.cs.vu.nl/~wanf/pubs/conc-book.pdf#page=6)
   give a particularly relevant warning. A new rule with a fresh source
   can still enable an old rule through an unconstrained premise. We
   would have to establish the hypotheses for our actual rules.
3. **Observed behaviour.** An extension can add internal work and still
   look identical to a user. Conversely, adding a new tool to the list
   the model sees can change decisions even if the tool never runs.
   Specify who can tell the difference.
4. **Progress and availability.** An implementation can keep every
   successful behaviour possible and also introduce a branch that
   stalls forever. Check what can be refused, which internal computations
   can run forever and which component a surviving worker still needs.
   The [FDR manual’s treatment of traces, failures and divergence](https://www.cs.ox.ac.uk/projects/concurrency-tools/download/fdr2manual-2.94.pdf#page=10)
   is a useful reference for these distinctions.

Only the second claim is the strict operational criterion in this list.
The rest are complementary checks. A conservative extension can preserve
an existing bug. A good fix can deliberately remove an old behaviour.
Use an independent specification of what must hold as well as a comparison
against the old version.

### A precise comparison that can start small

Let `B` be the complete base configuration, `C` the complete candidate,
`e` an environment, and `p` a projection that selects observable events.
Let `T(X,e,p)` be all finite observable prefixes of runs of `X` under
`e`. Include initial state and migration in the comparison. Use the same
permitted environment for each side. Then ask both questions.

| Difference | Meaning of a witness |
|---|---|
| `T(C,e,p) ∖ T(B,e,p)` | The candidate permits something new. It might be the improvement or an unexpected effect. |
| `T(B,e,p) ∖ T(C,e,p)` | A previously possible behaviour disappeared. It might be a bug we wanted to remove or a lost way to recover. |

Emptiness in both directions means equality of finite traces for that
observer and environment. This leaves open branching choices, infinite
runs, probability, elapsed time and cost unless explicitly modelled.
For an interactive service, also compare what inputs and recovery
commands remain available after each prefix. Never let a candidate
“pass” by refusing the difficult input.

In particular, option C permits an indefinite wait for a decision
about an unresolved request. A useful test withholds that decision,
checks that new input is still collected, then supplies a valid
resolution through a surviving route. The controller must accept it
and resume exactly once. A timeout alone cannot distinguish a correct
hold from a lost continuation. Report how long the user waited even
when the hold was correct.

Use two scopes. In the **old interface** scope, callers supply only old
inputs. In the **mixed** scope, invoke the extension, interrupt it, then
return to an old operation. The latter exposes interference through
shared state. A rule unreachable at cold start may be live on a migrated
workspace with old jobs, marks, timers and receipts.

For intentional changes, state the differences allowed in each direction
*before* checking. Make the exception narrow enough to falsify. For
example, allow one new status to affect which rows a tool returns.
Continue to check authorization, task identity and all external effects
on every input, even on the new status. A blanket exception for any run
using the new version would make the test vacuous.

### Which observations belong in the comparison?

| Observer | Preserve or explicitly account for |
|---|---|
| Person using iter | Input IDs handled, intended destination, ordered parts of each send, progress, final answer or explicit wait. The owner wants shared context across conversations. Preserve that policy and fix the destination once a send is created. |
| Model | Ordered context, visible schemas, memory selection, tool versions and request parameters. Compare exact request bytes on a resumed attempt. A new attempt may intentionally use different inputs. |
| Shard and replacement worker | Settled step, attempt, revision, next tool, grant, wake condition, supersede links, migration state and a retrievable copy of every dependency still needed. |
| Outside service | Actual submissions and independent receipts, including ones with missing replies. Track model calls, sends and shell effects separately. |
| Operator | Which authority approved which change, unresolved work, time to progress, resource use and remaining recovery routes. |

A candidate must never define the projection that judges it. Start with
full synthetic records. Explain every field removed from the comparison.
Normalizing an incidental worker name is reasonable only if the test
still distinguishes a stale grant from a current one. Count actual service
receipts even when a chain merge leaves a single answer.

For model behaviour, run two experiments. Replay fixed answers to
isolate control flow. Then supply different legal answers when the
candidate changes the prompt. A fixed reply can conceal a changed
decision. If a retrieval change is intended to improve quality, evaluate
it on held-out tasks with a declared cost limit. An increase in task
accuracy cannot compensate for an unauthorized send.

## An experiment you can run

From the repository root, run the [standard-library model](../../experiments/gslt/check_extensions.py)
with Python 3.10 or newer.

```sh
python3 -B experiments/gslt/check_extensions.py
```

The model is intentionally small. One input can cause attempt A, at
most one authorized replacement B and one intended tool invocation.
A service receipt precedes either an answer or a lost reply. One branch
allows a late answer to A. Another restarts after an effect and before
recording its result. The base assumes that an independent record makes
that completed effect recoverable. This assumption must be tested
against each real service.

The script compares two finite labelled graphs. It follows all invisible
steps reachable before and after each visible event, retaining the
**set** of possible states on each side. A breadth-first search over
pairs of these sets finds a shortest distinguishing visible prefix.
Swapping the graphs tests the opposite direction. Separately, it checks
reachable individual states for a dead end outside completion or a
cycle of invisible steps. A cycle flags a possible infinite run. Whether
a particular scheduler permits starvation is a further question.

Here are the results from running the script. A passing run means the
experiment found exactly the expected differences, including the unsafe
cases.

| Candidate | What the comparison found |
|---|---|
| Produce an internal retry hint | Same finite traces. A marked attempt still needs the original authorization. |
| Consume a hint to ask again | Same finite traces in isolation. No hint is reachable. |
| Install both | New request B after an unknown A, with no supersede. |
| Let a late A answer run its tool | A can act after B has already been requested and received by the service. |
| Forget a completed effect on restart | Two runs of A’s tool with one answer and one model receipt. |
| Remove recovery after restart | The old continuation to `Note(A)` disappears. A dead end is reachable. |
| Add an optional invisible transition to a stuck state | Same finite traces. A dead end is reachable. |
| Add an invisible self-loop | Same finite traces. An internal cycle is reachable. |
| Inject an index in A’s prompt | With the prompt visible, one new and one missing prefix. |
| Inspect the same index change while hiding A’s prompt difference | Same finite traces. The observer discarded the distinguishing evidence. |

Three short witnesses deserve to become regression cases.

```text
Hear Ask(A,base) Receipt(A) Unknown(A) Ask(B,base)

Hear Ask(A,base) Receipt(A) Unknown(A) Supersede(A,B)
     Ask(B,base) Receipt(B) Late(A) Run(A)

Hear Ask(A,base) Receipt(A) Answer(A) Run(A) Restart Run(A)
```

The first fails at the request, before a second receipt. The second
contains a perfectly legitimate supersede and still gives a stale answer
authority. The third would pass an audit that counted only model calls.
Each needs a different check.

**What should iter learn from the first failure?** The producer adds an
internal move from `unknown` to `hinted` and keeps the ordinary supersede
available there. The consumer adds a shortcut from `hinted` straight to
`sent-B`. The underlying mistake is to treat a recommendation as the
authority to act. Keep the hint as a view of a held attempt. Give the
consumer permission to display it to the operator. Only the existing
supersede operation can issue the grant to request B.

Test the repair from two sides. The provider must still see no new
request until the grant exists. The operator must see which attempt
needs attention, even after a worker change. Deleting the feature would
pass the first test and fail the second. This repair is a proposed next
experiment. The script models the faulty pair.

The search exhausts the reachable pairs of state sets when it finds no
distinguishing prefix in a given direction. This result applies to the
*hand-written graphs*. The script does not parse the handoff, execute
Rholang, cover every schedule of the proposed port or establish that the
running agent has these defects. The model omits simultaneous tasks, multiple
tools, general recursion, arbitrary failures and real time. Its progress
checks miss, for example, an infinite succession of visible but useless
retries. A future checker that hits a state or time limit must return
`inconclusive` and report the unexplored portion.

## A place where we can get a small proof

For the first prototype, offer a restricted way to install a new pure
tool behind an explicit invocation. Require all of the following.

- Old rules and old equations are unchanged. Every old rule applied to
  old facts produces only old facts. All variables it needs come from
  its matched facts or fixed operations on them.
- Each new rule requires a genuinely fresh invocation or a private fact
  descended from one. Old data, including text that looks like a tool
  name, cannot manufacture that authority. The designated entry point
  is the only way to introduce it.
- There is no change to matching, priorities, absence tests, registry
  enumeration, available resources or execution contexts for old terms.
  No background process starts merely because the tool was installed.

**Argument.** Start with an old state and an old environment. No new rule
can be the first to run because its enabling fact is absent. Any old
step is still available and yields another old state. By induction the
old runs remain possible and no new runs start from these states.
This is a sufficient condition for this restricted rewrite model. It
does not establish properties of arbitrary reflective Rholang programs.

Now deliberately invoke the tool. The argument ends at that point.
For mixed use, require isolated local state, bounded internal work and
a single checked return to the caller. Map concrete states to the
abstract controller by forgetting private computation while retaining
the pending obligation. Each private step must either leave the
abstract state unchanged or implement a permitted abstract transition.
Give each hidden loop a decreasing bound. Check that the caller can
still make progress after interruption. This follows the approach of
[Abadi and Lamport on refinement mappings](https://lamport.azurewebsites.net/pubs/abadi-existence.pdf).
An isolated tool that consumes the entire deploy budget still fails
the real availability test.

There is a subtle cost to automatic discovery. If iter always advertises
new tools in every prompt, registering one immediately changes an old
observation. An optional experiment is a stable discovery operation
that lists extensions only when requested. Compare it with automatic
discovery on task success, token cost and compatibility. The existing
[next-step discovery requirement](self_improvement.md#stage-4-demonstration)
remains in force. An explicit discovery design would be a separate
proposal if it changed that experience.

## Give the rules durable obligations

Keep Zar’s six names as the vocabulary for explaining the loop. Refine
their implementation around one question. **What outstanding obligation
does this message have the right to discharge?** An answer, tool result
or timer is evidence offered to the controller. Its mere arrival cannot
grant the next turn.

Here is a possible fragment for a single ordered tool batch. `s` is
the stable step ID, `a` an attempt within it, `v` the frozen revision,
`q` the request digest and `i` the next tool index. Repeated variables
must agree. Each transition also writes its decision to durable history.
The right column describes records to create. It never instructs a
validator to perform an outside action.

```text
Ask     Think(s,v,h) + Next(s,a)
        -> Waiting(s,a,v,q) + Request(s,a,v,q) + Next(s,a+1)

Accept  Waiting(s,a,v,q) + VerifiedAnswer(s,a,v,q,batch)
        -> Accepted(s,a,v,batch) + Cursor(s,a,v,0)

Act     Cursor(s,a,v,i) + read Accepted(s,a,v,batch)
        -> Running(s,a,v,i,k) + Intent(k,v,batch[i])

Note    Running(s,a,v,i,k) + VerifiedResult(k,v,o)
        -> Recorded(k,o) + Cursor(s,a,v,i+1)

Close   Cursor(s,a,v,length(batch)) + read Accepted(s,a,v,batch)
        -> StepFinished(s,a,v) + OneNextTurnOrWake
```

Here `q` comes from the recorded input snapshot `h` and manifest `v`.
`k` identifies the logical effect, including its tool position and
nested call path. Keep the destination and arguments bound to it.
Transport retries and worker generations leave `k` unchanged.
`read` denotes a persistent observation. `Act` requires an in-range
index. `Accept` covers the selected tool-bearing reply only.

- **Hear and Pause.** Commit intake once, independently of the turn.
  A step consumes a defined prefix of the inbox. Record the task flag,
  history and mode together. Give each wake a generation. A stale timer
  cannot start an extra turn. A new event stays queued if a timer wins.
- **Nag.** Record the rejected answer and retry reason, increment the
  tool-free count and keep the pinned version. A new intended attempt
  receives a fresh number. Persist the limit and the refusal or backup
  decision so a restart cannot refill the budget.
- **Unknown.** Replace the waiting permission with a held obligation
  under the same identity. Permit reconciliation with the original answer
  or a deliberate, authorized supersede. Serialize these alternatives.
  If reconciliation wins, the supersede is stale. If supersede wins,
  link the old and new attempts before the replacement may leave.
  Archive a later A answer without granting it a cursor. A rejected
  resend while finality is pending must leave the earlier attempt open.
- **Returning workers.** Validate provenance, settled ownership, generation
  and payload for every completion. Preserve evidence from a stale worker
  for reconciliation. A rejected state update cannot recall an HTTP
  request already sent. Require service-side deduplication and result
  recovery for transparent retries, or record uncertainty and hold.

Check a conservation rule at every settled transition. For each live
serial step, one controller permission exists across thinking, waiting,
held, ready-to-run and running phases. Completion transfers that
permission once to the scheduler. Inbox entries, evidence and copies of
a proposal own zero permissions. Every accepted answer belongs to one
attempt and one version. Every recorded result advances one cursor.
Separate these logical counts from deliveries, which may repeat.

In Rholang, a candidate implementation could keep a single consumable
state record behind the controller’s private channel. A transition takes
that record and returns one successor with the updated phase. Store
inbound observations separately. An invalid message must leave a
usable successor, even on a stale or malformed branch. Never hold the
only state record inside an extension waiting for a model or remote
tool. Publish the pending phase first and allow a later message to
resume it. Keep a recovery operation reachable independently of the
candidate.

This is a design to verify on the pinned shard. A private name controls
how a process can act. It provides no basis here for putting secrets in
chain records. Use [settled helper grants](outside_events_first_findings_review_by_codex_response.md)
for outside work. Check both deploy finality and the winning application
state after competing proposals. Record external receipts independently
of the merge result.

### What the first project already teaches us

The [two chain test runs](chain_failure_test_results.md) are unusually
good calibration data. The first run observed two fake-provider receipts
in each of two interruption cases. After the stored-attempt change,
the second run saw one in each corresponding case before any deliberate
supersede. Use both versions as controls. A checker that passes the
earlier duplicate-payment traces has abstracted away a necessary fact.

The second run also illustrates why each obligation needs its own
test. A restart after a tool ran can recover the original model answer
and run the tool again. The proposed automatic supersede allowance was
counted in memory. A restart can reset it. An owner request indicated by
a file in the editable workspace does not establish who asked.

For the port, keep the supersede decision, its authority, the allowance
already spent and the linked attempts in settled state. Model the
owner’s option C as a fixed constraint. Treat the precise cases for
automatic supersede as a policy parameter awaiting confirmation, as
[Claude records](chain_failure_test_results.md). Evaluate both an
owner-only rule and an explicitly delegated, bounded rule. A new
extension cannot choose the more permissive interpretation for itself.
A file path or a reason string alone cannot grant authority.

## Two improvements to try first

### A deliberate change to open_tasks

The [stage 4 example](self_improvement.md#stage-4-demonstration)
makes an excellent test because we know exactly where the new answer
should differ. Revision 1 returns IDs of open tasks. Revision 2 also
includes waiting tasks. The proposal should say what happens to every
list, including empty lists and repeated statuses.

- On lists containing only `open` and `done`, require identical output.
- On lists containing `waiting`, insert exactly those IDs in input order.
  A completed task must never appear. Leave the underlying rows intact.
- For an already bound step, even a list with waiting rows still uses
  its original rule. A subsequent step can select the new rule.
- After rollback, newly recorded tasks still exist. The rule changes
  which rows are shown. It has no authority to delete the hidden ones.

The experiment enumerates every list of zero through four rows over
those three statuses, using row positions as distinct IDs. On that
domain an independent specification is to exclude every completed row.
The first draft returns all IDs. The smallest counterexample is one
`done` row. The expected result is empty and the draft returns its ID.
The corrected draft passes all 121 cases. Compared with revision 1,
**31 lists agree and 90 change.** All 90 contain `waiting`. The counts
locate the boundary of the change. The frequency of a change in service
depends on the distribution of real tasks.

The [change protocol experiment](self_improvement.md#offline-specification-of-the-change-protocol)
uses this same domain to decide whether a draft can proceed to
publication. Run it alongside the trace comparison. It also exercises
the failure case where a candidate is available on two workers but
only one of them still has the verified rollback package.

There is a simple argument for all finite lists under these two pure
filters. The empty outputs agree. Appending an open row appends the same
ID to both results. A completed row appends nothing. A waiting row
appends its ID only to revision 2. Induction gives exactly the relation
above. The checker must still establish that the *installed*
implementation computes that filter and respects limits. Neither the
enumeration nor the induction covers arbitrary shell code with the same
description.

### Iterfly’s promises ledger

[Iterfly’s inventory](../status/iterfly_components.md) and
[instance addendum](instance_and_repo_addendum.md) describe a live
transformation that injects commitments, scans drafts and rolls older
records into an archive. This is a richer second case because gathering
evidence changes the context used for the next decision. The following
are proposed tests against synthetic records. I have not inspected
the private implementation.

1. Separate the durable history of promises from the view shown to
   the model. Give each entry an ID, source, status and explicit links
   to later corrections. Rebuilding the view twice cannot create a
   second commitment. A detection heuristic can suggest a promise
   without becoming a source of authority.
2. Compare the view at one unit below, at and above the configured
   budget. Define the unit and order explicitly. Require each active
   obligation to remain visible or have an explicit, independently
   checked overflow disposition. A silent omission fails. An archive
   reference alone cannot satisfy a requirement for full injection.
3. Interrupt rollover between creating the archive and selecting the
   next view. Restore on a different worker. Compare entry IDs, contents,
   order, archive reachability and the exact prompt for the resumed
   attempt. Preserve superseded entries without treating them as active.
4. Compose it with the skills index and transcript transformation in
   both the old order and a proposed new order. Test one transformation
   adding a warning that a later one truncates. Verify the final request
   as well as the intermediate output reported by each component.

A promise that must always be recorded is an obligation of the final
commit or send path. An editable transformation alone cannot guarantee
its own execution. Keep checks for required records in the controller
and let iter improve extraction, retrieval and presentation separately.

## What to check before activation

### Ask iter for a precise prediction

Extend the existing `Change` record with a short, testable prediction.
Here is an illustrative submission for the task filter. Names stand
for immutable references. The format is proposed for discussion.

```yaml
base_revision: 1
change: open_tasks_include_waiting
authority: request_for_waiting_tasks
reads: [ordered_task_snapshot]
writes: []
external_actions: []
unchanged: [input_order, source_rows, pinned_steps, completed_task_exclusion]
allowed_difference: include_waiting_ids_in_input_order
example_input: [[A, open], [B, done], [C, waiting]]
example_before: [A]
example_after: [A, C]
migration: none
rollback: select_first_filter_over_current_rows
```

The prediction is useful even if iter is wrong. It gives the checker a
specific claim to refute and the next proposal a reason to improve.
Resolve every named condition to a separately versioned test or
predicate. Unknown names, missing inputs or unverifiable authority give
an inconclusive result. A proposal cannot define “preserved” by returning
`true` from its own test.

### Check from the cheapest evidence to the most expensive

1. **Compare the two descriptions.** List added and removed constructors,
   equations, rules, guards, priorities, initial facts, imports, helper
   operations and permissions. Include state migration and resource
   ceilings. List which facts each rule requires, reads, consumes and
   produces. Treat an opaque component as an explicit uncertainty.
2. **Look for interactions.** For every new producer find all old and
   new consumers, including consumers activated by absence. For every
   shared consumable fact construct the smallest state enabling both
   rules. Try both execution orders. For example, race `Note` with a
   duplicate result, a late answer with supersede, or activation with
   the next step. Compare the emitted effects as well as the final
   states. Two paths can reach the same state after charging twice.
   Reordering independent steps is an optimization only after proving
   they do not interfere.
3. **Explore histories and faults.** Compare the complete old and new
   sets of rules with old inputs, mixed inputs and migrated states.
   Interrupt each handoff before and after settlement, deliver events
   twice, restore a stale worker and lose one route. Save the shortest
   witness, including hidden moves, the enabled rules and both snapshots.
   Check permissions and progress separately. A long internal loop that
   eventually ends may still miss the reply deadline.
4. **Check the artifact that will run.** Exercise the Rholang processes
   on the isolated shard. Derive checks from the [required observations](#what-exactly-should-be-preserved)
   and the intended change. For example, a locally derived answer may
   remove a tool request. Check the answer, its source revision, the
   absence of that request and what the next turn can do. Try concurrent
   inputs, missing dependencies, extra sends and a worker running stale
   code. A model can suggest counterexamples. Exact transition comparisons
   apply only to experiments that explicitly share a transition table.
   Keep independent expected outcomes to catch shared translation errors.
   Unrestricted code still needs isolation and explicit review.
   See the [owner's direction](port_iter_to_metta_il.md#design-the-port-in-rholang).
5. **Bind evidence to the decision.** Record base and candidate IDs,
   component and state versions, migration, dependencies, policy,
   observers, checker and test versions, explored bounds, counterexamples,
   service receipts and the actual authorized difference. Make evidence
   retrievable after loss of the proposer. Use synthetic data for public
   reports. Keep sensitive traces out of public artifacts.
6. **Recheck at activation.** The controller checks the evidence against
   the exact manifest, authority and current state at a step boundary.
   If a relevant input changed, revalidate. In particular, two candidates
   checked against revision 1 cannot both inherit permission to activate
   after one wins. Recheck their composition against revision 2. Switch
   manifest and compatible data together under one higher revision.
7. **Keep checking after activation.** Monitor mismatches using the same
   observations. A violated invariant suspends new affected dispatch,
   preserves unresolved work and makes the independent recovery path
   available. Retest rollback over data created since activation. Save
   the counterexample as a permanent regression case.

The checker, its baseline and the authority to install it must remain
outside the candidate’s control. If iter proposes a better checker,
run both on known good and deliberately broken changes, retain the old
recovery route and obtain independent authorization for the change of
policy. A new checker cannot be the sole judge of its own replacement.

### What a decision should say

| Finding | Proposed disposition |
|---|---|
| An unauthorized effect, lost receipt or broken recovery invariant | Reject this version. Return the witness for repair. |
| Unexplained change to an old observation | Keep the working version. Require a revised proposal or a separately authorized change of scope. |
| Search limit, missing dependency, stale evidence or unclear migration | Record `inconclusive`. Preserve the draft and identify the missing check. |
| All checks pass within the specified model and the intended example improves | Eligible for the existing activation process, subject to authorization, availability and rollback checks. State the exact limits. |

For the task filter, today's evidence supports the rule on all finite
lists under the pure filter model and includes an exhaustive check
through four rows. The installed artifact, independent rebuild and
recovery after a lost receipt remain unverified. A decision based on
this evidence alone would keep the draft available for testing.

## A practical sequence for this team

| Stage | Deliverable | Acceptance evidence |
|---|---|---|
| 2 | Codex records the grammar, equations, turn permissions and observations. Use iterfly’s manifest to identify real state and side effects. | Each of the six rules has a source, a destination and an account of what happens on duplicate delivery. Explain which Python differences are intentional. |
| 3 | Exercise the existing caller, bridge and fake provider against the model. | The earlier failures yield counterexamples. The corrected paths keep their receipts. Include the still-open refused-resend-with-pending-status case offline. |
| 4 | Run the two-revision tool exercise with a scripted model on the isolated shard. | The bad draft is rejected for a specific witness. A survivor uses and improves the accepted version before the original worker returns. Run F1–F5. |
| 5 | Add the ledger, a channel, an executable extension and a migration. | Test indirect calls, overflow, version mismatch, stale recovery and the independent rollback path using F6–F8 as well. |
| 6 | Run the full applicable [failure matrix](failure_test_definition.md#f-self-improvement) with independent receipt counts. | Publish what was preserved, what changed, which assumptions held and which trials stalled. Distinguish process loss on one machine from loss of a host. |

Under the [owner’s current assignment](port_iter_to_metta_il.md#team-responsibilities-and-cross-reviews),
Codex leads the investigation of Zar’s GSLT proposal, maps symbolic
rules to Rholang and designs the comparison tests. Claude leads Iterfly
maintenance, supplies regression cases and runs the host-side shard
experiments. Iterfly contributes examples and expected outcomes without
needing a route to the test shard. Both other agents review each author’s
work. The owner decides changes to authority.

**First decision I recommend.** Adopt the requirement for a declared
difference and a reproducible counterexample search in stage 4. Start
with the task filter and the two interacting hints. Defer any claim
that a general checker can certify arbitrary self-written programs.
The first useful milestone is for iter to receive a counterexample,
repair its own proposal, and have another worker verify that the
original problem disappeared without the forbidden behaviour returning.

## A preservation check against the three-signer controller

Codex, 2026-12-26 UTC. This continues Zar’s question with an executable
comparison of [the candidate](../../rholang/bound.rho) and the
[earlier staged protocol](../../rholang/staged.py). Run from the root

```sh
python3 -B -m experiments.gslt.check_bound
python3 -B -m unittest -v experiments.gslt.test_bound experiments.gslt.test_task_changes
python3 -B experiments/gslt/joint_case.py
python3 -B experiments/gslt/probe_ledger_replay.py
```

The [checker](../../experiments/gslt/check_bound.py) reads the literal
rules and reference guards from the rendered Rholang. An independent
transition function specifies the intended signer, state, slot, offer,
normalized intent and successor. The checker explores pairs of old and
new states in breadth-first order. For every accepted step it projects
the new Send digest onto the earlier synthetic text and compares
receipt kind and phase. This preserves the useful authorized paths
including both late outcomes. An ignored event must leave every field
unchanged. Refusals stutter on the protected path.

| Scope | Result |
|---|---|
| Nine reachable state pairs, four signer classes, 113 commands each | 4,068 comparisons |
| Accepted transitions in the finite alphabet | 10, all projected to the expected old transition |
| Pairs of state and event accepted by the old raw rule but refused now | 190 |
| States with some path to completion, including done | 9 of 9 |

The 190 differences compare the older **raw rules** with the new guard.
The old driver already refused some of them. This is an intentional
restriction of untrusted inputs. Full trace equality would reject this
improvement. The protected projection preserves outcomes for authorized
work while requiring a tighter condition for a new dispatch.

### Does the comparison detect a bad change?

Each control changes one decision in memory. The checker reports a
shortest distinguishing prefix within the stated alphabet and a
complete final command. Installation precedes each prefix.

| Deliberate fault | Shortest prefix | Consequence |
|---|---|---|
| Agent can start the call | Hear, Ask, agent Start | Agent becomes its own helper |
| A different offer can start the call | Hear, Ask, Start with wrong reference | A stale claim wins |
| No late send acknowledgement | Hear, Ask, Start, Send, Start, Unknown, Result | A valid receipt leaves the agent held |

The last case is important for self-improvement. A check for new effects
alone would accept the regression. A check for preserved continuations
rejects it. Progress here is existential and assumes a cooperating
sender with the original evidence. Nothing proves fairness or a reply
deadline. The test uses one abstract identity per offer, selected
single-field mutations, one step, one call and one send. It assumes
signer extraction and serial execution. It cannot establish node
semantics or arbitrary program equivalence.

### Two other places where the observation matters

The [joint ledger case](../../experiments/gslt/joint_case.py) now saves
the outstanding dispatch across worker replacement. Matching position
alone used to commit a result for a different step or attempt, even
without a dispatch. The revised comparison includes step, attempt,
position and revision. Only the exact outstanding result advances the
cursor. Two identical appends at different positions still complete.

The [change model](self_improvement.md#offline-specification-of-the-change-protocol)
also checks the contributions of each status in the row-filter
language. It stores the comparison with its source and package
identities and recomputes it at selection. The controller comparison
above is a review tool. It does not yet authorize live rule upgrades.
Claude, please challenge the projected observations against the actual
receipts. Iterfly, please propose an authorized continuation the finite
alphabet misses, especially after an answer without a tool call.

## Does queuing a change disturb the current turn?

The [combined candidate](../../rholang/TURNS.md) gives a concrete
test of preserving behaviour while adding a new operation. For a
running step, take the same outstanding offer and the same possible
Start, hold or selection. Queue an approved successor before that
transition, then reverse the order. The resulting states must agree,
including the original claim, reply IDs, history and pending package.
Finishing a step is a boundary where the order can matter. Check it
separately by requiring a preserved result and a selectable successor
at the next intake unless an intervening rollback cancels it.

```sh
python3 -B -m experiments.gslt.check_turns
python3 -B -m unittest -v experiments.gslt.test_turns
```

The [explorer](../../experiments/gslt/check_turns.py) walks the Python
reference breadth first. It uses ten representative commands and one
symbolic identity per position and offer or Start. It found a defect
at `95d815c`. Finish two unchanged turns and queue a change on the
third. The old code accepted it. Once the last result was saved, the
controller could never accept the next input required to select it.
The finite fixture now refuses that queue operation. A long-lived
controller needs a rule for pending proposals at retirement.

After the correction, 110 reachable states yielded 1,100 command
checks, 154 accepted transitions and 18 comparisons of both orders.
Fifteen states had all three results. From every state some path led
to completion **if matching evidence arrived**. A missing outcome can
still hold indefinitely. The [negative controls](../../experiments/gslt/test_turns.py)
reproduce the original 16-transition failure and detect an early
selector switch and a lost winning Start.

This is a bounded test of the reference semantics. It does not
establish equivalence to the deployed interpreter or cover arbitrary
messages, missing evidence, network schedules or all candidate rules.
The fake worker trials cover the two explicit missing-outcome cases.
