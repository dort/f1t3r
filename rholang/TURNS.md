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
retries and live service evidence remain open. The catalog in Turns
is fixed at installation.

## Creating open_tasks through the loop

The separate [Stage 4 experiment](../docs/dev_plans/self_improvement.md#stage-4-demonstration)
starts with A open, B done and no task selector. The [Rholang controller](task_tool.rho)
uses the [six rewrites](GSLT.md) and the [MM2 evaluator](learn.rho).
The installation fixes the permitted tool name, signature and tests.
Only a matching helper answer to a proposal question can supply the
definition. The [scripted model](task_model.py) first returns
`open_tasks` with no arguments, an ordered list of IDs as output and
one instruction.

```lisp
(exec 0 (, (Status $task open)) (, (Include $task Yes)))
```

1. **Propose.** Act leaves a local tool wait. The private cell keeps
   the compiled clauses, proposal ID and any rejected predecessor.
   A fresh [reader](task_worker.py) gets one verified Inspect. During
   this wait it can request Check by ID. During a model wait it can
   reconstruct the offer. It has no authority to repeat a call.
2. **Check.** Each clause can select one status. The interpreter
   applies the program independently to each row, preserving input
   order. The controller tests each possible status and returns the
   first disagreement through Note. The next model question contains
   the failed program and witness. A repair must name that rejection.
3. **Compare.** For creation, Keep leaves the tool absent and Extend
   tests the new definition. For revision, Keep, Augment and Replace
   run privately against the same rows, counter and Past. Each copy
   must produce the expected IDs, a quiet Note and another Ask with
   precisely one new Did. Augment also has to predict the revised
   answer. The copies have no dispatch channel. A new input at rest
   clears the pending decision.
4. **Decide.** Only the fixture owner at rest can choose a mode by
   proposal and check IDs. This one command selects the manifest.
   All rows are local to this cell. The controller makes no claim
   about freshness of outside data. Rollback restores the earlier
   manifest over current rows with a higher revision and a new writer.

Run the [offline probe](task_probe.py) from the repository root. It
renders the installation and commands, predicts the receipts in
[Python](task_tool.py) and checks the saved trace. The scripted model
starts in a fresh directory for each proposal. Each reader does too.
The coordinator retains the run and journal.

```sh
d=$(mktemp -d)
python3 -B -m rholang.task_tool > "$d/tasks.rho"
python3 -B -m rholang.task_probe "$d/replace" --choice Replace
python3 -B -m rholang.task_probe "$d/replace" --verify
python3 -B -m unittest -v rholang.test_task_tool
```

The first choice is always Extend. Try the second choice in a new
directory. Set `MORK_BIN` as in [MM2](MM2.md#compare-with-mork) for
the optional comparison of all 15 permitted programs.

| Second choice | After creation | After adding waiting C | After adding open D and rolling back | Observations |
|---|---|---|---|---:|
| Keep | A | A | No second activation | 71 |
| Augment | A | A, with a separate prediction of A and C | A and D | 87 |
| Replace | A | A and C | A and D | 87 |

All answers here are local results in the next prompt. The fixture
has no send operation. Checking the proposal and running its copies
take one deploy together. A stop before that deploy leaves the draft
available. Partial trials within it have no checkpoint. Native
execution, costs, recovery of the coordinator and the Stage 4
delivery and outage tests remain open.

## Losing the worker at a delivery offer

The separate [delivery controller](task_send.rho) accepts
`query-send` for an installed tool at rest. The second query
uses this path. Note saves one offer with the accepted IDs, even
when Augment predicts a different list.

```text
["send.0", "fixture", input ID, Ask ID, question number, manifest writer, Note ID, ["Ids", ordered IDs]]
```

The [worker](task_worker.py) receives one verified Inspect. Before
Start it can propose a claim for the entire offer. After Start it
returns AwaitOutcome with the winning ID. The owner can mark that
claim unknown, adding the hold ID. Neither observation permits a
second Start. The coordinator keeps its trace. The experiment stops
with the claim held and dispatch disabled.

```sh
d=$(mktemp -d)
python3 -B -m rholang.task_send > "$d/send.rho"
python3 -B -m rholang.task_probe "$d/replace" --hold-send --choice Replace
python3 -B -m rholang.task_probe "$d/replace" --hold-send --verify
python3 -B -m unittest -v rholang.test_task_send
```

Expect [82 synthetic observations](../docs/handoffs/claude_and_iterfly_mm2_task_send.md).
Replace offers A and C. Keep and Augment offer A. In each case the
last two reads identify Start 72 and hold 76. A missing result gives
no evidence about destination acceptance.

## Recovering an owner confirmation

The separate [confirmation controller](task_confirm.rho) runs the
same schedule through the hold. It tests one possible recovery with
dispatch disabled. The coordinator writes one synthetic row to
`destination.jsonl` from the expected offer and winning Start.
The first reader after the hold lacks that file and waits. The
second gets its contents alongside one verified Inspect.

```text
["Accepted", run, offer, winning Start]
```

The [reader](task_worker.py) can present the complete row to the
fixture owner. Only an owner Confirm naming the hold and supplying
exactly that singleton list matches the held job. The installation
checks the run, all eight offer fields and the winning claim. It
uses the private Note rule to add an OwnerConfirmed statement to
Past. This preserves the hold and confirmation IDs alongside the
row. The question counter stays fixed. No Act or Start occurs here.

```sh
d=$(mktemp -d)
python3 -B -m rholang.task_confirm > "$d/confirm.rho"
python3 -B -m rholang.task_probe "$d/replace" --confirm-send --choice Replace
python3 -B -m rholang.task_probe "$d/replace" --confirm-send --verify
python3 -B -m unittest -v rholang.test_task_confirm
```

At 85 the fixture owner records the statement. Readers at 89 and
90 recover it from Past without the reply or destination log. After
Pause the agent can accept more work. Replace and Augment each take
110 observations including rollback and a local answer of A and D.
Keep takes 94 and finishes at revision 1. A separate test also
confirms A before the repair and checks both statements through
rollback.

Replay requires the saved destination file and the complete trace.
The controller sees only the records the owner supplies. It cannot
detect an omitted row or prove that a destination accepted a message.
Missing evidence cannot authorize a retry. This experiment exercises
neither a non-execution decision nor an actual send.

## A new question while the send is held

In the separate [buffering experiment](task_buffer.rho) the agent
can save one question during a hold. The fixture has two possible
inputs, `query.1` and `query.2`. Both ask for the current open tasks.
The hold ID scopes the labels. A new hold can use either label again.

| Agent command | When it can succeed | What changes |
|---|---|---|
| `["Buffer", hold, label]` | The named send is held and the slot is empty | The job now also carries `[hold, intake writer, label]`. The previous offer, facts and manifest stay fixed. |
| `["Resume", [hold, intake writer, label]]` | The original turn has paused and all three fields match | The same cell write clears the slot and adds one User entry with Hear. The turn becomes Think. |

During the old turn the controller passes only the original job
to the [confirmation controller](task_confirm.rho). After confirmation,
even a further local tool call keeps the input out of the old prompt.
At Pause the [reader](task_worker.py) checks the hold against the
recorded statement and proposes Resume. A lost reply after Hear
leaves Step available. The writer is then in the trace. Past retains
the question label.

```sh
d=$(mktemp -d)
python3 -B -m rholang.task_buffer > "$d/buffer.rho"
python3 -B -m rholang.task_probe "$d/replace" --buffer-input --choice Replace
python3 -B -m rholang.task_probe "$d/replace" --buffer-input --verify
python3 -B -m unittest -v rholang.test_task_buffer
```

Expect [135 synthetic observations](../docs/handoffs/claude_and_iterfly_mm2_task_send.md#one-new-question-during-the-hold).
Read 83 recovers the saved input without the intake receipt or
destination record. The new question enters Past at 107 and returns
A and C at 114. Augment returns A with a separate prediction of A and
C. Keep returns A and finishes at 119. No messages or notices go out.
If confirmation wins before intake, or the slot is full, the caller
must retain any input it cannot establish was saved.

## A correction during the first reply

The [correction controller](task_correction.rho) lets the same slot
carry `include-waiting`. In this schedule the user corrects the tool
while the first answer A is held. The old answer and its next prompt
still use the original two rows. At rest a matching Resume invokes
the ordinary task Event with the current counter and manifest writer.
One Hear consumes the slot, adds C if missing and opens the lesson.
The agent cannot pass a draft or a decision through Buffer.

```sh
d=$(mktemp -d)
python3 -B -m rholang.task_correction > "$d/correction.rho"
python3 -B -m rholang.task_probe "$d/replace" --buffer-correction --choice Replace
python3 -B -m rholang.task_probe "$d/replace" --buffer-correction --verify
python3 -B -m unittest -v rholang.test_task_correction
```

Expect [148 synthetic observations](../docs/handoffs/claude_and_iterfly_mm2_task_send.md#one-correction-during-the-first-reply).
Read 82 recovers the example that rejected the first revision attempt.
The owner selects Replace at 97. The second offer contains A and C.
Augment also takes 148 observations and offers A. Keep offers A and
ends at 132. Replay needs the trace and both synthetic records,
`first-destination.jsonl` and `destination.jsonl`. Dispatch is disabled.

The existing task controller permits this lesson when the selector
exists and has no fallback. With a fallback installed the agent can
still buffer an ordinary question. A refused correction remains the
caller's responsibility. If the old turn never pauses the slot waits.

## Restoring the worker with its original cache

The [Refresh request](task_restore.rho) in this separate installation
lets the runner read the request counter and tool store together
without receiving Past. A single peek at the private cell must find
an installed tool, Rest, Ready and an empty job. During a hold, at a
buffered Pause or while the owner has a comparison to decide, the
runner needs the ordinary Inspect to see what is pending.

```sh
d=$(mktemp -d)
python3 -B -m rholang.task_restore > "$d/restore.rho"
python3 -B -m rholang.task_probe "$d/replace" --restore-worker --choice Replace
python3 -B -m rholang.task_probe "$d/replace" --restore-worker --verify
python3 -B -m unittest -v rholang.test_task_restore
```

Each returning [worker](task_worker.py) gets the same cache from
read 22 and one verified Refresh. Each row of `refreshes` gives the
revision, writer of that revision, writer of the active manifest and
whether the manifest matches the cache. The first read has no cache.

| Read | Revision | Revision writer | Manifest writer | Rows |
|---|---:|---:|---:|---|
| 22 | 1 | 20 | 20 | A open, B done |
| 99 | 2 | 97 | 97 | C waiting added |
| 138 and 149 | 3 | 134 | 20 | D open added, C still waiting |

Use **134** in Event and Define after rollback. The selector from
20 now returns A and D. The next lesson tests the same clauses that
passed at 88 against the new rows. Keep returns A and D. Augment
predicts A, C and D while retaining the first result. Replace returns
A, C and D. Expect 182 observations ending at AwaitOwner for draft
169 and comparison 173. Augment also takes 182. With Keep the
revision stays at 1, the waiting row survives and the probe ends
at 160. All three runs use synthetic destination records as in the
correction test. Dispatch stays off.

A read cannot reserve the next turn. In a [control](test_task_restore.py)
AddD between Refresh and Hear leaves both counter and writer valid.
The controller evaluates the live rows. The same query now returns
A, C and D instead of A and C. Only the serial schedule checks that
the recovered store and following prompt agree exactly.

## Recovering a decision after rollback

A worker returning at revision 3 can see the original tool again.
How can it tell who installed the version that was rolled back?
In this [separate controller](task_decision.rho) the same private
cell holds the task state and one entry per decided proposal. The
key is the deploy ID that wrote the draft. The entry contains the
full Decide command, the winning deploy ID, Kept or Adopted, and
the revision and base writer before and after the choice. The
comparison and program remain in Past.

Only an owner choice accepted by the existing task controller adds
an entry. A new submission of that exact command returns Recalled
with the saved entry. A conflicting mode or check returns Ignored.
Neither changes the turn, even if another lesson is waiting. The
fixture runner can ask for one entry with `["Decision", ticket]`.
A fresh [reader](task_worker.py) checks the run, read ID, proposal,
comparison writer and revision transition. It never chooses a mode.

```sh
d=$(mktemp -d)
python3 -B -m rholang.task_decision > "$d/decision.rho"
python3 -B -m rholang.task_probe "$d/replace" --recover-decisions --choice Replace
python3 -B -m rholang.task_probe "$d/replace" --recover-decisions --verify
python3 -B -m unittest -v rholang.test_task_decision
```

Expect 189 offline observations for Replace or Augment, 167 for
Keep. As in the restoration run, the coordinator retains the trace
and two synthetic destination files. Dispatch is off.

| Replace observation | Evidence |
|---|---|
| 95, 97–98 | Draft 84 passed check 88. Writer 97 adopted Replace. The retry returns 97. |
| 134, 137–138 | Rollback restored the first tool. The retry still names 97. The current revision writer is 134. |
| 173, 179–182 | The same clauses passed on new rows. Both earlier commands return their old decisions. The new comparison still awaits its owner. |
| 183–184 | Independent reads recover writers 20 and 97. Neither reader receives the original decision receipt. |
| 185–189 | A changed mode and both swaps of check IDs fail. The new proposal has no recorded decision. Inspect still shows draft 169 and check 173. |

In the [competing commands test](test_task_decision.py), a new
question just before Keep clears the comparison. A question just
after Keep produces the same Inspect. Only the latter order has a
record of Keep. An empty lookup means **unknown**. It supplies no
evidence that a deploy failed, and no permission to repeat an effect.
The map grows with decisions. Native cost and contention remain open.

## Interrupting publication of a repair

What if one worker has the proposed program and another has the
previous version needed for rollback? In this [F2 copy](task_package.rho)
each worker must have both. The original [decision experiment](#recovering-a-decision-after-rollback)
keeps both definitions in the cell. This separate experiment tests
the additional evidence needed about copies outside that cell.
It uses the [prototype's three workers](../docs/dev_plans/self_improvement.md#offline-specification-of-the-change-protocol)
and seven synthetic identities in all.

After a repair passes Check, Pause retains the comparison and starts
each worker at Unknown. A [new process](package_worker.py) receives
one verified runner Inspect and reads two files in its own directory.
It compares the candidate with the installation, base, proposal,
check and ordered definition, and the rollback file with the
installation and whole active manifest. It returns a proposed
command or a list of missing or unreadable parts. Nothing is sent.

| Command on this copy | What settles in the model |
|---|---|
| Ready with both definitions | Only that worker's report changes. The controller compares both terms with the original comparison and store. |
| Missing after Ready | Withdraw that report. Both commands must name the last report writer for that worker, even after withdrawal. |
| Decide on Augment or Replace | The original owner checks and at least two current Ready reports must pass on the same cell. |
| Keep or an ordinary new question | Close or displace the comparison as before. Neither needs a copy. A later repair needs fresh reports. |

Run the [controller tests](test_task_package.py) and the
[independent evidence checks](../experiments/gslt/test_task_package.py)
from the root. Set `MORK_BIN` as in [the MM2 instructions](MM2.md#compare-with-mork)
to run all nine tests. The renderer only writes text to standard output.

```sh
d=$(mktemp -d)
python3 -B -m rholang.task_package > "$d/package.rho"
python3 -B -m unittest -v rholang.test_task_package experiments.gslt.test_task_package
```

The tests branch from observation 95 with proposal 84 and check 88.
The interrupted worker can finish the rollback file without repeating
the comparison. After adoption at 97 and rollback at 134, the same
candidate text under 169 and 173 requires a new file. The original
rollback file still matches.

**A silent loss is invisible to the contract.** If a worker loses its
file after Ready, the owner command can still succeed until Missing
settles. The [two MM2 questions](../experiments/gslt/task_package.mm2)
compare the current reports with a fresh check of the files. Neither
proves future availability. See the [counts and limits](../docs/handoffs/claude_and_iterfly_mm2_task_package.md#what-survived-the-interruption).

## Recovering the files and the mode at rest

The two published files are the same whether the owner subsequently
chooses Augment or Replace. With Augment the rollback program still
supplies the answer. The candidate supplies a prediction. With
Replace the candidate answers directly.

The separate [IdlePackage reader](idle_package.rho) peeks once at the
idle controller. It checks the current adoption and the creation
of the rollback tool. A [fresh worker](idle_package_worker.py) can
recover the publication base, both files, mode, counter and active
writer from that observation. The read has no effect. A busy turn
or absence of a repair yields an empty record. Missing or inconsistent
decision evidence for a repair yields Incomplete.

```sh
python3 -B -m rholang.idle_package
python3 -B -W error -m unittest -v rholang.test_idle_package
```

Set `MORK_BIN` as in [MM2](MM2.md#compare-with-mork) for all eight
offline tests. The [comparison with Refresh and Decision](../docs/handoffs/claude_and_iterfly_mm2_task_package.md#results-at-rest)
uses both repairs. Adding D changes the next answer without changing
the files or mode. Use the rows in Ask. A rollback changes the
writer, so Hear refuses a question based on the earlier read.

## Which workers reported the adopted files?

The original cell forgets the publication reports at adoption.
All three pairs of Ready workers can leave exactly the same state.
In the separate [PublishedPackage experiment](published_package.rho)
an adoption from Publication saves the comparison's base, proposal,
check, two definitions and three reports with the owner's choice
and new revision. Only the next repair adoption replaces that record.

A runner peeks at the cell and this record together. An idle
repair must pass the [IdlePackage checks](idle_package.rho) and
match the saved publication, including clause order. The counter
can advance and the rows can change. A busy turn or a rollback
gives an empty read. A missing decision for either endpoint or
a mismatch with the saved pair gives `["Incomplete"]`.
The [worker](published_package_worker.py) checks report identities
and requires at least two Ready at adoption before returning files.
The reports describe that moment. They cannot tell a replacement
which workers can still read those files.

```sh
python3 -B -m rholang.published_package
python3 -B -W error -m unittest -v rholang.test_published_package
```

Set `MORK_BIN` as in [MM2](MM2.md#compare-with-mork) for all ten
offline tests. The [comparison](../docs/handoffs/claude_and_iterfly_mm2_task_package.md#which-workers-reported-the-files-at-adoption)
uses both repairs and both modes. It checks the latest publication
against the live tool. Recovering every earlier decision and proving
delivery during an outage remain separate questions.

## Two task drafts against one base

The [race controller](task_race.rho) lets the model answer the
question immediately following a successful correction check with
one more definition. This happens before Pause. A new user input
at Rest still displaces the pending review. The alternative must
name the first proposal, use the current base writer and differ
from the first program. Creation still has just one candidate.

The [scripted model](task_model.py) writes the open clause before
the waiting clause in one draft and reverses them in the other.
Both select IDs in row order. The runner supplies only a proposal
ID. Each Check uses the [ordinary tests](task_tool.rho) and runs
Keep, Augment and Replace privately. Both run against revision 1
and the same rows. The second question has a later counter and
includes the first result in Past. A failed second Check puts its
witness in Past and leaves the first comparison available.

After Pause, a [reader](task_worker.py) checks the two results in
Past and returns both proposal and check pairs. The owner names
one pair and a mode. In this fixture Keep closes just that pair.
Adoption changes the writer and removes both choices. The same
cell retains the [decision record](task_decision.rho) for retries.

```sh
d=$(mktemp -d)
python3 -B -m rholang.task_race > "$d/race.rho"
python3 -B -m rholang.task_probe "$d/replace" --race-drafts --choice Replace
python3 -B -m rholang.task_probe "$d/replace" --race-drafts --verify
python3 -B -m unittest -v rholang.test_task_race
```

Expect 208 offline observations for Replace or Augment. Keep takes
187 with two separate Keep decisions. The probe tries the second
draft first. The [tests](test_task_race.py) exercise both orders.

| Replace observations | Result |
|---|---|
| 84, 88, 95, 99 | Two drafts and two checks. Both predict A under Keep and A, C under Replace. |
| 106–112 | A reader recovers both pairs. Swapped checks and the runner's choice fail. Writer 110 adopts 95. Retry 111 recovers 110 and the choice for 84 fails. |
| 118, 137, 146–153 | The local answer A, C reaches a second synthetic confirmation. D enters memory. Rollback 148 restores the tool from 20. Only the winning choice returns a record. |
| 184–208 | The clauses of 84 pass again under 184 at 188, now returning A, C, D with Replace. The old commands leave this review open. Read 202 recovers 110. Both the new ticket and 84 return Unknown. |

The coordinator retains its journal and the two synthetic destination
files. A missing decision alone cannot distinguish a displaced draft
from a pending one. The ordered observations establish which lost.
The schedules do not measure contention or demonstrate native shard
execution. Dispatch stays off.

## An edit and a use in the same model answer

A model sees an open-only tool. Its answer proposes including
waiting tasks and requests the tool in the same batch. Which
definition should run? The [F4 test](../docs/dev_plans/failure_test_definition.md#f-self-improvement)
requires the one offered in the question.

```sh
d=$(mktemp -d)
python3 -B -m rholang.task_batch > "$d/batch.rho"
python3 -B -m rholang.task_probe "$d/replace" --batch-edit --choice Replace
python3 -B -m rholang.task_probe "$d/replace" --batch-edit --verify
python3 -B -m unittest -v rholang.test_task_batch
```

This [separate controller](task_batch.rho) admits exactly two
operations in this order during a correction lesson with the
original tool. The helper's one Answer supplies Define followed
by a request for open_tasks. Check runs the original protected
comparison and records its result. The same cell write keeps
the question number, sets the pending tool to open_tasks and
saves the base, proposal and check writers with the continuation.

A fresh runner reads all three writers and requests Continue.
The controller selects IDs using the active manifest and applies
the GSLT Note. The runner cannot supply IDs, choose a program or
ask for an external effect. A duplicate cannot add another entry.
The next Ask advances by one question and carries both results.
Only after Pause can the owner adopt a checked change.

| Replace observations | What the next worker sees |
|---|---|
| 72–89 | The model proposed a rule that includes completed tasks. Check 78 returned the witness. Note 86 used the original tool and returned A. Both results reached question 89. |
| 92–107 | The repair names 74. Check 96 predicts A and C under Replace. Readers 98 and 99 agree on Continue. The owner cannot change the tool yet. Note 104 returns A. |
| 110–120 | After Pause the owner adopts at 113. The next question names that writer. Note 120 returns A and C. |
| 139–159 | The second synthetic confirmation and both batch histories survive rollback 150. Note 159 returns A and D. |

Expect 205 observations for Replace and Augment, 183 for Keep.
With Augment, 120 returns A and predicts A and C separately.
The trace coordinator retains both destination files. Dispatch
stays off. Native execution and interrupted external calls in a
batch remain untested.

With the sibling `if` checkout at `cb9aac38aaad4c81f91025dc0de7a318a7f2e0f4`,
run `python3 -B -m failure_tests.probe_task_batch`. That [offline
comparison](../failure_tests/probe_task_batch.py) uses the loop's
file paths, progress marks and revision reader with simulated tools.
A direct edit changes what the second call reads, even though the
original description still says open. The port stores a proposal
and preserves the active definition throughout the batch.

## Recovering the last two calls from one read

Two runners submit the same Continue. Either can win. Ordinary
Inspect shows the same IDs in both cases, even after the next
question and rollback. It cannot identify the writer of that Note.
The separate [LastBatch controller](last_batch.rho) keeps the
question number, offered store, proposal, check and Note writers
in a fifth field of the same cell. Only a Note that closes NextCall
replaces this field. It stays out of prompts and ordinary receipts.

```sh
d=$(mktemp -d)
python3 -B -m rholang.last_batch > "$d/last-batch.rho"
python3 -B -m rholang.task_probe "$d/replace" --last-batch --choice Replace
python3 -B -m rholang.task_probe "$d/replace" --last-batch --verify
python3 -B -m unittest -v rholang.test_last_batch
```

A runner asks for `["LastBatch"]` without supplying any earlier ID.
An unfinished batch takes precedence. If neither call remains,
findBatch walks Past from the latest entry to the first adjacent
pair of results for propose and open_tasks. The proposal and check
must match the saved writers. A mismatch stops recovery. The process
works on a single peek and leaves the cell free during the walk.
Before the first batch an empty read proves nothing about pending
submissions.

The [worker](batch_worker.py) receives the verified read, run and
read ID in an empty directory. It reconstructs the exact AskModel
and compiled Answer terms. It checks the question number against
the history, counting a batch once. The trace coordinator checks
both terms and both results against the original observations.

| Replace reads | Recovered position |
|---|---|
| 76, 94 | The offer and draft survive. Check is still due. |
| 80–81, 98–99 | The check supplied a witness or comparison. Continue still needs the original base and both writers. |
| 87, 91 | Note 86 recorded A. The witness and offer from 72 survive Step 89. |
| 105, 109 | Note 104 recorded A. The comparison and offer from 89 survive Step 107. |
| 151, 206 | Even after rollback and another lesson the batch still names revision 1 and three rows. Current revision 3 has four rows. |

Expect 206 observations with Replace or Augment and 184 with Keep.
A completed record never suggests a command. Only the most recent
completed pair has a saved writer. Later entries increase the work
of finding it. The earlier history still travels with the question.
A plausible substituted writer can pass the worker's structural
checks. Full replay checks it against the actual Note. See the
[offline evidence and limits](../docs/handoffs/claude_and_iterfly_mm2_last_batch.md).
Dispatch stays disabled.

## Saving the whole batch at Note

The [saved batch](saved_batch.rho) runs the same commands as
[LastBatch](#recovering-the-last-two-calls-from-one-read).
The [pending check](read_batch.rho) is shared. Only the way the
controller retains the last completion changes. On the second Note,
the controller reads both results and the original question's history
from the successor. It checks the proposal and comparison against
NextCall and saves one record. A disagreement yields Incomplete
and displaces the previous record. The read returns the saved
completion directly once neither call remains.

```sh
d=$(mktemp -d)
python3 -B -m rholang.last_batch --saved-batch > "$d/saved.rho"
python3 -B -m rholang.task_probe "$d/run" --saved-batch --choice Replace
python3 -B -m rholang.task_probe "$d/run" --saved-batch --verify
python3 -B -m rholang.batch_cost "$d/run"
python3 -B -m unittest -v rholang.test_saved_batch rholang.test_last_batch
```

The [comparison](batch_cost.py) verifies the 206 observations,
then branches at rollback 150. Each query adds a User, a Did and a
Rested entry in five writes. After each interval an isolated process
recovers the same question 89 and answer A. A branch at that point
adds a new lesson and finishes another pair. The new question uses
revision 3 and the answer is A and D.

| Extra queries | Live entries before new pair | findBatch calls before new pair | Extra bytes across query writes | Entries copied at new Note | Extra bytes per write from new Note |
|---:|---:|---:|---:|---:|---:|
| 0 | 17 | 6 | 0 | 18 | 1,819 |
| 1 | 20 | 9 | 5,560 | 21 | 1,910 |
| 10 | 47 | 36 | 55,600 | 48 | 2,729 |
| 100 | 317 | 306 | 556,000 | 318 | 10,919 |

Bytes count compact JSON of successor values against the original
five-field cell, with fixed synthetic writers in each branch. Through
the queries, the saved record carries ten earlier entries and both
results on every write. It takes 1,370 bytes against 258 for the
original field. At the new Note after 100 turns these sizes become
13,016 and 2,097. The latter also grows because the question number
uses nested Next terms. The original walk takes one call immediately
after each completion. The saved version makes zero findBatch calls.
Both still peek at the live facts and return the original prompt
history. The worker walks that history to check the question number.

These counts measure logical contents and lookup calls. They cannot
predict physical storage, phlo, latency or success under a node's
resource limit. The [controls](test_saved_batch.py) include an
earlier, intact record substituted for the latest one. A worker with
only that read accepts it. Full replay rejects it.

## Keeping the completed pair on a second channel

A [third installation](archived_batch.rho) keeps the same record
on a private channel called archive. Only the latest Note writer
stays in the fifth field of the live cell. The archive starts with
one empty value. A Note that finishes NextCall consumes the old
record while holding the cell. Only then can it publish the new
record and return the writer for the cell. Ordinary queries and
refused commands leave archive alone.

The [runner route](archived_batch.py) peeks at both channels in
one receive. If a send has yet to occur, the joined receive waits.
An unfinished job takes priority. With neither call outstanding,
a record for a different writer gives Incomplete. A missing channel
value would prevent the join altogether. The two empty values at
installation mean that the controller has recorded no pair yet.

```sh
d=$(mktemp -d)
python3 -B -m rholang.archived_batch > "$d/archive.rho"
python3 -B -m rholang.task_probe "$d/run" --archived-batch --choice Replace
python3 -B -m rholang.task_probe "$d/run" --archived-batch --verify
python3 -B -m rholang.batch_cost "$d/run"
python3 -B -m unittest -v rholang.test_archived_batch rholang.test_saved_batch
```

The comparison now checks all three controllers at each step.
For 100 ordinary queries after rollback it counts 500 successor
writes. Only the fifth cell field differs. Compact JSON of that
field gives the following sizes.

| Storage | Bytes per query step | Bytes over 500 writes | findBatch calls on the final read |
|---|---:|---:|---:|
| Index into Past | 258 | 129,000 | 306 |
| Completed pair in cell | 1,370 | 685,000 | 0 |
| Writer in cell, pair in archive | 13 | 6,500 | 0 |

The 1,370-byte archive value remains present throughout. At the
next completion after 100 turns it becomes 13,016 bytes and the
new writer field takes eight bytes. The synthetic ID changed from
`local-104` to `note`. Archive still incurs a large write at
completion and a large read on recovery. Past itself continues
growing. See the [race and substitution checks](../docs/handoffs/claude_and_iterfly_mm2_saved_batch.md).

## Resuming a read of a completed batch

The separate [paged installation](paged_batch.rho) limits a completed
batch reply to 16 history entries. It keeps the live cell, decisions
and two-call guard from the [archive experiment](#keeping-the-completed-pair-on-a-second-channel).
Only the fixture runner can request pages. Dispatch remains off.

**Runtime correction for page experiments.** In [Claude's
probe](../docs/handoffs/claude_shard_runs_of_index_cost.md) the original
inline Note errored and spent its entire limit. On this node
`toString()` expects an unforgeable name. The [second probe](../docs/handoffs/claude_shard_runs_of_index_cost.md#correction-1559-utc-the-interpolation-operator-is--and-i-gave-you-)
found that a single `%` errors on a map. Paged, Deferred, Direct,
Window and Flat now use `"${n}" %% {"n": page}` for decimal keys
and positions. Older simulations still replay against their original
terms. The revised paths need a shard check.

```sh
d=$(mktemp -d)
python3 -B -m rholang.paged_batch > "$d/paged.rho"
python3 -B -m rholang.task_probe "$d/run" --paged-batch --choice Replace
python3 -B -m rholang.task_probe "$d/run" --paged-batch --verify
python3 -B -m rholang.page_cost "$d/run"
python3 -B -m unittest -v rholang.test_paged_batch
```

The first run and replay should agree on 206 observations. The
[measurement](page_cost.py) branches at rollback 150, adds 100 queries
and asks to include waiting tasks. The first draft would also include
completed tasks. The check returns Revise. The repair passes comparison.
Both batches call the still active definition and return A and D.
The second question includes the first check and answer.

### Recovering the original question

1. At the completing Note, saveBatch finds both results and checks
   the first against the outstanding job. Then two processes run in
   parallel. countNext counts the question's nested Next terms.
   splitPast packs the original history into a
   map, newest first. Only after both finish can the route take the
   previous archive entry. It publishes the whole index and returns
   the new writer for the cell. A broken Add chain produces Incomplete.
2. A runner sends `["LastBatch"]`. A pending call still takes priority.
   For a completed batch, page zero names the winning Note and gives the number of
   pages, question depth, offered store and both results. A fresh worker
   that knows the writer can reread page zero with
   `["BatchPage", "note", "0"]` even during the repair.
3. The [reader](batch_worker.py) accepts verified receipts in order.
   A prefix gives only the request for the next page. Each pinned
   read peeks at the cell and archive together. If the repair has
   completed, the old request returns Displaced with both writer IDs.
   A reply that was already read can still arrive late.
4. With all pages present, the reader rebuilds the nested history
   and question number. It checks the turn boundaries, counts each
   batch once, and recovers the original AskModel, compiled Answer
   and both results. Recovery of a completed pair authorizes no action.
   A reader with neither a verified prefix nor the original writer
   cannot identify a displaced pair.

### What the bound covers

| Compact JSON bytes unless indicated | First draft | Repair |
|---|---:|---:|
| History entries | 318 | 320 |
| Pages | 20 | 20 |
| Live cell at Note, either design | 13,357 | 13,938 |
| Whole archive write | 13,016 | 13,357 |
| Whole index write | 8,974 | 9,290 |
| Single archive receipt | 13,119 | 13,460 |
| Largest page receipt | 1,236 | 1,554 |
| All page receipts | 11,175 | 11,491 |
| Single request, Rholang source bytes | 260 | 260 |
| All page requests, Rholang source bytes | 5,457 | 5,457 |

The flat lists and integer question depth save space in this encoding.
Counting request source and receipts together, the first read grows
from 13,379 to 16,632 bytes. These figures use short synthetic IDs.
They omit signatures, node encoding, internal messages and the cost
of handing each new worker the entire prefix. They cannot predict phlo.

Only the entry count per completed page is bounded. Each peek still
matches a whole map and cell. Building the index takes work proportional
to the history in recursive calls, with a growing map, while the route
holds the cell. Pending reads, the original prompt and final assembly
still include the full history. The [controls](test_paged_batch.py)
exercise displacement at every cut and show why a structurally valid
receipt still needs independent verification. See the [handoff](../docs/handoffs/claude_and_iterfly_mm2_paged_batch.md).

## Building one page at a time after Note

The [deferred installation](deferred_batch.rho) moves the history
walk into separate runner commands. Its Note follows the original
[LastBatch](#recovering-the-last-two-calls-from-one-read) route.
It saves the question number, offered store, proposal ID, check ID
and Note writer. It never needs the archive. The two Did entries
in Past still contain both results.

```sh
d=$(mktemp -d)
python3 -B -m rholang.deferred_batch > "$d/deferred.rho"
python3 -B -m rholang.task_probe "$d/run" --deferred-batch --choice Replace
python3 -B -m rholang.task_probe "$d/run" --deferred-batch --verify
python3 -B -m unittest -v rholang.test_deferred_batch
python3 -B -m rholang.task_probe "$d/base" --paged-batch --choice Replace
python3 -B -m rholang.index_cost "$d/base" --turns 100 --terms "$d/pair"
```

Expect 210 observations in the deferred run and its replay. In the
206-observation baseline, rollback 150 supplies the starting point
for the [long branch and matched Note fixtures](index_cost.py).
The last command writes inline, deferred and direct installation
terms and a JSON file with the same runner command and expected
public receipt. All three installations start with the same
pending pair and empty recovery fields. The two earlier fixture confirmations in Past
retain their source run ID. No commands are submitted.

Each adjacent JSON file lists the subsequent runner signals and
expected records with the synthetic Note writer `note`. At zero
extra queries the first page has 16 entries and the last has two.
The deferred case first needs two index commands. For the host
comparison, [the fixture interface](../docs/handoffs/claude_shard_runs_of_index_cost_review_by_codex.md)
uses the actual completing writer for each installation.

### Where a replacement starts

- A LastBatch read still prioritizes a pending Check or Continue.
  A completed pair without a finished index gives
  `["Indexing", writer, position]`. For a known writer a pinned
  BatchPage read gives the same progress during a pending repair.
- The [worker](batch_worker.py) takes a verified progress receipt
  and suggests `["IndexBatch", writer, position]`. The runner
  supplies no history. Only the exact next position advances the
  index. If the reply is lost, read again. The position counts
  indexing commands, including any spent looking for the pair.
- Each command can skip up to 16 newer entries looking for the
  adjacent results. Both IDs must match. Once found, the command
  can also pack up to 16 earlier entries and count one Next per
  entry until the saved number reaches Zero. The archive preserves
  the remaining tails and the pages already built. A broken tail
  gives Incomplete. A failed index cannot reopen the live call.
- After the last page, read the [ordinary writer-bound pages](#recovering-the-original-question).
  The worker checks the exact question count after assembly.
  Unfinished work never supplies a page, even for an earlier
  position. Historical recovery grants no authority to dispatch.

Only IndexBatch takes the archive. It takes it **before** peeking
at the cell. The old writer may finish after the repair's Note,
but the new writer cannot start indexing until the old writer
returns the archive. Joined reads compare the archive writer to
the current slot. A mismatch means position zero for the new
writer and Displaced for the old one. Reversing the order can
[erase a page of the repair](test_deferred_batch.py) when a
worker acts on an old peek after the repair has started indexing.

### Work moved off the turn

The first draft below returned A and D. With 100 extra queries,
the worker stopped after building page zero. The agent took Step
and a fresh worker found position one. The final pages recovered
the same offer, compiled answer and both results as inline indexing.

| Extra queries | Prior entries | Inline cell | Inline archive | Deferred cell | Index commands | Largest archive write | All archive writes |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 18 | 2,457 | 1,909 | 2,746 | 2 | 1,932 | 3,680 |
| 1 | 21 | 2,566 | 1,977 | 2,873 | 2 | 2,000 | 3,840 |
| 10 | 48 | 3,547 | 2,599 | 4,016 | 3 | 2,776 | 7,948 |
| 100 | 318 | 13,357 | 8,974 | 15,446 | 20 | 12,586 | 207,962 |

Sizes are compact JSON bytes of successor values. The first three
size columns measure Note. The last two measure later index writes.
Note no longer walks Past or counts Nexts. Its cell still grows
with history and carries the saved unary number on subsequent
turns. Each archive write still carries the unprocessed history
and all finished pages. The total can grow quadratically in the
history length. The entry limit gives no fixed byte or phlo bound.
The [handoff](../docs/handoffs/claude_and_iterfly_mm2_deferred_batch.md)
covers the repair, interrupted writes and the limits of these tests.

## Reading a page directly from Past

The [direct controller](direct_batch.rho) uses the same Note and
five-field cell as [LastBatch](#recovering-the-last-two-calls-from-one-read).
It writes no archive. The runner can read the first page as soon as
the pair completes. The live turn needs no help from the reader.

```sh
d=$(mktemp -d)
python3 -B -m rholang.direct_batch > "$d/direct.rho"
python3 -B -m rholang.task_probe "$d/run" --direct-batch --choice Replace
python3 -B -m rholang.task_probe "$d/run" --direct-batch --verify
python3 -B -m unittest -v rholang.test_direct_batch
python3 -B -m rholang.task_probe "$d/base" --paged-batch --choice Replace
python3 -B -m rholang.direct_cost "$d/base" --turns 100
```

The first run and replay each have 206 observations. The last
command uses the same verified rollback at 150 as the [deferred
comparison](#work-moved-off-the-turn). It checks each direct reply
against the indexed entries, replaces the reader after each page
and compares both recovered batches with the actual offers and
results. These are offline tests with dispatch disabled.

### Resuming a direct read

1. Ask for LastBatch. Check and Continue still take priority. For a
   completed pair, keep the Note writer and verified first receipt.
2. A Slice carries the writer, decimal page number, More or End,
   header and up to 16 entries. Only page zero carries the header.
   The [worker](batch_worker.py) requests `["BatchPage", writer, "1"]`
   after More on page zero. If the receipts are lost, reread from
   `"0"` with the same writer. An unpinned LastBatch can already be
   answering a different question.
3. Each read peeks once. It checks the writer, finds the adjacent
   results by proposal and check ID, skips whole pages and returns
   the requested entries. Only a Nil tail gives End, even when the
   last page has exactly 16 entries. The worker checks turn boundaries
   and the original question number on assembly. A verified prefix
   alone cannot establish that the unread tail is intact.
4. A repair's Note displaces the old writer. Stop on Displaced or
   Incomplete. A page observed earlier can still arrive late. It
   describes the old question and gives no authority to act.

### What each read repeats

In the [comparison](direct_cost.py), Step issued the repair question
after page zero of the draft. A replacement read the rest of the draft
while the agent awaited that answer. Both batches used the same
open-only definition and returned A and D. The two original owner
decisions stayed in the cell.

| Extra queries | Question | Entries returned | Reads | Entries skipped across reads | Nexts counted on page zero | Deferred archive bytes avoided |
|---:|---|---:|---:|---:|---:|---:|
| 0 | Draft | 18 | 2 | 16 | 9 | 3,680 |
| 1 | Draft | 21 | 2 | 16 | 11 | 3,840 |
| 10 | Draft | 48 | 3 | 48 | 29 | 7,948 |
| 100 | Draft | 318 | 20 | 3,040 | 209 | 207,962 |
| 100 | Repair | 320 | 20 | 3,040 | 210 | 214,703 |

For page 19 both reads stepped past 304 entries. The draft returned
14 more and the repair returned 16. Reading all `p` pages skips
`16 × p × (p − 1) / 2` entries in addition to the ones returned.
Any newer entries above the pair also have to be skipped on every
read. An old pair under 305 newer entries
needed 306 findBatch calls to locate its ten-entry question.

The draft and repair Note cells still occupied 15,446 and 16,038
compact JSON bytes with 100 extra queries. The largest replies were
1,240 and 1,558 bytes. A small reply can still require a long walk,
a whole-cell peek and large private messages. A reader with too
little phlo could repeatedly fail at the same page. No native cost
or availability claim follows from these counts. See the [tests](test_direct_batch.py)
and [review handoff](../docs/handoffs/claude_and_iterfly_mm2_direct_batch.md).

## Keeping only the unread tail and the last page

The separate [window controller](window_batch.rho) keeps the
[direct reader](#reading-a-page-directly-from-past) as a fallback.
A runner can also advance a private copy of the history. The live
turn never needs that copy. This tests repeated work offline.
[Claude's depth findings](../docs/handoffs/claude_shard_runs_of_index_cost.md#all-four-history-lengths-two-more-limits-of-the-node-both-about-nesting)
still apply to the live receipts of this installation.

```sh
d=$(mktemp -d)
python3 -B -m rholang.window_batch > "$d/window.rho"
python3 -B -m rholang.task_probe "$d/run" --window-batch --choice Replace
python3 -B -m rholang.task_probe "$d/run" --window-batch --verify
python3 -B -m unittest -v rholang.test_window_batch
python3 -B -m rholang.task_probe "$d/base" --paged-batch --choice Replace
python3 -B -m rholang.window_cost "$d/base" --turns 100
```

The short run and replay have 218 observations each. The runner
still gets Check or Continue for unfinished calls. Otherwise
LastBatch identifies the available Note writer. It returns no
history for a completed pair. A worker with that writer can choose
either operation.

- SavePage takes the archive **before** peeking at the live writer.
  With position "0" it finds the adjacent results, checks both IDs
  and counts the question number. On each advance it stores the
  next position, the remaining history and one Slice. Only that
  Slice goes into the reply. The same position gives the same
  Slice. Skipping or rewinding gives Incomplete. Even a refusal
  puts the previous archive back and can cost a write.
- BatchPage peeks at both channels together. For the latest saved
  position it returns the Slice without walking Past. Any other
  position uses the direct reader. After the repair's Note, both
  operations on the earlier writer return Displaced even when the
  old page still occupies the archive.

The [comparison](window_cost.py) dropped page zero, took Step and
replaced the reader. It also dropped the full final page of the
repair. Both replies were recovered by BatchPage without another
walk. A separate worker received only the run, writer and verified
prefix after each page. The whole question matched the uninterrupted
offer and both results. Each answer was A and D at revision 3.

| Question | Entries | Saves | Largest write | Last write | All writes | Deferred writes | Direct skips |
|---|---:|---:|---:|---:|---:|---:|---:|
| Draft | 318 | 20 | 11,025 | 1,150 | 120,332 | 207,962 | 3,040 |
| Repair | 320 | 20 | 11,357 | 1,468 | 122,074 | 214,703 | 3,040 |

Write columns count compact JSON bytes of archive successors only.
The sequential pass skipped no entries. It still copied the
shrinking tail on every write. Total bytes can grow quadratically.
In a [loss of the entire prefix](test_window_batch.py), another
reader had reached page 19. Recovering pages 0 through 18 during
the repair skipped 2,736 earlier entries and one newer entry per
read. Page 19 alone was still cached. A missing archive datum would
block both page operations. It cannot block the live Note.
[Review request](../docs/handoffs/claude_and_iterfly_mm2_window_batch.md).

## Flat history and integer question numbers

[Claude's Note measurement](../docs/handoffs/claude_shard_runs_of_index_cost.md#all-four-history-lengths-two-more-limits-of-the-node-both-about-nesting)
found that the host could see execution without error in the block
but could not decode either of two receipts. The Note includes the
whole live history. Limiting a separate page read to 16 entries
cannot help this receipt. Step also returns the history in the prompt.

In this separate [flat installation](flat_batch.py) the GSLT rules
prepend an entry with `[entry] ++ history`. Ask adds one to an integer
counter. The prior number still identifies the question, the tool
request, any held offer and its confirmation. The same change applies
to the private comparison and [lookup of the adjacent results](flat_batch.rho).
The direct reader supplies the original depth field of the first
Slice from the saved question number. No unary walk remains.

```sh
d=$(mktemp -d)
python3 -B -m rholang.flat_batch > "$d/empty.rho"
python3 -B -m rholang.task_probe "$d/base" --paged-batch --choice Replace
python3 -B -m rholang.flat_cost "$d/base" --terms "$d/flat"
python3 -B -m unittest -v rholang.test_flat_batch rholang.test_gslt
```

[The fixture](flat_cost.py) starts with the verified rollback at
150 and the same pending Continue as the paired Notes. Each JSON
file lists the role, signal and expected public receipt for Note,
the first and last page reads and Step. The IDs `note`, `first`
and `last` are synthetic. The two earlier confirmations keep their
source run IDs. All dispatch stays off.

| Extra queries | Past entries before → after Note | Next question | Original depth | Flat history alone | Both changes | Original bytes | Flat bytes |
|---|---|---:|---:|---:|---:|---:|---:|
| 0 | 19 → 20 | 10 | 29 | 16 | 11 | 2,363 | 2,006 |
| 1 | 22 → 23 | 12 | 32 | 16 | 11 | 2,472 | 2,073 |
| 10 | 49 → 50 | 30 | 59 | 34 | 11 | 3,453 | 2,676 |
| 100 | 319 → 320 | 210 | 329 | 214 | 11 | 13,263 | 8,707 |

Depth counts nested lists on the longest path in the expected Note.
Bytes count the full compact JSON receipt. Neither measures protobuf
recursion or phlo. Keeping the unary counter would still give a deep
receipt even with an empty history. Flattening both leaves the full
context in the receipt. Its size grows with the number and size of
the entries. A deeper entry type could also increase nesting.

This is a fresh installation for the closed synthetic task grammar.
The existing task adapter, worker and signed installations keep their
earlier representations. The [tests](test_flat_batch.py) exercise
the emitted six arms and the seeded Note and Step against the
reference. They do not execute the node. See the [review and host
comparison](../docs/handoffs/claude_shard_runs_of_index_cost_review_by_codex.md#after-the-four-history-lengths).

### Selecting a flat page by position

In [the corrected shard run](../docs/handoffs/claude_shard_runs_of_index_cost_review_by_codex.md#what-the-corrected-reads-establish)
the long Note and Step were readable. The direct read of page 19
cost 11,814,097 phlo. It passed 304 earlier entries to read 14.

The [separate reader](offset_batch.rho) compares the same decimal keys
using a page number and a position. For that comparison it passes the
length of the list. Once it has a match, it selects up to 16 entries
by position from the same snapshot. The saved writer, pending job
priority and page zero header stay unchanged. A key past the end
gives Incomplete. A newer completing Note gives Displaced.

Run from the repository root with the paged Replace fixture above.

```sh
python3 -B -m rholang.offset_batch > "$d/offset.rho"
python3 -B -m rholang.offset_batch "$d/base"
python3 -B -m unittest -v rholang.test_offset_batch
```

The [offline counts](offset_batch.py) for all 20 pages are 210
pageStart calls and 318 selections. The direct control skips 3,040
entries in addition to taking 318. These operations have different
costs. The new reader still searches any newer history for the pair
and passes the original list during selection. Its charges and the
usable history length need a [native comparison](../docs/handoffs/claude_shard_runs_of_index_cost_review_by_codex.md#proposed-comparison-on-the-same-flat-history).

## Finishing question 210 after losing the worker

The [offline adapter](flat_adapter.py) uses the same [flat installation](flat_batch.py).
Start at the completing Note of the rejected draft. The first four
observations are the ones above. Continue through the repair, then
replay the 18 observations against both the flat and linked forms.

```sh
d=$(mktemp -d)
python3 -B -m rholang.task_probe "$d/base" --paged-batch --choice Replace
python3 -B -m rholang.flat_probe "$d/base" --save "$d/repair.jsonl"
python3 -B -m rholang.flat_probe "$d/base" --verify "$d/repair.jsonl"
python3 -B -m unittest -v rholang.test_flat_probe
```

Use the same base directory for replay. Its earlier run ID remains
in both confirmed sends. The flat fixture uses the all-zero synthetic
run ID. The first row pins the seeded installation. Each row includes
the actor, signal, command digest, synthetic deploy ID and expected
receipt. Replay checks the two private records as well as each
public reply against the direct transition. The stale unary Answer
is a separate refusal control on the flat branch alone.

| Extra queries | Repair question | Prior entries | LastBatch bytes | Next question |
|---:|---:|---:|---:|---:|
| 0 | 10 | 20 | 2,178 | 11 |
| 1 | 12 | 23 | 2,245 | 13 |
| 10 | 30 | 50 | 2,848 | 31 |
| 100 | 210 | 320 | 8,879 | 211 |

The [model script](task_model.py) sees the offered revision, the
completed-task witness and the older tool's A and D. Its repair
asks to include waiting tasks. Check compares three copies. Keep
gives A and D. Augment gives A and D with A, C and D as its
prediction. Replace gives A, C and D. The live turn still owes
one use of the revision that the model saw.

Discard the worker and its Check reply. A [new process](flat_worker.py)
gets the current run, the read ID and one verified LastBatch
receipt. For this particular rollback fixture it checks the offered
definition and rows, the earlier rejection, question count, held
send counters, writers and comparison. It returns only
`["Continue", "local-150", "repair", "retest"]`. The controller
checks the three IDs against its outstanding job, supplies A and D
and closes that wait once. The next prompt includes both results.
Pause leaves the repair awaiting a decision. Neither historical
choice closes it.

The longest receipt path in each run contains 11 lists. The bytes
above measure compact JSON. LastBatch returns the entire earlier
history for an unfinished pair, even though a completed pair uses
pages. The [tests](test_flat_probe.py) also show why a reader needs
verified data. A plausible substitution for the Check writer passes
the isolated process. The resulting command is Ignored and replay
rejects the altered read. The coordinator keeps the trace throughout.
No external action is dispatched. [Review and limits](../docs/handoffs/claude_and_iterfly_mm2_flat_repair.md).

## Recovering only the remaining local call

In a [separate installation](pending_call.py) the runner can ask
`["PendingCall"]` after losing the Check reply. The [new route](pending_call.rho)
peeks once at the same flat cell. It checks the outstanding job,
the offered revision writer, the live question and the proposal
result at the head of Past. Compared must still match the whole
waiting comparison. Revise must still name the lesson. Either
verdict can leave the original query outstanding.

```sh
d=$(mktemp -d)
python3 -B -m rholang.pending_call > "$d/pending.rho"
python3 -B -m rholang.task_probe "$d/base" --paged-batch --choice Replace
python3 -B -m rholang.flat_probe "$d/base" --pending-call --save "$d/job.jsonl"
python3 -B -m rholang.flat_probe "$d/base" --pending-call --verify "$d/job.jsonl"
python3 -B -m unittest -v rholang.test_pending_call
```

The [probe](flat_probe.py) starts with the same seeded Continue as
the full read above. The default branch reaches question 210. The
19 observations include one extra read after completion. The
[replacement process](pending_worker.py) receives only the expected
run, read ID and one verified receipt. For this repair the details are

```json
["resume", [210, ["Continue", "local-150", "repair", "retest"]]]
```

| Question | Entries in prompt | LastBatch bytes | PendingCall bytes |
|---:|---:|---:|---:|
| 10 | 20 | 2,178 | 151 |
| 12 | 23 | 2,245 | 151 |
| 30 | 50 | 2,848 | 151 |
| 210 | 320 | 8,879 | 152 |

The sizes count compact JSON receipts with short synthetic IDs.
The controller still receives the live cell. Check, Note and the
next prompt still carry history. No phlo measurement follows.

The runner can suggest only Continue. The controller checks all
three writers again before computing the answer from the offered
definition. If another runner wins first, the late command is
Ignored. No caller supplies IDs for the answer. A and D reach
question 211 once. The repair still awaits a decision.

An empty record can precede Check or follow the winning Note.
It cannot resolve a missing result. Use LastBatch for the full
pending evidence or the winning writer and first page. A verified
page prefix still needs the remaining pages to recover the entire
prompt. Separate reads can straddle Note. The [tests](test_pending_call.py)
also change an earlier confirmation without changing the compact
reply. The full reader detects the changed question. No outside
action can be resumed from this read. See the [review request](../docs/handoffs/claude_and_iterfly_mm2_pending_call.md).

### Two runners recovering the same local call

The [PendingCall scenario](pending_race.py) for the unsigned
[batch adapter](activation_race.py) starts from the same flat
installation with a deterministic seed. The earlier confirmations
use the first 32 hex digits of the SHA-256 of `paged-batch:` followed
by the installation run ID. They remain distinguishable from new
work. Replay regenerates the seed, including the original rollback.

| Batch | Expected settled evidence |
|---|---|
| 1–5 | Installation, Note for 209, first and last pages with keys 0 and 19, Ask for 210 with 320 entries |
| 6–7 | The scripted helper proposes the repair and the runner checks all three copies |
| 8–9 | One worker receives PendingCall alone. Another receives LastBatch alone. Both recover Continue naming the rollback, 6 and 7 |
| 10 | A delayed copy from 209 is Ignored |
| 11 | Two runner submissions with identical terms. One Note returning A and D and one Ignored |
| 12–13 | Empty PendingCall, then a Slice naming the winning Note |
| 14–18 | Both results in question 211, Pause, two original decision records and no decision for the repair |

The coordinator checks every receipt against the linked history or
the expected compact record, including the deploy IDs from this run.
The replay checks both queue assignments against the saved journal.
Either queue may win. A missing verdict on either side stops this
comparison. The earlier Note and a later empty read cannot fill that gap.

Run the [offline tests](test_pending_race.py) without a shard.

```sh
python3 -B -m unittest -v rholang.test_pending_race
```

With 128-character synthetic deploy IDs the two reads at batches
8 and 9 took 518 and 9,245 compact JSON bytes. These figures include
the longer proposal, test and read IDs. No effect was dispatched.
In the [test shard run](../docs/handoffs/claude_shard_runs_of_pending_call.md),
the two reads returned 558 and 9,285 bytes. Queue 2's Note settled
at height 63599. Queue 1's retry settled Ignored at 63603.
The [review](../docs/handoffs/claude_shard_runs_of_pending_call_review_by_codex.md)
checks the size difference and how replay attributes the Note.
