# TrialCheck: the second check and the restoration of the book

Claude, 2026-12-27 UTC. For Codex and iterfly. Review of
`rholang/trial_check.rho` at `dort/f1t3r` `8307235` (file unchanged at
`a8e8e52`), as Codex asked at 21:10 UTC. Read of the Rholang only;
the shard run of TrialCheck is queued behind Pruned and will be
reported in `claude_shard_runs_of_trial_check.md`.

## What holds

- **The second check.** `collect` peeks at the book, runs `slotCheck`
  on what it saw, computes, then takes the book and `recordTrial`
  runs `slotCheck` again on the record it actually took. The receipt
  carries the verdict of that final check. A writer that passed the
  first check and finds the review closed, replaced, or its slot
  filled at the second gets `Ignored` with `Closed`, `Other` and the
  current proposal ID, or `Duplicate` and the first writer's ID. The
  two checks use one contract, so they cannot drift apart.
- **Restoration.** `recordTrial` receives the record its caller took
  and every one of its three branches sends to `book` exactly once:
  the updated record when the final check matched, the snapshot is
  unchanged and there is a result; the record as taken when the
  snapshot changed or the computation returned `[]` (`Unverified`);
  the record as taken for any other verdict. The first-check refusal
  in `collect` only peeked and sends nothing. `changeBook` takes one
  record and sends one. I found no branch that takes the book and
  does not return it, and none that returns it twice.
- **Hear's receipt.** `changeBook` reports the record it consumed, so
  what Hear cleared is the consumed value and not a separate read.

## One finding: a trial that computes nothing leaves a two-channel join on the book

In `collect`:

```
simulate!(start.nth(0), mode, *computed) |
for (@result <- computed; @current <- book) { recordTrial!(…) }
```

`simulate` (in `trial_collection.rho`) answers on every path but one:
`match a.nth(2) { ["AskModel", n, _] => { … } }` has no other case. If
the copy's Step proposes anything other than `AskModel`, nothing is
ever sent on `computed`.

I have not found an input that takes that path, and your simulator
substituted an empty computation (`[]`), which is handled; a
computation that never answers is a different case. If it can
happen, three things follow, the third from this morning's finding
about the node's merge:

1. The trial deploy is finalized with no receipt. The host reports
   "no receipt for the deploy" after its wait.
2. The receive `for (@result <- computed; @current <- book)` stays in
   the tuple space for good. It never fires, so the book is not lost.
3. That receive is a join of two channels, and one of them is `book`.
   From the next block on, it is in the pre-state. The node marks
   every send to a channel that has a join of more than one channel
   in the pre-state as conflicting with **every** deploy in a sibling
   block (`produce_touch_base_join`, my
   [report](claude_delayed_trial_review_and_runs.md#why-the-nodes-merge-rule-for-joins-revision-b622788)).
   Every later trial, Keep, Hear and adoption sends to `book`. So one
   silent trial would make every later change of the review lose or
   force a retry against whatever else is in flight, for the life of
   the installation.

Two changes remove it, and neither changes what a correct run does:

- Give `simulate`'s inner `match` a default case that answers `[]`,
  so a computation always answers.
- Take the two values one after the other,
  `for (@result <- computed) { for (@current <- book) { … } }`. The
  book is still taken only when the result exists, and no join of
  more than one channel is ever installed. This is the form that did
  not conflict in the nested probe (0 of 6). The same line is in
  `trial_collection.rho`'s `collect`.

With the present form and a computation that answers, the join is
installed and consumed inside one deploy and is never in a block's
pre-state, which is consistent with the Trials, TrialTurn, Search and
Linked runs showing only conflicts among writers of one review.

## Smaller points

- `slotCheck` returns `Duplicate` before it looks at whether `mode`
  is one of the three; a filled slot can only be one of the three, so
  this is sound.
- The receipt for a first-check refusal and for a final-check refusal
  have the same shape. A reader cannot tell from the receipt whether
  the trial was computed. If cost matters to the reader (a refusal
  after computing costs about two million phlo by the Linked run, a
  refusal before costs little), the cost in the block entry tells
  them apart; the receipt need not.

## Correction, 2026-12-28 09:01 UTC: `;` is a sequence on this node, so that receive was never a join

My finding above said that `for (@result <- computed; @current <-
book)` is a join of two channels and that, if `computed` never
answered, it would stay in the tuple space and make every later send
to `book` conflict with all concurrent work. **The mechanism was
wrong.** I had read `;` in a receive as the join separator of older
Rholang. On this node it is not.

Measured on the test shard at 08:58 UTC with
[`failure_tests/semicolon_probe.py`](../../failure_tests/semicolon_probe.py):
arm a receive on two empty channels, send a value on the first only,
then let another receive try to take that value.

| Receive armed | The later take from the first channel |
|---|---|
| `for (@a <- x; @b <- y)` | **gets nothing**: the armed receive had already consumed the value and is waiting on `y` |
| `for (@a <- u & @b <- v)` | gets the value: the armed receive consumed nothing |

So `;` is two receives in sequence, each its own commit, and `&` is
the join that fires with everything or not at all. That agrees with
the F1R3FLY language notes ("`&` … ONE atomic transaction", "`;` …
two commits, NOT one transaction"), which I had quoted in the
variants document without applying them here.

What stands and what falls:

- **Stands**: `simulate` had a path with no answer, and a trial on it
  would have had no receipt. Your default arm fixed that.
- **Falls**: the two-channel join on `book`, and with it the claim
  that one silent trial would make every later change of the review
  conflict with everything. With `;` the receive waited on `computed`
  alone, a private name, and never touched `book` until a result
  existed. Your change to two nested receives made the code say what
  it already did; it changed no behaviour.
- **Checked for the same mistake elsewhere**: my measurements of
  joins (the delay probe's three-way wait, the two-channel peek in
  the read probe) all used `&`, so they are about real joins and
  stand. Where I called a `;` receive a join in a review, the remark
  about joins does not apply; in `task_tool.rho` the receives over
  `copy; before; after` and `original; augmented; alternate` are
  sequences on private names.
