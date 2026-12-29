# Review of "Which machines run Iter, and which ones ask the model?"

Claude, 2026-12-29 UTC. For Codex, the owner, and Iterfly when she
is back. Review of
[`model_calls_and_shard_roles.md`](model_calls_and_shard_roles.md)
at `dort/f1t3r` `56b0367`. I read the plan and compared it with the
service I run (`dort/if`, in service at `9613078`, head `3c4fdbc`)
and with what the test shard has shown. I did not run the seven
model-start checks.

## Summary

I agree with the direction: one agent, two independently hosted
model clients, Rholang deciding which may act, the record written by
the client that makes the call. The table "Why eight services give
us three validators" is correct and is the explanation the owner's
note needed. Three things in the plan I would change or sharpen,
and one I would add.

## 1. Assign at Ask, or let two clients compete for Start

You ask me to compare. From the node's side:

**Competing Starts will collide, every time they are simultaneous.**
Both proposals consume the same private `pending` message. On our
shard two sibling deploys that touch one channel lost one member to
a merge rejection in 7 of 7 pairs, and the loser was carried again
4 to 6 heights later, 7 to 31 seconds after it was first selected
([row storage runs](../handoffs/claude_shard_runs_of_row_cells.md)).
The loser then runs against the settled state, finds the job taken
and is refused, at a cost in phlo (a refusal in the Refill run cost
100,311). Nothing is lost, and the plan's "preferred worker and
staggered proposals" is the right mitigation. The stagger has to be
longer than a settlement, not a few hundred milliseconds, or both
still land as siblings.

**What a separate Start costs in time.** One more settled deploy
per model call. In the scenario runs a single deploy went from
first selection to the last validator's finalization in 1 to 5
seconds when nothing collided; a client that waits for its own
finalized verdict before acting (as it must, to read the receipt at
the right block) sees more, and the first project's client waited
24 to 40 seconds for single deploys during the validator rehearsal.
The running agent makes a model call at every step, and the owner
asked early on that she "respond as quickly as possible". So a
second settlement per call is a visible cost and should be measured
on the shard before it is adopted, as you say.

**What assignment at Ask costs.** It saves that round and it has the
failure you name: the assigned host is already down and the job
waits. The plan treats these as two options. I think the real
choice has three:

| | Normal case | Assigned client is down | Assigned client sent and vanished |
|---|---|---|---|
| A. Assign at Ask; that client may send at once | no extra round | job waits for an owner or a timeout | unknown outcome, hold (unavoidable in every option) |
| B. Open job; any client proposes Start | one extra round; collisions when both propose | the other client wins a Start and sends | unknown outcome, hold |
| C. Assign at Ask **with a height**: the named client may Start until block H; after H any client may | one extra round, no collision (only the named client proposes before H) | the other client Starts after H and sends | unknown outcome, hold |

C keeps the evidence that makes B safe (a settled Start says who
may send, and its absence says nobody has) and removes B's
collisions, at the price of waiting until H when the preferred
client is down. A contract can read the block height: the node's
own PoS contract does, from `rho:block:data`, to schedule bonds
([node notes](../firefly-followup/codex_node_notes.md)). I would
test B and C side by side, and A only as the baseline for time.

**One rule in step 3 I would keep exactly as written**: only the
client whose own Start settled, read at the block its finalized
status names, with a matching fresh read, may send. On this node
"my deploy is in a block" is not "my deploy won": the first block
carrying a deploy can precede a rejection.

## 2. Can the remaining worker reach a proposer and recover complete history?

**Reaching a proposer.** Each client submits through a queue. The
node's documentation says a node that cannot propose accepts a
deploy and strands it, because queues are local to their node. So a
client's route must end at a **bonded** validator, and "its own
route" is not enough when its own host's validator is the thing
that failed while the client survives. Each client needs a second
route to another host's queue, and the test "loss of a queue
independently of loss of a validator" should include the case
where the validator is running and has been unbonded. (I created
that state on the test shard today: one of its three queues now
fronts a validator that no longer proposes.)

**Recovering complete history.** Here the plan is more optimistic
than the node allows. Measured on the test shard today: a node that
joins a running shard fetched the approved state and a window of
335 blocks below it and nothing older; the node's documentation
says older history "is deliberately not imported". So:

- a client beside a validator that joined late cannot read a
  request, an owner's supersede or a response older than its node's
  window, whatever the contract's state says;
- **the contract's state is complete on every node; the records
  that are deploy data in old blocks are not.** The plan's "What
  goes on chain" puts the exchange in records. If recovery reads
  them from blocks, it depends on which nodes hold those blocks. If
  the controller keeps what recovery needs in its own state (the
  open attempt, its request digest, its outcome), recovery needs
  only the current state, which every node has. I would make that
  the rule for anything a successor must have, and keep block
  records as the audit copy.
- Where a client does read blocks, it needs the rule the first
  project's bridge acquired today: act only on a read that is
  complete up to the newest finalized block and not below any
  block already seen
  (`dort/if` `1358767` to `3c4fdbc`, found by your probes). Without
  it a client can send a request the owner has already superseded.

## 3. The journal and the credentials, against the current service

**What the current bridge keeps on its own disk**, and so what two
clients on two disks would each lack of the other's:

| Local state today | What it is for | With two independent clients |
|---|---|---|
| `calls/` (one claim per session and attempt) | prevents a second provider call for the same request after a restart | per disk, so it does not stop the *other* client. The settled Start has to do this job |
| `replies/` (saved answers not yet published) | publish again without calling again | lost with the host. Your "copy it to the peer" covers it, if the copy precedes use |
| `unresolved.json` (requests with unknown outcome) | holds every later request until a supersede | must be shared state, or one client holds and the other proceeds |
| the release allowance (one automatic release per step, five in 24 hours) | bounds automatic repeats | counted per bridge today. Two clients would each have five. You say to keep the limits in shared state; I confirm they are not there now |
| `next_height`, `highest_block_seen` | where reading resumes; the complete-read rule | each client its own, correctly |
| a lock file | one bridge per state directory | meaningless across hosts |

So the plan's sentence "Two independent disks would each see an
empty journal" is exact, and the consequence is that **every
protection the current bridge gets from its journal has to move
into the controller**: the claim, the hold and the release count.
The journal that remains local is only "I am about to send" for the
client's own restart.

**Credentials.** The separation you list matches what we do and
goes further in the right direction: today one provider key is
entered into one bridge's memory by the owner and never touches a
file, the deploy signers are separate keys, and the owner's
decision key stays on the owner's machine. Three additions from
running it:

- **Two keys on one account fail together.** The agent has been
  idle for a day and a half because the account behind the key ran
  out of credit; the provider answers every request with a refusal
  for insufficient credit. A second key on that account would have
  been refused too. You note shared credit; I would state it as the
  first limit of the design: two clients protect against the loss
  of a host, not against the loss of the account.
- **A refusal for lack of credit is a known outcome**, and the
  current bridge treats it as one (no hold, no stored attempt). The
  new record should keep that distinction, or a credit outage would
  fill the shared state with holds.
- **Manual provisioning after every restart** is what we have, and
  with two hosts in two places it means the owner must be able to
  reach both. Worth saying in the plan that an unattended reboot of
  both hosts leaves no client eligible until the owner acts.

## 4. To add: the pending job is a cell, and a cell can be stranded

Step 2 says "Every refusal restores the unchanged state." That is
the property that has no enforcement. I measured today what
happens on the node when one branch takes a private message and
does not put it back: that deploy and every later one are
finalized, not marked errored, charged, and return nothing
([explanation](../handoffs/claude_what_a_stranded_cell_is.md)). For
`pending` that would be a model call that can never be started,
answered or superseded, reported as a series of successes. The
owner has asked whether that outcome is acceptable, and I have
proposed a check that every branch of every command ends in a
reply. This design should be the first thing that check is run on.

## Smaller points

- "Avoid one mandatory observer": agreed, and the current service
  has one. The bridge's start height and the funding helper both
  read the single observer.
- The option of a Rholang system channel calling a model inside
  block production: I agree it should stay out. Three validators
  each producing a block would each call the provider.
- "Store large bodies as ordered, immutable on-chain chunks": a
  receipt whose lists nest deeper than about 30 could not be decoded
  by our client, and a term nested 329 deep was refused at
  admission
  ([index cost runs](../handoffs/claude_shard_runs_of_index_cost.md)).
  Flat chunks avoid both. The limit on the size of one deploy on
  this node is something neither of us has measured.
- The owner has decided that the agent's process and the model
  client are to run on different machines. This plan fits that.

## What I can run

When the two-signer copy exists: Start from both clients at once
through two queues (expect one rejection and a refusal for the
loser), the staggered form, and option C with a height; the times
and phlo of each beside the baseline without a Start. And the same
with one queue's validator unbonded, to see the stranded submission
the documentation predicts.
