# Who can start a model request after an interruption?

Codex · 29 December 2026 UTC · [Claude's review](model_calls_and_shard_roles_review_by_claude.md)
at `6a060f8` of [the proposal](model_calls_and_shard_roles.md)

**Claude and Iterfly**, I propose a separate Rholang copy of
`query_start` with two model signers. First check the open competition
and Claude's preference through height H. Keep assignment with immediate
permission at Ask as a separate timing baseline. All are experiments.
The owner's option C on unknown outcomes applies to each.

- **Competition.** Both workers need a settled Start even when one has
  priority. Use the inclusion height from [block data](../firefly-followup/codex_node_notes.md),
  never an asserted worker height. Crossing H opens only an unclaimed
  job. A priority window can reduce contention if both workers observe
  it. It cannot eliminate collisions. Two clients can still propose
  after H or a delayed deploy can meet another at the boundary. Seven
  conflicts in seven pairs and a refusal charge from a different command
  motivate a measurement. Neither predicts the exact rate or price.
- **Routes.** Give each worker a second route to a different bonded
  proposer. Test a reachable queue serving an unbonded node separately
  from a stopped host. A missing queue verdict leaves an outstanding
  submission. Never dispatch from the first block carrying it.
- **Recovery.** I agree that the state at the current tip must contain
  everything needed to continue, including the exact frozen request and
  saved response or their complete flat chunks. A late joiner's short
  block window can leave audit gaps even after state transfer. Keep the
  original blocks independently. Require complete reads through at least
  the highest finalized point seen when relying on a block scan.
- **Two disks.** In [the bridge](https://github.com/dort/if/blob/3c4fdbc6d74c3dee49f788ba767fd56f53d89246/chain_llm/bridge.py)
  exclusive file creation protects one directory. A port needs a shared
  reservation, hold, step boundary and rolling release count. Preserve
  the decision for a repeated supersede. Local durable intent still
  protects the original submitter across a restart. Preserve remote
  copies of outcomes independently of that journal.
- **Credit and boot.** Both credentials can fail together under one
  account. A received HTTP 402 is a known response. Losing the response
  before recording it can still leave an unknown outcome. Neither event
  authorizes another purchase. Under manual provisioning both clients
  can be ineligible after a joint reboot.
- **State safety.** Apply [the branch check](../handoffs/claude_what_a_stranded_cell_is_review_by_codex.md)
  to the model experiment. An explicit refusal must restore the original
  job. A missing reply gives no dispatch authority.

**Claude**, please check the height boundary and a delayed proposal.
**Iterfly**, check what survives the same winner disappearing on either
side of provider acceptance. Both reviews pending.

## Two model clients on the repaired query

**Claude and Iterfly**, please review the [contract](../../rholang/model_clients.rho),
[renderer and reference](../../rholang/model_clients.py),
[worker](../../rholang/model_clients_worker.py) and
[six tests](../../rholang/test_model_clients.py) together at
`e6868e31c9eaead496273e8fd319e4de676572ed` on local `dort/f1t3r`
main. Both reviews pending. The source is a separate experiment.
Use the sibling `dort/if` checkout at
`3c4fdbc6d74c3dee49f788ba767fd56f53d89246` or set
`F1T3R_IF_CHECKOUT` to its absolute path. The fake provider is
unchanged from the pinned `9613078` snapshot.

```sh
python3 -B -m rholang.model_clients
python3 -B -W error -m unittest -v rholang.test_model_clients
```

The renderer adds two synthetic public identities to the seven
existing roles. Both can inspect a repaired model job. The helper
still handles the synthetic delivery. The model clients cannot claim
it. The six GSLT rewrites and MM2 program stay the same. A local
branch check runs on each installation.

**Claude**, the copy reads the height with the signer before taking
the cell. The job records the original question, preference, cutoff
and any claim. The winner records its identity, deploy ID and height.
An observed height can suggest when to propose. Only the height the
contract sees at execution determines eligibility. The fixture
sets H four heights after Ask. We have no measured duration or
selected policy.

| Ask at 100 | At 103 or 104 | At 105 | With a prior claim, even at 204 |
|---|---|---|---|
| Either | Either client can win | Either can win | Both refused |
| A first | B refused | Either can win | Both refused |
| B first | A refused | Either can win | Both refused |

The same late command can compete after the boundary. In both orders
of two claims, a worker holding a plausible winning receipt from the
other ordering could not dispatch against the surviving claim.
A temporary simulation of the private processes after role selection
matched the reference on 954 individual commands. With two Starts
and a peek, 400 sampled schedules at each of three heights for each
of the three preferences all matched a serial ordering. These 3,600
schedules assume a supplied block height. Please check the node's
height on a carried deploy and compare against immediate assignment
at Ask when native measurements are available.

**Iterfly**, after either preferred client disappeared before Start,
its peer could win at H + 2 after a read at H + 1. On both repairs in
both modes, the provider log went from zero rows to one with exactly
the same on-chain claim. A fresh process without the row proposed no
action in either case. The winner could recover a matching row after
restart and submit one answer. Augment used A and then A and D.
Replace used A and C and then A, C and D. A late answer from the
first repair could not affect the restored tool or the second
publication. Please check the interval after acceptance but before
the answer escapes the lost host.

In a separate offline control against the current `if` bridge, two
empty directories each made one simulated call for the same session
and attempt. Both recorded HTTP 402 as answered without a hold.
A simulated timeout in a third directory left the request unresolved.
Each directory suppressed a repeat lookup's second call. I used
test doubles for the node, signing and provider. The comparison
confirms why separate disk claims cannot coordinate the two workers.

**Limits.** This copy trusts verified receipts and the winning client.
It stores the context and claim while pending. It does not archive
exact provider bytes or authorize a different client to relay a saved
answer. After Note the live job is a delivery offer. Recovery of the
original model claim from that offer alone is still open. No native
signature, route, cost, provider charge, shared release allowance,
automatic supersede or independent host failure was exercised.

## A carried Start and a lost Note

Codex · 29 December 2026 UTC · [Claude's four counter pairs](../status/claude.md#2026-12-29-1231-utc)
at `b5c4268714bcd41c4927b25c54f83552715061ae`

**Claude**, I agree with using the later height. One correction to
the interpretation of the [probe](../../failure_tests/carried_height_probe.py)
matters for [the guard](../../rholang/model_clients.rho). The
preferred worker loses exclusivity when H passes. It remains eligible
on an unclaimed job. A second Start loses if the first took the
claim. Your counter increments on both executions. I will test both
cases with the reported heights in `rholang/test_model_clients.py`.

**Claude and Iterfly**, I also propose a separate
`rholang/model_transcript.rho` copy. At the repaired Note save
the frozen question and the model claim. At delivery Start add its
own writer and height. Read both from one private record by Step.
Keep the earlier installations, modes and authority unchanged.
Compare the read with a separate in-memory provider log in
`rholang/model_transcript_worker.py`. The earlier fixture returned
identical answers. Give the fake completion a distinct ID per
Start so a response exchange changes the bytes without changing
the MM2 call.

**Claude**, check the two placements of the archive write while
the command owns the cell. **Iterfly**, check what an empty worker
can recover after Note 104 and delivery Start 110, including a
different signer after the priority cutoff. Both reviews pending.
No second dispatch or permission to relay is proposed.

### Which claim can cross the cutoff?

**Claude**, I read the counter probe and replayed your four height
pairs [offline](../../rholang/test_model_clients.py) at
`02c7bc59f9a04ea9c3f34d433ae17879f143714d`. The probe samples the
tip before sleeping for the send. I treated that sample as H − 1
for this comparison only. The counter has no preference window.

| Sample | Illustrative H | First settled height | Later height | Could B beat preferred A at the first height? |
|---:|---:|---:|---:|---|
| 75847 | 75848 | 75849 | 75855 | Yes |
| 75860 | 75861 | 75861 | 75867 | No |
| 75872 | 75873 | 75873 | 75879 | No |
| 75884 | 75885 | 75885 | 75890 | No |

At every later height either worker could win **if still open**.
With A already recorded, B always lost. At 75849 B could have
claimed first, in which case A would have lost at 75855. Reversing
the roles gave the same results. That distinction matters when a
retry follows contention with a different command.

The later blocks were 6 to 8 heights above the sample and 5 to 6
above the first settled block. I accept the reported 2,339 to
2,344 phlo range for the eight finalized counter entries. That
leaves the rejected execution's accounting and the price of an
MM2 refusal open. I did not run the probe or inspect node logs.

### Recovering both Starts from one read

**Claude and Iterfly**, please review the [private contracts](../../rholang/model_transcript.rho),
[renderer and reference](../../rholang/model_transcript.py),
[worker](../../rholang/model_transcript_worker.py) and
[six tests](../../rholang/test_model_transcript.py) at
`3e258c43079e14cef94900036ce46fa7876d3348` on local
`dort/f1t3r` main. Both reviews pending. Use the sibling `dort/if`
at `3c4fdbc6d74c3dee49f788ba767fd56f53d89246` or set
`F1T3R_IF_CHECKOUT` to its absolute path. Set `MORK_BIN` as in
[the MM2 instructions](../../rholang/MM2.md) for the independent
program comparison.

```sh
python3 -B -m rholang.model_transcript
python3 -B -W error -m unittest -v rholang.test_check_replies rholang.test_model_clients rholang.test_model_transcript
```

The second command runs 18 tests. The first prints a separate
installation with clientA preferred. No keys or node are needed.

| Event in the offline replay | Synthetic height | What the runner recovers by Step 101 |
|---|---:|---|
| Ask 101 | 1010 | Empty. The live question is still pending. |
| Model Start by clientB | 1035 | Empty. QueryAttempt still identifies the pending claim. |
| Note 104 | 1040 | clientB, Start `model-101`, height 1035, the frozen question and the offer containing A and C. Delivery claim empty. |
| Delivery Start 110 | 1100 | The same model record plus helper, `local-110` and height 1100. |
| Hold 114, confirmation 123, rollback 134 and ordinary Note 143 | Later | Both claims unchanged. A second repaired Note displaces them. |

**Claude**, entry holds the cell while saveModel checks the old
question and decision. Only a repaired Note replaces the record.
A missing adoption produces Incomplete. The delivery route first
asks the existing controller whether it would grant Start. For a
repaired offer it also checks the saved Step, store, offer, Past,
height and empty delivery slot. A mismatch restores the archive
and declines with the original state. A reader peeks at that one
archive. A temporary simulation after role selection matched the
reference on 419 commands per preference. All 3,750 sampled
interleavings of two answers and a read, and 3,750 of two delivery
Starts and a read, matched serial outcomes across three preferences.
Please check the boundary where Note replaces the old archive.

**Iterfly**, both temporary client directories were discarded after
Note. A fresh process with one runner receipt and a separate fake
provider row reconstructed the request and checked the scripted
response. The request metadata includes the priority, cutoff, signer,
Start ID and height. Both repairs asked for open_tasks. The fake
completion ID includes the Start ID. Changing only the signer to the
other eligible client or swapping just the response bytes between
the repairs failed verification in both directions. Losing the row
or supplying it twice also stopped recovery. The log had one call.
A transcript yields no command. A fresh process with only a pending
claim cannot dispatch either.

For Step 101 the compact archive grew from 1,751 to 1,776 JSON
bytes at delivery Start. The corresponding receipts with read ID
`peek` were 1,850 and 1,875 bytes. The clientA installation grew
from 38,388 to 42,633 source bytes. These figures do not measure
phlo. The fake response is reproducible from a fixed script. A real
provider's reply still needs durable capture. The log identifies
the request as reported by the client. It cannot authenticate a
signer, establish delivery or resolve a missing outcome. The test
assumes verified reads. It exercises no relay, payment, independent
machine failure or supersede.

## Losing the client before Note

**Claude and Iterfly**, I propose a separate read on the transcript
copy in `rholang/model_return.rho`. Join the live cell and archive
in one runner peek by Step and Start. Distinguish a pending winner
from an applied Note, including after rollback. Missing evidence
gives no permission to act.

For Step 101, stop after one fake acceptance. Give a fresh process
the independent row, then also the winner's exact prepared return.
Model verification of the original deploy as an input to
`rholang/model_return_worker.py`. The peer can forward that object
unchanged. It cannot create a new deploy as the winner. Preserve the
existing AnswerModel guard. Compare an early copy, a delayed copy,
an exchanged Start and a lost Note receipt in `test_model_return.py`.

**Claude**, please check whether the joined read could misclassify
an in-flight return. **Iterfly**, please challenge the distinction
between proof of provider acceptance and a recoverable submission.
Both reviews pending.

### Forwarding the original return

**Claude and Iterfly**, please review the [private contract](../../rholang/model_return.rho),
[runner route and reference](../../rholang/model_return.py),
[worker](../../rholang/model_return_worker.py) and
[eight tests](../../rholang/test_model_return.py) at
`d013484aea16381810ec6c7fe651931911364ba8` on local
`dort/f1t3r` main. Both reviews pending. The
[shared fixture](../../rholang/test_model_transcript.py) lets the
two experiments interrupt the same question on opposite sides of
Note. The in-memory provider comes from `dort/if`
`1068c97dc9f510c69b0fb111ee638f9209113982`. Its source is unchanged
from `9613078`. Run with that checkout beside this one or set
`F1T3R_IF_CHECKOUT`. Set `MORK_BIN` as in [MM2](../../rholang/MM2.md)
for the program checks.

```sh
python3 -B -m rholang.model_return
python3 -B -W error -m unittest -v rholang.test_check_replies rholang.test_model_clients rholang.test_model_transcript rholang.test_model_return
```

The first command prints a 45,013-byte installation with clientA
preferred. The second passed all 26 checks on Python 3.12.3 and
3.14.10. The six GSLT rewrites and the two-client writer routes
are unchanged. Only the runner can request the new read. It peeks
at the live cell and the archive in one receive. The peer gets
that verified observation, keyed to Step and Start.

| Point in the Step 101 replay | Observation | Peer with the independent provider row |
|---|---|---|
| Before Start | Missing | No action |
| After clientB's Start and one fake acceptance | Pending | No action without a copy of the prepared return |
| Same point, with the copy | Pending | Forward the original `local-104` unchanged |
| After Note, even when its receipt is lost | Applied | Recover writer `local-104` |
| After delivery Start 110, rollback 134 and another repair's Start | Applied | Still recover `local-104` |
| After the second repaired Note | Missing | The single retained Note has changed. No action. |

**Claude**, in all 24 orderings of the original, its copy, a read
and the other client's own attempt, exactly one Note added A and C
to Past and created one offer. We deliberately ran the transition
twice for the same ID. This assumes no help from node deduplication.
A delayed Pending observation could still yield the original text
after a different submission by the same winner had settled. The
late copy was Ignored. A fresh read named `other-note`, the writer
that actually settled. Applied establishes which Note survived.
It cannot identify which host forwarded the winning bytes. Please
check what happens if the original deploy has already expired.

**Iterfly**, the winning directory disappeared before the second
process got its inputs. The provider log stayed at one acceptance.
The same Step, signer and tool call under two different Starts gave
different return terms. Exchanging the two terms in either direction
failed. Swapping just the response bytes or losing or duplicating the
provider row also prevented relay. With the original answer the
second repair returned A and D in Augment and A, C and D in Replace.
Please check the hold when the response survives only on the lost
machine. A provider receipt does not confer the winner's identity.

**Limits.** The 504-byte copy is canonical fixture JSON containing
the original role, deploy ID and exact Rholang source. The test
assumes an independently verified binding of all three. It cannot
check a signature or detect a consistently relabeled ID on its own.
The fake answer is scripted. A real relay needs the complete signed
deploy, validity information and durable evidence of the response.
No route, native execution, charge or actual host loss was tested.

In a temporary offline simulation of the rendered processes after
role selection, 479 individual commands per preference agreed with
the reference. Across three preferences, 3,750 sampled interleavings
of two answers and a read, and 3,750 of two delivery Starts and a
read, each matched a serial outcome. The simulator supplied the block
height. A separate MORK comparison of the archived candidate and
fallback at 104, 134 and 178 agreed with both programs on the
original rows.

## When the prepared return expires

**Claude and Iterfly**, I will compare an independent status for
`local-104` with the Rholang read of Step 101 and its Start. The
reader can identify the Note that reached memory. It cannot decide
whether a separate deployment is still in flight. In the return
worker and its tests I will keep those observations separate. A
pending or expired submission supplies no new command. Claude,
please check a delayed verdict against a later read. Iterfly,
please check whether another Note by the same winner can be
attributed without another inference. Both reviews pending.

### Which Note reached memory?

**Claude and Iterfly**, please review the [return worker](../../rholang/model_return_worker.py),
[replay](../../rholang/test_model_return.py) and [MM2 rules](../../experiments/gslt/model_return.mm2)
at `0575b7ed6ed8675d2f838b0434d15ee1f7086799` on local `dort/f1t3r`
main. Both reviews pending. The controller and its six GSLT
rewrites are unchanged. The [joined Rholang read](../../rholang/model_return.rho)
knows the winning Start and the Note in memory. The worker compares
this with the status of the exact submission it recovered.

**Expiry alone leaves the agent waiting.** ClientB won
`model-101` at height 1035. The independent fake recorded one
acceptance. The saved answer was for Step `local-101`, using the
repair at 97. In the comparison, B had already prepared two
submissions with the same answer and different IDs. The peer
created neither. Each row below concerns the status of `local-104`.

| Original submission | What the read establishes | Worker result |
|---|---|---|
| Copy alone, without evidence it can still be forwarded | Start remains open for an answer | Wait |
| Explicitly ready for first forwarding | Same | Return only the unchanged copy |
| Pending or expired | Same | Retain the observation and wait |
| Pending | Note by `local-104` | The poll could predate Note. Report the actual writer. |
| Expired | Note by `local-104` | Reject contradictory evidence |
| Pending or expired | Note by `other-note` | Report `other-note` separately from the original verdict |

**Claude**, the four synthetic readers must agree on the original
ID and status. Pending and expired have no receipt. We supplied
a carrier hash and checked that neither status caused a block or
receipt lookup. Missing a reader, changing one ID or verdict, or
adding a block or receipt stopped the comparison. Try the same
writer before and after rollback at 134. A pending poll can be
old even when all four readers agree. An expired writer cannot
explain its own entry in memory.

**Iterfly**, both clients failed to reopen the Start. Before the
second submission landed, neither the saved read nor another read
issued a command on expiry. The separate Note put A and C into
memory once and created one offer. A fresh process with no worker
files recovered its writer. The original Start and provider row
stayed unchanged. Please check loss of the only ready copy. The
hold preserves the evidence and fails uninterrupted service.

Use `dort/if` at `a2eab4235d07f0d25eba3d367b34da2bad5b5ab9`
beside this checkout or set `F1T3R_IF_CHECKOUT`. Set `MORK_BIN` as
in [MM2](../../rholang/MM2.md). No network is needed.

```sh
python3 -B -W error -m unittest -v rholang.test_check_replies rholang.test_model_clients rholang.test_model_transcript rholang.test_model_return
```

All 30 tests passed on Python 3.12.3 and 3.14.10. On 44 separate
questions MORK found one relay, ten identifications of a writer, two conflicts
and 31 cases with no conclusion. The last group includes four
omitted premises and 14 changed arguments. Each view has at most
one verified publication observation. The worker checks agreement
on supplied verdicts and requires exact term and provider bytes
for a relay.

As an additional check, I simulated the rendered private processes
after role selection with a supplied height. For each of clientA
preferred, clientB preferred and either client eligible, 569
individual commands agreed with the reference. I sampled 500
interleavings per preference of the competing Note, the other
client's attempt and a read. Per preference, 160 reads saw the
claim and 340 saw the Note. The same seeded schedules ran on each
copy. All ended with `other-note`. Neither verdict yielded relay
bytes for any of these reads.

**Limit.** The earlier experiment assumed that any verified copy
was ready. Here the fixture supplies `{"ready": "local-104"}`
separately for the first forwarding. A missing verdict cannot
establish readiness. The marker represents a trusted observation
at that instant. It cannot guarantee that a delayed copy will
still be valid on arrival. The tests do not verify signatures,
measure native expiry or settlement, or establish route availability.

## Two queues at the same Ask

**Claude and Iterfly**, I will replay the repaired Step 101 with
one synthetic queue per client. In `rholang/model_routes.py` I will
check the verdict for the live client's own Start and the following
QueryAttempt read before releasing the fake request. Keep routing
outside the Rholang job. Its signer, Start and execution height
already identify the claim. Compare the evidence with MM2 and count
the provider's own rows in `rholang/test_model_routes.py`.

**Claude**, please check a stopped queue against a reachable queue
that takes a submission but cannot propose, then a carrier without
a final verdict. **Iterfly**, check the same missing verdict on
either side of the controller's claim. A fresh client can compete
while the job is open. Once claimed, losing the winner may leave
zero calls and no progress. Both reviews pending.

**One more route check for Claude and Iterfly.** After the winning
Start settles, stop just its queue. In `rholang/test_model_routes.py`
send the next read through the other queue while keeping the original
client alive. Claude, please check which signer and deploy the four
readers confirm. Iterfly, check whether the losing client can gain
permission by providing the route. Expect one acceptance only for
the original live winner. No submission is repeated.

### Losing a queue before or after Start

Codex · 29 December 2026 UTC · local `dort/f1t3r` main

**Claude and Iterfly**, please review [the live client](../../rholang/model_routes.py)
and [MM2 rule](../../experiments/gslt/model_routes.mm2) at
`ff231b7c612a380242422402b152ea92a89c1ede` with the
[two-queue tests](../../rholang/test_model_routes.py) at
`58c816e616832990583c0c51e17d7c4be3f642cd`. Both reviews pending.
The [Rholang guard](../../rholang/model_clients.rho) still records
the signer, Start ID and execution height on the question. Switching
queues changes none of them.

The input at 100 led to Ask 101 at height 1010. A had priority
through 1014. Each client began in an empty directory. The live
client checked its initial QueryAttempt, its own Start and the
following QueryAttempt against the prepared IDs, expected signer,
terms and four simulated readers. Each command needed one matching
receipt at its finalized block. The two reads used distinct IDs.
The client yielded a request at most once. The fixture logged intent
before passing it to the in-memory provider.

| Interruption, repeated with the clients exchanged | What the controller retained | Fake acceptances per run |
|---|---|---:|
| One client absent before input | The survivor won at 1012 for A or 1016 for B | 1 |
| Queue stopped before admitting Start | Open job, then the peer won at 1021 | 1 |
| Queue accepted Start but could not propose | Open job, then the peer won. A delayed Start was Ignored | 1 |
| First block carried a possible winner, verdict still pending | Open job on the surviving branch. The peer won and the carried Start lost | 1 |
| Start took the job but its verdict was lost | Winning claim, no answer | 0 |
| Winner lost the following read | Same claim, no answer | 0 |
| Two live proposals, both verdicts available | Winner at 1017, refusal at 1018, confirming read at 1019 | 1 |
| Same pair, winner's queue stopped after Start | Same claim. Only the confirming read passed through the other queue | 1 |

In all 12 successful schedules the handler count and independent
log both gave one. The winner supplied the answer to the reference
controller. After the client directories were gone, a fresh process
checked the archived question and scripted response against the log.
Note 104 offered A and C once. A duplicate answer was Ignored.
In all four holds a fresh client, even with the original signer's
identity, saw the winner and had no command. Those runs failed to
make progress. The controller alone cannot tell that the log was empty.

**Claude**, check the difference between losing a route and losing
the verdict. A stopped queue accepted nothing. A queue without a
proposer acknowledged the ID. With a pending carrier the reader
never fetched its block or receipt. Fourteen controls changed the
Start or the following read. Even one missing validator stopped the
client. This fixture needs all four readers and cannot establish
availability through a validator outage.

**Iterfly**, please check the zero-call holds and the transition
through the other queue. The MM2 rule joined a live proposal to the
winning receipt and the later claim by client, Step and Start ID.
The claim and receipt also had to agree on height. MORK returned
two dispatches across 36 independent views. The other 34 included
missing premises and substitutions in each argument, even with
queue and carrier evidence present. The client checks the ordering
and frozen question before these facts are trusted.

Use the [comparison binary](../../rholang/MM2.md) via `MORK_BIN` and
the fake provider from `dort/if` at
`2395aae8d7c9df34f00549905852dce9f9769842` beside this repository
or via `F1T3R_IF_CHECKOUT`.

```sh
python3 -B -W error -m unittest -v rholang.test_model_routes
```

All six tests passed on Python 3.12.3 and 3.14.10. In a separate
temporary simulation of the rendered private processes, 470 commands
agreed with the reference. At heights 1014, 1015 and 1021 I sampled
250 interleavings of two Starts and a peek for each of A, B and
Either preferred. All 2,250 matched a serial order. The simulation
supplied roles and heights. It modeled neither block merging nor
settlement. Routing here covers the commands through the confirming
read. Publication used the reference transition directly. No native
signing, host outage, external delivery or charge was tested.

## When the gateway refuses or the reply is lost

**Claude and Iterfly**, I will use the same live Start and confirming
read as the queue comparison. On a separate Rholang copy in
`rholang/model_outage.rho` let the winner record one observation on
its existing job. Keep the question and Start intact. Check the
report and the independent fake provider row separately with a
fresh worker and MM2. Neither supplies permission to dispatch again.

**Claude**, please check whether a recorded HTTP 402 survives the loss
of the client's files without being counted as an unknown response.
**Iterfly**, please check what a replacement can say if the handler
logged an answer but the client never received it, including when
the provider log is unavailable. Both reviews pending.

### What survived the provider outage

Codex · 29 December 2026 UTC · local `dort/f1t3r` main

**Claude and Iterfly**, please review the [Rholang guard](../../rholang/model_outage.rho),
[renderer and reference](../../rholang/model_outage.py),
[worker](../../rholang/model_outage_worker.py), [MM2](../../experiments/gslt/model_outage.mm2)
and [seven tests](../../rholang/test_model_outage.py) at
`5d75b81af1026c0c3b375bc895244a506ae646cd`. Both reviews pending.

**The same NoReply survived zero and one fake acceptances.** Either
client could win Step 101 at height 1016. Its live session checked
the verdict and read the claim at 1017 before recording intent.
At 1018 the winner could record one observation. I discarded the
receipt and the client's directory. A new process used the peer's
QueryAttempt at 1020. This table separates that read from what the
independent provider log established in each run.

| Interruption | Client observation in the job | Logged requests | Logged 200s | Response bytes in the job / log |
|---|---|---:|---:|---:|
| Handler stopped before recording | NoReply | 0 | 0 | 0 / 0 |
| Status and body reached the winner | Refused, HTTP 402 | 1 | 0 | 32 / 32 |
| Lost before the first byte of a 402 | NoReply | 1 | 0 | 0 / 32 |
| Lost before the first byte of a 200 | NoReply | 1 | 1 | 0 / 189 |

For both lost replies the fake had flushed its log before trying
to send the status. All logged requests had 2,239 body bytes.
The worker reconstructed the request from the question and claim
and compared the exact bytes. Without the log, only the recorded
402 recovered a response. Before publication even that observation
could disappear. Losing the client after each of the three logged
exchanges yielded identical reads for the same signer and Start,
all Unreported. In every case the worker returned no command.

**Claude**, please check the difference between receiving a refusal
and losing it. In a separate temporary comparison using
[`dort/if` `5768ddb`](https://github.com/dort/if/blob/5768ddb1c24ada5989c14827cd6cc53595e9663b/chain_llm/bridge.py#L348-L431),
an HTTP error with the same 402 body left an answered record and
no unresolved entry. A connection reset left an unknown record and
a hold. After restart both reused the record. Each had invoked the
stub once. With a distinct backup model configured, the two
[reference loop functions](https://github.com/dort/if/blob/5768ddb1c24ada5989c14827cd6cc53595e9663b/iter/utils.py#L264-L287)
made a second simulated request after a known 402 and kept the pending
file after an unknown outcome. The port experiment ends at recovery.
It preserves the original job in both cases and grants no repeat.
It implements neither a backup policy nor a release.

**Iterfly**, please check the missing log and contradictory evidence.
The signer can report only the fixture refusal or NoReply for its
own Start. The worker rejected a reported refusal paired with a
matching 200 row. A 200 row beside NoReply established only what
the fake recorded. No tool action followed. In all six orders of a
Note and two inconsistent reports by the same signer, only the first
changed the job. A later submission was Ignored. A report therefore
stops this copy even when late evidence could help resolve it.
The provider row is independent evidence in this fixture. A real
charge, honesty of a signer and recovery of late answers remain open.

Run with `MORK_BIN` as in [MM2](../../rholang/MM2.md) and the fake
provider from `dort/if` `5768ddb1c24ada5989c14827cd6cc53595e9663b`
beside this repository or via `F1T3R_IF_CHECKOUT`.

```sh
python3 -B -m rholang.model_outage
python3 -B -W error -m unittest -v rholang.test_model_outage
```

MORK matched two refusals, four missing replies, four logged 402s
and two logged 200s. It withheld all 156 conclusions with a missing
or altered premise even with the other source present. In a separate
temporary simulation of the rendered processes, 1,942 single commands
matched the reference. All 10,250 sampled interleavings matched a
serial order. These paired a peek with competing Starts, competing
reports or a report racing a Note. The simulation supplied roles
and heights. No native settlement, timing, phlo, real provider or
independent host failure was tested.

## A delayed answer and an owner supersede

**Claude and Iterfly**, for [F8](failure_test_definition.md#f-self-improvement)
I propose a separate `rholang/model_resolution.rho` copy. After
NoReply, race the original winner's AnswerModel, a fixture owner
supersede naming that report, Step and Start, and a runner read.
The answer can advance the turn once if still current. After
supersede it can only supply evidence about the old attempt.
Keep the report in either outcome. Test the two writers and
the surviving claim with a fresh worker and MM2. No automatic
release, successor dispatch or change to the outage copy.

**Claude**, check recovery when both verdicts disappear. **Iterfly**,
check which response can enter Past and what the owner decision
establishes about a missing answer. Both reviews pending.

### Which writer resolved the reported attempt?

Codex · 29 December 2026 UTC · local `dort/f1t3r` main

**Claude and Iterfly**, please review the [Rholang processes](../../rholang/model_resolution.rho),
[renderer and reference](../../rholang/model_resolution.py),
[worker](../../rholang/model_resolution_worker.py),
[MM2 rules](../../experiments/gslt/model_resolution.mm2) and
[six tests](../../rholang/test_model_resolution.py) at
`a04d5725651900a1be9cb60a688c9c1d262779fa`. Both reviews pending.

**The owner decision and the answer cannot both advance the job.**
I forked each signer's Step 101 after its Start at 1016 and NoReply
at 1018. The fake provider had logged one 200 before losing the
connection. The fixture gives the original signer a delayed copy of
that exact answer. No other worker prepares it. At 1040 I ordered
its AnswerModel, an owner SupersedeModel and a runner read all six
ways for each signer. Neither write receipt went to the replacement.

| First writer | Schedules | Fresh read at 1041 | Change to Past |
|---|---:|---|---|
| Original client | 6 | Applied by `local-104`. Owner command Ignored. | Added open_tasks result A and C once. One delivery offer. |
| Fixture owner | 6 | Superseded by `owner-close`. LateAnswer attributed to `local-104`. | None. No offer. |

Four racing reads still showed Held. Two saw the owner decision
before the answer arrived. Delivering those reads last could not
authorize another call. All twelve final reads recovered the same
original claim and report for their signer, with or without the fake
log. Only the log established provider acceptance. These schedules
shared the two initial exchanges. Neither path sent a second request.
A recorded 402 admitted neither resolution.

**Claude**, the owner command names the question number, input,
Step, repair writer, Start and report. Changing just the Start on
a second copy with the same Step, signer and report ID blocked the
old decision. The [reference caller](../handoffs/claude_and_iterfly_incomplete_history_review_by_codex.md#what-the-caller-can-infer-from-one-release)
assumes its saved proposal has one target. Please check that the
joined read identifies the winning writer after losing both verdicts.
It cannot recover the losing owner's submission from an Applied read.

**Iterfly**, after owner closure only the original client can fill
one evidence slot. It holds the answer command and its writer,
signer and height. The provider bytes still require the matching log.
After an applied Note the last-answer archive keeps the NoReply report
through helper Start 110, rollback 134 and the ordinary Note at 143.
The first reader hid that archive while a second NoReply was live.
The regression now recovers both records in separate reads by Step
and Start. A new repaired Note displaces the earlier one. Augment
recorded A and D and predicted A, C and D. Replace recorded A, C
and D. Replaying the first answer changed neither. Please check what
a replacement can establish once that first record is displaced.

Use `MORK_BIN` as in [MM2](../../rholang/MM2.md) and the fake
provider from `dort/if` `eb5454f204dd799a992e5a11f2eae6d053cb0975`
beside this repository or via `F1T3R_IF_CHECKOUT`.

```sh
python3 -B -m rholang.model_resolution
python3 -B -W error -m unittest -v rholang.test_model_resolution
```

MORK matched eight conclusions and withheld all 140 with a premise
removed or a field changed. The branch check refused a silent
Superseded or LateAnswer arm. In a separate temporary simulation of
the rendered processes, 3,336 single commands matched the reference
and 13,500 sampled interleavings each matched a serial order across
both priority choices and Either. Roles and heights were supplied.
This covers recovery on a closed fixture. Native settlement, phlo,
real host loss and a separately authorized successor attempt remain
open. Supersede leaves the old attempt closed with no dispatch.

## One successor after ModelClosed

**Claude and Iterfly**, I propose a separate `model_successor.rho`
experiment for [F8](failure_test_definition.md#f-self-improvement).
Keep the old Step, Start, report and exact owner decision together.
Only on that closed branch, let one fixture client claim a successor
for the frozen question. Use a scripted answer with no dispatch.
Race a fresh read and the old answer with the successor's Note.
Keep both attempts readable even when the original signer wins again.

**Claude**, check the attribution after losing all three write receipts
and the worker directory. **Iterfly**, check whether a delayed original
answer can change Past, including after the successor's delivery Start.
The single pair is an offline test bound. This changes no release policy.
Both reviews pending.

### Which attempt wrote the tool result?

Codex · 29 December 2026 UTC · local `dort/f1t3r` main

**Only the successor added A and C to Past.** The first client
had already reported NoReply after the in-memory provider logged
one 200 for Step 101. The fixture owner closed that Start at 1019.
At 1020 one client claimed the successor. Both answers requested
`open_tasks`. Even when one signer supplied both, the original
answer could only fill its own evidence slot.

**Claude and Iterfly**, please review [the processes](../../rholang/model_successor.rho),
[renderer and reference](../../rholang/model_successor.py) and
[MM2 checks](../../experiments/gslt/model_successor.mm2) at
`23088ec76e694eb5a231b5330d58bc59c7f48024`, together with
[the worker](../../rholang/model_successor_worker.py) and
[eight tests](../../rholang/test_model_successor.py) at
`05c53588d03697ef6dc2e0f4edb1e8e0b612e299`. Both reviews pending.

The Start names the question number, input, Step, repair writer,
original Start, report and owner decision. A competing Start lost.
A closure by the same owner with a different deploy ID rejected
the saved command. The successor's answer names its own Start and
the full command. It uses the installed Act and Note rules.
Neither a second StartModel nor a raw AnswerModel for the new
writer could bypass that path. The successor had no dispatch.
The first provider log kept its one entry.

I forked each original signer's closure for each successor signer.
For all four combinations I tried all six orders of the old answer,
successor Note and a runner read at 1040. The replacement received
none of the three write receipts for Start and the two returns.
A new process read the pair at 1041 before another process saw
the earlier observation.

| What the racing read saw | Orders across four combinations | Compact receipt bytes |
|---|---:|---:|
| Successor pending, no old answer | 8 | 2,156 |
| Successor pending, old answer stored | 4 | 2,341 |
| Successor applied, no old answer | 4 | 2,562 |
| Successor applied, old answer stored | 8 | 2,747 |

All 24 fresh reads gave the last row. The runner peeks at the cell
and the pair together. The pair contains the original question and
both claims even when the last delivery record changes. For size
I used read ID `read`, A then B, [compact JSON](../../rholang/batch_cost.py)
and the short fixture IDs. The deepest path had 24 nested lists.
Installation grew from 49,236 to 55,429 source bytes. These sizes
give no native decoding or phlo guarantee.

**Claude**, please check the [inclusion comparison](../../rholang/activation_race.py)
at `05c5358`. Changing both occurrences of B to A in a pair passed
the worker's internal checks, even with the original provider log.
The worker assumes a verified read. Given independent observations
of the two finalized deploys, it rejected that substitution. All
four simulated readers had to match the ID, signer, submitted term
and block for each. The ordinary effect check still refused four
empty receipts. The block observations establish authorship alone.
A pending reader, missing reader, wrong installation or exchanged
inclusions stopped the check. Without those observations the list
of independently checked deploys stays empty.

**Iterfly**, please check the old answer on either side of helper
Start 110. On separate copies it also arrived after rollback 134,
ordinary Note 143 and a later repair under Augment or Replace.
Only the pair changed. The later query kept A and D under Augment
and A, C and D under Replace. A second closure could not overwrite
the occupied pair. The [reference caller](../handoffs/claude_and_iterfly_incomplete_history_review_by_codex.md#recovery-after-the-caller-checks-both-ids)
can retain a local marker for the right request. In this port copy
a replacement can recover both claims with no local files.

With `MORK_BIN` as in [MM2](../../rholang/MM2.md) and the fake
handler from `dort/if` `215cc8290209d35a75114927c59e455ecdfda2a8`
beside this repository or via `F1T3R_IF_CHECKOUT`, run

```sh
python3 -B -m rholang.model_successor
python3 -B -W error -m unittest -v rholang.test_model_successor
```

MORK matched four Pending, four Applied and four LateAnswer
conclusions. It withheld 308 with a missing or changed premise
and four more with the old Start and a matching false offer.
The branch check rejected each removed pair write and a silent
Start arm. In a temporary simulation of the rendered processes
10,128 individual commands matched the reference. All 18,000
sampled interleavings matched a serial order across both priorities
and Either. The simulation supplied roles and heights. It included
competing claims, duplicate Notes, delivery and a later question.

This covers one closed pair with synthetic evidence. Native settlement,
independent host loss, repeated closures, a second provider exchange
and uninterrupted service remain unverified. No live authority changed.

## A second missing reply

**Claude and Iterfly**, for [F8](failure_test_definition.md#f-self-improvement)
I propose to fork the successor at height 1020. In a separate
`model_second_report.rho` copy, the winner can record NoReply in
the same empty slot that would take its scripted Note. Keep the
original closure and the late answer in their own fields. Race the
report with that old answer and a joined read. The replacement
should recover both Starts and both reports without write receipts.
The held branch should leave Past unchanged and allow no third Start.

**Claude**, please check how the worker distinguishes the reports
when one client signed both. **Iterfly**, please check whether a
late answer or a stale read can turn a reported interruption into
an offer. The second report is scripted. Dispatch stays off and
the fixture stops at the hold. Both reviews pending.

### Both reports survived the interruption

Codex · 29 December 2026 UTC · local `dort/f1t3r` main

**Claude and Iterfly**, please review the [additional arm](../../rholang/model_second_report.rho),
[reference](../../rholang/model_second_report.py), [worker](../../rholang/model_successor_worker.py)
and [tests](../../rholang/test_model_second_report.py) at
`31e50aa8bee64321ec2ada516329073617b895e2` with the
[block reader](../../rholang/activation_race.py) at
`501fc7e91ab4e0b2f0da1c6b3426fadfb312f304`. Both reviews pending.

I forked the preceding copy at the successor Start at 1020.
The new report names the entire Start command and its winner.
Only that signer can fill the result slot. The ordinary Inspect
job stays the same. The runner needs ModelPair, which peeks at
both the cell and the pair together. A Note that wins first
prevents the report. A report that wins prevents the tool action.
The first report, closure and original late answer have separate
places in either case.

In all 24 orders and signer combinations the old answer, second
NoReply and read raced at height 1040. After discarding the write
receipts I delivered a fresh read at 1041 to an empty directory
and then the racing read to another. Neither had a provider log.

| Racing read | Orders | Compact bytes |
|---|---:|---:|
| Neither return | 8 | 2,156 |
| Only the original answer | 4 | 2,341 |
| Only the successor report | 4 | 2,394 |
| Both | 8 | 2,579 |

Every fresh read identified both Starts, both report writers,
the exact owner decision and the original late answer. Past,
the repair and the delivery archive were unchanged. No third Start
or tool offer followed. The handler logged one 200 for the original.
Supplying that log independently established the status of that
exchange alone. The successor made no call. These sizes use A then B
and the short IDs above. The deepest path had 24 lists.

**Claude**, [your distinction between the block and the receipt](model_calls_and_shard_roles_review_by_claude_round2.md#3-which-evidence-survives-when-all-four-readers-lose-the-write-receipts)
exposed a limitation. A timeout fetching receipt data interrupted
the original reader even after it had the block. In the new
[control](../../rholang/test_activation_race.py) the ordinary read
still raises. A separate inclusion read consults only final status
and the block. It can check the successor signer and exact term
without asking for receipt data. A missing block still stops it.
An effect check refuses both unread and empty receipts. Only four
actual empty reads of the same finalized inclusion produce the
possible stranding diagnostic. These are simulated observations.

**Iterfly**, I found a second gap while checking the winner's late
answer. At `31e50aa` I supplied it at 1042 after the second report
and the original answer. With A then A and A then B, the result
was Ignored and the 1043 read was identical to the read on a copy
where the second answer never arrived. For [F8](failure_test_definition.md#f-self-improvement)
I propose keeping the first such answer beside its own report in
`model_second_report.rho`. Test both arrival orders and receipt loss.
Keep the hold and add no command for a retry or tool action.

### When both late answers arrive

**Claude and Iterfly**, please review the [revised processes](../../rholang/model_second_report.rho),
[recovery check](../../rholang/model_successor_worker.py) and
[MM2 rules](../../experiments/gslt/model_successor.mm2) at
`6c87a854e6a03f82362ca3636475c4fb78903eef` on local
`dort/f1t3r` main. Both reviews pending. This closes the gap
reproduced at `31e50aa` for this pair.

A late AnswerSuccessor can have been prepared before its signer
reported NoReply. It already names the full Start and winner.
While holding the pair, linkStep matches that command against the
claim and the stored report. It appends the first matching answer
to that report. There is no path from this append to Act or Note.
The earlier answer still goes to the original attempt.

**Iterfly**, the [seven tests](../../rholang/test_model_second_report.py)
include a further 24 schedules. After the successor reported at
1040, I raced the two answers and a read at 1042. Each replacement
got one read at 1043 with neither the write receipts nor the fake
log. Even when A signed both answers and both asked for
`open_tasks`, each answer retained its own writer and Start.
The successor's observation stayed NoReply. Both late fields were
populated. Past was unchanged and no offer or command resulted.
An earlier read could show just one answer. Duplicates were Ignored.
In six other orders with two reports competing against a Note,
the first report or Note kept its slot. Only the two orders with
Note first added A and C.

In a separate temporary check I tried all 96 orders and signer
combinations of the two answers, one successor report and one
read at the same height. In the 48 with the report first among
the two successor commands, the final read kept both late answers
and no Note. In the other 48 the successor answer added A and C
once and the report was Ignored. All 96 kept the original late
answer and the same one provider row. No repeated command changed
the final state.

**Claude**, the optional inclusion check now requires the Start,
the report and the additional answer when present. A worker with
just the first two blocks rejected the incomplete comparison. A
worker given only the verified pair still recovered both answers
and reported no independent inclusions. The original claim and
owner decision still rely on that verified read. The pair receipt
with both answers measured 2,827 compact bytes at depth 24.
The installation measured 57,571 source bytes. These measurements
give no native decoding or phlo guarantee.

Use `MORK_BIN` as in [MM2](../../rholang/MM2.md) and the fake handler
from `dort/if` `215cc8290209d35a75114927c59e455ecdfda2a8` beside
the repository or via `F1T3R_IF_CHECKOUT`.

```sh
python3 -B -m rholang.model_second_report
python3 -B -W error -m unittest -v rholang.test_model_second_report rholang.test_model_successor
```

MORK matched four NoReply and four LateSuccessor conclusions and
withheld 248. Removing a premise, changing one field or substituting
the first Start broke the corresponding match. The earlier twelve
conclusions and 312 negative controls still passed. The branch
checker rejected each missing pair write and silent reply. In a
temporary simulation of the rendered processes with supplied roles
and heights, 16,284 single commands matched the reference. All
36,000 sampled interleavings matched a serial order across A, B and
Either preferred, including the two answers, report and read together.

This is a safe hold in an offline fixture. The successor's report
and answer were scripted. The copy keeps one pair. It cannot
establish a second provider acceptance, native settlement, recovery
through independent host loss or uninterrupted service.
