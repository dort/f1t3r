# Can a new worker finish learning a rule?

Yes, in the local [MM2 experiment](MM2.md). The first learner
disappears **before its first proposal is submitted**. The next
learner starts from a fresh observation after that proposal. Repeat
this after each step, even when the proposal failed. Twelve processes
were enough to learn two related queries, exercise both and recover
the final program.

This is a test of losing the proposing worker and its working
directory. A trusted coordinator still runs on the same host.
The [Rholang version](recover.rho) also passed a [44-observation
Replace run](../docs/handoffs/claude_shard_runs_of_mm2.md) on the
isolated shard.

## Try the experiment

From the f1t3r root, render the full installation with fixture
identities. Run and replay the experiment in a fresh directory.

```sh
d=$(mktemp -d)
python3 -B -m rholang.recover > "$d/controller.rho"
python3 -B -m rholang.recover_probe "$d/replace" --choice Replace
python3 -B -m rholang.recover_probe "$d/replace" --verify
cat "$d/replace/installed.mm2"
python3 -B -m unittest -v rholang.test_recover
```

Add `--mork "$MORK_BIN"` to both probe commands to check every draft
in [MORK](MM2.md#compare-with-mork). The native comparison and
`--verify` run locally. Replay computes the planner's decisions again
from the recorded observations without starting new learners or
reissuing a command. The trace records the inputs and controller
responses. A separate [test](test_recover.py) watches the process
launches and checks that the previous directory is gone and the
new one holds only the two source files. At each of the twelve Replace
boundaries it also discards the planned action, reads the same state
again and checks that another process independently returns the same
action. This models loss before submission. If a submission might
already have happened, its outcome must be checked before proceeding.

## What each worker receives

The [probe](recover_probe.py) supplies an empty environment and a
fresh temporary directory with [the planner](learn_worker.py) and
[the MM2 implementation](mm2.py). Standard input contains one
controller receipt for a new `Inspect`. The coordinator verifies
the receipt and the deploy ID first. It never sends the trial logs,
earlier source files, protected answer table or signing material to
the planner. This tests data dependencies. All the code runs under
one operating system account.

The receipt includes history, active clauses, how each was adopted,
the current goal, a seed example and progress. The [reference](recover.py)
and Rholang candidate wrap the same six rewrites and admission rules
as the earlier experiment.

| Progress at rest | What a fresh worker can do |
|---|---|
| Empty, with another goal | Recover the installed clauses in order and synthesize a draft from the seed |
| Learning | Add the controller's labelled counterexamples to the seed and synthesize a better draft |
| Reviewed proposal | Identify the exact pending proposal for comparison, leaving the decision to the test owner |
| Practice | Predict the newly installed query's answer from Past and request an ordinary turn that uses it |
| Empty, with both goals complete | Reconstruct and return the installed MM2 source |

A failed draft now saves the row ID, status, due date and expected
answer inside the controller. A repeated witness overwrites the same
key. Only the protected checker can supply these rows. The next
learner does not need the previous draft. Removing the witness map
in a control test makes the learner repeat its first mistake.

After adoption the controller requires a Note for the new query before
it will review another proposal. An unrelated count cannot satisfy
this requirement. The original three comparison copies run for 13
turns each before each test owner decision. These comparisons remain
host checks. They are outside the controller's direct observation.

## Results on 2026-12-26 UTC

The parent starts with A active and due now and B waiting until later.
Both are open. Only A needs attention. A new process independently
predicts each answer before the ordinary turn. In Replace both turns
complete locally through Note. Augment retains both tool requests.

| Choice | Controller observations | Fresh workers | Drafts | Installed queries |
|---|---:|---:|---:|---|
| Keep | 21 | 4 | 3 | None |
| Augment | 46 | 12 | 7 | Open and Attention |
| Replace | 44 | 12 | 7 | Open and Attention |

For Replace, the twelve observations prompted three Open drafts, one
comparison, one use, four Attention drafts, one comparison, one use
and a final read. Five failed drafts left counterexamples. The second
program used Open to derive Attention. MORK agreed on every draft.
All three reports from Python 3.12 replayed identically on 3.14.

## Shard results

Claude ran Replace from a separate checkout of `2578e7f`. The probe
verified its saved observations. The separate checks of each lost
plan and comparisons with MORK ran locally. To repeat the shard test,
use the isolated test shard with the three development roles.
Keep one source revision throughout the run. Only the controller
runs on the shard. The worker directories and synthetic ledger are
on the host. The adapter compares the source digest before submission
and checks the reported term again when reading the receipt.

```sh
d=$(mktemp -d)
python3 -B -m rholang.recover_probe "$d/shard" --choice Replace --shard --if-checkout ../if
python3 -B -m rholang.recover_probe "$d/shard" --verify
```

## What if the owner retires Open during review of Attention?

[Iterfly raised this case](../docs/status/iterfly.md) after reviewing
the recovery design. The controller checks the parent **on submission**.
In [the admission rule](learn.rho) a proposal requires an empty pending
slot and `ref == base`. Retiring the active parent clears its pending
child. The owner can only approve the exact current review ticket.

The [additional probe](parent_probe.py) uses the same installation.
It retires Open after the comparison for Attention and then learns
identical Open clauses under a different ID. Five actions must leave
the state unchanged and produce no effect.

1. Approving the cancelled child.
2. Resubmitting it against the retired parent.
3. Naming the new parent before the owner decides.
4. Naming the old parent after the identical replacement is active.
5. Presenting the old approval against the new child's review.

The probe reads the controller again and checks the planner's next
parent ID. A fresh proposal, comparison and decision succeed. The
original clauses and final MM2 source match. Only the fresh IDs are
active. This scenario runs the planner in process. The earlier
recovery run tests process loss separately.

```sh
d=$(mktemp -d)
python3 -B -m rholang.parent_probe "$d/retire" --choice Replace
python3 -B -m rholang.parent_probe "$d/retire" --verify
```

Local Replace and Augment runs took 47 and 50 observations. Both
replayed identically and MORK agreed on all 14 drafts in each run.
Claude's [isolated shard run](../docs/handoffs/claude_shard_runs_of_mm2.md#the-retired-parent-probe-added-2026-12-26)
of Replace at `559254d` passed with 47 observations. The controller
ignored all five stale submissions, including the old decision after
readoption. The controller retains the current lesson's witnesses.
The host still owns the full comparison evidence. A ticket alone
cannot demonstrate that the trials ran.

## Can the comparison report be lost before approval?

Yes in this local experiment. For each pending ticket a
[comparison worker](compare_worker.py) runs all three alternatives
and exits. The harness discards its output and removes its working
directory. It then requests another Inspect. A second process receives
the expected run and ticket, the new read ID, the verified receipt
and an ordered snapshot from the synthetic service. It receives no
previous report or owner choice.

The replacement checks that the same ticket is still pending. It
compares the service rows with the most recent update to each key
in Past, including their order. This matters because an update also
changes where a key appears in an answer. Each of Keep, Augment and
Replace then runs for 13 turns on its own copy. The test owner
decides separately. The harness compares the resulting report with
a replay of the trace after the run.

```sh
d=$(mktemp -d)
python3 -B -m rholang.recover_probe "$d/repeat" --repeat-comparison --choice Replace
python3 -B -m rholang.recover_probe "$d/repeat" --repeat-comparison --verify
python3 -B -m unittest -v rholang.test_compare_worker
```

Local results on 2026-12-27 UTC, with native MORK checking each draft
and the Python 3.12 runs replayed on 3.14 using the same MORK binary.
The window covered **all** current service rows and all of Past.

| Test owner's choice | Observations | Reports lost and recomputed | Drafts checked |
|---|---:|---:|---:|
| Keep | 22 | 1 | 3 |
| Augment | 48 | 2 | 7 |
| Replace | 46 | 2 | 7 |

In Replace the Open comparison recorded 13 tool requests for Keep
and 6 for Replace. For Attention the counts were 12 and 6. All
answers and model prompts agreed. The tests also stop on a mismatched
read, run or ticket, missing or reordered rows, a changed due date,
an adopted proposal or a retired parent. A deliberately altered turn
count fails the final replay check.

Claude's [isolated shard run of Replace](../docs/handoffs/claude_shard_runs_of_mm2.md#the-repeated-comparison-probe-added-2026-12-27)
at `96f8ce5` passed with 46 observations and two repeated comparisons.
Each owner decision immediately followed a fresh Inspect. This run used
the original whole snapshot. The Rholang term is unchanged.

Following [Iterfly's review](../docs/status/iterfly.md), the synthetic
service now freezes its rows once per read and hands them over one row
per page. Each lesson's `ledger_reads` logs offsets, counts and the
service's full row count for both reads. The replacement requires
contiguous pages covering the declared total before comparing ordered
contents with Past. A missing first page, an incomplete last page,
and a page renumbered to match an equally truncated history all stop
the comparison. These tests rely on an independent, accurate total.
If both sources omit a row and the service also understates its total,
equality cannot establish completeness. A live service would need
evidence that all pages belong to the same stable snapshot.

These processes share an installation on one host. The
coordinator still knows the instance, owns the test signers and can
read the service. Replay is a diagnostic after the experiment.
The [four-role experiment](EVIDENCE.md) separately tests admission
against the comparison and a second service read after authorization.

## Losing the worker between Act and Note

The [original prompt read](../docs/handoffs/claude_review_of_instance_profile_response.md)
returns NoQuestion both at rest and during a tool wait. In a separate
installation the agent can send `["ReadPending"]`. One peek at the
live cell fixes the prompt, history, obligation and writers together.
The immutable profile comes from its own channel. Give the
[worker](instance_worker.py) the verified Pending receipt and the
read, run and installation IDs. It returns one of three observations.

| Observation | What the process can recover |
|---|---|
| NoCall | No current model or tool wait. The turn can still be in Think. |
| Waiting | Step ID, question number and original model context. |
| WaitingTool | Step ID, Act ID, latest rejected ledger Result ID or `[]`, number, tool and original context. |

An Act records the tool offer. It cannot establish dispatch or an
outcome. A local Replace goes straight to Note. Augment still waits
for the helper. The [ledger check](pending.rho) accepts a matching
Result only with a Row, a string ID and one of the eight
[tested combinations](ledger_cases.json). InvalidRow keeps the wait
open and replaces only the refusal ID. A corrected matching Result
can enter Past once. This gives no permission to repeat an action.
The comparison still needs independent service rows. A well-formed
row can report a delivered promise as active.

Run the synthetic checks and render the separate installation offline.

```sh
python3 -B -m unittest -v rholang.test_pending
python3 -B -m rholang.instance --pending > "$(mktemp -d)/pending.rho"
```

This is a one-tool fixture. A read after Note cannot recover the
cleared writers or prove which earlier replies were refused.

## Which activation installed each rule?

Two identical Activate commands can leave exactly the same Inspect
with different winning deploys. Once the trial book closes, even the
trial writers disappear. In the separate [Adoptions experiment](adoptions.rho),
the live cell stores one short record beside each active rule. It
holds at most two records in this installation. The agent can read
both lists in one peek, including during a turn.

The [renderer](adoptions.py) extends [Samples](TRIALS.md#three-live-samples-in-one-deploy).
Only an accepted adoption adds a record. It takes the proposal,
report and approval IDs from the comparison in the cell, the epoch
and trial evidence from the book being removed, and the winning
activation ID from the authenticated call. The ordinary prompt,
trial snapshots and admission checks never read the new field.

Send `["Adoptions"]` as the fixture agent. Give `adoptions.recover`
one verified receipt, its read ID and the run ID. It checks the
ordered clauses against the installed examples and pairs each
active rule with its record by proposal ID.

```
[proposal, epoch, trials, report, approval, activation]
```

For individual trials, `trials` is `["Trials", keep, augment, replace]`
with the three successful slot writers. A later debit can belong to
a different attempt. For a grouped Attention trial it is
`["Samples", grant, writer]`. The Samples debit binds that grant to
the one writer of all three slots. Neither format retains the fixed
script histories or their original writers.

An Adopted receipt in this installation carries `["Recorded", record]`.
The same private reply supplies both the record appended to the cell
and the receipt. The adapter checks every ID against the completed
book and the comparison, approval and activation deploys **before
the next command**. The later read still checks what survived.

If `restore` cannot match the comparison or book pattern, or the
slot writers disagree with a Samples debit, the rule is already
adopted. The receipt says `["MissingRecord", activation]` and the
cell keeps an empty list in that rule's position. The adapter stops.
An independent read with a gap fails recovery. The gap cannot be
filled by the next rule or treated as permission to activate again.
These fault tests inject private state after authorization. No public
command is known to produce such a gap.

Retiring Attention removes its record and preserves Open. Relearning
the same clauses gets new IDs. The read names the active writers at
one observation. It cannot count earlier grants, identify a queue,
settle a missing verdict or authorize another attempt. A plausible
substitution of unrelated IDs can pass the isolated reader. Replay
checks each ID against the earlier receipts and the submission journal.

```sh
python3 -B -m rholang.adoptions > "$(mktemp -d)/adoptions.rho"
python3 -B -m unittest -v rholang.test_adoptions
```

The offline adapter checks 140 synthetic deploys on one installation.
Deploys 2–132 match Samples except for the Recorded details at 46
and 122. Reads 133 and 137 identify both adoptions. After retirement
at 138, the old activation fails and read 140 names only Open.
Replay accepts the original empty Adopted details only with the
[earlier installation](replay/adoptions_6b6eae9.rho) at `6b6eae9`.
No external effects are dispatched.

## Losing the worker after Report or Decide

In the separate [Review experiment](review.rho) the runner sends
`["Review"]`. One receive peeks at the live cell and the trial book
together. Neither value is consumed. The controller can process a
later change before the runner sees the receipt. In [Claude's probe](../docs/handoffs/claude_review_of_mm2_review_recovery.md)
the earlier take and restore conflicted with a turn in four of four
pairs. The joint peek had no conflicts in four pairs. That probe
used a counter and a book. Contention in Review remains unmeasured.
Replay recognizes the earlier installation by its exact signed term.

Why peek at both together? A completed book stays the same through Report and
Decide. Inspect shows the report and decision but omits the epoch.
In the [reset control](test_review.py), Inspect before Stale and
Trials after new funding and samples agreed on the proposal, facts
and rules. The old comparison body passed against the new snapshot.
Stale had already cleared the approval seen by Inspect. Two
independent peeks could make the same mistake. In the offline control
the replacement accepted the old proof paired with the new book.
The controller still refused activation against the old decision.

The receipt has a Quiet effect and details `[read ID, book, proof]`.
The book is the ordinary Trials record with its snapshot, slots,
epoch, allowance and debits. The proof is empty before Report,
then `[report ID, comparison body, approval]`. The approval changes
from `[]` to `[decision ID, mode]`. A mismatched snapshot, a missing
book during review or a missing slot under a comparison gives
Inconsistent. The adapter stops.

Give the [replacement](review_worker.py) one verified receipt and
the run and read IDs. It checks the installed examples, book and
writer identities. For a comparison it also checks the build,
scripts, ordered program, rows, sample and counts.

| Result | What a replacement knows |
|---|---|
| Idle | No current review. This alone cannot distinguish cancellation from adoption. |
| Unreported | The ticket and epoch are open. Even Ready requires the usual comparison and service checks. Check means the debit and slots need reconciliation. |
| AwaitOwner | The report is stored. The owner can identify the exact ordered program and report for a decision. |
| CheckLedger | The report has an approval. Read the independent ledger again before preparing Activate for that decision. |

The [offline adapter](review.py) uses disposable processes for
both lessons. The host retains the earlier receipts to check the
entire observation. A worker alone cannot detect every plausible
substitution of IDs, reconstruct the host's full comparison logs
or know whether an earlier submission is pending. The read grants
no authority to repeat anything. Current service rows can change
again before settlement. The receipt includes Past and the slots,
so its size still grows with the history.

```sh
python3 -B -m rholang.review > "$(mktemp -d)/review.rho"
python3 -B -m unittest -v rholang.test_review
```

## Remaining recovery work

Review assumes a coordinator that knows the installation and can
verify a fresh observation. Rediscovering the instance, reconciling
an outstanding submission after loss of the journal and continuing
an interrupted tool turn across signing hosts remain open. These
tests do not cover loss of the ledger, a validator or the entire host.
