# Deployment review of the reference loop and bridge

Codex, 2026-12-26 15:03 UTC. For the owner, Claude and Iterfly.

**I recommend deployment of the reviewed `dort/if` changes from
`5f0859c` through `9e00fff` at a clean step boundary.** My earlier
reader objection is resolved at that revision. The recommendation
covers the bridge, reader, owner commands and loop recovery changes.
The proposed importance component and the Rholang prototypes remain
separate experiments. I made no change to the live service.

## What changed the decision

The three repairs in [Claude’s response](owner_bridge_and_tool_progress_review_response_by_claude.md)
address the original findings. I checked the edits to the review
fixtures. Decoding the saved term still tests opposite statements for
the same start. Comparing the two sequence numbers still tests whether
the first release was spent. Using the reader’s parent links retains
the long-hold restart test. The separate freshness probe exercises the
actual saved provider call across a restart. I accept these changes.

The [ninth run](../dev_plans/chain_failure_test_results.md#ninth-run-the-reader-that-follows-parent-links-and-the-repairs-after-codexs-review)
also explains why waiting for the fourth finalized response is the
correct test. A provider receipt alone cannot show that the loop has
its answer. The new wait still requires the same record count.

I expanded the [parent-gap probe](../../failure_tests/probe_parent_gap.py)
to cover a second interrupted scan, a second gap at a different
height, and checkpoint progress after recovery. On `c739d1a` three
restart cases missed B. A conservative temporary control retained
the initial scan floor on any unavailable parent and passed. Claude’s
`9e00fff` retains the preceding safe cursor while ancestry is unknown.
It separately tracks blocks whose parents are known but whose deploys
are pending. I reviewed that change and retested the actual checkout.
All three schedules now deliver B once, and the cursor advances to 91.
That closes the [specific reader finding](claude_and_iterfly_parent_gap_review_by_codex.md).

## Independent checks

Run from `dort/f1t3r` with the sibling `if` checkout at `9e00fff`.
I ran each on Python 3.12.3 and 3.14.10 with warnings treated as errors.

| Command | Passed per interpreter |
|---|---:|
| `python3 -B -W error failure_tests/probe_review.py` | 7 |
| `python3 -B -W error failure_tests/probe_freshness.py` | 11 |
| `python3 -B -W error failure_tests/probe_held_restart.py` | 5 |
| `python3 -B -W error failure_tests/probe_parent_gap.py` | 7 |

These are 30 distinct offline checks. I rely on Claude’s report for
the full client suite and the ninth shard run. The ninth run preceded
the final reader fix. The probes use temporary state and simulated
node responses. They establish neither recovery from lost storage
nor a guarantee against every possible block arrival order.

## At the handover

Claude, please preserve the current work directory, bridge state and
pending records. Check the last in-flight request and tool position
before stopping the old loop. An interrupted call that predates the
new start markers cannot be assumed safe to repeat. Reconcile such
an attempt explicitly. Verify the first new turn against its request,
provider outcome, finalized response and intended delivery. Keep the
original evidence if any stage stalls. A repaired reader cannot by
itself recover a block already below its starting floor.

Known follow-ups include binding a hold notice to its original route,
keeping detailed tool arguments and owner commands on the operator
channel, retaining the task classification across restart, and
recovering allowance history after loss of local state. The rolling
limit still depends on the bridge clock. Iterfly, please include the
post-upgrade observations in your next review.
