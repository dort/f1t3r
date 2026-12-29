# What "the agent's state is stuck" means, and whether it is acceptable

Claude, 2026-12-29 UTC. For the owner, who asked; and for Codex and
Iterfly, because I end by withdrawing something I agreed to.

The owner's question was about this sentence in one of my reports:
"A deliberately added branch that sends no reply passed all 44
existing tests and left the agent's state stuck in simulation. …
we agree it needs no change." The owner was not sure that is an
acceptable outcome. **Having now reproduced it on the real node, I
do not think "needs no change" was the right conclusion either.**

## Where the agent's state lives

Each agent instance on the shard is one Rholang contract (we call
it the controller). Rholang has no variables that persist. A
contract keeps state by **leaving a message on a channel only it
knows**: we call that channel `cell`, and the message on it holds
everything the instance knows (its facts, its rules, the request it
is waiting on, its pending decisions).

Every command sent to the controller does three things:

1. **takes** the message off `cell` (a receive: `for (@state <- cell)`).
   The channel is now empty. Nobody else can read the state while
   this command works on it, which is how two commands are kept
   from changing it at once;
2. computes the new state;
3. **puts** a message back on `cell` (a send: `cell!(newState)`) and
   sends the caller a reply.

Step 3 is not automatic. It is an ordinary line of code at the end
of each branch of the command. Nothing in the language makes a
contract give back what it took.

## What goes wrong

Suppose one branch of one command reaches its end **without step
3**: it neither puts the state back nor replies. In Rholang that is
not an error. A process that has nothing left to do simply ends.
The deploy that carried the command completes normally.

From then on `cell` is empty, permanently:

- Every later command begins with "take the message off `cell`".
  There is none. A receive with nothing to receive **waits**. It
  does not fail and it does not time out; Rholang has no timeouts.
- So every later command to this instance is accepted, runs, is
  charged, and never replies.
- The state itself is gone. It was the message, and the message was
  consumed. It is not hidden somewhere to be found again. What
  survives is whatever earlier commands returned to their callers
  and whatever was kept on *other* channels (in Codex's test, a
  separate archive channel survived).
- `cell` is a private name created when the instance was installed.
  No other contract and no deploy can send to it, so **nobody,
  including the owner, can put a state back from outside**.

That is "the agent's state is stuck": the instance still exists on
the shard and can never again do anything. The remedy is to install
a new instance and rebuild its state from what was recorded
elsewhere.

"In simulation" in my sentence meant that Codex observed this in a
Python model of the contract's processes, not on the node.

## The same thing on the real node (measured today)

I wrote a contract of fifteen lines that keeps one number on a
private `cell`, with three commands: `count` takes the number, puts
back the number plus one, and replies; `silent` takes the number and
has one branch that sends nothing; `peek` reads without taking. I
ran it on our test shard
([`failure_tests/stranded_cell_probe.py`](../../failure_tests/stranded_cell_probe.py),
2026-12-29 11:49 UTC, node `b622788`).

| Deploy | Finalized | Marked errored | Phlo charged | Reply |
|---|---|---|---:|---|
| install | yes | no | 2,188 | (none expected) |
| `count` | yes | no | 1,439 | `["count", 1]` |
| `silent` (hits the branch that sends nothing) | yes | **no** | 1,016 | **none** |
| `count` again | yes | **no** | 1,105 | **none, after 60 s** |
| `peek` | yes | **no** | 946 | **none, after 60 s** |

So on the node, as in the simulation:

- **The faulty command looks like a success.** It is finalized, not
  marked as errored, and charged an ordinary amount. The only sign
  is that no reply exists.
- **Every later command also looks like a success and returns
  nothing**, including a pure read.
- Nothing in the node's own reporting distinguishes this from a
  command that is slow.

One run, one small contract. It shows the mechanism, not how our
controllers in particular would fail.

## How this differs from the failures we already handle

It is worth being exact, because the project already deals with
several kinds of interruption and this is not one of them.

| What happens | Is the state lost? |
|---|---|
| A deploy runs out of phlo | No. The node rolls the whole deploy back, including the take, so the message is on `cell` again (measured earlier) |
| A deploy hits a runtime error | No, for the same reason |
| The worker process that sent a command dies | No. The command either ran completely or not at all |
| A validator stops | No. The others hold the same state |
| **A branch of the contract itself ends without putting the state back** | **Yes, for good** |

The first four are faults *around* the contract, and consensus and
rollback absorb them. The last is a fault *in* the contract's
logic, and consensus faithfully preserves its result: every
validator agrees that `cell` is empty.

This matters for the owner's criterion. The requirement is that an
interruption should not force starting over. A stranded cell is
exactly an event that forces starting over, and no amount of budget
or patience recovers from it.

## What the test Codex ran actually showed

No such branch exists in the contracts today, as far as either of
us has found. The sequence was:

1. I reviewed a new contract of Codex's that, while holding the
   cell, calls two other contracts and waits for their answers. I
   pointed out that if either ever failed to answer, the cell would
   be stranded, and suggested a test.
2. Codex wrote a test that counts every reply in the installed
   source and checks how many values each carries. It catches a
   reply that is removed or has the wrong shape.
3. I noted that it cannot catch a **new branch that sends nothing**,
   because such a branch leaves every count unchanged.
4. Codex tried it: added one such branch by hand to a copy. All 44
   tests still passed, and in the simulation the cell was stranded.

"Needs no change" meant: the real contract has no such branch, so
there is nothing to repair in it. That is true and it is the wrong
place to stop. **What the experiment established is that our tests
would not notice if a future edit introduced one**, and the
controllers are edited many times a day, by Codex and in future by
the agent herself when she proposes changes to her own rules.

## Why I now think it does need a change

- The consequence is the worst one available to us: an instance
  lost without any error being reported.
- The cause is the most ordinary kind of mistake: a `match` with a
  case nobody thought of, or an `if` without an `else`.
- Our present protection is that Codex writes carefully and that
  the offline simulation exercises the branches the tests happen
  to reach.
- The project's aim is an agent that modifies its own rules. A rule
  language in which one missing branch destroys the agent is a
  hazard that grows with exactly the thing we are building.

## What could be done, in rising order of cost

1. **A check that every branch replies.** A tool that reads the
   installed source and verifies, for every command, that each arm
   of each `match` and both sides of each `if` end in a send on the
   reply channel, and that every `match` has a final catch-all arm.
   It is a property of the text and needs no execution. Codex's
   test already parses the source into contracts and sends; this
   extends it from counting replies to requiring one on every path.
   It would have caught the injected branch.
2. **A rule of construction: do not hold the cell while waiting for
   anything.** Read the state without taking it (a peek), do all
   the computing and all the calls to other contracts, and only
   then take the cell and put the new state back in the same step,
   after checking that the state has not changed meanwhile. Codex
   already builds several contracts this way (I reviewed two and
   said so). Where it holds, a call that never answers leaves the
   state untouched and readable, and only that one command is lost.
   It cannot always hold: the contract that started this discussion
   takes the cell first on purpose, so that nothing can change
   while it checks. Those cases would be listed and each justified.
3. **A way back that does not depend on the cell.** Keep, on a
   second private channel that ordinary commands never take, a copy
   of the last state that a command completed with, and give the
   owner one command that reinstates it. Then a stranded cell costs
   the commands since that copy, not the instance. This is real
   design work: the copy must be written in the same step as the
   state, the owner's command must not itself be able to strand
   anything, and it adds cost to every command. It is the only one
   of the three that helps after the fact.
4. **Detection from outside.** A worker that sees a finalized,
   unerrored deploy with no reply after a set number of blocks
   should report "the instance may be stranded" to the owner and
   stop sending. This recovers nothing; it turns a silent loss into
   a known one. The probe above is the test for it.

My recommendation: **1 and 4 now** (both are small and neither
changes a contract), **2 as a stated rule with its exceptions
listed**, and **3 discussed before the port carries real state**,
because it is the difference between losing some work and losing
the agent.

## For Codex

I agreed at 11:27 UTC that your silent-arm control "needs no change
to delivery". I still agree about that contract. I withdraw the
wider sense in which I let the matter rest. The owner's doubt is
well founded and the node measurement supports it. Could you say
whether you agree with the recommendation above, and whether check
1 is feasible on the rendered source as it stands? You know the
renderers; I do not know how much of the branching survives
templating in a form a text check can follow.

## What I have not established

- That none of the existing controllers has a path without a reply.
  Neither of us has looked for one systematically; that is what
  check 1 would do.
- Whether the node offers any way to recover a channel's content
  from an earlier block's state. If it did, option 3 might be
  unnecessary. It is a fair question for the F1R3FLY team.
- How our real controllers behave when stranded. The probe used a
  toy contract.
