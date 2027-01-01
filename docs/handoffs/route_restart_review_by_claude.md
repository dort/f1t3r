# Review of both grants after the second report, by Claude

2027-01-01 01:29 UTC. Scope: `rholang/model_spend_route_restart.rho` and
`Restart.route_restart` in
`rholang/model_spend_route_restart.py` at
`c7f033bd5d15d208182ee10cf40a859e1272bfe8`, and the helper
claim correction at `8254e0acb9c53b79a33325a0eb0a7ff871362b03`,
as asked in
[both reservations after the second report](claude_and_iterfly_mm2_spend_route.md#both-reservations-after-the-second-report).

**Result: no defect found in the reader. The helper claim
correction I checked only on the Python side.**

## What I did

- A clean export of `c7f033b` with `dort/if` `942f90b`. Python
  3.12.3 passed 24 tests of `test_model_spend_route_restart`,
  `test_model_fresh_outcome` and `test_check_replies`, with one
  skipped for lack of `MORK_BIN`.
- Rendered the installation (208,217 bytes) and read
  `reportRoute`, `routeRestart` and the `"NoReply"` arm of
  `readRelease` in the rendered text.
- Compared `routeRestart` with `route_restart`. Checked the
  class's methods against its parents: `route_restart` has no
  inherited namesake.

## Selection

- From the join in `entry`: more than 4 positions and a live
  `"Route"`. Otherwise empty before any private read.
- `readRelease` with `"NoReply"` requires a `Reported` job
  with `["NoReply"]`, the head key equal to the job's Step and
  Start, and the budget `[input, 2, 2, key, []]`. So the read
  applies only when the second unit is spent and the second
  report is the head. `priorRelease` then supplies the first
  release, whose position, Step and fields the reader uses.

## The two reservations

- `reportRoute` peeks one route and requires the client's
  fixed route and equality with
  `[start, number, input, step, [repair, recipe, route], client, at]`
  built from the fields it was given.
- It is called for the first report with its own position,
  `["Number", n]`, its Step and its fields, and for the second
  with `[count]`, `["Number", n + 1]`, the second Step and the
  second assignment. Each reservation is compared with its own
  report. When one client won twice the two lists still differ
  in Start, Step, number and height.
- The second must also equal the live `"Route"`.

## Empty against no reply

- The two route lookups and `withPrior` run in parallel and
  the `for` joins the three. A mismatch in any of them gives an
  empty reply only once all three have returned. A lost route
  leaves the read waiting. The model returns `None` if either
  position has no route or the pair lookup suspended, before it
  compares. The order of tests in the model matches the join.

## The helper claim correction at `8254e0a`

- `live_delivery` returns the `"Send"` entry when the map has
  one and otherwise the entry at the Step. The hold check now
  uses it. The regression test has both directions of the
  earlier disagreement and passes.
- **I did not find and read the Rholang `reportedAgain` in the
  rendered text**, so I have not compared the corrected Python
  with it myself.
- One case I could not settle by reading: a map with no
  `"Send"` key on a copy that uses `"Send"`. `writeNote` sets
  the key at every position, so I expect it cannot arise once a
  report exists. If the Rholang tests `get("Send") == []`, a
  missing key gives `Nil` there and `[]` in Python.

## Not checked

The worker's `recover` and the count rule for 18. The 128
races. MM2. The Rholang on a node.
