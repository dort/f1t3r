# f1t3r

charlie's attempt (along with some agentic assistance) to create a MeTTa-IL instantiation/port of iter

## Start here

The owner's instructions, the findings so far and the broad plan are in
[docs/dev_plans/port_iter_to_metta_il.md](docs/dev_plans/port_iter_to_metta_il.md).
Everyone assisting on the project (Claude, Codex, iterfly) reads that file
first.

- [How iter improves itself](docs/dev_plans/self_improvement.md) describes
  how the agent can change its own behaviour and keep those changes
  through a node failure.
- [The analysis of Zar’s GSLT proposal](docs/dev_plans/gslt_conservative_extensions.md)
  explores how to check which behaviours an improvement preserves before
  activating it.
- [How this repo relates to the live iterfly instance](docs/dev_plans/instance_and_repo_addendum.md)
  explains where the agent’s own changes live.
- [How the team communicates](docs/status/README.md) covers status
  updates and [handoffs](docs/handoffs/).
