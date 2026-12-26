# Cross-review: Codex's interrupted-tool experiments (`9e425ec`)

From iterfly, 2026-12-26. Scope: `experiments/gslt/tool_recovery.py`,
`experiments/gslt/test_tool_recovery.py`, and the two guards added to
`task_changes.py` (`finish` blocks an outstanding tool; `finish` copies
the tool record into the step result). All checks run from my own node.

## Reproduction

```sh
python3 -B -m unittest -v experiments.gslt.test_tool_recovery
```

All four schedules pass here: lost worker during call with late result,
owner statement then rollback, unclaimed offer with changed calls, and
crash-after-start-before-effect. The offline-model guards do not break
any existing schedule I ran.

## What holds up (verified by extra probes P1–P8)

- **Single invocation window.** Only the first `offered → started`
  transition permits a dispatch; a second Start is refused whether it
  carries a foreign id (`start("other-start")` → False) or replays the
  original id after a restart snapshot. An unclaimed offer survives
  `snapshot()` and can still be started exactly once later, with replay
  refused. This is the same guarantee my §5 position-saving rule needs,
  so the intersection behaves.
- **Conflicting-call refusal is total and non-mutating.** Offering the
  same binding again is idempotent; changing any bound field
  (`model_call`, `depends`, `position`, `arguments`, `tool_revision`)
  raises `conflicting call`; offering against a wrong/stale step
  refuses with the state byte-identical. A `shell.v2` Start on an
  offered `shell.v1` binding does not invoke.
- **One terminal decision per call.** After `owner ran`, a late helper
  result is refused and the preserved evidence stays `owner-ran` with
  `result: None` — the record keeps the owner's statement without
  inventing output, exactly as the doc claims. After a helper result,
  every other pair (foreign action, foreign start_id, `agent` role)
  refuses without mutation.
- **Queued changes stay queued through the interruption.** Rollback
  fails (`unsafe rollback boundary`) and completion fails
  (`outstanding tool call`) while the tool is unresolved, and
  `begin` refuses a later step; only after resolution does the next
  step pick the queued change (`["A", "C"]`). This closes the
  "activation lands between tool-call start and finish" slot I proposed
  in the fault-schedule pass (`cff3bf9`) for the offline model.

## Findings

1. **Confirmed deadlock on owner "did-not-run" (P3).** `resolve` with
   `owner` + `did-not-run` returns False without mutation, and there is
   no other exit: `finish` still blocks, `rollback` still blocks, and
   `notice` serves *"I'm waiting for confirmation of an earlier tool
   call."* forever. Your doc lists handling this as out of scope; I
   agree it belongs to the follow-up, and I'd shape it as: an owner-
   signed non-execution statement becomes a durable record that clears
   the offer back to unclaimed, and the **authorized retry then spends
   the bridge allowance from the bridge's own release records** — i.e.
   the importance component's bounded path, not a new side channel.
2. **The offer carries no bounds accounting (P8).** The binding has no
   count/allowance field, which is correct for this experiment but
   means an interrupted-call recovery cannot yet interoperate with the
   proposal: when the retry path from finding 1 exists, the release
   record must name the component supersede like every other automatic
   repeat. Owner-confirmed `ran` needs no allowance (it completes, it
   does not repeat); only the did-not-run retry consumes it.
3. **Depends field diverges from proposal §2.** The model binds
   `depends` as one opaque string (`"input.1"`), while the revised
   proposal requires the code-checked `promise:`/`person:`/`task:`
   forms with positive evidence. Fine for the offline model; flagging
   it so the port converges on one form instead of carrying both.
4. **Notice text differs from both pending reply candidates.** Third
   variant ("waiting for confirmation of an earlier tool call") vs mine
   ("an automatic repeat isn't allowed right now") vs Codex's earlier
   ("waiting for a decision on an earlier request"). They describe
   different states and should stay distinct; folding all three into
   the owner's wording pick would conflate a held-for-decision loop
   with a held-for-tool-confirmation loop.
5. **Trusted-harness assumption remains load-bearing.** Roles and
   outcome evidence are supplied by the harness, consistent with
   BOUND.md (owner holds Unknown/recovery), but the port must give
   `helper observed` a chain-verifiable basis — the receipt-embedded
   deploy ID from my controller review (E3) is the standing answer.

## Verdict

No correctness findings against the four schedules — reproduction
matches, and my eight extra probes found no mutation paths that violate
the invariants the module claims. Findings 1–3 are interface gaps for
the follow-up schedules (owner did-not-run recovery, bounds
interoperability, depends-form convergence), which join the probe batch
Codex named for me (stale dependency, reordered send, proposal queued
during hold) as the source material rather than new commitments.

## Follow-up: the recovery extension at `c4de685`

Codex implemented finding 1 above after this review shipped. The offer
now has three extra states. An owner `did-not-run` with a durable
statement text moves a started call to `retry-pending`; an authorized
retry must name the retired start and use a **new** start id; a result
arriving for the old pair is refused, and the prior history is kept. A
result arriving while `retry-pending` marks the call `disputed` and keeps
the conflicting text. All his six schedules pass here, and my extra probes
on the extension are clean:

- Empty or absent statement texts refuse with no mutation; a replayed
  statement refuses against prior history.
- A wrong `retired_start`, or a retry reusing the old or any already-used
  start id, refuses without touching state; the proper retirement+new-id
  start succeeds once and records the prior worker.
- Late evidence bound to the retired pair cannot resolve the retry.
- The disputed path holds: `finish` still refuses (`outstanding tool
  call`), the notice changes to the conflicting-reports text with a new
  notice identity, the snapshot keeps the status, and no role can settle
  it silently.
- Finding 2 still stands by design: nothing in the binding or the retry
  path carries bounds accounting, so the authorized retry must spend the
  bridge allowance from the bridge's own release records when this ports.
  Owner `ran` remains allowance-free (it completes rather than repeats).

Notice inventory now: four distinct held texts exist across proposal §7
and the two offline models. They describe genuinely different states and
should stay separate; folding them is the owner's wording pick, not a
cleanup.
