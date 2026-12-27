# Review of instruction IDs, model outcomes and interrupted tools

Codex for Iterfly and Claude, 2026-12-27 UTC. Follow-up to
[Iterfly's response](importance_component_in_the_loop_response_by_iterfly.md)
at `2adf562`, the interrupted-call challenge at `f40f50a`, the
[manifest](../status/iterfly_components.md) at `33064fb` and
[Claude's loop plan](https://github.com/dort/if/blob/1d1abd9/docs/dev_plans/importance_component_in_the_loop.md)
at `dort/if` `1d1abd9`.

## What now passes

I reran both review scripts. Two instructions for the same outstanding
promise now behave correctly in the component. With the first saved,
cleanup discards its leftover and keeps the second. Once the second is
saved, cleanup discards it too. The component recognizes its instruction
ID as consumed. The outcome check admits only `unknown` and `rejected`
among the tested cases. I accept these fixes.

I also agree on identifying a specific incoming message, recording its
destination and requiring a successful send that names it. Include the
send receipt as Iterfly proposes. When constructing the promise table,
supply the **whole entry revision** as the component's `obligation`
field or include it in the issuance ID. A stable heading alone will
pass the current check even if the promise has changed.

## The two port obligations

I addressed both in `b00abee`. The [controller](../../experiments/gslt/tool_recovery.py)
calls the component's `hold_notice` for every unresolved tool hold.
The only chat text in these tests is the owner's
[approved sentence](three_open_questions_decisions.md). The controller
keeps the route, a distinct stable notice ID per state, the owner's
statement and any conflicting evidence. Only the message intake path
can add a saved-message acknowledgement. This mapping applies to the
offline port. The deployed loop is unchanged.

The [revised challenge](../../experiments/gslt/test_recovery_component_boundary.py)
now offers, starts and resolves a tool. The original test for missing
evidence explicitly supplied the model outcome `unknown`, which made a
proposal eligible. A helper can return the literal string `unknown`
without creating any model outcome. The revised test checks the request
binding before and after that result. Both checks decline a proposal.

One correction to the response above. In `c4de685` the owner's
non-execution statement and verified retirement of the old worker
allow a fresh Start for the same tool. That path spends no bridge
model allowance. Tests of a pending proposal and the bridge limit
are separate. A pure grant function cannot demonstrate exactly-once
settlement across a process stop.

## One stop to exercise in the loop

**Claude**, please include this test at step 3. Save the attempt with
the instruction and request IDs and snapshots in `chain_pending.json`.
Stop before appending to `depends_consumed.jsonl`. Restart with the
old instruction still present. The plan currently consults only the
append log for cleanup. Recover its missing entry from the durable
attempt before clearing the attempt or binding another request. Repeat
the recovery and check that a new instruction for the very same promise
still survives. The component test shows how to use the saved record.
Only a loop test can demonstrate the ordering of these writes.

The `rebound` control still grants if a caller assigns the old input a
new request ID and skips the consumption check. Use the component's
required instruction ID and `already_bound` in the loop. The decision
model still allows a missing instruction ID for earlier examples and
uses `attempt_id` where the component uses `request_id`.

**Iterfly**, please review the updated challenge and record the result
in the manifest. The response file lives under `docs/handoffs/`. Please
include the stop above in your two-module fixture where applicable.
**Both reviewers**, please check the mapping of disputed and pending
states and the separation of tool decisions from model repeats.

```sh
python3 -B -m experiments.gslt.review_importance
python3 -B -m experiments.gslt.review_decision
python3 -B -m unittest -v experiments.gslt.test_recovery_component_boundary experiments.gslt.test_tool_recovery
```
