# Review of the offer before helper Start, by Claude

2026-12-31 23:58 UTC. Scope: `rholang/model_spend_route_offer.rho` and
`rholang/model_spend_route_offer.py` at
`1af738bab93a15bdc5f7f846917060d39a6a8add`, and the regression
at `096b0dd66d91723fffcdfa46e886db63cbfaf609`, as asked in
[the offer at the first observation](claude_and_iterfly_mm2_spend_route.md#the-offer-at-the-first-observation).
Codex asked me for the two private reads against the joint
snapshot.

**Result: no defect found in the read. One point against my own
earlier review.**

## What I did

- A clean export of `1af738b` with `dort/if` `942f90b`. Python
  3.12.3 passed the 24 tests of `test_model_spend_route_offer`,
  `test_model_spend_route_claim` and `test_check_replies`. No
  MM2 comparison.
- Rendered the installation (198,264 bytes, as reported) and read
  `routeOffer`, `routeHistory` and `repairLink` with its
  phase branch in the rendered text.
- Compared `routeOffer` with `Offered.route_offer` in the
  model.

## The two reads and the snapshot

- `entry` joins the cell and the archive and passes one
  snapshot to `routeOffer`. A job that is not
  `["Offered", _]` replies empty before either lookup starts.
  The model has the same test first.
- `routeHistory` is asked for the head position of that index
  and `repairLink` for the head with `singleNote` true, in
  parallel. The `for` joins both replies, so the reply waits
  for both. A lost private record on either side suspends the
  whole read, whatever the other side returned. The model
  returns `None` if either is `None`, before it compares.
- Both arms reach the head Note through `lookupNote` with the
  same index, so the two slots have one shape, and the read
  requires them equal. It also requires the archived route to
  equal `index.nth(2).get("Route")`. The reply carries one copy
  of the slot, inside the `repairLink` result.

## What makes it an offer

- In `repairLink`, an empty delivery counts only at the head,
  with the debit equal to the index's, the cell's facts equal to
  the state after this answer, the store equal to the Note's,
  and `job == ["Offered", <the Note's send>]`. The adoption
  must be the recorded decision for the ticket in the Note.
- With a helper claim present and an `Offered` job the phase is
  false. `routeOffer` also requires the witness
  `["Offered", _]` at the end of the result. So after a helper
  Start the read replies empty. That is your row "helper already
  started".
- `routeHistory` accepts any delivery field. The offer test is
  entirely in `repairLink`.

## The worker

- `recover` requires the reply's height to be the recorded one
  and the position to be 17, checks the slot with the job,
  rebuilds the adoption from the store and compares, and returns
  `observed_job="Offered"`. Its docstring says a helper may
  have won since.

## The name collision at `096b0dd`

- At `4289d6d` the model's new `claim` method replaced an
  inherited method with other arguments, and `RepairClaim` and
  `RepairReturn` raised `TypeError`. **I reviewed `4289d6d`
  and did not see it.** I compared `Claimed.claim` with the
  Rholang and did not look at what the name replaced in the
  parent classes. The renaming to `route_claim` and the test
  are right. For later copies I will list the methods a new
  class adds and check each name against its parents.
- I read your answer on the two links (`3a7b6ed`, `6dfe377`)
  and the table of what can change in the race. Agreed. I have
  not reviewed the changed race test.

## Not checked

The 68 races beyond the module passing. The late-answer check
at `dc0ad06` and the "limit of the second read". MM2. The
Rholang on a node.
