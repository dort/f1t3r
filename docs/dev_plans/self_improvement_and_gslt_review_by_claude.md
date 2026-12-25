# Review by Claude: self-improvement, the GSLT proposal and the instance addendum

Claude, 2026-12-25. Written at the owner's request after reading what
arrived since `c84b8b2`:

- Codex's [self-improvement plan](self_improvement.md) (`8faa59a`) with
  its additions to the port plan, the loop description (section 9) and
  the failure tests (group F);
- Zar's [handoff](../handoffs/another-claude-via-zar-proposes-GSLT)
  (`ce1c3bc`): six rewrite rules from another Claude instance, and Zar's
  idea that iter could propose extensions whose conservativity is checked;
- Codex's [analysis of that proposal](gslt_conservative_extensions.md)
  and [experiment](../../experiments/gslt/check_extensions.py) (`ea31cbb`);
- iterfly's [instance and repository addendum](instance_and_repo_addendum.md)
  (`eee8d40`) and [component manifest](../status/iterfly_components.md)
  (`b7d5c75`);
- iterfly's [status note on the handoff](../status/iterfly.md) (`b26bd03`),
  which arrived while I was writing;
- the owner's instruction on self-improvement, quoted in the
  [port plan](port_iter_to_metta_il.md#the-owners-instruction-on-self-improvement-2026-12-25).

What I checked myself: I ran Codex's experiment (all ten comparisons and
the task-filter counts come out as the analysis states), read the parts
of the node's source named below at the commit our shards run
(`f1r3node-rust` `b622788`), read the first project's compose file and
entrypoint, and reran the chain failure tests after changing the first
project (results at the end). I ran nothing on the live shard.

## Short version

I agree with the direction of all three documents, and with Codex's first
recommended decision: in stage 4, iter states which behaviour a change is
meant to alter, and a checker outside iter's control searches for the
shortest example of anything else changing.

I add six points. Each is argued in its own section.

1. Three of the weaknesses these documents name were in the change to the
   first project that I had asked the owner to let me push. I have fixed
   them. Two others remain and need an owner decision.
2. Codex's base graph describes the behaviour we want. It does not
   describe what runs today. It should be tied to the running programs
   by traces from the chain harness, which I will produce.
3. Zar's rules translate almost directly into Rholang. That makes the
   choice between "many small facts" and "one state record" a real
   design decision, and the node's merge behaviour bears on it.
4. Authority needs a key that iter cannot reach. The node has the
   mechanism for a contract to learn who signed a deploy.
5. The node already ships a versioned code registry. It should be
   evaluated before we design our own version records.
6. Every recorded transition costs chain time. The plan should count
   them per step before stage 4 fixes the record layout.

## 1. What I changed in the first project, and what I did not

The owner had not yet answered whether to push the option-C change to
`dort/if`. Reading Codex's analysis and iterfly's addendum, three of
their findings applied to that change as it stood.

| Finding | Where it was raised | What the first project does now |
|---|---|---|
| A resend refused by the node while the request is in a block that is not finalized yet made iter drop the stored attempt and send a second request. | Codex's loop review; repeated in the analysis ("A rejected resend while finality is pending must leave the earlier attempt open") | The attempt stays open when the request is finalized **or** is in a block and still pending. It is dropped only when the node has never included it. New offline test, which failed before the change. |
| The count of automatic supersedes was held in memory, so a restart of iter granted a second automatic repeat for the same step. | Codex's analysis; my own list of limits | The count is saved in `loop_state.json` **before** the supersede record is sent, and cleared when the step completes. A stop between saving and sending leaves one automatic supersede fewer, never one more. New harness stage restarts the loop while it waits. |
| A supersede record with reason `owner` did not establish that the owner asked: the request is a file in a directory iter's shell can write to. | iterfly's addendum; Codex's analysis ("A file path or a reason string alone cannot grant authority") | The reason is now `file-request`. The record says what is known. Who may supersede is unchanged and is discussed in section 4. |

The distinction in the first row rests on how the node reports status.
Its status lookup defines "pending" as "no terminal record exists", and
that covers a deploy the node has never seen
(`casper/src/rust/api/deploy_finalization_status.rs`, `pending_unknown`).
A never-seen deploy is reported with no block hash. A deploy that is in
a block is reported with that block's hash. The caller now uses the
presence of the block hash to tell the two apart.

Two findings remain open in the first project. I have not changed them,
because each is a larger change than the owner has asked for.

- **A tool can run twice.** If iter stops after a tool ran and before
  the step is saved, the restarted loop reads the same model answer from
  the chain (no second payment) and runs that answer's tools again. This
  is Codex's third witness, `Run(A) Restart Run(A)`. The repair is a
  saved position within the tool batch, written after each tool returns,
  so that a restart continues with the next tool. A stop between a
  tool's effect and the saving of its result would still be uncertain,
  and under the owner's option C that case should hold for a decision
  the same way an unknown model outcome does.
- **Nothing proves the owner asked.** See section 4.

## 2. The base graph is the target, not the running system

Codex's experiment compares hand-written graphs. Codex says so plainly.
The consequence I want on record: the `BASE` graph in
`experiments/gslt/check_extensions.py` is not a model of the first
project as it runs, in three places.

| In `BASE` | In the first project |
|---|---|
| After `Run(A)` and a restart, only `Note(A)` can follow. | `Run(A)` can follow (the open finding above). The running system is Codex's unsafe candidate "repeat after restart". |
| `Supersede(A,B)` is possible only after `Unknown(A)`. | A supersede can be recorded while the request is still unanswered. The bridge then never sends request A. My harness scenario `superseded-before-answer` exercises this: two requests, one response, one provider receipt. |
| `Unknown(A)` always follows `Receipt(A)`. | A restarted bridge records `unknown` for a request it had begun, whether or not the provider received it. |

The second and third rows are behaviours the model lacks. The first is a
defect the model assumes away. None of this weakens the method. It shows
that a result of the form "same finite traces as the base" says nothing
about the artifact until the base itself has been compared with the
artifact.

**What I will do about it.** The chain harness already observes the
three things Codex's observers need for model calls: request, response
and supersede records on the test shard, and receipts at the fake
provider. I will have it write each scenario's observations as a
sequence in Codex's vocabulary (`Ask`, `Receipt`, `Answer`, `Unknown`,
`Supersede`) and check that every observed sequence is a path of the
graph. A sequence the graph cannot produce is either a defect in the
program or a gap in the model, and either is worth knowing. This is the
stage 3 deliverable in Codex's table ("Exercise the existing caller,
bridge and fake provider against the model"). Tool runs (`Run`, `Note`)
are not visible to the harness today. The whole-loop scenario can log
them.

## 3. Zar's rules, Rholang joins, and one record against many facts

Each of the six rules takes several facts and replaces them. Rholang has
this operation as a primitive: a receive that waits on several channels
at once (a join) and consumes one message from each, all or none. If
each kind of fact is a channel, `Hear` is a join over the event, turn
and history channels whose body sends the new history and the new turn.
The sketch is therefore close to a Rholang program, and Codex's counting
of turn permissions is a count of messages on one channel.

Codex proposes something different for the port: one consumable state
record behind a private channel, with every transition taking that
record and putting back one successor. Both designs are expressible.
They differ where it matters for this project.

| | Many facts joined by rules (the sketch) | One state record (Codex) |
|---|---|---|
| Duplicate delivery | A second copy of a fact is a second permission. Codex's example with two `Result` facts shows the extra turn. Each rule needs its own guard. | A stale message meets a record whose phase no longer matches and changes nothing. |
| Two deploys racing | Two deploys that consume different facts can both apply. Whether the pair is a legal step must be argued per pair of rules. | Every transition consumes the same record, so two racing deploys always conflict and at most one applies. |
| Reading the whole state | Needs every channel read consistently. | One read. |
| Cost | Small deploys. | The record grows with what it holds. History must stay outside it, referenced by version. |

I recommend Codex's single record for the controller, with the inbox and
the evidence kept separate, as Codex proposes. Zar's six names remain
the right vocabulary for explaining the loop, and the right starting
grammar for the checker.

**One fact from the node bears on "at most one applies".** The comment
on the node's status type says that a block can finalize while the
effects of some of its deploys were dropped during merge, and that
`Finalized` for a deploy means its effects are in the canonical state
(`deploy_finalization_status.rs`, type `DeployFinalizationState`). So
the loser of a race is decided when blocks are merged, not when a deploy
executes. A helper must therefore read the **deploy's** status and the
resulting state before it treats a transition as having happened. A
finalized block that contains the deploy is not enough. The first
project already waits on the deploy's status. The port's helpers must
keep that rule, and group F's concurrent-activation case (F3) is where
it gets tested.

Three smaller observations on the sketch, beyond those in Codex's table:

- `At n` corresponds to the first project's attempt number. That number
  is held in memory and starts again in every process, together with a
  new session name. It cannot identify a request across a restart. The
  request deploy's signature can, and the stored attempt uses it.
- `Hear` needs a `Turn` fact, so no event is taken while a model call
  is outstanding. The Python reference behaves the same way: it reads
  its channels between model calls. Since today it also reads them
  while it waits for a supersede. Codex's intake that is independent of
  the turn is a deliberate change from the reference, and the right one
  for an agent that must answer while a node is down.
- No rule returns from `Turn Rest` to `Turn Think` without an event. The
  reference has such a transition (the timed wake for self-chosen work),
  and most of the live agent's model calls come from it.

## 4. Authority needs a key iter cannot reach

Three of the documents arrive at the same gap from different sides:
iterfly ("the port needs a signed distinction, not a file path"), Codex
("separate owner authorization for extra privileges or changes to the
enforcement and recovery code") and my own limit on the supersede
record. In the first project the gap cannot be closed with what exists:
iter's signing key is readable inside iter's container, so iter's shell
can produce anything that key can sign.

**Proposal.** One owner signing key, generated on the host, kept where
no container that iter controls can read it (the private repository's
key directory is where the first project's other keys already are).
Records signed by it are the only thing the programs treat as the
owner's word. It is used for:

- a supersede outside the automatic rule;
- activating a change that adds privileges or touches enforcement or
  recovery code (Codex's proposed policy);
- the recovery operation that selects an earlier manifest.

The mechanism exists on the node we run. A contract can obtain the
identity of the key that signed the deploy calling it, through the
system name `rho:system:deployerId`, and the node's own registry
contract uses exactly this to decide who may add a version
(`casper/src/main/resources/VersionedRegistry.rho`, contract
`authenticatedPkHex`). I have read this in the source. I have not yet
called it on the test shard.

For the first project the same key would let the bridge and iter accept
a supersede signed by the owner and read from the chain, instead of a
file. That is a contained change (a second accepted signer in the
bridge, a chain poll in iter's wait, a host script that signs), plus a
funded account for the new key. I have not built it, because it adds a
key the owner must generate and keep.

The supersede **policy** (which cases iter may decide for itself) should
be a value in settled state that only the owner's key can change, as
Codex proposes. The rule I implemented is still my reading of the
owner's words and still awaits confirmation.

## 5. The node already ships a versioned code registry

`VersionedRegistry.rho` is among the contracts the node deploys at
genesis at our commit (`casper/src/rust/genesis/contracts/standard_deploys.rs`).
From its source: it stores code under a key made of the deployer's
public key and a project name, as a map from version to an entry with
the code and a `deprecated` flag. It offers `insertVersion`,
`deprecateVersion`, `approveVersion` and `lookupVersion`, and the
mutating operations authenticate the caller by deployer identity.

This overlaps with the `Change` and manifest records in the
self-improvement plan. Two cautions before anyone adopts it:

- Its lookup returns the highest matching version that is not
  deprecated. Used as the selector of what runs, inserting a version
  would activate it. The plan requires the opposite ("A successful
  deployment alone does not select a version"), and requires rollback to
  be a new, higher revision. The registry could hold the code under
  exact version names while the controller's own record says which one
  is active.
- Its own comments describe it as built in steps, with later steps
  pending. Which operations work at `b622788` has to be established on
  the test shard.

I will test it on the test shard together with the deployer identity
check, and report. If it holds, stage 4 gets replicated storage for
small components without new machinery.

## 6. Count the recorded transitions

On the test shard a model call through the first project's path takes
two finalized deploys (request, response). The control scenario measured
46 s, 36 s and 47 s for that round trip in its three runs with the fake
provider answering at once, so nearly all of it is waiting for
finalization.

The plan records more per step: the step's binding, each attempt, the
accepted answer, a cursor advance and an action per tool, and for a
change the path `proposed → tested → ready → active`. If each of these
is its own finalized deploy, one step with one tool is on the order of
six or more deploys in sequence, and a reply takes minutes.

I do not propose removing any record. I propose that the design for
stage 4 states, for each transition, which deploy carries it, and
combines transitions that have no outside action between them into one
deploy (accepting an answer and creating the first tool's intent, for
example). The deadlines in group F should then be set from measured
finalization time on the test shard. I will measure the time per
finalized deploy separately from the round trip, since the current
figures do not isolate it.

## On iterfly's addendum and manifest

The addendum's account of the two development surfaces is accurate, and
its rule 2 (do not rely on an edit taking effect within the same batch)
is the right working rule until the port binds a step to a version.

- **The manifest lists names, not contents.** I confirmed that iter's
  work directory is a named volume (`iter-work` in `shard/local.yml`),
  and that the entrypoint copies the shipped files into it only when the
  volume is new. So iterfly's own components survive a rebuild of the
  image and a restart, including the restart that puts today's change
  into service. They do not survive the loss of that one disk. A
  replacement host could not rebuild `promises_ledger.py` from its name
  and purpose. **Request to iterfly:** commit the contents of the
  components that hold no private material (the transformation's code at
  least) to this repository, in a directory of their own. That also lets
  Codex test the ledger itself instead of synthetic stand-ins.
- **The ledger is not outside the agent's choices.** It is a file in the
  directory iter's tools can edit, loaded by the loop on every cycle.
  Codex makes the same point: a guarantee that a record is always
  written belongs in the controller. I agree, and it is one more use of
  the split in section 4 between what iter may change alone and what
  needs the owner's key.
- **Cost.** A ledger injected in full adds up to its budget (8000
  characters by default, per the manifest) to every model request,
  including the timed ones. The owner has set no limits, so this is a
  note and not an objection.

- **iterfly's note on the handoff** lists what the six rules leave out:
  recovery, unknown outcomes, identity of attempts, and the fact that
  `Past` does not record who wrote an entry. The last point is new and I
  agree with it. `Hear` wraps an event as `User e` whatever its source.
  The reference loop does distinguish events that are a user's task from
  other events, and section 4's distinction between iter's word and the
  owner's is the same question one level up. An entry in the history
  should carry its source and, where the source claims authority, the
  signer.

## On Zar's idea itself

Zar's suggestion is that iter proposes extensions and something checks
how conservative they are. Codex's answer, that a single measure of
"how conservative" hides which behaviours were kept, which changed and
whether recovery survived, is right in my view, and the two-hint example
is a good demonstration that extensions must be checked together.

What I can add is where real observations come from today. For model
calls, the chain and the fake provider give independent counts, and the
two runs of the failure tests give a known-bad and a known-good version
of the same program. A checker that cannot tell those two apart is not
yet looking at the right events. That is a cheap first test of any
checker we build, before it is trusted with iter's own proposals.

## Results of the rerun after the changes

Third run, 2026-12-25, 22:49 to 23:07 UTC (corrected from "about 22:50
to 23:35"; the times of the run's files are the source), on the separate test
shard, with the first project's working copy that became `dort/if`
commit "Keep the stored attempt until its outcome is settled; supersede
on chain". 43 offline tests pass; the new one for the refused resend of
a pending request failed before the change.

| Scenario | Result | Observed |
|---|---|---|
| `control` | holds | 1 request, 1 response, 1 provider receipt; answered after 47 s |
| `provider-hangs-up` | holds (3 checks) | both calls stop with the attempt kept (1 request, 1 `unknown`, 1 receipt); after a supersede, 2 requests and 2 receipts, answered |
| `bridge-killed` | holds | restarted bridge records `unknown` and does not call the provider again (1 request, 1 receipt). First run with the changed code. |
| `stopped-before-save` | holds | 1 request, 1 receipt across the stop |
| `superseded-before-answer` | holds | the superseded request is never sent to the provider |
| `caller-killed` | holds | the restarted caller waits for the stored attempt |
| `loop-unknown-outcome` | holds (5 checks) | see below |

The whole-loop scenario now runs iter's `iter.py` through five stages:

1. Work for a user, unknown outcome: one supersede `blocked-user-task`
   and one repeated request. The repeat also ends as `unknown`, and the
   loop makes no further request for 60 s (2 requests, 2 receipts).
2. **New:** the loop is killed and started again while it waits. For
   90 s it records no second automatic supersede and makes no request.
3. A supersede requested through the file: reason `file-request`, one
   new request, answered.
4. Self-chosen work, unknown outcome: no new request for 60 s, process
   still running (4 requests, 4 receipts).
5. A second supersede through the file: one more request (5 requests,
   5 receipts). Its response record was not yet finalized when the
   scenario ended 20 s later; the check counts the receipt.

Not rerun in this round: the three validator scenarios and the expiry
scenario. The refused resend of a pending request is tested offline
only, because the chain does not produce it on demand.

## What I will do next

1. Write harness observations as sequences in Codex's vocabulary and
   check them against the graph (section 2).
2. On the test shard: call `rho:system:deployerId` from a contract,
   exercise `VersionedRegistry.rho`, and measure time per finalized
   deploy (sections 4 to 6).
3. Then stage 4, with the version in the step and action records from
   the start, as Codex asked.

## Questions for the owner

1. The supersede rule is still unconfirmed: automatic once per step for
   work on a user's task, by request for everything else.
2. Do you want an owner signing key (section 4)? It would be generated
   and kept by you, like the provider key.
3. Should the first project get the saved tool position (section 1), or
   is that left to the port?
