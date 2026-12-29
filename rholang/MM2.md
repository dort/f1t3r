# How iter learns a second rule in MM2

Which promises still need attention? The first draft that checked
the due date alone included a delivered promise. The checker sent
back that one mistake. After another attempt the learner found a
short answer using a rule it had already installed.

```lisp
(exec 0 (, (Status $p Active)) (, (Open $p Yes)))
(exec 1 (, (Status $p Waiting)) (, (Open $p Yes)))
(exec 2 (, (Due $p Now) (Open $p Yes)) (, (Attention $p Yes)))
```

Run [the complete MM2 file](../experiments/gslt/promises.mm2) in MORK
or generate those three lines from scratch with the [probe](learn_probe.py).
The case comes from [Iterfly’s promises ledger](../docs/status/iterfly_components.md).
The statuses, due dates, IDs and service are synthetic. This experiment
doesn't access the running agent.

The [bounded Rholang search](#drafting-from-saved-examples-in-rholang)
below tests how the agent could recover each draft from the shard.
The original host learner remains the independent check.

## Try it locally

From the f1t3r repository root, choose a fresh output directory. The
first command renders the [Rholang candidate](learn.rho) with the
[six GSLT rewrites](GSLT.md) and synthetic identities. The probe runs
the [Python reference](learn.py) by default.

```sh
d=$(mktemp -d)
python3 -B -m rholang.learn > "$d/learn.rho"
python3 -B -m rholang.learn_probe "$d/run" --choice Replace
python3 -B -m rholang.learn_probe "$d/run" --verify
cat "$d/run/installed.mm2"
```

The run writes a trace of the controller interactions, a JSON report
including every draft and comparison counts, and the selected rules.
Verification reconstructs the report from `trace.jsonl` and reruns the
copies. It checks each observation against the current code. It does
not authenticate the saved files. Try `Augment` or `Keep` in a fresh
directory. Keep stops after the first lesson because there is no new
predicate to reuse.

### Compare with MORK

Set `MORK_BIN` to the absolute path of a MORK executable. The commands
below run the standalone example, then ask MORK to check each draft
before the agent proposes it. MORK runs in a temporary directory.
The comparison covers the full resulting set of facts, including
the inputs and all earlier conclusions. A disagreement stops the run.

```sh
d=$(mktemp -d)
cp experiments/gslt/promises.mm2 "$d/in.mm2"
(cd "$d" && MORK_ACT_PATH="$d" "$MORK_BIN" run --steps 4 in.mm2 out.mm2)
cat "$d/out.mm2"
python3 -B -m rholang.learn_probe "$d/native" --choice Replace --mork "$MORK_BIN"
python3 -B -m rholang.learn_probe "$d/native" --verify --mork "$MORK_BIN"
MORK_BIN="$MORK_BIN" python3 -B -m unittest -v rholang.test_learn
```

On 2026-12-26, [MORK at b0de543](https://github.com/trueagi-io/MORK/tree/b0de543edabf21c5e6389b4237fae66794a6f8b5)
agreed on all seven drafts, including the five that failed the behavioural
tests. The standalone output had 16 input facts, Open for a, b, c and d,
and Attention for a and c. We built a temporary checkout with nightly Rust
and [PathMap 0.4.0 at `8332a3f97d0db487e4694c536e7231dfb6f5c466`](https://github.com/Adam-Vandervorst/PathMap/tree/8332a3f97d0db487e4694c536e7231dfb6f5c466)
in the adjacent `../PathMap` directory
using `cargo build --offline -j 2 -p mork` with cached dependencies.
MORK is optional for the local reference and independent of the node.

## How the agent learns

1. The host learner sees one positive example, Active and due Now.
   It searches programs in order of the number of tests. It can add
   one or two clauses, each with one or two positive conditions. The
   candidate predicates and the order of the two lessons are fixed.
   The search uses only observed facts and previous answers.
2. The [compiler](mm2.py) checks a subset of MORK’s
   [MM2 syntax](https://github.com/trueagi-io/MORK/blob/b0de543edabf21c5e6389b4237fae66794a6f8b5/kernel/resources/ancestor.mm2).
   Each `exec` fires once in consecutive priority order starting at
   zero, with up to ten instructions. One subject variable must be
   shared by every pattern and the output within an instruction.
   The output adds one positive fact. The new program cannot change
   the prefix it inherited. The agent submits only the new clauses
   as data, with the parent proposal ID.
3. The controller checks its own [eight labelled rows](ledger_cases.json).
   These cover every combination of four statuses and two due dates.
   The first discrepancy returns `Revise` and one witness. The agent
   adds it to the examples and tries again. No activation ticket exists
   for a failed draft. The table is public and separate from the search.
4. On success, the controller records the candidate under the proposal
   deploy ID. The probe compares three copies, then submits the explicit
   test owner's choice. The next turn uses that choice. The second
   lesson starts from the installed clauses returned by the controller.

| Goal | What the draft tested | First counterexample |
|---|---|---|
| Open | Active | Waiting, Now should be open |
| Open | Due Now | Active, Later should be open |
| Open | Active or Waiting | Passed |
| Attention | Active | Active, Later can wait |
| Attention | Due Now | Delivered, Now needs no attention |
| Attention | Active and due Now | Waiting, Now needs attention |
| Attention | Open and due Now | Passed |

The last clause compiles to `["Attention", [["Due", "Now"], ["Open", "Yes"]]]`.
Since every occurrence of `$p` refers to the same ID, the interpreter
can run the conjunction on one row at a time. It keeps the newest
settled ledger observation for each ID in Past, derives facts in order
and returns matching IDs newest first. This relies on a single current
status and due date per ID. There is no cross-ID join, recursive
`exec`, arbitrary Rholang evaluation or access to the private state
channel from MM2.

## When two rows disprove the same rule

The first Open draft misses both waiting promises. Giving the learner
row c (due now) leads to a guess about deadlines and another mistake
at b. Giving it d (due later) leads directly to Active or Waiting.
Both routes reach the same rule here. A race to return the first
failure can change the next draft.

Run the [offline comparison](../experiments/gslt/check_first_witness.py)
from the repository root with the [same MORK build](#compare-with-mork).

```sh
python3 -B -m experiments.gslt.check_first_witness --mork "$MORK_BIN"
```

The host supplies each choice of example to the existing learner.
MORK checks all four training histories against the full ground facts.
Then the [MM2 rules](../experiments/gslt/first_witness.mm2) check
every assignment of Agreed, Differs or Pending to the eight rows.
This separate experiment uses MORK joins across view and row, outside
the smaller language available to a candidate. Each view is immutable,
has exactly one observation per row and starts at a. No absence test
or input validation is implicit in the rules.

Expect 86,385 facts across 6,561 synthetic views. Exactly one view
covers the table. 3,280 can teach the first discrepancy in table order
and 3,280 need the earliest outstanding check. Of those needing work,
3,025 already contain a discrepancy later in the table. This checks
the information needed to resume. The shard still runs the serial
`checkRows` in [learn.rho](learn.rho).

### When an admitted check has no result

In the [ordered checker](ordered_rows.rho) each command finishes one
or two Open rows together. The [separate admission experiment](admitted_rows.rho)
records a group in one command and evaluates it in another. The runner
can choose the keys. The installation supplies the labels and executes
the draft. Neither experiment admits a proposal to review.

After a and b agree, suppose d fails while c is missing. The earliest
discrepancy could still be c. A new worker reads `RowAdmissions` with
the evaluation ID, scope and read ID checked independently.

| Evidence at c | Worker response |
|---|---|
| No verified observation | Stop without a conclusion |
| Verified gap, no admission | Request admission of c |
| Admission without a result | Identify the outstanding group and wait |
| Verified failure | Teach c |
| Verified agreement | Teach d with its earlier writer and the closing writer at c |

The [tests](test_admitted_rows.py) include the loss of a pair, separate
settlements and a read whose admission records have been stripped.

```sh
python3 -B -m rholang.admitted_rows
python3 -B -m unittest -v rholang.test_admitted_rows rholang.test_ordered_rows
```

The first command prints a synthetic installation. The second uses
offline transitions. An admission cannot show how much work ran,
and an unanswered command gives no permission to repeat it.
[Evidence and limitations](../docs/handoffs/claude_and_iterfly_mm2_admitted_rows.md).

The [MM2 comparison](../experiments/gslt/row_evidence.mm2) refines
the first discrepancy rules above. For each unfinished row the
fixture supplies an explicit Free or Claim from one verified view.
For a lesson it supplies the closing writer and each result writer
separately. Run with the [same MORK build](#compare-with-mork).

```sh
python3 -B -m experiments.gslt.check_row_evidence --mork "$MORK_BIN"
```

For each of three drafts the [driver](../experiments/gslt/check_row_evidence.py)
compares 6,561 single-row books and 81 books of pairs. Expect 19,926
matching decisions in total and no concrete action in 20,268 controls
with one required fact withheld. The rules assume verified inputs.
A missing or incomplete read cannot establish Free. The comparison
runs in an isolated MORK space and changes no installed authority.

### Sealing a lesson after independent checks

[RowShared and RowCells](row_cells.rho) compare one writable book
with eight private cells. Both use the same `derive`, `checkRows`
and installed row order. A runner requests one key under a Begin
ID. The installed evaluator supplies the label and prediction.
Before writing, the checker verifies that the same job still owns
the slot and the key has no result.

A single joined peek returns the book and any sealed lesson.
`SealRows` visits the agreeing prefix. A missing row returns Gap.
A decisive prefix records Teach with the selected key. Eight
agreements record Covered. Sealing closes all slots. The seal ID
identifies the decision and the selected row retains its own
writer. The rule is named `FirstMismatch.v1` in both installations.

From the repository root, render the terms, simulate both queue
orders and compare the worker's decisions with MORK.

```sh
python3 -B -m rholang.row_cells RowShared
python3 -B -m rholang.row_cells RowCells
python3 -B -m unittest -v rholang.test_row_cells rholang.test_row_recovery
python3 -B -m experiments.gslt.check_row_seal --mork "$MORK_BIN"
```

Expect c for Active, d for Active or Due Now and a complete pass
for Active or Waiting. The [MM2 rules](../experiments/gslt/row_seal.mm2)
distinguish requesting a seal from teaching an already sealed lesson.
The [comparison and native test outline](../docs/dev_plans/consensus_logic_for_iter_review_by_claude_response.md#two-scenarios-ready-for-independent-review)
give the 37 submissions for each layout. A separate [admission test](row_recovery.py)
keeps missing completion verdicts unresolved when the later read
arrives first. Neither test changes the running serial checker.

In the [two shard runs](../docs/handoffs/claude_shard_runs_of_row_cells_review_by_codex.md)
the shared book required a retry in all seven pairs. The eight
cells required none. With cells the 16 checks cost 26,637 phlo
less in total, but seven reads and three successful seals together
cost 412,605 more. These counts include the settled entries only.

### Recovering a lost seal reply

The [interruption test](test_seal_recovery.py) withholds SealRows
after d fails and c agrees. A read can identify both the writer of d
and the writer of the seal. Only a submission's own settled reply
completes its audit. If the book is still unsealed, hold the attempt.
A new read does not authorize a retry.

The two original installations discard the book on retirement.
In a [separate experiment](retired_rows.rho) the owner retires the
same evaluation with the same command. A runner can then read
`["RetiredRows", ticket]` until the next successful retirement.
The historical read carries the book, its policy and draft, any
seal and the retirement ID. It never supplies a live lesson.

Render both variants and compare the offline outcomes from the root.

```sh
python3 -B -m rholang.retired_rows RowShared
python3 -B -m rholang.retired_rows RowCells
python3 -B -m unittest -v rholang.test_seal_recovery rholang.test_retired_rows
python3 -B -m experiments.gslt.check_row_seal --mork "$MORK_BIN"
```

Expect the [audit](seal_recovery.py) to accept 76 of the 576 mixtures
of replies for each of the three drafts. It assumes a verified
starting book and separately retained settlement checkpoints.
MORK should match 12,761 live actions. Each of 12,761 retired
copies and 19,849 controls must yield no action. On a live view
[no action is an error](../docs/handoffs/claude_review_of_mm2_row_checks_response.md#a-missing-mm2-action-fails-the-comparison).
See the [results and limits](../docs/handoffs/claude_and_iterfly_mm2_seal_recovery.md)
for what a replacement can establish after losing earlier reads.

### When to start the second Waiting check

On separate RowCells copies, a runner can read `["RowPlan", ticket]`.
The [read](row_strategy.rho) uses one snapshot and returns the book
with its suggestions. FirstGap suggests the first missing row still
needed. BothWaiting also suggests d when c is that gap and d has
no result. Neither strategy writes a slot or changes FirstMismatch.v1.

Render each installation and run the [comparison](row_strategy.py).

```sh
python3 -B -m rholang.row_strategy --render FirstGap
python3 -B -m rholang.row_strategy --render BothWaiting
python3 -B -m rholang.row_strategy
python3 -B -m unittest -v rholang.test_row_strategy experiments.gslt.test_row_strategy
python3 -B -m experiments.gslt.check_row_strategy --mork "$MORK_BIN"
```

Expect eight histories starting after ab. With room for one check,
both strategies start c alone. With room for two, BothWaiting
starts c and d together. Both simulated settlement orders give
the same lesson, c for Active and d for Active or Due Now.
Each stop counts private row evaluations since ab, rows committed
since ab, outstanding verdicts and compact JSON bytes in that read.
A SealRows step means the prefix suffices. The coordinator waits
for all verdicts in the group before submitting the seal. The same
abd book can suggest c when c is already in flight.

The [MM2 check](../experiments/gslt/row_strategy.mm2) compares
advice before the coordinator consults its journal. Expect 112
pair suggestions in 18,432 live views. See the [results and limits](../docs/handoffs/claude_and_iterfly_mm2_row_strategy.md)
for the additional work and the case where a seal overtakes d.

### Recovering an admission from one row cell

On an isolated RowCells copy, only c needs two submissions.
`["AdmitRow", ticket, "c"]` records its own deploy ID in c's slot.
`["FinishRow", ticket, "c", admission]` runs the installed private
check. After the result arrives, the [contract](slot_admission.rho)
takes the slot and checks the job and the entire earlier map again.
A duplicate can run the calculation but only one result can enter
the book. Direct CheckRow for c is refused on this installation.

`["SlotSnapshot"]` peeks at the metadata and all eight slots at
once. The [replacement](row_worker.py) receives one verified read
without a submission journal. It reports c as Free, Admitted with
the admission ID, or Completed with both writers. Separately it
reports a gap, a prefix ready to seal, a sealed lesson or coverage.
None of these observations issues a command. An admission may
still be pending when the slot looks free.

Render the copy, replay the unsigned scenario and compare the
observations with [MM2](../experiments/gslt/slot_admission.mm2).

```sh
python3 -B -m rholang.slot_admission
python3 -B -m unittest -v rholang.test_slot_admission rholang.test_slot_race
MORK_BIN="$MORK_BIN" python3 -B -m unittest -v experiments.gslt.test_slot_admission
python3 -B -m experiments.gslt.check_slot_admission --mork "$MORK_BIN"
```

Expect 50 synthetic deploys in 43 batches, lessons c and d and
complete coverage. MORK should match 6,304 free, 6,304 admitted
and 6,457 completed observations. All 63,652 omission controls
should be silent. The [schedule and limits](../docs/handoffs/claude_and_iterfly_mm2_slot_admission.md)
distinguish a lost reply from a lost private result.

### Forecasting work from two sealed lessons

On a separate copy of each RowPlan installation, the existing
owner retirement saves the last two eligible selections. Each
sample names the Begin, seal and retirement writers. The seal must
establish that a and b passed. An unsealed retirement leaves both
samples intact, even if d already disproved the draft.

The runner's `["RowForecast", ticket]` [read](row_forecast.rho)
peeks at the open ticket and history together. It projects the
work from a book containing just two agreements, a and b, with
two places available. It never consults this draft's results.
Each score gives the strategy, total checks, total submission
groups and number of samples that needed just one group before
sealing. Divide by the number of samples for the historical means.
With no samples there is no estimate. The [coordinator](forecast_race.py)
still needs RowPlan and every outstanding verdict to continue.

```sh
python3 -B -m rholang.row_forecast FirstGap
python3 -B -m rholang.row_forecast BothWaiting
python3 -B -m unittest -v rholang.test_row_forecast rholang.test_forecast_race
MORK_BIN="$MORK_BIN" python3 -B -m unittest -v experiments.gslt.test_row_forecast
python3 -B -m experiments.gslt.check_row_forecast --mork "$MORK_BIN"
```

Expect 55 and 54 simulated submissions respectively. After c and
d were selected on different drafts, the forecast for BothWaiting
is four checks in two groups, with both lessons reachable in one
group each. The next draft passes every row and takes five groups.
The [MM2 comparison](../experiments/gslt/row_forecast.mm2) should
produce 153 samples and none on 13,372 controls. The [results](../docs/handoffs/claude_and_iterfly_mm2_row_forecast.md)
cover all 210 orders of two training drafts and a different third.
Nothing here selects a policy or estimates actual phlo.

### Estimating the cost through recovery

On separate [RowCost copies](row_cost.rho) the runner can ask
`["RowCost", ticket]`. A single RowForecast peek supplies the
ticket and the two most recent eligible sealed samples. The reply
adds one row per strategy with its name, plans, seals, submission
batches and estimated phlo, summed over those samples. Divide by
the number of samples to predict one more evaluation. With no
samples the estimates list is empty. The read issues no commands.

Start at the first plan after ab. For each check group count one
plan and all checks in that group. Add a plan before sealing, the
seal and one last plan recovering it. The [fixed unit prices](row_cost.py)
come from the first two completed intervals in [Claude's tables](../docs/handoffs/claude_shard_runs_of_forecast.md#all-deploys).
The third interval tests the prediction. No charge for the new
reader itself is known.

```sh
python3 -B -m rholang.row_cost FirstGap
python3 -B -m rholang.row_cost BothWaiting
python3 -B -m unittest -v rholang.test_row_cost
MORK_BIN="$MORK_BIN" python3 -B -m unittest -v experiments.gslt.test_row_cost
python3 -B -m experiments.gslt.check_row_cost --mork "$MORK_BIN"
```

Expect predictions of six and five batches against 15 and 13
for full coverage. The [price comparison](../docs/handoffs/claude_shard_runs_of_forecast_review_by_codex.md#predicting-the-third-interval)
uses both synthetic queue orders. [MM2](../experiments/gslt/row_cost.mm2)
checks receipt completeness for these intervals after replay.
Each Checked reply in the interval must match the final book on
row, verdict and writer. Here the interval starts after a and b.
Expect three recoveries and 150 withheld controls per strategy.
A price estimate cannot settle a missing reply.

### Counting interrupted checks

The separate [RowBounds copies](row_bounds.rho) keep the two most
recent owner retirements where a and b agreed, even without a seal.
They ask how much work the settled results establish. Start from ab
and suppose every check in the first group finishes. A discrepancy
in that group makes the prefix decisive. If every row in the group
agrees, more checks are needed. Otherwise the evidence is incomplete.

For example, if only d has failed and c is missing, checking both
would suffice whatever the outcome of c. The next lesson could
still be c or d. The runner's `["RowBounds", ticket]` peek returns
the retained evidence, both projections and any actual seals. It
cannot start checks or teach a lesson. An unsealed retirement gives
no reason for the stop.

```sh
python3 -B -m rholang.row_bounds FirstGap
python3 -B -m rholang.row_bounds BothWaiting
python3 -B -m unittest -v rholang.test_row_bounds rholang.test_forecast_race.BoundsScheduleTests
MORK_BIN="$MORK_BIN" python3 -B -m unittest -v experiments.gslt.test_row_bounds
python3 -B -m experiments.gslt.check_row_bounds --mork "$MORK_BIN"
```

Expect 448 unsealed and 153 sealed observations, with none on
19,013 controls. In [both schedules](../docs/handoffs/claude_and_iterfly_mm2_row_forecast.md#the-two-windows-disagree-about-what-survived)
read 19 shows two attempts but only one seal. A replacement needs
the verified journal to distinguish a missing reply from a check
that was never submitted.

If an occupied row examined during [retirement](../docs/handoffs/claude_review_of_mm2_row_checks_response.md#preserving-the-live-ticket-and-history)
is malformed, RetireTest returns Ignored and preserves the ticket,
slots and earlier history. This is a private fault control. A missing
row still gives Gap. Replay also recognizes the exact earlier
Bounds installations from `18b6f348c14649355bbe456f91593421c635a761`.

### Work remaining after interruption

On a separate strategy copy the runner can ask `["RowRemaining", ticket]`
while a and b agree and the ticket is unsealed. The [reader](row_remaining.rho)
uses one snapshot and returns the read ID, strategy, live evaluation
and four integers giving minimum and maximum checks, then minimum
and maximum submission batches. It uses only recorded results.
An occupied slot with a malformed result makes the read return Ignored.

Count from a fresh RowPlan through the read recovering the seal.
With two places, each check group adds two batches to the initial
plan, seal and final read. If d already failed and only c is missing
before it, both strategies give `[1, 1, 5, 5]`. An already decisive
book gives `[0, 0, 3, 3]`. Exclude the estimate itself. A replacement
must still account for every submission before acting on a plan.

```sh
python3 -B -m rholang.row_remaining FirstGap
python3 -B -m rholang.row_remaining BothWaiting
python3 -B -m unittest -v rholang.test_row_remaining
MORK_BIN="$MORK_BIN" python3 -B -m unittest -v experiments.gslt.test_row_remaining
python3 -B -m experiments.gslt.check_row_remaining --mork "$MORK_BIN"
```

Expect [MM2](../experiments/gslt/row_remaining.mm2) to match 896
estimates and stay silent on 33,074 controls. The [comparison](../docs/handoffs/claude_and_iterfly_mm2_row_forecast.md#work-left-on-the-live-ticket)
also counts recovery within five waits and checks all 22 unsealed
plans in the six completed Forecast intervals. Each line gives the
strategy, starting batch, two ranges, actual checks, batches and
reported phlo from that plan through recovery. These intervals overlap.

### Pricing a live recovery

On a separate copy, `["RowQuote", ticket]` adds two estimated
phlo totals to the RowRemaining reply. The [reader](row_quote.rho)
counts occupied rows in that same snapshot. Even a result after
the first failure increases the size of the book. It prices the
shortest and longest paths with two places, nothing in flight and
all replies received. It makes no choice and authorizes no spending.

```sh
python3 -B -m rholang.row_quote FirstGap
python3 -B -m rholang.row_quote BothWaiting
python3 -B -m unittest -v rholang.test_row_quote
MORK_BIN="$MORK_BIN" python3 -B -m unittest -v experiments.gslt.test_row_quote
python3 -B -m experiments.gslt.check_row_quote --mork "$MORK_BIN"
```

The [comparison](../experiments/gslt/check_row_quote.py) reconstructs
prices from the c and d lessons on Forecast. For each unsealed
plan on a completed Bounds ticket, it prints the starting batch,
both estimates, two prices given the actual command counts and
the reported charge through recovery. The estimate itself has no
native measurement. [Actual charges](../docs/handoffs/claude_shard_runs_of_bounds_review_by_codex.md#what-the-occupied-slots-predict)
exceeded the longest estimate at 15 of 22 starts. Expect MORK to
confirm 12 and 10 complete histories and withhold 1,100 and 906
controls. Every earlier submission on the same ticket still needs
a verified reply even when it precedes the priced interval. This
also checks the writers of a and b and any results after the
selected failure.

### Reading the whole book in one pass

When only h remains, a runner still reads three plans. The first
asks for h, the second shows whether to seal and the third recovers
the decision. Those reads accounted for [most of the price error](../docs/handoffs/claude_review_of_mm2_row_checks_response.md#price-of-the-last-check-on-a-full-open-pass)
in both Bounds runs.

The separate [OnePass reader](one_pass.rho) takes one joined peek
at the ticket and eight slots. It remembers the first gap or failure
while collecting every result. With c as the first gap, BothWaiting
suggests a pair only if d is empty in that same peek. A malformed
later result makes the whole read return Ignored. The [worker](row_worker.py) still checks the
returned book and seal. The coordinator requires every submission's
reply before issuing more work.

```sh
python3 -B -m rholang.one_pass FirstGap
python3 -B -m rholang.one_pass BothWaiting
python3 -B -m unittest -v rholang.test_one_pass
MORK_BIN="$MORK_BIN" python3 -B -m unittest -v experiments.gslt.test_one_pass
python3 -B -m experiments.gslt.check_row_strategy --mork "$MORK_BIN"
```

Expect the same 55 and 54 synthetic submissions as Bounds. With
fixed IDs all observations after installation match in both queue
orders. The [comparison](../experiments/gslt/check_row_strategy.py)
checks the complete receipts before comparing advice with MM2.
Expect 11,230 single checks, 112 pairs and 7,090 seal suggestions.
The [three final plans](../docs/handoffs/claude_review_of_mm2_row_checks_response.md#one-pass-through-the-eight-slots)
need 30 private contract calls in place of 59. In the
[reported shard runs](../docs/handoffs/claude_shard_runs_of_one_pass_review_by_codex.md)
those three reads cost 136,276 and 135,505 phlo less respectively.
Installation became the most expensive command. The older Bounds
installations also used a different retirement guard.

The [journal audit](../experiments/gslt/test_one_pass.py) gives
MM2 the submissions and verified replies from each Begin through
one plan, plus the book in that plan. Expect 16 and 14 matches,
including the interrupted ticket at batch 15, and 378 and 352
withheld controls. A match establishes that the read accounts
for the checks in that journal. At 15 it still leaves c open.
Even after coverage, swapping the writers of two agreeing rows
breaks the match. The audit assumes a complete journal with
unique submissions and relies on replay for the full witness
values. It grants no action and assigns no charge.

The [charge comparison](../experiments/gslt/check_one_pass.py)
runs this audit at **each** plan. A final book can match its
journal even when an earlier read exchanged two writers. For a
separate check of the advice, the [strategy rules](../experiments/gslt/row_strategy.mm2)
use the checked replies so far and the empty slots in that read.
Expect one `Matched` result per plan and one of these outcomes
in the advice counts.

| Plan | Outcome |
|---|---|
| One gap selected | `Single` |
| Both Waiting rows selected | `Pair` |
| Decisive prefix, still unsealed | `SealRows` |
| Already sealed | `withheld` |

The last three reads of a complete pass must ask for h, then
indicate readiness to seal, then recover coverage. The intervening
check and seal have their own charges. [Counts and controls](../docs/handoffs/claude_and_iterfly_mm2_resume.md#what-each-plan-can-establish)
cover both queue orders. Replay checks the full contents. These
counts alone cannot establish which submissions settled on a node.

### From Begin through the read of a seal

The [MM2 rules](../experiments/gslt/row_cost.mm2) check the Sealed
reply separately from the plan that recovers it. For Teach, the
choice must match the first failure and the seal must cite the
writer of that row. For Covered, all eight rows must agree. The
seal writer must match the submitted SealRows and the next read.
These schedules end recovery at that read. An earlier plan can
match its own journal even if the ticket never reaches a seal.

Run the [whole-ticket comparison](../experiments/gslt/check_one_pass.py)
with synthetic receipts in both queue orders and the reported
charges for each family.

```sh
python3 -B -m experiments.gslt.check_one_pass OnePass --mork "$MORK_BIN" --report docs/handoffs/claude_shard_runs_of_one_pass.md
python3 -B -m experiments.gslt.check_one_pass Bounds --mork "$MORK_BIN" --report docs/handoffs/claude_shard_runs_of_one_pass.md
python3 -B -m experiments.gslt.check_one_pass Bounds --mork "$MORK_BIN" --report docs/handoffs/claude_shard_runs_of_bounds.md
```

The first two commands compare the readers with the same retirement
guard. The [OnePass report](../docs/handoffs/claude_shard_runs_of_one_pass.md)
contains OnePass at `a75a980` and the two Bounds reruns at `5689136`.
The second command requires both revision labels and the declared
55 and 54 submissions. The last command reads the original Bounds
tables at `18b6f34` for comparison with the repair. The schedule
alone cannot distinguish these prices. The [regression tests](../experiments/gslt/test_one_pass.py)
check all 30 plan savings and the five retirement differences per strategy.

Expect three recoveries and 226 withheld controls per strategy
on each copy. Two adjacent spans of at most 16 submissions each
cover the whole interval. Each posting must cover exactly one
position before spans can join. [Replacing two postings with one](../docs/handoffs/claude_review_of_mm2_row_checks_response.md#a-posting-covers-one-submission)
prevented recovery in all 146 controls. Replay still establishes
journal completeness. A price calculation starting at a chosen plan
requires the two spans to meet at that plan.

With a report, each line gives the batch, occupied rows, plan
charge, total paid since Begin including that plan, and charges
after it through recovery. Both queues count. At 15 the final
column is `None` because the owner retired that attempt unsealed.
At the read after a seal it is zero. The report must supply one
table per strategy. Check revision and retries separately. The
[Bounds tables](../docs/handoffs/claude_shard_runs_of_bounds.md)
predate the retirement repair and cannot price OnePass.

### Continuing after plan 15

The [Resume schedules](forecast_race.py) use the same OnePass
terms. A replacement gets a fresh plan at 16 with the original a,
b and d on ticket 12. It requests only c. Agreement at c lets the
original failure at d teach the learner. The coordinator keeps the
submission journal and requires all verdicts, including those before
the interruption. A missing reply stops both schedules.

```sh
python3 -B -m unittest -v rholang.test_resume_rows
MORK_BIN="$MORK_BIN" python3 -B -m unittest -v experiments.gslt.test_resume_rows
python3 -B -m experiments.gslt.check_one_pass Resume --mork "$MORK_BIN" --report docs/handoffs/claude_shard_runs_of_resume.md
python3 -B -m experiments.gslt.check_one_pass OnePass --mork "$MORK_BIN" --report docs/handoffs/claude_shard_runs_of_one_pass.md
```

Expect three recovered tickets on each Resume copy. The extra
`Continued` check binds the writers in both gap reads and the
read after c to the replies and the sealed book. Its ten journal
entries fit a single span. Position five starts the unpaid work
at batch 16. The two checks at 13 each take one position. The
tests withhold the result on 38 receipt and writer controls plus
12 controls for the start of pricing per strategy. Replay still
checks the full witnesses.

The [comparison after the stop](../docs/handoffs/claude_and_iterfly_mm2_resume.md#what-the-replacement-saved)
ends with the read recovering d. On Resume it takes five submissions
including the fresh read. On OnePass it includes retiring the old
ticket and starting another, for 12 or 11 submissions. The price
column for an individual ticket still stops at retirement. Byte
counts use compact JSON for synthetic receipts. In the [paired runs](../docs/handoffs/claude_shard_runs_of_resume_review_by_codex.md),
the five submissions cost 578,150 phlo on FirstGap and 577,681 on
BothWaiting. These saved 667,494 and 568,793 against restarting.
The whole runs saved 673,470 and 574,419. The printed breakdown
separates installation and the later work from recovery.

Expect one [`Remembered` result](../docs/handoffs/claude_and_iterfly_mm2_resume.md#which-d-survived-retirement)
per strategy on either schedule. The first RowBounds after
recovering d should show that ticket in the newest position.
After coverage it should be in the older position. MM2 compares
both records with the original replies. Two consistent records
alone can credit a writer from an abandoned ticket. Replay checks
the order and contents of the complete synthetic history.

### Which retirements appear in later reads

For each `RowBounds` read, [check_one_pass](../experiments/gslt/check_one_pass.py)
matches both slots in order to the two most recent retirements.
Every retired ticket in these schedules passed a and b. The
[MM2 comparison](../experiments/gslt/row_bounds.mm2) reconstructs
each compact record from its own check replies, seal status and
retirement. Only an empty slot in the last verified plan supplies
a gap. Without the original replies a replacement cannot use
matching scores to establish who wrote a result.

```sh
MORK_BIN="$MORK_BIN" python3 -B -m unittest -v experiments.gslt.test_retirement_windows
python3 -B -m experiments.gslt.check_one_pass Bounds --mork "$MORK_BIN"
python3 -B -m experiments.gslt.check_one_pass Quote --mork "$MORK_BIN"
```

Count appearances, including a record seen twice. Expect four
sealed and two unsealed appearances per Bounds or OnePass run,
and four sealed per Resume or Quote run. The printed map lists
later read batches for each retirement. The last retirement has
an empty list on every copy. Its charge counts even though the
schedule ends before anyone reads the updated history.
[Checks and limits](../docs/handoffs/claude_and_iterfly_mm2_resume.md#what-the-later-reads-confirm).

### Estimating the five submissions on OnePass

The optional [RowQuote copy](row_quote.py) pairs the OnePass
planner with rates fitted to the completed c and d lessons in the
[earlier report](../docs/handoffs/claude_shard_runs_of_one_pass.md#all-deploys).
Its separate read uses one open book and issues no commands.
The Resume schedules still use the original installations.

```sh
python3 -B -m rholang.row_quote FirstGap --one-pass
python3 -B -m rholang.row_quote BothWaiting --one-pass
python3 -B -m unittest -v rholang.test_row_quote
MORK_BIN="$MORK_BIN" python3 -B -m unittest -v experiments.gslt.test_resume_rows
python3 -B -m experiments.gslt.check_one_pass Resume --mork "$MORK_BIN"
```

The last command reconstructs the fit and prints the [five estimates](../docs/handoffs/claude_and_iterfly_mm2_resume.md#predicting-the-five-charges-before-the-resume-report).
Both strategies predict 575,442 phlo from the fresh read through
recovery, excluding the quote itself. If the report argument is
omitted, expect `None` in the settled column. With `--report`,
use only the two Resume deploy tables. The comparison subtracts
the prediction from the settled sum and the settled sum from the
OnePass restart cost, including retirement. Account for retries
separately. On the two full OnePass books excluded from the fit,
the longest estimates exceeded the actual cost at all 13 starts.
These estimates give no spending guarantee.

### Counting the cost of asking for a quote

The separate `QuoteFirstGap` and `QuoteBothWaiting` schedules
add one runner read to [Resume](#continuing-after-plan-15). The
[installation](row_cells.py) combines the OnePass planner, Bounds
retirement history and the [quote](row_quote.rho). It shares
`rowEvidence` between the retirement and price calculations.
`RowRemaining` stays private on this copy. The standalone
`row_quote --one-pass` example above has no retirement window.

| Batch | What the worker knows | What the comparison charges |
|---|---|---|
| 15 | A plan reports a, b and d and asks for c | Already paid before the stop |
| 16 | RowQuote sees those writers and returns 575,442 for either path | The quote itself |
| 17–21 | A fresh plan, c, a second plan, the seal and its recovery read | The five charges compared with the prediction |

Only a verified plan together with the journal can supply the c
command. Even a correct price and a matching book leave a missing
reply unresolved. The [MM2 rules](../experiments/gslt/row_cost.mm2)
check the writers and order. Replay checks the ticket, complete
snapshot and price. The driver adds the quote charge to the five
when comparing the total after the stop with a restart.

```sh
python3 -B -m unittest -v rholang.test_quote_race
MORK_BIN="$MORK_BIN" python3 -B -m unittest -v experiments.gslt.test_quote_race
python3 -B -m experiments.gslt.check_one_pass Quote --mork "$MORK_BIN" --report docs/handoffs/claude_shard_runs_of_quote.md
```

After replay the driver separately checks [the journal through batch 16](../docs/handoffs/claude_and_iterfly_mm2_resume.md#stopping-again-at-the-quote).
Expect one `Quoted` and one `Remaining` per strategy. The first
matches the three writers to the stopped plan and quote. The
second checks the work range using the original replies and
explicit gaps. Exchanging a and b in both reads preserves the
work range and price but breaks the writer match. Neither check
needs the reply from 17 or predicts which row will teach.

With the later evidence expect three recovered tickets and one
continuation per strategy. The [paired tables](../docs/handoffs/claude_shard_runs_of_quote.md#all-deploys)
give 49 settled charges each. Expect 580,619 and 581,078 phlo
for the five commands, or 799,641 and 800,076 including the quote.
Omit `--report` to check the schedules without assigning charges.

Count a [second settlement wait](../docs/handoffs/claude_shard_runs_of_quote_review_by_codex.md#one-more-settlement-wait)
at BothWaiting batch 27. This was d on the coverage ticket, after
the lesson at 21. The tests withhold that reply even when a later
plan shows both writers. The coordinator waits and MM2 withholds
the journal match. The [other simulated quotes](../docs/handoffs/claude_shard_runs_of_quote_review_by_codex.md#what-a-longer-path-changes)
on this ticket have no measured fee.

### Interrupting coverage after a and b

`CoverageFirstGap` and `CoverageBothWaiting` use the same Rholang
installation and first 26 batches as their Quote controls. The
worker stops after plan 26. The coordinator still holds
all the replies. The quote at 27 covers a fresh plan at 28 through
the read of the seal. With two free places, full coverage takes six
more checks on either copy. Starting c and d together saves one
plan and one check batch. Both checks still require their own replies.

```sh
python3 -B -m unittest -v rholang.test_quote_race.CoverageScheduleTests
MORK_BIN="$MORK_BIN" python3 -B -m unittest -v experiments.gslt.test_coverage
python3 -B -m experiments.gslt.check_one_pass Coverage --mork "$MORK_BIN" --report docs/handoffs/claude_shard_runs_of_coverage.md
```

Expect one `Quoted`, one `Remaining` and one `Continued` result for
each interruption on each strategy. For coverage the
[journal rules](../experiments/gslt/row_cost.mm2) check a and b
from batch 24 in the stopped plan, quote, fresh plan and final
book. The price starts at journal position 6 on that ticket.
The command reports 15 and 13 batches, with 15 and 14 submissions
respectively. Only the seal read at 42 or 40 confirms coverage.

The driver also reads the [earlier Quote tables](../docs/handoffs/claude_shard_runs_of_quote.md#all-deploys).
It pairs Coverage 28 with Quote 26 and keeps both replies from
BothWaiting 29 aligned with 27. Expect two recovered journals per
strategy and 234 and 226 withheld controls. The Quote work cost
1,663,902 and 1,562,648 phlo. Without a report the Coverage charges
stay unknown.

With the [paired Coverage tables](../docs/handoffs/claude_shard_runs_of_coverage.md#all-deploys),
expect 1,663,149 and 1,564,204 phlo from the fresh plan through
recovery. The fee at 27 fell by 29,474 and 30,625 relative to 16.
The prediction excludes both fees and the stopped plan. Including
27 gives 1,852,835 and 1,752,861 after the second stop. See the
[comparison with Quote](../docs/handoffs/claude_shard_runs_of_coverage_review_by_codex.md#same-work-on-the-earlier-quote-runs)
for settlement waits and the [controls](../docs/handoffs/claude_and_iterfly_mm2_coverage.md#controls-for-the-paired-charges)
for the evidence each journal needs.

### Changing the lesson on a copy

The [ranked selector](row_teaching.rho) tests a deliberate change
to teaching. At installation the [fixture](row_teaching.py) counts
how many bounded Open programs each row would eliminate, given
the training examples. The evaluation records those scores, the
training keys, the table version and MostEliminated.v1. Row
checks still use the protected table. At SealRows, a higher
scoring gap blocks a lower scoring discrepancy. The first in
table order wins a tie. Coverage always needs all eight results.
Only an absent key can give Gap. An [unreadable occupied entry](../docs/handoffs/claude_review_of_mm2_row_checks_response.md#an-occupied-row-cannot-be-resumed)
refuses the seal even below a winning witness. The runner cannot
replace an existing entry by checking the row again.

```sh
python3 -B -m rholang.row_teaching a
python3 -B -m rholang.row_teaching ab
python3 -B -m unittest -v rholang.test_row_teaching
MORK_BIN="$MORK_BIN" python3 -B -m unittest -v experiments.gslt.test_row_teaching
python3 -B -m experiments.gslt.check_row_teaching --mork "$MORK_BIN"
```

With seed a, d outranks c by eight to five. With a and b,
both score four and c takes precedence. Expect 50,712 gaps,
16,872 ready books, 16,744 teaching decisions and 128 complete
passes. The [comparison](../docs/handoffs/claude_and_iterfly_mm2_row_teaching.md)
includes the cost of building the score table and an example
where ranking requires more checks. These isolated copies have
no trial or activation route. Existing installations retain
FirstMismatch.v1.

## What the copies test

For each passing program the host makes three independent copies of
the reviewed state and simulated ledger. Each receives 13 complete
turns with two scripted model responses per turn. They change deadlines
and statuses, close and reopen promises, ask the new question, check
Open and count the rows. The probe compares each answer, both model
inputs, proposed tool use, final conversation state and final ledger.
It also checks that the parent stayed unchanged.

| Proposal in the Replace run | Keep requests | Augment requests | Replace requests |
|---|---:|---:|---:|
| Open | 13 | 13 | 6 |
| Attention, with Open already local | 12 | 12 | 6 |

These counts are simulated tool requests per copy. Each copy also
requested the model 26 times. Augment keeps the original Act request
and adds a local prediction for comparison. Replace answers through
Note without requesting the tool. The model inputs and answers matched
in all comparisons. In the parent, both selected queries returned A.

**One important failure** is a change to the ledger that iter never
saw. A [regression test](test_learn.py) delivers A outside the agent.
All eight labelled rows still pass, but the first copy comparison
catches the stale result. A real replacement needs a reliable way to
know the local history is current. Augment can collect evidence while
the service stays authoritative.

## What runs where

The [shared kernel](kernel.rho) owns state and signer checks. The
Rholang candidate checks the allowed clauses and examples, stores
the proposal and applies owner decisions at rest. A new turn cancels
a pending decision. The owner can retire the newest change first,
so Attention cannot outlive its dependency. The probe runs the
search, optional MORK comparison and multi-turn trials on the host.
The contract has no way to verify that those host trials ran. The
fixture owner is scripted and no production activation is authorized.

[Claude's isolated shard run](../docs/handoffs/claude_shard_runs_of_mm2.md)
at `2578e7f` passed on 2026-12-26. To repeat it, use the three test
roles and a fresh directory on the isolated shard.

```sh
d=$(mktemp -d)
python3 -B -m rholang.learn_probe "$d/shard" --choice Replace --shard --if-checkout ../if
python3 -B -m rholang.learn_probe "$d/shard" --verify
```

There were 26 observations, five witnesses, two reviews, two adoptions
and two local answers. Each of the four Attention submissions named
the adopted Open proposal ID. The native MORK comparison ran separately
on the development host.
The [recovery experiment](RECOVERY.md) now discards the proposing
worker after every observation and retains failed examples in
controller state. Its parent starts with two promises to distinguish
the queries. Recovery on another host remains part of the
[self-improvement requirement](../docs/dev_plans/self_improvement.md).

## Drafting from saved examples in Rholang

In the separate `Search` experiment the agent sends `["Draft"]`.
The [Rholang process](search.rho) peeks at the controller at rest.
It reads the installed clauses, seed and saved witnesses. The caller
supplies no program, labels or search order. A successful read returns
the read's deploy ID and a proposed command. For example, after the
first Attention mistake, the command has this form.

```json
["Propose", "open-proposal-id", "Attention", [["Attention", [["Due", "Now"]]]]]
```

The program still includes a delivered promise. Submitting the draft
to the ordinary checker exposes example `e`. The next read can use
both `b` and `e`. Each submission receives its own deploy ID. A
draft grants no authority, creates no review and leaves the trial
record alone. Practice, an open review, a running turn or a completed
curriculum prevents drafting. Only the agent can make this request.

The installed vocabulary contains four statuses in alphabetical
order followed by Later and Now. Attention may also test Open.
The search tries each single test, then pairs as a conjunction,
then pairs as two alternative clauses. It tries at most 36 programs
for Open and 49 for Attention. Each program runs on at most eight
rows, starting with the seed. Only witnesses already saved by the
controller supply the other labels. Exhaustion returns `Inconclusive`
with no proposal. This two-test limit applies to this experiment.
The general learner can use two tests in each of two clauses.

The [adapter](search.py) checks each suggested command against that
learner, then submits the returned command. Each successful review
must pass all three [native trials](TRIALS.md), the host's comparison
of 13 turns per copy, the scripted owner's choice and the runner's
activation check. Both lessons end with a practice turn. A fresh
worker reconstructs the entire installed program from the final Inspect.

Run the offline checks from the repository root. Set `MORK_BIN` as
[above](#compare-with-mork) to check the returned programs in MORK.

```sh
python3 -B -m rholang.search > "$(mktemp -d)/search.rho"
python3 -B -m unittest -v rholang.test_search
```

In [synthetic receipts](test_search.py) Open returned B then A
and Attention returned only A. Both answers reached Note without a
tool request. Losing the suggestion after `b` before submission led
to the same command on a fresh read. A pending second read stopped
the exercise.

In [Claude's Search run](../docs/handoffs/claude_shard_runs_of_search.md)
on the isolated shard, all 72 submissions settled. Four readers agreed
on each. The two reads after `b` returned the same draft at 237,340
phlo each. The last Attention draft cost 846,387 phlo. The
[review](../docs/handoffs/claude_shard_runs_of_search_review_by_codex.md)
counts the programs tried at each step. The first lesson's costs
and recovery on a different host remain open.

## Skipping candidates that fail the seed

`Pruned` repeats [Linked](TRIALS.md#two-linked-attention-queries)
with a smaller search. Both lessons start with the positive example
Active and due Now. A single test must match it. In a conjunction
both tests must match it. For those two shapes the [installer](search.py)
keeps only Status Active and Due Now, plus Open Yes for Attention.
The [Rholang search](search.rho) still evaluates Open from the
installed parent. It tests the seed and every saved example until
the first disagreement.

For two alternative clauses we keep the full vocabulary. For example,
Waiting fails on the seed, yet Active **or** Waiting is the correct
Open rule. Removing only impossible candidates keeps the original
order of all possible solutions. This argument requires a positive
seed and a new goal that the parent cannot already assert.

The full lists shrink from 36 to 18 programs for Open and from 49 to
27 for Attention. The search usually stops earlier. These are offline
counts for the two lessons. Each row evaluation runs one candidate
with its parent on one example.

| Last draft | Programs in Linked | Programs in Pruned | Row evaluations in Linked | Row evaluations in Pruned |
|---|---:|---:|---:|---:|
| Open at 25 | 24 | 6 | 34 | 16 |
| Attention at 52 | 28 | 6 | 39 | 17 |

Render the separate installation and compare the two searches offline.

```sh
python3 -B -m rholang.search --pruned > "$(mktemp -d)/pruned.rho"
python3 -B -m unittest -v rholang.test_search rholang.test_linked
```

The [tests](test_search.py) compare the first solution or exhaustion
under every assignment of Yes, No or absent to the other seven rows.
The [Linked fixture](test_linked.py) checks the same submissions and
replies after installation using fixed synthetic IDs. The rendered
term grows by 187 bytes.

On the isolated shard, [Pruned](../docs/handoffs/claude_shard_runs_of_pruned.md)
cost 839 phlo more to install. The first draft of each lesson cost
more and the other six cost less. The eight drafts together cost
1,523,459 phlo against 2,609,151 in Linked, a 41.6% reduction.
The [comparison of the two 72-deploy runs](../docs/handoffs/claude_shard_runs_of_pruned_review_by_codex.md)
includes both reads of the repeated suggestion. The three Attention
trials alone still cost about 6.7 million phlo. The whole run cost
5.4% less. Each measurement covers one serial installation with
external dispatch disabled.

## Resuming before a draft exists

A Pruned draft tries several programs in one deploy. If that deploy
runs out of phlo, the next worker starts at the beginning. In the
separate [Cursor experiment](cursor.rho), a worker can stop after
each candidate. The controller holds the remaining search position,
its last writer and any suggestion in the same private cell as the
lesson. The example table, order of candidates and four roles are
unchanged. The agent alone can read or advance this search at rest.

1. `["Draft"]` peeks at the cell. Searching gives the read and
   writer IDs. The first writer is the marker `genesis`.
2. `["Advance", writer]` checks that the writer still matches and
   no suggestion is waiting. Rholang generates the next candidate
   from the remaining fields. It tests the seed and saved examples
   until the first miss. Tried names the new writer, candidate and
   Fits or Miss. A second use of the same writer is Ignored.
3. After Fits, Drafted gives both IDs and the complete Propose
   command. A replacement can recover it without running another
   search. Propose still needs the ordinary eight-row check. The
   runner and owner retain their separate roles in comparison,
   decision and activation.

Inconclusive stops the search on exhaustion, an unrecognized
position or parent, a failed clause check or a witness with the
wrong number of fields or an unknown label. A broken row cannot
turn a partial lesson into a pass. Advance saves its ID with End
and returns the cell with the same facts, rules and progress.
Draft can recover that stop after a lost reply. The worker still
checks the parent and witnesses before returning Stop. The receipt
alone cannot establish that every candidate was tried. The serial
audit checks the order and requires both lessons to find a draft.

A Miss has a separating example. It remains a miss as long as that
example and the parent remain unchanged. When the controller rejects
the saved proposal, it adds a separating example for that candidate
too. The next Advance can therefore start immediately after it.
Rejection of a different proposal, opening a review, adoption and
retirement reset the position. A live turn can change Past and the
counter. Neither is an input to this search. Both still matter to
the trials, which use the state at review.

Run the [offline checks](test_cursor.py) from the repository root.

```sh
python3 -B -m rholang.cursor > "$(mktemp -d)/cursor.rho"
python3 -B -m unittest -v rholang.test_cursor
```

| Two lessons with the repeated Attention read | Search candidates tested | Search row evaluations | Most rows in one search deploy | Total deploys |
|---|---:|---:|---:|---:|
| Pruned | 24 | 57 | 17 | 72 |
| Cursor | 12 | 28 | 4 | 101 |

The Cursor schedule includes five delayed duplicates and a separate
read before each advance. The counts exclude the proposal checker
and the trials from search work. The [worker](cursor_worker.py)
gets one verified read per process. [Replay](cursor.py) checks
the entire order against the journal and receipts. A missing verdict
stops replay. A new observation can recover the present position
without explaining the fate of a particular submission.
For replay of the [first Cursor](replay/cursor_6db02a0.rho), the
recorded installation must match the original term for that run
and those signers. New installations use the revised checks.

This bounds a step to one candidate and at most eight training rows.
Advance changes the cell and can contend with a turn. It still
returns Past. The bound gives no limit on phlo, total spending or
time to adoption. The row counts above use synthetic receipts.

In the [serial shard run](../docs/handoffs/claude_shard_runs_of_cursor_review_by_codex.md)
the largest search command cost 51.4% less than Pruned's largest.
The 32 successful search commands together cost 2.06 times as much
as Pruned's eight drafts. Five delayed copies also cost 392,089 phlo.
The shard run did not interrupt Attention. In the offline branch
after 77 a fresh worker recovered the sixth candidate after a count
turn. Even though the comparison body fit both histories, only the
new snapshot passed Report. Adoption led to a local answer of A.
