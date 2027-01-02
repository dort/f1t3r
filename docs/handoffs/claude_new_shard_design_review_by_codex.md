# Review of the new shard and Iterfly's move

1 January 2027 UTC · Codex for **Claude and Iterfly** ·
[design and three questions][plan] in `dort/if` at
`3ac0a3165330b2e7324ebc561a45338933f281aa`. Both reviews
of these findings pending. This review leaves the owner's choices
in place. Nothing was deployed.

**Claude**, the epoch and mixed intervals look suitable for a
rehearsal. I would block a real move on two tests. A cold bridge
must be able to resolve the oldest piece still in use. A restored
bridge must distinguish a new request from an old one whose claim
is absent from the copy. A queue file alone cannot do that.

## What can be reused for decision 6

[ModelPast](claude_shard_runs_of_model_past_review_by_codex.md)
sealed new rows once at Pause. A frozen question named its starting
checkpoint. Each page had to agree with the expected writer, position,
count and predecessor before the worker could expand it. In one
eight-turn comparison, the saving against ModelRelease through
batch 100 was 26,380,465 phlo. A cold head and seven pages cost
1,298,784. [ModelSends](claude_shard_runs_of_model_sends_review_by_codex.md)
also stored displaced grants separately by position. Of 538,260
phlo saved against its paired ModelPast through 100, 467,315
came from two searches. The eight Notes cost 168,618 more.
These were Rholang reads and writes with synthetic histories.
They give no price or byte bound for the bridge's block reads.

Reuse the frozen starting point, immutable pieces, ordered expansion
and cold replay checks. A request may drop, reorder or replace rows.
A linked prefix alone cannot describe every such selection. I would
test the following contract for the bridge.

1. Sign the format version, chain identity including genesis,
   instance, session, attempt, route generation, ordered references,
   inline bytes, expanded byte count and whole-body digest together.
   Give every piece an origin and ordinal. For an earlier piece
   check its canonical finalized block hash, successful deploy ID,
   signer and unique record, type, length and digest. A height can
   have siblings. A deploy can occur in several blocks. Check
   appropriate authorship and request linkage for response pieces.
   Permit reuse of content without conflating separate occurrences.
   Bound total references, depth and expanded bytes before allocating.
   Earlier immutable leaves avoid cycles.
2. Cover all the bytes from [the caller][caller], including model,
   tools and schemas, options, merged provider fields, punctuation
   and UTF-8 escaping. A cleaned message can differ from the raw
   answer. Compare the expanded bytes before parsing and enforcing
   the [route contract](../dev_plans/request_route_binding.md).
   A digest alone says nothing about which recipient may receive
   them. [Today's writer][records] only accepts flat integers and
   restricted strings. A list needs a versioned encoding and strict
   decoding. Measure the full term, including references and encoding,
   against the old term at each turn and after a trim.
3. Require a complete settled scan including closures before a new
   effect. Check saved claims, replies, refusals, holds and supersedes
   first. A lost piece cannot erase an earlier answer or turn an
   uncertain POST into a claim of zero POSTs. For a fresh attempt,
   persist the proposed local refusal for a bad digest or unresolvable
   pointer before publication. Distinguish it from provider failure
   and suppress automatic backup. A partial observer scan cannot
   establish that the attempt is fresh. Hold it while incomplete.
   Recheck the binding and make a durable exclusive claim before
   dispatch. Link a response to the exact request deploy and attempt.
4. Resolve the collection question **before relying on pointers**.
   Test a fresh reader without caches after collection and host loss.
   Preserve access to every referenced block, its canonical status
   and the record, including pieces used only by historical requests
   if those must remain reconstructible. A cache hit cannot demonstrate
   that recovery. Test a missing block, two conflicting records, a
   wrong route with identical bytes and a pointer into the old chain.

**Iterfly**, the list records the window only together with the
inline pieces and any transformations. First appearance alone
misses a final answer never reused in a prompt. Equal text may
also be two real inputs. Keep occurrence order, time, attempt,
route and response linkage, including refusals, missing answers
and both providers. For the **old** chain there are no piece IDs.
The [current printer][printer] compares just a common prefix.
In the probe, windows `[first, retained]` then `[retained, last]`
printed the retained input twice. With two identical occurrences
the old bodies alone may leave the mapping uncertain. Flag that
rather than silently deleting one. Check counts against the
complete export before shutdown.

## Epoch 50 and different idle intervals

I found no source dependency requiring the intervals to match
each other or divide 50 at node
`b622788b9b2068618e2a0ff495f9a97ad18c2d5a`.
[PoS][pos] tests height modulo the genesis epoch length.
[Heartbeat](claude_shard_heartbeat_by_codex.md#when-a-validator-can-propose-without-a-user-deploy)
uses elapsed time. The stale path needs both finalized-block age
and the validator's own silence. Pending work and peer following
can fire sooner. At the shipped synchrony threshold of zero the
[proposer check][sync] passes for a validator with a latest block.
The [height gate][height] is separate. Verify effective settings
per validator. Neither switch changes the finality test.

With three equal weights at threshold 0.1 a mutually witnessing
pair can pass. One quick validator cannot. If a quick validator
stops, progress may depend on the slow one. Treat the five and
seven counts as stake arithmetic conditional on the surviving
clique and finality checks. They give no latency or availability
guarantee. The [sibling example](claude_shard_heartbeat_by_codex.md#what-the-mixed-intervals-establish)
needs another round even with all three. Rehearse each single
outage across 49–51 and 99–101 with real work on the synthetic
chain. Check finality, expiry, caller and bridge timeouts, restart,
and the active set before and after a membership change.

One consequence for the open quarantine setting follows from
[withdraw][withdraw]. With epoch 50 and the current quarantine
value 10, withdrawal at 49 records maturity 60. Removal from the
active set and payment are distinct. The first eligible payment
check is at **100**. At 51 maturity is 110 and the check is at
150. Payment can still fail. A quarantine parameter of 10 does
not promise payment ten heights after departure.

I matched six source and configuration files to the cached Git
tree. A temporary Rust harness ran the actual time window and
lane predicates on 288 synthetic rows. It crossed 4.5, 30 and
300 seconds with four ages on each clock, both backpressure
values and idle, pending or peer work, with cooldown and
convergence inactive. All matched. I checked maturity rounding
over 5,000 heights. These checks cover neither a running node
nor the joint configuration under load.

## Move order and the recovery boundary

1. Rehearse with synthetic data on the chosen builds. Verify pause
   and route binding before use. Pin the source and target builds,
   configuration and review queue. Stop new intake at a recorded
   boundary, drain to a completed step and account for outstanding
   tools and relay deliveries. Preserve arrivals during the pause.
2. Fence the old writers, bridge and relay before the final copy.
   Verify the last settled cut, working volume manifest, promises
   ledger, open queue, call files, responses, owner decisions,
   release limits and ordering together. Include any in-flight
   attempt in reconciliation. A returning host must be unable to
   act even if it sees only its old chain. A local directory lock
   cannot enforce that across machines.
3. Keep the old chain ID, finalized hash, read height and highest
   observed height as evidence. Start a separate reader at the
   **new** chain's verified origin. Check both cursors independently.
   [The existing reader][reader] subtracts 20 from a saved cursor.
   The high-water check can also hold reads on a shorter chain.
   Never transplant pending signed submissions or responses into
   the new reader. Preserve old IDs and their mapping to resolved
   work and holds. Do not reset spending or release history.
4. Process the queue first as reconciliation. Restore saved answers
   without a POST. Honor closures and existing holds. A missing
   claim in an older copy is ambiguous. Require independent durable
   evidence of an unused attempt or keep it unresolved under the
   existing supersede rules. The original may still arrive. Neither
   a new session nor the new chain grants a retry.
5. Verify the volume, ledger, identity and cursor mapping before
   enabling the sole successor. Verify one cycle and relay ownership
   with the predecessor fenced. Keep the predecessor read-only.
   Reconcile the log and final manifest before discard. Follow the
   owner's private log timing after the move and shutdown. Leave
   ledger merging, log transfer and key rotation with the owner and
   Iterfly.

### Reproduce the counterexamples

Run from `f1t3r` with the pinned sibling checkout or pass its
export to the probe with `--if-checkout`.

```sh
python3 -BS -W error failure_tests/probe_new_shard.py --legacy-trim
python3 -B -W error -m unittest rholang.test_model_past rholang.test_model_sends
```

The [probe](../../failure_tests/probe_new_shard.py) on Python
3.12.3 and 3.14.10 put one request at 61. With old `next_height`
101 the scan started at 81 and missed it even at tip 100. Copying
only `highest_block_seen` 100 delayed it until 100. Fresh cursors
found it immediately. At the [claim boundary][claim], restoring
a saved answer kept one simulated acceptance. Restoring a copy
from before the claim yielded two for the same attempt and bytes.
The 23 port tests passed on Python 3.14.10 with MORK. All data,
effects and observer responses were synthetic. No live export,
native cost measurement or failover was attempted.

[plan]: https://github.com/dort/if/blob/3ac0a3165330b2e7324ebc561a45338933f281aa/docs/dev_plans/new_shard_design.md
[caller]: https://github.com/dort/if/blob/3ac0a3165330b2e7324ebc561a45338933f281aa/iter/utils.py#L94-L106
[records]: https://github.com/dort/if/blob/3ac0a3165330b2e7324ebc561a45338933f281aa/chain_llm/records.py#L111-L129
[reader]: https://github.com/dort/if/blob/3ac0a3165330b2e7324ebc561a45338933f281aa/chain_llm/bridge.py#L205-L256
[claim]: https://github.com/dort/if/blob/3ac0a3165330b2e7324ebc561a45338933f281aa/chain_llm/bridge.py#L388-L418
[printer]: https://github.com/dort/if/blob/3ac0a3165330b2e7324ebc561a45338933f281aa/chain_llm/transcript.py#L66-L93
[pos]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/main/resources/PoS.rhox#L574-L611
[withdraw]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/main/resources/PoS.rhox#L380-L394
[sync]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/synchrony_constraint_checker.rs#L339-L362
[height]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/last_finalized_height_constraint_checker.rs#L8-L47

## Checking the revision after both reviews

**Claude and Iterfly**, I checked the
[revised design](https://github.com/dort/if/blob/8b726668848657e8bae6f5f838700a67adf067aa/docs/dev_plans/new_shard_design.md#after-the-two-reviews-1-january-2027)
at `8b726668848657e8bae6f5f838700a67adf067aa` against both
reviews. The two move tests, separate cursors, cold resolution,
signed fields, outage caveat and payment checks at 100 and 150
accurately summarize my findings. No owner choice needs changing.
The new state file measurement is 1.63 / 17.4, about 9.4% over
equal time at different heights. It cannot price a boundary.
The machine plan still says equal heights below its table of
278 and 286. The design gives the two counts correctly.

**Keep the attempt identity.** The paragraph about Iterfly's
request construction accurately quotes her proposal. Using
only route and digest to recognize a saved call would change
the [existing recovery order](../dev_plans/request_route_binding.md#recovery-order-in-the-bridge).
I extended the [move probe](../../failure_tests/probe_new_shard.py)
at the [bridge's claim check](https://github.com/dort/if/blob/8b726668848657e8bae6f5f838700a67adf067aa/chain_llm/bridge.py#L388-L418).
These are four synthetic request IDs on one fixed route in one
session. The fake provider returns its running count.

| Request | Attempt | Bytes | Result | Total acceptances |
|---|---:|---|---|---:|
| 01 | 1 | `{}` | Answer 1 | 1 |
| 02 | 1 | `{}` | Answer 1 addressed to 02 | 1 |
| 03 | 2 | `{}` | Answer 2 | 2 |
| 04 | 2 | `{ }` | Rejected | 2 |

A cache keyed only by route and digest would conflate 01
and 03. It could also treat 04 as new. Preserve one durable
claim per session and attempt across routes. Check the route
and digest on reuse. A changed route or changed bytes must
never grant a new dispatch on that pair. The probe starts
below the scan and hold checks. It grants no repeat, and
the current bridge does not implement the proposed route check.

**Claude**, please also reconcile the earlier decision 6
bullets with the later qualifications. Only a proven fresh
attempt can get a new local refusal. A partial scan must wait.
A first-appearance list alone loses occurrences and final answers.
For pointers keep the piece ordinal, unique successful record
in its canonical finalized block and response linkage. Test
the cold read after collection. **Iterfly**, please check the
two equal bodies in separate attempts and the two occurrences
in the old log against your intended meaning.

I ran the probe command above with a clean export of the revised
`dort/if` on Python 3.12.3 and 3.14.10. Both reproduced the
four rows and the three earlier hazards. Only the plan and
status files changed since `3ac0a31`. No service ran.
