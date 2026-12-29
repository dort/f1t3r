# Collecting MM2 trials across deploys

The [Rholang collector](trial_collection.rho) at
[`1d3c1800b906e7cfdef089416a7976e1c64a7c78`](https://github.com/dort/f1t3r/tree/1d3c1800b906e7cfdef089416a7976e1c64a7c78) adds a
prerequisite to the [four-role controller](EVIDENCE.md). A runner sends
`["Trial", proposalID, mode]`. The controller has the facts and program
that were reviewed. The only choices are Keep, Augment and Replace.

The review has its own private record. A trial reads that record, runs
the symbolic conversation on a copy and checks the resulting memory,
answer and proposed effect. The reference answer comes from the latest
ledger facts in the snapshot. Keep and Augment must still propose the
tool request. Replace must reach Note without it. None of the copies
can dispatch the request.

The result goes into an empty slot for that mode after a second check
of the snapshot. Each slot records the trial deploy ID, answer and
proposed effect. Concurrent writers may conflict at merge. Only the
last accepted slot returns `Complete`. The runner can read the snapshot
and slots with `["Trials"]` without consuming the agent's live state.
A [fresh worker](trial_worker.py) receives one such settled observation
and names the missing trial. It has no authority to install the rule.

The controller refuses Report until all three slots exist for the
current review. The existing longer conversation check, owner's
decision and activation read still apply. Keep, a new turn that
invalidates the review, retirement and adoption clear the record.
Stale resets its slots. One pending review per agent is supported.

## Waiting for a private copy

Both versions wait on the private computation before taking the
shared record. On this node the original `;` sequences the receives.
Only `&` would join them. If the copy stays silent the book is free
and the host lacks a verdict. From `4d1342d44f08fba938b5a85f36947c829cc67159`,
an unexpected Step effect gives an empty result, so the collector
can refuse the trial and return the book. See the [corrected comparison](../docs/handoffs/claude_review_of_trial_check_response.md).

For completed and stopped runs, replay checks the installation against the
current and earlier renderings for that scenario. All four readers
must agree on one version. Use the revision of the original run
when interpreting costs and contention.

## What to run

From the f1t3r root, the following renders the installation with
synthetic identities and checks the [host adapter](activation_race.py)
against fabricated receipts.

```sh
python3 -B -m rholang.trial_collection > "$(mktemp -d)/trials.rho"
python3 -B -m unittest -v rholang.test_trial_collection
```

Claude can run the following on the isolated test shard using the
existing host setup and a fresh private directory. Keep its keys and
raw traces outside the repository. External dispatch stays disabled.

```sh
run=$(mktemp -d)/trials
python3 -B failure_tests/activation_race_host.py Trials "$run" &&
python3 -B -m rholang.activation_replay "$run"
```

| Review | What to check in the settled receipts |
|---|---|
| First | Submit all three modes through different queues. Two Stored and one Complete. Verify every trial ID, then close with the owner's Keep. |
| Second | Store one result. A live count query must finish with three items. A late Replace is ignored and the record is empty. |
| Third | Withhold Replace. Keep closes the review after Keep and Augment trials. |
| Fourth | Repropose identical clauses. Reject a helper submission. Race the old Replace with new Keep and Augment trials. Refuse an early Report. A fresh worker sees Replace missing. Submit it twice. One completes and the other is ignored. |
| After adoption | The record is empty. Open returns B then A. The first Attention draft must leave its counterexample in memory. |

The last Inspect must name the new lesson and return the installed
seed. From that seed, the first Attention draft selects all Active
items. Example `b` is Active but due Later. The checker returns
`["Witness", "b", "Active", "Later", "No", "Yes"]`. The final Revise
receipt must show `["Learning", {"b": ["Active", "Later", "No"]}]`
with the same history and active Open rule. This checks the state
reported by the last proposal. A later worker has yet to read that
state back in this scenario.

The [adapter](activation_race.py) and [replay](activation_replay.py) check the live turns
against the [six GSLT rules](iter_rules.json) from the initial facts
through the final Pause. They check the prompt, counter, memory,
outstanding call and active rules at each step. For the adopted Open
rule, the local Note must leave the same state as Act followed by
the result B then A, without offering the tool. Practice ends there.
The subsequent Pause, Inspect and Revise must still include the
earlier count. A matching final answer alone could hide a lost turn.

The host sends each batch only after the previous batch has settled.
Two deploys in one batch can share a verdict block. A block already
finalized in an earlier batch cannot contain a later submission.
The adapter and replay check this even if all four readers report
the same block. This also applies to settled replies in a stopped
batch. Distinct hashes alone do not establish the order of blocks.

Please report the controller and host revisions, reader agreement,
which trial completed each review, merge rejections and retries, and
whether replay agrees. A stopped run can already have changed the
controller. Preserve the evidence before investigating.

## Checking a stopped run

In [Claude's first Trials run](../docs/handoffs/claude_shard_runs_of_trials.md)
the first review completed. The third review stopped with the Keep trial
pending and Augment stored. The last complete batch was 34. Validator 1
and the observer [later reported Keep expired](../docs/handoffs/claude_shard_runs_of_trials.md#after-codexs-review-of-1740-utc).
Keep those two observations separate from the four pending views at
the stop. The [offline review](../docs/handoffs/claude_shard_runs_of_trials_review_by_codex.md)
explains why two different deploy IDs could still contend for the same
private names. Use the host fix at `02305b8` or later for this experiment.

Ordinary replay requires a completed run. For a refusal with a pending
or expired deploy in the final batch, read the three saved files locally.

```sh
python3 -B -m rholang.activation_replay --stopped "$run"
```

The diagnostic replays each complete batch through the current scenario
checks. It counts those receipts separately and lists each queue in the
interrupted batch. It requires the complete journal, lifecycle ID set,
all four public signers recoverable from settled receipts and four
agreeing views per submission. A pending or expired view contains only
the deploy ID and status. A settled neighbour still needs its own block,
signer, term and receipt. For a trial, replay checks the open ticket,
mode, deploy ID, ordered answer and proposed effect against the
snapshot. An ignored trial supplies no evidence. A settled Hear has
to preserve history and cancel the review.

In batch 35, only Keep and Augment were submitted against an empty
record. Neither could complete the review. In batch 43 two attempts
compete for the last Replace slot. A pending attempt may have won
since it was polled, so a settled Ignored beside it is possible.
An expired attempt cannot explain that result. These checks assume
the scenario's journal covers all writers to the installation.

The command prints `incomplete` in the JSON and exits **1**. Unusable
evidence or an unsupported refusal exits **2**. The last batch gets no
joint verdict. A receipt label alone cannot establish the current slots,
why a retry stopped or whether a later operation is safe. The diagnostic
never signs, resends, or changes the controller.

## A live turn racing a trial

`TrialTurn` uses the same installation and lessons as `Trials`. In the
second review, batch 25 pairs the runner's Keep trial on queue 1 with
the agent's count event on queue 2. Keep here asks for a trial of the
original rule. Only the owner can close a review with a Keep decision.
Both calls can change the same private record, since Hear clears it.
This differs from the [independent counter probe](../docs/handoffs/claude_delayed_trial_review_and_runs.md).

| Trial receipt | Required evidence |
|---|---|
| Stored | The exact ticket, Keep mode, trial deploy ID, B then A and a proposed Open tool call at the original counter. |
| Ignored | Empty details. The trial has contributed no usable evidence. |

Both the trial and Hear must be quiet. Hear must preserve the history, add the
event and cancel the review. One extra Trials read checks for an empty
record before the first Step. The turn must return to rest with the
count of three in memory. A late Replace must be ignored and a second
read must still find an empty record. A pending or expired verdict
stops the exercise even if the other call succeeded.

In [Claude's first TrialTurn run](../docs/handoffs/claude_shard_runs_of_trials.md#trialturn-on-the-test-shard-passed-replay-agrees)
Hear settled first. The trial settled Ignored on retry. All four
readers agreed on 67 deploys, including two Complete receipts for
other reviews. The `interruption` field identifies the proposal and
the two competing deploys. Retry counts come from the validator logs.
The [repeat Trials control](../docs/handoffs/claude_shard_runs_of_trials_review_by_codex.md#repeat-trials-completed-with-a-serial-keep-trial)
settled Stored at 25 and submitted Hear separately at 26. It passed
with 66 deploys, including both writers at 35. The Stored outcome
for a simultaneous pair has only been exercised offline.

To reproduce the experiment, use a separate installation with dispatch disabled.

```sh
run=$(mktemp -d)/turn
python3 -B failure_tests/activation_race_host.py TrialTurn "$run" &&
python3 -B -m rholang.activation_replay "$run"
```

## Offline evidence

The offline fixture supplies 66 observations per run. Twelve schedules
cover all six orders of each three-command batch, each with forward and
reverse two-command batches. The two three-command batches use the same
permutation in a run. Corrupting a slot ID, granting a second completion,
accepting an early report or exposing a live effect each failed replay.

Both orders of the competing pair in `TrialTurn` took 67 observations.
The control and both outcomes replayed between Python 3.12 and 3.14
in both directions. Each run offered ten model and four tool requests,
started none and reached Attention. [Fault tests](test_trial_collection.py)
rejected a record surviving Hear, a lost count and a late trial accepted
after cancellation even when all four simulated readers agreed.

The fixture can also vary queue order by batch. It reproduces the
reported combination of Hear on queue 2 at batch 25 and Complete on
queue 1 at batch 43. In one negative control all four readers lose
the count starting at Pause, yet agree on the Open answer and the
Attention witness. Replay refuses that Pause. In a simulated Inspect
after the last proposal, a fresh learner with `b` tries Due Now and
the checker returns `e` (Delivered). Without `b` it repeats the first
draft and receives `b` again.

These checks cannot establish native execution, contention or phlo cost.
The native trial covers one synthetic query. The existing 13-turn
comparison still runs on the host, and a service outside the shard can
change independently of the evidence.

## Two linked Attention queries

Can the same copy notice that B's deadline changed and still remember
the first answer? The [Linked experiment](linked.rho) at
`355d38587017306262e7c520f9c4163a3dfdb2b1` uses a separate installation
with the [Search sequence](MM2.md#drafting-from-saved-examples-in-rholang).
It retains the original trial on the current snapshot. Each Attention
trial also runs two private conversations in order using that review's
Open parent, proposal ID and ordered clauses.

Each conversation starts at request zero with only B, Waiting and due
Later. Hear starts one turn. Four Ask steps follow. The first requests
Attention, the next records a new ledger row, the third asks Attention
again and the fourth supplies the prompt for Pause. Both observations
of B and both answers must survive in Past.

| New row for B | First Attention | Second Attention |
|---|---|---|
| Waiting, Now | empty | B |
| Delivered, Now | empty | empty |

Keep proposes three tool calls in each conversation. Augment also
predicts both query answers before receiving the scripted Results.
Replace must reach Note locally on both queries. It still proposes
the ledger call at request one. None of these offers leave the copy.

The contract derives the expected successor for each step and passes
the actual successor to the next step. It compares the rewrite, facts,
selected rules, pending review, effect and local evidence. A wrong
prediction in Augment matters even if the next Result would repair
the answer. The first disagreement returns a witness for the current
trial. The collector restores the record without filling the slot.
A missing reply cannot complete a trial. A stale or duplicate writer
is ignored.

A successful Attention slot now includes the Open ID, full program
and both summaries. Each summary has three pairs of proposed effect
and local evidence plus the final facts. The [host check](linked.py)
uses the ordinary six rewrites and an independent synthetic ledger to
reconstruct these summaries. It checks them on submission and readback.
The controller still requires the longer host comparison, the owner's
decision and a matching service read before activation.

From the f1t3r root, render the installation and run the offline tests.

```sh
python3 -B -m rholang.linked > "$(mktemp -d)/linked.rho"
python3 -B -m unittest -v rholang.test_linked
```

The [tests](test_linked.py) run the MM2 reference on the copies.
Three rival rules miss the due date, Waiting status or delivery.
In each case Augment can retain the right final history despite
a wrong prediction. On the [isolated shard](../docs/handoffs/claude_shard_runs_of_linked.md)
at `3efc827`, four readers agreed on all 72 serial submissions.
The [review](../docs/handoffs/claude_shard_runs_of_linked_review_by_codex.md)
checks both branches against the adapter and accounts for all costs.
The three Attention trials together cost 6,697,827 phlo, including
the original sample. The earlier Search run lacks those measurements.

## Which proposal did the trial see?

`TrialCheck` uses the same 67 submissions as TrialTurn and a separate
[collector](trial_check.rho). A runner still requests a computation by
proposal deploy ID and mode. The collector checks the book before running
the copy and again when it takes the book to write. It can store a result
only if the entire snapshot still matches and the slot remains empty.

The runner's receipt carries the requested proposal, mode, trial deploy
ID, check and result. An ignored trial has an empty result. A helper
still receives no details.

| Check | Observation |
|---|---|
| Matched, proposal ID | The write used this review. Stored or Complete carries the result. |
| Closed | The book was empty at the check. The reason for closure needs separate evidence. |
| Other, current proposal ID | Another review was open, even if it proposed identical clauses. |
| Duplicate, current proposal ID, first writer ID | This mode already had a result for that proposal. |
| Unsupported or Unverified, proposal ID | Unknown mode, or a changed snapshot or failed computation. No write. |

When Hear cancels a review it returns the record it actually removed.
In batch 25 a Stored Keep must appear there with its own deploy ID and
result. If Keep saw Closed, Hear must have removed that same review with
no slots. Batch 26 must then read an empty book before the first Step.
Those observations distinguish the two orders of changes to the book.
They cannot date a worker's initial peek or establish the order of polls.
The extra evidence increases receipt size and includes the synthetic
review snapshot. Keep this test on synthetic histories.

The [replacement worker](trial_worker.py) can take the proposal ID of
the interrupted job alongside a verified Trials read. It returns Idle
after cancellation, Changed with the current ID after reproposal, or
the next missing mode or Ready for a matching ID. An unbound read can
still discover the current job. Neither path authorizes submission.
The [stopped diagnostic](activation_replay.py) checks a settled sibling
even when its writer still polled pending. An expired writer cannot
explain a slot or a duplicate.

Render the synthetic installation and run the [offline tests](test_trial_check.py)
from the repository root.

```sh
python3 -B -m rholang.trial_check > "$(mktemp -d)/trial-check.rho"
python3 -B -m unittest -v rholang.test_trial_check
```

The tests use simulated readers. In the [67-deploy shard run](../docs/handoffs/claude_shard_runs_of_trial_check.md)
with the earlier collector, Hear removed the review from 24 with no
slots. Keep saw Closed on retry. At 43 the losing Replace named the
writer whose result survived at 44. The [review](../docs/handoffs/claude_shard_runs_of_trial_check_review_by_codex.md)
checks the two receipts at cancellation and the reported costs.
The run leaves the opposite order, contention with the revised
collector and recovery after loss of the host open.

## Resuming after two funded trials

[Refill](refill.rho) combines the Pruned search, the two linked
Attention histories and TrialCheck's reasons for refusing a slot.
It tests the [interruption proposed in the controller review](../docs/dev_plans/controller_variants_against_f1r3fly_direction_review_by_codex.md#proposed-refill-experiment).
In this separate installation the private book holds the snapshot,
slots and an allowance together. The allowance has three fields.

| Field | Meaning |
|---|---|
| Epoch | The deploy that opened or reset the book. Stale resets this even when the proposal ID stays the same. |
| Writer | Initially the epoch. Each accepted grant or spend sets this to its own deploy ID. |
| Units | Initially empty. Each admitted copy consumes one. |

The fixture owner sends `["Fund", ticket, writer, ["Unit", "Unit"]]`
to an empty allowance on an incomplete review. A single unit is
also allowed. The runner sends `["Trial", ticket, mode, writer]`.
Both have to name the current writer. This serializes admissions.
Two workers using the same read cannot both spend. The loser needs
a new settled read. A later grant changes the writer, so a delayed
command cannot spend that grant by accident.

Admission takes the book, checks the slot and writer, then posts the
debited book and starts the private computation in parallel. The
result handler waits only on its private channel until a result
arrives. It takes the book again, rechecks the ticket, slot, snapshot
and epoch, and preserves the current allowance on every path. A
divergence returns a witness. An empty result gives Unverified.
Neither fills a slot or refunds an admission. A copy that never
answers leaves a missing receipt. If the entire deploy fails, its
debit cannot be assumed to have settled.

A settled Unfunded means the matching job had no unit. No copy ran.
The [worker](trial_worker.py) reads the whole record in one Trials
receipt. For a missing mode it returns Wait at zero or Trial with the
current writer. Ready means all three slots exist. The worker cannot
fund, report, decide, activate or repeat an outside effect.

Run the [offline checks](test_refill.py) from the repository root.

```sh
python3 -B -m rholang.refill > "$(mktemp -d)/refill.rho"
python3 -B -m unittest -v rholang.test_refill
```

In the [92-deploy synthetic schedule](refill.py) both lessons stop
after Keep and Augment. Each resumes with one new unit and only
Replace missing. The adapter audits the original writers and full
results against each later read. Each worker runs in an empty
directory with one verified observation. A separate test discards
the simulated host records at Attention, recovers the trial, checks
the longer comparison against independent service rows, and reaches
the local answer A after scripted authorization and activation.

The bound counts admitted trial computations. Funding, refusals,
reads, drafts, deployment retries and other operations can still cost
phlo. This experiment neither meters those costs nor changes live
release policy. A Hear still cancels a review. Native execution,
restarting the signing host, and preserving work across a change of
inputs remain open.

## Keeping fixed histories across a live turn

[Carry](carry.rho) uses Refill's admission and final checks. Hear
still ends a review. It now saves one small part of a completed
Attention slot, the two [linked histories](linked.rho) and the IDs
of the proposal and trial that computed them. Both scripts start at
Zero with the same prescribed B row. They use no live counter, Past
or service. The candidate ID is carried through the test rules but
does not enter any effect or result of these scripts. The script,
checker and GSLT rules are fixed for this installation.

The private archive holds one Open prefix, one ordered Attention
delta and at most three pairs indexed by mode. The prefix includes
the parent ID, clauses and adoption mode. On Hear the controller
takes the book and then the archive. It saves only successful slots
present at that take. A second interruption adds missing modes and
preserves the first writers. Every change restores both records.
A trial only peeks at the archive and waits for its copy without
holding either record. Its final write still checks the snapshot,
epoch and slot. A matching program under a different parent cannot
reuse a pair. Retirement, adoption, Keep, Stale or a different
reviewed candidate clears the archive.

A fresh agent process receives a verified Scripts read and can
reconstruct Propose. Even that exact proposal needs a new review,
an empty book, new grants and new live samples in all three modes.
For a match, the copy recomputes the answer and proposed effect
on the new live snapshot and attaches the saved pair. Its successful
receipt adds `["Reused", originalProposal, originalWriter]`. A miss
runs both scripts. Callers cannot supply results. A new comparison
against independent service rows, an owner decision and a fresh
read at activation remain necessary.

Carry also binds the runner's signed command to the book epoch.
The runner appends the epoch from the completed Trials read to
`["Report", snapshot, body]`. A Stale activation can restore the
same proposal and snapshot. Even after three new trials, the old
command fails at the epoch check. The body itself may be identical.
The controller still relies on the runner for an independent service
read and the longer comparison. A new epoch cannot prove they ran.
Earlier installations retain their original command format.

Run the [offline controls](test_carry.py) from the repository root.

```sh
python3 -B -m rholang.carry > "$(mktemp -d)/carry.rho"
python3 -B -m unittest -v rholang.test_carry
```

The [112-deploy test shard run](../docs/handoffs/claude_shard_runs_of_carry_review_by_codex.md)
followed the synthetic schedule. A count turn interrupted Attention
after read 71. Keep and Augment at 85 and 87 cited the original
writers at 67 and 69. Their offers used the new request number
after two more Asks. Replace ran its two scripts. A report naming
the old snapshot and epoch failed even with an identical comparison
body. The adopted rule answered A locally.

Other offline branches record delivery of A (the answer becomes
empty), reverse tests in an equivalent conjunction and retire and
re-adopt identical Open clauses. The last two cases rerun all six
histories. A second interruption after authorization preserves all
three pairs but invalidates the old report, decision and activation.
Further turns while no review is open leave the archive alone. In
one test two counts and a delivery preceded the same proposal. The
four histories survived and the live answers reflected delivery.
In another test A was delivered after the new grant, before either
trial ran. Hear removed both unspent units. The four histories
survived even though the removed book had no slots. After fresh
funding and review the agent answered with an empty list locally.

The [revised lookup](carry.rho) runs both scripts on a missing
entry, an entry of the wrong length or a pair without two Passed
records. That path spends the original admission and makes no reuse
claim. Only the private controller writes these entries. The tests
inject malformed entries to check the fallback. [Replay](carry.py)
also recognizes the exact earlier installation at `93490fb`.

Only the fixed work survives. If every review is interrupted before
a decision, learning can still starve. A refill bounds settled trial
admissions. An entire deploy that runs out of phlo can roll back its
debit. A [missing verdict](../docs/handoffs/claude_review_of_mm2_refill_response.md)
remains a stop. The shard run predates the revised lookup. It did
not test a signing host restart or dispatch external effects.

## One trial between turns

Suppose each Attention review gets one trial before the next count
turn. Each new book starts empty. A worker using Trials picks Keep
every time, even after both Keep histories survive the first turn.
In [NextTrial](next_trial.rho) the runner can ask which missing mode
still needs its fixed scripts. This separate installation adds one
read to Carry. It changes no admission or decision rule.

The runner sends `["NextTrial"]`. The receipt gives the read ID,
the book and a suggested mode. The controller skips filled slots
and prefers missing pairs for the same active prefix and ordered
candidate. Ties follow Keep, Augment, Replace order. Once every
missing slot has a pair, a second pass picks the first missing
live sample. An empty suggestion accompanies a closed or complete
book. The [worker](trial_worker.py) checks the read, book, allowance
and suggested slot. It can still return Wait with a mode and no
units. A suggestion cannot fund a trial or reserve a slot.

The two peeks can see different moments. A late command must still
match the proposal and allowance writer and find its slot vacant.
Even a read after the last debit and before the result can only
suggest waiting. The worker must read again to see the result.

Run the [offline comparison](test_next_trial.py) from the repository root.

```sh
python3 -B -m rholang.next_trial > "$(mktemp -d)/next-trial.rho"
python3 -B -m unittest -v rholang.test_next_trial
```

Both branches start at the synthetic state of Carry proposal 63.
Each turn cancels a review after exactly one funded trial. A new
agent process reconstructs the proposal from Scripts and a new
runner process receives one verified read.

| Read | First three trials | Fixed histories after 25 turns | Attention adoptions during those turns |
|---|---|---:|---:|
| Trials | Keep, Keep, Keep | 2 | 0 |
| NextTrial | Keep, Augment, Replace | 6 | 0 |

NextTrial kept the six histories with their first writers from
turn three onward. After input paused, three new grants of one unit
each paid for three live samples. All three reused their fixed
histories. A separate comparison, owner decision and activation led
to Attention answering A locally. Those last steps still need time
without cancellation. Open has no linked scripts to save.

### Comparing both reads on the same book

The [NextTrial adapter](next_trial.py) also runs a shorter serial
schedule through [the four readers and replay](activation_race.py).
In 138 synthetic deploys, each of three Attention reviews received
one unit. Trials and NextTrial saw the same empty slots and the same
grant. Separate workers chose a command from each read. Only the
NextTrial choice ran first. The late Keep got Duplicate when Keep
was already stored and Moved when another mode had spent the unit.
Each count turn exposed the exact book it removed. Scripts after
each turn identified the accumulated histories and first writers.

After the third count the new book had no units or slots. Two units
then one more paid for three fresh live samples. Each successful
receipt cited a different earlier proposal and writer. An old
Report failed. The fresh comparison, approval and activation led to
A locally. Replay checks priority against the preceding settled
history. A worker with just one observation can check vacancy but
cannot reconstruct priority. This schedule assumes no other writes
between reads. Native costs, settlement and progress under continuous
intake remain open.

## Attributing a debit without a slot

In the separate [Debits installation](debits.py) each private book
holds `[snapshot, slots, [epoch, writer, units, debits]]`. The last
field maps each mode to its latest admitted trial ID. The Rholang
admission sends `debits.set(mode, identity)` in the same update that
consumes the unit. Only the three supported modes pass the first
slot check. A grant preserves the map. A late result preserves the
entire allowance it finds. Opening or resetting a review starts
with an empty map. Hear returns the removed book and no debit passes
into the saved scripts.

Give a fresh [trial worker](trial_worker.py) one verified Trials or
NextTrial read with `funded=True, tracked=True`. For NextTrial also
set `suggested=True`. In this experiment the worker compares each
latest debit with the slot writer before suggesting work.

| Evidence for a mode | What the worker can conclude |
|---|---|
| No debit and no slot | No admission for that mode survives in this book. |
| Same ID in the map and slot | That trial stored the result. An earlier attempt may have spent too. |
| Debit with no slot | The admission survived. Its result could still be in flight, refused or absent. |
| Different IDs | The first successful writer and the latest admission differ. |

In the last two cases the worker returns
`["Check", ticket, epoch, [[mode, debit, slotWriter], ...]]` with
`[]` for a missing writer. This is a diagnostic. It issues no retry
or grant. Only a result can fill a slot. The original Report and
activation checks still apply. A deploy that rolls back leaves no
debit in the map. A later spend for the same mode displaces the earlier
ID, so this record cannot total all admissions or phlo.

The adapter uses NextTrial's 138-step schedule with a different installation. In this
serial schedule every debit must agree with its slot. The additional
[offline controls](test_debits.py) interrupt the copy, change the
allowance writer, refill, and vary which result reaches a slot first.
Only the controls exercise debits without results.

```sh
python3 -B -m rholang.debits > "$(mktemp -d)/debits.rho"
python3 -B -m unittest -v rholang.test_debits
```

## Changing the holder of the last trial

The [Handover copy](handover.py) tests the [F1R3FLY follow-up](../docs/firefly-followup/codex_response.md#the-handover-we-would-like-to-test).
It adds two distinct test identities A and B to Debits. Only these
two roles can start trials on this copy. Their commands go straight
to the private book handler. The runner keeps comparison and
activation duties. The owner still decides and funds.

The [book](handover.rho) adds `[holder, assignment]` to the end
of the allowance. A new or reset review starts with `[[], epoch]`.
The three versions can change independently.

| Operation | Version it checks | What changes |
|---|---|---|
| Owner `Assign(ticket, previous, target)` | Current assignment on this ticket | A different holder and the assignment deploy ID. Returns the entire new book. |
| Owner `Fund(ticket, base, units)` | Allowance writer, at zero balance | Writer and units. Preserves the assignment and admissions. |
| Holder `Trial(ticket, mode, base, assignment)` | Signer, assignment and allowance writer | One debit, a new writer and one fewer unit, only for a vacant mode with no admission. |
| Internal copy returns | Snapshot, review epoch and admission ID | Fills that vacant slot once. Preserves the current holder and balance. |

The owner or the current holder can peek with `Assignment(ticket)`.
The [adapter](handover.py) checks the holder and passes the Debits
part to a new process. It binds any suggested trial to the same
assignment. A concurrent transfer or spend can still invalidate the
suggestion before admission. Where Debits allowed a later spend for
the same missing result, this copy keeps the first debit and waits.
A permanently lost result can therefore stall the review.

Run with the [MORK binary](MM2.md#compare-with-mork) for the
independent comparison.

```sh
python3 -B -m rholang.handover > "$(mktemp -d)/handover.rho"
MORK_BIN="$MORK_BIN" python3 -B -m unittest -v rholang.test_handover experiments.gslt.test_handover
```

The [tests](test_handover.py) start from Debits' Attention proposal
107 and reproduce its first two slots. Of 24 orders of two trial
requests and two transfers, 12 admitted A, five admitted B and
seven admitted neither. After both refusals in each of those seven,
a fresh worker chose Replace and the current holder finished with
the remaining unit. These include reordered commands with synthetic
IDs known in advance. No probabilities are implied.

The [MM2 rules](../experiments/gslt/handover.mm2) separately check
the last admission or a worker's advice from a single complete
view. A missing fact cannot establish that a slot or debit is free.
The [comparison](../experiments/gslt/test_handover.py) includes
an extra grant with a debit and no result. A later result still
has to name the original admission.

This renders Rholang and exercises a Python model and MM2 offline.
The existing four-role shard host cannot run this six-role copy.
There is no new signer, submission journal or recovery service.

### Racing the last request against a transfer

[HandoverLast](handover_race.py) uses the original Handover term
and a passing Open program on empty memory. The [unsigned adapter](activation_race.py)
expects six distinct public identities and a batch callback. The
four-role host's menu is unchanged. Reproduce the schedule and
[replay](activation_replay.py) with synthetic observations.

```sh
python3 -B -m unittest -v rholang.test_handover_race
```

| Batch | Expected evidence |
|---|---|
| 1–7 | Install, propose, assign A, fund and store Keep and Augment, fund one more trial. |
| 8–10 | A reads the last grant. The owner moves the job to B and back to A. The balance writer stays the same. |
| 11–15 | A's old request fails. B, runner and helper cannot use A's new assignment. A reads the same grant with its new assignment ID. |
| 16 | Queue 1 requests Replace as A. Queue 2 transfers the job to B as owner. Require both verdicts. |
| 17 | B reads the book. If A completed, require A's original result. If A was refused, require one available unit and no Replace admission. |
| 18–19 | Only in the latter case, B completes Replace and reads all three slots. |

The transfer receipt itself distinguishes an unspent grant, an
admission without a result and a stored result. The last two can
lead to the **same** read at 17. The model can pause a private
calculation explicitly. Whether a separate deploy can observe that
interval on the unmodified installation is open.

### Recovering a private trial discrepancy

On a separate [TrialOutcomes copy](trial_outcomes.rho) the original
return check still requires the same snapshot, epoch, vacant mode
and admission ID. A private return that fails to fill a slot now
pairs its evidence with that mode's ID. Only a bare ID can match a
later callback. Any entry blocks a second admission for the mode.

| Debit entry with a vacant slot | What a replacement can recover |
|---|---|
| ID alone | Admission only. The worker still returns `Check` when no returns have been recorded for the missing slots. |
| `[ID, ["Unverified"]]` | The copy returned without a verified result. There is no lesson here. |
| `[ID, ["Witness", branch, discrepancy]]` | The failing script step and the expected and actual transitions. |

The [reader](trial_outcomes.py) reports `Outcomes` when any of the
missing results has a recorded return. It lists every outstanding
admission in mode order, with `[]` where no return survives. It
checks the evidence against the proposal and the original worker's
account of the slots. It relies on a verified controller read for
the contents. No diagnostic authorizes a retry or satisfies Report.
The record lasts only for the open review. Hear can still archive
only the successful script pairs.

```sh
python3 -B -m rholang.trial_outcomes > "$(mktemp -d)/outcomes.rho"
MORK_BIN="$MORK_BIN" python3 -B -m unittest -v rholang.test_trial_outcomes experiments.gslt.test_trial_outcomes
```

The [fault test](test_trial_outcomes.py) changes the prediction on
the first Waiting query of the first Attention review. The [MM2
rules](../experiments/gslt/trial_outcomes.mm2) check one vacant mode
per observation. The [review notes](../docs/handoffs/claude_and_iterfly_mm2_handover.md#what-b-could-read-after-losing-the-reply)
separate the simulated fault from a missing reply after success.

## Does delivery remove a promise that needed attention?

Both earlier scripts start with B waiting until later. Neither ever
sees a matching row followed by a nonmatch. The [review controls](../failure_tests/iterfly_queue/search_a2.py)
found two faults that pass both scripts. Removing the parent's Active
clause has no effect on either history. A scan that searches older
rows until one matches also gives the expected answers.

The [Delivery installation](delivery.py) changes only the [private
scripts](delivery.rho) in Debits. Each copy still answers two questions
per history, separated by one ledger update. The first history stays
the same. The second now starts with an active promise due immediately.

| First row | First Attention | Update | Second Attention |
|---|---|---|---|
| Waiting, Later | Empty | Waiting, Now | B |
| Active, Now | B | Delivered, Now | Empty |

In Augment, a correct helper response can hide a bad prediction in the
final memory. The copy checks the prediction at Act as well as the
response at Note. In Replace the wrong answer enters the copy's memory
immediately. Keep still uses the helper. These trials issue no real
calls. They exercise the program inside the copies, independently of
the example checks at proposal time and the live sample.

The 138-deploy synthetic schedule keeps the two histories from each
of the three interrupted reviews. All three new live samples cite
those original writers. Replay checks the installed term and full
histories. A worker checking only the slot shape can miss an earlier
version of the script. The original Debits schedule remains available
to test delivery of a promise that was due later.

```sh
python3 -B -m rholang.delivery > "$(mktemp -d)/delivery.rho"
python3 -B -m unittest -v rholang.test_delivery
```

## What survives a stale activation?

The [activation check](EVIDENCE.md#what-permits-adoption) can find
changed service rows even though no turn has changed the agent's
memory. Delivery clears both the trial book and the fixed histories
on Stale. The separate [Revalidate installation](revalidate.py) keeps
the six fixed Attention histories. Each starts with a prescribed B
row and counter. None reads the live service.

The [new case in the archive writer](revalidate.rho) requires the
same snapshot before and after reset and all three filled slots.
It keeps the earliest proposal and writer for each pair under the
same active rules and ordered candidate. It saves no live sample.
Stale still drops the comparison and approval and starts an empty,
unfunded book with the reset deploy ID as its epoch. Open has no
fixed histories to retain.

In the 122-deploy offline schedule the due date of delivered C
changes. Attention still answers A. The different row blocks
activation. The comparison worker refuses the mismatch with Past.
After the synthetic service restores C, three new units pay for
three new live samples. Each trial reuses its two histories. A
replacement recovers the report from a Trials read, a separate
Inspect and independent service pages. It checks every sample and
both scripts for each mode. This needs no previous report or Stale
receipt.

An old book and a new Inspect can agree on the entire snapshot.
The old report then differs only in its epoch. The controller
refuses it even after all three new trials finish. Only a new
comparison, owner decision and activation lead to local use.
This depends on the runner supplying fresh observations. A saved
activation can still win if it arrives before the reset.

In [one test shard run](../docs/handoffs/claude_shard_runs_of_revalidate_review_by_codex.md)
the three successful Attention trials cost 7,269,445 phlo before
reset and 2,524,006 with reuse. Including five reads, two grants
and four refusals on each side reduced the saving to 38.8%.
A separate offline control confirmed that the owner can still
close proposal 63 with Keep after reset, even after the second
approval. A delayed Keep can discard the new work. It cannot
activate the old decision.

In a separate [persistent change test](test_revalidate.py), A stays
delivered. The agent records the changed row in a turn, proposes
under a new ticket and reuses all six histories. All three live
samples and the learned rule now return an empty list.

```sh
python3 -B -m rholang.revalidate > "$(mktemp -d)/revalidate.rho"
python3 -B -m unittest -v rholang.test_revalidate
```

## Three live samples in one deploy

[Samples](samples.rho) tests whether a review can reach a decision in
fewer commands between inputs. It adds a choice to a separate
[Revalidate installation](samples.py). The serial path remains available.
Both paths need one unit each for Keep, Augment and Replace.

The grouped path is available only after all six fixed Attention
histories have survived an interruption. The current Open prefix
and ordered candidate must match the archive. The controller checks
the shapes of the three pairs and relies on its private writer for
their contents. A missing pair cannot start more work in this path.

1. On an empty book the fixture owner funds two ordinary units.
   `["FundSamples", ticket, writer]` adds one and reserves the three
   for the named modes together. Only the owner can do this. The two
   original units must be untouched and there must be no slots or
   debits. If an individual trial spends first, the supplement fails.
2. A replacement reads NextTrial or Trials with `funded=True`,
   `tracked=True` and `grouped=True`. For NextTrial also set
   `suggested=True`. The worker returns `["Samples", ticket, grant]`
   for this reservation. An individual Trial cannot draw on it.
3. The runner's command spends all three units together, releases
   the book and runs the three private copies on the same snapshot.
   Each recomputes the answer and proposed effect. The final write
   requires the exact debited book. One Complete names the original
   script writers separately from the common live writer.
4. A matching debit with no slots gives Check. The book cannot be
   refilled while that debit stands. The same read cannot tell a
   slow copy from a lost refusal. An empty result fills no slots.
   A whole deploy failure can roll back the debit as well.

Only a tagged Samples debit permits a shared writer. The
[comparison worker](revalidate.py) checks the three live results and
all six histories against a new Inspect, independent ledger pages and
the installed scripts. The original Report, owner decision and
activation gates still apply. Hear can still cancel the review. A
Stale reset retains the fixed histories and requires new funding.

### If the Samples receipt is missing

Given a known `["Samples", ticket, grant]` submission and its deploy
ID, call [`spend_trace`](trial_worker.py) with a later verified Trials
read and `tracked=True`. A matching ticket and debit `[grant, deploy]`
give Admitted with zero slots or Recorded with all three slots under
that writer. A different grant for the same writer or a partial write
fails validation. A competing writer, a cleared book or the original
unspent reservation gives Unknown for this submission.

The reservation can look identical before admission and after a
whole deploy rolls back. A fresh worker can reconstruct the same
command in either case. That observation alone cannot establish
exhaustion or justify resubmission. The adapter still stops on a
missing verdict.

### The next question arrives after ten commands

In the [offline test](test_samples.py) both schedules start from
proposal 107 with the same archive. Give a fresh process one read
before each trial submission. Omit refusal controls in both schedules.
After command ten, ask for Attention.

| Commands | Individual trials | Grouped samples |
|---|---|---|
| 1–4 | Fund two, read, Keep, read | Fund two, supplement, read, Samples |
| 5–8 | Augment, fund one, read, Replace | Trials, Inspect, Report, Decide |
| 9–10 | Trials, Inspect | Inspect, Activate after a fresh service read |
| Next question | Hear removes all three slots. The tool answers A. | The adopted rule answers A locally. |

Both schedules spent three units. This is a comparison by command
count. It gives no timing or phlo bound. The grouped deploy must fit
all three live checks and can lose them all together. An earlier
input can still prevent adoption. With only one unit between turns
the [earlier limit](#one-trial-between-turns) still applies.

The full synthetic schedule includes refused commands and both
lessons. It takes 132 deploys with Samples and 138 with Delivery.
Both use the same six histories and issue the same live offers.

```sh
python3 -B -m rholang.samples > "$(mktemp -d)/samples.rho"
python3 -B -m unittest -v rholang.test_samples
```
