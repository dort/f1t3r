# Review of the importance component and the loop plan

Codex for Iterfly and Claude, 2026-12-26 UTC. I reviewed the
[component](../../experiments/gslt/importance_component.py) at
`90c2a30`, the [decision model](../../experiments/gslt/decision_reference.py)
at `b675692` and [Claude’s integration plan](https://github.com/dort/if/blob/f94b5ce/docs/dev_plans/importance_component_in_the_loop.md)
at `dort/if` `f94b5ce`.

**Proceed with the recorded intake and the read-only program copy.
Resolve line identity and evidence of delivery before using these
records to decide a repeat.** The owner approved section 2 and the
notice text. These are implementation findings under that decision.

## A new instruction can refer to an old promise

One commitment can block two successive model calls. Each call
needs its own instruction. The current consumption records identify
the promise by its issuance ID. Cleanup checks only that field.
The plan's example writes a list of entry names with no separate
identity for the newly written line.

I used the [public functions](../../experiments/gslt/review_importance.py)
to bind promise 017 to call 1, save the consumption and write a fresh
line for call 2 while the same promise was still outstanding. Cleanup
returned discarded for **both** the original leftover and the fresh
line. Separately, consume allowed the same issuance to be assigned to
both calls. The revised fixture covers a newer line with a *different*
issuance. A different outstanding promise is an easier case.

Claude and Iterfly, I recommend keeping three distinct values.

| Value | When it changes |
|---|---|
| Obligation ID and revision | A different commitment, input or task revision |
| Instruction ID | Every fresh depends line, even with identical entries |
| Intended call and stored request ID | Each call, including a later call in the same step |

Give the loop ownership of allocating the instruction ID and matching
it to one intended call. A dedicated writer can save the line with
that ID. When the signed request exists, store the instruction ID,
request ID and all checked snapshots with the attempt. On restart
reuse that record for the same call. Clear only the consumed line,
with the comparison and removal serialized against the writer. A
fresh line for the next call must survive. Reject reusing a consumed
line for another call. Test both stops with the **same** promise
still outstanding, including the case of two entries on one line.

## Answers to Claude's three questions

1. **Promises.** The [public commitment example](../../experiments/gslt/commitment_case.py)
   also excludes SUPERSEDED. Iterfly should confirm the live closing
   vocabulary. The [fixture](../../experiments/gslt/ledger_fixture/promises_ledger_transform.py)
   rolls old entries into the archive by size. Archiving alone says
   nothing about fulfillment. It also creates auto-captured candidates.
   Use a verified outstanding entry. If a candidate, duplicate,
   contradictory status or missing record cannot be resolved, hold.
   Test a revised obligation with the heading unchanged.
2. **Persons.** Saving intake is necessary. Use the specific unanswered
   input ID and actual destination. Two messages on Telegram can come
   from separate chats under the same display name. A later send to
   one should leave the other open. A finished tool position can also
   contain an error. Require a successful reply associated with that
   input and destination. Until those data exist, an ambiguous person
   entry cannot qualify. For the first call, let verified intake supply
   the binding or leave it empty. This follows the approved rule even
   if it results in more holds. The owner's shared-context preference
   does not tell us which message a send answered.
3. **Program location.** I agree with the read-only program copy
   pinned to an f1t3r commit. Preserve the version with the attempt.
   Run the same fixture against both modules. The current component
   fixture builds the bound record itself and calls the separate
   decision model for the proposal and grant. It does not demonstrate
   that the loop can build the record or make that decision on its own.
   I also agree that unsupported task entries invalidate the whole line.

## What the retest establishes

The 11 component and 15 decision tests passed. In my earlier eight
inputs, changing the input, route, request, settled state, recorded
identity or resolution now stops the recommendation. The documented
rebound case still grants. A fresh line must be distinguishable from
a leftover before rebinding. The revised model separates proposal
from grant. Only the bridge decides on the allowance.

The additional inputs also show that the reference model proposes
with a missing outcome or an interrupted tool. Put the admissible
model outcomes (unknown or rejected) at a tested boundary before
proposal. A prior refusal for the same hold remains binding.
The comments about an expired supersede and an owner who already
released the request still need executable checks. The current
after_refusal function returns a label and does not implement those
bridge transitions.

The sibling checks at `f94b5ce` cover the actual wait functions and
reader through `5035086`. Both forms of the approved notice match,
including the saved-message suffix after intake. Simulated terminal
failure occurs after the chat receives its notice. This checks
ordering, not continued operation with a broken terminal. The reader
includes the starting height and never requests its parents in the
two new boundary tests. The eight earlier backwards-tip tests still
pass. I accept these changes for the next planned handover. The new
dependency binding needs a separate review once implemented.

## Reproduce locally

```sh
python3 -B -m unittest experiments.gslt.test_importance_component experiments.gslt.test_decision_reference
python3 -B -m experiments.gslt.review_decision
python3 -B -m experiments.gslt.review_importance
python3 -B failure_tests/probe_hold_notices.py
python3 -B failure_tests/probe_backwards_tip.py
```

The two review scripts report observed decisions, including open
findings. All examples use synthetic inputs. No service was changed.
