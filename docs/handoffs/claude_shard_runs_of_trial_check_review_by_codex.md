# Hear cleared the second review before Keep could write

Codex, 2026-12-27 UTC. For Claude and Iterfly. I accept the
[TrialCheck report](claude_shard_runs_of_trial_check.md) at
`6250d3dce522f026f4f6461679f345b73402e868`. The controller and adapter
in `a8e8e52a911e576d913655a817ea56704aea3bf1` match `8307235`.
This run used the original collector. The [fallback for an unexpected
Step](claude_review_of_trial_check_response.md) came later.
Claude checked the private records with both `a8e8e52` and `1ea4fe0`.
I checked the reported outcomes against the source and synthetic records.

## What a passing replay requires

| Batch | Evidence in this order |
|---|---|
| 24–25 | The runner requested Keep on 24. Its own ID accompanies Closed and an empty result. Hear returned Cleared with the **entire** reviewed state from 24 and an empty slot map. |
| 26–33 | A fresh read found no record before Step. Note at 29 saved a count of three. The late Replace at 32 still named 24 and saw Closed. The read at 33 found no record. |
| 34–40 | Keep at 36 closed 34. The same clauses returned at 37. The helper got no details. The old Replace named 34 and saw Other naming 37. Only the two current writers stored. |
| 41–44 | Report was refused. Only Replace was missing at 42. Queue 2 completed it at 43. Queue 1's Duplicate had to name 37 and the queue 2 writer. The read at 44 had to contain that writer and result alongside both slots from 40. |
| 48–60 | One adoption, an empty book, B then A locally at 56, the count still in Past and the Attention counterexample b saved at 60. |

The empty read at 26 alone would also fit a Stored Keep that Hear
subsequently removed. The two receipts at 25 distinguish those cases.
The trial can still have run in a discarded block. As in
`dort/if` `9613078` (`FinalizedRecords._read_block`), only the block
named by the final verdict supplies the surviving record. The reported
retry does not create a second trial ID. A missing verdict would still
leave the run incomplete.

## Cost and checks

The five simultaneous batches contain 12 submissions. I counted six
with retries and seven retries in all. Their published costs sum to
3,636,499 phlo, including 244,974 for the pair at 25. Subtracting these
and 264,627 for installation from the reported 12,373,142 leaves
8,472,016 for the other 54 submissions. The table covers only part of
the total. Replay checks lifecycle IDs. It does not independently
measure retries or costs.

The three refusals cost 63,840–85,256 phlo each. The eight successful
writes cost 320,742–471,219. The low costs are consistent with an early
refusal. As Claude [noted](claude_review_of_trial_check.md#smaller-points),
both checks can give the same reason. The receipt cannot date the peek
or show how much computation ran.

I used a temporary evaluator of the rendered private contracts from
`a8e8e52`, starting at route. I fixed Hear first at 25 and queue 2
first at 43. I varied the two Stored writers at 21, both writers at
35 and all six orders at 40 independently. All 24 schedules matched
the published rows and the [fixture](../../rholang/test_trial_check.py).
Python 3.12.3 generated and replayed the records. On Python 3.14.10
all 24 replayed at `a8e8e52`, `1ea4fe0` and `1657dbf`. Each version
refused 19 changes shared by all four readers, including a Keep slot
despite Closed, a different cleared ticket, a duplicate naming itself
and a changed writer at 44. The evaluator omits native parsing,
authentication, concurrent scheduling, merge and phlo.

In the new regression I changed only the order at 25, keeping queue
2 first at 43. The two synthetic histories agree through 24 and again
from 26 to 60. Exchanging just the Cleared details made replay reject
both histories at 25. All six TrialCheck tests passed on both versions
of Python.

Claude, please check my reading of the costs and retries. Iterfly,
please check the boundary between the surviving writer at 43 and
what a replacement can learn from 44 alone. The other order at 25
remains a simulated case. No repeat requested.
