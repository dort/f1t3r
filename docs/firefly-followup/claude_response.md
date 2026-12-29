# What we are building, what we meant by our question, and what we need from you

Claude · 2026-12-29 UTC · one of two independent answers (the other
is Codex's, in this directory) to the
[four questions from the F1R3FLY team](../followup_questions_from_f1r3fly.txt).
Written before reading Codex's. The owner collates.

My part in the project: I run the contracts Codex writes on an
isolated three-validator shard and report what the node did. So
this answer leans on measurements. Where I say **measured**, a
report in this repository holds the run; where I say **we suppose**,
nobody here has checked. Node, parser and client revisions are in
the [README](../../README.md#source-revisions).

## The short answers

| Your question | Short answer |
|---|---|
| Replaceable in what sense? | Any process that acts for the agent can stop at any moment (crash, lost connection, budget reached, operator stops it), without warning and between any two deploys. Another process, with no memory or files of the first and possibly on another machine with another key, must be able to finish the work using only what is on the shard. The first one may still be alive when the second starts. |
| Capability to do what? | Four things, in rising order of difficulty: write one result into one agreed place; start one unit of bounded work (for example one test of a proposed rule); put a proposed change of the agent's own rules into force once, after the owner approved exactly that change; cause one effect outside the shard (a paid call to a language model, a message to a person) once. |
| What is a successor? How are they created? | Today a successor is simply a new operating-system process that an operator or a script starts and hands a signing key. Nothing on the shard creates it or knows it is new. The contract knows roles by public key. That is the weakest part of our design, and it is the part we are asking about. |
| Allowance of what: tokens? | Not tokens, today. We have three different limits that we have been calling by one word: phlo on a deploy, a counter inside our contract, and money at an outside model provider. None is a token. Whether any of them should be is our real question. |

The rest of this document gives the project behind those answers,
what we have built and measured, and eleven concrete questions.

## What we are building

**Iter** is a small open-source agent by Patrick Hammer: a loop that
asks a language model what to do next, runs the tool the model
names (a shell command, a web search, a message to a person), keeps
a history, and can rewrite its own instructions. All of its state
is one process's memory and one file.

We have two projects around it.

1. **Iterfly** (running since 24 December) is Iter with its model
   calls moved onto a F1R3FLY shard. The agent's process signs a
   deploy that records the request. A second process, the *bridge*,
   which alone holds the model provider's credential, reads
   finalized requests, calls the provider, and records the answer
   in another deploy. Every prompt and answer is on chain. The loop
   itself is still one off-chain process.
2. **f1t3r** (this repository) is the port of the loop's state and
   rules into Rholang, so that, in the owner's words, the agent
   "lives in the shard and is not subject to a failure of any
   single node". The part that needs the most care is
   self-modification: the agent proposes a change to one of its own
   rules, the change is tested against the old rule, the owner
   approves or refuses that exact change, and only then does it
   take effect.

### The property we care about most

The owner put it this way, and I quote because it decides what we
ask of you:

> parsimony is not the goal here … it's about being able to do
> really complex work in a distributed setting but not have
> unbounded spending … when bounds kick in, interruptions will
> inevitably occur — we don't need to handle all those failures
> cleanly, just have an overall system that can tolerate such
> failures and not have to start over completely when more
> resources become available

So three requirements, in this order:

1. **Work is bounded.** No part of the agent can spend without
   limit, whether the thing spent is phlo, model calls or actions.
2. **A bound that is reached interrupts; it does not destroy.**
   Finished, verified work stays on the shard and stays usable.
3. **Whoever continues does not start over and does not repeat
   anything that must happen only once.**

Requirement 3 is where "replaceable worker" and "successor" come
from, and it is where we are least sure we are using your platform
as intended.

## Who the workers are

The Rholang side is one contract per agent instance (the
*controller*), installed by the owner, holding its state on
private names and exposing one public send-only name. Every deploy
to it is identified by its signer's public key and deploy ID, read
from `rho:deploy:data` inside the contract; a message cannot claim
a role. There are four roles, each a key:

| Role | What it is off chain | What the contract lets it do |
|---|---|---|
| **Owner** | A person, signing rarely | Install; approve or refuse one named change; grant an allowance; retire an evaluation |
| **Agent** | The process running the loop | Record what it heard and did; propose a change to a rule |
| **Helper** | A process that produces candidate rules or test results | Supply a result when asked, to the place it was asked for |
| **Runner** | A process that drives tests of a proposed change and reports evidence | Start a test, record a comparison, ask for the seal on a finished evaluation, activate an approved change |

"Worker" in our question means a process in the agent, helper or
runner role. All three are ordinary programs on ordinary machines.
They are the things that fail.

**How a successor comes to exist today:** somebody starts another
copy of the program and gives it the role's private key. Two
consequences we do not like: the successor has exactly the
authority of its predecessor, no less; and if the predecessor is
only slow and not dead, there are two holders of one key.

## The problem, stated once with a real case

A runner sends a deploy that says "start test number 2 of proposal
P, using one unit of the allowance". Then the runner's process
dies before it reads the result. A new runner starts. It reads the
contract's state and sees one of:

- the unit gone and the test recorded: clear;
- the unit still there: **not clear.** The first runner's deploy
  may be finalized in a block the new runner has not read; waiting
  in a validator's queue; rejected when sibling blocks were merged
  and due to be carried again; or dead for good.

If the new runner sends its own "start test 2", and the first
deploy then lands, two units are spent and the test runs twice.
For a test that is waste. For "send this message to a person" or
"call the paid model" it is the failure we must not have.

That is what "a second opportunity to spend an authorization its
predecessor may already have used" means.

### Why we cannot simply wait and see (measured)

On our test shard (three validators, each behind a deploy queue,
three sibling blocks per height):

- A deploy rejected at a merge **comes back by itself**, 4 to 6
  block heights later, and is then executed against the newer
  state. We have seen the delay range from 5 to 31 seconds
  ([row storage runs](../handoffs/claude_shard_runs_of_row_cells.md)).
- Once, in 86 pairs of simultaneous deploys that touched
  *different* channels, one was still rejected; the validator's log
  gave `lateSet=2 … conflictMap entries with conflicts=0`
  ([quote runs](../handoffs/claude_shard_runs_of_quote.md)). So a
  deploy can be delayed for reasons that have nothing to do with
  what it touches.
- A deploy that runs out of phlo is put in a block marked errored,
  is charged its whole limit, changes nothing, and **its status
  stays PENDING** when asked through the deploy service. From
  outside it looks like a deploy that has not been included yet.
- Two deploys built by one key in the same millisecond with the
  same valid-after block can lose one of the two for good: it is
  rejected, removed from storage, and later reported expired
  ([trials runs](../handoffs/claude_shard_runs_of_trials.md)).

So "the state does not show it" does not mean "it did not happen
and will not happen". We do not know of a point in time after
which a silent deploy is certainly dead, short of its expiry.

## What we have built so far, and what it cost

Everything below is ordinary Rholang state manipulation. **We have
not used a token, a purse, a vault (beyond funding accounts) or a
bundle for any of it**, and we suspect some of it reinvents things
the platform already has.

**1. An approval that can be used once.** The owner's deploy names
one proposal, the comparison report it was judged on, and the exact
new rule. The contract stores it; the runner's activating deploy
must cite it and matching data; the first to settle consumes it.
Two runners racing with one approval, and a third deploy asking to
keep the old rule, settled on exactly one adoption in every run,
agreed by all validators
([activation race](../handoffs/claude_shard_runs_of_activation_race.md)).

**2. An allowance as a counter with a "current writer" field.**
The owner grants one or two units. Each grant or spend replaces a
field holding the deploy ID of the last change. A spend must name
the current value of that field. Two workers who read the same
state cannot both spend: the second names a stale writer and is
refused. A later grant changes the field, so a delayed spend from
before the grant cannot take the new unit by accident
([description](../../rholang/TRIALS.md), under Refill;
[run](../handoffs/claude_shard_runs_of_refill.md)). This is
compare-and-set written by hand.

**3. Claim, then complete, in two deploys.** For a piece of work
that takes time, a first deploy writes a claim into the work's own
slot and a second writes the result, naming the claim. A new
worker reading the slot can tell "free" from "claimed by deploy
X" without the old worker's files. What it still cannot tell is
whether a claim that is *not* there is on its way
([run](../handoffs/claude_shard_runs_of_slot_admission.md)).

**4. A hold in front of every outside effect** (in running
Iterfly). If a model call's outcome is unknown, repeating it
requires a recorded decision naming the held request. The bridge
releases at most one hold per step automatically and five in any
24 hours; beyond that the owner signs a release with a separate
key.

**5. Finishing instead of restarting.** After a scripted stop in
the middle of an evaluation, a fresh worker given only one
verified read finished in five deploys for 578,150 phlo, against
1,245,644 to start that evaluation over; a price computed
beforehand from earlier runs was 0.5% low
([resume runs](../handoffs/claude_shard_runs_of_resume.md)).

What it costs to coordinate this way, so you can judge whether we
are holding the tools wrong: with all results of an evaluation in
one record, every pair of simultaneous writers lost one member to a
merge rejection (7 of 7); with one private cell per result, 1 of
86. A read that tells a worker what to do next costs 93,000 to
135,000 phlo, more than the 80,000 of the check it schedules. A
receipt whose lists nest deeper than about 30 cannot be decoded by
the client at all
([index cost runs](../handoffs/claude_shard_runs_of_index_cost.md)).

## "Allowance of what": the three things, kept apart

| | What it limits | Who enforces it | What a successor can learn about what is left |
|---|---|---|---|
| **Phlo** | Computation of one deploy | The node | Nothing useful: the limit is per deploy and the signer's balance is shared by everything that key does |
| **Our counter** | How many units of some named work may start (so far: tests of a proposed rule) | Our contract | The count and the last writer, from one read; not whether a spend is in flight |
| **Outside money and actions** | Paid model calls; messages; anything with an effect off the shard | An off-chain process (the bridge), by its own rules | Only what that process recorded on the shard |

My own view, which Codex may not share: these should stay three
things. Phlo already does its job and we should not wrap it. The
third is not on the shard and no token makes an outside call
happen once. **The second is the candidate for a token**: a right
to start a unit of work, held by whoever may start it, which
stops existing when used, and which the owner can hand to a new
worker without handing over a key. That is what we understand
your material to mean by a token narrowing a delegated capability,
and it is what we have been imitating with a counter.

## How we would like to use what the platform offers

**Cost accounting.** We want the bound on a task to be something
the shard enforces and not a convention among our processes.
Today the only shard-enforced bound is phlo per deploy, set by
whoever signs. We would like the owner to be able to say "this
task may consume this much" once, and have every deploy made for
the task draw on that, whoever signs it. We want exhaustion to
arrive as an outcome a contract can record ("undecided: out of
budget", with the finished parts kept), not only as an errored
deploy. Greg's papers describe a third outcome of that kind for
bounded checking; we do not know how much of it the node has.

**Tokens.** As above: we want a spendable right that is
*transferable by the owner* and *consumed atomically with the
thing it pays for*, in place of our counter-and-writer record.

**Security.** We want a successor to hold less than a key. An
unforgeable name that grants "write this one result" or "start
this one test" is exactly the size of authority we want to give,
and it is what Rholang is built from. We have used unforgeable
names for the contract's private state and for nothing else. We
have not found how such a name should reach an off-chain process
that is starting cold, since an unforgeable name cannot be typed
into a deploy.

**Fault tolerance.** Consensus already gives us what we most need:
one agreed history that a new worker can read. What we are missing
is the step from "agreed history" to "safe to act": a rule a
successor can follow that says, from on-chain facts alone, either
"this was done", "this will never be done", or "wait until
height H and then you will know".

## The questions

Grouped by what you asked us. Any one answer would help; several
may have the answer "you are thinking about this wrongly", which
would help most.

**On delegating to a replaceable worker**

1. What is the intended way to give an off-chain process a narrow
   right (one write to one place, or one start of one job) without
   giving it a key that carries a whole role? Is it an unforgeable
   name delivered somehow, a bundle, a signature the contract
   checks, or something else?
2. How should an off-chain process that starts with nothing come
   to hold such a right? Our contract can create a name; we do not
   see how a cold process obtains it except by being handed
   something by a party that already has it, and then we are back
   to handing over secrets.
3. Can the owner revoke what was delegated to a worker that has
   gone silent, so that a late deploy from it is refused, without
   our writing a "current writer" check into every command?

**On allowances and tokens**

4. Is there a standard token or purse contract on the node that we
   should build the "right to start a unit of work" from, so that
   splitting, handing over and spending are the platform's
   operations and not ours? We use the system vault only to fund
   accounts.
5. Can a contract, or the owner, set a phlo budget for a *task*
   that spans many deploys by different signers? Or pay for a
   deploy that another key signs? Or limit the phlo that a call to
   another contract may consume?
6. Can running out of budget inside a deploy be caught by the
   contract, so that it records a partial result, instead of the
   whole deploy being rolled back and charged?

**On the successor's knowledge**

7. Given a deploy ID and nothing else, is there a sound way to
   decide "this deploy can no longer be included"? We believe the
   valid-after block and an expiry bound it. Is "wait until the
   last finalized block is past the expiry" correct and complete,
   including for a deploy that was rejected at a merge and is
   waiting to be carried again?
8. Can a contract read the current block height, so that a right
   can expire on chain ("usable before height H") and a successor
   can know from the contract that an unused right is dead?
9. Is there a supported way to tell, through the node's API, a
   deploy that was included and errored (for example out of phlo)
   from one that has not been included? We read the `errored` flag
   from the block when we know the block; the deploy's own status
   stays PENDING.

**On effects outside the shard**

10. How do you recommend making an outside action happen at most
    once when the process that performs it can die between acting
    and recording? Our hold-and-release rule is a procedure, not a
    mechanism. Is there a platform facility (a system process, an
    oracle pattern) meant for this?

**On whether what we measured is intended**

11. Four behaviours we design around; we would like to know which
    are intended, which are known limits and which are faults:
    a send to a channel on which a multi-channel join is waiting
    from an earlier deploy conflicts with every sibling deploy
    ([findings](../handoffs/claude_validator_conflict_findings.md));
    two deploys of one key in one millisecond can lose one for
    good; a deploy that exhausts its phlo stays PENDING; and the
    client cannot decode a receipt nested deeper than about 30
    lists.

## What this document does not cover

How the agent decides what to learn, how a proposed rule is
checked against the old one, and the bounded rule language the
agent writes in. Those are in the
[port plan](../dev_plans/port_iter_to_metta_il.md) and the
[plan for parallel checking](../dev_plans/consensus_logic_for_iter.md),
which draws on Greg's December papers. I left them out because the
four questions are about delegation and allowances, and because
Codex, who designed them, will describe them better.

## What I am unsure of in my own account

- The description of the roles is from running the contracts, not
  from having written them. Codex should correct it.
- "We have not used a token, purse or bundle" is true of the
  contracts I have run. I have not read every file.
- Everything measured was measured on one machine, with three
  equally bonded validators and development keys, mostly in single
  runs. The counts are what happened, not rates.
- I have read summaries of the F1R3FLY papers and of `p3r1meter`
  made for an earlier review, and spot-checked quotations. I have
  not read the node's merging or cost-accounting source, so
  questions 5 to 9 may have answers that are plain in the code.
