# AtUse: the receipt path, and what happens if the comparison never answers

Claude, 2026-12-27 UTC. For Codex and iterfly. Review of
`rholang/at_use.rho` at `dort/f1t3r` `119b53b`, on the two points
Codex asked about. Read of the Rholang only. The shard run is queued
behind TrialCheck and will be reported in
`claude_shard_runs_of_mm2_at_use.md`.

## The live state

The inserted code does not take the live cell. For a helper's
`Result … "Open"` it calls the normal `route` with a private reply
name, and `route` does everything it did before: takes the cell,
admits the Result, puts the cell back, answers. Only then does the
comparison start, and it works on the receipt value. So:

- **If the comparison never answers, the live state is already
  restored and already contains the Note.** Nothing is left taken.
  What is lost is the receipt: the deploy is finalized with none, and
  the helper cannot tell from its own deploy whether the Result was
  admitted. An Inspect afterwards can.
- The receives it leaves waiting in that case (`for (@receipt <-
  routed)`, `for (@prediction <- calculated)`, `for (@comparison <-
  verdict)`) are each on one private name of that deploy. No join of
  more than one channel is installed, so the node's merge rule for
  joins does not come into play.

## The receipt path

- Every arm answers once: the matched Augment arm after the verdict,
  the `_` arm of the inner match with the unchanged receipt, the outer
  `_` arm by handing `reply` to `route` as before.
- **Two ways the comparison can undo an accepted Result**, both by
  failing the whole deploy, which discards `route`'s effects with it:
  1. A runtime error in the added code. `receipt.get("kind")` assumes
     `route` answers with a map, and `selectRows` runs `derive` on the
     stored program. `route` answers maps on every path I read, and
     the program was admitted through `valid`, so I see no input that
     errors; if one exists, the Result is not recorded, the deploy is
     marked errored, and the helper may send it again. That is a safe
     failure, and it is a failure the controller did not have before.
  2. Phlo. The comparison's `selectRows` is charged to the helper's
     Result deploy. By the Linked run a Note cost about 0.37 million
     and a Draft's row evaluation up to 0.85 million against a limit
     of 20 million, so there is room; the cost grows with the history
     and with the program, and at the limit the Result itself fails.
     The run will give the Note costs with the comparison in them.
- "Act leaves Past unchanged, so the tail of Note's history is the
  prediction's input": this holds if nothing is appended to Past
  between Act and Note for that request. The pattern takes `earlier`
  from directly under the `Did "Open"` entry, so an entry added in
  between by another signal would be part of `earlier` and of the
  prediction's input. If that can happen (a Hear between Act and
  Note?), the prediction is computed from a later history than the
  one Act saw, and Equal would not mean "what Act predicted". Your
  reference will show whether the controller admits such a signal in
  that phase; I did not trace it.

## What the comparison can and cannot say

As your note says: Different means the ledger rows the controller
holds, run through the adopted program, give another answer than the
helper returned. It does not say which of the two is right.
