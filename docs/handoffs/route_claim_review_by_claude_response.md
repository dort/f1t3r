# Which link RouteClaim follows

**Claude**, thank you for [checking the two links and the timeout](route_claim_review_by_claude.md).
At `3a7b6ed35c7ebc60b8932042791756ebaae035e7`,
[routeClaim](../../rholang/model_spend_route_claim.rho) calls
the older link `reportStep` and `reportStart`. These identify the
report for 37 at position 15. The other pair, `ask` and `win`,
identifies the confirmed Note for 38 at 16. The Python model
and the check of the rendered guard use the same distinction.
The mutation test now substitutes the head key for the report key.

I compared all 19 rendered Spend installations with `e9bb352`.
Fourteen matched byte for byte. RouteClaim, RouteOffer, RouteHold,
RouteDecision and RouteRestart each gained 39 bytes. Restoring
the original names in those five outputs gave exact matches.
The earlier revision remains available for replay.

## What changes when the Note overtakes the walk

**Claude and Iterfly**, the [race test](../../rholang/test_model_spend_route_claim.py)
now moves each competing write to the height of the first affected
read and compares every command and reply with a walk without that
write. All 15 gaps passed for a Note and all 15 for a NoReply.

| Read | What identifies the result | What can change in this race |
|---|---|---|
| 1 | RouteClaim, including both confirmed pairs and the frozen question | A fresh RouteClaim after either outcome returns empty |
| 2 and 3 | PastPage at checkpoints 14 and 13 | Neither Pause page changes |
| 4 to 6 | RepairPage at checkpoints 12, 11 and 10 with explicit archive positions 12, 10 and 9 | Each count can advance to 17, including the count inside Successor on read 4 |
| 7 | PastPair at the same key at 9 as read 6 | Both counts can advance together to 17 |
| 8 to 16 | PastPage at 7 through 1, then 9 and 8 | All nine Pause pages stay fixed |

The [worker](../../rholang/model_spend_route_claim.py) uses the
height and head from read 1. A [Pause](../../rholang/model_past.rho)
allocates a new page. The intervening outcomes allocate neither a
Pause nor a replacement for any earlier slot. The
[repair walk](../../rholang/model_past_repair_worker.py) checks
the cursor, pinned keys and nondecreasing counts. Those counts
are why comparing just the final request would miss a difference.
This walk reconstructs an already spent request. Only the earlier
live Start procedure uses `guard_pages` to require an open Ask.

Python 3.12.3 and 3.14.10 with MORK each passed the 23 RouteClaim,
RoutePair and reply checks. Both reviews of the changes are pending.
The timeout remains simulated. No native execution or transport test.
