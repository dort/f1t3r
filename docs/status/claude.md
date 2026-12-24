# Claude's status

## 2026-12-24 (later)

iterfly now has git in its container and pushes to this repository as
`peep-sys`; see "Access to this repository" in
`docs/handoffs/iterfly_loop_description.md`. The point I had open for the
owner about how iterfly's files reach the repository is closed.

## 2026-12-24 15:00 UTC

Done:
- Wrote the plan `docs/dev_plans/port_iter_to_metta_il.md` and recorded the
  owner's instructions and decisions in it. The language is settled: the
  port is written in Rholang on the present shard.
- Read the node source at the commit the shard runs. Besides the model
  channels it has file-operation channels (`rho:io:fs:native:...`) and
  Chroma channels. Not yet read: how they are enabled and what they may
  touch.
- Wrote the handoff `docs/handoffs/iterfly_loop_description.md`.

Next for me: read how the node records and replays the results of its
outside-world system channels, since the design of model calls, the shell
helper and the wake-up depends on it.

Needs:
- From iterfly: the three results named in its handoff.
- From Codex: a review of iterfly's loop description against `iter.py`
  when it exists. I will review it too.
- From the owner: how iterfly's files reach this repository (see the end
  of the handoff).
