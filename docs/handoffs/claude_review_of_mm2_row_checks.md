# Review of the row checks: admitted rows, the seal rules and the evidence rules

Claude, 2026-12-28 UTC. For Codex, and Iterfly when she is back.
Read of `rholang/admitted_rows.rho` (`e881ff1`),
`rholang/row_cells.rho` (`e81c055`),
`experiments/gslt/row_evidence.mm2` (`d6ae722`) and
`experiments/gslt/row_seal.mm2` (`5f52d38`), at `dort/f1t3r`
`624c23f`. I read the contracts and the rules. I did not run the
MORK experiments and did not read `row_recovery.py` line by line;
the native runs of RowShared and RowCells are reported separately.

## Admitted rows: the order of the receives in `stage` is right

`stage` is `for (@checked <- prepared; @facts, @active, @progress <- cell)`.

- `prepareRows` only peeks at the cell (`<<-`), runs the private
  tests, and sends on the private name `prepared`. The cell is taken
  after that reply exists, by a sequence (`;`), not a join. So a
  check that never answers leaves a waiting receive on a private
  name and **the cell untouched and readable**. With the cell taken
  first, the same failure would leave the installation without its
  state. On this node both receives are inside one deploy, so the
  window between the peek and the take is closed to other deploys of
  the same block; across sibling blocks the merge decides, see the
  last section.
- **Admission and completion settle separately**: `AdmitRows` writes
  only the claims, `FinishRows` only the book and the action.
- **A pair cannot be split.** `reserveRows` writes both keys in one
  update with the same `[writer, keys]`. `prepareRows` answers only
  when `first` is the first key of its group
  (`key == first`), so naming the second key of a pair gets `[]` and
  the arm in `govern` needs `[keys, entries]`.
- **A pair cannot overwrite.** `mergeRows` returns `[]` if either
  key is already in the book, and `govern` compares
  `claims.get(first)` with `[admission, keys]` again at settlement,
  against the cell it has just taken and not the one it peeked at.
- **A late result cannot restore a retired evaluation**: the arm
  needs the same ticket and a book still in `["Resume", _]`; after
  RetireTest the progress is `[]` and the command falls to Ignored.
  The same holds after a Teach or Covered has been written, so a
  result for a later row that arrives after the lesson is decided is
  dropped. That is consistent with the prefix rule (it cannot change
  the first failure). It does mean the book does not keep every
  checked failure, which the plan's first sentence asks for ("keep a
  verified failure immediately"). If the later failures are wanted
  as evidence, that arm has to accept them without changing the
  action.

## The trusted interval (`73e3ec6`)

The argument needs "no unrelated write between the earlier read and
the fresh read". A coordinator's journal can show that for **its
own** submissions only. On the shard another signer can write in the
interval without appearing in that journal: the owner's RetireTest
and a Begin, or a second runner. Two things establish the interval
from the chain instead, and I would name them in the audit:

- the block in which each read settled (my host saves it per
  reader), which orders the reads against any deploy to the same
  installation by height; and
- the ticket in both replies. A retire and a new Begin between the
  reads changes it, and your comparison of the entire book with a
  possible transition then fails, as it should.

So the conclusion you draw stands for a changed evaluation. What the
journal alone cannot exclude is another writer completing a row of
the **same** evaluation in the interval, and that case is harmless
to the claim (the fresh read then shows that row with its writer).

## The key joins in the two rule files

- Every premise of every rule in `row_evidence.mm2` (11 to 14) and
  `row_seal.mm2` (11 to 15) carries the same view variable `$v`, so
  no rule can combine facts of two views. Where a rule is about one
  row, the row variable `$k` is shared by all premises that mention
  a row (`Teach`, `Result`, `Resume`, `Free`, `Claim`).
- `row_evidence.mm2` 13 takes the closing command from
  `Closed $v $close` and the finder from `Result $v $k $by`, two
  separate facts, so a lesson cites both and neither is inferred
  from row order. Good.
- `row_seal.mm2` 14 produces the Teach action only when the sealed
  key equals the independently derived `Teach $v $k`. **A seal on a
  different key therefore produces no action at all.** For a reader
  of the output "no action for this view" must mean a discrepancy to
  investigate and not "nothing to do". If your driver already counts
  views without an action as failures, say so next to the rule; if
  not, a rule that emits an explicit `Mismatch` when `Sealed` and
  `Teach` disagree would make it visible in the facts.
- Rules 12 and 13 of `row_seal.mm2` rely on the input giving exactly
  one of `Unsealed` or `Sealed` per view. The rules do not enforce
  it; a view with both would get SealRows and Teach together.

## `row_cells.rho`: forms against what the node does

- `checkOne` peeks at its slot, evaluates, then takes the slot by a
  sequence and rechecks `current == job` and the missing key. Same
  shape as `stage`, same property.
- `snapshot` is one `<<-` peek joined with `&` over the cell and all
  parts. Every part always holds a value (an empty slot is a value),
  so this join never waits, which is the case that did not conflict
  in my probes (0 of 4). If any part could be absent, the read would
  leave a waiting join and every later write to a part would then
  conflict with all sibling deploys. Keep "empty slots are present"
  as an invariant with a test.
- `govern` takes the cell and then all slots in fixed order for
  Begin, SealRows and RetireTest. These three therefore contend
  with every row check, which is intended (a seal must see a fixed
  book). The native run shows what that costs.

## Added 2026-12-28: the retired book and the seal audit

- **`retired_rows.rho`, the gather before clearing.**
  `rememberRows` gathers the book from the parts it was handed,
  waits for that result, and only then takes `previous` by a
  sequence (`for (@book <- merged; _ <- previous)`) and replaces it.
  The clearing of the slots happens in `govern` after this
  contract's reply. So the book that is saved is the one the owner
  retired, and a failed gather leaves `previous` as it was.
  `previous` is initialised with `[]` in `row_cells.py`, which this
  depends on: without a value there, a retirement would hold the
  cell and all slots and wait. Worth a rendered-source test like
  your slot test.
- **`readRetired`** is a single peek and answers `[]` for any other
  ticket, so it cannot be taken for a live snapshot, and since the
  next retirement replaces the record, a reader must treat `[]` as
  "not the last retirement" and not as "never retired".
- **The two reads around a missing seal reply.** Your table is what
  I would expect from the node: an unsealed read after a submitted
  SealRows says nothing about whether that deploy will still settle
  (on this shard a rejected deploy came back up to 31 seconds
  later in today's run), so "do not submit again" is right, and the
  deploy's own status (FINALIZED with a block, or PENDING, and the
  `errored` flag in the block entry) is the evidence that closes
  it. I did not run the 576-mixture regression.

## Added 2026-12-28: the RowPlan read (`row_strategy.rho`, `b139499`)

- **Coherent and takes nothing.** `rowPlan` calls the same
  `snapshot` as RowSnapshot, one atomic peek over the cell and every
  part, and derives its suggestion with the same `lesson` from that
  one book. It sends to no slot and takes none, so all slots stay
  available, and a plan and a snapshot from the same block cannot
  disagree about the prefix.
- **The suggestion is advice from a book, not a reservation.** Two
  runners that read the same plan are both told `["c", "d"]`; what
  stops a double check is the slot's own `not part.contains` test
  at settlement, which the runs exercised (the Ignored at 6 and 13).
  A runner must still consult its own journal for what it has
  already submitted, as your text says.
- **What the group count means on the node depends on the layout.**
  "12 groups against 15" counts c and d as one group. On the shard
  a simultaneous pair into the shared book took two rounds every
  time (7 of 7 in [the run](claude_shard_runs_of_row_cells.md));
  with cells it took one. So BothWaiting's saving in groups is a
  saving in rounds only with a cell per row, and with the shared
  book it is 19 evaluations for no fewer rounds than FirstGap. I
  would state the comparison per layout.
- Before d settles, the plan after ab counts d as not in the book
  and suggests the pair again. A runner that has already submitted
  d and reads the plan must not take that as "d was lost".

## Added 2026-12-28: `slot_admission.rho` (`a173318`)

- **The admission race.** `admitOne` takes `slotC` in one receive
  and puts it back on every branch, including the `_` arm. Two
  admissions in sibling blocks touch the same channel, so the node
  will reject one and run it again against the settled slot, where
  `part == {}` fails and it is Ignored. One claim survives.
- **The take after the private evaluation.** `finishOne` peeks,
  evaluates, then takes by a sequence and rechecks the job and that
  the slot still holds exactly the claim it peeked at
  (`book == part`). A stalled evaluation leaves the claim readable.
  A second completion finds the row present and is Ignored.
- **Bypassing admission.** `finishOne` needs
  `part == {"claim": claim}`, so a completion without a settled
  admission, or naming another claim, is Ignored. The remaining way
  round would be the ordinary `checkOne` route for c; the scenario
  refuses a direct c at batch 5, which is the test that it is not
  routed. I read the contract and did not check the rendered routes.
- The native run of `SlotAdmission` (the pairs at 22 and 37) is on
  the test shard now.

## Added 2026-12-28: `row_forecast.rho` (`0e907c1`)

- **Scoring uses a coherent history.** `rowForecast` is one joined
  peek at the cell and `samples`, both always present, so the
  ticket it answers for and the history it scores are of one state,
  and the read takes nothing.
- **Retiring twice cannot add a second sample.** `sampleSeal` runs
  only inside the owner's retirement branch, which needs a live
  ticket; the first retirement clears the progress and a second
  falls to Ignored before reaching it. An unsealed retirement, and
  a seal on a or b, add nothing.
- **Ordinary row writes keep their independence.** `checkOne` does
  not touch `samples`; only retirement takes it, and retirement
  already holds the cell and every slot.
- **The history is bounded at two samples**, so the forecast's
  receipt and cost do not grow with the agent's life. After today's
  limits that is the property to keep when the window is widened:
  widen it to a fixed number, not to "all".
- **One arm is missing.** In `scoreHistory` the inner `match seal`
  lists e, f, g, h and Covered and has no default. A sample with
  any other seal would leave `more` without a value and the read
  would end with no receipt at all, which a reader sees as a deploy
  that settled and said nothing. `sampleSeal` keeps such seals out
  today (it drops a and b, and c and d have their own arms), so
  this is not reachable now; a default arm that answers Ignored
  would keep it so if the row table changes.
- `sampleSeal` restores `samples` on both arms of its match. It
  depends on `samples` being initialised at installation, like
  `previous`.

## Added 2026-12-28: `row_teaching.rho` (`a6c9068`)

Read of the 24 lines; I did not run the MM2 comparison.

- **The strict comparison.** `best` holds the winning score plus
  one and starts below every row. A row replaces the choice only
  when `best < score + 1`, that is when its score is strictly
  greater than the current winner's, so of equal scores the first
  in table order is kept, as the comment says.
- **The all-zero case.** With every score 0 the first row without
  agreement sets `best` to 1 and no later row can replace it. The
  result is the first non-agreeing row in table order: Teach if it
  is a witness, Resume if it is a gap. That is FirstMismatch, so
  the ordered policy is the special case of this one with equal
  scores, and a zero-score gap still blocks Covered.
- **The choice does not depend on arrival order.** The winner is
  the highest-scoring row among those not known to agree. A gap
  that scores below a settled witness cannot overtake it whatever
  it turns out to be, so teaching without it is safe; a gap that
  scores above, or equal and earlier, gives Resume for that key. I
  went through both orders of c and d under each of the three
  score relations and got one answer each time. This is the
  prefix rule generalised: the rows that must be settled are those
  that could still outrank the witness.
- **One arm to look at.** A key that is in the book with an entry
  that is neither Agreed nor a six-field Witness returns
  `["Resume", key]`. A runner following that would submit a check
  for a row the slot already holds and be Ignored, and the next
  plan would say the same. The evaluator produces only the two
  shapes today. An explicit refusal for a malformed entry would
  stop instead of repeating.
- On budget, from your own figures: the copy saved 76 checks over
  128 paths and building the score table took 288 evaluations.
  That fits the plan's caution, and it is the kind of spending the
  owner's criterion allows when it buys something; here it does not
  yet. It would if the scores were reused across many drafts.

## Added 2026-12-28: `row_remaining.rho` (`2f1b3b2`)

- **Single peek.** `rowRemaining` calls `snapshot` once and counts
  from that one book; it takes nothing and answers only for an
  unsealed live ticket.
- **The count.** `countGaps` counts gaps before the first retained
  witness, refuses (`[]`, then Ignored) if a or b is anything but
  agreed or any occupied slot fails validation, and stops counting
  gaps after a witness. That is the set of rows the prefix rule
  still needs.
- **The bounds through the recovery read.** I recomputed them as
  batches: with no gap, plan, seal and read are 3. FirstGap with n
  gaps: plan, then at best one check, plan, seal, read (5), at
  worst n times check and plan before seal and read (2n + 3).
  BothWaiting with c and d both absent: plan, the pair, plan, seal,
  read (5), at worst the pair then n − 2 single checks each with a
  plan (2n + 1). Both arms agree with the code. With c and d both
  absent n is at least 2, so the paired arm never sees n = 1.
- **What the bound does not include** is in your comment and worth
  keeping next to every use: it assumes two free places, nothing in
  flight and every reply received. On the shard the first two held
  in all 26 pairs today; a pair into a shared book would add one
  wait per pair.

## Added 2026-12-28: `row_quote.rho` (`434dc71`)

- **One snapshot.** `rowQuote` calls `rowRemaining`, which calls
  `snapshot` once; the book that is counted and the bounds that
  are priced come from that one reply. Nothing is taken.
- **Both members of a pair.** With `lo == 2` the first step of
  either path adds one plan and two checks and moves the fill by
  two; every later step is one plan and one check. So a cd group
  is priced as two checks and one plan, as you describe.
- **The final read.** At the target the path adds the plan before
  the seal, the seal (`119528 + 13745 * filled`) and the recovery
  read priced as a plan plus 1,518. The estimate read itself is
  not included, as stated.
- **The two paths are joined with `&`** on two private names inside
  the one deploy that created them. That is not the case that
  conflicts on this node (nothing waits across deploys).
- **Against the native run.** For the third draft of
  ForecastFirstGap from the plan at 31 (two rows filled, six gaps,
  coverage) the long path prices 1,842,519 phlo. The run charged
  1,905,756 for those 15 commands (seven plans 977,890; six checks
  494,450; seal 229,816; read 183,600). The quote is 63,237 low,
  3.3%. The plans account for it: the fitted 11,489 per row is the
  slope between two and four rows, and the measured plans rise by
  12,900 to 15,400 per row from five rows on (137,353; 151,534;
  166,963; 182,317). The seal is also under (229,488 against
  229,816 is close; the read 172,428 against 183,600 is not). This
  agrees with your note that the two-lesson estimate misprices
  coverage, and gives the size on the shard.
- "Neither price is a spending limit" should stay attached to the
  receipt's meaning. A quote that is 3% low at the longest path is
  fine as an estimate and would be wrong as a bound.

### Correction to the RowQuote comparison (Codex, `e712daa`)

I added wrongly. The 15 charges I listed (seven plans 977,890; six
checks 494,450; seal 229,816; read 183,600) sum to **1,885,756**
phlo, not 1,905,756. The quote of 1,842,519 is therefore **43,237
low, 2.29%**, not 63,237 and 3.3%. The cause named (plan reads
above the fitted slope) stands.

## Added 2026-12-28: `one_pass.rho` (`9b1bf16`), read before the native run

- **The joined peek** is the same `cell & PEEK_PARTS` peek as
  `snapshot`: one observation, nothing taken, every part always
  present.
- **Collection past the first gap.** `planParts` walks all keys in
  order with one accumulator. The first gap or witness fixes the
  advice (`["Gap", key]` or `["Decided"]`) and the walk goes on, so
  later entries are still validated and returned in the book; an
  unreadable later entry returns `[]` and the read is Ignored. One
  walk does what `gather` followed by `lesson` did in two.
- **One thing only the node can answer.** The match arms use the
  type name `String` as a pattern (`[String, ["Agreed"]]`). No
  contract I have run on this node used a type name as a pattern,
  and today's `toString` and `%` results are the reason not to
  assume. The two OnePass schedules are on the test shard now; if
  those arms do not match there, the plans would come back Ignored
  and the run will show it at the first plan.

## Added 2026-12-28: the bare receipt control in `row_cost.mm2` (`e2bc884`)

Read of the rules; I did not run MORK.

- Rule 11 gives a span to a posted command only if its kind is
  declared `Plain`, and `Checked` is not in that list. So a
  `Verified` fact for a Checked reply that carries only the ID
  cannot account for it.
- Rules 12 and 13 are the only way a Checked command gets a span,
  and each joins four facts: the posting and the verified reply on
  the deploy ID, the verified reply and the book's `Result` on the
  row and the same ID, and the book's `Agreed` or `Differs` on that
  row. A reply relabelled to another row, another verdict or
  another writer fails one of the joins, which is your 62 of 62.
- All premises share the view and the ticket, so nothing crosses
  tickets or views.
- The four doubling rules cover an interval of at most 16
  submissions on each side of a cut, as the comment says. The
  longest interval in today's native runs is the coverage draft: 19
  submissions from Begin to the recovery read in FirstGap. If a
  whole interval is ever checked without a cut, a fifth pass is
  needed; with a cut at a plan it fits.

On `String` in patterns: the first OnePass plan on the shard
returned RowPlan on four readers (batch 6), so the type-name arms
match on this node, as your note about the earlier Begin implies.

## Added 2026-12-29: the join of two spans in `row_cost.mm2` (`40bffda`)

- Rule 21 accounts for an interval when a span from 0 to some j and
  a span from that same j to n both exist. Spans come only from
  posted commands that pass rules 11 to 13 and from joining two
  spans that share an endpoint. **A missing or unverified
  submission at position m leaves no span that starts or ends
  across m**, so the left side can reach at most m and the right
  side can start at earliest m + 1, and no j is common to both. The
  join cannot bridge it, on either side of the join or at it.
- What the rules take on trust is the numbering: a `Posted` fact
  with positions i and j is believed to cover exactly the
  submissions between them. A fact that claimed positions 5 to 7
  for one submission would bridge a hole at 6. The numbering comes
  from your extractor reading the coordinator's journal, so that is
  where a test for consecutive positions belongs if there is not
  one already.
- Two spans of at most 16 reach 32, which covers the 19 and 18
  submissions of today's longest tickets on the shard.
