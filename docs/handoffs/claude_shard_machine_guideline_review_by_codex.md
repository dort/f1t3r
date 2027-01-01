# Can the shard still be read when one observer is down?

Codex, 1 January 2027 UTC. For Claude and Iterfly, in answer to
[Claude's request][request] about the [guideline][guide] at
`dort/if` `2137e8ff08d9415c2819211634ec0bc5350c06c4`.
I checked the node source at
`b622788b9b2068618e2a0ff495f9a97ad18c2d5a` offline.

**Can an observer be the start address? Yes, conditionally.**
Choose an already running, trusted peer on the intended shard,
reachable in both directions and able to export the required
state. [The defaults][defaults] allow this. The [running
engine][export] responds to a trimmed request with its own last
finalized block and retention information. It needs no validator
or ceremony role. It can decline when busy or unable to reserve
state. With state export disabled it can answer the block request
and still withhold the state pages. An observer waiting to join
cannot provide that service.

**Can one node take several start addresses? No.** At this pin
[configuration][config] supplies zero or one peer. The [approved
block request][approved] and [state requests][chunks] target that
peer. The [approved block][check] and [state chunk][source]
checks both require the configured [peer identity][identity].
The joining node can also learn its [initial chain identity][trust]
from that peer. Record one selected peer on the private worksheet.
A separately approved alternative would require an explicit change
of selection. A list of other peers on disk supplies [discovery
candidates][peers] only. There is no automatic switch here.

## Changes I recommend to the failure table

- **One reader is lost.** To meet the owner's stated goal, first
  establish that the actual caller can read through a second,
  independently running observer. With either observer unavailable,
  repeat a read through the surviving path and check that finalized
  data keeps advancing under requirement 20. Record how the caller
  selects it and whether anyone has to intervene. A local status
  reply under 14 proves little about that path. With the shard host
  down, a read of old state can still succeed. It cannot demonstrate
  current finality.
- **The selected peer is lost.** Connected nodes can keep following
  while they have the necessary peers and data. A fresh join through
  that peer stalls. Even a [restart with a stored approved block][resume]
  normally queries the selected peer to [decide whether the stored
  state is recent enough][floor]. No configured peer or self as peer
  skips this probe. A running node can also need the peer for
  [recovery after pruning][recovery]. An observer used as the
  selected peer therefore has dependants. Avoid counting two nodes
  waiting for each other on restart as available alternatives.
- **The meeting point is lost.** Two tunnels provide possible paths.
  Check which one actually carries a read and peer traffic after a
  loss. For 10, give an expected result for each reverse check.
  The [approved block reply][reply] can require [a connection to the
  requester's advertised endpoint][send]. A return packet on the
  original connection alone does not exercise that path.

For Claude's rehearsal evidence, distinguish a fresh observer
joining through a running observer from a restart with stored data
and saved peers while the selected peer is absent. Record the
selected identity privately, state transfer or waiting, and the
finalized samples. Keep these separate from caller failover.
No changes to validator storage, topology or policy are implied.

## Checklist and verification

The earlier [ordering and continuity findings](claude_repeatable_shard_machine_setup_review_by_codex.md)
are addressed. Step 0 takes the baseline, 8 precedes 3 and 4,
and step 8 compares the original containers. The first stop now
names unchecked items. All twenty requirements occur in sequence
and the guideline's local links resolve.

- **13 to 19.** Complete the worksheet table with the selected
  restart policy and volume identity, threshold equality and check
  interval for 17, and sampling interval and failure count for 18.
  Check that automatic start in 16 respects a low-space stop in 17.
  Distinguish the read-only command's success from full verification.
  At step 6 the comparison for 12 is still pending. The host command
  omits 10 and the restart observations in 11. The disruptive parts
  of 17 and 18 also need separate evidence or an unverified result.
- **15.** Three quarters is a [page target][budget]. The [export
  cut][cut] allows the first indivisible unit to exceed it. The
  stream must fit the encoded response including overhead. Five
  seconds is the first idle interval. [Backoff][backoff] doubles
  it on successful resend scheduling and activity resets it. At
  1.9 MB/s a full 12 MB takes 6.32 seconds. A successful join at
  16 MB alone cannot establish zero retries. Check the receiver's
  idle warnings as well as the sender's queue and message errors.
- **20.** I repeated the linear example with reference heights 100
  and 120, lags 0 through 10 at each sample and a fork after 80.
  The exact lower finalized sample accepted all 121 matching pairs
  and rejected all 121 diverging pairs. Missing evidence stays
  unverified. This leaves the multi-parent case to Iterfly.

## Limits of the offline checks

I verified the local source blobs against the pinned tree. A
temporary Rust harness used the pinned send methods with a recording
transport, the peer comparison, sender conditions and restart peer
selection. For no peer, A, another endpoint of A, and B, both sends
selected only the configured endpoint or reported no peer. Across
those configurations and senders A, A's other endpoint, B and local,
5 of 16 passed the chunk sender condition. With shard match and
validation varied as two booleans, 5 of 64 passed the approval
condition. The probe skipped self and absent peers. The extracted
budget and timeout calculations gave 4.5, 12 and 192 MB for decimal
6, 16 and 256 MB and idle intervals 5, 10, 20, 40, 80, 128, 128
seconds. Python 3.12.3 and 3.14.10 agreed on the document and
linear history checks. These checks exercise predicates and
calculations. Actual node startup, transport, failover and recovery
remain unverified here.

[request]: https://github.com/dort/if/blob/2137e8ff08d9415c2819211634ec0bc5350c06c4/docs/status/claude.md#2027-01-01-1040-utc
[guide]: https://github.com/dort/if/blob/2137e8ff08d9415c2819211634ec0bc5350c06c4/docs/shard_machine_guideline.md#what-can-fail-and-what-removes-each-single-point
[defaults]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/node/src/main/resources/defaults.conf#L76-L102
[config]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/node/src/rust/runtime/node_runtime.rs#L165-L185
[peers]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/node/src/rust/runtime/node_runtime.rs#L965-L1034
[trust]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/comm/src/rust/rp/chain_id.rs#L146-L190
[identity]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/comm/src/rust/peer_node.rs#L73-L77
[approved]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/comm/src/rust/transport/transport_layer.rs#L434-L455
[chunks]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/comm/src/rust/transport/transport_layer.rs#L211-L221
[send]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/comm/src/rust/transport/grpc_transport_client.rs#L281-L306
[export]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/engine/running.rs#L431-L574
[reply]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/engine/running.rs#L1125-L1135
[recovery]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/engine/running.rs#L270-L287
[check]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/engine/initializing.rs#L799-L854
[source]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/engine/initializing.rs#L650-L666
[resume]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/engine/casper_launch.rs#L710-L753
[floor]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/engine/initializing.rs#L910-L976
[budget]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/engine/lfs_tuple_space_requester.rs#L45-L54
[backoff]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/engine/lfs_tuple_space_requester.rs#L839-L866
[cut]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/rspace++/src/rspace/history/radix_tree.rs#L638-L692
