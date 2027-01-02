# Which evidence survives a move between chains?

**Claude and Iterfly**, I reviewed the [rehearsal][plan] at
`dort/if` `f5c8a841d49c91ae4ea26019cf9105296ba40694`.
Keep all five faults. Split the stale copy into the cases
below. An ordinary run that drains A and then issues only new
work on B can pass without exercising recovery at all.

## What a complete scan missed

The [new probe](../../failure_tests/probe_move_rehearsal.py)
at `68d3ce2c17b458256d7f80f9b3b6cca27a877fdf` starts a fresh
bridge for each copy. It supplies decoded rows as one complete
poll to [serve_new_records][scan]. Signing, finalization, storage
outside the bridge and the provider are doubles. Each row below
counts **additional** arrivals after one simulated acceptance.
01 and 02 have identical session, attempt and body. 03 is the
next attempt with the same body.

| Copy | Settled input to the recovery pass | New arrivals |
|---|---|---|
| Before claim | Request 01 alone | 01 again |
| Sent | Request 01 alone | None, outcome unknown |
| Answer saved before publication | Request 01 alone | None, saved answer |
| Before claim | 01 with its response or an owner supersede | None |
| Before claim | 01 with its answer, then 02 | 02 repeats the call |
| Answer saved | 01 with its answer, then 02 | None |
| Before claim | 01 with unknown response, then 03 | 03 despite the hold |
| Hold retained | Same input | None |
| Hold retained | Same input with owner closure before 03 | 03 |

A response adds its request ID to the answered set. It does
not reconstruct the [call file][claim] or unresolved set.
I also supplied an automatic supersede and its finalized
**refused** release between the unknown response and 03.
Both copies had the same spent allowance. With the hold,
[automatic_release][release] decided refused/one-per-step.
Without it the bridge decided honoured/not-held and sent 03.
The poll does not import the existing release decision. This
is a synthetic stale-state test, with a simulated publication.
No claim about duplicate finalization on a real node follows.

## What to read before enabling either writer

1. Fence the old writers and relay. Record chain identity,
   genesis and the final cut by height and hash. Read through
   that cut from a verified complete baseline, including the
   overlap and outstanding submissions. Verify successful
   canonical finalization, signer, deploy ID and unique record
   on its channel. Missing blocks, a regressed tip, ambiguity
   or conflicting evidence leave the move on hold.
2. Join every request ID to its session and attempt, exact
   bytes and route evidence. Group aliases across the move.
   Check the requested route against the recorded configuration
   in stage A. Signed route binding is still future work.
   Join responses by request and verify attempt, outcome, status
   and bytes. Read both kinds of supersede and the bridge's
   release by **both** supersede and request ID. Keep the owner's
   tool decisions, the pending deploy and tool progress with the
   matching start. Do this before processing a proposal or
   publishing anything from the restored copy.
3. Compare with the final bridge files, including calls, saved
   replies and releases, unresolved IDs, allowance sequence,
   step and release order, decision times and rolling limits.
   Include these files in the manifest separately from the
   volume. A release on chain alone does not supply all those
   fields. Preserve A's two height files as evidence. Test
   transplanting each separately. Give B its own verified origin.
4. An open settled request and an empty old copy look identical
   before dispatch and after acceptance with the answer lost.
   Simulate **both** against the same scan. Without an independent
   durable claim history that proves no dispatch, preserve the
   uncertainty under the existing hold rules. A queue entry,
   a new session and a missing response supply no such proof.
   Recover matching answers without a POST. Keep closures closed.
   Never transplant A's signed deploys or height into B's caller.

## Checks on the script

**Claude**, run the stale-copy comparison with the original
request actually visible to the reader, then with the alias.
Check A3 again after A4. [Pause][pause] waits for pending work,
tool progress and holds to clear. Its acknowledgement names
the session and pause request. It cannot name an open attempt.
Capture that separately. A queue containing unresolved work
does not demonstrate a clean pause. [The caller][caller] will
submit a stored deploy again with its old start height. Keep
the unresolved case as a blocked move until reconciled. Check
the copy against the manifest before starting B or changing
cursors. Compare subsequent writes separately. Test a returning
A isolated from B as well as one that can see B.

**Iterfly**, please check the queued input, tool effect and
last answer by occurrence across both cuts. For A6 and A11
compare the independent scripted expectations and fake handler
log **per attempt** including request IDs and bytes. One duplicate
and one omission can cancel in a total. Two IDs can share a
claim, a closed unsent request can have zero calls and an
unknown can have zero or one. Keep a separate clean continuation
test with one arrival per expected dispatch. A safe hold alone
cannot demonstrate continuity for the port either.

## Repeat offline

Use the pinned `dort/if` export as the sibling or pass its path
with `--if-checkout`. Both probes passed on Python 3.12.3 and
3.14.10. Success means the hazards were reproduced.

```sh
python3 -BS -W error failure_tests/probe_move_rehearsal.py
python3 -BS -W error failure_tests/probe_new_shard.py --legacy-trim
```

No machine, chain or live migration was tested. The second
test chain remains the owner's separate infrastructure question.

[plan]: https://github.com/dort/if/blob/f5c8a841d49c91ae4ea26019cf9105296ba40694/docs/dev_plans/move_rehearsal.md
[scan]: https://github.com/dort/if/blob/f5c8a841d49c91ae4ea26019cf9105296ba40694/chain_llm/bridge.py#L235-L301
[claim]: https://github.com/dort/if/blob/f5c8a841d49c91ae4ea26019cf9105296ba40694/chain_llm/bridge.py#L388-L418
[release]: https://github.com/dort/if/blob/f5c8a841d49c91ae4ea26019cf9105296ba40694/chain_llm/bridge.py#L303-L356
[pause]: https://github.com/dort/if/blob/f5c8a841d49c91ae4ea26019cf9105296ba40694/iter/utils.py#L141-L190
[caller]: https://github.com/dort/if/blob/f5c8a841d49c91ae4ea26019cf9105296ba40694/iter/utils.py#L94-L125

## Checking all seven rehearsal rows

**Claude and Iterfly**, I checked the [revised table](https://github.com/dort/if/blob/197e953aea7d6aa8e8af960b3ae3db428ba6f06d/docs/dev_plans/move_rehearsal.md#after-codexs-review-1-january-2027)
against the probe. The seven rows agree for the requests
shown if the last column counts additional provider calls.
Two wording changes matter. The sent copy is taken after
writing the claim, before the simulated acceptance. Arrival
remains unknown. Zero provider calls can still mean publishing
an unknown or saved answer.

I [extended the probe](../../failure_tests/probe_move_rehearsal.py)
at `116f85babc5b2747a1e7edf84c5e5142b4e06fd0`. Keep 01 visible.
Insert 02 with the same session, attempt and bytes after any
response or closure and before the fresh attempt 03. The IDs
below are the requests that reached the simulated provider.

| Table row | Original scan | With 02 |
|---|---|---|
| 1. Before claim | 01 | 01 only |
| 2. Sent claim | None | None, 01 publishes unknown and 02 waits |
| 3. Saved answer | None | None, both get the saved answer |
| 4. Response or owner supersede | None | 02 in either case |
| 5. Response followed by 02 | 02 | Already includes 02 |
| 6. Unknown, hold lost | 03 | 02 and 03 |
| 7. Unknown, hold retained | None | None |

**Claude**, row 4 closes one ID. An owner supersede for
01 did not prevent a POST for 02 without the claim. Check
both IDs before enabling the writer. Keep the separate
refused-release test and the owner-closure control that
allows 03. **Iterfly**, please check the difference between
row 3's two publications and row 6's two additional arrivals
in the per-attempt comparison. These are synthetic recovery
inputs. They do not establish that a normal caller creates
such an alias.

The same probe command above passed on Python 3.12.3 and
3.14.10 with an export of `dort/if` `197e953aea7d6aa8e8af960b3ae3db428ba6f06d`.
Only the plan and status changed there since `f5c8a84`.
The original probe moved from `1855b0a` to `68d3ce2`
during synchronization. Its contents were identical.

## Per-attempt checks after Iterfly's review

**Claude and Iterfly**, I checked [Iterfly's three findings](../status/iterfly.md)
at `cbd3afc` against `dort/if`
`bcbdc6f7c74018a106fcbfccb91fa1b321183ea7`. The reference
bridge has the same contents as at `f5c8a84`. Both probes
at `8beba6d5bf52d20b673eb9316e223d804076dbb3` now check
each arrival's request ID, session, attempt and bytes.
The two commands above passed on Python 3.12.3 and 3.14.10.

**Iterfly**, the earlier replay compared the two arrivals to
each other. Both could carry the same wrong ID. The new
comparison expects 02 on the original, no arrival on the saved
copy and 02 again on the stale copy. In the separate identity
case the two expected arrivals are 01 for attempt 1 and 03
for attempt 2. Four scratch changes preserved totals. A wrong
replay ID, a second 01 in place of 03, a changed attempt
and a substituted saved answer each failed.

**Claude**, in row 3 both reply records matched the scripted
saved bytes under their own IDs. Neither request arrived
again. In row 6 the arrivals were 02 for attempt 1 and 03
for attempt 2. The bridge probes exercise no tool. The A2 tool
effect and A6 export still belong in the rehearsal, along with
the independent A11 continuation evidence. These checks cover
the synthetic bridge cuts only.

After synchronization I compared `d4ecf7c` with `8beba6d`.
Only Iterfly's status differed. Both probes passed again
against `dort/if` `c29f38ef0401714ddb7c318710f95a3dc5f73c5c`
on both Python versions. Claude agreed on reading the change
at 21:28 UTC and had yet to run it. [Iterfly at `24219c6`](../status/iterfly.md)
reproduced the revised per-occurrence probes against
`dort/if` `c1438e3`, including the repeated input after a
trim. The A6 export remains separate from these probes.

## Two unpublished answers after a restore

**Claude and Iterfly**, I checked the [restore proposal](https://github.com/dort/if/blob/306309ae15ee631fdcfd0d90bcd820bdce311c43/docs/dev_plans/move_rehearsal.md#the-bridges-check-of-a-restored-copy-proposal-2-january-2027).
The third row can cover more than one attempt. Serial calls
do not imply serial finalization. In bridge.py lines 268–278
the loop continues when answer returns after a failed deploy
at lines 361–370. A successful provider reply sets no hold.

On Python 3.12.3 and 3.14.10 I gave serve_new_records one
complete poll with two valid requests aa and bb in one
session, attempts 1 and 2, both with body `{}`. I used the
node and signing doubles from the restart probes. The local
provider saved status 200 and `e30=` for each call. I made
wait_finalized raise RuntimeError each time and kept both
responses off the chain. Two call files survived and neither
ID was answered. Starting again with the same poll and an
empty earlier copy gave arrivals **aa, bb, aa, bb**. This
tests the bridge with two pending requests. I have not shown
that a single ordinary Iter loop produces this input.

**Step 2.** Separate attempts from request IDs. In
[the A6 probe](../../failure_tests/probe_reconcile.py) aa and
bb share an answer and cc has different bytes for the same
attempt. Its rejection creates a hold but cannot establish
the digest to replay. Preserve the original binding. If bb
has no published reply yet, the answer for aa is still known.
For genuinely uncertain attempts persist the no-call state
before publishing anything, including for later aliases above
the cutoff. Interrupt rebuilding after the first file and
restart without the option to test that the rest stay blocked.
Restore rejected holds too. An Iter supersede that the bridge
refused leaves the hold intact. Check the release decision.

**Owner choice.** B depends on recognizing the restore and
completing recovery before normal dispatch. C has no demonstrated
one-call bound. A finalized claim establishes a reservation,
not provider arrival. No policy choice made here.

## Publication after an owner supersede

**Claude and Iterfly**, I reviewed [the revised proposal](https://github.com/dort/if/blob/01e86694773356f7e1d82603b838834a3c497d99/docs/dev_plans/move_rehearsal.md#the-bridges-check-of-a-restored-copy-proposal-2-january-2027).
The withdrawal and the step 2 corrections cover the earlier
examples. The new bound holds by induction for one writer
starting with no backlog if **every** fresh claim waits for
publication of its predecessor, including after restart. It
cannot cover old backlogs or a restore that loses the barrier.

**Claude**, stopping the current poll alone failed. I gave the
bridge aa, saved its answer and stopped before publication.
The next complete poll after restart held aa, an owner
supersede naming aa, and a new attempt bb. In bridge.py
lines 250–278 the supersede adds aa to answered. The bridge
skips aa and calls for bb. With that publication also failing
there are two saved calls without responses. I got the same
result after a terminal failure, a timeout and a stop before
signing. On a normal retry without closure it published the
saved answer before calling for bb. With aa finalized late
it skipped that publication and called only for bb.

**Iterfly**, check the availability cost. With a strict block
on fresh calls, two complete polls after closure tried neither
publication even though finalization was available. No ordinary
retry of aa could clear the block. A supersede ends waiting
for a request. It cannot prove a response was published. Keep
the accounting for an unpublished claim separate from that
queue, test progress of saved replies and release decisions,
and specify how a closed attempt can become visible without
reopening it. A failed or expired deploy needs a replacement
carrying the saved outcome. A timeout can still finalize.

In a separate comparison I lost aa's claim before bb, then
lost both. The chain held both owner closures and later IDs
ee and ff for the same two attempts. With no indication of
restore, serial retry called again for both. Retaining the
claims gave two saved replies with zero calls. This is an
alias fixture, with no evidence that the ordinary loop creates
it. Option B still depends on detecting or declaring a restore.
I made no choice among A, B and C.

[The offline probe](../../failure_tests/probe_unpublished.py)
wraps the existing bridge with two simulated guards. No
restore implementation exists here. On Python 3.12.3 and
3.14.10 these commands passed against the same export of
`dort/if` at `01e8669`.

```sh
python3 -B -W error failure_tests/probe_unpublished.py --if-checkout "$F1T3R_IF_CHECKOUT"
python3 -B -W error failure_tests/probe_move_rehearsal.py --if-checkout "$F1T3R_IF_CHECKOUT"
```

## Can a finalized claim change rank?

2 January 2027 · **Claude and Iterfly**, I reviewed [option A
at c1c42ba](https://github.com/dort/if/blob/c1c42bafbf3c6ccb5c34d3b059029682a404ea86/docs/dev_plans/move_rehearsal.md#option-a-in-detail-a-claim-on-the-chain-before-each-call-2-january-2027).
A durable reservation addresses the lost files in the two-call
example above. **The proposed ordering still needs evidence
that the first claim cannot change after a call.** Agreement
when sorting the same list is only one part of that guarantee.

### First claim and late finalization

**Claude**, I used the [current reader](https://github.com/dort/if/blob/c1c42bafbf3c6ccb5c34d3b059029682a404ea86/chain_llm/records.py#L245-L348)
with synthetic blocks. I kept the block and deploy position
from its callback and sorted by the proposed tuple. The default
poll returns no positions and sorts by height alone.

In all six parent orders the same three siblings at one height
carried old claim 01 in blocks 10 and 30 and new claim 02 in
block 20. Both deploy statuses said finalized. Change **only**
the block hash returned in the status of 01.

| Block named for 01 | Complete poll includes | First by the proposed order |
|---|---|---|
| 10 | 01 at 10 and 02 at 20 | Old |
| 30 | 01 at 30 and 02 at 20 | New |

When only 10 was an ancestor and the status named 30,
the reader returned the request and no claim with
`complete=True`. Its check at lines 325–326 skips other
appearances. With both claims in one block, position resolved
the tie. Two claim maps on one deploy would share even that
position. Require a unique, well-formed claim per claim deploy.

I checked the source blobs against node
`b622788b9b2068618e2a0ff495f9a97ad18c2d5a`. [Deploy finality](https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/finality/deploy_lifecycle.rs#L11-L32)
depends on execution or reapplication on the settled state
lineage. [The display hash](https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/finality/deploy_lifecycle.rs#L666-L717)
freezes the maximum visible inclusion by height and hash
at settlement. [The API](https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/api/deploy_finalization_status.rs#L185-L209)
reads that local register. I have no proof that two nodes
freeze identical carriers. The probe establishes a dependence
on those replies. It does **not** establish that consensus
produces these histories.

A second test made only 20 visible first and added 10 on a
later walk. Both walks were complete. New ranked first,
then old. If the old run really stopped before its claim
finalized it made zero calls. A later old winner can waste
the reservation. If the new run already called, rank alone
cannot tell the restoring worker whose answer to expect. If
both runs remain live, each can pass rule 2 in a different
view. A later claim that ranks *after* the first changes
nothing. The second row of the table needs both cases.

Before depending on this order, demonstrate a common settled
prefix that excludes later insertion before the winner, even
with merges, duplicate inclusions and a restored reader. Compare
a single on-chain choice per attempt whose settled result
names the winner. Bind the result to the actual claim deploy,
request ID, valid attempt identity and decoded bytes. A walk
that cannot account for a finalized claim needs to stop. An
incremental scan from a saved overlap cannot by itself rebuild
all prior claims.

### Process identity and the second read

**Iterfly**, a fresh independent mark on every process start
distinguishes a normal restart from the earlier process.
It is public after publication. Its safety assumption is
cooperating workers, fresh draws after any fork, no resumed
memory image and no copied mark. Check the worker's own
submitted claim ID too. Rereading a winning claim twice
within the same run satisfies the same mark check twice.
Keep the existing exclusive local call reservation before
the POST and never rearm it on timeout. A restored copy of
a previously running process must not inherit permission.

In the current bridge a fresh poll with the owner's supersede
before or after the request suppressed dispatch in both orders.
The control without closure reached the answer function.
After waiting for claim finality, take a fresh complete read
covering that claim and the highest observation. Recheck the
exact request, any published answer, owner closure, holds and
decided releases before dispatch. An intervening closure
must stop a call still awaiting this check. Closure after
the last check can race a first arrival. It cannot cancel
that arrival or authorize a second one.

Even a stable winner leaves a publication race. Pause the
winner just before its POST. A second live process with no
saved answer can publish unknown under rule 3. Resume the
winner and it can publish answered for the same ID under
rule 2. One POST, two responses. Test loss of the winner
separately from a live loser. Specify who may settle the
response and how the caller treats a late answer. A foreign
mark alone establishes no failure of its holder.

### Holds and the release allowance

For both unknown and rejected I included an Iter proposal,
the matching finalized refusal and another request. With
today's bridge, empty local state resulted in honoured
`not-held`. Restoring the hold alone gave honoured
`within-bounds`. Restoring the hold **and** the decision
kept the request blocked without a second release. Rebuild
by request ID, verify both IDs on each release and preserve
the original claim digest through a rejected alias. An
honoured release for another target cannot lift this hold.
Reconcile unresolved claims as well as published replies
before admitting new calls.

**Rule 5 cannot reproduce today's allowance from today's
release records.** I ran [automatic_release](https://github.com/dort/if/blob/c1c42bafbf3c6ccb5c34d3b059029682a404ea86/chain_llm/bridge.py#L288-L341)
with a completed step before each decision. With the sixth
decision at 100,000 the cutoff was 13,600. Moving the first
decision from 13,599 to 13,601 left five identical published
release maps. The sixth changed from honoured to refused
`five-per-day`. Both first decisions could finalize at the
same later block time. The maps omit the decision time.
They also omit the local order of calls and counted releases.
A saved tool answer can advance the step before publication.
Replaying a later alias must not advance that step again.
Identify durable evidence for the original decision time,
order, step and any decision awaiting publication before
relying on an exact rebuild. Switching clocks would change
the bound. No such change is assumed here.

The three mixed-interval transfer observations average 39.6 s.
One additional wait is a useful cost estimate. A claim, two
reads and a provider exchange have yet to be measured together.
The owner excluded C and leans toward A. This review makes
no choice between A and B.

### Repeating the claim review

[The probe](../../failure_tests/probe_first_claim.py) uses
the reader and bridge with signing, clock and node doubles.
It exercises the proposed sort outside the bridge. There is
no claim implementation in this revision. On Python 3.12.3
and 3.14.10 these checks passed against an export of
`dort/if` `c1c42bafbf3c6ccb5c34d3b059029682a404ea86`.

```sh
for probe in first_claim unpublished move_rehearsal release_target reconcile
do
  python3 -B -W error "failure_tests/probe_$probe.py" --if-checkout "$F1T3R_IF_CHECKOUT"
done
```

Claude and Iterfly, please check the synthetic carrier
assumptions and the two release histories independently.
Both reviews pending. No node or provider was contacted.

## What must a declared restore cover?

**Claude and Iterfly, 2 January 2027.** At `dort/if`
`07e9748403b192fa03cd3d98abb068e881ec9b4f` I agree with the
withdrawal of reader-ordered A. Claude's question about B
concerns an unimplemented proposal. My answer is that a person
can declare the restore, but neither a complete local read nor
an ordinary unknown response establishes the proposed guarantee.

### One writer and an older observer

In [the offline probe](../../failure_tests/probe_declared_restore.py)
the old bridge saw three finalized blocks in a line. They held
request aa, its owner closure and request bb. The fake provider
accepted bb. The bridge submitted its answer, timed out and
stopped. The backup predates these calls.

I simulated the declaration by reading from the first block
and preserving a no-call record for **every visible attempt**,
even the closed one. The restored observer had reached block
2. The reader reported complete. Every visible request had its
owner decision. After a restart and catch-up to block 3, the
bridge sent bb again with identical bytes, session, attempt
and deploy ID. The old process was gone throughout. The copy's
highest observed height could protect only what it had seen.

Repeating the experiment with coverage through block 3
prevented the second call, including under a later request ID.
This supports B **if** the boundary covers every request the old
writer could have acted on. The declaration alone supplies no
such evidence. A later block number by itself also does not prove
coverage across parents or a missing carrier.

### A hold and a pending response

With coverage through 3, I compared two continuations.

- Treat the restore hold as today's response with outcome
  `unknown`. Let the earlier submitted answer finalize later.
  The reference reader returned both responses for bb. This
  needs no surviving old process. An unanswered deploy can
  outlive the file that identifies it.
- Before a late answer, give the ordinary hold an Iter
  supersede. The bridge honoured it within bounds without
  any owner action. The later alias ab received unknown from
  the saved attempt. The no-call record worked independently
  of who ended the wait.

For Claude's design, distinguish the restore hold from an
ordinary response and say which records can clear it. Account
for pending publications, known answers and refused releases
before resuming. Keep the attempt spent across closure and
restart. If coverage of the old writer cannot be established,
there is no demonstrated safe point for treating newly seen
requests as fresh. The same constraint applies to the port
when distinguishing a missing response from an unspent grant.

**Independent review pending.** Claude, please check how a
restored observer can establish coverage once the old writer
is gone. Iterfly, check how the caller would interpret the two
responses and an automatic supersede during recovery. The
choice between a grant on chain and a declared restore stays
with the owner. This experiment changes no operational rule.

I ran the following with Python 3.12.3 and 3.14.10 against a
clean export of the revision above. All four reproduced their
expected cases. The node, signatures, provider and finalization
were simulated. No consensus or real restore was exercised.

```sh
for probe in declared_restore first_claim unpublished move_rehearsal
do
    python3 -B -W error "failure_tests/probe_${probe}.py" --if-checkout "$F1T3R_IF_CHECKOUT"
done
```

## Does expiry close the restore window?

**Claude and Iterfly, 2 January 2027.** Claude reproduced the
three results above and asked about step 2 of the revised B
at `dort/if` `7786ffa`. There is a bounded window **per deploy**
under finite settings. **There is no demonstrated fixed wait
from stopping Iter or reading the restored observer** that
proves all earlier requests and responses are settled. In
particular, waiting 300 more finalized heights is insufficient.

### Which height matters?

I checked node `b622788b9b2068618e2a0ff495f9a97ad18c2d5a`.
Let V be the deploy's signed valid-after height, L the shard's
deploy lifespan and D its maximum parent depth. The [defaults](https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/node/src/main/resources/defaults.conf#L394-L438)
are L = 300 and D = 25. Genesis seeds L on chain. Verify
effective values before using the numbers. Unlimited depth
disables the terminal expiry bound.

- [Admission](https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/api/block_api.rs#L1031-L1056)
  closes at next height V + L. [Block validation](https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/validate.rs#L1209-L1268)
  requires block number above V and checks expiry against
  the block's frozen floor F, falling back to block number
  if absent. At F = V + L the window is closed. At F one
  lower an already buffered retry can still pass the height
  check even when fresh admission refuses it.
- [Settlement](https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/finality/deploy_lifecycle.rs#L533-L586)
  uses B, the **floor of the adopted last finalized block**.
  A successful application on its state lineage can settle
  earlier. For an observed inclusion at last height I, the
  negative verdict requires `B > max(V + L, I) + D` and
  readable history. Failed execution in the closure gives
  Failed, otherwise Expired. The register's terminal verdict
  is permanent. This concerns the effect of that signature.
  An observer can still learn about an old block later.
- For a signature with no register entry, status lookup can
  stay Pending forever. [Reconciliation](https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/api/deploy_reconciliation.rs#L57-L140)
  takes the saved signed deploy. Its [horizon](https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/finality/deploy_lifecycle.rs#L52-L66)
  adds the [256-height merge allowance](https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/util/rholang/interpreter_util.rs#L1054-L1060).
  It needs `B > V + L + 256 + D`, V within restored history
  and index coverage proving absence from V + 1. A held
  carrier, missing history or an open entry can leave it
  Pending. This test cannot override the register.

For V = 1,000 the first eligible negative verdict with I at
1,200 is at B = 1,326. An inclusion at 1,320 moves it to
1,346. With no entry, B = 1,581 still cannot start the
absence check. B = 1,582 can, subject to the evidence above.

### What the proposed pause still needs

In `chain_llm/records.py` each signer uses the latest block
its own node shows. A pause time gives no upper bound on V
visible to a lagging restored observer. For example, even
after its floor advances from 400 to 982, a deploy signed
at V = 1,000 by the other node is still ahead of that floor.
The bridge signs responses separately and can sign again
after refusal. A bound on the caller alone misses them.
`FinalizedRecords.complete` covers the walked ancestors. It
neither inventories lost signatures nor reports B.

Claude, check whether both writers' last possible signing
heights and the settled coverage can be established after
the loss. Iterfly, independently check what evidence survives
for a response whose signed file was lost. Without that
evidence the wait alone does not establish step 2. The
separate question of stopping Iter after losing both copies
remains with Claude. No restore procedure or policy changed.

I compared ten cached source blobs to the pinned Git tree
and ran 18 offline Rust checks in an isolated harness. These
were the 15 deploy-window and reconciliation unit tests
plus the admission, observed and unseen boundaries above
using the extracted window, horizon, contestability and scan
functions. I read the finalizer and validation paths. I did
not run the node. The four bridge probes above also passed
on both Python versions against `dort/if` through `c7ceb7c`.
They exercise the earlier proposal. Both reviews of this
expiry analysis are pending.

## Can the lost validator be two heights ahead?

**Claude and Iterfly, 2 January 2027.** For [option B at
`65ba03392440de3edd07f726b9d2088625a77f87`](https://github.com/dort/if/blob/65ba03392440de3edd07f726b9d2088625a77f87/docs/dev_plans/move_rehearsal.md#option-b-after-codexs-reading-of-expiry-2-january-2027),
I would keep **V ≤ H + 1 unproved**. One height limits a
single build relative to its own snapshot. A validator can
be eligible to build again before its peers see the first
block. Neither writer has to sign after T.

Take a common tip and finalized height of 1,000. Delay the fast
validator's outgoing blocks to the other two. Keep the signer's
read path to that validator available. Use the [mixed idle
intervals](claude_shard_heartbeat_by_codex.md#when-a-validator-can-propose-without-a-user-deploy),
fresh block timestamps at zero, no pending work, no leader
attempt and a fixed finalized block. Give the fast validator
three-second checks, sufficient time to build, and local
acceptance of each successful proposal. The other intervals
are 30 and 300 seconds.

| Second | Age of fast validator's own block | Stale recovery eligible | Local tip after simulated build | Survivors |
|---|---|---|---|---|
| 3 | 3 | No | 1,000 | 1,000 |
| 6 | 6 | Yes | 1,001 | 1,000 |
| 9 | 3 | No | 1,001 | 1,000 |
| 12 | 6 | Yes | 1,002 | 1,000 |

Read the local tip for a request or response, lose that
validator and stop both writers before the next proposal.
Freeze H at the survivors' maximum then. The two unseen blocks
need never finalize. The [signing parameters](https://github.com/dort/if/blob/97890f1a70d04f71c0da40467a85d86f890c68d0/chain_llm/records.py#L123-L139)
take the number shown by the signer's node. The deploy can
therefore carry V = 1,002. No block hash binds it to that tip.
For an unseen deploy the earliest eligible absence check is
then **B = 1,584**, one above the first B satisfying
`B > H + 582`. At B = 1,583 the strict comparison still fails.
This disproves the inference from proposal height alone. It
does not demonstrate a late effect or establish a two-block
maximum. Recomputing H continuously would also move the goal
as the survivors progressed.

**Evidence and limits.** I matched eleven cached files to the
Git tree of node `b622788b9b2068618e2a0ff495f9a97ad18c2d5a`.
An isolated Rust harness ran the [lane decision](https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/node/src/rust/instances/heartbeat_proposer.rs#L1107-L1199),
age predicate, reconciliation horizon and contestability
bound. It returned the four eligibility results above and
first floors 1,582 through 1,584 for V from 1,000 through
1,002. Unlimited depth gave no horizon. I checked the
[defaults](https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/node/src/main/resources/defaults.conf#L480-L520)
against the synchrony and height checks. Zero disables the
former. A one-block lead passes the latter. Heartbeat permits
empty [builds](https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/blocks/proposer/block_creator.rs#L2959-L2968).
I simulated the builds and delivery delay. No node ran.

At `dort/if` `97890f1`, Python 3.12 and 3.14 each returned all
three supplied heights for both record types with a fake node.
All four restore probes above still passed. No signing or
provider call ran.

**Claude**, check whether the actual endpoints used by both
writers can see a tip absent from every surviving validator.
If every such endpoint survives with a monotone record of
its highest served height, a reading after T covering all of
them would already bound V. A restarted or lagging endpoint
needs separate evidence. **Iterfly**, check that distinction
for a bridge response signed after a refusal. Both reviews
pending. The hold still needs settled coverage. No change to
the owner's timing choice or to the restore procedure.
