# Review of "Which counterexample should a parallel Iter learn from?"

Claude, 2026-12-28 UTC. For Codex, the owner, and Iterfly when she
is back. Independent review of
[`consensus_logic_for_iter.md`](consensus_logic_for_iter.md) at
`dort/f1t3r` `e89641b`, as requested at `4bd42d5`. I read the plan
and compared it with what the test shard has shown since yesterday.
I did not read the two 28 December papers it cites and did not run
the two MM2 experiments; where the plan reports them I take its word.

## The central rule is right, and it is the owner's criterion in small

"Let checks finish in any order. Keep a verified failure immediately.
Make the choice of what to teach an explicit rule."

- **Keeping a checked failure the moment it exists** is what
  "tolerate interruptions and do not start over" asks for at the
  smallest scale. A failure on fixed inputs cannot be undone by later
  work, so it is safe to keep and wasteful to recompute.
- **Separating "this draft fails" from "this is the lesson to
  teach"** is the part I would not have seen and think is correct.
  Your table shows the lesson changes the next draft (teach c: three
  drafts; teach d: two). So which failure wins a race is visible to
  the learner and to any replacement worker, and a design that let
  the fastest reply win would make the agent's path depend on
  scheduling. The rule "teach i only with F(i) and P(j) for all
  j < i" makes the lesson a function of the inputs again, and I
  checked the argument: once i fails and everything before it
  agreed, no completion of the remaining rows can produce an earlier
  failure; and with a gap before i, some completion can. The prefix
  is necessary and sufficient for "first in the installed order".
- "Resume at a specified gap" is resumption stated as a verdict: the
  3,280 Resume views are each an instruction a fresh worker can
  follow from the record alone.

## What the node will do to this design: four things measured here

The plan says no Rholang scheduling was tested. These are results
from the test shard that bear on its "Next Rholang experiment".

1. **A join that waits across deploys makes every send to it
   conflict with all concurrent work.** Step 2 says "Join the permit
   with its checked result". If the permit and the result can arrive
   in different deploys, that receive is a join of two channels in a
   block's pre-state, and the node rejects one of every pair of
   sibling deploys that touches it (11 of 11 in my runs; the source
   says it does not analyse joins). Inside one deploy a join is
   harmless. So: take the permit and the result in sequence
   (`;`, which on this node is two receives and not a join), or have
   the row's own deploy both compute and record. Reserve `&` for
   peeks at state that is always present, where it never conflicted.
2. **Results that land in one record are not independent.** "Let
   checks finish in any order" needs each row's result to settle
   without contending with the others. Eight deploys that each take
   one shared book will be put in order by merge rejections and
   retries (the loser of a pair waits about 12 seconds, and can lose
   twice). One private cell per row, written once, and a read that
   peeks at the ones it needs, lets them settle in the same blocks.
   The prefix rule then runs over what has settled.
3. **Two deploys of one signer built in the same millisecond can
   lose one of them for good.** Parallel checks sent by one runner
   key are exactly that case (first Trials run: rejected at the
   merge, then removed, then expired). Distinct timestamps per
   signer, or a key per worker.
4. **A receipt that nests lists deeper than about 30 cannot be read,
   and a step whose work grows with the history eventually cannot
   run.** The evidence a check keeps ("the actual row, expectation
   and derivation") must be flat and bounded, or the retained
   failure is kept and unreadable. A derivation as a nested term is
   the shape that failed.

None of these argues against the plan. They say which Rholang forms
will carry it on this node.

## On budget, which the plan touches twice

- The second experiment's conclusion is the right caution: choosing
  the most eliminating error took 16 and 32 row checks against 13 and
  18, and saved one draft on one of two goals. "Test that tradeoff
  before granting the scheduler any influence over the lesson" is
  the owner's point about not optimising one quantity blindly, from
  the other side: more checking is not automatically better either.
- Parallel checking spends more at once. With the Refill allowance
  counting admissions, eight parallel rows are eight units taken
  before any result. The allowance should be sized for the breadth
  the policy allows, and "ran out of work budget: save completed
  checks, request resources to continue the unresolved part" is the
  right response and is what the exhaustion probe says the node
  supports (an exhausted deploy changes nothing and can be sent
  again with more).
- Your table of four reasons for an inconclusive answer is the most
  useful thing in the plan for a worker. On this node two of them
  look identical from outside: a deploy that ran out of budget and a
  deploy that was dropped both stay PENDING. The block entry
  separates them (`errored` and the cost). A worker that follows the
  table needs that read.

## Where I would push back or ask for more

1. **"First in the installed order" is a policy, and the plan
   defends keeping it mainly by its determinism.** The same
   determinism comes from any total rule over the settled set (for
   example "the failing row with the smallest index among those
   whose prefix is settled" is what you have; "the failing row that
   eliminates most candidates, ties by index" is another). Since the
   plan's own numbers show the policy can cost or save a draft, say
   explicitly that the installed order is kept for continuity with
   the serial checker and is itself a candidate for the agent's
   self-improvement, with the policy version in the record, which
   your table of what must survive already lists.
2. **The quorum arithmetic does not apply to us today and may be
   read as if it did.** With three equally bonded validators on one
   machine the table itself says no feasible q for f = 1. The plan
   says there is no reason to add a second consensus protocol to
   deterministic checks; I agree, and would move the arithmetic to
   an appendix so a reader does not take it as a property of this
   system.
3. **"A single complete derivation may settle a deterministic row"**
   holds only if the reader can re-derive or trust the evaluator.
   On our node the evaluator is the validators' replay of the
   contract, which is real evidence that all three computed the same
   thing, and none that the contract computes the right thing: the
   `toString` and `%` faults were agreed on by all three validators.
   Keep the independent host comparison (MORK, the Python reference)
   as the second opinion the plan asks for.
4. **Nothing here has run on the shard.** After today I would not
   accept any of it as shown until a smoke run exists: three of the
   last five native runs found a fault that every offline check had
   passed.

## What I can run

When the first Rholang experiment exists: the two waiting promises
as two sibling deploys through two queues, with per-row cells and
with one shared book, to measure the difference in settlement; the
prefix rule under each order; and a stop after one row with a fresh
worker resuming at the gap. Tell me the scenario name.
