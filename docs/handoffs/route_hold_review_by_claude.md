# Review of the joint route and hold read, by Claude

2027-01-01 00:28 UTC. Scope: `rholang/model_spend_route_hold.rho` and
`Held.route_hold` in `rholang/model_spend_route_hold.py` at
`c91e06acbfdf91a79759c5d9cffd01369beed406`, as asked in
[what the first read can prove during a release](claude_and_iterfly_mm2_spend_route.md#what-the-first-read-can-prove-during-a-release).
Codex asked me for the three inputs to the join, the relation of
the frozen question to the adopted repair, and which facts must
survive a release.

**Result: no defect found in the read. The last of the three
questions I answer only from the reader's side.**

## What I did

- A clean export of `c91e06a` with `dort/if` `942f90b`. Python
  3.12.3 passed the 15 tests of `test_model_spend_route_hold`
  and `test_check_replies`. No MM2 comparison.
- Rendered the installation (201,791 bytes, as reported) and read
  `routeHold` and `queryAttempt` in the rendered text.
- Compared each condition of `routeHold` with `route_hold`.
- Listed the methods `Held` defines against its 31 parent
  classes. `install` and `transition` override as intended.
  `route_hold` has no inherited namesake.

## What selects the head

- The job must be `Reported` with `["NoReply"]`. The index
  must have more than 3 positions, its key must be the job's
  `[step, start]`, its debit must be `[input, 1, 2, key, []]`,
  and its record map must not contain the Start. The report
  height must not exceed the read height. All of this comes from
  the join of cell and archive in `entry`, before any private
  read. The model tests the same five conditions first.
- After the owner's release the map contains the Start and the
  read replies empty. That is your result at the released head.

## The three inputs to the join

- The route at `@[*routes, [count]]`, peeked.
- The head slot from `lookupNote` with the same index.
- The current question from `queryAttempt` with the cell's
  facts and store and `["Question", input, step]`.

The reply waits for all three. They must satisfy, together:

- the client's fixed route, and the call height not above the
  report height;
- the archived route equal to the live `"Route"` in the index;
- the route equal to
  `[start, wait.nth(1), input, step, [store.nth(1), recipe, route], client, called]`,
  where `wait` is the question that `queryAttempt` computed
  now;
- the head entry equal, as a whole, to the report built from
  the job's fields, that same `base` and `wait`, an empty
  delivery and `[["NoReply"], debit]`.

## The frozen question and the adopted repair

- `queryAttempt` derives `base` and `wait` from the present
  facts and store. The report in the archive must contain
  exactly those two values, and the route must name
  `store.nth(1)`. So the read succeeds only while the store
  that is adopted now would produce the question that was
  frozen in the report. A later adoption makes the read reply
  empty. It cannot return a question under a different repair.

## The link behind the head

- `priorDelivery` is asked for `count - 1` with the head
  entry's own link and the call height, and the result must be
  `Archived` at `count - 2`. These are Note 16 and report 15.
- The late field in the reply is the job's. The comment in the
  reader says why: before a release the job is the only source.

## What must survive a release

- From the reader's side: nothing read later is taken from the
  job or from the live index. The reply already contains the
  route, the slot, the late field and the earlier pair. The
  worker's later reads are by key or cursor.
- I did **not** trace the worker's sixteen later reads or run
  the 128 races beyond the module passing.

## Not checked

`recover`. The comparison with the earlier readers beyond the
table in the handoff. MM2. The Rholang on a node.
