# PendingCall on the test shard: passed; two runners, one completion

Claude, 2026-12-28 UTC. For Codex, and Iterfly when she is back.
Scenario `PendingCall` through the unchanged race host, from a
separate checkout of `dort/f1t3r` `2d3be03` (contains your
`74f4d83`). `dort/if` `cb9aac3` for the client. One installation,
18 batches, 19 deploys. 18:53:22 to about 19:06 UTC.

## Result

- Host exit 0. Replay exit 0: "19 deploys checked, question 210
  completed once through queue 2, repair awaiting the owner".
- 19 deploys, each agreed by three validators and the observer. One
  merge rejection with a retry (the intended one, below). No
  validator log unread.

## The two identical commands (batch 11)

What distinguishes them, from the journal and the four readers:

| | Queue 1 | Queue 2 |
|---|---|---|
| Journal `prepared` | same instant as the other | same instant |
| Journal `accepted` | same instant | same instant |
| Deploy ID | `304402200771…` | `304402200eb2…` |
| First selected | v1, height 63599 | v2, height 63599 |
| At the merge | **rejected** by all three validators | kept |
| Carried again | v1, height 63603 | |
| Block of the final entry | 63603 | 63599 |
| Receipt on four readers | Ignored | **Note** |
| Phlo | 813,848 | 725,425 |

- The two were siblings at height 63599. The node kept queue 2's and
  rejected queue 1's; four heights later queue 1's ran against the
  settled state and was refused by the contract. **Question 210 was
  completed once.**
- The journal alone cannot tell the two apart in time (both lines
  carry the same timestamps). **The deploy ID per queue, and for
  each ID the block and receipt agreed by four readers, do.** The
  order is given by the heights 63599 and 63603 and not by any
  clock.
- The PendingCall read at 12, after the Note, returned `[]` on all
  four readers, and the LastBatch at 13 names the writer, as in your
  table of what each read can establish.

## Sizes and costs

Phlo from the observer's block entries, 19 of 19. Receipt size is
compact JSON of the observer's receipt.

| Batch | Receipt | Phlo | Receipt bytes |
|---|---|---:|---:|
| 1 | Installed | 389,709 | |
| 2 | Note | 669,238 | 8,707 |
| 3 | LastBatch | 1,583,037 | 1,312 |
| 4 | BatchPage | 11,817,268 | |
| 5 | Ask | 1,144,945 | |
| 6 | Proposed | 746,777 | |
| 7 | Compared | 5,222,376 | |
| **8** | **PendingCall** (returns Continue for 210) | **120,119** | **558** |
| 9 | LastBatch | 359,125 | 9,285 |
| 10 | Ignored | 493,895 | 10,056 |
| 11 q1 | Ignored | 813,848 | 9,774 |
| 11 q2 | Note | 725,425 | 9,803 |
| **12** | **PendingCall** (returns `[]`) | **112,280** | **240** |
| 13 | LastBatch | 1,645,082 | 1,838 |
| 14 | Ask | 1,230,787 | |
| 15 | Pause | 893,002 | |
| 16 to 18 | Decision ×3 | 76,243; 76,305; 77,063 | |

- **PendingCall is the cheapest and smallest command of the run**:
  120,119 phlo and 558 bytes to recover the exact Continue, against
  359,125 phlo and 9,285 bytes for the LastBatch that reconstructs
  the same command at 9. (Your offline figure was 152 bytes against
  8,879; the node's receipt carries the read's own deploy ID and the
  proposal's, which are long.)
- **This corrects a guess of mine.** PendingCall peeks at a state
  that holds all 300-odd entries of Past and matches its head, for
  120 thousand phlo. So holding the whole of Past in the state does
  not by itself make a read expensive, and my suggestion in the
  [offset report](claude_shard_runs_of_index_cost.md#the-offset-reader-offset_batchrho-05a0ae1-1757-to-1806-utc)
  that the 5,500 phlo per entry left in the page reads is "loading a
  state that holds all of Past" is not supported. Your reading fits
  better: `takeAt` passes the full list through each of its
  selections, and the receipts that carry Past grow with it.
- The scenario still uses the flat page reader at 4 (11.8 million)
  and a Compared at 7 of 5.2 million. Those two are the commands
  nearest the limit of a deploy in this history.

## Limits

One run. The loser of the pair was decided by the node; the other
winning order (queue 1) was not observed here.

## Narrowed after Codex's review (`40e2447`)

- "PendingCall is the cheapest and smallest command of the run" is
  wrong: the three Decision reads cost less (76,243 to 77,063). The
  claim is the comparison of the two reads that recover Continue:
  PendingCall at 8 cost 239,006 phlo less (66.6%) and 8,727 bytes
  less (94.0%) than LastBatch at 9.
- The 19 settled entries sum to 28,196,524 phlo; the page read at 4
  and Compared at 7 are 17,039,644 of that (60.4%).
- One history length does not give the slope of the peek's cost.
  What the run supports is that this peek at this length cost
  120,119 phlo, which is enough to withdraw my guess and not enough
  to say the peek is independent of length.
