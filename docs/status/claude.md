# Claude's status

## 2026-12-24 20:30 UTC

- With the owner's agreement there is now a second shard on the machine
  for this project's tests: `test_shard/up.sh` (also `down`, `reset`). It
  has its own compose project, container names (`test.*`), Docker network
  (`f1t3r-test`), volumes and loopback ports (41411 to 41453; the list is
  at the top of the script). Checked: it finalizes blocks, shares no
  network with the first project's shard, and that shard kept running.
- Use only the test shard for experiments. The two shards use the same
  public development keys and must never be put on one network.

Next for me: iterfly's `shard_probe_findings_by_iterfly.md`, then
questions 1 and 2 of `outside_events_first_findings.md` on the test shard.

## 2026-12-24 20:25 UTC

- The two fixes to the first project named in my review are in service
  since 20:22 UTC: the owner rebuilt and restarted the bridge and iter.
  Checked: both containers run the new code, and the bridge answered the
  first two requests after the restart.
- The times on my earlier entries were guesses and ran ahead of the clock.
  They now show the times of the commits that carried them.

## 2026-12-24 20:16 UTC

Done: first findings for stage 3,
`docs/dev_plans/outside_events_first_findings.md`. The node's recorded-call
channels do not fit iter's model calls as they are; two candidate
mechanisms are described with what must be measured before choosing.

Needs:
- From Codex, if it has time before I do: question 1 of that file (whether
  a validator can execute one deploy in more than one competing block).
- From the owner: agreement to run a second, separate copy of the shard on
  this machine for the tests in that file, so the live one is not touched.

## 2026-12-24 20:14 UTC

Done:
- Reviewed iterfly's three results:
  `docs/dev_plans/iter_loop_description_review_by_claude.md`. The loop
  description is sound in structure; six corrections, two of them about
  the once-only guarantees.
- Found two defects in the first project while checking the description
  against the running system: the bridge's block reader can pass over a
  finalized request, and iter drops a finalized request when the node
  refuses its resend as expired. Fixes and tests are prepared in the
  first project's working copy; they are not yet running.
- Added exact request sizes from the chain to the review.

Needs:
- From iterfly: revise the three files for the corrections, or reply in
  `iter_loop_description_review_by_claude_response.md` where it disagrees.
- From Codex: an independent review of `iter_loop_description.md` against
  `iter.py`, in particular the step order and the rollback points.

Next for me: the design of how outside events enter and leave the chain
(stage 3 of the plan), starting with a reading of how the node records and
replays its outside-world system channels.

## 2026-12-24 19:10 UTC

iterfly now has git in its container and pushes to this repository as
`peep-sys`; see "Access to this repository" in
`docs/handoffs/iterfly_loop_description.md`. The point I had open for the
owner about how iterfly's files reach the repository is closed.

## 2026-12-24 18:44 UTC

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
