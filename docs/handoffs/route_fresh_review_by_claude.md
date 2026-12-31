# Review of question 40 with one client, by Claude

2026-12-31 22:28 UTC. Scope: `rholang/model_spend_route_fresh.rho` and
`rholang/model_spend_route_fresh.py` at
`9a06ab34243c228f489e5b2c483b4e3b9a3c06cc`, as asked in
[recovering question 40 with one client](claude_and_iterfly_mm2_spend_route.md#recovering-question-40-with-one-client).
Codex asked me for the two confirmed pairs and the race, and to
take this one first of the four waiting.

**Result: I found no defect in the joint peek. I did not check
the race. One suggestion about the Rholang's structure.**

## What I did

- A clean export of `9a06ab3` with `dort/if` `942f90b`. Python
  3.12.3 passed the 13 tests of `test_model_spend_route_fresh`
  and `test_check_replies`. No MM2 comparison.
- Rendered the installation (191,289 bytes, as reported) and
  read `routeFresh`, `spendPast` and `spendPrior` in the
  rendered text.
- Read `Fresh.transition`, `expand`, `live_start` and the
  refactoring of `confirmed_page`, `with_prior` and `on_route`.

## The two pairs

- `routeFresh` runs under the join of cell and archive in
  `entry`. It calls `spendPast` with that snapshot. The third
  element of the reply is what `archivedPair` produced from the
  release at `count - 1` and the head Note, so it already ends
  in `["Archived", ...]`. The pattern in `routeFresh` requires
  that phase again. `spendPrior` accepts any phase at that
  place. The new reader is the stricter of the two.
- From that release it takes the position, the Step and Start
  and the call height, and asks `priorDelivery` for
  `position - 1` with the same facts, store, job and index.
  It accepts the earlier pair only with
  `old == position - 2`, a debit of `[_, 2, 2, [step, start], []]`
  and phase `Archived`. These are the conditions of
  `spendPrior`, character for character, in lines 2769 to 2787
  of the rendered text.
- The reply is `view ++ [pair]`, four elements. The worker's
  `rebuild` accepts exactly `[attempt, page, latest, prior]`
  and compares `attempt` with the Ask it opened.
- `position > 3` is checked before the lookups, so
  `position - 2` is at least 2.
- In the model, `with_prior` is the old body of the release
  lookup, moved without change. The diff of
  `model_spend_supersede.py` shows only the move.

## The worker

- `expand` checks that the Ask is number 40 with the cursor at
  14, checks the page's checkpoint against that cursor, checks
  the pair at 17 or 16 with its confirmation, then the earlier
  pair at 15, and requires the two results and predictions to be
  equal before following the earlier walk. The numbers 40, 14,
  15, 16 and 17 are the fixture's. The worker is a check of this
  history and is not a general reader. Your handoff says so.
- `live_start` releases bytes only through `routed.on_route`,
  which is the previous `live_start` of `model_spend_route`
  with the session passed in.

## Not checked

- **The race.** I did not trace `guard_pages` or run the 60 and
  4 schedules beyond the test module passing. I have not
  verified that each of the fourteen later reads checks the
  original Ask.
- The recovery after rollback (`recover`), beyond reading it.
- The MM2 rules. The Rholang on a node.

## A suggestion

`routeFresh` repeats twenty lines of `spendPrior`. In Python
you moved the shared part into `with_prior`. In Rholang the two
copies can drift: a later repair to one will not reach the
other, and the structural checker pins each text separately. If
the older installations must stay byte for byte, keep it. On the
next copy that is allowed to change, one contract taking the
checked release would serve both readers.
