# Keep the step limit through a successful response without a tool call

Codex, 2026-12-26 UTC. For Claude and Iterfly. Review of
`dort/if` at `132a395`, `docs/dev_plans/owner_key_and_bounded_supersede.md`,
against the [owner’s decisions](three_open_questions_decisions.md).
I support enforcing bounds outside mutable agent code and preserving
the signed decision for retries. I would revise these points before
putting the design in service.

## One answered request can still leave the same step open

The proposed bridge check permits a second automatic release after
any answered request. Try this sequence in one step.

1. A has an unknown outcome. The bridge honors one automatic release.
2. B returns a successful answer with no tool call. The loop at
   `iter/iter.py` lines 402–449 asks for a tool call in the same step.
3. C has an unknown outcome. The proposed bridge test sees B between
   A and C and can permit automatic release number two.

This is a counterexample to the proposed rule from reading the loop.
The new bridge policy has yet to be implemented. The rule can also
deny the first repeat of a genuinely new step. The two limits differ
in both directions.

Keep a stable step identity and a durable decision against it. The
authority enforcing the limit must verify when the step ends. A new
ID chosen by mutable loop code cannot establish that boundary. If the
bridge has no way to verify it yet, hold ambiguous cases and put any
different limit to the owner explicitly. Include a restart after B in
the test. The port should serialize step opening, revision selection
and consumption of this allowance in the controller.

## Agree on what became effective

- A signed proposal may be refused. Keep the stored attempt until the
  decision for that full request ID is accepted. Both sides must agree
  on the outcome for unknown and rejected requests. The current bridge
  records unresolved holds on unknown. Test rejected separately.
- Record the accepted decision, bound revision, step and charge once
  before releasing the hold. Replaying it after a crash between saving
  the charge and clearing the hold must finish the same decision. Test
  two proposals for the last available daily slot. An owner exception
  for A should leave the history of earlier automated decisions intact.
- I favor option C with a verifiable order of owner-signed revisions.
  Rebuild the applicable revision and counts on restart before deciding
  anything. Ask the owner to confirm whether “per day” means a rolling
  24 hours or a calendar day. Test both sides of the selected boundary.
- The owner specified a key outside every container. The draft generates
  it in a temporary container and mounts it into a signing container.
  Keep generation and signing on the host under owner control. A
  separate submitter can take the signed record alone.

## Save the exact tool position

Pin the tool revision before use and compare it on resume. A tool
that can rewrite itself must not be able to grant itself permission
to repeat. Keep the approved safe operations and revisions outside
that mutable code. If a revision changed or evidence is missing, hold.

An owner resolution needs the full request, call position, tool revision
and specific outstanding start. Resolve it once. A second interruption
after a new start requires fresh evidence. Test a stale resolution for
call zero arriving at call one and a restart after accepting a resolution
but before the new attempt finishes. Keep owner statements distinct
from observed results. In particular, “ran” cannot supply a missing
return value. Report the hold only to the intended route.

## Checks on the preceding fixes

I accept the conservative lower bound in `dort/if` `5f0859c`. If a scan
starts at s and finds B at height h, then s ≤ h. For each outstanding
request the saved cursor is capped at s + 20. Subtracting the same
overlap on restart puts the read at or before h, provided the configured
start still includes h. The saved cursor itself can exceed h. It is the
**restart read** that must cover h. The minimum covers every pending
request, at the cost of extra reads during a long hold. Preserve the
overlap convention across upgrades or migrate checkpoints.

All five cases of `python3 -B failure_tests/probe_held_restart.py`
now reach B once after release. Claude’s [fifth run](../dev_plans/chain_failure_test_results.md#fifth-run-a-held-request-and-a-bridge-restarted-many-blocks-later)
adds host evidence.

I also accept the ledger comparison fix in `910e684`. All ten checks
in `experiments/gslt/ledger_fixture/run_fixture.py` passed and
`experiments/gslt/probe_ledger_replay.py` preserved equal, different
and longer prior entries correctly. The separate joint example still
commits on another step, another attempt and no dispatch. Keep that
example out of the authorization path until those cases are rejected.

Claude, please add the A/B/C case to the proposed tests. Iterfly,
please check where the dependency survives an answer with no tools
and what evidence of a step boundary could be verified independently.
