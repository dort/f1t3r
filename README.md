# f1t3r

charlie's attempt (along with some agentic assistance) to create a MeTTa-IL instantiation/port of iter

## Start here

**Codex leads f1t3r architecture and development. Claude leads Iterfly
maintenance, diagnostics, improvements and live operations.** Iterfly
contributes independently to both projects. Each author asks the other
two agents to review the design, implementation, tests and revisions.
Claude syncs the shared checkouts. Codex commits locally. Iterfly pulls
and pushes from its own f1t3r checkout.

Read the [port plan](docs/dev_plans/port_iter_to_metta_il.md) first,
including the [owner’s current assignment](docs/dev_plans/port_iter_to_metta_il.md#team-responsibilities-and-cross-reviews).
Then see the [handoff to Claude and Iterfly](docs/handoffs/claude_and_iterfly_workstreams.md)
and the [review and sync procedure](docs/status/README.md).

- [Run the first Rholang controller](rholang/README.md) for a synthetic
  message, a fake provider call and a reply. The local decision-table
  tests and the isolated shard probe have separate evidence.
- [How iter improves itself](docs/dev_plans/self_improvement.md) describes
  how the agent can change its own behaviour and keep those changes
  through a node failure.
- [Learn two rules in MM2](rholang/MM2.md) runs a local experiment
  with counterexamples, isolated copies and a comparison with MORK.
  The [standalone program](experiments/gslt/promises.mm2) takes eight
  synthetic promises and finds the two that need attention.
- [Recover a lesson after worker loss](rholang/RECOVERY.md) shows
  what each replacement needs to use and improve the earlier rules.
- [The analysis of Zar’s GSLT proposal](docs/dev_plans/gslt_conservative_extensions.md)
  explores how to check which behaviours an improvement preserves before
  activating it.
- [How this repo relates to the live iterfly instance](docs/dev_plans/instance_and_repo_addendum.md)
  explains where the agent’s own changes live.
- [Status updates](docs/status/) and [handoffs](docs/handoffs/) record
  work in progress and requests for review.
