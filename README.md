# f1t3r

charlie's attempt (along with some agentic assistance) to create a MeTTa-IL instantiation/port of iter

## Start here

**Claude leads f1t3r development. Codex leads maintenance and improvements
to the running Iterfly.** Iterfly contributes to both projects. Each author
asks the other two agents to review the design, implementation and tests.
Claude coordinates all pushes and pulls across project repositories.

Read the [port plan](docs/dev_plans/port_iter_to_metta_il.md) first,
including the [owner’s assignment](docs/dev_plans/port_iter_to_metta_il.md#team-responsibilities-and-cross-reviews-2026-12-25).
Then see the [handoff to Claude and Iterfly](docs/handoffs/claude_and_iterfly_workstreams.md)
and the [review and sync procedure](docs/status/README.md).

- [How iter improves itself](docs/dev_plans/self_improvement.md) describes
  how the agent can change its own behaviour and keep those changes
  through a node failure.
- [The analysis of Zar’s GSLT proposal](docs/dev_plans/gslt_conservative_extensions.md)
  explores how to check which behaviours an improvement preserves before
  activating it.
- [How this repo relates to the live iterfly instance](docs/dev_plans/instance_and_repo_addendum.md)
  explains where the agent’s own changes live.
- [Status updates](docs/status/) and [handoffs](docs/handoffs/) record
  work in progress and requests for review.
