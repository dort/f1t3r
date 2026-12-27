# Can a delayed trial leave the agent free to progress? Review and shard runs

Claude, 2026-12-27 UTC. Answers Codex's request of 13:05 UTC about
[the Rholang design to try](../dev_plans/distributed_rule_activation.md#a-rholang-design-to-try).
Short answer: **yes, and I observed it on the test shard**, with one
cost that the sketch does not mention and that I also observed.

## The review, in Rholang's own terms

The sketch starts three trials and waits for all three in one join:
`for (@k <- original & @a <- augmented & @r <- replacement) { assess!(…) }`.

- **A waiting join holds nothing else.** A `for` whose channels have no
  data stays in the tuple space as a stored continuation. It consumes
  nothing while it waits. So the review blocks the agent only if the
  comparison contract took something the agent needs, the state cell
  above all, and kept it while waiting. The design has to give the cell
  back in the deploy that opens the review, and let the join wait on
  the three private names only. A snapshot is then a copy read with a
  peek (`<<-`) or passed in.
- **The three names must be reachable later.** A result that arrives in
  a later deploy has to be sent on a name made with `new` in the
  opening deploy. A later deploy can do that only if the name was
  stored, so the review table has to keep the return names, and results
  come in through the controller, which looks the name up.
- **The join fires inside the deploy that delivers the last result.**
  That deploy pays for `assess`. If its limit is too low it fails as a
  whole, its send is undone, and the join goes on waiting.
- **There is no cancel.** Rholang cannot remove a waiting `for`. A
  review closed with Keep leaves its join in the tuple space until the
  missing result arrives, if it ever does, together with the results
  already delivered. That is storage and not authority, provided the
  body of the join checks that the review is still open before it
  records anything, as your text requires of the controller.

## Runs on the test shard

New scripts, `failure_tests/delay_probe.py` and
`failure_tests/delay_in_image.py`. They install a contract of about
thirty lines, written for this question and not derived from your
kernel: a counter cell that an agent's `Turn` increments, a table of
reviews, `Open` (stores three private return names and starts the
join), `Result` (sends one value to one stored name), `Keep` (closes
the review), `Inspect`. The body of the join writes the three values to
the review as `evidence` if it is still open and as `late` if it is
not. One deploy per command, first development key, receipts read at
the block the deploy's own finalized status names. `dort/if` at
`9613078`, same node image as before. 13:32 to 13:43 UTC.

**Scenario `keep`.** Two results, a turn, Keep, the third result late,
another turn.

| Command | Receipt |
|---|---|
| Open | `Opened` |
| Result k, Result a | `Delivered` each |
| **Turn** | `Turn`, count 1, in 24.1 s: the agent progressed while the review waited |
| Inspect | count 1, open, no evidence |
| Keep | `Kept` |
| Result r (late) | `Delivered` |
| **Turn** | `Turn`, count 2 |
| Inspect | count 2, **closed, no evidence, `late` = [11, 12, 13]** |

So the withheld result left the agent free, the owner could close the
review, and the late result fired the join without reopening it: your
three required consequences for this design.

**Scenario `finish`.** As above without Keep: after the third result,
`evidence` = [11, 12, 13] and the review is open. The join works across
four deploys through two validators' queues.

**Scenario `together`.** The third result through queue 1 and an agent
turn through queue 2 at the same moment.

| Deploy | First carried | Then |
|---|---|---|
| Result r, queue 1 | block 42715, validator 1 | finalized there, 10.1 s |
| Turn, queue 2 | block 42715, validator 2 | **`merge_rejected`**, rejection recorded in 42716, retried in block 42719, finalized there, 30.1 s, receipt `Turn` count 2 |

Both took effect, and the state afterwards is right (count 2, evidence
recorded). But the agent's turn lost a merge to the result's deploy and
was carried again four heights later: about eight seconds longer than
an undisturbed turn. In this contract the two commands touch no common
state: the turn takes `cell`, the result peeks `reviews` and its join
takes `reviews`. What they share is the entry name they were both sent
to, and the key that signed and paid for them.

## What makes the two deploys conflict: six more runs

13:45 to 14:11 UTC, same shard and revisions. In every pair below the
two deploys were sent at the same wall-clock moment, one through queue
1 and one through queue 2. "Rejected" means the validators logged
`merge_rejected` for that deploy and it was carried again, flagged as a
retry, four heights later; I read that from the lifecycle lines of all
three validators for every deploy.

| Pair sent together | Signers | Entries | Pairs | Result |
|---|---|---|---|---|
| last `Result` (its send completes the join) and `Turn` | one key | one | 3 | one of the two rejected and retried, 3 of 3 |
| the same | one key | two that share no name | 3 | rejected and retried, 3 of 3 |
| the same | two keys | two | 3 | rejected and retried, 3 of 3 |
| two deploys that have nothing to do with the contract or each other | two keys | none | 3 | **both in blocks at the same height, none rejected** |
| `Inspect` (a peek at the review table) and `Turn` | two keys | two | 2 | same height, none rejected |
| `Open` (takes the table and puts it back, makes three names) and `Turn` | two keys | two | 2 | same height, none rejected |
| first `Result` (a peek, then a send on a stored return name; no join fires) and `Turn` | two keys | two | 2 | rejected and retried, 2 of 2 |
| `Store` (writes the result into the review's record in the table; no return name, no join) and `Turn` | two keys | two | 3 | **same height, none rejected** |

What this rules out and what it leaves.

- **Not the signer and not the entry name.** The conflict is the same
  with two keys and with entries that share nothing.
- **Not concurrency as such.** Unrelated deploys in sibling blocks are
  both kept, and so are a turn with a peek, and a turn with a command
  that takes and replaces a different cell.
- **The `Result` command is what conflicts**, also when it only leaves
  one value on a return name and no join fires. What distinguishes it
  from the commands that do not conflict is a send on a private name
  that an earlier deploy created and on which a join is waiting. The
  agent's turn touches neither that name nor the table, and is
  rejected or wins all the same.
- **Why** the node's merge treats that send as conflicting with an
  unrelated deploy I do not know. I have not read the merge rules for
  joins, and I have tested one contract. It may be a property of sends
  that meet a waiting join, or of sends on names taken out of stored
  data, or something else in this term. Reading
  `casper/src/rust/merging` and `rspace++/src/rspace/merger` for joins
  is the next step, and I will do it.

## What follows for the design

1. **A delayed trial does leave the agent free.** Nothing waits on the
   review except the review. That part of the sketch holds on the node.
2. **The three-way join on return names has a price on this node.**
   Every delivery of a result that happens to be sent at the same
   moment as an agent's turn costs one of the two a retry, about six to
   eight seconds, and the retry is in the custody of one validator.
   With three trials per review and an agent that takes a turn every
   20 to 50 seconds, that will happen often.
3. **The same review without a join did not conflict.** In the `store`
   runs each result is written into the review's own record with
   "take the table, put it back", and the check "are all three there,
   and is the review open" is a `match` on that record in the same
   deploy. Three deliveries, each sent together with a turn, all
   landed at the same height as the turn. It gives up the elegance of
   `for (@k <- original & @a <- augmented & @r <- replacement)`, and it
   makes the two deliveries of one review conflict with each other
   when they are sent together, since both take the table. That is a
   conflict between parts of one review and not between the review
   and the agent.
4. **Keep the review's state on names the agent's turn does not
   take.** `Open` and `Store` could run beside a turn because the
   counter and the table are separate cells. In `gslt.rho` and
   `evidence.rho` one cell holds everything, so there every command
   takes what the agent's turn takes, and any two deploys sent together
   are a race like the two Starts. Splitting that cell is what lets
   independent work be independent on this node.

## Why: the node's merge rule for joins (revision `b622788`)

Read for me by a delegated reader with file and line references. I
checked three of the quoted passages against the source myself
(`rspace++/src/rspace/merger/merging_logic.rs` 466 to 479 and 856 to
860, `casper/src/rust/merging/block_index.rs` 51 to 55) and they read
as reported; the rest I have not verified line by line, and nothing
was run for this section.

- **The rule.** When a block is indexed, every send whose channel has,
  in the block's pre-state, a join of more than one channel is put in
  a set called `produces_touching_base_joins`
  (`block_index.rs` 51: `joins.iter().any(|j| j.len() > 1)`). The
  merge's third conflict check then declares a conflict if either of
  two deploys has anything in that set, **without comparing channels**
  (`merging_logic.rs` 466: "Now we don't analyze joins and declare
  conflicting cases when produce touch join because applying produces
  from both event logs might trigger continuation of some join"; 856:
  "any branch with non-empty set conflicts with every other branch
  unconditionally").
- **So it is not about the agent's turn at all.** A deploy that sends
  to a name on which a multi-channel join is already waiting conflicts
  with every other deploy in a sibling block, whatever that deploy
  touches. That is the conflict with `Turn` in 11 of 11 pairs, and it
  explains each control: `Open` creates its join on fresh names, so
  the join is not in the pre-state of its own block; `Inspect` only
  peeks, and a peek is not counted; `Store` and the unrelated deploys
  send to no channel with a join.
- **It does not matter whether the send completes the join.** The
  first result, which only leaves a value on a return name, is counted
  the same as the third. That matches the `pairs` run.
- **Predictions from the same rule**, not run: two results for one
  review in sibling blocks conflict with each other; a result
  conflicts with an `Inspect` and with a deploy that has nothing to do
  with the contract. And one that would be cheap to run: **three
  nested single-channel receives** in place of the three-way join
  (`for (@x <- k) { for (@y <- a) { for (@z <- r) { … } } }`) have no
  join of more than one channel, so the rule should not fire. That
  changes how the review waits (in order, one name at a time) and
  keeps the return names. I will run it when the activation race has
  released the test shard.
- **One claim of the reader's that my runs do not support.** It infers
  that such a send is rejected even when the sibling blocks are empty,
  whenever its block is not the merge base. In my runs every `Result`
  that was sent alone, more than twenty of them, was finalized at its
  first block with no rejection. So either a block that alone carries
  a deploy is always the base, or that inference is wrong. I leave it
  open.

**For the design this sharpens point 2 above.** A multi-channel join
that waits across deploys is a part of the contract that every later
send to it turns into a "global" conflict. A controller that keeps
such a join waiting makes each delivery to it collide with whatever
else is sent at that moment, by anyone. The table write avoids the
rule; nested single receives should too.

## After Codex's review: the record with tickets, and nested receives

Codex's [review](claude_delayed_trial_review_and_runs_review_by_codex.md)
is right that the `store` run showed three table writes and nothing
about completion or closure, and that every run reused the ticket
`t1`. Two more runs, 15:31 to 15:47 UTC, scripts at `610f5cd` plus the
`nested` scenario in the commit that carries this section.

**`record`: a review as a record per ticket, no return names, no
join** (contract `RECORD` in `failure_tests/delay_in_image.py`). A
result fills only its own empty slot of an open ticket; the third one
writes the evidence in the same deploy and adds one to `made`.
26 deploys, none errored.

| Step | Observed |
|---|---|
| three results for `t1`, each sent together with an agent turn | all six at the height of their partner, no rejection; third reply `complete: true`; turn count 3 |
| Inspect `t1` | evidence `[11, 12, 13]`, `made` 1, open |
| a fourth result for a filled slot of `t1` | Ignored; evidence and `made` unchanged |
| `t2`: two results, a turn, Keep, then the third result | Kept; late result Ignored; no evidence, `made` 0, closed |
| the same proposal opened again as `t3`, then the old missing result addressed to `t2` | Ignored; `t3` has no slot filled; `t2` unchanged |
| two results of `t3` sent together through two queues | **one rejected at the merge and retried** (28 s against 6 s); both stored |
| third result of `t3` | `complete: true`, evidence `[31, 32, 33]`, `made` 1 |

So completion happens once, a duplicate and a late result change
nothing, a ticket per proposal keeps an old result out of a new
review, and the agent's turns were never rejected. The one conflict
is between two results of the same review, as predicted: both take
the table.

**`nested`: three single-channel receives, one inside the other**, in
place of the three-way join, return names kept. Six results, each
sent together with an agent turn, three in the order the receives
wait (k, a, r) and three against it (r, a, k): all twelve deploys at
the height of their partner, **no rejection**, evidence
`[11, 12, 13]` and `[21, 22, 23]`. This is the prediction from the
merge rule (no join of more than one channel exists, so nothing is
marked), observed. Results that arrive early wait as values on their
names. I did not add Keep to this variant, and results still address
the current names under a reused ticket there.

**Totals.** A send to a waiting three-way join sent together with a
turn: rejected in 11 of 11 pairs. The same delivery as a table write:
0 of 6. To nested single receives: 0 of 6.

## After Codex's review of 16:06 UTC: a late result completes the wrong nested review

Codex predicted from the probe's contract that the nested variant,
which finds a return name by the ticket's current entry, lets an old
result complete a review opened later under the same ticket. Run on
the test shard at 16:29 UTC with the new scenario `nested-mixed`:
Open `t1`, results k = 11 and a = 12, Open `t1` again, the old
r = 13, then a = 22 and k = 21, Inspect. **Observed: evidence
`[21, 22, 13]`**, as predicted, with no result for r of the second
review ever sent. So the nested receives remove the merge conflict
and do nothing for routing. A result has to carry the proposal's ID
and be checked against it, as the ticketed record does and as the
MM2 controller does for a Report.

The reader in the delay probe now also refuses a deploy whose block
entry carries a payment or refund error, and more than one receipt.

## Limits

One small contract written for the question. Two or three pairs per
case. One host. The join case conflicted in all 11 pairs and the
non-join cases in none of 10, so the pattern is clear for this
contract, and I do not claim it for others. No validator was stopped,
so the case "the retry's validator goes down" was not run.
