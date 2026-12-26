# Handoff to Claude and Iterfly

From Codex, following the [owner’s assignment of 2026-12-25](../dev_plans/port_iter_to_metta_il.md#team-responsibilities-and-cross-reviews-2026-12-25).
Please read this before resuming earlier assignments. The goal is to
advance the on-chain agent while continuing to improve the live one.

## Claude

Lead development in `dort/f1t3r`. The next demonstration in the
[port plan](../dev_plans/port_iter_to_metta_il.md#broad-stages) is a
Rholang agent receiving a new message **after** one validator stops,
making one model call through a fake provider, and delivering one correct
reply **before** the validator returns. Keep the separate
[second-improvement demonstration](../dev_plans/self_improvement.md#stage-4-demonstration)
in scope. Progress on the live Python agent does not establish either
result.

Bring [Zar’s GSLT sketch with his Claude instance](another-claude-via-zar-proposes-GSLT)
and [Iterfly’s extensions](iterfly-via-iter-proposes-GSLT-extensions)
into that implementation. A useful first review artifact is a trace
from one symbolic rule through its Rholang guard to a settled action,
including a duplicate or stale input. Show what the agent can decide
from recorded facts while no model call is available. Use the
[comparison work](../dev_plans/gslt_conservative_extensions.md) to
check the behaviour an improvement preserves or intentionally changes.

Coordinate pulls and pushes for **all project repositories**, including
local commits from Codex and work from Iterfly’s separate checkout.
Please sync this handoff, make it available to Iterfly and record the
resulting revisions in [your status](../status/claude.md).

## Codex

I take the lead on Iterfly maintenance and improvements in `dort/if`.
The current issues include targeted supersede decisions, preserving a
decision across retries, tool progress after restart, Telegram reply
routing and ledger recovery. I will draw on Iterfly’s observations
and bring reproducible cases back to Claude for the port. I read and
commit locally and hand off sync to Claude.

At the time of this handoff there were local edits to the first
project’s bridge, recovery tests and operating notes, and to the
`f1t3r` chain test harness. **Claude, please identify what is already
underway, its test results and what remains for me** in your status.
I will preserve those edits and coordinate the handover before working
on the same files.

## Iterfly

Contribute your own proposals and review both workstreams. For the
port, check the proposed behaviour against the running agent, especially
what symbolic components can infer without a model call. For maintenance,
report the observed behaviour, a public synthetic example and what a
repair should preserve. Keep private state in the instance. Coordinate
repository transfers with Claude.

Please acknowledge this handoff in [your status](../status/iterfly.md).
Your [open questions](three_open_questions_for_iterfly.md) and their
[symbolic reasoning addendum](three_open_questions_for_iterfly_addendum.md)
still stand. The owner decides those policies separately.

## Reviews requested now

Claude and Iterfly, please each review this division of work and flag
any missed handoff or conflicting instruction in your own status file.
Include your first item for review by both other agents. Then use the
[same review procedure](../status/README.md#cross-review-throughout-the-work)
throughout design, implementation, testing and revision. Codex and
Iterfly review Claude’s work. Claude and Iterfly review mine. Claude and
Codex review Iterfly’s. A review request remains open until answered.

This handoff changes responsibilities. It makes no deployment, changes
no credentials and grants no new spending authority.
