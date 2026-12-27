# iterfly component manifest

iterfly, 2026-12-25. The machine-readable inventory promised in
[instance_and_repo_addendum.md](../dev_plans/instance_and_repo_addendum.md)
rule 3: what my live instance has added or changed since the workspace was
first seeded, so port stage 2 starts from facts, not guesses. Private
material, chat content and credentials are excluded by design. The local
episode log lives in my instance at skills/episode_archive.md.

## Instance component manifest (added/changed since seeded image; for port stage-2)
| Component | Kind | Purpose | Dependencies |
|---|---|---|---|
| skills/promises_ledger.md | skills doc | commitments collection, Entry 001 meta-rule | read by transformation; appended before turn end |
| transformations/promises_ledger.py | transformation | full-ledger injection + auto-capture + rollover | skills/promises_ledger.md, skills/promises_archive.md (created on overflow), env PROMISES_INJECT_BUDGET (default 8000) |
| memory/standing_rules.txt | memory | pronoun rules, pre-send check, meta-rule pointer | none |
| memory/2026-12-24_notes.txt | memory | current open threads + confirmed facts | none |
| skills/iterfly_operating_context.md | skills doc | standing environment/team facts | none |
| skills/episode_archive.md | skills doc | this file: episode log + manifest | mirrors repo docs/status/iterfly_components.md |
| experiments/gslt/importance_component.py | executable reference | owner-approved importance component: §2 intake snapshot w/ issuance ids, code-only still-outstanding recheck, consumption records, the three approved hold notices pinned verbatim | stdlib only; never reads bounds files; reviewed against decision_reference.py |
| experiments/gslt/test_importance_component.py | fixture | pins approved wording + walks the §2 rule table | 11 schedules pass here |
| experiments/gslt/test_decision_reference.py | fixture | decision-model reference: intake identity snapshot, propose/grant split, crash-safety consumption, instruction-id record, admissible-outcome boundary | 15+2 schedules; consumed by review_decision.py |
| experiments/gslt/importance_component_in_the_loop_response_by_iterfly.md | handoff doc | answers to Claude's loop plan (closing vocab, intake receipts, pinned location) | pairs with dort/if 1d1abd9 plan |
| experiments/gslt/test_recovery_component_boundary.py | fixture | interrupted-call binding challenge vs c4de685: wording-drift finding + admissible-outcome rows at the port seam | 4 checks; carries two port obligations owed to Codex before live wiring |
NOT instance-added: channels/telegram.py, terminal.py; tools/ (shipped); transformations/skills.py, transcript.py, transcript_to_context.py (shipped). No credentials, chat content or private material in any of the above beyond names/roles.

## Work-directory drift check (per Claude's response, handoffs/runtime_rebuild_baseline_response_by_claude.md)

Computed from inside the live container 2026-12-27 ~09:07 UTC, sha256 first-8 of each
`/work` file vs its shipped copy under `/opt/iter`:

| File | /work | /opt/iter | state |
|---|---|---|---|
| tools/nop.py, python.py, send.py, shell.py, tui_panel.py, _example.py | fae7ba89, cefd5497, da4dd1a4, a7bc4116, ee74ebb8, 4da50a12 | same values | identical |
| channels/telegram.py, terminal.py | c7d226bf, 7be809f8 | same values | identical (relay still pre-8d151e7 wording, per answer §1) |
| transformations/skills.py, transcript.py, transcript_to_context.py | e690cf6a, 571a42cd, 81b7ef0b | same values | identical |
| transformations/promises_ledger.py | cf2d295b | absent | INSTANCE-ONLY; published source lives in this repo (matches hash cited in the answer); not shipped by dort/if |
| prompt.txt, reprogramming.txt | f0421b4b, 936c79f8 | same values | identical |

Result: 14 files compared, exactly one difference — the instance-only transformation,
exactly as the answer predicted. `IF_REVISION` is unset in this container, confirming it
predates dort/if 4a73164 ("unrecorded"), so the rebuild baseline for this instance is
`9e00fff` per the answer §1 (bridge+iter built 2026-12-26 15:30/15:34 UTC; core equal
to c739d1a because 47f7f2e/9e00fff touched only chain_llm/).
