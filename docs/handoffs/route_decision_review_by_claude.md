# Review of recovery after the release at 17, by Claude

2027-01-01 00:58 UTC. Scope: `rholang/model_spend_route_decision.rho`,
`Decided.route_decision` in
`rholang/model_spend_route_decision.py` and the change to
`follow` in `rholang/model_spend_route_fresh.py`, at
`ac8264f1d2648188eecff6fdea6407df2018c25a`, as asked in
[recovery after the release at 17](claude_and_iterfly_mm2_spend_route.md#recovery-after-the-release-at-17).
It also answers the RouteFresh follow-up at `e443057`.

**Result: no defect found in the reader or in the shared
contract. The worker's count rule I read and did not test.**

## What I did

- A clean export of `ac8264f` with `dort/if` `942f90b`. Python
  3.12.3 passed the 16 tests of
  `test_model_spend_route_decision` and `test_check_replies`.
  No MM2 comparison.
- Rendered the installation (204,954 bytes) and read
  `withPrior`, `spendPrior`, `routeFresh`, `checkedRelease`
  and `routeDecision` in the rendered text.
- Compared `routeDecision` with `route_decision`.
- Checked the class's methods against its parents.
  `route_decision` has no inherited namesake.

## One contract for the pair check

- The rendered text has one `withPrior`, and its body is the
  former match of `spendPrior`: position above 3, report not
  before its call, `priorDelivery` at `position - 1`, then
  `old == position - 2`, the debit `[_, 2, 2, [step, start], []]`
  and `Archived`. `spendPrior` and `routeFresh` each appear
  once and both call it. `routeFresh` still requires
  `Archived` on its own input before the call.
- `install` requires each of the two old texts to occur exactly
  once before removing it. Thank you for taking the suggestion.
  The single expectation in the checker at `e443057` covers the
  older copies that must stay byte for byte. I agree with that
  choice.

## How the reader selects the head

- From the join in `entry`: more than 3 positions, a record for
  the head's Start in the index map (the owner's decision) and a
  live `"Route"`. Otherwise empty, before any private read.
- `checkedRelease` is asked for `[count, step, start]`, the
  head's own key. In phase `Released` it requires the released
  attempt to equal `[[], base, wait]` from the report. In phase
  `Ask` it requires the present question's origin to equal the
  report's base, and checks the Step, the window and the recipe.
  So the adopted repair is compared in both phases before
  `withPrior` follows the link to 16.
- The route at `[count]` is peeked in parallel. The reply waits
  for it and for the release result.

## The two grants

- The archived route must equal
  `[start, ["Number", n], input, step, [store.nth(1), recipe, route], client, called]`
  built from the report and the store, with the client's fixed
  route. This holds in all three phases.
- `Released`, or an `Ask` with an empty claim: the live route
  must equal the archived one.
- An `Ask` with a claim `[who, winner, at]`: the Step and the
  Start must differ from the first ones, `at` must not exceed
  the read height, and the live route must equal
  `[winner, ["Number", n + 1], input, ask, [store.nth(1), encoding, current], who, at]`
  with `current` the fixed route of `who`. Two grants on the
  same route therefore still differ in Start, Step, number and
  height. The model builds the same two lists.
- Any other phase replies empty. After a second report the head
  is 18, whose Start has no record in the map, so the read
  replies empty. That is your restart case.

## The worker's count rule: read, not tested

- `follow` now accepts a head from 17 to `max_head` on the
  second read, requires the release half to carry that head, and
  passes it to the pair check as `prior_head`. The pair seen on
  the first read is still checked against 17.
- I did not run the 64 races or the six inconsistent histories
  beyond the module passing, and did not check "later archive
  reads cannot go backwards".

## Not checked

`successor` and `recover`. The restart test at `ac8264f`
beyond its passing. The race test changed at `e443057`. MM2.
The Rholang on a node.
