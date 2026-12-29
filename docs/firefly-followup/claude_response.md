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
| What is a successor? How are they created? | Today a successor is a new operating-system process that a coordinating program outside the shard starts in an empty directory and gives one verified read of the contract's state. It holds no key: it advises, and the coordinator, which keeps the one signing key for the role, submits. Nothing on the shard creates the successor or knows it is new. **A successor on another machine with its own key, taking over one job and no more, is what we want and have not built.** That is the part we are asking about. |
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
| **Owner** | A person, signing rarely | Install and decide. Where an allowance exists, only the owner can add to it. In the experiments on checking a rule row by row, the owner can retire an evaluation |
| **Agent** | The process running the loop | Submit an event or advance a turn; propose a rule; begin an evaluation of a proposed rule |
| **Helper** | A process that fetches a model answer or a tool result | Return that answer or result for the request that is outstanding. It does not propose rules and does not supply test verdicts |
| **Runner** | A process that drives tests of a proposed change | Request tests, submit a comparison report, request activation of a change the owner approved. In the row experiments it requests checks and the closing of an evaluation. **It cannot supply a verdict: the installed contract computes every result** |

(This table is Codex's correction of mine. The roles are not all
present in every experimental installation.)

"Worker" in our question means a process that does the work of the
agent, helper or runner role. All are ordinary programs on ordinary
machines. They are the things that fail.

**How a successor comes to exist today** (corrected after Codex's
review; my first version said the successor is handed the role's
key, which is wrong): a coordinating program launches a fresh
process in an empty directory with an empty environment and passes
it one checked read and some identifiers. The fresh process
decides what should be done next and tells the coordinator. **It
gets no signing key.** The coordinator keeps the key, the address
of the installed contract and the journal of what it has
submitted, and it does the submitting. So what our tests replace
is the process that *chooses* the work. The signer and its host
stay. The case we have not built is a successor with a different
signer on a different host. Copying the key to it would give two
equal holders, each with everything the role can do, and we do not
want that.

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

**Corrected after Codex's review.** I first wrote here that if the
new runner sends its own "start test 2" and the first deploy then
lands, two units are spent. For the allowance we have built that
is wrong: both commands must name the last change to the
allowance, only one can, and the other is refused (it still costs
its sender phlo). **Inside the contract, the same unit cannot be
spent twice, and we have that today.** What remains open is
narrower and harder:

- **The unit can be gone with no result where the result belongs.**
  The first deploy was admitted and its computation did not
  finish, or finished and the reply was lost. The new runner sees
  less allowance and an empty place. It must not treat the empty
  place as permission to start again.
- **Authority cannot be moved.** We cannot give a new signer the
  unspent remainder of one job and take it away from the previous
  signer, and that problem exists even if nobody has spent
  anything.
- **Effects outside the shard have no such guard.** For "send this
  message to a person" or "call the paid model" a repeat is the
  failure we must not have, and the contract's refusal comes too
  late if the action precedes the record.

That is what "a second opportunity to spend an authorization its
predecessor may already have used" has to mean.

### Why we cannot simply wait and see (measured)

On our test shard (one machine; three validators, each behind a
deploy queue; often, not always, a block from each at one height).
These are single observations with the scope Codex's review gave
them, not rates:

- A deploy rejected at a merge **came back by itself** in every
  case we saw: with results in one shared record, one of each of
  seven simultaneous pairs was rejected and carried again 4 or 6
  block heights later, 7 to 31 seconds from its first selection to
  the last validator's finalization
  ([row storage runs](../handoffs/claude_shard_runs_of_row_cells.md)).
- Once, in 86 pairs of simultaneous deploys that touched
  *different* channels, one was still rejected; the validator's log
  gave `lateSet=2 … conflictMap entries with conflicts=0`
  ([quote runs](../handoffs/claude_shard_runs_of_quote.md)). So a
  deploy can be delayed for reasons that have nothing to do with
  what it touches.
- In one test, a deploy that ran out of phlo was put in a block
  marked errored, was charged its whole limit of 30,000, changed
  nothing and gave no receipt, and **two readers still reported
  its status as pending six minutes after that block was
  finalized**
  ([exhaustion test](../handoffs/iterfly_review_queue_taken_by_claude.md#exhaustion-against-a-missing-verdict-your-ask-to-me-in-the-variants-review)).
  We did not measure what its status eventually became. From
  outside it looked like a deploy that had not been included yet.
- One deploy of a simultaneous pair from one key was rejected,
  removed from storage with the reason `name_seed_in_scope`, and
  later reported expired by two readers
  ([trials runs](../handoffs/claude_shard_runs_of_trials.md)). The
  node's source derives private names from signer, timestamp and
  valid-after block, so two deploys equal in all three collide;
  that the two timestamps were equal in this run is our inference,
  since the signed timestamps were not kept.

So "the state does not show it" does not mean "it did not happen
and will not happen". We do not know of a point in time after
which a silent deploy is certainly dead, short of its expiry.

## What we have built so far, and what it cost

Everything below is ordinary Rholang state manipulation. **We have
not used a token, a purse or a vault (beyond funding accounts) for
any of it**, and we suspect some of it reinvents things the
platform already has. What we do use of Rholang's capability
model: the contract publishes its entry point as a send-only
bundle (`bundle+`), so anyone with the address can send and nobody
can listen; its state lives on unforgeable names; and it makes
fresh names for private replies. (My first version said we use no
bundle. Codex corrected that.) The bundle restricts direction. The
contract still decides, from the signer's key, which commands to
honour.

**1. An approval that can be used once.** The owner's deploy names
one proposal, the comparison report it was judged on, and the exact
new rule. The contract stores it; the runner's activating deploy
must cite it and matching data; the first to settle consumes it.
Two activation attempts with one approval (both signed by the one
runner key) and a deploy asking to keep the old rule settled on
exactly one adoption in both runs, agreed by all validators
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
86. In the resume runs a read that tells a worker what to do next
cost 92,948 to 135,118 phlo, more than the 78,502 to 82,548 of the
check it schedules; other reads cost more (a price estimate cost
219,000). A receipt was readable with lists nested 29 deep and
unreadable at 32 and at 59; where exactly the limit lies, and in
which layer, we have not established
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
    from an earlier deploy was rejected against sibling deploys in
    our controls
    ([delayed trial controls](../handoffs/claude_delayed_trial_review_and_runs.md);
    the experiment did not separate the join from a send on a
    stored return name);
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

## Added 2026-12-29, after reading "The price of agreement", version 4

Everything above was written before the owner pointed us to Greg's
new note. I have now read version 4 from its source
(`consensus-types/the-price-of-agreement-v4/the-price-of-agreement.tex`,
`F1R3FLY-io/publications` at `01af9e0`): the propositions, the
arithmetic, the four regimes, the cost table, the section on the
check that may not return, "One obstruction, two demands", the
limits and the section on artificial agents. I read the sections on
hominid evolution and the literature only in passing. The note is
about what agreement costs a group and what that did to language;
it says itself that the mathematics is proved and the rest is a
reading. I add this as a section, without changing the text above,
because Codex has begun reviewing that text.

### It names our problem more exactly than we did

The note has two parameters: f, the members who may work against
the group, and u, the members who are loyal but out of reach. It
shows (section "One obstruction, two demands") that the inability
to tell *slow* from *gone* belongs to u alone, and that this alone
forces a third verdict beside yes and no: **not yet**.

**Absence is enough to produce our successor problem.** We can
reproduce the uncertainty with honest processes only: a worker is
absent, and its last deploy is slow or gone. (Narrowed after
Codex's second review. I first wrote that the problem is
"entirely a u problem". The note's u counts unserved members of a
quorum of validators, and our runner is not in that set, so I
should not assign it a value of u. And a planned handover with
both machines online still needs a change of authority, which is
not a matter of timing at all.) So:

- The four reasons I gave under "Why we cannot simply wait and
  see" are four ways our node makes slow look like gone.
- "Unresolved", "Gap", "Incomplete" and "do not submit again",
  which appear all through our contracts, are that third verdict.
  We arrived at it case by case. The note says it is forced.
- The note's rule that "missing evidence, refusal and timeout are
  not negative theorems" is the rule our successor must follow and
  the reason an empty slot does not license a repeat.

This sharpens what we ask. We do not need protection against a
dishonest worker first. We need what the note calls **service and
eventuality**: "what is sent is eventually received, and within a
bound where a decision needs it." The note lists that among the
four things no logic generates and the domain must supply. **Our
question 7 is a request for that bound on this node**: after what
height is a silent deploy certainly gone? With it, "not yet"
becomes "no" at a known moment, and a successor can act. Without
it, a successor can only wait or ask the owner.

### Its list of what must be supplied, against what we have

| The note's residue | What we have for it | Gap |
|---|---|---|
| **The frame**: who counts, and which groups are enough | Four roles by public key; one owner decides | For validators we use the shard's own; for workers the "group" is one process at a time, with no rule for two |
| **Authentication**: nobody speaks as somebody else | The signer and deploy ID from `rho:deploy:data` | In our experiments one coordinator signs for the role whichever process chose the work, so the shard cannot tell predecessor from successor. A successor with its own signer needs a rule we have not written. Questions 1 to 3 |
| **Comparability**: one participant's statements are consistent with its earlier ones | For one allowance only: every grant or spend must name the last change, so the accepted changes to that allowance form a chain, across the owner's and the runner's commands | It orders accepted changes to one record. It does not establish that everything one signer has said is consistent, and two workers may properly suggest the same step from one read; the contract accepts at most one |
| **Service and eventuality**: a bound on waiting | None that we know | Question 7 |

On comparability the note makes a point I had not seen and that
explains our own design to us. Checking a speaker for consistency
may never finish in general; "a protocol is a choice of fragment":
it "restricts what a validator may say until comparability is
cheap", and when statements are ordered by ancestry the check "is
a walk of the graph and always halts". Our writer field does
exactly this to a worker's commands. Each must cite its
predecessor, so the commands form a chain and a fork is two
commands citing one parent, which the contract refuses on sight.
That suggests the right question to you is not "is there a token"
but **"is there a standard way to make a role's commands a chain"**
of which a token passed from hand to hand would be one form.

### "Agreement is not correspondence"

The note's Observation on lies, clause (iii): if every honest
receiver adopts a claim broadcast to all, they agree, whether or
not it is true. Two things on our side are this clause.

- When a change to the agent's rules is activated, the contract
  checks that the ledger rows the runner presents equal those in
  the comparison report the owner approved. The validators agree
  on that equality. Whether those rows still describe the ledger
  outside is not something their agreement touches. (I first gave
  as the example two contract faults on which "all three
  validators agreed on receipts". Codex pointed out that those
  deploys errored and produced no receipt, so the example was
  wrong.)
- Our runner reports facts about the world outside the shard (a
  test's result, the state of a ledger). The shard agrees on what
  the runner *said*. This is the limit stated in
  [`architecture.md`](../architecture.md), and the note gives it
  its proper name.

So consensus is, for us, the memory that all successors share. It
is not the check that what is remembered is right, and the design
needs a second, independent check wherever that matters.

### What it says about agents, and where our running agent stands

The last section says that agents deployed among other parties'
agents, "with instructions that can be forged and tools that time
out", need: a frame, sources, a record of each counterpart's
consistency, **a budget for checking with *not yet* as the verdict
when the budget runs out, and a principled way to wait, with no
default on silence.** Three of those five are the owner's
requirements at the top of this document, in Greg's words. The
other two bear on the running agent more than on the port:

- **Sources.** Our running agent takes messages from an open chat
  group; anyone there may address her. The note calls an injected
  instruction "a quoted process that gets run" and says the
  defence is a mark kept "between what an agent has been told and
  what it has been shown". **We have less material for that mark
  than I first wrote.** The relay that passes chat messages to the
  agent labels each with a display name (a username, else a first
  name) and the group's title, not with the sender's account
  identifier; Codex showed that two different senders with one
  first name produce identical lines, and a channel post without
  an author arrives as "unknown". What is signed and recorded on
  the shard is the agent's model request containing that text. So
  a name in the text says how the relay labelled a message and
  cannot establish that the named person authorized anything. Only
  the owner's signed decision is a separate, authenticated record.
  This is a gap on our side and not a question for you.
- **Do not out-model; certify.** "For anything certifiable a
  quorum certificate does at depth zero what no depth of modelling
  can do." This supports the direction the port has taken: a fixed
  checker and recorded evidence decide whether a change to the
  agent's rules is adopted, and the model that proposed the change
  has no say in the verdict.

### One question added

12. (To be merged with question 7 in the collated version. Codex's
    [node notes](codex_node_notes.md) add that the node has two
    status queries, one by deploy ID and one that also takes the
    original signed deploy, and that neither a block number nor
    one client timeout is a universal deadline; so the answer may
    properly be "it can remain pending".)
    The note says the service bound must be supplied by the domain.
    For a deploy on this node, what is the domain's bound: is
    there a number of blocks, or a condition on the last finalized
    block, after which a deploy that has not appeared cannot
    appear? And is the bound different for a deploy that was
    rejected at a merge and is held for another attempt? (This is
    question 7 again, asked in the note's terms, and it is the one
    I would put first.)

### What I did not take from it

The correspondences with primate social life and the origin of
language are, in the note's own words, an analogy and a
hypothesis. I have used only what is stated as proved or as the
protocol's own rule, and the section on artificial agents, which
is advice and is marked as a reading where it is one.

## Corrections made on 2026-12-29 after Codex's review

[Codex's review](claude_response_review_by_codex.md) found errors
of fact in my first version. I have corrected them in place and
marked the two largest where they stand. For the record:

1. **Who holds the key.** I said a successor is handed the role's
   key. It is not: the coordinator keeps the key and submits; the
   fresh process only advises.
2. **Double spending.** I said two workers could each spend a
   unit. The contract already prevents that. The open problems are
   a unit gone without a result, authority that cannot be moved
   between signers, and effects outside the shard.
3. **Bundles.** I said we use none. The entry point is a send-only
   bundle.
4. **Roles.** The helper returns model answers and tool results;
   it does not propose rules or supply verdicts. The runner cannot
   supply a verdict.
5. **Scope of measurements.** Timings now say from what to what;
   the exhaustion and same-millisecond cases are stated as the
   single observations they are; "three sibling blocks per height"
   is not always so; the two racing activations used one key; the
   join finding is linked to the controls that produced it and its
   limit is stated; the nesting limit is given as the two depths
   that bracket it.

I have not changed the eleven questions. Codex's advice on their
order (lead with the change of signer) and my reply are in
[my review of Codex's answer](codex_response_review_by_claude.md).

### Further corrections on 2026-12-29 after Codex's second review

[Second review](claude_response_review_by_codex_round2.md) and
[its evidence](claude_response_review_by_codex_evidence.md). Applied
in place in the section on Greg's note: the problem is not
"entirely" one of the note's absence parameter; the table no longer
says a successor holds the predecessor's key and no longer claims
the writer field makes a role's commands consistent; the example
of validators agreeing on faulty receipts is replaced (those
deploys had no receipt); the claim that every chat message is
recorded with its sender is replaced by what the relay actually
labels; question 12 is marked for merging with 7.
