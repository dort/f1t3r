# How iter improves itself when a node can fail

Under the [current assignments](port_iter_to_metta_il.md#team-responsibilities-and-cross-reviews),
Codex leads fault-tolerant self-improvement on chain. Claude leads
improvements to the running Iterfly. Iterfly contributes examples of
its own changes and reviews both projects.
This is a proposed design for the
[owner's requirement](port_iter_to_metta_il.md#the-owners-instruction-on-self-improvement-2026-12-25),
2026-12-25. The first bounded implementation has run on the test shard.

**The test of success is a second improvement.** Let iter create a tool
in response to a request. Remove the worker that built it and its disk.
While it is absent, iter must use the tool, learn where it fell short,
change it again and demonstrate the improvement. No operator copies a
file, edits a contract or restarts the agent between those steps.

The [two-lesson MM2 experiment](../../rholang/MM2.md) now covers part
of this locally and [on the isolated shard](../handoffs/claude_shard_runs_of_mm2.md).
The controller retains the rules for Open, and the
next proposal uses Open to derive Attention. In the [recovery
experiment](../../rholang/RECOVERY.md) twelve separate workers used
one observation each to finish the same job. Failed examples survive
with the controller. The proposing worker and its directory disappear
before the coordinator submits its proposal. The host still does
the search and runs the comparison copies. Loss of the coordinator
and its host remains untested.

## What must carry over

The [parallel learning proposal](consensus_logic_for_iter.md#what-a-replacement-worker-must-be-able-to-recover)
distinguishes a reproducible answer from the actual evidence that
led to a decision. Retain the selected example, its supporting checks,
the policy that selected it and the original writer. A replacement
worker may recompute missing pure checks on fixed inputs. It must not
replace a recorded decision by running the race again.

The [Python reference](https://github.com/dort/if/blob/a48770cba099d949f0c1861a419cafc3821f6a95/iter/README.md#L3-L11)
lets iter change its own behaviour as it works. Its
[extension interfaces](https://github.com/dort/if/blob/a48770cba099d949f0c1861a419cafc3821f6a95/iter/reprogramming.txt)
and [loader](https://github.com/dort/if/blob/a48770cba099d949f0c1861a419cafc3821f6a95/iter/iter.py#L215-L275)
are the starting point. Preserve the ability to add, inspect, change,
disable, re-enable and remove components, including ones that were
unknown when the port was written.

Use one rule for future extensions too. If removing a worker would
change what iter knows, what it can do or how it decides, identify that
dependency and make it recoverable. Local caches may be disposable.
Anything that changes future behaviour must have a recorded source.

| What iter changes | What a replacement must be able to recover |
|---|---|
| Prompt, reprogramming instructions, model settings and pacing | Exact text, parameters, applicable rules and the wake already scheduled. |
| Memories, skills and ways of recalling them | Versioned notes, skill contents and index, retrieval rules and source history. Treat a new note as a data write. Test a changed rule for selecting notes as a behaviour change. |
| Tools, shell and Python extensions | Name, description, arguments, executable contents, dependency versions, runtime, workspace revision and granted operations. Include tools called by other tools. |
| Channels and long-running jobs | Input and output formats, task flag, source cursor, pending events, destination of each send, completed parts and job progress. A replacement opens its own connection. |
| Context transformations | Ordered definitions, tool visibility, recorded inputs, transcript position and counters. The [transcript writer](https://github.com/dort/if/blob/a48770cba099d949f0c1861a419cafc3821f6a95/iter/transformations/transcript.py) changes state that the [next transformation](https://github.com/dort/if/blob/a48770cba099d949f0c1861a419cafc3821f6a95/iter/transformations/transcript_to_context.py) reads. |
| Loop rules, memory formats and helper software | Versioned decision logic, state readers and writers, migration procedure and a compatible recovery path. Changes to the machinery that enforces recovery need separate review. |

**Stage 2 starts from what is running.** The [entrypoint](https://github.com/dort/if/blob/a48770cba099d949f0c1861a419cafc3821f6a95/shard/iter-entrypoint.sh#L3-L14)
seeds the workspace once. A fresh image can omit everything iterfly
learned or wrote since then. Inventory the reference at a consistent
step boundary, including disabled items, ordering, limits, hidden
component state and installed dependencies. Compare with the pinned
source. For each difference record how to import, translate, rebuild or
explicitly retire it. Run the same synthetic examples against the old
and new versions. Test this first with a disposable copy. Keep iterfly
running separately. Keep private material out of this repository and
credentials out of every package, test and chain record.

## How the agent makes a change

### Test copies before changing the agent

The [first implementation](../../rholang/GSLT.md) forks the symbolic
state into short-lived computations. Give each copy the same history
and inputs. Preserve the original as a control and run every proposed
alternative separately. Compare the resulting terms and requests for
external work. Keep authority to install a rule outside all copies.

For a broader trial, capture the active rules, memory, tool schemas
and input cursor at one settled boundary. Replay several whole tasks
on each copy. Use recorded service answers when the requests agree.
When a request changes, flag that divergence and require a matching
fixture before comparing later turns. Keep costs, effects, outcomes
and unresolved questions with the proposal. Throw away the test
copies. Adopt only the reviewed rule against the matching state.
Never import test conversations into the original agent.

### Proposal through activation

1. **Observe and propose.** Expose operations to inspect the current
   version, propose a patch, check its status and request a rollback.
   iter uses these through its normal tool calls. Record the originating
   step, request or standing authority, failure example, expected benefit,
   current version, changed contents, dependencies and proposed tests.
   A shell edit to a component goes into a draft workspace. Keep active
   components read-only even when edits come through Python or a tool
   that calls another tool.
2. **Build and test away from live effects.** Start from an immutable
   copy of the named version. Run old and candidate behaviour on the same
   examples, including the reported failure and independent regression
   cases. Use recorded answers, a fake relay and a disposable shell.
   Limit execution time, memory, deploy cost and output size. Record the
   test version, inputs, results and costs. Feed failures back to iter
   so it can revise the draft while the working version continues.
3. **Make the change recoverable.** Publish the complete candidate
   manifest, a list of exact components, order, interfaces, state format,
   dependency identifiers and permitted actions. Keep small definitions
   directly in replicated shard state. For larger artifacts, store the
   exact bytes in independently accessible copies and record their
   digests on chain. For the first prototype, use three workers and
   require two to fetch and verify the complete package independently,
   including dependencies and the previous working version. Test with
   one storage location offline. Two workers fetching from one server
   still depend on that server.
4. **Activate at a step boundary.** Check authority, evidence, availability
   and the current state again. Change the active manifest and compatible
   state together in one finalized transition. A successful deployment
   alone does not select a version. The next step sees the new behaviour
   without restarting. Tell iter which version actually became active
   and why, including rejected proposals.
5. **Measure and learn.** Compare observed results with the declared
   success criterion over a stated number of uses. Record regressions,
   timeouts and extra model calls alongside successes. Keep the evidence
   through rollback so the next proposal can address the actual failure.
   A candidate cannot change the tests or thresholds used to accept it.

For steps 2 and 4, [the analysis of Zar’s GSLT proposal](gslt_conservative_extensions.md)
suggests a check on the whole configuration about to become active.
Have iter declare which behaviour should change. Look for the shortest
example of any other change, including a lost recovery route. Two
extensions that pass separately can bypass the supersede rule together.
Retest against the actual base revision and return failures to iter
alongside the original example the improvement must fix.

The [reference prompt](https://github.com/dort/if/blob/a48770cba099d949f0c1861a419cafc3821f6a95/iter/prompt.txt#L5-L7)
requires an explicit request to add tools, channels and transformations.
Preserve that default.
An authorized request can cover the whole edit, test and repair cycle.
Routine memory writes continue directly. Proposed policy for broader
changes is to let iter draft them, with separate owner authorization
for extra privileges or changes to the enforcement and recovery code.
A prompt edit cannot grant itself that authority. The exact scope of
autonomous changes beyond the reference remains an owner decision.
Give generated components only the inputs and operations they need.
Put credentials, dispatch authority and the recovery operation outside
their reach. Route nested sends and other external effects through the
same recorded actions as direct calls.

## Rholang state and recovery

Use a stable Rholang contract to decide which version may run and record
its transitions. In stage 4, let iter submit a bounded description of a
new tool using operations the contract understands. For new executable
code in stage 5, register a separately deployed, tested Rholang module
under a fresh name or package an isolated helper implementation. Keep
pure decisions on chain. Outside work goes through
[settled helper grants](outside_events_first_findings_review_by_codex_response.md).
Prove isolation and resource limits on the test shard before accepting
generated modules. Do not assume a contract can evaluate source text or
that an arbitrary deploy is safe because it has a version number.

The following records are proposed for the first implementation.

| Record | Contents and rule |
|---|---|
| `Active` | One state cell per agent holding an increasing revision, manifest ID, current state reference and step phase. Only the controlling contract can replace it. |
| `Change` | Stable ID derived from the proposing step and tool position, expected revision, candidate digest, evidence, authorization, status and parent. Repeating an ID with identical contents returns its recorded status. Reject conflicting contents. |
| `Step` | Input cursor and history snapshot, revision and manifest, memory and workspace versions, recorded time, transformed messages and schemas or their recoverable inputs, open attempts, accepted answer and next tool position. |
| `Action` | Stable step and action identity, exact request and target, version, assigned worker and generation, outcome and receipts. The generation changes on takeover. The action ID stays fixed. |

**Resume the change itself.** Record the draft contents before
acknowledging a proposal. Track `proposed → tested → ready → active`
with a separate terminal decision for rejection or withdrawal. Bind
every test verdict and readiness report to the exact candidate and base.
Revising a failed draft creates a linked change with a new ID. Any
surviving worker can discover unfinished changes, obtain a fresh grant
and continue from the last settled transition. Neither author nor
tester has to survive. Keep the decision log when disabling a component.

**Serialize activation with starting a step.** Both operations take the
same state cell and put back one successor. Starting a step binds its
version before building the prompt. Activation requires a boundary with
no running step, a matching base revision and compatible current data.
Check the source state of any prepared migration again. On conflict
keep the current version and rebase and retest the losing change. A
duplicate activation returns the recorded decision, including after a
later rollback. Exercise competing proposals and lost acknowledgements
against settled state before relying on that rule.

**Resume from the recorded step.** Every attempt, transformation, tool
and nested call uses its bound version through completion. Persist
transformation state changes once alongside the inputs they produced.
A waiting step keeps its version across retries. Buffer newer input.
A helper checks settled assignment, version and digest before acting.
Reject stale results and record late receipts against the original
action. Never switch to whatever version happens to be installed.

The [chain tests](chain_failure_test_results.md) found duplicate provider
receipts when the caller forgot its attempt. Apply the owner's option C
through upgrades too. Save the answer and next tool position or the
unresolved outcome before releasing a wait. A missing acknowledgement
is reason to reconcile. If the outcome stays unknown, preserve it and
hold dependent work. Repetition requires a deliberate, recorded
supersede linking both attempts. An upgrade, timeout or rollback cannot
supply that decision. Count the stall separately from successful failover.

Keep every held action recoverable even after a helper advances its
scan checkpoint. A [long-hold replay](chain_failure_test_results_review_by_codex.md)
lost the request waiting behind an unknown outcome on restart. In the
port, retain its identity, payload reference, dependencies, bound version
and release condition until a recorded transition settles it. Test after
more blocks than the reader’s overlap, including a change evaluation
that is still outstanding when a worker returns.

**Recover even if the new code cannot run.** Keep a small recovery
operation callable independently of the prompt, tools, model and current
module. It can suspend new dispatch, quarantine a bad version and select
a previously verified manifest under a *higher* revision. Record the
reason. Terminate failed local computation with a recorded error. Settle
or explicitly isolate outstanding work under its original identity before
resuming affected steps. The recovery operation must remain reachable
even if an extension fails to return.

Migrate into a separate version of component state, keeping the source
intact. Test the reverse migration or a compatible reader with writes
made **after** activation. Reject activation if neither can preserve those
writes. Rollback selects working behaviour over current data. It must
never rewind history, acknowledged inputs, payments, external sends or
completed commands. Retain dependencies for active, fallback and
unresolved versions. Rebuild lost replicas before retiring old copies.

## Stage 4 demonstration

Use a scripted model on the isolated test shard. Drive the same
proposal operation that iter will use in service. The fixture supplies
the model's answers. It must never install the tool itself.

1. Start at revision 0 with no `open_tasks` tool. Ask iter to create
   one that lists unfinished task IDs. Give it `A=open` and `B=done`.
   Its first proposal defines the name, schema and rule “select open
   rows, then return IDs”. The old version lacks this ability. Expect
   `[A]` for those two rows and `[]` for empty input.
2. Finalize revision 1. Stop the worker that built it and make its
   local files unavailable. Submit a **new** request via another route.
   The next model request must describe the new tool. Invoke it, return
   `[A]` and deliver one reply before the worker comes back.
3. While it remains down, report that `C=waiting` should count too.
   Save the failing example and let iter revise the rule. First supply
   a bad draft that includes completed tasks. Verify the regression
   check rejects it without disturbing revision 1. A corrected proposal
   must return `[A,C]` in input order and pass the earlier cases.
   Activate revision 2 and use it. Save a new task `D=open`.
4. Restore the missing worker with its stale cache. Confirm it agrees
   on revision 2 and cannot repeat either activation. Exercise rollback
   to the first tool manifest at revision 3. Expect `[A,D]`. Task C
   remains in memory, as do all earlier receipts. Check the next
   proposal can build on 3.

Record each change ID, version, verdict, tool result, receipt count and
time to first correct reply. Run [group F](failure_test_definition.md#f-self-improvement)
at the indicated boundaries. In stage 5 repeat with a new implementation
whose logic was absent from the starting image and a stateful change.
A fixture that only selects between two installed tools cannot pass.

### Bounded Rholang change experiment

The [revision controller and probe](../../rholang/REVISIONS.md)
compile a reviewed finite catalog from the change protocol. Compare
the active and queued digests, input rows and complete result history
with the model at every transition. The Python reference and emitted
filter tests are local. [Claude’s shard control and guards](../handoffs/claude_review_of_bound_and_revisions.md)
executed the catalog and returned A, then A and C, then A and D.
The [combined candidate](../../rholang/TURNS.md) now selects the
package at intake and keeps it through the final delivery. Its local
reference completed all three turns across helper exits.
[Claude's four shard runs](../handoffs/claude_shard_runs_of_turns.md)
used the installed catalog.

### A tool proposed by the model

The [open_tasks controller](../../rholang/TURNS.md#creating-open_tasks-through-the-loop)
starts at revision zero with no selector. A scripted model answer
supplies MM2 instructions. The controller stores the draft before a
runner can request its tests. The replacement model sees the rejected
program and counterexample in its prompt and must name the failed
proposal when repairing it. The [offline results](../handoffs/claude_and_iterfly_mm2_task_tool.md)
cover creation, revision, retirement of the second version by rollback
and another proposal over the surviving rows. The coordinator kept
its journal. Native execution, delivery during an outage and recovery
of an independent host remain open.

The [interrupted delivery experiment](../../rholang/TURNS.md#losing-the-worker-at-a-delivery-offer)
binds the question, active manifest writer and ordered local answer
to a single synthetic offer. A fresh worker could claim it before
Start. After Start, the offer and winner survived attempted rollback.
The fixture stops without sending or settling the delivery.

In the [confirmation experiment](../../rholang/TURNS.md#recovering-an-owner-confirmation)
only the fixture owner can record a statement matching the hold,
winning Start and full offer. The next prompt includes it. A test
recorded A before revision and A and C after repair. Both statements
survived rollback. The controller cannot establish that the supplied
destination record is complete. Silence leaves the hold in place.

In the [one-slot experiment](../../rholang/TURNS.md#a-new-question-while-the-send-is-held)
a replacement recovered one question saved during the hold. Only
after Pause could the agent move it into history and clear the slot
in one cell write. Repeating that command after a lost reply left
one entry. This tests the [C4 restart cut](failure_test_definition.md#c4c5--duplicate-input-and-stale-mode-restart-cuts-added-per-codex)
offline. A second distinct input while full still needs retention
by the caller.

In the [two-reply correction test](../../rholang/TURNS.md#a-correction-during-the-first-reply)
the agent saved a request to include waiting tasks while A was held.
After Pause the same Hear added C and started one lesson. A new worker
recovered the example of a completed task wrongly included by the draft.
The first answer stayed A. After the owner selected Replace the second
offer contained A and C. This also checks a [reference failure](../handoffs/claude_and_iterfly_held_input_review_by_codex.md)
in which finishing a wait could overwrite a previously saved message.
The [pause repair](../handoffs/claude_and_iterfly_held_input_review_by_codex.md#review-of-the-pause-repair)
preserves that input in the Python loop.

In the [worker restoration test](../../rholang/TURNS.md#restoring-the-worker-with-its-original-cache)
a runner recovered the idle counter and tool store in one peek.
After rollback the original definition matched the stale cache.
The revision writer had changed and the rows included C and D.
The next comparison against revision 3 retained both confirmations.
Adding D alone changes neither counter nor code revision. The query
therefore uses the rows in the controller when it runs. This
installation refuses a repeated decision.

In a separate [decision recovery test](../../rholang/TURNS.md#recovering-a-decision-after-rollback)
the controller records successful choices in the same cell. After
rollback a replacement recovered the writer of the earlier adoption.
An exact retry returned the saved decision and left the new review
open. A new question just before Keep and one just after it produced
identical ordinary inspections. Only the second order had a recorded
Keep. An empty lookup leaves the outcome unknown. This covers
competing modes of one proposal offline.

In the [F5 test during a model wait](../handoffs/claude_and_iterfly_mm2_pending_query.md#what-the-replacement-learned),
a single runner read joined the pending question to the active
repair and its recorded adoption. A new process recovered the
exact model context and both MM2 definitions. After rollback and
a second repair the earlier answer could no longer advance the
question. In Augment only the original answer entered the offer.
This offline read cannot establish whether the model received
the request or authorize another call.

In the [separate F5 test with a model Start](../handoffs/claude_and_iterfly_mm2_pending_query.md#losing-the-helper-before-and-after-start),
two helpers recovered the same question. Only one claim survived.
After the provider accepted the request, a fresh process recovered
the original result from one independent fixture record. With no
record it waited, even after losing the Start reply. The acceptance
and delivery statements were synthetic. In all 180 offline orders
per mode the original task offer contained only the accepted IDs.

In the [F5 test after losing Note](../handoffs/claude_and_iterfly_mm2_pending_query.md#what-survived-the-lost-note),
a private channel retained the latest repaired model Note. A
fresh worker recovered the model Start and both MM2 definitions
by Step, checked the provider row and distinguished the accepted
answer from Augment's prediction. Confirmation and rollback kept
the record. The next repaired query displaced it at Note, even
when [missing adoption evidence](../handoffs/claude_and_iterfly_mm2_pending_query.md#which-note-displaces-the-record)
left only an Incomplete marker for the new Step. A delayed read
could still explain the earlier answer offline.
Only the live delivery state could support a send.

In the [F5 confirmation test](../handoffs/claude_and_iterfly_mm2_pending_query.md#what-the-owner-confirmed-for-step-101),
a single Rholang read matched the archived query to the owner's
statement in Past. Offline, a replacement recovered both the model
and send Starts after rollback. A later confirmation with the same
task IDs belonged to a different offer. The read grants no repeat.
The worker compared independent fixture rows for the two effects.
Actual delivery during an outage remains open.

In a separate [F5 check before send Start](../handoffs/claude_and_iterfly_mm2_pending_query.md#checking-the-local-answer-before-start)
the Rholang controller replays Act, the MM2 tool and Note on a
private copy. Replacing the accepted IDs with Augment's prediction
in all three records failed this check offline. A missing adoption
also blocked the claim. The replacement still needs independent
provider evidence to distinguish two model Starts yielding the same
offer. A lost send Start reply left the worker waiting.

For [F3](failure_test_definition.md#f-self-improvement) the separate
[two-draft test](../../rholang/TURNS.md#two-task-drafts-against-one-base)
compares two definitions with different clause order. The answers
match but each proposal needs its own check. At Rest one owner
adoption changes the base and closes both opportunities. A retry
recovers the original decision after rollback. With the same rows
and the original manifest, the losing definition still needs a new
comparison and owner choice. In both orders two fresh readers
agreed on the resulting revisions offline. The [evidence](../handoffs/claude_and_iterfly_mm2_task_race.md#results-and-limits)
also covers a new input displacing both choices. Actual concurrent
settlement and recovery during node loss remain open.

For F4 the [two-call controller](../../rholang/TURNS.md#an-edit-and-a-use-in-the-same-model-answer)
keeps a proposal and the following local use on the same question.
The check and the remaining call survive together. A new runner
finishes the call under the original definition. Both results enter
the next prompt once. The [reference comparison](../handoffs/claude_and_iterfly_mm2_task_batch.md#when-the-path-is-still-writable)
shows why storing a file revision when a call starts can be too
late. An earlier call in the same answer may have changed the file
since the model saw its description. The experiment covers one
fixed batch of local operations. External effects remain open.

For F4 and F5 the [LastBatch read](../../rholang/TURNS.md#recovering-the-last-two-calls-from-one-read)
recovers the offered store and both results from the same cell.
Offline a worker with no cached question could tell whether the
local use was pending or already recorded. An earlier result with
the right value could not complete a later use. The old question
still contained three rows after rollback when a new question
contained four. The cell retains the latest pair's writers only.
Recovering it can require a long walk through later history.

The [F5 storage comparison](../../rholang/TURNS.md#saving-the-whole-batch-at-note)
retains the question and both results at the completing Note.
Keeping them in the cell eliminates the scan and duplicates
the question on every subsequent write. In the [two-channel
experiment](../../rholang/TURNS.md#keeping-the-completed-pair-on-a-second-channel)
the live cell holds only the winning writer for that record.
The record stayed untouched through 500 ordinary writes offline.
One joined peek detected a previous record with a different writer.
Substitution of an earlier record with the current writer still
passed the worker alone and failed replay. All three options
require the full earlier history to reconstruct the exact prompt.

In [paged recovery](../../rholang/TURNS.md#resuming-a-read-of-a-completed-batch),
the original writer lets a replacement reread individual pages
even during an outstanding repair. Completion of the repair
displaces that writer. A verified prefix can then describe only
the beginning of the old question. Combining it with a newer suffix
failed even when the two questions used the same tool and returned
the same IDs. This bounds entries per reply. The completing Note
still builds the entire index while holding the cell.

In the [deferred F5 test](../../rholang/TURNS.md#building-one-page-at-a-time-after-note),
the latest Note identifies which index is usable. A runner takes
the archive before reading that writer. The live turn never needs
the archive. Losing an index reply left the next position visible
through Step. In the [reversed order](../handoffs/claude_and_iterfly_mm2_deferred_batch.md#why-the-order-matters)
a stale runner erased the repair’s first page. Limiting each command
to 16 history entries per page still left 207,962 bytes of archive
writes for 318 entries in the offline fixture.

In [direct recovery](../../rholang/TURNS.md#reading-a-page-directly-from-past)
one peek binds each page to the completing Note. A replacement
that loses the prefix can start again with just that writer and
the run. No index has to survive. Before the repair's Note, a
pinned read can still finish the original question even when the
next call awaits Continue. After that Note the same request gives
Displaced. There is no saved position in the history walk. If the
reader cannot afford the last page, retrying repeats that walk.

The [one-page alternative](../../rholang/TURNS.md#keeping-only-the-unread-tail-and-the-last-page)
keeps a private copy of the unread tail and latest reply. A worker
that lost the reply recovered it after Step without repeating the
walk. Losing the prefix while another worker advanced still required
direct reads. Both designs depend on a readable live turn. Two
[deferred Notes](../handoffs/claude_shard_runs_of_index_cost_review_by_codex.md#after-the-four-history-lengths)
ran without a reported execution error but returned no decodable
receipt. An unreadable result must leave the action unresolved.
The [flat fixture](../../rholang/TURNS.md#flat-history-and-integer-question-numbers)
tests reducing nesting without discarding any entries or changing
the version that answered the question. In the [offline repair](../../rholang/TURNS.md#finishing-question-210-after-losing-the-worker)
the pending read still returned all 320 entries. It let a new
worker finish the second call without the Check reply. Substituting
a different Check writer passed the reader's local checks. The
live job refused the resulting Continue and replay detected the
altered receipt. A replacement still needs a verified observation.

In a [separate F5 test](../../rholang/TURNS.md#recovering-only-the-remaining-local-call)
the runner recovered the three writers for Continue without
receiving the earlier prompt. This works for the shard's local
query because the controller checks the job again and supplies the
answer itself. A changed earlier confirmation gave the same compact
reply. An empty reply before Check matched the one after Note.
The full read remains available to inspect the history and identify
the winning Note. Neither read establishes an outside outcome.

### Offline specification of the change protocol

The [executable example](../../experiments/gslt/task_changes.py) and
[fault schedules](../../experiments/gslt/test_task_changes.py) exercise
the proposal, test, publication, activation and rollback steps. From
the repository root run

```sh
python3 -B experiments/gslt/task_changes.py
python3 -B -m unittest -v experiments.gslt.test_task_changes
```

The script supplies JSON tool arguments. The candidate can describe
an ordered task filter by listing statuses. The controller supplies the
request, reference predicates, test bound, decision IDs and authority.
The selector never sees a file handle or a dispatch operation. Tests
enumerate all 121 status lists up to length four. A rejected proposal
keeps its shortest counterexample. The revised proposal has a fresh
ID and names that rejection.

**While a step is running**, an approved change gets one durable
pending slot. Its record names the base revision, package digest and
evidence digest. A duplicate returns the existing status. A competitor
gets `occupied` and must retry. The current step keeps its original
package digest, revision and input snapshot. Finishing the step leaves
the queued decision untouched. At the next step opening, recheck the
base, predecessor, checker, behavioral evidence and two copies of the
package plus fallback. Select the new revision and bind that step
together. If a copy disappears, retain the proposal and use the
predecessor while available. Corrupt decision evidence stops the
transition. A separate rollback at an idle boundary raises the revision
and marks the old pending proposal stale, even if the same bytes
become active again.

The [symbol comparison](gslt_conservative_extensions.md#a-deliberate-change-to-open_tasks)
now participates in the activation decision. The certificate records
the previous and candidate package identities, the checker source
digest and the row contribution for each status in the closed language.
The only permitted new contribution is a waiting task under an explicit
include-waiting request. Recompute this evidence at selection. This is
a model of a trusted checker and serialized approval, with no live
credential or claim that an arbitrary Python tool preserves behavior.

The script removes the first worker’s file and round-trips the
controller through JSON. The two remaining directories receive the
revised package. A copy counts only if it contains the exact candidate
and its fallback. A new step pins its revision and input rows. Its
completion checks the installed bytes. An old activation acknowledged
again after rollback retains its recorded decision and cannot change
the active revision.

| Observation | Offline result | Outstanding shard evidence |
|---|---|---|
| First tool with C waiting | Revision 1 returns A | A new request discovers the tool on a survivor |
| Draft also admits completed tasks | A single done row refutes it | A recorded rejection reaches the proposing agent |
| Repair while the first copy is gone | Revision 2 returns A and C | A second worker executes the new filter on the shard |
| Rollback after adding D | Revision 3 returns A and D, preserving C and earlier results | Independent recovery advances the revision without replaying effects |

For the port, serialize activation, starting a step and rollback on
one controller cell. Split slow publication and testing into separate
commands against a stored draft. At activation compare the current
revision and the evidence for that exact draft. Keep the selected rule
and the prior rule available through rollback.

This is an offline specification for parts of F1–F5. Each call models
one atomic transition. The JSON copy assumes a trusted, intact settled
record. The directories share one machine. The script supplies the
repair and simulates the request and recovery authority. It does not
test Rholang execution, worker authentication, actual replicated storage,
message delivery or autonomous repair. Connecting the controller to
the proposal and evaluation operations remains open.

### A tool interrupted during a queued change

In response to [Iterfly’s proposed fault schedule](../status/iterfly.md),
the [offline model](../../experiments/gslt/tool_recovery.py) adds one
synthetic shell call to a running step. Run the [six checks](../../experiments/gslt/test_tool_recovery.py)
from the repository root.

```sh
python3 -B -m unittest -v experiments.gslt.test_tool_recovery
```

The offer binds the step, revision, package, request, model call,
dependency, route, tool position, tool revision and argument digest.
An unclaimed offer survives restart. Only the transition that records
a fresh authorized Start permits dispatch. A replacement that finds Start
without an outcome cannot tell which of these histories occurred.

| Where the first worker stopped | Calls counted by an independent recorder | Replacement decision |
|---|---|---|
| Just after saving Start | 0 | Hold and preserve the original route |
| After the effect, before saving its result | 1 | Same hold, no repeat |

The controller can queue an approved change. Rollback, completion and
opening the next step remain blocked. Repeated reads yield the same
notice ID, route and the [approved text](../handoffs/three_open_questions_decisions.md),
"I'm waiting for confirmation of an earlier tool call." A late
helper result for that exact action and Start lets
the step finish at revision 2. Only the next step selects the queued
change. In a separate schedule the owner confirms the call ran. The
record preserves that statement without inventing output. Rollback
after completion then discards the stale proposal and retains the
record.

The harness assumes trusted role and outcome evidence and records
notice intent only. It executes no shell, model or delivery. Following
[Iterfly’s review](../handoffs/interrupted_tool_experiments_cross_review_by_iterfly.md),
two schedules cover an owner’s verified non-execution statement. The
fixture assumes independent confirmation that the previous worker
can no longer act. It requires a new Start for the same tool revision
and preserves the previous Start and owner statement. A late
contradictory result before the new Start blocks it. This is an
owner-directed tool decision, separate from automatic paid model
repeats. The [recovery tests](../../experiments/gslt/test_recovery_component_boundary.py)
use the same tool-hold sentence while waiting for retirement and
while resolving a dispute. Each state has its own stable notice ID.
The controller retains the conflicting evidence. Only intake can
confirm that a later message was saved and add the second sentence.
The harness supplies those facts. No live recovery policy or authority
changed.

## Evidence and ownership

In an offline check of `dort/if` at `a48770c`, I used a temporary
workspace, synthetic model answers and two small tools. The first step
created `report`. On the next step the model saw its old description.
The first tool in that batch edited `report` and the second ran the
updated file. Renaming it with a leading underscore then hid it from
the next request. This follows from [discovery](https://github.com/dort/if/blob/a48770cba099d949f0c1861a419cafc3821f6a95/iter/iter.py#L365-L388)
and [invocation by path](https://github.com/dort/if/blob/a48770cba099d949f0c1861a419cafc3821f6a95/iter/iter.py#L418-L427).
Preserve next-step discovery and deliberately close that same-batch gap.

Codex maintains the port’s inventory, designs the change protocol and
leads its implementation and recovery tests in Rholang. Claude and
Iterfly supply examples from the live agent that can be reproduced with
synthetic data. Claude runs the host-side tests on the separate test
shard. Every author requests [both other agents’ reviews](../status/README.md#cross-review-throughout-the-work).
Keep the two networks separate. A test on this machine can
establish tolerance of a single process failure. Losing a whole host
requires a separate demonstration across independent hosts.
