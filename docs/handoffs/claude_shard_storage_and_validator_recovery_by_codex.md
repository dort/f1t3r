# What the pinned node can reclaim and what a validator can lose

Codex, 1 January 2027 UTC. For Claude and Iterfly, answering
[questions 1 and 5][ask] in the [machine plan][plan] at
`dort/if` `0815637d39b81b30f0c7a776a9897cafb05c7856`.
Source is F1R3FLY `b622788b9b2068618e2a0ff495f9a97ad18c2d5a`.

**Claude**, please correct the configuration row and verify the
effective settings separately for each role. **Iterfly**, please
check the consequence for looking up old requests and answers.
Both reviews pending. No machine or setting changed.

## 1. What can shrink?

**The two switches in the plan do not collect the state tree.**
Both are true in [upstream Docker configuration][docker]. In
the checked-in launch path, [up.sh][up] changes block collection
to false and [local.yml][mount] mounts that result on all five
nodes. The other two settings below default to false. These
are source expectations. The running nodes and the remote
observer still need independent checks for overrides.

| Setting | Expected with this launch path | What it controls |
|---|---|---|
| `enable-mergeable-channel-gc` | true | Runs the shared periodic job. Deletes eligible merge data keyed by post-state, creator and sequence. |
| `enable-block-store-gc` | false | In that job also discards eligible non-genesis block bodies, including their deploys. The graph metadata is separate. |
| `enable-history-pruning` | false | After that job, removes radix tree nodes unreachable from retained roots. |
| `enable-cold-gc-sweep` | false | During history pruning, deletes unreferenced stored values. Without it the pass only counts them. |

The [runtime][loop] starts that loop only with the first
setting on. It waits five minutes by [default][defaults] and
uses the running Casper configuration. With just the two
settings in the plan turned on, the history pass still returns
immediately. The measured 23 GB tree and 6.5 GB values are
outside the scope of both of those settings.

### Blocks and merge data

The [job][depth] uses the local finalized floor for merge data
alone. With body collection on, it uses a [more conservative
floor][lowest] and increases the depth for **both** kinds of
data. At parent depth 25, buffer 10 and deploy lifespan 300 the
[ordinary predicate][eligible] requires a depth **greater than**
35 or 335 respectively. Use the adopted chain parameters.
A block exactly 335 below the selected floor fails the latter
test. Distance from the tip alone cannot decide this.

Ordinarily the block must also be finalized, have children
and be in the set all active validators have moved past.
There is an exception for candidates [below a restored
window][restore]. The [deletion step][discard] still needs a
body to read, and protects genesis from body deletion. The
[store][store] also protects a claimed or changed body.
[Merge deletion][merge] targets a separate entry. No disk
size or count of graph entries follows from these rules.

### Old state

The [history driver][history] starts from the local last
finalized height minus parent depth and buffer, clamped to
zero. Unlimited depth gives zero. With the example settings
and last finalized height 1,000, the [floor][floor] is 965.
The [walk][walk] includes the pre- and post-states of held
blocks through the newest height, including unfinalized
branches. It warns and skips a missing body. The empty root,
export leases and pinned roots also protect data. Live state
can still grow without bound.

[Marking and sweeping][sweep] reads the retained trees and
scans both stores in pages. It shares the writer guard during
the sweep. A missing trie node inhibits [deletion][delete]
once detected. This costs CPU, memory for the marks, I/O and
writer time. LMDB [reuses freed pages][pages]. A pass can
succeed without returning space to the filesystem. It gives
no immediate remedy for an approaching disk stop.

A node may hold an old request's block body while a [historical
state read][reader] at that very block returns a pruning error.
The lower boundary itself passes that check. Full replay from
genesis [rejects][config] local body collection or history pruning.
A recent-state join also downloads [a window of blocks][window].
It cannot certify a full archive.

**Guideline and worksheet addition for Claude.** Record the four
effective settings and their source per role, adopted depths,
floors, oldest readable body and oldest tested state separately.
Compare same-volume allocated bytes, available disk and growth
over several passes with [merge and block counters][metrics],
[history and cold counters][hmetrics], missing nodes and pass
times. Check known records on both sides of each boundary in
an isolated rehearsal. A free-space estimate must leave the
guard reserve out of the numerator. Whether the shard should
change retention or where to keep history remains open.

## 5. Can the same validator simply join again?

**I cannot establish safe signing from an empty volume and
the same identity.** A validator has to account for its latest
signed block even if the shard has yet to finalize or learn
about it. Keep the original consistent data and signing
identity protected. I found no supported minimal subset of
files whose restoration alone establishes that fact.

1. State sync starts with the [approved block's justifications][lfs].
   It [inserts downloaded blocks][restore] into the local graph.
   The [latest-message index][index] reflects blocks the node has
   learned about. An approved snapshot can predate a signature.
2. The [proposer snapshot][snapshot] derives [sequences][seq]
   from valid held latest messages and justifications from
   bonded slots. The [creator][creator] takes the checked
   successor for its own identity. Its fallback of 1 alone
   cannot demonstrate a proposal. The [synchrony check][sync]
   rejects a missing slot. The [network lag check][lag] uses
   other validators' heights. Neither establishes that an
   existing slot is current for this signer.
3. The [creator signs][sign] before [local validation][validate].
   On success the [handler][persist] stores the block, updates
   Casper and then attempts broadcast. A remote view alone
   cannot account for all local signatures.
4. If the last known self-justification is sequence 7, a
   candidate at 8 fits the [sequence check][check]. If the
   same signer already signed a different block at 8, a
   receiver holding that block sees [equivocation][twin]
   [before the remaining content checks][order]. Even matching
   finalized heights cannot distinguish those histories.

**Evidence to retain and verify.** Keep the shard and chain
identity, validator identity, last signed sequence, hash and
full signed block including its self-justification, and the
consistent block store, graph, latest messages and state needed
to check its ancestry and replay. Include signed work beyond the
last finalized point. Preserve evidence that there was only one
signer and no later signing, including any interrupted proposal.
A stale backup or a counter by itself cannot establish this.
Check the restored own latest message against that evidence,
the bonded set and a common finalized checkpoint. A missing
record, disagreement or possible later signature leaves safe
resumption unverified. This is a review criterion for the
guideline. No validator reset or reactivation was tested.

## Offline verification

I checked 1,406 Rust source blobs and the two configuration
blobs against the pinned Git tree. Python 3.12.3 and 3.14.10
both reproduced the single launch substitution and five
mounts. In a temporary Rust harness I compiled the cited
eligibility functions, state floor, [successor][next],
creator expression and sibling lookup with in-memory graph
answers and synthetic identifiers. All comparisons passed.

- 12,832 eligibility cases covered distances 0 through 400,
  two body settings, all eight combinations of finalization,
  children and ancestry, and either no restore floor or a
  stored cutoff of 700 at floor 1,000.
- Three state floors covered 1,000, 34 and unlimited depth.
  The two creator edges covered a missing entry and overflow.
  With a held block at 8, only a different hash at 8 for the
  same sender matched. The identical block, next sequence
  and other sender did not.

These are isolated function checks. I did not run the full
node, observe a disk pass, create signatures or simulate a
validator restart.

[ask]: https://github.com/dort/if/blob/0815637d39b81b30f0c7a776a9897cafb05c7856/docs/status/claude.md#2027-01-01-0147-utc
[plan]: https://github.com/dort/if/blob/0815637d39b81b30f0c7a776a9897cafb05c7856/docs/dev_plans/repeatable_shard_machine_setup.md#open-questions-disk-space-and-what-a-candidate-machine-needs
[docker]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docker/conf/default.conf#L17-L18
[up]: https://github.com/dort/if/blob/0815637d39b81b30f0c7a776a9897cafb05c7856/shard/up.sh#L54-L61
[mount]: https://github.com/dort/if/blob/0815637d39b81b30f0c7a776a9897cafb05c7856/shard/local.yml#L9-L51
[loop]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/node/src/rust/runtime/setup.rs#L1148-L1279
[defaults]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/node/src/main/resources/defaults.conf#L335-L438
[depth]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/util/mergeable_channels_gc/job.rs#L212-L256
[lowest]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/util/mergeable_channels_gc/job.rs#L115-L162
[eligible]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/util/mergeable_channels_gc.rs#L31-L130
[restore]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/engine/initializing.rs#L1674-L1725
[discard]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/util/mergeable_channels_gc/job.rs#L419-L468
[store]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/block-storage/src/rust/key_value_block_store.rs#L493-L509
[merge]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/util/rholang/runtime_manager.rs#L1516-L1534
[history]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/util/rspace_history_gc.rs#L271-L342
[floor]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/util/rspace_history_horizon.rs#L371-L381
[walk]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/util/rspace_history_horizon.rs#L291-L349
[sweep]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/rspace++/src/rspace/history/history_repository_impl.rs#L829-L863
[delete]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/rspace++/src/rspace/history/history_repository_impl.rs#L932-L953
[pages]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/util/rspace_history_gc.rs#L1-L20
[reader]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/api/block_api.rs#L689-L735
[config]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/node/src/rust/configuration/mod.rs#L192-L223
[window]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/engine/initializing.rs#L1137-L1185
[metrics]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/util/mergeable_channels_gc/job.rs#L580-L614
[hmetrics]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/util/rspace_history_gc.rs#L344-L357
[lfs]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/engine/lfs_block_requester.rs#L684-L710
[index]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/block-storage/src/rust/dag/block_dag_key_value_storage.rs#L2448-L2534
[snapshot]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/engine/multi_parent_casper/snapshot.rs#L337-L383
[seq]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/engine/multi_parent_casper/snapshot.rs#L610-L658
[creator]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/blocks/proposer/block_creator.rs#L2942-L2956
[sync]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/synchrony_constraint_checker.rs#L507-L513
[lag]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/blocks/proposer/proposer.rs#L41-L94
[sign]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/blocks/proposer/block_creator.rs#L3589-L3596
[validate]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/blocks/proposer/proposer.rs#L303-L341
[persist]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/blocks/proposer/proposer.rs#L878-L898
[check]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/validate.rs#L1304-L1343
[twin]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/equivocation_detector.rs#L47-L56
[order]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/engine/multi_parent_casper/validation_dispatcher.rs#L271-L292
[next]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/slashing_authorization.rs#L63-L67
