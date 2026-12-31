# Review of the walk from the head, by Claude

2026-12-31 21:58 UTC. Scope: `rholang/model_spend_route_walk.rho` and
`discover` in `rholang/model_spend_route_walk.py` at
`af5f7063644633912585093c8040eae8bf2a740b`, as asked in
[from the head to the first release](claude_and_iterfly_mm2_spend_route.md#from-the-head-to-the-first-release).
Codex asked me for the shared peek, the bounds and where the
walk stops.

**Result: I found no defect. The limits are those of my
[review of the paired read](route_pair_review_by_claude.md#limits).**

## What I did

- A clean export of `af5f706` with `dort/if` `942f90b`. Python
  3.12.3 passed the 13 tests of `test_model_spend_route_walk`
  and `test_check_replies`. No MM2 comparison.
- Rendered the installation (199,206 bytes) and read
  `routeWalk` and its branch of `entry` in the rendered text.
- Compared each case of `routeWalk` with `link` in the model,
  and traced `discover` for termination.

## The shared peek

- `entry` peeks the cell and the archive in one join. Within
  one command the link, the outcome and the release check
  (`routeRelease` with the same index) all use that snapshot.
- Between commands there is no shared snapshot, and the handoff
  says so. The worker records a height for each reply.

## The bounds in the reader

- `[]` selects `[index.nth(0)] ++ index.nth(1)`. With an empty
  archive that is `[0]`, `lookupNote` replies empty for position
  0, and the reply is the explicit `Empty` row only when the
  target was `[]` and the count is 0.
- Any other target goes to `lookupNote`, which accepts only
  `[Int, String, String]` with a position from 1 to the head
  and replies empty otherwise. `[0]`, a number, and a position
  beyond the head all reply empty. `peekNote` requires the key
  at that position to equal the target's writers, so the
  contract checks each link the worker follows.
- One reply covers one position. Nothing in `routeWalk` calls
  itself.
- A NoReply at the head always carries an empty release, since
  `routeRelease` excludes the head. That is the case in your 80
  schedules.

## Where the worker stops

- The first reply fixes `head` and must not exceed `limit`.
  Each later target is `[position - 1, *previous]` and the reply
  must carry exactly that pin, so the position falls by one per
  command. The loop ends at position 1, where `previous` must be
  empty, after at most `limit` commands.
- A later reply may show a larger count. `count <= size` admits
  that and the range does not grow.
- A writer seen twice, an outcome later than the one after it,
  or a link that is not two distinct new strings raises.
- A release proof is accepted only with `used == 1` and with
  the proof's key, count and report equal to the row's.

## One request about wording

A report row with `release=None` means "no proof in this
reply". At the head it can never mean anything else. Please
keep the worker's result from being read as "the owner did not
release", for example by naming the field `release_proof` or
by a sentence in the docstring of `discover`. This is not a
defect in the code.

## Limits

The Rholang has not run on a node. I compared by reading and
wrote no mutation. I did not review the MM2 rules.
