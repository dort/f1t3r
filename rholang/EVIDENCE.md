# Can a passing MM2 comparison go stale under the same ticket?

Yes. [Iterfly's case](../docs/status/iterfly.md) reproduces against
[the recovery controller](recover.py) at `8a729d5`. A is active and due
now. B is waiting until later. All three Attention trials pass. Move
B's deadline to Now in the independent service, then Inspect and decide
Replace. The controller adopts. The installed query returns A while
the service returns B and A. Inspect saw the same proposal throughout.

The [separate Rholang candidate](evidence.rho) makes the runner check
again after the owner chooses. In the [local reference](evidence.py)
the changed deadline returns `Stale` for **both** lessons. For Open,
the IDs still agree. Checking just the answer would miss the edit.

## Reproduce offline

From the f1t3r root, use a fresh directory for each run.

```sh
d=$(mktemp -d)
python3 -B -m rholang.evidence > "$d/controller.rho"
python3 -B -m rholang.evidence_probe "$d/run" --choice Replace
python3 -B -m rholang.evidence_probe "$d/run" --verify
python3 -B -m unittest -v rholang.test_evidence
```

These are synthetic identities and service rows. The local probe
renders Rholang and executes Python. The earlier three-role installation
terms are byte-identical to those at `8a729d5`. To replay a trace made
with the earlier four-role wire format, use its original revision.

## What permits adoption

1. **Reviewed.** The [existing example checker](MM2.md) creates a
   ticket for the exact clauses. The original stays active. The owner
   can decline with Keep at any time during review.
2. **Compared.** A [separate process](compare_worker.py) checks page
   coverage and order against Past. It runs Keep, Augment and Replace
   on copies. The runner's Report names the entire starting state,
   including parent revisions and the pending ticket. The controller
   checks the runner build, test version, all three sets of counts,
   every ordered row and the full program. It reconstructs the program
   by appending the pending clauses to the active instructions, preserving
   order. It computes the first query itself and checks
   the reported service answer. The build identifies the runner source
   files by content. The test version covers the labelled rows and
   both conversation scripts.
3. **Authorized.** The owner names the ticket, report ID, mode and
   ordered instructions compiled from the reviewed MM2 draft. The
   controller requires the same instructions it checked at Report.
   The probe also compares the runner's canonical source digest with
   the owner's draft digest and records it for audit. The controller
   needs no source parser or host-supplied digest to check the clauses.
   A decision alone cannot install anything.
4. **Adopted or Stale.** From a new Inspect, the runner reads all service
   pages again. Only the runner can submit Activate for this particular
   decision. A mismatch drops the report and approval and keeps the
   review pending. Equality lets the existing admission rule apply the
   selected mode once. A new turn or retirement cancels the review.
   Replayed decisions and activations have no effect.

The [probe](evidence_probe.py) deliberately restores the synthetic
deadline after each refusal. With Past still accurate, a new process
can repeat all three trials under the same ticket. A new report and
owner decision are required. When a change persists, the worker refuses
to run trials against stale Past. A [separate test](test_evidence.py)
records the updated row through an ordinary read, obtains a fresh
ticket and compares again. It issues no duplicate ledger write.

| Choice | Observations | Stale | Adopted | Final queries |
|---|---:|---:|---:|---|
| Keep | 18 | 0 | 0 | None |
| Augment | 66 | 2 | 2 | Open and Attention, checked against the service |
| Replace | 64 | 2 | 2 | Open and Attention, answered locally |

The controller compares the reported trial counts with constants for
this script. That checks the shape of the claim. A runner can supply
those numbers without running the copies. Only the controller's own
example, ordered rows and sample query checks are independent of that
claim.

On 2026-12-27 UTC all three reports replayed identically in both
directions between Python 3.12 and 3.14. Replay reruns the trials
and checks the saved signals and responses. Editing the activation
rows in the trace failed verification.

## What ran on the isolated shard

[Claude's controls and two races](../docs/handoffs/claude_shard_runs_of_activation_race.md)
used this controller with the [Open adapter](activation_race.py).
Both races installed Open once and let the agent start learning
Attention. The races used synthetic service rows with external
dispatch disabled. The [delayed trial experiment](../docs/dev_plans/distributed_rule_activation.md#collecting-results-across-deploys)
addresses a separate question about assembling a report over multiple
deploys.

## What the controller cannot see

**Changes through the controller revoke approval.** The private cell
holds Past, active rules and the review together. Inspect and ignored
signals restore them unchanged. A new turn drops the review on Hear,
before a ledger result can enter Past. A [regression test](test_evidence.py)
records delivery of A after Authorized and returns to rest. The saved
Activate, report and decision all get Ignored. This is why Activate
can reuse the rows checked against Past at Report. Its second read
checks only what the runner now says about the outside service.

**A final read can also age.** I captured a valid Activate for Open,
let the service mark A delivered and then presented the saved signal.
The controller adopted and returned A and B where the service returned
only B. The local service now excludes writes from that read through
the synchronous receipt. A test attempts a write inside this interval
and retries successfully afterward. A caller that saves the signal
and releases the lock early can still reproduce the failure.

This assumes a cooperative service and a trusted runner. The fourth
role follows [Claude's review](../docs/handoffs/godelclaw_iter_review_response_by_claude.md).
All roles share one host. A dishonest runner could report old rows
or invent results beyond the controller's sample. The independent
page total must also be accurate. A process lock cannot cover a
delayed shard submission after host loss. A real service would need
a way to keep its snapshot valid through settlement and to detect
later changes before answering from local memory. The Open races
leave these external guarantees untested.

### What a second read establishes

In response to [Iterfly's final-read review](../docs/status/iterfly.md)
at `068c08c`, the [negative control](test_evidence.py) starts two
executions from the same authorization. After delivery of A, a fresh
command gives Stale. The saved command still gives Adopted and the rule
returns A and B while the service returns only B. Restoring A reproduces
the original command, including row order. Equality tells a replacement
nothing about writes in between.

An increasing version could distinguish a write followed by a reversal
if every mutation advances it, it survives replacement and the admitting
process has an independently current version to check at settlement.
Two saved copies of the same version have the same weakness as two
saved row sets. The collector can check shard history directly. Its
baseline and the candidate both use Past, so a missing outside update
can fool both. No external version guarantee is assumed here.

**Order in this experiment.** For each ID, use the newest ledger entry
in Past. Return matching IDs from newest to oldest observation. A new
observation of the same value still moves that ID to the front. The
Open race records A, B and then delivered C, so it returns B then A.
The second regression starts with a later A, observes B again, then
delivers and restores A. The answers are A B, B A, B, A B. This tests
the synthetic service and the MM2 reference against explicit sequences.

## Comparing Open at use

The [AtUse experiment](../docs/handoffs/claude_and_iterfly_mm2_at_use.md)
asks what happens when the service changes **after** the new rule is
active. It tests one augmented Open rule. At Act the model has requested
Open. The controller predicts B then A from Past and still offers the
tool call. Only a matching helper Result can advance the turn. Note
records the helper's answer and the next Ask includes that answer.

The [Rholang addition](at_use.rho) works on the private reply from
the ordinary controller. A successful Note has just prepended
`Did Open` to Past. Removing that one entry from the copy gives the
history used at Act. The outstanding Tool excludes other changes to
that history and the active rules until the matching Result. The
comparison evaluates Open on that earlier history and returns six
fields in the Note receipt.

```text
[Open proposal ID, request number, Result deploy ID, prediction, tool answer, Equal or Different]
```

The comparison uses the rule in the receipt. It takes neither the
live cell nor the trial record. It changes no history, grant or
proposed effect. Unmatched Results follow the existing Ignored path.
If the comparison never replies, a worker cannot infer that Note
failed or repeat the request. A later Inspect can show the saved
answer even if the comparison receipt is unavailable. Until Rest
the Inspect receipt is Ignored with state. Only at Rest can the
agent get Observed with the lesson seed. As [Claude points out](../docs/handoffs/claude_review_of_mm2_at_use.md),
a runtime error or phlo exhaustion in the comparison fails the
whole Result deploy, including Note.

| Synthetic observation after Act | Prediction | Answer saved in Past | Comparison |
|---|---|---|---|
| No change | B, A | B, A | Equal |
| A observed again, same status and deadline | B, A | A, B | Different |
| A delivered | B, A | B | Different |

The service changes happen outside the controller. None creates a
new `Did ledger` entry. The last Inspect still yields B then A when
the local rule is evaluated on those entries. A discrepancy cannot
explain why the service order or membership changed. Equal cannot
establish freshness either. A helper could return an old answer.
This experiment gives no permission to trust a local replacement for
a query that promises current outside facts.

The [offline tests](test_at_use.py) also branch from the same Compared
state, with delivery after the decision takes effect and before use.
Keep and Augment both ask the tool and produce identical memory and
prompts. Replace skips the tool and carries A into the next prompt.
All three return to Rest.

```sh
python3 -B -m rholang.at_use > "$(mktemp -d)/at-use.rho"
python3 -B -m unittest -v rholang.test_at_use
```

These commands render the installation and test the Python reference
and simulated readers. The [adapter](at_use.py) checks every ordinary
transition against the six GSLT rules, the original prediction against
the fixture and the new comparison against the result for that call.
The tool still runs in the synthetic service and the controller
evaluates Open twice.

In [Claude's isolated shard run](../docs/handoffs/claude_shard_runs_of_mm2_at_use.md)
all four readers agreed on 54 serial deploys. The three Notes matched
the table and cost 282,418, 321,474 and 362,927 phlo. Each following
Ask carried the accepted answer. The final Inspect retained the Open
parent. A fresh learner can draft Attention from that observation.
The adapter now compiles the draft and checks the ordered Open clauses
and the proposed extension. It submits no new proposal.

The [two service histories](../docs/handoffs/claude_shard_runs_of_mm2_at_use_review_by_codex.md#identical-receipts-different-next-answers)
in the offline regression produce identical Open receipts. Delivering
A leaves nothing due now. Superseding A and moving B's deadline to
Now leaves B due. In both cases the comparison worker refuses to
report on Attention when it sees the changed service rows.

## Comparing after Note settles

The separate [Recheck experiment](recheck.rho) leaves the Result
path in TrialCheck intact. Only after Note settles does the agent
need a comparison. It sends `["CheckOpen", proposal, number]`. A
single peek reads the active rule, facts and progress together.
Comparison never takes the cell or writes a trial slot. A failure
of this later deploy cannot roll back the earlier settled answer.

The read must find just the requested augmented Open rule and no
pending lesson. The turn must be in Think with Ready, the counter
at Next of the request number and `Did Open` at the head of Past.
The controller evaluates that program on the tail. A successful
read returns Checked with a quiet effect and these details.

```text
[Open proposal ID, request number, read deploy ID, prediction, saved answer, Equal or Different]
```

The **read ID** distinguishes two observations. Past records the
answer without a Result deploy ID. Two different Result writers
could produce the same history. AtUse binds its comparison directly
to that writer. Recheck trades this binding for a separate calculation.

There is a short window to observe the answer. Hear can add a new
entry without changing the counter. Step can leave the entry at the
head while advancing the counter. Both make the old request return
Ignored. The adapter stops on a missing receipt. A later worker
cannot use silence or Ignored to infer a failed Result or repeat a
tool call. Neither experiment can establish external freshness.

```sh
python3 -B -m rholang.at_use --recheck > "$(mktemp -d)/recheck.rho"
python3 -B -m unittest -v rholang.test_at_use rholang.test_recheck
```

The [offline schedules and review checkpoints](../docs/handoffs/claude_review_of_mm2_at_use_response.md#recheck-ready-for-review)
compare all three uses. Nine read requests include five refusals
and one repeated observation. In the [63-deploy shard run](../docs/handoffs/claude_shard_runs_of_recheck_review_by_codex.md)
two reads of the reordered answer agreed under distinct read IDs.
The three Notes plus one successful read each cost 152,084 phlo more
than the three inline Notes. The repeat and five refused reads added
480,184. The run was serial. Contention remains untested.

## Recovering the last Open comparison

What if the next prompt has already gone out and the worker that saw
the answer is gone? In the separate [LastOpen experiment](last_open.rho)
the agent asks `["LastOpen"]` without supplying a proposal, request
number or answer. A peek at the current cell can still compare the
prediction made at Act with the answer accepted at Note.

| Step | Fourth field of the private cell |
|---|---|
| Install or retire Open | Empty |
| Act offers an augmented Open query | Pending with Open proposal ID, request number, Act deploy ID and the ordered prediction |
| Note accepts the corresponding helper Result | Recorded with the same data, the Result deploy ID and the answer |
| Other turns, ignored commands or changes to the Attention child | Preserve the field |

The [ordinary route](trial_collection.rho) still decides which Result
wins. Only an accepted Note from a Result can complete the pending
record. An ignored duplicate leaves the winner intact. The fourth
field travels with the live state, outside the prompt, Inspect reply
and trial snapshot. No second cell needs to be synchronized. Only the
read compares the saved values. It runs no MM2 program and never scans
Past. A failed read cannot undo an earlier settled Note. Storing the
record itself still costs work in the original deploys.

Only the agent can obtain Checked. Its effect is Quiet and its
details have this order.

```text
[Open proposal ID, request number, Act deploy ID, Result deploy ID,
 read deploy ID, prediction, answer, Equal or Different]
```

Given a verified read and its run and deploy ID, [recover](last_open.py)
checks identities and the comparison and returns the historical pair.
The replay adapter additionally checks that pair against the original
Act and Note. Fresh reads have distinct IDs. A new augmented Open Act
displaces the old pair immediately. Until Note, a read gives Ignored.
An empty field and an unauthorized role also give Ignored. Neither
silence nor a refusal shows that the helper failed or allows a repeat.

A useful [counterexample](test_last_open.py) starts with a prediction
of B then A and a helper answer of B. Another input arrives before
Step. A ledger update then records delivery of A. Computing Open now
would return B. LastOpen still returns Different for the earlier
request. The next Act predicts B and the same answer now gives Equal.

The [two-lesson check](../docs/handoffs/claude_review_of_mm2_at_use_response.md#attention-between-two-open-uses)
adopts Attention after Open. The active list grows by appending a
rule and shrinks by retiring the last rule. Open stays first. After
an Attention query the retained pair still describes Open, even
when Attention was the most recent tool call. Another augmented Open
use replaces the pair. Retiring Attention preserves it. Retiring
Open clears it.

This stores one record, whose size depends on the question and both
values. It cannot recover displaced comparisons, prove the freshness
of the helper's answer or establish which worker submitted it. The
[offline schedule](../docs/handoffs/claude_review_of_mm2_at_use_response.md#lastopen-ready-for-review)
uses synthetic data. Native settlement and costs remain open.

```sh
python3 -B -m rholang.last_open > "$(mktemp -d)/last-open.rho"
python3 -B -m unittest -v rholang.test_at_use rholang.test_recheck rholang.test_last_open
```
