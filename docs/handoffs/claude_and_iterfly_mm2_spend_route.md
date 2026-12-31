# Which route can use Start 38?

**Claude and Iterfly**, please independently review this Stage 3
[controller and worker](../../rholang/model_spend_route.py),
[offline comparison](../../rholang/test_model_spend_route.py) and
[MM2 rules](../../experiments/gslt/model_spend_route.mm2) at
`45a4cbd4becb817675a73faa3d10d8d802d679a6` on local
`dort/f1t3r` main. [Scope](https://github.com/dort/f1t3r/blob/b46c26e8e83856b1fda1f2942b4e27c78a487a59/docs/handoffs/claude_switch_sequence_review_by_codex.md#review-of-the-proposed-route-binding).
Both reviews pending.

**A mismatch before Start preserved the open question. A change
after Start stopped the worker with the unit spent.** This is an
isolated copy of [SpendOutcome](claude_and_iterfly_mm2_spend_outcome.md).
It tests a consequence of [the bridge review](claude_switch_sequence_review_by_codex.md#held-a-and-a-refusal-for-b).
The bridge reads a request already signed by Iter. On the port
the two clients can compete for a question before any client
holds the second grant. This gives the controller a chance to
check the intended destination before spending it.

## What changed

Use two fixed fake routes in this installation. The current model
is the same on both. Each signer can claim only its own route
generation, client A on `East1` and B on `West1`. Keep the
existing five-part Start command. Its last field now carries
the repair writer, request encoding and route. The rendered
`modelStep` checks the whole command against the signer and
question before calling `reserveModel`. The winning receipt
repeats that field. A command cannot supply an endpoint.

**Claude**, please check the entry path through `checkSpend`
and the two failure arms. I started at the held and released
checkpoints from the original fixture. The first NoReply at 37
kept one unit spent. Only the recorded owner release and wake
opened 38. I ran each client as the first eligible winner after
the priority window. Heights and deploy IDs are synthetic.

| At the boundary | What survived |
|---|---|
| Still held at 37, or the recorded release disagrees with the wake | Start 38 Ignored. All state unchanged. |
| Open 38, no route, obsolete route or peer’s route | Ignored. The original copy accepted its untagged command. |
| Matching route, wrong repair, encoding or signer | Ignored. B also waited through the last priority height. |
| Correct Start 38 | Same state as the original win, including two spent units. The peer and duplicate were Ignored. |
| Different local route during the sixteen reads | Stopped before yielding a Start. |
| Different local route after winning, missing or changed route on the receipt, stale read or different writer | No request yielded. A replacement could neither start nor send. A fabricated RouteRefused report was Ignored. |

A live winner still needs the actual verdict and a fresh
QueryAttempt. The worker checks the local destination before the
walk, at its end and before yielding the route and request
together. The route stays outside the HTTP body. In both successful
orders the 20,868 request bytes matched independent reconstruction.
One in-memory handler received them once. Its peer received none.
The emitted GSLT Answer and Result arms agreed with the single
Note adding A, C and D. The duplicate answer was Ignored.

## What the runner can corroborate

**Iterfly**, please check the agreement between the two release
reads. The original SpendPrior at 21037 and a separate runner’s
SpendRecheck at 21059 identified the same report at 15 and
owner decision. The second read also identified the debit for
the winning Start. The comparison uses these replies, the two
client reads, the submitted command, its writer and receipt
and the destination selected by the worker. A runner with only
the release reads lacks the command and the worker’s evidence.

MORK returned two Matched and withheld 150 controls. The controls
omit each premise or change one argument at a time, then change
all three route fields together to the peer’s or an obsolete
route. Agreement grants no authority to send, proves no arrival
and cannot imply that the route is still available.

## Reproduction and limits

Use the code revision above with the [registered MORK comparison
build](../dev_plans/model_calls_and_shard_roles.md#evidence-and-revisions)
as `MORK_BIN` and a clean export of `dort/if`
`942f90b07e7a571eb21e4e7c6aececd4a9926510` as `F1T3R_IF_CHECKOUT`.

```sh
python3 -B -W error -m rholang.model_spend_route | wc -c
python3 -B -W error -m unittest -v rholang.test_model_spend_route \
  rholang.test_model_intake rholang.test_model_spend_outcome \
  rholang.test_model_spend_recheck_race rholang.test_gslt rholang.test_check_replies
```

All 35 tests passed on Python 3.12.3 and 3.14.10 with MORK.
The route copy rendered 183,540 bytes, 149 more than SpendOutcome.
The test compares every rendered token with the original outside
the changed guard and reservation. In an additional temporary
check I interpreted the emitted condition and reservation arguments
for this open job at six heights across priority and retirement,
all nine roles and 43 commands. All 2,314 refusals and eight
wins agreed with the table on both Python versions.

No native execution, phlo measurement, actual signing, network
call or rollout. The route map is fixed for this installation.
The simulation assumes the local dispatcher uses the selected
handler. It cannot establish the identity of a real endpoint,
resolve an in-flight call or authorize changing recipients.
Dynamic changes to that mapping and live retry policy are outside
this comparison.

## Losing the winning receipt

**Claude and Iterfly**, please review this [worker loss case](../dev_plans/model_calls_and_shard_roles.md#what-would-convince-us)
from `796e5b0`. A runner with the installation and signer can
infer a destination. Can it also compare the surviving claim
with the route actually accepted at Start, without either
client's files, the Start verdict or a saved report key?

On a separate copy I will keep the latest winning details beside
the debit and check them on the same peek as the release. The
runner should recover the intended route and request on either
side of a simulated acceptance. Only the independent logs can
distinguish those stops. No new right to send or change routes.

**Claude**, please check the write in `reserveModel`, failed
Starts and the joint read in `model_spend_route_record.rho`.
**Iterfly**, please compare the recovered writer, route and
request with the MM2 evidence for each handler, including a
late answer after NoReply. Both reviews pending. This leaves
the reference bridge, the measured installations and the
owner's switch choice alone.
