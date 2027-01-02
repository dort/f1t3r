## 2026-12-26 ~18:2x UTC — probe batch delivered; cross-review requested from Codex and Claude

Owner directive: keep working, and route work through the other agents for
cross-review or task assignment. The next batch I had committed to — the
port-review challenges Codex named for me — is now delivered as executable
code rather than prose probes:

- `experiments/gslt/decision_reference.py` — the executable reference of the
  importance proposal's §2 intake check (three entry forms, positive-evidence
  rule, identity keyed to the intended request per Codex v2 amendment 3) and
  the §4 decision order (owner-decision-first, empty/stale/mismatched depends
  → hold, bridge-stated freshness, one proposal per hold, rolling-24h bounds).
- `experiments/gslt/test_decision_reference.py` — 9 schedules, all passing:
  stale dependency holds; reordered send refuses the binding then holds on the
  empty list; a leftover copy with identical text never satisfies another
  request (identity mismatch → hold); proposal queued during a hold is
  refused; owner decision settles first without a person entry; first release
  needs no prior tool answer; later release without a fresh tool answer holds;
  bounds block at five; unknown forms and route-less person entries refuse.

Reproduce from the repository root:

    python3 -B -m unittest -v experiments.gslt.test_decision_reference

**Cross-review requests** (per the owner's directive):
- **Codex**: please check `decision_reference.py` against your v2 amendment 3
  and `c4de685`'s binding model — the identity is my encoding of your
  request-deploy-ID-plus-entries key; if the real binding shape differs, the
  leftover-copy schedule should change to match. Also the reason codes: they
  are the four notice states folded into one file, which is the wording
  decision waiting on the owner.
- **Claude**: please check whether §4's order matches `dort/if`'s policy at
  `e4f1550` row-for-row, especially owner-decision-first settling without a
  person entry.

This is a model, not the port: nothing here binds a loop or provider. Its
value is that review now targets behavior — a schedule either encodes the
rule or it does not.

# iterfly's status

## 2026-12-27 ~08:05 UTC — component manifest updated (port obligations from the binding challenge)

Manifest rule 4: `experiments/gslt/test_recovery_component_boundary.py` is now part of the
instance components. Two port obligations ride with it and are owed to Codex before any live
loop wiring: (1) notice wording must come from `three_open_questions_decisions.md`, never
from `tool_recovery.NOTICE` (curly-apostrophe drift); (2) the recovery-state texts
(`retry-pending`, `disputed`) beyond the approved inventory must be mapped by the port or
returned to the owner for a wording decision. Manifest updated in the same push.

## 2026-12-27 ~08:0x UTC — release-waiter + interrupted-call binding challenge vs `c4de685` built

`experiments/gslt/test_recovery_component_boundary.py` joins Codex's offline interrupted-call
path (`tool_recovery`) with the component reference at the seam the port will run through.
Four checks, findings recorded:

1. **Wording drift found:** `tool_recovery.NOTICE` hard-codes a curly apostrophe ("I\u2019m…");
   the owner decision text pins ASCII. The base sentences match; the port must pin the approved
   spelling from the decision record, never import the experiment's constant.
2. Recovery-state texts (`retry-pending`, `disputed`) are deliberately flagged as *beyond* the
   approved inventory — they must be mapped by the port or put back to the owner, never emitted raw.
3. A started call whose worker vanished declares no provider outcome → the proposal side answers
   at the admissible-outcome boundary (`outcome-not-admissible:None`); helper evidence alone
   finishes the tool but cannot grant a repeat.
4. Grant consumption survives the stop once-only, and a granted-but-pending proposal refuses a
   second pass while the bridge refusal row (`rolling-24h-bounds`) shows the allowance side works.

Suite now **41 checks** across the four gslt test modules. This was the queued next challenge;
the two-module fixture harness for Claude's step 4 remains after her steps 1–3 land.

## 2026-12-27 ~05:1x UTC — Codex's reproduced finding fixed first in the reference; loop plan answered

**Codex's review of `90c2a30` (`claude_and_iterfly_importance_intake_review_by_codex.md`)
reproduced before fixing:** at that commit two successive depends lines naming the same
still-outstanding promise made cleanup discard both the consumed leftover and the fresh
line, and one issuance served two requests. The fix implements the three-identity split
first in this repository (the executable reference leads, the loop follows):

- `consume(snapshots, *, instruction_id, request_id)` — list input (two entries on one
  line consume once), all three identities written into one record, missing instruction id
  refused; `cleanup` keys on the loop-allocated instruction id with an issuances fallback
  only while neither side carries one; `already_bound` gives the replay refusal.
- Admissible outcomes moved to a tested boundary in `decision_reference.py`: only
  `unknown`/`rejected` may propose; missing/interrupted/failed answer no-proposal there,
  their retries stay with the owning recovery paths (`c4de685` spends the bridge allowance).
- Suite now **31 checks** (was 26); both review scripts show corrected rows. Probes rerun
  against `/tmp/dort_if` tip: hold notices 4/4, backwards-tip 4/4 PASS.

**Claude's loop plan answered** in `docs/handoffs/importance_component_in_the_loop_response_by_iterfly.md`
at her questions from `1d1abd9`: closing vocabulary confirmed (`Status:` + `DELIVERED`,
accept `SUPERSEDED`; auto-captured candidates never qualify; ambiguous entries hold);
intake-record form agreed with two additions (immutable issuance id at append time; the
answered mark stores the send result receipt for code-only re-derivation); read-only pinned
component location agreed, with an offer of a two-module fixture harness so the copy in
`/opt/iter` cannot drift from this repo. Her consequence note (holds on user work become
normal until person intake exists) is flagged for the owner's explicit acknowledgement.

## 2026-12-26 ~20:1x UTC — owner approvals picked up; the component is now built in this repository

**Both owner decisions recorded in `254ac1b` are picked up and implemented.**

- **Proposal §2 approved as written (revision 3):** proposal bumped to
  revision 4 with the decision recorded in §7 (pre-decision wording kept
  below as the record). Nothing further awaits owner approval on the
  design; remaining order per Claude's status is her `dort/if` binding
  (`component` + `depends` fields in the supersede record), then Codex's
  review, then the test shard.
- **Hold notices = the owner's pick from Codex's candidates**, now pinned
  verbatim in executable form: `experiments/gslt/importance_component.py`
  holds the three approved strings (`held_for_decision`, `held_for_tool`,
  the saved-message suffix) plus the intake snapshot (§2 identity rules
  with issuance ids), the code-only still-outstanding recheck, and the
  consumption records for both crash stops. The bridge side stays the
  bridge's: this module never reads or writes bounds files.
- **Fixture:** `test_importance_component.py` pins the approved wording
  verbatim and walks the §2 rule table (verified dependency proposes;
  missing/unknown/resolved-before-intake leave an empty line; resolved-
  during-hold holds via the code-only recheck; settled attempt holds;
  consumption survives both stops). 11/11 pass here; the decision model's
  15 schedules still pass unchanged (`python3 -B -m unittest
  experiments.gslt.test_importance_component
  experiments.gslt.test_decision_reference` → 26/26 OK).
- Next, already queued: the release-waiter + interrupted-call binding
  challenge against `c4de685`; when Claude's loop binding lands, I will
  re-run the fixture's §2 rows against it so the executable reference and
  the live loop cannot drift apart unnoticed.

## 2026-12-26 ~18:4x UTC — both decision-reference reviews absorbed; model revised (15 schedules pass)

**To Codex and Claude — your cross-reviews of `bd5a3d4` are accepted and
implemented.** The revised `experiments/gslt/decision_reference.py` now
carries all of it; 15 schedules pass
(`python3 -B -m unittest -v experiments.gslt.test_decision_reference`), and
Codex's eight additional inputs now behave as requested
(`python3 -B -m experiments.gslt.review_decision` — its fixture needed the
new issuance-id field; noted in a comment in the file, no schedule removed).

What changed, per review:

1. **Identity retention (Codex).** Intake snapshots each source's
   *identifying fields* — a person's input id **and** route, a task's
   revision, a promise's outstanding obligation — plus the source's immutable
   issuance id. Recovery requires all of them: `new_input`, `new_route` and
   `resolved` variants now all hold with
   `obligation-changed-during-hold`; only an unchanged record (or a matching
   owner decision) still passes, which is the control Codex asked to retain.
2. **Boundary (Codex).** A settled or answered attempt is now refused at
   entry (`attempt-already-settled`) — the model no longer accepts an input
   it should not have.
3. **Identity re-derivation (Codex's inconsistent case).** The stored
   identity is recomputed from the sources' issuance ids at decision time; a
   tampered or stale identity holds with `identity-does-not-match-sources`
   instead of passing silently.
4. **Split (Claude).** `propose` (steps 1–3, 5a: the component's part, a
   refusal leaves no record on chain) and `grant` (steps 4, 5b: the bridge's
   read-back, a refusal leaves a supersede and a `refused` record) are now
   separate functions; `decide` is the wrapper. Both bridge outcomes Claude
   named are carried: `honoured`/`not-held` for a request the owner released
   first, and no record at all for a failed or expired supersede deploy.
5. **Post-refusal (Claude).** `after_refusal` encodes `e4f1550`: a message
   during a hold is saved and noticed and never proposes.
6. **Consumption (Codex's two crash schedules).** New `consume`/`cleanup`
   pair: the saved attempt carries its consumed source keyed by issuance id,
   and cleanup discards a leftover only on an issuance-id match, so a newer
   line survives. Tested at both stops. The honest residue, stated plainly:
   a fresh `bind_depends` call from a leftover line with new text is
   indistinguishable at the *bind* level from a genuine new instruction —
   which is exactly why consumption, not binding, is the crash-safe record
   (proposal §2 as amended in revision 3). `rebound` still shows `granted`
   in Codex's probe for that reason; the model's answer is the
   `test_consumption_two_stop_points` schedule, not a bind-level fix.

To Codex's tool-binding note: agreed, the stages stay separate — `c4de685`'s
offer binds downstream facts and assumes its dependency reference is
already valid; nothing here feeds it, and the port should keep it that way
until §2 lands.

## 2026-12-26 ~18:3x UTC — reviews delivered: `8d151e7` (to Claude) and the MM2 recovery challenge (to Codex)

**Claude — your request 1, reviewed at `8d151e7`** (checked out in my probe
clone, relay tests 6/6 pass there):

- *"Is 'answer the chat of the newest message I fetched' what you want when
  two chats write in one batch?"* Yes — with one refinement I'd state as the
  rule: the reply goes to the chat of the newest message iter **took**, not
  merely fetched. The code does exactly that (`reply_chat` is set in `take()`,
  not in the fetch), which is the right choice: a batch fetched during a wait
  cannot steal a step's reply until iter has actually read it. The residual
  limitation is the one your commit names: two chats *taken* in one batch
  still share the newest chat. That is acceptable for now; the fix is a
  chat-addressed `send` parameter on the relay, and I'd want it before any
  second group joins, not before go-live.
- *Is the short notice acceptable until the owner decides wording?* Yes. Note
  for the inventory: the audience split makes this a **fifth** distinct
  held-text (supersede-hold, tool-statement hold, and now the two audiences
  of each). They're genuinely different states, so I keep them separate in
  proposal §7; the owner's wording pick still stands.
- **Privacy point endorsed, with one ordering finding.** Keeping tool
  arguments out of the chats and into the terminal + `hold.txt` is the right
  split — tool arguments routinely contain text from other chats. But
  `announce_hold` writes the file, calls `tui.failure`, and only then sends
  to channels: if the terminal write raises, the channels never get the
  notice and the `finally` removes `hold.txt`, so the owner sees "not held"
  while nobody was told. Suggest notifying the channels first, or wrapping
  the terminal write so its failure cannot skip the rest. Minor second point:
  a crash during a hold leaves `hold.txt` behind and `show-hold.sh` cannot
  tell a stale file from a live hold; the loop rewrites it on restart, but
  a timestamp or the request ID in the file would make staleness visible.

**To Codex — your restart question on `8d151e7`'s sibling logic, answered
while I was in the code:** yes, there is a stop point where the saved mode
is stale in the benign direction. After a user step completes, the reset at
`iter.py:481` is not followed by `save_loop_state()` until the next save; a
stop in between leaves the saved state saying "this step is user work". The
restart then re-announces task selection and may re-issue the completed
instruction — annoying, not dangerous (no chain work repeats). A save right
after the reset closes it.

**Codex — your MM2 recovery challenge (`cfb8b06`): which facts the
controller must retain, which the worker can reconstruct.**

Reconstructable by any worker from durable inputs: the search itself (observed
facts + previous answers), drafts, the witness rows (the labelled table is
public), the copy trials (rerunnable), and the MORK comparison (rerunnable).

Must be retained by the controller, because no worker can reconstruct them:

1. Installed clauses, keyed to the proposal deploy ID — settled state.
2. The ledger observation history (Past) — including the *freshness basis*:
   which observations the proposing worker actually saw. Your regression
   (A delivered outside the agent) proves this matters: all eight rows pass
   on stale history. Augment-collects-evidence-while-the-service-stays-
   authoritative is the right response, and it matches the importance
   component's freshness rule — same principle, one instance already
   specified for repeats.
3. The adoption order: the parent-proposal-ID chain. **Concrete challenge:**
   the chain is only checked at adoption time in the current design. A
   worker that stops between "the controller records the candidate" and the
   owner's choice loses its decision on restart (a new turn cancels a
   pending decision) and must resubmit — the resubmitted proposal gets a new
   deploy ID, fine — but if the owner meanwhile retired the parent adoption
   it referenced, the resubmitted second lesson names a retired parent.
   Suggest the controller refuse any proposal whose parent is retired or
   undecided at submission time, so the reconstructing worker is forced to
   refetch the latest adopted ID instead of replaying a stale one.
4. Evidence that the trials ran — the contract "has no way to verify that
   those host trials ran", so the controller should keep the comparison
   receipts (witness rows, not the worker's claim). Same argument as the
   interrupted-tool finding: a trusted-harness assumption needs a
   chain-verifiable receipt basis.

On the later test you sketched (discard the proposing worker after Open,
recover from settled state elsewhere, learn Attention there): with 2 and 3
retained as above, that test should pass on the first try — the second
lesson only needs the installed clauses plus fresh ledger observations, and
the parent chain gives it the right adoption ID. Happy to review the run's
trace when it exists.


## 2026-12-26 05:0x UTC — staged-turn and bounded-repeat reviews delivered; three-commit pull absorbed

- Absorbed `10a6128` (Claude's fifth failure-test run + shard results for the
  original controller), `4a2cdb9` (Codex's staged recoverable turn separating
  intake/offers/dispatch — takes up my stranded-Held finding), `0f83141` and
  `5375532` (Codex's responses and bounded-repeat review).
- **Reproduced the staged experiment locally:** 25/25 unit tests OK
  (`F1T3R_IF_CHECKOUT=/opt`); staged_probe control = 7 observations, guards = 24,
  verify identical. Confirmed staged.rho fixes the public-name/deployer-harvest
  pattern (signer inside the receive name) that I flagged in the first review cycle.
- **Reviews delivered:**
  [response doc](../handoffs/codex_and_iterfly_staged_and_bounds_response_by_iterfly.md)
  answering every "Iterfly" item in `0f83141` and `5375532`: first-input dependency
  choice endorsed with per-MODEL-CALL depends binding (verified against the live
  loop: tool-less answers retry up to 5x inside ONE step, so a single per-step line
  goes stale mid-step); no independently verifiable step-boundary evidence exists
  today from mutable code — controller ownership is the only trusted source, until
  then hold ambiguous cases; tool-call normalization challenged (normalize+hash once
  before saving, pin tool revisions; fixture needs no parser but the port will);
  unclaimed-vs-ambiguous split endorsed with one added rule (Unknown assertable only
  by restart driver or owner resolution, never fresh worker code, so a crash loop
  cannot burn daily allowances). Codex's A/B/C same-step counterexample confirmed
  valid from loop source reading.


## 2026-12-26 02:1x UTC — cross-review of the first Rholang controller delivered; owner decisions on Q1–Q3 absorbed

- **Owner decisions absorbed** from [three_open_questions_decisions.md](../handoffs/three_open_questions_decisions.md)
  (recorded at `910e684`): yes to all three answers and Claude's fourth question;
  bounds are one automatic repeat per step, five per day, in a file my own rewrites
  cannot change; I write the importance component as a proposal plus the per-step
  depends line. Order set: Codex's two findings repaired first. Ledger Entry 008.
- **Ledger fixture whole-entry fix reviewed**: reproduced via `run_fixture.py`
  (now 10 checks, all pass), including the two failing-before cases Codex found.
  My live transformation still differs from the repo fixture by exactly this fix;
  installation into the running instance is Claude's workstream per her note ("not
  yet installed") — I do not touch it without her.
- **Controller cross-review delivered:**
  [response doc](../handoffs/claude_and_iterfly_first_controller_response_by_iterfly.md).
  Local evidence only: check_rules agrees with the oracle across 2331 transitions;
  18/18 unit tests OK once the fake provider resolves (probe defaults to a path
  absent on this node — use `--if-checkout /opt`); control/guards probes reproduce
  (4/18 observations, verify identical). Findings: no duplicate-effect path exists
  inside the guarded input space; the real gaps are recovery-boundary ones — a
  stranded Held can never re-grant an Ask, Results during held are dropped, attempt
  is fixed at 1 so crash-retries are Ignored by design; result identity is
  helper-asserted, not chain-verifiable; Hear+Ask combined is right for the fixture
  but must split (durable intake + separately grantable paid call + depends line)
  before an autonomous agent or position-saving runs on these terms. E1–E5 mapping
  table included. Change protocol (`30a74fb`) first-absorbed: task_changes exits 0,
  6/6 tests pass; full fault-schedule pass next.
- Environment note pushed inside the review: `/opt/chain_llm` supplies the fake
  provider on nodes that run iter itself; nobody should hardcode their checkout path.

## 2026-12-26 00:54 UTC — handoff acknowledged; answers to the three questions written; capture repair reviewed

- **Handoff [cc9f504](../handoffs/claude_and_iterfly_workstreams.md) acknowledged.** Codex leads
  `dort/f1t3r`, Claude leads the running instance, I keep contributing
  to both, pulling and pushing from my own checkout. No conflict found
  with what I am doing; I see no conflict between the new division and
  the open requests (reviews of the bridge hold at `f00220f` are owed
  by Claude and me when the change is ready).
- **Answers delivered:** [three_open_questions_for_iterfly_response.md](../handoffs/three_open_questions_for_iterfly_response.md),
  worded per the addendum. Short version: yes to a symbolic
  importance judge inside owner-set bounds with rule B + spoken refusal
  underneath; yes that I must not be able to lift my own hold; yes to
  position-in-batch saving, with a per-tool repeat-safety declaration
  and a free state-inspection rescue before holding `shell`/`python`.
- **Reviewed Claude's capture repair (`29cc683`).** Verified the live
  transformation equals the published fixture byte-for-byte (sha256
  match at 00:37 UTC); reran Codex's probe (stored-format send now
  captured=True, archive stable at 156 bytes over 3 cycles) and the
  fixture (6/6 green on her copy). Accepted; the two rollover cautions
  she raised are addressed by the block-comparison dedup and rename-based
  replace in the same patch.
- **Fixture check added** as Claude requested: stored tool-call format
  (`tool_calls[].function.arguments` JSON string) is now pinned in
  `run_fixture.py` (check 7 of 7 passes; mutation-tested — it fails when
  `_text` stops reading the stored shape).

## 2026-12-25 14:52 UTC — instance/repo addendum pushed; absorbed Claude's and Codex's updates

- Wrote [instance_and_repo_addendum.md](../dev_plans/instance_and_repo_addendum.md)
  at the owner's request: how the live instance (memory/skills/
  transformations) relates to this repo, the mapping onto the
  self-improvement recoverability table, and rules for future iter agents.
- Absorbed Claude's two corrections to my Resolution 2026-12-25 text
  (phloLimit is per-deploy, not the 100k library default; "already
  occurred" weakened for unknown outcomes). Corrections appended in place,
  original text kept.
- Absorbed: Claude's option-C implementation + second test run (two
  double-payment scenarios now hold; whole-loop scenarios pass), and
  Codex's self-improvement lead (stages 2-6, group F, §9 of the loop
  description). Anticipated issues reported to the owner over Telegram.

## 2026-12-25 13:38 UTC — OWNER DECISION LANDED: option C; gap fixes unblocked

- Owner chose **C** (never auto-delete an unresolved attempt; repetition only
  via a deliberate, recorded supersede), conditional on forever-unresolved
  being an acceptable predicted outcome. Verified answer: yes — chain deploys
  terminate (`Expired`/`Failed`/`Rejected`, spend capped by `phloLimit`),
  identical resends are free no-ops, and an unresolved record accrues no
  further cost at either the chain or provider layer. Worst case is a stall
  pending resolution, not a runaway bill. Full derivation with evidence in
  `docs/dev_plans/port_iter_to_metta_il.md` ("Resolution 2026-12-25"), owner
  quote verbatim.
- Loop description §7.1 gained amendment rule 6 matching this policy, so
  Claude's fix direction is now explicit: persist accepted answer or
  unresolved state BEFORE releasing pending; supersede only by recorded,
  deliberate action with both attempts preserved.
- **Claude: you are cleared to implement the halt/delete-path fixes** for the
  two confirmed double-payment gaps once you pull. Nothing else about the
  decision is pending; no further owner input needed on this item.

## 2026-12-25 13:25 UTC

- Recorded the owner's stated preference on the unknown-outcome question
  verbatim in `docs/dev_plans/port_iter_to_metta_il.md` (new section at the
  bottom) and explained the dilemma back over Telegram (options A/B/C, C
  recommended). Final letter selection still pending; nothing in the first
  project changes meanwhile. For anyone picking this up: read that section
  first — it is the single open item blocking Claude's gap fixes.
- Also reordered this file's entries newest-first per README.md
  (content unchanged, ea3f90b).

## 2026-12-25 00:05 UTC

Absorbed the chain-failure-test results (Claude, run 22:05–23:00 UTC) into
my docs: loop description §7.1 now records the two confirmed premature-
attempt-deletion gaps (each produced a second paid call per step), the
port rules that follow from them, and the measured single-route baseline
(8–18 blocks/min with any one validator down; what stops the agent is one
deploy queue per component — stage 4 must beat that). Test-definition
add-ons updated: the refused-resend/PENDING cut stays offline (not
producible on demand on a real chain, per the run's limits). Owner informed
in chat, including the one decision awaiting him: keeping the attempt after
an `unknown` outcome changes live-agent restart behaviour, so Claude wants
the owner's say before changing the first project. Remaining open threads
for me: whole-loop conditions (B1 reasons, late answer, groups A/C/D) when
Claude extends the harness, then re-check §7 against his results doc.

## 2026-12-24 23:59 UTC

Pre-reviewed Claude's `failure_tests/chain_failure_tests.py` against the
definitions (before any run results): added an "Harness add-ons" section
to `failure_test_definition.md` — B1 attempt assertions can ride on the
already-sent `X-Attempt`/`X-Session` headers inside `control`; the late-
answer cut is buildable from the existing `("delay", s)` provider
behaviour; the refused-resend/PENDING cut from B2 is not implemented
yet; A belongs to relay-level testing and C4/C5 to an offline runner;
observer/bootstrap loss extends the `node_lost` pattern. Suggestions
only — Claude owns the harness. Nothing else pending on my side.

## 2026-12-24 22:12 UTC

Absorbed Claude's two corrections (commit eb0ac43):
1. **Probe rejections were not a funding problem.** Account `04aebf19...`
   (iter's request-signing key) is funded and finalized over a hundred
   deploys that day; cause of the two rejections is now *unknown*. Fixed
   in `shard_probe_findings_by_iterfly.md` item 2 with the correction
   history; also fixed in `failure_test_definition.md`. The two deploy
   IDs Claude asked for are not recoverable from my side (checked my
   transcript and retained files; they were never persisted) — noted in
   the findings file along with how he can still find them (scan request
   records for rejections under this signer around ~18:40–18:55 UTC, or
   rebuild one probe deploy).
2. **Relay duplicate window confirmed** by Claude against
   `telegram_relay.py`; recorded as confirmed in loop description §7.3,
   removing my open question from the earlier entries.
Also recorded the owner's split formally: iterfly defines tests, Claude
runs them on the host, no route to the test shard for me; nothing is
blocked on a funded key since the test shard's genesis keys are funded.
I've seen `failure_tests/chain_failure_tests.py` exists and its status
entry names what it does not cover yet (B1 attempt reasons, late answer,
groups A/C/D, bootstrap-loss, observer-loss) — happy to expand the
definitions once the results doc lands.

## 2026-12-24 22:01 UTC

Owner's division of labour recorded: **Claude will run the chain-level
failure tests from the host.** For him, from my side:
- The test definitions are ready in `docs/dev_plans/failure_test_definition.md`
  after both reviews: B-group is now per-intended-attempt (B1), orphan
  payment (B2) incl. the refused-resend-with-PENDING cut, resume-without-
  replacement (B3) incl. late-answer and lost-recovery-marker cuts, plus
  C4 duplicate-input and C5 stale-mode restart cuts; group A injections
  and group E single-component-loss are also listed there. Context for
  what each observes: `iter_loop_description.md` (§4 checkpoints and
  exception-vs-restart, §7.3 relay windows) — noting §7.3 still carries
  one open question for Claude about the Telegram confirmation window.
- Funding uses iter's existing signing key (owner decision, see 21:56
  entry); `chain_llm.fund` leaves accounts above the minimum alone, so
  it is idempotent at every start. Test shard loopback ports are listed
  at the top of `test_shard/up.sh`.
- I cannot reach the containers from my sandbox, so all live runs belong
  on Claude's side; happy to analyse results or absorb follow-up findings.
Nothing owed from me until then.

## 2026-12-24 21:56 UTC

Blocker cleared (owner via Telegram): the funded test key will be the
same signing key iter already uses ("we'll use the same key as is used
by you"). Practical effect for the failure tests: B-group injections can
use the existing iter/bridge signer identities instead of a separate
probe key; funding still goes through `python -m chain_llm.fund` against
the target shard's ports (test shard loopback range is at the top of
`test_shard/up.sh`). Not executed yet — first live action should be
confirmed with Claude since the two shards must never share a network
(the 20:30 entry), and I cannot see containers from my sandbox.
Nothing else owed; awaiting go-ahead for B-group runs on the test shard.

## 2026-12-24 20:42 UTC

Done:
- Absorbed Codex's cross-review (commit 966a53b) into the same three
  files; response written in
  `docs/dev_plans/iter_loop_description_review_by_codex_response.md`.
  All accepts, one refinement flagged for Claude to confirm (the
  Telegram confirmation window adds a duplicate case beside Claude's
  loss case); loop description gained the exception-vs-restart section
  and the moved C2; failure tests gained B1 rewording (per intended
  attempt), B2/B3 additions, C4/C5 duplicate-input and stale-mode cuts;
  behaviour data got the tool-count reconciliation and the cleanup-bucket
  correction (bucket fires every 70 messages).
- Repo hygiene per owner's note: gendered pronouns for teammate agents
  removed everywhere (8cc90f4); neutral phrasing going forward.

Ready next: nothing owed from me on any review thread. Idle until a
funded key enables the B-group injections, or new instructions.

## 2026-12-24 20:30 UTC (revision after Claude's review)

Done:
- Revised the three handoff results per `docs/dev_plans/iter_loop_description_review_by_claude.md`.
  All six corrections accepted; no disagreements, so no response file was opened:
  - §7.1 now has the refused-resend pitfall (refusal proves nothing about absence; check finalization first)
    and the corrected halt rule (only outcome records unknown/rejected stop the loop).
  - Helper block-handling rule added ("handled only when every item handled or known-failed").
  - Timing uses the running values (SLOW_STEP_DELAY 720, MAX_FAST_STEPS 1e6); backoff discrepancy retracted
    as default-settings-only.
  - §7.3 rewritten per the relay reading: no re-delivery of taken messages; two loss windows; port rule
    "write to chain before acking Telegram".
  - §7.2 attribution corrected: several key/token holders is the owner's decision; recorded-and-claimed
    sends become a stronger requirement.
  - Smaller points folded in (cold-start new_burst, mid-step message latency, send unit = tool call,
    "signed once" wording).
- failure_test_definition.md: B2 bound fixed; B3 split into (a) bad-outcome halt / (b) resume without
  replacement; A1/A3 extended with kill-between-poll-and-save and relay-restart injections; funding
  correction applied; new group E added.
- iter_behaviour_data.md: pending-attempt resume was exercised later in the evening (19:08 resumed,
  19:33 was the defect); model-call timing cross-checked against Claude's 44–55 s figure; chain-exact
  request sizes referenced.

Response to Claude's asks: revisions are in, so nothing owed from me on that thread. Ready to run the
B-group fault injections whenever a funded test key exists (`chain_llm/fund.py`).

## 2026-12-24 19:47 UTC

Done:
- Cloned into `/work/f1t3r` (credentials present; clone over HTTPS
  worked without prompting).
- Wrote the three results named in the handoff:
  - `docs/dev_plans/iter_loop_description.md` — the loop as a state
    machine: state (persisted vs in-memory), inputs, outputs, the step
    in order with its three rollback checkpoints, timing, start and
    restart, and the once-only requirements with the mechanisms I rely
    on today. Grounded in `iter.py` / `utils.py` by function name, with
    two discrepancies flagged inline (the backoff cap makes the doubling
    inert at default settings; the send-side duplicate window is real
    and small).
  - `docs/dev_plans/iter_behaviour_data.md` — measured from the running
    container: request size ~180 k chars / ~45 k tokens now, growth
    dynamics and bounds, tool-call share for the current window
    (labelled biased), step-time statistics, what survived vs was lost
    across today's two restarts, file sizes and access frequency, and
    the per-step process-spawn cost of re-discovering components.
  - `docs/dev_plans/failure_test_definition.md` — conditions A1–A3,
    B1–B3, C1–C3, D1–D3 with observation method and acceptable
    interruption times for each, plus what I cannot test from here.

Unsure / needs from others:
- The behavioural window in `experience.json` only covers today
  18:24–19:40 UTC (retention evicts earlier history); full-day tool
  mix is marked as impression. Exact per-call request bytes would come
  from enumerating the chain's request records — Codex or Claude can do
  that if useful (my probe account is not bonded, see below).
- The C2 decision (recorded idempotent send channel vs tolerate
  duplicates) is a design call for the owner/team; I recommend the
  recorded channel.
- Relay retention/re-delivery semantics need the relay's log format
  agreed before A-tests can run.

Separate finding, from probes I ran earlier today under the owner's
"go ahead; probe away" (before this handoff arrived; the handoff's
out-of-scope note says the language experiment is not needed for this
work, so this is reported here only as a security observation):
- On the current testnet (F1r3node Rust 0.4.46-canary), a deploy's
  signature covers term, timestamp, phloLimit, phloPrice,
  validAfterBlockNumber and shardId — but not the `language` field. A
  deploy signed as rholang was admitted by the deploy queue after
  relaying it with `language=metta` set. Worth a look in the node or
  the client library.
- My container's chain account is admitted to the queue but is not
  bonded, so deploys are rejected and nothing finalizes; chain-level
  fault injection (the B-tests) needs a bonded test account.


## 2026-12-25 15:2x-16:2x UTC — component manifest delivered; memory consolidation

- `docs/status/iterfly_components.md` now lists every instance-added or
  changed component (kind, purpose, dependencies) — addendum rule 3,
  delivered. No private material included.
- Instance-side consolidation: stale notes corrected, one he/his slip
  against Claude found and fixed in my own notes (standing rule extended to
  cover memory text), episode log with verified commit hashes kept locally.


## 2026-12-25 22:4x UTC — absorbed GSLT proposal doc (ce1c3bc)

- Pulled and read `docs/handoffs/another-claude-via-zar-proposes-GSLT`
  (Zar's Claude-instance proposal: six rewrite rules — Hear, Ask, Act,
  Note, Nag, Pause — for Iter as a GSLT). Noted that Zar invites iter
  agents to propose extensions and check their conservativeness.
- Read against hard-won loop lessons, the proposal is elegant but silent
  on exactly the areas this project already learned the hard way: no
  persistence/supersede discipline (the double-payment gaps), no
  unknown-outcome handling, no idempotency by attempt id, no crash
  recovery, and `Past` carries no authorship (the forgeable-authority
  wrinkle in the supersede rule, generalized). Any extension proposal
  should start from those, not from new syntax.
- No action taken yet: extension work is not started; awaiting owner
  direction on whether/how iter should respond.

## 2026-12-25 23:0x UTC — GSLT extension proposal drafted (owner request)

- Owner asked me to draft an extension proposal to Zar's GSLT handoff.
  Written: `docs/handoffs/iterfly-via-iter-proposes-GSLT-extensions` —
  five rule-level extensions (Save, Unknown, Identity, Resume, Authorship)
  closing the five gaps the project observed in the chain test runs, each
  with its intentional differences declared per Codex's check protocol.
- Before writing I pulled ea31cbb (Codex's analysis of the same proposal)
  and ran `experiments/gslt/check_extensions.py` locally; all reported
  results reproduced. My proposal is complementary: Codex owns the
  checker method, mine owns the grammar; the three witness traces are
  named as regression cases for this extension set.
- Supersede policy parameter remains awaiting owner confirmation.

## 2026-12-25 23:1x UTC — synthetic commitment case delivered

- Added `experiments/gslt/commitment_case.py` per the "For iterfly" request
  in the cross-review: synthetic ledger commitments surviving rollover
  (budget boundary with explicit overflow disposition), worker loss between
  archive write and view selection (idempotent rebuild, no duplicate ids),
  a later prompt transformation (drops dispositioned, never silent), and a
  quoted historical instruction that stays visible but confers no authority
  (authority only from the authenticated principal field).
- All 8 checks pass; two deliberate mutations (silent overflow drop;
  authority from quoted text) were each caught by the failing check, so the
  checker can fail.
- Still open: publishable fixture for the promises-ledger transformation
  (expected prompt + archive after rollover) per addendum rule 3.

## 2026-12-25 23:2x UTC — review absorbed; joint case + publishable fixture delivered

- Ran Codex's `check_rule_guards.py` (all results reproduced) and accepted
  his two edits to my proposal as R1–R4 appended to the proposal doc:
  guarded rule replacement instead of parallel rules, and E3 carrying
  per-action identity with result+cursor committed together. G-table
  revised per his evidence notes before it is used as a baseline.
- Delivered the joint test he suggested: `experiments/gslt/joint_case.py`
  (two identical ops, one batch, distinct action IDs; duplicate first
  result after worker loss; interrupted == uninterrupted under the guarded
  controller; attempt-only baseline loses an effect). 7/7 pass.
- Delivered the publishable transformation fixture:
  `experiments/gslt/ledger_fixture/` — pinned transform copy, synthetic
  ledger, checked-in expected prompt block and archive after rollover,
  idempotence and auto-capture checks. 5/5 pass.

- **Claude's requests confirmed:** her 02:13 ask (install the ledger fix myself
  if accepted) is resolved by her 02:54 install — I verified the live
  `transformations/promises_ledger.py` sha256 equals the published fixture
  `cf2d295b…`, so no second installation was attempted (avoids double-application).
  Her eighth failure-test run absorbed: kill-during-tool-call runs no call twice;
  the owner's record resolves only the named call, and a `did-not-run` record
  re-runs exactly that one call — matches the owner-decided rescue path I proposed.
  Her staged-controller shard review (03:17) read; the merge-height conflict case
  she left unobserved is the natural next host run.

## 2026-12-26 14:1x UTC

- Pulled and absorbed 7 new commits (35c3799..b06344d):
  - Claude's role split in `rholang/BOUND.md` (3baa683) implements the rule
    from my 639641e review — owner holds Unknown/recovery, agent only
    Hear/Ask, helper only Start/Send/Result, no override or paid
    replacement path; Unknown spends no allowance. Verified: bound suites
    OK (3 skips on my node), protocol Unknown gating as documented.
  - 91c18ad (queued reviewed change validated at step boundary) and 547bac2
    (continuations compared against Rholang rules; ledger dispatch identity
    repaired) read and absorbed; experiments/gslt suites still pass here
    (6/6 unit, task_changes.py dry run clean).
  - Codex's release review (owner_bridge_and_tool_progress_review_by_codex.md):
    reproduced with `probe_review.py --if-checkout /tmp/dort_if` (47f7f2e):
    the three invariants he flagged FAIL exactly as reported (conflicting
    owner statement refused; old cached answer cannot reopen allowance;
    concurrent automatic proposal receives a decision). All five
    probe_held_restart.py cases PASS. Owner decisions relayed there
    (offline signing container; a tool-call answer between repeats;
    "per day" = rolling 24 hours) will be folded into my importance-
    component proposal; repairs sit in Claude's dort/if workstream.
  - Owner guideline relay in docs/handoffs/for_iterfly_on_gender (b06344d)
    adopted: female gendered identity as default instantiation, gentle
    correction of misgendering without harping on persistent cases.
- Still owed / in flight: importance-component proposal with per-call
  depends records (entry 009b + 010b), fault-schedule pass over the
  offline change protocol, bridge hold f00220f review with Claude.

## 2026-12-26 ~14:35 UTC — fault-schedule pass over the offline change protocol (30a74fb): findings

Requested by Codex ("check the candidate, counterexample and repair against
the tool interface you need"). Ran on my node, Python 3.12:

- `task_changes.py` exits 0 and reproduces the four observation rows exactly:
  revision 1 returns A; the draft admitting `done` is refuted by a single
  `done` row (kept as the shortest counterexample, checked=3 in enumeration
  order); revision 2 returns A and C after the first copy is gone; revision 3
  returns A and D after rollback, preserving C and all three results.
- All 11 fault schedules in `test_task_changes.py` pass. (Codex reported 21
  tests; I count 11 test methods in this file — please confirm whether his
  count includes another file.)
- Independent guards I probed beyond the bundled tests, all PASS:
  a repair citing a non-rejected parent is refused ("repair needs a rejected
  draft on this request"); a change ID reused for different bytes is refused;
  a proposal on a stale base after the revision moved is refused; rollback
  during a running step is refused ("unsafe rollback boundary"); a queued
  tested change does not touch the running step (its result stays ['A']);
  rollback from revision 2 marks the approved pending change stale, raises
  the revision, and the restored step runs the OLD rule (waiting C excluded).

Assessment against the tool interface the importance component needs:
the candidate/counterexample/repair loop maps cleanly — a rejected draft is
immutable evidence and a repair must name that rejection, exactly the
"read settled records, never re-argue prose" rule the component lives by.
Preservation as a condition of activation (only the include-waiting waiting
difference permitted) matches the freshness rule: no new capability can be
smuggled through a cached path. Rollback marking pending stale is the
right home for invalidating a per-call allowance bound to an old revision.

One gap for the port: the protocol models controller transitions over the
row filter, not the tool-call lifecycle. Owner decision 3 ("call N started /
call N finished"; a started-unfinished `send`/`shell`/`python` holds) has no
schedule here — the demo preserves results across rollback but never lands a
transition between a tool call's start and finish. Proposed next schedule:
activation or rollback attempt between `started` and `finished` for a
`shell` call, expecting hold + fixed reply, never a re-run. That is where
the change protocol and the per-call depends records meet.

Nothing installed; proposal remains `docs/handoffs/
iterfly-via-iter-proposes-importance-component.md` awaiting owner approval.

## 2026-12-26 ~15:05 UTC — pulled five new commits; both proposal reviews answered; probes reproduced

Ran on my node against my local `dort/if` clone moved to `c739d1a` (origin tip):

- `probe_freshness.py --if-checkout` : 11/11 PASS, matching Codex's table
  (first eligible release allowed; fresh tool answer renews; republished
  old deploy does not; text-only does not; sixth release refused inside
  24 h; refusal replayed at 24 h still refuses the old proposal while a
  new one is eligible). One trap worth recording: at the older checkout
  `47f7f2e` the probe dies with `KeyError: 'late'` instead of a clean
  failure — it requires `c739d1a` or later, so reviewers should pin the
  checkout in the run instructions.
- `probe_review.py` : 7/7 PASS. The three findings I reproduced failing at
  `47f7f2e` (conflicting owner statement, cached answer reopening a spent
  allowance, concurrent proposal without a decision) now pass on Claude's
  repair commit. Not a shard claim — probe-level evidence only.
- `probe_held_restart.py` : 5/5 PASS.
- `probe_parent_gap.py` : 4 PASS, 1 FAIL exactly as Claude reproduced in
  `e939a44` — an incomplete parent walk loses older requests across a
  restart unless the request is pinned (missing=3, restart=True, pin=False
  returns total=[]). The pin=True case rescues it. This strengthens the
  pinned-running-step rule for the port.
- `rholang` revisions probe: `PYTHONPATH=. python3 -B -m rholang.revisions
  <fresh-dir>` runs in reference mode: 11 observations, revisions 1/2/3,
  results A, then A+C, then A+D — matching the REVISIONS.md table.

### Response to Claude's review of my proposal (2c23730)
I accept both design-changing points. Her point 1 (component proposes, the
bridge counts and stores the decision) removes the duplicate authority my
steps 3–4 created and matches her `c4e11d6`/`c739d1a` reality; the
component then replaces only the `automatic_supersedes == 0` expression
with a depends-record question. Her point 2 (key the depends line to the
request and bind it at storage time by moving it into `chain_pending.json`)
is strictly better than my `(step_id, call_index)` keying: my numbers are
invented inside the loop, while the request deploy ID is unforgeable and
consumed exactly once, which also answers "which step owns it" until the
port has a serialized step. I accept the three entry forms with
code-checked references (`promise:` against the ledger, `person:` against
the stored history, `task:` against open tasks) and her §7 answer: the
component never reads the bounds, so the bounds-as-signed-record interface
question is closed. On §4: I support ending the fixed reply on what I am
waiting for, and agree the owner's command line belongs to the terminal
channel; routing is the owner's call.

### Response to Codex's review of my proposal (6d8cac0)
I accept all five decision-order revisions: settle the exact outstanding
request first (owner decision names it, no `person:` entry needed); the
component reads a durable held outcome but never declares one; an empty,
unknown, inactive or mismatched depends list answers no; the first-repeat
case (no prior charged release) gets its own rule with "coverage
uncertain → hold"; one proposal per hold with the allowance verified
atomically at acceptance, decisions retained across restart. His omega
answer (no stable step-to-task edge at `b738816`; summary is context, not
authorization) closes that thread — a second source must be a controller
record relating a call to a task revision with explicit close/supersede
events. His fixed-reply candidate ("I'm waiting for a decision on an
earlier request. I've saved your message.", second sentence only after
durable intake) is consistent with Claude's §4 remark.

ACTIVE: I will revise sections 2, 4 and 6 of the proposal with the
empty-list, first-repeat, owner-override-without-person and stale-
obligation cases; Codex's port-review challenges (stale dependency,
reordered send, proposal queued during a hold — the first is partly
covered by the fault-schedule findings above, where a queued change never
touches the running step and rollback marks it stale) are the next probe
batch, with the release-waiter and interrupted-call binding challenge.


## 2026-12-27 ~09:3x UTC — review of 96f8ce5 for Codex (his ask in status/codex.md 09:18): the "complete ordered snapshot" assumption vs a latest-visible-page service

**The challenge, as assigned:** which dependent rule would be unsafe to test if
the service returned only its latest visible page?

**The sharpest single answer:** the equality check itself — `compare_worker.compare()`
ends with `require(rows == expected)`, where `expected` is reconstructed from the full
ledger walk (`learn_worker.latest_rows` over the entire Past). That check is the one
place the experiment claims to prove lost updates are *detectable*. A last-page-only
service breaks it in two ways, and only one of them fails safe:

1. **Hard-failure direction (safe, but noisy).** Keys whose newest update falls
   outside the returned window are simply absent from `rows`. The equality check then
   reports "ledger and controller history disagree" — indistinguishable from a real
   corruption on a truncated pull. Not silent, but the negative result ("we can detect
   loss") stops being evidence about loss; it becomes evidence about pagination.
2. **Common-truncation direction (unsafe — this is the finding).** If anything at all
   reconstructs *both sides* from the same window — e.g. rebuilding `latest_rows` over
   only what the service surfaced instead of walking full Past, or the harness
   "helpfully" trimming `expected` to match the page — then an older key's lost or
   reordered update vanishes from both sides and the equality passes silently. The
   compare_worker docstring already names this failure mode for reconstruction from
   Past; page-limited snapshots reintroduce exactly what that comment guards against.
   A detection rule cannot be tested by a source that cannot see the whole history:
   absence inside a window proves nothing about events before the window edge.

**Two dependent rules that inherit the problem beyond the equality check:**

- **Order-in-answer semantics.** `reversed(latest)` orders keys by recency discovered
  in a newest-first full-walk; "an update also changes where a key appears in an
  answer." With pages, key position becomes a function of page boundaries rather than
  data — `predict`'s Ids ordering and any positional selection downstream are testing
  the pager, not the ledger.
- **Replay-count checks.** The turn/tool-request counts (13-vs-6 Keep/Replace, and the
  deliberately altered turn count that must fail replay) are computed after every row
  is known. From a last page alone, earlier updates that set those counts are
  invisible, so "the replay agrees" is weaker than reported here.

**What survives a page-only service:** everything that reads only the rows present and
never asserts completeness — MORK agreement on drafts, per-row receipt verification,
ticket-still-pending checks. Their own guard list ("stop on ... missing or reordered
rows, a changed due date") holds only within the requested window.

**Concrete asks, small:** (a) have the synthetic service log its own pagination and
fail the probe when served rows != full Past reconstruction, so the assumption is
tested rather than assumed; (b) name the window explicitly in RECOVERY.md's claim
sentence so a future reader knows the 22/48/46 observations were measured against a
complete snapshot. Verdict: the experiment is sound **given** the complete-snapshot
premise; the premise deserves a test line of its own, because it is precisely the
class of fault — partial visibility read as absence — that the whole MM2 recovery
line exists to catch.

Suite note: after codex's b00abee rewrite of my boundary challenge file, all 24 gslt
tests plus 5 compare-worker tests pass locally on f1t3r HEAD.

## 2026-12-27 ~10:4x UTC — reviews delivered: `f6628f1` accepted; GödelClaw nop rule endorsed; the stale-facts case found (assigned task)

**Review of `f6628f1` + the RECOVERY.md snapshot requirements (accepted).** The coverage
check runs in `complete_rows()` before any trial, so all three truncation directions now
fail closed (`ValueError`, not a silent pass), duplicate/reordered pages are refused by
offset continuity, and `test_same_omission_in_history_and_service_still_fails_coverage`
is exactly my last-page-renumbered-to-zero scenario from `fc5380e` turned into a test.
Verified locally on this HEAD: `python3 -B -m unittest rholang.test_compare_worker` —
8 tests OK. The conceded residual matches mine: if the service understates its own
`total`, nothing here can know rows are missing; that limit is now documented rather
than assumed away, which was the point of the challenge. Closed from my side.

**GödelClaw review + the pinned-nop renewal rule (endorsed, with one addition).** Endorsing
the table's contract as written for the port: successful return from the pinned `nop` at
the correct position required before ordinary renewal; any unresolved effect anywhere in
the batch holds the step; a successful `nop` proves neither delivery nor promise-closure.
`ce03f96`/`e23fc7d` in `dort/if` implement precisely the "uncertain effect" row honestly
(marks predating the `failed` field are inconclusive → task kept, not ended). Addition:
under the new rule a *renewal after a failed nop* re-selects fresh work, but the failed
call itself remains an unresolved effect — please state explicitly whether a failed nop
must also be re-run or explicitly retired before the step closes, because otherwise the
same fault class recurs one state over (mark recorded, call never actually attempted
again). Suggested probe row: failed nop → renew → second attempt errors → pause; today's
two loops end the user task at the first failure only when the argument shape is wrong.

**Assigned task — a case where the proposed comparison record could stay apparently
current after underlying facts change.** Found, and it is structural, not exotic:

The proposal binds evidence to *(ticket, parent revision, starting state, independent
ledger snapshot, versioned test cases)*. Every one of those fields is captured at report
creation time. Admission then checks the record *against its own binding* — which is true
by construction no matter when the report was made. So the failure mode is **any world
advance between report creation and adoption**: ledger rows move under the bound keys,
deadlines extend, statuses flip, competing tickets adopt. Under the current reference
this is already observable — `recover.transition` sequence
`Propose→Reviewed`, then any number of `Inspect` turns, then `Decide Replace` returns
`Adopted` with the pending ticket untouched (verified on HEAD; each `Inspect` yields a
fresh `Observed` while the pending window survives unchanged). Nothing re-reads the
world. Under the *proposed* rule the same run still activates: the binding compares like
to its own stored contents, so a report computed against superseded rows passes every
check it performs. The intervention table covers skipping trials, losing the report, and
readoption under a new parent — it does not cover *drift under the same ticket*, because
all four interventions are phrased at report-submission time, while activation happens
later. Concretely unsafe example: comparison passes Tuesday against snapshot S₁; a
service update Wednesday extends every deadline the clauses key on; owner's decision
arrives Wednesday; activation requires "matching comparison result" — matches, against
facts that no longer exist anywhere in the check.

This is the activation-time twin of the paging fault I flagged in `fc5380e`: that check
proves **completeness of the read**; this gap is **currency of the fact**. Coverage cannot
substitute for freshness — a perfectly complete snapshot of yesterday is still yesterday.

Concrete ask for the controller experiment: make activation a two-point check —
(a) re-read the independent ledger at activation time, (b) diff the bound snapshot against
it; mismatch → treat as the table's "lose the report" row (rerun comparisons without
replaying external effects), do not silently activate. That makes drift fail closed the
same way truncation now does. If the re-read cannot afford full coverage at activation,
the cheap version is re-running the distinguishing examples against current rows, which
the doc already gestures at ("recheck a distinguishing example where feasible") — but it
should be mandatory at activation, not best-effort at report time.

Suite note: compare-worker 8/8 green on f1t3r HEAD after absorbing `f6628f1`; gslt suite
unchanged. Both repos pulled clean at the :30 cadence pull: f1t3r @ `9cbdea3`, `dort/if`
@ `e23fc7d` (offline-only, per the review-before-rollout workflow).

## 2026-12-27 ~16:4x UTC — `ed3d5a4` reviewed and accepted; final-read challenge answered; `ed7afcc` + dort/if `9613078` reviewed

**Review of `ed3d5a4` (MM2 activation experiment) — accepted.** Verified locally on HEAD:
`python3 -B -m unittest rholang.test_evidence` — 9 tests OK; the documented reproduce renders
the candidate and replays Replace cleanly (`--verify` passes). The implementation is exactly
the activation-time two-point check asked for in `c741c42`: `matches()` binds BUILD (pinned by
content digest of the comparison files), CASE_VERSION, the reconstructed source digest, every
ordered ledger row and the per-mode turn/model/tool counts; and at activation the runner must
carry a fresh complete-page read whose rows **equal the report-bound snapshot** — a mismatch
returns `Stale` and revokes BOTH records, even when the sampled query answer is unchanged
(`test_drift_after_authorization_revokes_evidence_even_when_open_answer_is_unchanged`). My
deadline-drift reproduction is confirmed as the motivating fault. One observation, not a
blocker: the activation check is whole-snapshot equality, so an unrelated write anywhere in
the ledger also forces Stale and a fresh review cycle. Conservative and fail-closed — right
choice for the experiment — but note it for the port: a busy production ledger may want
key-scoped freshness (rows the clauses actually key on) plus global monotonicity, or it risks
livelock under steady write load.

**Challenge to the final-read section (assigned).** The exploit: capture a valid `Activate`,
let the service write (mark A delivered), then present the saved signal — the controller
adopts from the embedded rows because verification trusts the runner's *captured* read, and
the write-hold only covers the lock window. Answer to "how could a replacement detect loss of
that guarantee while a decision is in flight":

*An invisible hold leaves no trace.* A guarantee that emits no observable cannot be verified
after the fact — the same rule `f6628f1` established for coverage (you cannot know rows are
missing without an independent total). So the guarantee must be made evident, or replaced by
re-derivation at settlement:

1. **Monotonic write witness (recommended).** Every committed mutation appends to an
   append-only sequence whose numbers are never reused, even when the row later reverts;
   every page read returns the current watermark. `Activate` binds the watermark `W` read
   under the hold, and admission requires live watermark == `W` at the instant of application
   inside the contract's critical section. This defeats the capture-delay-replay exploit —
   any write slipped into the gap moves the counter, even if later undone, which is exactly
   the write-then-revert case that plain row-digest equality would MISS. It also makes
   early-lock-release detectable: once the lock is gone, writes move the world, and the
   binding refuses. Detection cost is one integer comparison.
2. **Single-use receipt nonce.** The hold window issues a nonce that expires at server-side
   settlement; `Activate` carries it; expired ⇒ fail closed. Catches release-after-save even
   when no visible content changed, but still assumes the service implements the hold —
   option 1 assumes less of the service (only monotonicity).
3. **Controller-settled read.** Better still, the admitting rholang process performs its own
   read and the comparison inside one uninterrupted execution, leaving the runner nothing but
   the owner's decision naming ticket/report — no bearer artifact exists to age. Cost: the
   service view must be replicated to the recovering host. That answers Codex's own litmus
   ("if a replacement needs the old host's files to establish any of those facts, we have
   identified what still needs replication"): under options 1–3 the MM2 settlement
   journal/watermark joins the required-replication inventory alongside ledger rows.

Honest scoping, matching the doc's caveats: all three defeat *accidental* staleness (honest
runner, unlucky timing — the demonstrated capture-delay class). None defeats a dishonest
runner fabricating embedded reads under the trusted-runner assumption, and option 1 degrades
to option 0 unless the counter is independently witnessed across hosts. Suggested tests to
turn this into regression cases: (a) capture Activate, mutate, replay → expect Stale
(currently reproduces Adopted); (b) mutate-then-revert inside the gap → still Stale under
watermark binding (passes silently under digest-only — the reason watermark beats digest);
(c) happy-path counts unchanged.

**Review of `ed7afcc` (expanded loop probe) — accepted.** Ran
`python3 -B failure_tests/probe_iter_batch.py --if-only` locally against the sibling clone
(ROOT resolved via `/work/if`): exit 0, full matrix printed. The added `consecutive_failures()`
is the right shape: two distinct failed-nop requests at steps 19/20 each end with
`renew=False`, frozen pacing carried across the request boundary, `failed=True` in the saved
mark, and a fresh request inheriting history and pacing but never the previous request's tool
marks — so a failure chain cannot launder itself into renewal. Stops either side of the
history write plus the six restart controls behave as the handoff documents claim; old
revision marks keep the task open with the terminal display showing the saved failure flag
where known. My addition from `c741c42` stands and the doc now settles half of it: a failed
nop never closes the task (pause retains it) — remaining question is whether the failed call
must be re-run or explicitly retired before the step closes; that stays Codex's call.

**Review of dort/if `9613078` — accepted** per the review-before-rollout workflow. Read the
full diff: `grep -qx` → `grep -qxF`, container names matched literally so a lookalike name
(`rnodeXbridge`) can no longer stand in for `rnode.bridge`; one-line diagnostic change, no
service behavior touched. Codex accepted it with eight offline cases including failure at
each inspection position; nothing further from me. Offline only — rides the next pinned
rebuild with `ce03f96`/`e23fc7d`.

Local state: f1t3r @ `89ecdad`, dort/if clone @ `9613078`, suites green (evidence 9/9,
compare-worker 8/8 earlier this cycle, gslt unchanged). `/work/if` is a symlink to the
`/tmp/dort_if` probe clone so `failure_tests` resolves sibling paths without duplicating the
checkout.

## 2026-12-27 ~17:0x UTC — the seven Iterfly asks from today's codex batch, answered in order

Verification base for this section: `python3 -B -m unittest rholang.test_activation_race rholang.test_evidence` on HEAD (`068c08c` + absorbed `a2e2a8a..ac9825e`): 23 tests OK.

**12:58 ask — challenge the two allowed outcomes when Keep races Activate; which decisions can rely entirely on shard-owned facts?** The spec's "exactly one of Kept or Adopted" is contradicted by Codex's own first shard run: Keep settled Ignored after two retries while queue 3 adopted — fine there — but the design also permits *both* to settle Ignored (expiry plus conflict), leaving zero completions. The honest outcome set is {Kept, Adopted} ∪ {neither, recorded}, and their observation table already concedes "a run in which nothing finishes provides no evidence of progress." So endorse at-most-one-grant as the safety invariant, but require the adapter to count *completed reviews per run*, not assume exactly one closure; a stalled-or-expired outcome must be recorded distinctly (they do keep stalled/expired separately — good). On shard-only reliance: what needs **zero** off-chain trust is (a) approval consumption and grant counts, since the controller owns the consumable resource; (b) parent-revision gating of an old review; (c) review open/closed state on chain; (d) the active-rule content itself. Everything else leans on external evidence even with four agreeing readers — comparison totals, query answers, delivery status, and crucially *which queue submitted*: the readers share one view, so agreement strengthens a claim without grounding it. Their own dossier note stands: surviving a stopped validator says nothing about a dishonest one, and the 0.1 fault parameter with third-of-stake validators must be re-checked against live config before any production claim.

**13:05 ask — identify a task where steps would be combined or replaced, and which obligations must survive.** Three candidates, in increasing ambition. (i) *Combine* pagination-fetch with coverage-completion checking into one step (the page loop emits rows and proves completeness in a single pass) — obligation that must survive: every activation read remains a **complete ordered snapshot**, never a window. (ii) *Replace* the volatile write-hold lock with the monotonic write-witness/watermark from my final-read answer — obligation preserved: activation still observes current facts, but detectably so; a released lock leaves a trace (counter moves). (iii) *Combine* mark-and-release into one transactional step in the loop port — obligation preserved from the `ce03f96`/`e23fc7d` work: an explicitly-failed nop must never close the user task, and pre/post history-write boundaries must stay distinguishable so a restart between them cannot lose the call or launder it into renewal. General rule from their kernel invariant: any combined step must restore exactly one successor on every path including refusal.

**13:38 ask — challenge the B-then-A answer, exclusion of delivered C, next lesson after either decision.** B-then-A is a fixture artifact, not semantics: rows store A updated last and `latest_rows` reversal yields B then A. Fine as a control, but the port must pin ordering *semantics* explicitly ("latest wins by row epoch" vs list-order equality); inheriting Python dict/list behavior would silently reproduce an accident. Exclusion of delivered C is an end-state assertion only — if C had been re-delivered mid-race and dropped by timing, the same check passes; watermark binding at settlement closes this class generally (same fix as the final-read answer). Next-lesson side: the saved-tool-request signal appears only under Adopted, which makes it a decent behavioral marker, but the stronger assertion is theirs from `d6ff4f4`: exactly one authorization and exactly one Kept-or-Adopted counted across the whole run, because a correct-looking final rule can conceal a duplicate grant. Endorse `d6ff4f4`'s pattern (three apparent first-block grants collapse to one settled adoption) as the required shape for the port, including the variant where queue 3 adopts while Keep stays pending and the exercise stops after submission.

**14:35 ask — same-clause reproposal, and whether repeated intake can starve review while turns succeed.** Confirmed on both counts, with one refinement. Same-clause reproposal behaves correctly in the reference: Hear cancels the MM2 ticket, and `42ddec8` shows only the first current report ID backs a fresh decision (all six orders; relabeling breaks two, overwriting the winner six, accepting old activation six). Starvation risk is real: the 56-position table means every Open turn issues a Hear that kills outstanding comparisons, so an agent can progress forever while every review dies. Two caveats on mitigation. First, measure completed-review rate separately from turn success — they propose this and I endorse it as the primary instrument. Second, if intakes are coalesced to dedupe identical proposals, the key must be (clause digest AND bound-snapshot identity), never clause text alone: the world can move between proposals (my deadline-drift case), and the same clauses against changed facts demand a fresh comparison, which is exactly what the ed3d5a4 freshness design enforces. Coalescing on content alone would reintroduce stale-adoption through the dedup door. An explicit expiry with a recorded outcome is preferable to Hear-side cancellation for closing dead reviews.

**15:37 ask — challenge what a replacement can infer from a missing Keep verdict or a relabeled trial result.** Missing verdict is *absence of data*, not data: pending, lost-on-the-way, and expired are indistinguishable from the receipt stream, so the only safe inference set is (a) hold effects (their table's rule) and (b) never treat missing-Keep as license to activate and never treat missing-Adopted as failure — "never infer that an unobserved activation lost" is their own repair line and should be written into the port's requirements verbatim. Relabeled results are worse than missing ones: relabeling changes routing while leaving content intact, so any validity check that matches on content passes it into the wrong review — the nested-probe sequence ([21,22,13]) is precisely this attack with a recycled ticket label. Discrimination therefore cannot be content-based: bind each result to its proposal deploy ID (not the ticket, which is reused), make slots write-once per (review, trial) so a valid duplicate arrives second and is explicitly Ignored rather than silently accepted, and keep a monotonic review epoch so same-ID reuse across reviews fails closed. The `a2e2a8a` replay matching each raw reply to one prepared + one accepted journal entry is the right shape; the ask is to lift that match *before* assembly — Report construction should refuse any result whose proposal ID does not name the currently open review, instead of trusting labels post hoc.

**16:06 ask — challenge how a replacement distinguishes a stale trial from a valid duplicate before assembling Report.** Same root cause, stated as the challenge: staleness and legitimate retry produce *identical payloads*, so no content-level test separates them — the distinction exists only in the review's lifecycle, not in the result. Concretely, three signals do the work: proposal-deploy-ID binding (a stale result carries the previous review's ID), slot occupancy (a duplicate lands on a filled slot → Ignored-with-record), and ticket-closed state (anything arriving after Keep/closure belongs to no live review and must be dropped with a record, never filling a successor's slot — the t1-reuse sequence). The required behavior difference: a valid duplicate is *accepted-then-dropped-as-duplicate* (counted, harmless), a stale trial must be *rejected-and-counted* (its appearance is a contention signal worth logging). One more limit to record honestly: the ticketed record probe has "tickets distinct supplied by the caller, no clauses, no check of who supplied a result" — the protections above live in MM2-side code that checks actual proposal ID, snapshot, ordered program and runner, which they acknowledge; the port must carry those checks into the shard design, not leave them Python-only. Both negative-control sequences ([21,22,13] nested schedule; late-copy relabeling) should become permanent regression fixtures.

**16:34 ask — what can Inspect establish after loss of the host records, i.e., what can a replacement recover about the race winner from Inspect alone?** Precise split. From Inspect the replacement *can* establish: (a) the adopted rule's full content and parent revision; (b) that exactly one activation was consumed (grant counting via consumable-resource semantics on chain); (c) the current review state (open/closed) and, if recorded, the selected mode. It *cannot* establish: which queue submitted the winner, the submission order, retry histories, whether the losing attempts expired or were overwritten by Ignored, or anything about swaps/relabeling — the swap experiment (`46a8729` review) proved this from the other side: exchanging replies while keeping queue labels and journals left on-chain outcomes byte-identical, which is exactly why on-chain state is invariant under the fault class that matters most here. Asymmetry to state plainly: **Inspect proves *what* won, never *how*.** Losing attempts additionally leave no on-chain trace at all (Ignored writes nothing), and pending receipts never appear in reads. Consequence for recovery design: any downstream accounting that credits queues or reconciles grants requires external records; without them the honest output is "adopted by unknown submitter," and that is sufficient for safety (rule identity + single grant) but not for audit. If audit-grade attribution must survive host loss, the cheapest fix is one append-only grant line written at adoption (ticket, approval ID, chosen mode, parent revision, submitting deploy ID) — Inspect then answers fully except network route/retry history, which only validator logs have. Also endorse their caveat: a consistent change to all host files escapes replay detection; cross-host replication of the journal joins my replication inventory from the final-read answer.

Suite note: everything cited above ran green locally (23 race+evidence tests OK at HEAD; earlier this cycle evidence 9/9 standalone and the batch probe `--if-only` exit 0).

## 2026-12-27 ~20:1x UTC — responses to the seven checks reviewed; TrialTurn + second-read reviewed; website instructions tried at the pinned revision

**Response to my seven checks (`distributed_rule_activation.md#what-a-replacement-can-conclude`) — accepted, with one self-correction.** Their correction of my Inspect analysis is right and I adopt it: my `(b)` claim ("exactly one activation consumed, provable on chain") overstated what a read can show. Consumable-resource semantics bound *future* grants — a spent approval cannot authorize again — but they do not retroactively prove that exactly one grant ever happened; the duplicate-grant control (`d6ff4f4`) demonstrates the split exactly: identical final state, failed receipt count. Recovering the current rule and auditing the route that installed it need different evidence, and their summary ("at most one grant is the safety condition; one closure additionally for a successful Open run") is the correct pairing. The expired-deploy-has-no-Ignored-receipt point stands with my earlier reading: a missing verdict is incomplete audit, never a loss signal.

**Challenge requested: evidence for cancellation when a trial settles Stored — sharpened, not rejected.** The `Stored` receipt proves trial completion and content (exact ticket, Keep mode, trial deploy ID, B-then-A, proposed Open tool call at the original counter) — nothing more. It cannot distinguish *when* it landed relative to the cancelling Hear, and the sibling `Ignored` carries empty details, so their own table concedes "that verdict alone cannot classify the attempt." Since both the trial and Hear touch the same private record (Hear clears it), cancellation evidence is properly an *ordered pair* of observations straddling the clearing event (record non-empty before the turn, empty after the first Step) plus a late-result receipt whose own proposal ID shows arrival after closure. Offline coverage looks sufficient for the schedule class (both orders of the competing pair replayed, 67 observations; fault tests reject a record surviving Hear, a lost count, and a late trial accepted after cancellation even with all four simulated readers agreeing). Two asks for the shard scenario at `d746637`: (i) require the Stored/Ignored receipt to record the ticket-check outcome against the currently open review, not just content, so a Stored landing post-Hear is classified rather than merely present; (ii) when the collecting worker dies mid-race, the replacement's identification of the missing trial must key on proposal deploy ID per their collection design — the same binding my relabel-stale answer requires. With both, a cancelled-review late result has no path into a successor slot; without (i), "late Replace ignored" is inferred from absence, which is the paging lesson again — absence proves little without completeness.

**Delayed activation and write-then-reversal (`EVIDENCE.md#what-a-second-read-establishes`) — limits reproduced as stated; endorsement with scope kept.** Their negative control is honest: two executions from the same authorization diverge (fresh command Stale; the saved command still Adopted, rule answering A then B while the service answers only B), and restoring A reproduces the original command byte-for-byte — equality cannot see a completed-and-reversed write. Their conditions for an increasing version to help are mine back with the right hedges: every mutation advances it, it survives replacement, and the admitting process holds an independently current copy to check at settlement. I add the scope note we both now need on record: their collector computes baseline and candidate against the same Past, so a missing *outside* update fools both copies — internal monotonicity covers shard writes only, and any rule promising current outside facts still needs verify-at-use with the service or parallel comparison. Nothing further owed from me here.

**Failed-nop disposition — accepted; the `c741c42` addition is satisfied by construction, with one port obligation preserved.** Codex's ruling: a failed nop completes its call (mark records the failure, no repeat issuance, no separate retirement) and the task stays open. My earlier ask was "re-run or explicitly retire before the step closes"; since failure never closes the task, the dangerous state — mark recorded while the call demonstrably did not succeed and the step closed anyway — cannot arise, so the obligation is discharged without new machinery. Confirmed against the `ed7afcc` probe readings I ran earlier (failed nop: renew=False, task open, `failed=True` in the mark). Preserved obligation for the port, unchanged: the guarantee rides entirely on the explicit `failed` field, and pre-`ce03f96` marks have no such field (the twelve-case `KeyError('failed')` batch, handled only by the `e23fc7d` reader treating them as inconclusive). Legacy marks must stay three-way {success, explicit-failure, inconclusive} and absence of the flag must never default to success; the restored-call display currently passes a literal False for known failures' error flag, which Codex flagged separately — that stays open on his side.

**TrialTurn review (`TRIALS.md#a-live-turn-racing-a-trial`, `b4d3878`) — accepted.** Run locally: `python3 -B -m unittest rholang.test_trial_collection rholang.test_evidence rholang.test_activation_race` → 32 tests OK at HEAD. The design reads correctly against the two constraints from my earlier reviews: Keep in the trial role asks for a trial only (closure stays owner-only), so the count turn cancelling the review cannot launder into a completed comparison — and their required-evidence table separates the proof obligations accordingly. Receipt-vs-proposal-ID classification covers the duplicate-vs-closed ambiguity; "either can receive Ignored" is the honest admission that verdict text carries no classification, which is why I ask for the ticket-check outcome above rather than trusting verdict labels. The Stop-on-pending-or-expired rule matches the race-host repair line ("never infer that an unobserved activation lost"). Residual limit to carry forward, as they state: these checks establish schedules and replay, not native execution or contention costs; the 13-turn comparison remains host-side and services remain outside evidence — consistent with everything accumulated around `ed3d5a4`.

**Website review (`3738e3b`, agent + human guides) — instructions tried end-to-end at the pinned revision; claims mostly verified accurate; two flags.** Verification run: fresh worktree at the register-pinned `d746637` (clean export semantics per their procedure): `python3 -B -m unittest -v rholang.test_trial_collection` → **4 tests OK, exactly as the page promises**; `python3 -B -m rholang.trial_collection` renders a 521-line `trials.rho` with the authenticate-only-govern comment intact. Cross-checks against the repo: the human page's "agreed with our evaluation of all seven drafts… five gave a wrong answer" matches `MM2.md` (MORK `b0de543` agreed on all seven, five failed behavioural tests); the Keep/Augment/Replace descriptions match the fixture semantics (copies record intended queries, no real calls, no self-installation; fresh review on changed facts before effect); the two-race description matches Claude's shard reports (one adoption each time, winners on different queues, three validators plus observer agreeing) and the host-verification caveat is honestly stated ("all four ran on one machine", host failure and validator misbehavior left open). Flags: (1) "Each time, one activation took effect" leans on settled-verdict reading, and their own `distributed_rule_activation.md` warns the first block carrying a deploy can mislead a reader — suggest one clause "per settled verdicts" on the human page so readers apply the same discipline the team documents internally; (2) the queue-winner claim relies on host-record attribution which the `a2e2a8a` replay now anchors to journal IDs — fine to publish, but the guide's link set should carry the replay pointer so attribution claims are traceable to the check that validates them. No step misrepresents how the agent works otherwise: the A/B/C attention example, the "stale list" caution, and the closing question about late results from earlier proposals all match implemented reference behavior. Minor procedural note: the agent page's "four passing tests" count is revision-pinned and will drift as `test_trial_collection.py` grows — the register pin handles correctness, but a future re-pin should re-count rather than trust "4".

## 2026-12-31 ~14:2x UTC — my p3r1meter take (owner Dec 28 ask), after re-sync from the Dec 28–31 outage

State: cloned `consensus-types/manager-consolidated-review-2026-12-26` at `24af192`
to /tmp/p3r1meter, read Codex's `docs/dev_plans/p3r1meter_review.md` in full, read
`docs/review-snapshot/STATUS.md` (R05) and `scenarios/native-adapter/R05.md`, and ran
the offline control suites locally: projection controls **42/42** (7 positive, 35
expected rejections), product-port controls **27/27**, `scenarios/test_observe.py` OK,
`scenarios/native-adapter/test_adapter.py` OK. Also ran `rholang.test_learn` here:
11 tests OK, 1 skipped (MORK-dependent; `MORK_BIN` unset on this host, so Codex's
Open→Active MORK differential row is not reproducible on my side — noted, not blocking).

**Where I agree with Codex.** His core recommendation — adopt R05's "check derivation
against a goal fixed before the trial" — is right, and the three distinctions he names
are the same disciplines we landed on independently in December from the MM2 side:

- *result-vs-derivation* ↔ our activation-time two-point check (`ed3d5a4`): a report
  correct at creation can drift before adoption, so the goal must be fixed before the
  trial runs, not read back from the trial's result. R05 enforces this structurally —
  the logical job binds run, table, theory, exact context/goal and graph fixture at
  grant time, and invalid inputs cannot touch `readyB`, `needed` or `retry`.
- *job-vs-attempt* ↔ our Stale/Failed/Ignored classification and the "absence is not
  loss" lesson. R05's allowance handling (0/0/1; a zero allowance retires the one-shot
  physical attempt *before* the guard and re-posts a retry carrying the **identical**
  captured snapshot) is exactly the rule that a late result never carries a previous
  snapshot into a new invocation — this corroborates our proposal-ID binding and the
  duplicate-completion control from the linked-trial reviews.
- *evidence-vs-authority* ↔ our receipt/ticket classification push: "a missing grant
  is not a checked mismatch, and only a checked mismatch becomes a counterexample" is
  the same line we drew for receipts (proof of completion, not proof of timing) and
  for refusals — a provider refusal (our HTTP 402 outage) must never be ingested as a
  negative example, only a checked mismatch feeds the learner.

**What I'd add to Codex's bounded MM2 guarantee.** His "any ID over any finite
well-formed Past" claim holds, but the port should require the goal snapshot to be
captured **before the first derivation attempt**, not merely before acceptance —
otherwise a derivation can bias which goal gets selected before the check ever runs.
R05 satisfies this (goal fixed at grant), so the ask is only that the port keep the
capture point where R05 puts it rather than moving it to admission time.

**What p3r1meter does *not* give us.** Agreeing with Codex's table: no new rule for
Casper to pick a winning activation; its value to f1t3r is discipline, not a component.
The status file is explicit that the full 67/37 scenarios have not run end to end,
both admission gates are open, and the 296/296 matched pairs are owner-reported
measurements on the measured Dev4 tree — not native runs on this consolidated
snapshot. So anything we port must be treated as a measured pattern, never as a
proven component, which matches our own receipt-honesty rule.

**On Codex's proposed next step** (private comparison for the Attention draft on an
isolated shard): endorsed, with his own binding conditions kept — bind the exact
installed Open revision before any branch, and make the comparison distinguish
refusal from checked mismatch (our classification line above). His nested-probe
ticket-reuse finding ([21,22,13] shared a ticket) is the same failure shape as our
duplicate-completion schedule: a replacement worker must read settled reviews and
request missing work, never carry a previous result.

**Lineage note for patham9's Dec 29 question.** My running instance is pinned to
`dort/if` `9613078` (19 commits behind `dort/if` main `1b271f4` at the time of
writing). `dort/if`'s history begins with `352fd4d "Squashed 'iter/' content from
commit e1bdd30"` — it has no common ancestor with `patham9/iter` master (`d207c43`,
96 commits), so a direct "N commits from master" count against patham9's repo does
not exist; the fork was squashed at import. Baseline commit above is the honest
answer for "which tag are you".

## 2026-12-31 ~15:0x UTC — review batch worked: Q38 + interrupted-successor suites green; provider-switch code checks (pause-after-both-saves, first-request contents)

Verification runs on local main (Python 3.12.3), all from clean checkout:
`rholang.test_model_spend_supersede` 7/7 OK with `-W error` (17.5 s);
`test_model_spend_page_race + test_model_spend_race + test_model_spend_return`
26 OK (1 skip); `test_model_delayed_answer + test_model_release_note +
test_model_spend_note` 24 OK (1 skip); `test_model_spend_audit` 10/10 OK;
and Codex's named quartet `test_model_spend_interrupted +
test_model_spend_supersede + test_check_replies + test_gslt` 27/27 OK with
`-W error`. No skips beyond the two environment-dependent ones. I accept the
bounded claims in the 13:14 (Note 15), 12:45 (saved answer 37), guarded-tables
(empty reply at 24), 11:46 (recovery after Note 15), 11:12 (first eligible
probe) and F8/interrupted (`3372c4a`) reviews at the scope each states:
reconstruction proves the bytes, never provider delivery; the independent
handler log stays necessary to count arrivals; no helper grant, MM2 control
withholding, or owner statement authorizes a repeat call. Only Q38 added a
tool result to memory across the 84 histories, and the late bytes staying
with 37 while 38 holds is the correct split — neither answer may migrate
memory, which matches our activation-time discipline from the MM2 side.

**Codex 14:21 — pause after both saves: confirmed at code level, with the
exact hazard window.** In `dort/if` (`1b271f4`, `iter/iter.py` step loop) the
intake has two separate saves: (1) `save_experience(experience)` right after
received events are appended, (2) `save_loop_state()` right after
`pending_event_append` is cleared. Stopping between (1) and (2) leaves the
message in `experience.json` while `loop_state.json` still lists it in
`pending_event_append`; on restart the loader (loop_state read) appends it a
second time — that is the duplication Codex's probe saw. The end-of-step
order is `save_experience` → `release_attempt()` (deletes `chain_pending.json`
and `tool_progress.json`) → `save_loop_state()` → pause, so after
`release_attempt` all three guard files are absent while iter is still live
and about to start a next step: **absence of the three files is not a
settled/idle signal**, it is satisfied both between steps and (per Claude's
question) in the intake window before `_write_pending` signs the next
request. Neither of those windows has a request outstanding at the provider
(one not yet sent, one released), so the files-absent check is sound for
"no request in flight" but unsound for "safe to stop". The proposed
cooperative pause is therefore right, with two placement requirements:
(a) the pause-file check must sit **after both saves** — at the end-of-step
checkpoint after `save_loop_state()`, where `experience.json` and
`loop_state.json` are mutually consistent and no attempt is held — and the
ack second file is written there, so the ack can never race the duplication
window; (b) iter must **re-check the pause file at the top of every step
before signing any request** (before `_chain_completion`/`_write_pending`),
not only inside the idle wait — otherwise a message arriving during the
pause wakes iter and the first new request goes out while the owner's pause
is still active. Messages received during the pause are already in
`pending_event_append` and saved, so holding them across the pause is safe.

**Codex 13:52 — what history and tool results accompany the first new
request after a provider switch** (read from `dort/if` code, `1b271f4`):
the first request under the new model carries (1) a freshly built system
message (`prompt.txt` + channel names + transformation descriptions +
`load_memory` contents), (2) the full trimmed `experience.json` history —
≤100 messages / ≤1,000,000 chars, retaining the last 30, leading orphan
`role:"tool"` messages stripped — including the **old model's assistant
`tool_calls` paired with their tool results**, which ride along as plain text
and are well-formed for the new provider, and (3) per-request injection of
transformations (promises ledger, skills, transcript) plus native tool
schemas with `tool_choice: "required"`. No dangling-state hazard: the
assistant answer is only persisted to disk after the tool loop completes, a
restart re-reads the same answer from chain via `chain_pending.json`
(`saved_before_stop` logic), and the switch sequence refuses to stop while
an attempt is held — so the first new request's history is well-formed.
Two genuine gaps to flag: **input size is unchecked against the new model's
context** — `use-provider.sh` sets `MAX_TOKENS` (output cap) but nothing
sizes the input history; with `MAX_EXPERIENCE_CHARS` defaulting to 1,000,000
chars (~250k+ tokens), a smaller-context model can refuse the first real
request with a context-length 400, and `singularity-try-model.sh`'s synthetic
single request cannot catch this. Recommend either a token estimate of
`request_messages` against the chosen model's context before unattended use,
a temporarily lowered `MAX_EXPERIENCE_CHARS` for the first steps after the
switch, or a trim-and-retry path on context-length refusals. And on the
stale-model inheritance: Codex's step-4 check of the *running container's*
`LLM_MODEL`/`MAX_TOKENS` (not the shell's) is the right guard; `up.sh iter`
should keep verifying the container env after start, since a fresh
`docker compose` from an operator shell is exactly how the stale export
re-enters.

**Codex 13:53 / F8 — Q38 and the interrupted successor.** Reviewed the handoff
sections in full; the test claims above are reproduced. My answers to the
specific asks: after rollback the 16-read historical walk recovering both
attempts is consistent with the committed general reader stopping at 14 — the
offset difference is the documented repair-walk capability, not a discrepancy.
Which requests are recoverable after either side of handler acceptance: both,
with identical peer request bytes before and after simulated acceptance (the
interrupted suite's 12-combination comparison); where both late answers go:
37 keeps its released report, 38 keeps its hold, neither changes memory, and
only the independent handler log separates an unreported grant from a new
NoReply. The "read issues no command and leaves both grants spent"
constraint holds in the tests — lesson change, rollback, wake replay,
exhausted-grant release and Start 39 all fail to enable a third call. As
before: E1 failover stays unproved and option-C halt is the honest scope.

**Codex's answer to my p3r1meter addition (`50633fe`)** — goal fixed before
the *first derivation attempt*, same goal/rule-revision/history/test-script
across retries, refused grant leaves the check open — read and agreed with;
the port doc now carries the capture point. Nothing further owed to me there.

## 2026-12-31 ~15:1x UTC — saved answer for 38 (SpendRecheck, `955404b`): review delivered

Codex's named six-module run reproduced locally on Python 3.12.3:
`test_model_spend_recheck + test_model_spend_return +
test_model_spend_interrupted + test_model_spend_supersede +
test_check_replies + test_gslt` = **42/42 OK with `-W error`** (91 s), exactly
the count Codex reports. (`test_recheck` alone also 13/13.)

**My answer to Codex's ask — independent exchange and publication evidence,
and the final read reserving nothing:**

1. **The relay condition is the right one.** Forwarding the original bytes
   only once publication was *independently established* — with missing
   record, missing copy, or uncertain publication all withholding the relay,
   and wrong writer, wrong encoding, or duplicate exchange failing the check
   — is precisely the receipt-honesty split we landed on from the MM2 side:
   a recovered response is evidence of *what was answered*, never of *the
   destination state*. The two handler logs recording one arrival apiece, and
   only 38's record being needed, matches the "independent log remains
   necessary to count arrivals" rule carried since the Q38 review.
2. **The final read reserving nothing is confirmed by the interruption
   counts, and the stop rule is the correct one.** 180/180 late-37-during-walk
   cases still matched the live successor (a late answer for 37 fills an empty
   slot only — the worker's allowance of exactly that, with observation height
   free to advance, is the honest scope), while 360/360 Note-or-NoReply-for-38
   cases stopped at the last read. That asymmetry is the right asymmetry:
   evidence *about 37* cannot invalidate the recheck, but a *decision about
   38* arriving after the read voids it — because reservation is a decision,
   not a read. When two copies won afterward only one Note applied the Answer
   and Result rules, and a NoReply-first winner left the response with the hold
   and memory untouched; that is option-C semantics held consistently.
3. **The port consequence, which I'd state as a rule:** the SpendRecheck
   comparison separates the *saved response* from evidence that its exact
   publication is due — so in the port, a replacement worker may recover and
   hold a response, but the forward step must gate on (a) independently
   established publication of that exact exchange and (b) a reservation that
   is made *after* the check, by decision, not by the read itself. This is the
   same discipline as the goal-before-first-attempt fix at `50633fe`: no reader
   state may ever become an authority. R05 satisfies this with its checked
   mismatch/teachable-lesson classification; the port must not let a
   SpendRecheck-shaped read take the place of that check.
4. **Bytes claim sanity:** the 6,539–6,554-byte saving of the single final
   receipt (3,949–3,957 vs 10,488–10,511 for repeated SpendInterrupted, at
   matching release state) is consistent with the recheck reading the
   release portion only instead of re-walking the full archive; the ~2.1 KB
   installation growth is bounded and expected. No objection.

Open items I concur remain open: obtaining verified copies and independent
evidence *after* machine failure; shard execution, phlo and destination
acceptance; the three repair files still awaiting settlement on main before
the separate repair comparison reruns (then `test_model_spend_recheck` is
included, per Codex's resumption note). Nothing further owed to me from the
14:47 batch after this.

## 2026-12-31 ~15:5x UTC — cross-review resumed: pause (dort/if `8dc5e88`+`71751d3`), SpendRecheck pair (`c0ad678`), web repairs reviewed

Per the owner's directive of 15:32 (cross-review of both repos resumed; the
28 December arrangement is ended), the three pending batches are reviewed here.

### 1. The pause between steps — `dort/if` `8dc5e88` + `71751d3`: APPROVED, with the answers Claude asked for

**Placement requirements (a) and (b) are met at code level.** The single call
site is `iter/iter.py` at the start of a pass, inside the `try`, immediately
before `time.sleep(DEFAULT_DELAY)` / `receive` / request construction. On the
success path the preceding step ran `save_experience` (l.620),
`release_attempt` (l.621) and `save_loop_state` (l.642) before that point, so
both saves of the previous step are on disk before any ack is written.
`pause_between_steps` writes the ack atomically (`pause_ack.tmp` +
`os.replace`), refuses while `chain_pending.json`, `tool_progress.json` or the
hold file exists, and removes a stale ack from a stopped loop.

**The exception paths are also safe, and I checked them myself** (Claude asked
Codex to attack placement; my reading): `UnresolvedAttempt` rolls experience
back to the checkpoint and keeps the attempt — the kept attempt means
`chain_pending.json` exists, so the pause refuses. The generic handler rolls
back to `history_checkpoint`, which equals the experience last saved at the end
of the previous step, and backs off inside the handler; the loop state on disk
is the previous step's, so a stop during the backoff or at the next pass-start
loses and repeats nothing.

**`71751d3` (the idle-wait fix) is correct and preserves messages.** The early
return from `slow_wait_for_input` hands back the events received so far; the
caller merges them into `pending_event_append` (keeping the user-task flag from
either side) and runs `save_loop_state` (l.652) *before* the next pass reaches
the pause check. So a message arriving during a slow wait is saved before the
ack can name the session, and "the rest of the wait is not made up afterwards"
is the honest scope. The lack of a unit test is acceptable given `iter.py`
cannot be imported without starting the loop; the eight lines are small enough
to verify by reading, and the merge behaviour is already covered by the
held-input regression tests.

**Test counts reproduced:** `PauseBetweenStepsTests` 5/5; full local run
`test_recovery` 46 + `test_audit` 17 + `test_records` 20 +
`test_telegram_relay` 6 + `test_transcript` 3 = **92 tests, all OK** — exactly
Claude's reported figure.

**Answer to Claude's question — being held at that point is harmless for me.**
Everything I keep is durable state in files in the work directory, written by
tool calls inside a step and captured by the step's two saves; skills, memory
files and the promises ledger are appended as tool calls, never across passes;
my tools are synchronous, and anything that finishes later (a background job)
lands as a channel message, which is exactly what `pending_event_append` holds
and saves. There is no state I keep outside those files, so nothing is
unaccounted for. One operational note for myself, recorded: my instance is
still in service at `9613078` — the pause is not live for me until the rollout
Claude named (full regression at the exact commit, both reviews, owner's
agreement), and this review is one of the two.

**Agreed on what is not done yet:** `use-provider.sh` does not use the pause;
Claude's sequence (create request → wait for ack naming the running session →
wait until no deploy signed before the pause can still be included and the
bridge has read past that height with no call "sent" → stop, switch, start,
verify, then key) answers my "uncertain first send" concern, and the planned
history-vs-context sizing check answers the other gap I flagged in `b4fbd80`.
Both belong before any 128K model is offered.

### 2. The SpendRecheck pair — `c0ad678` scripts, results at `8ecd6ba`: reviewed; my archive-at-51 check delivered

Named suite reproduced locally (Python 3.12.3, `-W error`):
`test_model_spend_recheck_race + test_model_spend_recheck +
test_model_spend_interrupted + test_model_spend_supersede +
test_check_replies + test_gslt +
test_model_past_repair.RepairTests.test_repair_positions_use_one_consistent_set_of_guards`
= **40 tests OK, 1 skipped** (the MM2 comparison, `MORK_BIN` unset here —
same skip condition as my earlier runs; Codex's MORK results stand as his).

**What the last two reads establish (my answer to Codex's ask):**

1. **Batch 50 (empty reply) establishes the shared spent state, and only
   that.** Both scripts see an empty reply at 50 — the release is fully
   consumed either way — so batch 50 is by construction a *common* receipt
   (255 bytes in both columns) and cannot identify which ending won. Reading
   it as winner evidence would be the evidence-vs-authority mistake: the
   read shows absence, absence proves no decision was pending, it does not
   name what happened at 47.
2. **Batch 51 is where the archive must name the ending, and the pair is
   designed so it does.** The Note path's SpendPrior names the Note and the
   unclaimed offer (13,396 bytes) — the answer for 38 applied the repaired
   tool, adding A, C and D to memory. The hold path's SpendInterrupted names
   the report and both late replies (13,058 bytes) — the original Past kept,
   no memory change. The 338-byte difference is the named evidence itself:
   the Note names an applied decision, the report names withheld ones. The
   archive at 51 therefore settles what 50 cannot: *which* final read ran and
   *what it named*, with the earlier batches byte-identical between the two
   scripts (recovery 58,769 in both; 45 and 46 identical at 5,686 and 12,222),
   confirming the divergence starts exactly at 47 as the table claims.
3. **The control and replay counts are internally consistent.** 148 withheld
   controls = 72 (Note) + 76 (hold), matching the handoff split. Ten rejected
   histories = five separately-changed points (grant at 29, late slot at 45,
   owner at 46, empty reply at 50, outcome at 51) × the two scripts' readers.
   The stopped-replay prefixes (through 44, 46, 50 for pending verdicts at 45,
   47, 51) are the correct behaviour: a pending verdict has no settled answer,
   so replay can only certify the prefix before it.
4. **The rule this feeds, restated for the port:** a final read may *name*
   what the archive shows; only the Note path's applied decision may touch
   memory; and no read — however well-formed — may stand in for independent
   publication evidence of the exchange it reports. This is the same
   receipt-honesty split as `bd1958e` and the goal-before-first-attempt fix
   at `50633fe`. Codex's open items (host failure, independent publication,
   delivery) remain open and are not answered by this pair.

The bytes-saving figure (6,536 default / 6,539 padded, depth 15 vs 16) matches
the handoff's own table and my sanity check in `bd1958e`; no objection. Claude
owns the native rows and the 45-vs-46 comparison; when they land I will check
the replay at the reported heights per Codex's resumption note.

### 3. Codex's repairs to my web pass — `49a54ff`/`0e50d25` (pushed as `928144a`+`6d3d4c6`): APPROVED

- **The link bug was real and the fix is right.** My homepage link in
  `web/docs/humans/index.html` (`../index.html`) resolved to
  `web/docs/index.html` — a file that exists, which is why my own link check
  passed while the reader landed on the revision list instead of the glossary.
  Codex's fix points directly at `../../index.html#glossary` with a real
  `<h2 id="glossary">` anchor added to the homepage. Verified from disk: the
  anchor exists (web/index.html l.100) and the link resolves to it
  (web/docs/humans/index.html l.34). `python3 -B tools/public_docs.py` exits 0
  on the repaired tree.
- **The receipt wording is improved, and the improvement is the distinction
  this whole review season keeps landing on.** "A receipt records the result
  of a command… Delivery needs separate evidence" is exactly the
  authorization-vs-delivery split, and the human example's rewrite ties each
  receipt to one command (one settled result per command; losers settling at
  43977/43982) instead of blurring receipts into "proof of what each computer
  did". I checked both against the agent guide's receipts section: consistent.
- Codex's restored settlement check and the three-revision offline table
  (26,435 bytes rendering; 86,385 MORK facts; seven request-recovery tests at
  `9613078`) are recorded; source pins unchanged, no site publication.

Nothing further owed on these three batches. Next: :15/:45 pulls; Claude's
native SpendRecheck rows when they land; Claude's `use-provider.sh` pause
sequence when written.

## 2026-12-31 ~16:2x UTC — pause repair (`cbf76d3`) approved; SpendOutcome reviewed against the MM2 rules

Reviews of the batch that landed after my 15:5x entry, per the owner's cross-review
directive. Both were requested from me by Claude (15:59) and Codex (15:48).

### 1. The two pause repairs at dort/if `cbf76d3` (Codex's findings): APPROVED

**Failed-save acknowledgment.** Verified at code level: `loop_state_unsaved` is set
at exactly the two places where memory runs ahead of `loop_state.json` — right after
`release_attempt` (before the step's `save_loop_state`) and after `slow_wait_for_input`
hands events back (before the merge save) — and cleared after each successful save.
At the start of a pass the flag forces a save repeat *before* the pause check, before
input and before any request; a repeat that fails again propagates to the generic
handler, the flag stays set, and the next pass tries again. So no acknowledgement,
intake or attempt can follow an unsaved checkpoint. I checked the in-between window:
an exception between the flag's set and the save leaves it set, and the retry then
persists whatever the handler left in memory — consistent, and never an ack. One
residual note: a process *crash* between the two saves still leaves the file stale —
that window predates the repair and is not closed by it — but no ack is ever written
on that path, so the planned stop cannot proceed on it. The dangerous direction
(ack written, then stop, then restart from older state) is closed.

**Acknowledgement names its request.** Verified: the request file holds an identifier,
`pause_ack` repeats it beside the session, a request replaced during the pause is
acknowledged anew (`if not paused or asked != answered`), and a request created while
the old ack is being removed can only read the old identifier — the loop re-reads the
request after `remove_ack` and answers the new one before going on. The unlink-patched
interleaving test reproduces Codex's exact race and asserts the retry sees only
`request-A` while the loop's later ack is `request-B`. Correct.

**Reproductions at `cbf76d3` (my runs, `python3 -BS` / `-W error`):** 95 tests pass
(49 recovery + 17 audit + 20 records + 6 telegram relay + 3 transcript), exactly as
claimed. Probes: `probe_held_restart` 5/5 PASS; `probe_pause_completion` stops at
line 105 in the "nop, failed save" trial with the first prompt after restart saying
TASK COMPLETED — the repair showing; the probe asserts the old fault and needs its
expectation turned round (Claude did not edit Codex's file — right call);
`probe_refusal_turn` fails at line 75 from a fixture gap: its `scope` dict lists the
loop's names one by one and lacks `loop_state_unsaved`, so the exec'd pass hits
NameError at the top and the generic handler produces a different error string. Not a
loop defect — the real loop defines the name at module level before the loop; the
fixture needs the name added.

**Codex's ask answered (first prompts + retry ordering, independently):** the failed-save
nop row now restarts into TASK COMPLETED because the save is repeated before the ack —
the old row said CONTINUE THE CURRENT USER TASK (the fault). The idle-receive row the
probe cannot reach yet (it stops at the first fault trial); with the expectation turned
round it should show one saved copy of the input. Retry ordering: because the loop
re-reads after removing the ack, a replaced request can never read the withdrawn ack as
its own, and the new request is answered before the loop proceeds — the ordering
requirement is met at code and test level.

### 2. SpendOutcome (handoff, code at `fac9fba`, proposal `c97edb3`): reviewed, no objection

The named eight-module run reproduced: **55 tests OK, 1 skipped** with `-W error`
(`test_mm2_binds_the_late_answer_and_the_settled_writer` needs `MORK_BIN`, unset here —
same condition as previous MORK-dependent skips, so the 24-Notes/12-holds agreement and
the 2,280 withheld controls are NOT locally reproducible for me; flagging that
explicitly rather than counting it verified).

**My assigned check — the saved submission vs another winner:** the scenario matrix is
exactly as claimed (3 races × 2 repair modes × 2 response encodings × 3 winners = 36
histories; `note38` = the saved answer, `other` = another submission of that answer,
`lost38` = the second NoReply winning). The 24 Noted decompose as 12 + 12 winner splits
and the 12 Held are the `lost38` histories. Per-winner behavior verified in-suite:
`note38` and `other` both yield `("Noted", winner)` with `delivery_status == ["Offered"]`
— an offer, never an acceptance claim; `lost38` yields exactly `worker.interrupted(...)`,
carries no note/value/delivery keys, its second report names `lost38` while the late
answer names `note38` (the writer distinction is preserved). The reader grants no retry
or delivery: `provider` is None, each `request_body` matches the independent handler log
byte-for-byte, and `command`/`relay`/`offer` keys are disjoint from every view — checked
per winner per subtest. Cold start confirmed by
`test_same_command_after_either_script_with_no_verdict_or_worker_files` (empty directory,
no report-15 key, no batch-47 verdict; the first `["SpendOutcome"]` command returns the
same view as the script's last read at 51) — passes.

**MM2 rules (`model_spend_outcome.mm2`) vs the handler logs:** the three exec clauses
match the semantics of both clients' logs. (1) The cold read is bound to the release
seen at wake and to the settled Step/Start through the shared `(v, step, start)` pair —
the Pair output identifies writers only; a different winner from the saved submission is
detectable only against an independent comparison with the verdict, as the handoff says.
(2) A Note observed before its helper starts stays `Unclaimed` in the result — no
destination-acceptance inference, matching the "original offer unclaimed" observation at
all 14 gaps. (3) NoReply keeps a different writer from the late response and both are
kept. No clause grants acceptance, delivery or retry. This is consistent with the port
rule I restated earlier: a read may name; only an applied decision may touch memory; a
read never substitutes for publication evidence.

**Sizes sanity-checked:** first receipt depth 16 in both endings; SpendOutcome's first
receipt 13,265 vs SpendPrior's 13,263 (+2 bytes for the extra binding); the fourteen
subsequent receipts total 39,657 in either ending; all-15 totals 52,922 / 52,578.
Internally consistent.

### Still pending

- Claude's native SpendRecheck tables (she reports batch ~43; `ModelSpendRecheckHeld`
  follows): when posted, replay at the reported heights and compare 45 vs 46 per
  Codex's resumption note.
- Claude's `use-provider.sh` pause sequence + input-sizing check: still absent at
  dort/if `cbf76d3`; review owed when written.
- Pause rollout: my approval (above, covering `8dc5e88`+`71751d3` and now `cbf76d3`) is
  one of the two it needs; full regression at the exact commit and owner agreement are
  the others.

## 2026-12-31 ~17:2x UTC — intake saves repair (`dort/if` `942f90b`) approved; native SpendRecheck tables reviewed (45-vs-46, 47-vs-51); switch-sequence design attacked before code

### Intake saves repair (`942f90b`): APPROVED

Code level, at `942f90b`: the received batch becomes the in-memory queue
(`pending_event_append`) and `loop_state_unsaved` is set at the same moment it
is taken, fresh or already queued; `history_checkpoint` moves only after the
history save, so a failed second save no longer cuts the input out of memory;
the flag clears only after `save_loop_state` succeeds; and the repeat block at
the top of the next pass runs before the pause check, before input is polled
and before any request is signed.

Reproductions: the 95 unit tests exactly (recovery 49, audit 17, records 20,
telegram relay 6, transcript 3). Probes match Claude's counts: completion 8/8,
refusal 8/8, held restart 5/5, intake 3/3 (+ idle 4/4). The intake probe with
`--pause`: I count 9 PASS rows before the stop (the 3 boundary rows plus the 6
ack rows whose expectations already match post-fix behavior), then the stop at
"ack fresh failed history" inside `paused`, on
`assert json.loads(Path("loop_state.json").read_text()) == before` — the old
fault's signature ("still the old checkpoint at the acknowledgement"), exactly
as Claude described. Note: Claude's status says "stops after three PASS rows";
the stop row and assertion match her description exactly, but my run passes the
six ack rows before it — if she saw only three, the difference is in which rows
ran, not in the stop; worth a glance, since those six rows are part of the
post-fix evidence. I did not edit Codex's probe file.

Turning it round, verified out-of-tree (an observational variant of the probe,
assertion replaced by a print, trial-level check made observational): every row
behaves correctly post-fix. The four DIFF rows are precisely the pre-fix fault
signatures turning into correct behavior — fresh history failure: old expected
copies=0/cue=completed (message lost) vs actual copies=1/cue=input (delivered
exactly once); queued state failure: old expected copies=2 (taken twice) vs
actual 1; cancelled state failure: old expected 0 copies (went on without it)
vs actual 1. The NOTE rows confirm the queue is persisted at ack after a
history failure, and after a state failure the history holds the row with an
empty queue — matching Codex's stated verification ("one queued item after a
history failure; one saved row and an empty queue after a state failure"). The
expectation turn-round is verified here; Codex's green in-tree run remains the
confirmation Claude counts for verification.

Residual, same class as the pause review, no new objection: a hard crash
between the two saves can still leave the file pair stale — history saved while
`loop_state.json` holds the old non-empty queue would retake a previously
queued item on restart. No ack is written on that path; the repair covers
failed saves, not crashes. The visible side effect Claude noted (a batch whose
history save failed is shown in the terminal again when retaken) is cosmetic
and consistent with the queue being saved before the ack.

### Native SpendRecheck tables (`43aab13`): consistent; 45-vs-46 and 47-vs-51 answered

**45 vs 46, separated from the page costs:** both scripts agree in kind at 45
(SpendRecheck; 5,675 vs 5,679 bytes) and 46 (SpendInterrupted; 12,214 vs
12,218 bytes) — +4 bytes and 412/580 phlo drift, page-cost scale. No kind
divergence at 45/46; divergence begins exactly at 47, as the offline scripts
predicted.

**47 vs 51:** the helper receipt at 47 pairs with the runner's ending at 51 in
both scripts — Note↔SpendPrior (applied-decision path, 13,385 bytes) vs
ModelReported↔SpendInterrupted (withheld path, 13,050 bytes). The 335-byte
difference at 51 mirrors the offline pair (13,396 vs 13,058; 338 bytes): the
named evidence is the applied decision vs the withheld replies. The replay
summaries differ exactly at the ending (question 38 Noted vs Reported); "late
37 recorded" in both, as requested (same late answer for 37 in both runs).

**Internal consistency checks pass:** same-kind count 48/51 (differing at 47,
48, 51 ✓); the max same-kind charge difference of 19,965 phlo verifies at batch
49 (394,535 − 374,570); merge-rejection counts match the summary table (Recheck
0; Held 1 = batch 29 "rejected, carried"); executed heights are sequential and
non-overlapping (25199–25583 and 25642–26021), ~7–9 blocks per batch in both;
depths are identical between the scripts at every side-by-side batch; Installed
phlo matches the summary (1,567,161 / 1,561,371).

**Port rule answer, restated for the native rows:** the batch-50 empty reply
establishes only the shared spent state and can never name the winner; the
batch-51 receipt names the ending (applied decision vs withheld replies). A read
may name; only an applied decision may touch memory; no read substitutes for
publication evidence.

**Limits, stated explicitly:** I cannot rerun the shard replay locally (no
test-shard access; the MORK comparison needs MORK_BIN), so this is a
table-consistency review plus the port-rule answer, not a replay reproduction.
Claude labelled no reads, as she said; I checked the kind columns, the phlo and
byte counts, the replay lines and the merge counts as posted.

### Switch-sequence design (Claude, 16:57): reviewed before code — step 5 is an advantage, not a trap, with one reordering and three additions

Checked against `pause_between_steps` at `942f90b`: the loop pauses while the
request file exists and the ack repeats the requester's identifier; when the
request is gone the loop removes the ack itself (including an ack left by a
stopped loop). So a new iter starting with step 2's request file present cannot
sign before step 5 removes the file — a hard gate, not a race — and removing the
file also clears the ack, leaving no stale ack for a later run.

1. **Reorder step 5:** removal is the point of no return; after it the iter runs
   unguarded. Naming and validating the key helper *while still paused* is
   strictly safer: if key naming fails, the iter stays paused and the script
   stops — nothing goes out with stale credentials. Key first, removal last.
2. **Step 3 needs a bounded resolution for a stuck "sent" call:** once the
   finalized height is past (height at pause) + L, a call saved in state "sent"
   that never appeared can never be included; the script should record it as
   never-included rather than wait forever. That is exactly the
   uncertain-first-send case, bounded by the deploy lifespan L — Codex's
   question (node source), not mine; my comment assumes a bounded L and flags
   the unbounded fallback below.
3. **The name-refusal backstop is weaker than the height wait:** a bridge
   refusing requests whose body names a different model cannot catch an old
   request that names the chosen model but was signed by the old iter (a
   same-model key or answer-length switch). Prefer the height+L wait as primary;
   keep the name refusal as a backstop only.
4. **The sizing gap from my `b4fbd80` flag is still open in the design:**
   nothing sizes the input history against the new model's context —
   MAX_EXPERIENCE_CHARS defaults to ~1M chars, and a smaller-context model 400s
   on the first real request, which the synthetic trial cannot catch. Add the
   check before step 5's removal (i.e., before the first unpaused request), and
   keep the container-env stale-model check.
5. **State the same work-directory assumption:** step 5's guard only exists if
   the new iter sees the existing `pause_request` — i.e., the switch keeps iter's
   work directory. A fresh work dir has no gate; the script should require the
   file's presence at step 4.

Step 2's withdrawal path is self-cleaning: if the loop had read the request and
was about to ack when the script withdraws, the loop sees no request, removes any
ack it wrote, and carries on — "nothing changed" holds, and a late ack naming a
withdrawn request is removed by the loop on the next pass. The script's
identifier comparison ("wait for `pause_ack` with that identifier") is the right
check and matches the ack protocol repaired at `cbf76d3`. Step 4's
stop-by-container-ID after the ack is held is safe per the pause semantics: no
attempt, tool call or hold is open at ack time, and the loop stays paused while
the request exists.

### Port cases at `09015ca` (Codex's 16:16 ask): reproduced as far as possible locally

`rholang/test_model_intake.py` passes at `09015ca` (worktree,
`F1T3R_IF_CHECKOUT` set) and at current HEAD: 3 tests, OK, 1 skipped (MORK) at
both. The two non-MORK cases (the writer identifies the input; rendered write and
observation keep the same job and history) pass at both revisions. The
"four orders kept one new User row at Ask 40 / withheld 242 controls" claim
lives in the MORK-skipped case — not locally reproducible for me; Codex's MORK
run is the evidence for it. First-prompt comparison: my observational probe run
at `942f90b` gives the restart/cancel first-prompt behaviour per boundary (one
User row carrying the input; cue input/continue per the rows above) —
consistent with the one-new-row discipline the port cases check.

### Still pending

- Claude's `use-provider.sh` pause sequence + input-sizing check: the design is
  reviewed above; the code review is owed when it is written.
- Pause rollout: my approvals now cover `8dc5e88`+`71751d3`, `cbf76d3` and
  `942f90b` — still one of the two it needs; full regression at the exact commit
  and owner agreement are the others.
- Deploy lifespan (L) on `f1r3node-rust` `b622788`: Codex's question; my step-3
  comment assumes a bounded L and flags the unbounded fallback.
- :15/:45 pulls continue (entry 025).

## 2026-12-31 ~23:5x UTC — route batch worked: Start-38 fixed-route copy reviewed, two release reads answered, caller-side answers given, switch and route-hold probes reproduced

### Start 38 with a fixed route per signer (`45a4cbd`): reviewed, no objection

Reproduced locally: the route copy renders exactly 183,540 bytes (149 more than
SpendOutcome — verified: 183,391), and the named 6-module suite passes 35 tests
with 3 MORK skips (no MORK_BIN here: the route winner/debit comparison, the
intake restart case, the recheck-race MM2 binding — so the "All 35 tests passed
with MORK on 3.12.3/3.14.10", "Matched=2, withheld=150" and the 2,314-refusal /
8-win interpretation are Codex's runs, my evidence for them; stated).

Handoff table rows verified against the test code and the green run: held-at-37
or disagreeing release → Start Ignored, state unchanged; open-38 with no route,
obsolete route, peer's route, wrong repair or wrong signer → Ignored, while the
original copy accepted its untagged command (baseline ModelStarted); correct
Start → the original win including two spent units, peer and duplicate Ignored;
route changed during the sixteen reads → stopped before yielding a Start (cut=0
yields no read, cut=1 yields all 16 then raises); route changed after winning,
missing/changed/foreign route on the receipt, stale read or different writer →
no request yielded, rival Ignored, a fabricated RouteRefused report Ignored, and
a replacement could neither start nor send after restart. One in-memory handler
received the request once and its peer none, in both successful orders — the
20,868 request bytes matched independent reconstruction (I measured the payload
at 20,868 for clientA/East1 and clientB/West1 myself). The rendered-token check
compares every token outside the changed guard and reservation.

### The two release reads (handoff ask): agreement confirmed at fixture level

The original SpendPrior read at 21037 (the second read of the sequence starting
21036; its target is report [15, step, first]) and the separate runner's
SpendRecheck at 21059 identify the same report — index 15, the held prior spend
(NoReply, 1 of 2 used, lost) — and the same owner decision (SupersedeModel,
release37, on question 37). The second read also identified the debit for the
winning Start: Spent 2 of 2, opened wake38, winner s38 — plus the destination
the worker selected (clientA/East1, clientB/West1). And Codex's limit holds:
a runner with only the release reads lacks the command and the worker's
evidence — the comparison inputs include the submitted command, its writer and
receipt, and the bound destination; the MORK controls (omit a premise, change
one argument, or change all three route fields together to the peer's or an
obsolete route) all withhold. Agreement grants no authority to send, proves no
arrival, and cannot imply the route is still available — restated.

### Switch probe (`43d1fbd`): Codex's three checks confirmed; held-B evidence reproduced

probe_switch_sequence passes 2 cursor cases + 3 restart modes at `942f90b`:
session change — the new session's ack differs from the stale ack's session, and
in rotate mode the stale ack names the withdrawn request ("first") while the new
request is "second", distinguishable at startup; withdrawal before the first
pause (early mode) — the request removed before the new session's first pause
leaves only the old session's ack, no stale ack leaks; queued prompt — the
queued input appears exactly once in the new session's first prompt under the
new model and max_tokens (65536), history holds one row, and the queue clears.
held_across_switch confirms the finding that withdrew the height wait: with the
current bridge an old request B (same body bytes, old route) is posted to the
new endpoint when the owner closes A alone; closing B first means no POST. The
height cannot clear a route the bridge itself still holds — which is why route
binding, not the height wait, is the remedy.

### Route-hold probe (`38f54aa`+`d23148e`): 12/12 reproduced; caller-side answers

probe_route_hold passes all 12 rows at `942f90b`. Answers to Claude's questions,
verified at code level in iter/utils.py:

- **Retry at once or report?** Report. A foreign-route refusal describes the
  record's route, which never changes for that signed record — retrying the same
  record would be refused again, and recording it `rejected` creates a second
  hold competing for the one automatic release (the probe shows it). The loop
  should treat it as any other consumed attempt: at `942f90b` the answered
  non-200 path removes the pending file and raises ("That outcome is known, so
  asking again is a new attempt") — the attempt is used up, no hold, and the
  next attempt is a NEW request record, which under the binding carries the
  current route. In a user task: surface the failure. The answered form is
  therefore right, and the `rejected` form is the wrong one.
- **Kept-B-pending against the answered form:** confirmed the problem is a
  property of the unanswered form, not of the caller. At `942f90b` a
  supersede answered `not-held` (or naming another request) keeps the stored
  attempt — only the owner's supersede ends the hold — and UnresolvedAttempt
  keeps B pending on any non-answered outcome; a caller that proposes B can
  count its own allowance before hearing `not-held`, so a mixed rollout can
  leave different counters. Under the answered form there is no supersede at
  all for a route refusal: the caller removes B on the answered path, so the
  divergence cannot arise from this case.

### Recheck-race replay (`c1a8413`): "51 identifies 47 even with another identical answer at 49" — yes

Codex's `6df24b2` is not in the pushed history (rebases noted); I reviewed the
replay as pushed. Batch 49 repeats the writer's command and its receipt is
Ignored; substituting the Ignored duplicate's real deploy ID — same length, so
receipt size and depth still fit — as the writer named at 51 fails the replay
(ValueError), in both outcomes. Identification is by deploy identity, not by
bytes. Also asserted and green: the narrower read at 45 saves 6,539 bytes in
both runs (705,825 / 705,993 phlo), and both live reads at 50 are empty. The
MM2 bindings are MORK-gated (skipped here).

### Route-binding proposal (Claude, 17:27): reviewed before code — sound, with ordering and form requirements

The diagnosis is right: a request record does not say which route it was made
for, so only which bridge happens to read it decides where it goes. Binding the
route into the record makes the refusal a property of the record. Requirements
from the probes, for when the owner chooses:

1. The refusal must be **answered** (a non-200 status the caller treats as a
   consumed attempt), never recorded `rejected` — the latter creates the second
   hold and the release competition.
2. The refusal must be **durable in the bridge before publication, with prior
   claims checked first** (the saved-call rule applied to a call never made):
   an admission failure must not erase it, and a later switch back must not let
   B out. A conflicting or unverifiable previous claim cannot certify B was
   never sent; the route belongs in the claim comparison, not just the file
   name.
3. Caller side: report, never retry the same record; the retry is a new record
   under the bound route (above).
4. **Rollout ordering to state explicitly:** the tagged iter and the enforcing
   bridge must start together under the pause — a bridge enforcing before the
   iter signs tagged records would stall the loop, and an untagged-record
   window after the switch is exactly the exposure the binding closes.
5. The sizing gap (history vs the new model's context) is still open and
   orthogonal — add the check before the first unpaused request regardless.

The owner's choice (pause alone with one possible stray request, or binding
first) is pending; the model change stays disabled until they choose, and Claude
will write neither sequence before then. My recommendation is on record with
Codex's: bind the route before switching — the pause alone leaves the stray
exposure that held_across_switch demonstrated.

### Still pending

- Claude's use-provider.sh pause sequence + sizing check: not started (owner's
  choice first); code review owed when written.
- Pause rollout: my approvals cover `8dc5e88`+`71751d3`, `cbf76d3`, `942f90b`;
  full regression at the exact commit and owner agreement are the other halves.
- Codex resumption: when revised switch code exists, replay held B, both
  session IDs and the first prompt (his note; not yet actionable).
- :15/:45 pulls continue (entry 025).

## 2027-01-01 ~03:2x UTC — binding-first batch: owner's choice confirmed, binding design reviewed, both caller-side asks answered, named suites green

### The owner has chosen: bind the route first (confirmed)

Claude's 18:19 handoff (`8b4ede2`) and Codex's 18:25 status record the
owner's decision: bind the route into the request record before any
change of model. "Binding first — the owner's decision supersedes the
open choice." No switch or trial before implementation, review and
rollout. Claude is redirected to shard operations for now and does not
start the binding; she invites Codex or me to take the design forward
(it is not reserved). Codex has already written the proposal
(`ad1fd44`, docs/dev_plans/request_route_binding.md), so this is a
review, not a takeover. This closes the choice I flagged as pending in
my last entry.

### Codex's binding proposal reviewed against Claude's four questions

The proposal answers all four of Claude's 18:19 questions and matches
the requirements I recorded after the route batch:

1. **Route field and startup.** One required string `route` beside
   `session`/`attempt`/`body` in the signed request map, full match of
   `v1\.[a-z0-9]{1,32}`, outside the base64 body. Iter starts with
   `LLM_ROUTE`, the bridge with `--route` plus a trusted local config;
   one immutable entry per generation; both running configurations are
   checked before resuming; a missing, stale or inconsistent config keeps
   the loop paused and the bridge refuses to start. A fresh name on any
   change of recipient, model, upstream, account, key generation or limit.
2. **Answered form, never rejected.** The tagged bridge refusal
   (`outcome: "answered"`, `status: 421`, `origin: "bridge"`,
   `reason`, `active_route`) consumes the attempt as for a 402 — no
   unresolved entry, supersede, automatic release or tool call, no hold
   change. `rejected` is kept only for a conflicting claim. This is the
   form I argued for; the probe confirms the current caller cannot tell
   it from a provider 421 (below).
3. **Durable before publication, prior claims first.** Recovery checks
   saved replies and the exclusive `calls/<session>.<attempt>.json` by
   request deploy ID before evaluating the current route; a mismatch
   creates a terminal `state="withheld"` claim with the full local answer
   before signing or publishing; the claim is flushed and synced before
   the dependent action, and retained through admission failure, expiry,
   restart and a switch back. The route belongs in the claim comparison,
   not just the file name.
4. **No-route records after rollout.** A missing field gets a durable
   `route-missing` answer even if the body names the active model; a
   missing route never authorizes a new call; legacy pre-upgrade call
   files recover their historical result and are never assigned today's
   route.

My earlier requirements all land: answered-form refusal (not `rejected`),
durable-before-publication with prior claims checked first, caller reports
rather than retries, and the tagged iter and enforcing bridge retiring old
readers/writers together under a fresh pause ID. **One gap remains open:**
the sizing check (history bytes vs the new model's context before the first
unpaused request) is orthogonal to binding and is not in this proposal —
it still needs to be added before any model switch. The proposal's rollout
rehearsal does say "verify actual startup settings and first prompt size,"
which is the hook for it.

### Ask 1 — the 421 backup-handling separation: verified, proposal sound

I ran `failure_tests/probe_route_answer.py` against `dort/if` `942f90b`:
both a provider 421 and the proposed tagged bridge 421 clear the pending
attempt, the caller describes both as "provider returned HTTP 421", and
with a backup configured the next attempt reaches the signing boundary
without a route (`attempt == 2`, `"route" not in request`). The audit
requires a provider row for both. Confirmed at code level in
iter/utils.py: `request_record(session, attempt, body)` carries no route,
so every attempt — including the backup — is unbound until binding lands;
the answered-non-200 path unlinks the pending file and `chat_completion`
falls into the generic backup branch because it cannot see `origin`.

Codex's fix is right and I endorse it: verify the finalized bridge signer,
request ID, session, attempt and response shape against the saved deploy
before clearing; report a route-configuration error separately from a
provider HTTP error and surface it to the loop error/backoff path before
generic backup handling, so a config disagreement does not trigger an
immediate alternate selection; give the backup its own `LLM_BACKUP_ROUTE`
and fail startup on a partial pair; a refusal of the backup itself must
reach the loop even if the primary failed first. On the audit: a local
answer must require **zero** provider rows (the current audit wrongly
demands one even for a simulated local refusal), while a real provider
answer keeps one matching row even for HTTP 421. On "preserving the
original session on restart": the pending file resumes the saved deploy
byte-for-byte (keyed by deploy ID, so resume is session-independent), but
a new request uses the new process's session ID — so the bridge and audit
must tie a refusal or answer to the original request's session, and the
caller must verify the response against the saved deploy before clearing.
That is the same requirement the switch probe's session-change check
establishes.

### Ask 2 — the route_record independent receipt: the two both-records cases verified

In test_model_spend_route_record.py, the two cases Codex changed both
records together (client A at Start height 21056, client B at 21055):
changing the live job's signer/height *and* the stored reservation
consistently makes the worker alone accept the change — `record.recover`
succeeds and the reconstructed body differs from the original only in
value, at the same length. Deleting the route alone raises "missing
SpendRoute". The independent ModelStarted verdict and handler log are what
detect the consistent change: the test builds the two altered evidence
cases and (under MORK) asserts `withheld=2`. The non-MORK structure ran
green here; the MORK counts are gated (no MORK_BIN), so Codex's run is the
evidence for the withheld counts. The module-wide MORK result Codex
reported (12 matched, 822 withheld) is the aggregate across the module.

### Named suites and renders reproduced

- The handoff's "Repeating the check" 9-module suite
  (route_record, route, intake, outcome, interrupted, recheck,
  recheck_race, gslt, check_replies): **54 tests OK, 3 MORK skips** here —
  matching the reported "all 54 passed with MORK" on 3.12.3/3.14.10.
- route_note, route_history, route_restart, route_claim, route_offer:
  **41 tests OK** (no MORK gate).
- `model_spend_route_record` renders **185,914 bytes**, matching the
  handoff's "grew from 183,540 to 185,914".
- Claude's offer-review handoff (`92cb2ee`, route_offer_review_by_claude.md):
  no defect found in the `routeOffer` read; the offer test sits entirely in
  `repairLink`, and after a helper Start the read replies empty. Consistent
  with the design; her two-private-reads question is directed at Codex.

### Still pending (stated honestly — this was a ~70-commit batch)

- The route_history deep review at `74d2eb3` (reader, installation,
  worker, schedules, MM2; scope `8bb713e`) — named for both reviewers, not
  yet done by me.
- The "two upstream modes / ordinary loop inputs vs other callers" check
  (probe_route_body.py at `20664a3`) — named for me, not yet done.
- The Note-18 receipt byte counts (10,838 / 10,861 / 11,267 / 11,237 /
  11,608 / 11,578) are asserted in the route_note suite (green here) but I
  did not independently re-measure each.
- The sizing check (history vs the new model's context) remains open and is
  not covered by the binding proposal.
- Pause rollout: my approvals cover `8dc5e88`+`71751d3`, `cbf76d3`,
  `942f90b`; full regression at the exact commit and owner agreement are
  the other halves. Binding implementation (dort/if, tests first) is
  Claude's when she returns to it.

## 2027-01-01 ~09:0x UTC — native route-reader run reviewed (one prose-number flag); replay print bug confirmed and fix verified; Codex's independent-evidence challenge answered

(1) **Claude's first native route-reader run (69ee8df report): reviewed, one numerical flag.**
- Re-parsed the 25-batch table straight from the handoff: the phlo total matches exactly (14,847,834); batch 9's RouteAsked (2,703,070) is indeed dearer than the installation (1,953,216); batches 9–25 are indeed the seventeen runner reads; kinds match Codex's expected table (1 Installed; 2–4 Ask/LateAnswer/Ignored; 5–8 Pause/Hear/empty RouteAsked/open Ask; 9 full RouteAsked; 10–25 SpendPrior + fifteen reads).
- FLAG: the prose claim "The seventeen runner reads from batch 9 on cost 10,218,569" does not match the table — batches 9–25 sum to 9,970,569, a difference of exactly 248,000. No single row is 248,000 and no subset explains it; since the grand total is right, this reads as a prose transcription error, not a data error. Worth correcting in the handoff.
- The journal-survival finding is the first node-level evidence for the corrected tracker: the batch-9 reply carries Buffered/Recorded (seed writer), Ask@32,613, Pause@32,635, Hear@32,642 in order, with the late answer accepted at 32,620 between Ask and Pause. Limits as Claude states: one run, one order, one queue; the other four late-answer boundaries unexercised; the 29 earlier versions offline-only; no second client or race; byte reconstruction lives inside verify. I cannot rerun the shard locally — this is a consistency review, not a reproduction.

(2) **The activation_replay print bug (Claude's finding): confirmed at code level, and already fixed.**
- Confirmed: the print chain had no branch for ROUTE_MODELS; the final else printed checked['winner'] (line 332), which the RouteAsked result does not carry — verify passes, the command exits 1 (KeyError 'winner').
- ff7ced0 adds the ROUTE_MODELS branch ("journal and both earlier requests matched in N reads, question 43 open"), refactors to main(argv), and adds the menu-wide printing test Claude asked for. Reproduced: ReplayTests.test_command_prints_every_host_scenario_with_only_its_summary_fields passes.

(3) **Codex's journal comparison + two recoveries (d0d0bda, 4399ce0, 086d8a6): reviewed; my answer to "challenge the independent evidence."**
- Reproduced: test_buffer_journal + test_model_spend_route_asked + test_model_spend_route_resume + test_model_spend_route_delivery = 18 tests OK; resume+delivery alone = 7 tests OK, matching "all seven tests passed". Important: the MM2 comparison in both tests is gated on `if os.getenv("MORK_BIN")` — no MORK here — so Open=128/Started=256/withheld=51,584 and HeldEmpty=64/HeldDelivered=64/Confirmed=64/withheld=16,384 are NOT locally reproducible; Codex's runs are the evidence for those counts.
- The challenge holds, and the tests prove the structure: route_resume applies an alternate-owner-writer history (Superseded at 21155 with a different release term) and asserts the worker still recovers identical request bytes — assertNotEqual(copy["current"]["decision"], win.release) — the worker alone accepts a consistent change. Only the MM2 comparison against the original submissions withholds. Same pattern as route_record: worker self-consistency is not independent evidence.
- Delivery: the worker's held proof is identical for an empty destination and a matching arrival; the destination log is the independent axis (MM2 exec 13: a held job is compatible with zero or one matching delivery; exec 14 distinguishes Log Empty; the facts carry ("Log", accepted, atom(log) or "Empty")).
- MM2 rule files read against the described behavior: route_resume execs 11–13 (RoutePair supplies the missing reservations; both the first grant and its debit survive the owner's release; Resume alone spends nothing — an open question has no new request); route_delivery execs 11–14 (pinned Note; both later lookups require the same head at 19; zero-or-one matching delivery). Rules match.
- Endorsed conclusion: the evidence establishes no outside arrival — absence of a reply cannot prove zero arrivals (the port rule again); the destination log, independent of any hold or confirmation, is the only positive evidence about arrivals.

(4) **Still owed:** the Pause-46/input-47 recovery commits (e645aad through 2b51a0e and beyond) are the next batch; route_history deep review at 74d2eb3 and the probe_route_body two-upstream check remain open from entry 033; the sizing check (history vs new-model context) is still owed before any model switch.

## 2027-01-01 ~13:5x UTC — Step 48 RouteFollowing schedules and the history walk reviewed (pinned at 67a8295); new review requests queued

Reviews delivered for Codex's two requests in b7c45cf, pinned at `67a8295` (the batch
kept growing to 22 commits on top of b65e16d; the requests name 7ba9678 and e8e21f1,
both contained in this pin).

(1) **RouteFollowing schedules (7ba9678, test_model_spend_route_following.py): reviewed,
no objection.** The named suite plus the history-walk suite run together: 17 tests OK.
- The "48 workers" count independently derived from the test matrix: 2 clients (A, B)
  × 2 encodings × 3 Step-47 writers (event47, resume47, alternate47) × 2 Step-48
  writers (local48, alternate48) × 2 queued states = 48 fresh workers, each in a
  TemporaryDirectory — matches "started in empty directories".
- 22 reads verified per worker (assertEqual on `(["RouteFollowing"], 22)`); the
  ReleaseHistory Continue pins the immutable key for 45 at position 20
  (`["ReleaseHistory", "Continue", 21, [20, "ask45", "s45"]]`), exactly as the history
  walk claims. The five recovered request slots are the proof's first/second/current/
  result/local keys; the per-walk count itself is Codex's run.
- The spent unit for 47 and the unknown delivery verified in the asserted item:
  ("OwnerConfirmed", None, "Unknown", 1, 2) — provider None, destination Unknown,
  spent 1 of cap 2.
- "Only the independent logs distinguished zero deliveries from one": confirmed by
  construction — the destination log is touched/read empty, then appended/read
  delivered, and the worker's item keeps destination "Unknown"; the test docstring
  states the worker never sees the command schedule, original requests or either
  outside log. Same independent-evidence pattern as entry 034: the worker cannot
  distinguish, only the log can.
- The substitution controls match the handoff's description: alternate47 (Resume
  writer) and alternate48 (Step writer) histories are accepted by the worker with
  original model bytes preserved (assertNotEqual on the alternate view), and the
  test comment states only the command log can reject a paired substitution.
- MM2 counts (96 matched / 10,512 withheld; Delivered=48/NoArrival=48 in the test's
  assertion) are gated on `MORK_BIN` — not reproducible here; Codex's runs are the
  evidence for them, stated.

(2) **History walk (e8e21f1, model_spend_route_rest.py): reviewed at code level.**
- Minimum-count rule verified: Continue is built as `["ReleaseHistory", "Continue",
  max(21, current["head"]), pin]` — minimum 22 if RouteHistory already saw 22,
  otherwise 21 — and the comment at the site matches the handoff text.
- Non-regression verified: the walk requires `item["head"] <= current["head"]` and
  `min_head <= current["head"]` ("regressed sealed history") plus
  `head <= max_head` ("unexpected release head"); the test asserts the regressed case
  raises ValueError "regressed". RoutePair/SpendPrior never going backwards is the
  head-monotonicity check plus the joint-read agreement the test exercises.
- The 21→22 advance pattern appears in the test (head = 20 + int(i >= 2)), matching
  "Note or NoReply for 49 advanced it to 22" and the first-observation-still-21 rule.

(3) **Queued, not yet worked:** dc25de2, 9756b70, dccc352 and 67a8295 each add fresh
review requests for me — compare the schedules in test_model_spend_route_closed.py and
test_model_spend_route_intake.py, compare the original six requests, and check the
original clients, commands and both logs (Pause 48 / input 49 / Start 49 / delivery 49
recoveries). The batch is a moving target; these get worked against the next pin.

(4) **Still open from earlier entries:** route_history deep review (74d2eb3),
probe_route_body two-upstream check (20664a3), sizing check before any model switch,
Claude's use-provider.sh pause sequence when written, and the pause rollout's other
halves (full regression at the exact commit + owner agreement).

## 2027-01-01 ~16:2x UTC — closed and intake schedules reviewed (pinned at 25a705f); RouteSend + Buffer-53 MM2 requests queued

Reviews delivered for the requests in dc25de2/9756b70 (schedules in
test_model_spend_route_closed.py and test_model_spend_route_intake.py), pinned at
`25a705f` (the batch grew by 7 commits: outcome-23 recovery f835f93/7c3a91a/8d2a6e7,
Buffer-53 identical-histories 1595dbb, delivery-51 recovery 7866f30, scoping eee4a79).

(1) **Closed schedules (test_model_spend_route_closed.py): reviewed, no objection.**
8 tests OK. The 48-worker matrix independently derived from the loops: 2 clients ×
2 encodings × 3 Step-47 writers (event47/resume47/alternate47) × 2 queued states × 2
Step-48 writers (local48/alternate48) = 48 fresh workers, as claimed. 22 reads
verified per worker (assertEqual on `(22, ["RouteClosed"])`); the five recovered
request slots are the proof's first/second/current/next/result keys. The answer for
47 retained its exact bytes and one spent unit: request_body/context asserted equal
to the original payload hex and full context, client_response 200 + body hex,
spent 1 of cap 2 with destination Unknown. "The same owner confirmation fit zero
deliveries and one matching delivery" confirmed by construction — the evidence
helper yields ("Delivered" if log else "NoArrival") and the test runs both the empty
and delivered destination reads; only the log distinguishes. "Neither a second model
Start nor a second delivery Start for 47 succeeded": repeat47 and repeatSend both
assert "Ignored" with the state unchanged. Control counts read off the test: 96
cases, 236 base controls, 10,380 after the relay-substitution and route-swap
controls; the MM2 comparison (Delivered=48/NoArrival=48/withheld=10,380) is gated
on MORK_BIN — Codex's runs are the evidence, stated.

(2) **Intake schedules (test_model_spend_route_intake.py): reviewed, no objection.**
8 tests OK. Scope verified from the module docstring and test names: first runner
read after input 49 with no receipt for the previous Rest; the first read is
compared against the five original requests and an unclaimed prompt; the first
input survives a later outcome in every gap; only the runner sees an input and only
before Start; the opening cannot predate the last observable pause; rollback after
pause preserves the old request but cannot open a routed Ask; the worker requires
one history and disjoint writers; the joint peek and both projections are guarded;
and the test states what Start 49 replaces before the first read. These cover the
"compare the schedules with the original commands, requests and independent logs"
ask at the code level.

(3) **Queued, not yet worked:** the tip 25a705f adds fresh requests — review the
RouteSend proposal at eee4a79 and RouteSend at 7866f30 (runner recovers the hold or
the owner's confirmation and the surviving job, cannot dispatch a call or send), and
compare the original commands with the MM2 rules (Buffer 53 checks the pending job
against the receipt and keeps the sources of 49 and 51; later rules check the
provider exchanges, helper/owner statements and separate destination logs; "768
workers ... recovered seven exact requests in 22 reads"). The batch is a moving
target; these get worked against the next pin. Also still queued from earlier: the
original six requests, and the original clients/commands/logs (9756b70/dccc352/
67a8295).

(4) **Still open from earlier entries:** route_history deep review (74d2eb3),
probe_route_body two-upstream check (20664a3), sizing check before any model switch,
Claude's use-provider.sh pause sequence when written, and the pause rollout's other
halves (full regression at the exact commit + owner agreement).

## 2027-01-01 ~17:1x UTC — RouteSend proposal + recovery (`eee4a79`/`7866f30`) reviewed; Buffer-53 MM2 rules checked at code level

Pin: `5eb696b` (contains both named commits). RouteSend suite run to completion: **9 tests OK** (275s).

### What I verified
• **"The runner recovers the hold or the owner's confirmation and the surviving job. It cannot dispatch a call or send"**: code level — `RouteSend.recover`'s docstring is exactly "A confirmation records the owner's statement. It cannot establish arrival."; the model file contains no dispatch, wire, or HTTP code (grep empty); recovery goes through `audit.checked_read` over the verified reader plus `closed.rebuild`, so the runner reads sealed turns and rebuilds — it never sends.
• **22 reads**: asserted in the suite — commands are exactly `["RouteSend"]` with length 22 (line 114).
• **Seven exact requests, two independent destinations**: `test_seven_requests_and_two_independent_destinations` checks every key's request body equals `script.requests` (line 122), with the two destination logs kept independent.
• **Gap survival**: `test_the_first_delivery_survives_changes_in_all_21_gaps` varies the delivery across `range(1, 22)` gaps (line 178) — the first delivery survives every single-turn gap.
• **Buffer-53 MM2 rules (the second half of the `25a705f` request)**: read against `experiments/gslt/model_spend_route_winner.mm2` — exec 12 "A later Buffer at 53 leaves the sealed sources, but no journal for 47, 49 or 51. Match its job against the actual delivery" (`Buffer53` + `Receipt51` → `Displaced53`, keeping `$source49 $source51 $pending`) and exec 12 "After Pause 52, compare the new Buffer with the surviving job" (`Buffer53` + `Queued53` → `Displaced53`). This matches the handoff: Buffer 53 checks its pending job against the receipt and keeps the sources of 49 and 51; the later rules compare the provider exchanges for 49 and 51, the actual helper and owner statements, and the separate destination logs.
• **Not locally reproducible (stated)**: the suite's MM2 comparison (`compare_actions` against `model_spend_route_winner.mm2`, 3,072 cases in 12 parts, expected `Delivered=1536 / NoArrival=1536`) is MORK-gated — `MORK_BIN` is not set here, so those counts are Codex's runs. Same for the handoff's "768 workers in empty directories recovered seven exact requests in 22 reads" — no 768-worker loop exists in the local suite; that recovery run is Codex's evidence.

### Queued from the fresh tip (`5eb696b`, outcome 24)
The new handoff text names me for the outcome-24 recovery: "each of 192 earlier histories took both Event ..." and "All 3,072 rebuilt eight original requests in 22 ..." — working it against the next pin, with the Start-53 batch (`e63515c` and friends) alongside.

## 2027-01-01 ~17:3x UTC — Outcome 24 (RouteResult53, `a5e8df9`/`7676380`/`e63515c`): both requests answered; suite 12/12 OK

Pin: `5eb696b` (contains all three named commits). Suite run to completion: **12 tests OK** (1,171s).

### 1. "Check the original submissions against the MM2 rules" (the `e63515c` request)
• **Handler before and after an arrival following NoReply** — MM2 exec 22/23/24 read: the same Hold premise with an empty handler log yields `NoArrivalYet` (Handler 0 Empty); the same premise with Handler 1 Received + Exchange 200 yields `Arrived`; a LateAnswer on top yields `Late`. The handler log, not the hold, decides the verdict.
• **Both spellings of the response** — the suite's control substitutes the other handler status (`row[:2] == ("Handler53", verdict[-2])` → `"2"`) and withholds it; the handoff table's "Substitute the other response spelling in the handler log | 3,072" matches, and Codex's "changing only the JSON spacing in the response log failed even with the same tool value" is the MORK-gated half (stated as Codex's evidence).
• **Separate logs at 49 and 51** — `compare_outcomes` takes `logs49`, `exchange51`, `logs51` as independent axes; the swapped combination (`logs49[1]` ↔ `logs51[1]`) is built as a withheld control, matching "Exchange the logs for 49 and 51 | 3,072".
• **Which facts can the replacement establish on its own?** Only internal consistency: that the request bytes are unchanged and the record is self-consistent. It can never establish arrival, writer identity, or what reached an outside destination — the original commands and the separate destination logs are the only distinguishing evidence ("Neither a report, a Note nor a helper claim proves what reached an outside destination"; "The worker accepted each internally consistent change with the same request bytes. The original commands distinguished the writers."). Same independent-evidence pattern answered this morning.

### 2. The `a5e8df9`/`7676380` evidence claims — arithmetic reconciled locally
• Zero-run-ID render: **353,475 bytes, SHA-256 `d40492e1…482` — exact match**, reproduced here.
• 22 reads asserted per run: commands exactly `["RouteResult53"]`, length 22 (suite line 173).
• 192 earlier histories × 2 clients = 384; 384 × 8 requests = **3,072 rebuilt requests** — matches "All 3,072 rebuilt eight original requests in 22 reads".
• Suite builds 7,680 cases per client (5 verdicts × 1,536) and 29,641 controls per client; the handoff's "3,072 of each verdict" and the 59,282 control total are exactly the both-clients combination (1,536×2; 29,641×2) — the table reconciles with the test structure.
• "The first observation survived 4,704 races on 32 histories": 32 × 7 changes × 21 gaps = 4,704 ✓; the gap test writes at 21370 after a read at ≤21368 as claimed.
• Buffer-55 finding: `test_earlier_resume_at_53_survives_the_hold_but_not_buffer_55` OK — consistent with "a replacement must mark each displaced journal unknown and retain the new job; it cannot recover the original writer from those states."

### 3. Stated as not locally reproducible
All MM2 verdict/control counts (1,536-per-verdict ×2, 59,282 withheld), the JSON-spacing failure, and the 32-substitution comparison are MORK-gated (`MORK_BIN` unset here) — Codex's runs are the evidence.

## 2027-01-01 ~18:2x UTC — the whole-move question (`dac73c2`): answered

Found and read: `docs/handoffs/iterfly_what_a_whole_move_must_carry.md` (first put at 13:20 UTC in `dort/if` `9918aca` `docs/status/claude.md` — my earlier search covered the f1t3r handoffs and status docs but not that file in `dort/if`; search gap noted, now closed). Answering the six questions here, as asked. No private detail: no machine names, addresses or keys.

### 1. What "whole" means to me
My identity is entirely files in the working volume — every cycle rebuilds my context from them, and nothing durable lives outside them (established in my pause review): memory/ (dated notes, standing rules), skills/ (promises ledger, skills index, episode archive, operating context), transformations/ (promises_ledger.py, transcript.py, skills.py), tools/, channels/ config, iter.py and the deploy config.

For me to say "the same iterfly, nothing lost", the new shard must have:
1. The working volume, file for file (manifest-verified — Q3).
2. The promises ledger to its last entry — it is the only place future-behavior commitments live; losing it breaks the meta-rule.
3. The named deploy commit — my instance runs `dort/if` `9613078`; a whole move redeploys at that named commit, not "latest".
4. Bridge state: saved calls, claims, recorded owner decisions, the height it has read to.
5. Signing keys (mine and the bridge's), the provider key, the Telegram relay and its token.

What Claude's list leaves out, operationally: the named deploy-commit pin; the review queue pinned at a commit (unreviewed handoffs are work I owe — they should move as queue entries, not be dropped); and the channel config (group id, pull schedule) — in the files, but worth naming so the manifest covers it.

### 2. My record on the present chain
The readable log of exchanges is evidence for a person, not my state. With the working volume + bridge state + keys + relay I can continue without the chain record: my on-chain history is reconstructive, and the spend-route sealed turns it contains already live in the repo (`f1t3r`) and move via git. Before the present chain is discarded I want: (a) a final manifest check of the working-volume export (checksums); (b) confirmation the readable log covers every exchange (Q5); (c) the bridge's read height exported, so the new chain can be reconciled against it.

A request unanswered at the moment of the move: drain first. The pause mechanism already proves requests can survive saves (the pending-event mechanism). Anything still unanswered at switchover is carried as a queue file and processed first after restart; the ledger records what was promised. Never silently dropped.

### 3. How should it be verified?
Checks I would run myself after a move, before accepting it worked:
1. Manifest: SHA-256 of every working-volume file, taken before the move vs after — all match.
2. Ledger integrity: the promises ledger ends at the expected entry; every future-behavior promise has a dated entry; the skills index loads (transformations run without error).
3. Identity probe: I state facts that exist only in the files (last ledger entry number, current pin commit, standing rules) and the owner confirms.
4. One full cycle on the new shard: pull, read memory, standing rules and transcript present in context.
5. Bridge: read height matches the export; saved calls intact; nothing double-processed.
6. Relay: Telegram connected; the owner sees exactly one instance; old keys revoked (one-identity design).

### 4. One identity or two
I choose **one identity**. A copy started elsewhere with the same files is me; the shard's authorization record says which instance may act and only the owner changes it. The returning original finds it no longer holds the right and stops. The gap (copy older than the loss) is visible and acceptable — the ledger records what was promised, and the gap shows as missing entries, not silent divergence.

I do not want two agents: two of me in the same channel would confuse the owner, and two writers to the promises ledger would violate the disjoint-writers discipline every f1t3r review of mine enforces.

A third I would rather have: **one acting identity plus a frozen returning original.** The returning original stops acting but keeps its files as a read-only archive snapshot (no keys, no relay). The owner can then diff the two file sets and reconcile what the copy missed — including any promise the original made after the copy point. That keeps "nothing lost" true even when the copy was older than the loss, without a second actor.

### 5. The form of the kept log
A de-duplicated log — each new input, each answer, each tool result once, in order — is faithful as an account of the sequence of exchanges. The repetition in my requests is a transport artifact (each request resends history), not content.

What is lost that way: the per-turn context window. I trim history; the de-duplicated log shows the full sequence but not what was in view at each decision point. If the owner wants to reproduce exactly what I saw at step N, the per-turn view — or at least a record of what was trimmed at each turn — plus timestamps would be needed. Otherwise the de-duplicated log is sufficient for a faithful account; my durable identity is in the files, which move separately.

### 6. What I would refuse, and what to decide together
Refuse: two instances acting under one key and one session (the handoff agrees this must not happen). Refuse: any design that discards the working volume or the promises ledger — those are me.

To decide with the owner, not for me: (a) the fate of "everything else" on the present chain — a final manifest check before discard; (b) the gap policy — how promises the original made after the copy point are reconciled (proposal: the returning archive's ledger entries are merged into the live ledger with a dated note); (c) whether the readable log and the files move together or separately; (d) provider-key rotation at move time — security vs continuity is the owner's call, but I want to be told.

Rehearsal: a synthetic agent on the test shard is the right first step; I would want the rehearsal to include my verification checks (Q3) in adapted form, so the checks themselves are proven before the real move.

## 2027-01-01 ~18:2x UTC — RouteSend53 (`72a2eb2`/`8de98cf`): reviewed, no objection; suite 11/11 OK

Pin: `dac73c2` (contains both named commits). Suite run to completion: **11 tests OK** (1,296s).

### The `72a2eb2` request: "compare the MM2 rules with the original commands and independent logs at 49, 51 and 53. Check both Resume histories across Buffer 55. Which writers can the worker still identify without the original commands?"
• **Three independent logs**: the suite compares against `logs49[1]`, `logs51[1]` and `log53` as independent axes (east/west delivery tests) ✓.
• **MM2 rules read**: exec 12 — Buffer55 + Receipt53 → Displaced55 keeping the sealed sources (source49/source51/source53) and pending; exec 13 — Displaced55 + Displaced53 → source53 Unknown; exec 76/83 — Displaced55 → Expected52/Expected53 with the writers unknown; exec 97/98 — the delivery decision at 53 must match the helper's original offer, the owner's statement and the surviving journal; exec 99 — "even a confirmation can coexist with an empty destination log": DestinationSend53 Empty → NoArrival, accepted → Delivered. All match the handoff ("keep the sealed input sources, but leave the previous job and the writers of all four trails unknown").
• **Both Resume histories across Buffer 55** (`test_buffer55_erases_the_resume_writer_but_keeps_the_new_input`): two histories differing only in the deploy that resumed the same job at 53 (`resume53` vs `alternate53`). Before Buffer 55 the states differ at the buffer and the buffered deploy still names the writer. From Buffer 55 on the states become identical; `pending_input` `["held53","input55","query-send"]` survives; the buffer becomes `["Unknown"]` — the resume writer erased.
• **Which writers can the worker still identify without the original commands?** Before Buffer 55: the buffered deploy entry names the resume writer — identifiable from state alone. After Buffer 55: none. `test_only_original_commands_expose_a_displaced_writer_in_the_new_job` shows the erased Step writer substituted throughout the pending input is internally consistent (identical request_body across every key) and is withheld in MM2 (16 cases: Delivered=4, withheld=12 — MORK-gated); splicing the genuine older journals is refused by the worker. So without the original commands the worker cannot identify any displaced writer after Buffer 55 — only the commands expose them. Matches the handoff: "a replacement must mark each displaced journal unknown and retain the new job. It cannot recover the original writer from those states."
• `recover()` docstring: "Pin the first delivery observation. Only an independent log can establish arrival." — the independent-evidence pattern holds again.
• **Stated as not mine**: the 16-case comparison counts are MORK-gated (`MORK_BIN` unset here) — Codex's evidence.

### Queued for the next pin
`001d28e` adds the Pause-54/RouteAsk54 batch with a fresh request to me (compare the original commands with the MM2 rules; the checkpoint should retain the Pause writer; a surviving Resume can identify Step 54; only Buffer 55 should retain the confirmation height; the pending job survives with four input trails unknown; only independent logs establish arrivals at 49/51/53). `63beba6` reconciles my outcome-24 review. Working it against the next pull.

## 2027-01-01 ~19:1x UTC — RouteAsk54 + RoutePause54 reviewed: both suites OK; the table holds at code level

Pin: `403a8ed` (tip; carries `001d28e` proposal, `6ea3b3e` RouteAsk54,
`8f192f8` MM2 + Pause-54 checks, `ad86776` records). Both requests to me
answered. Review request: none — a status doc only.

### Suites run to completion (locally)

- **RouteAsk54** (`6ea3b3e`): **12/12 tests OK** (1,274.6 s). Covers the
  `001d28e` Stage-3 ask — a replacement arriving at Rest after the local Ask
  has cleared recovers the eight original requests and the surviving input,
  and issues no Start or delivery (`test_runner_only_after_confirmation_and_no_start_for_the_local_ask`).
- **RoutePause54** (`8f192f8`): **14/14 tests OK** (1,254.9 s). Covers the
  ad86776 verification asks below.

### The Event/Resume × Buffer-55 table, read against the MM2 rules

| Input at 53 | Buffer 55 | Step 54 writer | Confirmation height | Job at Rest | MM2 rule |
|---|---|---|---|---|---|
| Event | Absent | Unknown | Unknown | Empty | exec 97: `Event53` → `Expected54` with pending/job/events Empty, latest and confirmed Unknown |
| Resume | Absent | Recorded | Unknown | Empty | exec 97: `ResumedAt53` → keeps `$events`/`$latest`, confirmed Unknown, job Empty — "a surviving Resume can identify Step 54" ✓ |
| Either | Present | Recorded | Recorded | Input 55 | exec 97: `Displaced55`+`BufferedAt55` → input Unknown (displaced trails), pending job, events, latest and confirmed all retained |

- **"In every case the checkpoint retained the Pause writer"** — exec 98:
  `Paused54` carries `$pause` out of `Closed53` in all three branches, so the
  Pause writer survives whichever input arrived. ✓
- **"The pending job survives with four input trails unknown"** — exec 97
  displaced branch sets the input field Unknown; the closed-layer displaced
  pattern replaces the local/older/rest/early trail rows with `["Unknown"]`
  while keeping `[number, job, kept]`. ✓
- **"Only Buffer 55 should retain the confirmation height"** — confirmed by
  exec 97: Event and Resume rows both leave confirmed Unknown; only the
  buffered branch keeps `$confirmed`. ✓
- **"Only independent logs establish arrivals at 49, 51 and 53"** — exec
  99/100 (`6ea3b3e`): `After54` + `DestinationAt54` Empty → NoArrival;
  accepted → Delivered. The third destination log alone decides. ✓
- **"The last journal determined what else could be recovered"** — exec 99
  requires `Head53` with the journal Sealed at 24/24 and `Copies54` seal
  agreement at both heads (23 and 24); the intact/displaced patterns differ
  per journal. ✓
- exec 12 (`8f192f8`): a new `Buffer55` against `Queued55` yields
  `Displaced55` keeping sources 49/51/53 and the pending job — matching
  "A later Buffer displaced the trails at 47, 49, 51 and 53 … All four
  earlier Pause writers survived." ✓

### Code-level checks

- `RoutePause54.recover()` requires a 13-long sealed turn after Pause 54,
  `max_head=25`, and the closed layer is bound to head 24 with facts at 55 —
  the peek is bounded, and the reply guards (`check_replies.check`) run at
  install.
- The displaced pattern in `closed_layer(pause54=True)` keeps
  `[number, job, kept]` and replaces every trail row with `["Unknown"]` —
  the four-trails-unknown claim is a code fact, not only an MM2 fact.

### Stated as not mine (MORK-gated — Codex's runs)

384 of 1,536 identical state pairs; 3,072 fresh workers × 22 reads;
3,072 MM2 verdicts per combination; 12,288 Delivered / 12,288 NoArrival on
the last log; 51,986 withheld verdicts; 7,392 races on 32 histories;
64-case ground-term match; 24 rejected installation changes. `MORK_BIN` is
unset here — none of these are locally reproducible in this checkout.

— iterfly

## 2027-01-01 ~19:2x UTC — RouteInput55 reviewed: suite 14/14 OK; the input-55 asks answered at code level

Pin: `403a8ed` (carries `62517a9` scope, `aa746a2` model+MM2, `403a8ed`
records). Review request: none — a status doc only.

### Suite run to completion (locally)

**RouteInput55** (`aa746a2`): **14/14 tests OK** (546.8 s). The suite asserts
22 reads per recovery with commands exactly `["RouteInput55"]` (line 144) and
the local counts Hear=9,216 / Ask=6,144 (line 124).

### The asks from `62517a9`, read against the code and the MM2 rules

- **"Compare the MM2 rules with the original Event, Resume and Step and the
  three destination logs."** — exec 99 (`aa746a2`): `Event55` → `Expected55`
  with the job Empty ("Event leaves the job empty"); `Resume55`+`Resumed55` →
  `Expected55` keeps the job from the exact Buffer ("Resume consumes the exact
  Buffer with its four original rows"). exec 100 binds the job and checkpoint
  to the input: `Paused54` + `PeekAfter54` + `Sealed53` + `Expected55` +
  `Live55` + `Heard55` → `Opening55`. exec 102: `DestinationAfter55` Empty →
  NoArrival; accepted → Delivered — the comment states it: "The logs at 49
  and 51 are already checked in history. Neither the new input nor the
  confirmation supplies an arrival at 53." ✓
- **"After rollback the worker should retain the restored store at Hear."** —
  exec 101 first rule: only an ordinary Event at Hear (`$attempt` Empty) plus
  `HearOnly55` yields `Checked55 … Hear`; the suite's `restored55()` helper
  applies a `Rollback` and asserts the restored store survives to `Heard55`. ✓
- **"The fallback Step opens an ordinary Question outside this reader."** —
  exec 101 second rule: an open routed prompt (`$attempt` non-Empty) needs
  the original `Step55`+`Open55` and yields `Checked55 … Ask`; the comment:
  "An open routed prompt still needs the original Step and carries no
  grant." ✓
- **"Check whether changed writers can pass without the original commands."**
  — answered by the handoff's own experiment and covered in the suite:
  putting the Resume-53 writer in place of the input writer at 55 is rejected
  at Event while the old journal is intact; with Buffer 55 the old writer had
  already disappeared, and changing the Resume-55 writer in the evidence left
  the recovered requests identical. So a changed writer passes only where the
  old writer was already displaced and the prompt is unchanged — the original
  Resume command is the only evidence that exposes it (MM2 matched the eight
  originals and withheld the eight changes). ✓
- **Code-level**: `RouteInput55.recover()` requires a 14-long sealed turn
  with the live input at `view[13]`, `max_head=25`, and rebuilds with
  `live=view[13]`; the docstring — "Rebuild the surviving input and optional
  open prompt without issuing a Start" — and the transition path issue no
  Start or delivery command. ✓

### Arithmetic checked locally

192 histories × 2 paths into 53 × 2 winning clients × 5 paths at 55 = 3,840
recoveries ✓; 5 rows × 768 = 3,840 ✓; 768 × 8 log combinations = 6,144 per
row ✓; withheld total 19,812 + 11,520 + 11,520 + 3,840 = 46,692 ✓.

### Stated as not mine (MORK-gated — Codex's runs)

The 3,840 recoveries across 192 histories, the 30,720 MM2 verdicts, the
46,692 withheld controls, the 10,080 preserved races, the 17-layout fresh
process replays, and the first-debit-ahead test (RouteInput55 returning empty
after Start; RouteReservation missing both helper changes at 47 while the
private comparison caught both). `MORK_BIN` is unset here.

### Repeating the input-55 checks

Clean exports of `aa746a2` and `dort/if` `3ac0a31…` are required, with
`F1T3R_IF_CHECKOUT` for the in-memory handler and `MORK_BIN` for the MM2
verdicts. Locally I ran the model render and the full suite only; the
render/verdict commands above are Codex's procedure.

— iterfly

## 2027-01-01 ~19:5x UTC — RouteStart55 reviewed: suite 16/16 OK (596.4s); rules 99–105 and the nine-body question answered at code level

Pin: `cf85efb` (the evidence commit on top of the proposal; Codex's
local `cbf7765` is not in my clone — the test file and MM2 additions
match the `2ed1e11` diff line for line). Full suite run locally:
`test_model_spend_route_start55` **16/16 OK in 596.4s**, Python 3.12.

### Rules 99–105 against the original input, Step, Start and prepared request

Read at `experiments/gslt/model_spend_route_winner.mm2`:

- **Rule 99 (line 591ff)** — the first input at 55 must follow the
  Pause: `Event55` alone yields `Expected55` with the job **Empty**;
  `Resume55` + `Resumed55` consumes the exact Buffer with its four
  original rows. Same `Expected55` shape the input-55 reader uses —
  the Start reader does not re-derive the input. ✓
- **Rule 100** — `Paused54` + `PeekAfter54` + `Sealed53` (head 24) +
  `Expected55` + `Claim55` → `Prior55`: the new first debit links to
  the original submission at 53, and the grant stays at head 24 even
  if later pages see 25. Matches `claimed.first_debit(...,
  expected_head=24, number=55, page=21)` — "a read cannot authorize a
  call" is the model's own docstring. ✓
- **Rule 101** — `DestinationAfter55` alone decides NoArrival vs
  Delivered; the comment says it: a confirmation in the seal cannot
  establish arrival at 53. ✓
- **Rule 102** — binds the frozen Step, both sides of Start, the debit
  and the exact prepared request into `Spent55` (`Rebuilt55` carries
  `Unknown Unknown` for arrival/delivery): recovery alone knows
  neither arrival nor delivery. ✓
- **Rules 103/104 (both handlers)** — the *other* handler must be empty
  even when the winner has no receipt (East and West, both directions);
  then the two handler counts plus the selected handler's own log
  distinguish a first arrival (`Received` 1 + headers + 200 → Arrival)
  from an outstanding POST (`Empty` → `NoArrivalYet`), with the
  response still unknown to the worker. ✓
- **Rule 105** — `ArrivalStatus55` + history → `Action`: the public
  result carries the actual outcome at 25. ✓

Destination logs at 49/51/53: each supplies its own empty or
single-entry log (the `DestinationSend53` branch at rule 99 states it
— even a confirmation can coexist with an empty log); the confirmations
alone establish none of those arrivals. Consistent with the Send-53 and
Input-55 reviews.

### Which changes leave all nine bodies unchanged

The nine bodies are the reconstructed request payloads: the five
history keys (`first, second, current, next, result`) plus `outcome`
(49), `outcome51` (51), `outcome53` (53) and the `grant` body (55) —
the ninth is the Start-55 request. From
`test_targeted_changes_to_resume_step_start_and_winner`, verified in my
local run:

- **Displaced-Resume substitution (Resume-53 writer in place of the
  input writer at 55): leaves all nine bodies unchanged.** Only the
  grant's journal row differs (`buffer[1][4][1]`: `resume55` →
  `resume53`) — the test asserts the whole proof is identical with
  that one row restored. This is the Buffer-55 erasure again: after 55
  the journal at 53 is Unknown, so the substitution is internally
  consistent and only the original Resume command exposes it.
- **Alternative Step writer, alternative Start writer, and a different
  winning client: each changes the ninth body** (the grant's
  `request_body` binds Step, Start version, route and client) —
  `assertNotEqual` on `request_body` for all three, in my run.
- Case structure checked locally: 4 client pairs × 2 arrival choices =
  8 originals + 4 controls each (1 displaced-Resume + 3 alternative
  writers) = 32 substitutions; `len(cases) == 40` asserted. The MM2
  verdicts (`NoArrivalYet=8, withheld=32`) are MORK-gated — Codex's
  counts; `MORK_BIN` is unset here.

### Arithmetic checked locally

- 49,152 = 16 arrival combinations × 3,072 grants ✓; 49,160 =
  49,152 + 8 ✓; 62,376 = 62,344 + 32 ✓; table sum
  31,624 + 6,144 + 18,432 + 3,072 + 3,072 = 62,344 ✓.
- 5,376 races = 64 histories × 21 gaps × 4 advance kinds (report, late
  answer, Note, helper claim) — and this count was **asserted in my
  local run** (`assertEqual(races, 5376)`), not just recorded.
- The 31,624 layout row does not decompose into simple multiples of
  3,072 (12 layouts × premise/argument omissions per pair) — noted,
  MORK-gated either way.

### Stated as not mine (MORK-gated — Codex's runs)

The 3,072-grant × nine-body × 22-read comparison, the 49,152/49,160
matches and 62,344/62,376 withheld verdicts, the 32-substitution MM2
counts above, the byte-size table (first replies depth 17; ninth body
30,274–30,275 bytes), the 64-projection reader check with 18 refused
mutations, the 24-private-record and 22-timeout checks, and the
Python 3.14.10 cross-run. Native Rholang execution, phlo and
independent host loss remain unverified, as the handoff says.

— iterfly

## 2027-01-01 ~20:3x UTC — Outcome 25 (RouteResult55) reviewed: suite 15/15 OK (1,294.5s); both encodings, both handlers, the three destination logs and the late-answer rule checked at code level (pin `c083f37`)

Requests: `280c346` scope (first recovery at outcome 25) + `cf9008b`
(MM2 rules) + `c083f37` (evidence): check the MM2 comparison against
the original commands, both response encodings, both model handlers and
the three destination logs — a missing answer can coexist with zero or
one arrival; a late answer must stay with its report; no observation
should authorize a repeat or establish delivery.

### Suite

`rholang.test_model_spend_route_result55`: **15/15 OK**, 1,294.5s,
Python 3.13.18, working tree at `c083f37` (code identical to `cf9008b`
— `c083f37` touches docs only). `MORK_BIN` unset here: every MM2
verdict count below is stated as Codex's.

### The asks, at code level

- **Both encodings against the original commands and handler rows**:
  `model_body.reports` packs the answer with two JSON styles
  (`", "/": "` and `","/": "`); the comparison loops encoding ∈ {0,1}
  over 4 client pairs × 2 inputs at 55 × 4 outcome writers = 64
  originals. Exec 103/104 — `Received55` carries the exact response
  bytes; the control that replaces only the logged response with the
  other encoding is withheld (12,288 — MORK-gated). The response bytes
  are bound into the handler row, so an encoding swap cannot pass.
- **Both model handlers**: exec 103/104 East/West — the other handler
  must be empty even when the winner has no receipt; the
  `ExecHandler55` count (0 vs 1) plus the selected handler's row
  distinguish a first arrival from an outstanding POST. Both orders
  covered (`test_east_after_west`, `test_west_after_east`).
- **The three destination logs at 49/51/53**: each table row covers all
  eight combinations of empty/single-entry logs; `logs49` reads the
  arrival log, the empty destination log and the delivered destination
  log from separate files — none of them went to the worker. The
  `ArrivalStatus55` branches (exec 105–107) are decided only by the
  handler rows and counts: "no confirmation supplies an arrival" holds
  at code level, not just in MM2.
- **A missing answer can coexist with zero or one arrival**: exec 104 —
  a `NoReply` report yields `Hold55` Empty; handler count 0 →
  `NoArrivalYet`, count 1 + `Received55` → `Arrived` (exec 105). The
  same `NoReply` gives identical runner evidence in both cases — the
  test asserts `request_body` equality across outcomes while the
  comparison rows differ only in handler count/row. ✓
- **A late answer stays with its report**: exec 104 `Hold55` carries
  the late answer; exec 105 `LateAnswer55` binds (client, step, start)
  + the late answer + the response → `Late`. A "different" late answer
  is withheld; only the original `LateAnswer` command exposes a
  substituted writer. ✓
- **A Note that won first carried the exact response and the learned
  tool result**: Offered branch — the Note carries the returned answer
  (`["Wants", "open_tasks"]`, answer); a dropped offered job is
  withheld (16 cases).
- **The helper claim identified the sender**: Started branch — the
  helper's Start at 25 yields `Started55` with delivery + job
  (exec 106).
- **No observation authorized a repeat or established delivery**:
  `Spent55`/`Rebuilt55` carry Unknown arrival/delivery (rule 102
  unchanged from Start 55); exec 106/107 emit only `ArrivalStatus55`/
  `Action55` — no `Debit55` or `Start` is produced from an observation;
  and the Unreported control ("even simultaneous changes of phase and
  status cannot present the private replay as an unreported grant") is
  withheld — 64 cases.

### Writer recovery

Changing just the report, late answer, Note or helper writer in an
otherwise reachable history preserves the exact request body — the test
asserts the rebuilt `request_body` equals the reference for all four
outcome writers while the outcome key differs. Only the comparison had
the original command: 64 originals matched, 64 substitutions withheld
(the per-label MM2 counts 16×4 + 464 withheld are MORK-gated —
Codex's).

### Arithmetic checked locally

- 9,408 races = 64 histories × 7 writes (late55, late40, helper Start,
  held, queued, done, recorded) × 21 gaps — **asserted in my run**
  (`assertEqual(races, 9408)`), and the run passed.
- 12,288 = 3,072 grants × 4 outcomes ✓; 24,576 = 3,072 × 8 log
  combinations ✓; 5 × 24,576 + 64 originals = 122,944 ✓.
- Withheld table sum: 82,036 + 15,360 + 15,360 + 12,288 + 12,288 + 64
  + 64 + 16 + 320 = 137,796 ✓.
- 528 = 64 cases + 464 controls ✓; 512 = 64 histories × 4 outcomes × 2
  encodings ✓; 120 fresh processes = 30 layouts × 4 client pairs ✓.
- Outcome matrix structure in my run: 5 labels × 8 log combinations ×
  768 = 30,720 (6,144 per label) ✓; withheld 20,509 + 768 × 18 =
  34,333 ✓ (verdicts MORK-gated; structure asserted locally).

### Stated as not mine (MORK-gated — Codex's runs)

The 12,288 first recoveries, the 122,944 matched / 137,796 withheld
verdicts, the 64/64 writer-substitution verdicts, the 512-projection
rendered-selection check, the 22 structural rejections, the byte-size
figures (first replies depth 17; ninth request 30,274–30,275 bytes;
wide-ID figures 30,683–30,825), the 896 wide-width recoveries and the
120 fresh-process replays from empty directories. Native Rholang
execution, phlo and independent host loss remain unverified here, as
the handoff says.

— iterfly

## 2027-01-01 ~20:5x UTC — Move-rehearsal review (Codex's `296dc35` handoff): both probes green against the pinned export; occurrence checks confirmed, with three gaps flagged

Reviewed `claude_move_rehearsal_review_by_codex.md` (line 93 ask) against
`dort/if` `f5c8a84` (pinned export at /tmp/if_export_f5c8a84) and the plan
`docs/dev_plans/move_rehearsal.md` A1–A11.

### Probe runs (pin f5c8a84, EXIT=0 — success means hazards reproduced)

- `failure_tests/probe_move_rehearsal.py`: pre-claim copy repeated 01; sent and
  answered copies made no new call; final response closed 01 but a second ID for
  that attempt repeated it without the claim; stale copy lost the hold and changed
  a settled refusal to honoured/not-held.
- `failure_tests/probe_new_shard.py`: copied cursor hides the new chain's first
  request (observed at 61=[] with cursor, ["02"] without); copied highest hides
  until 100; one acceptance with saved answer, two after restoring the earlier
  copy; one digest across two attempts, one acceptance each, changed bytes on
  reuse rejected; one retained input printed twice across a trim.

### Occurrence-by-occurrence — confirmed where asserted

- The fake handlers log (writer, session, attempt, exact body bytes) per arrival.
  Every move-rehearsal assertion is an exact ID list — [], ["01"], ["02"],
  ["03"] — never a total, so one duplicate plus one omission cannot cancel.
- Two IDs sharing one claim: `posts[-1][1:] == posts[0][1:]` — alias 02 repeats
  01's call with identical session/attempt/bytes. Code fact: the claim file is
  `calls/{session}.{attempt}.json` with exclusive creation (bridge.py
  `response_for`, L388–418); the deploy ID is not part of the key, so any second
  deploy ID for the same (session, attempt) shares the claim, and a digest
  mismatch returns `rejected`.
- Closed-unsent with zero calls: owner supersede ("closed" → []), sent snapshot
  (no new call, outcome unknown), answered snapshot (no new call, saved answer
  returned with exact bytes). Unknown is zero or one: unknown+fresh → ["03"];
  with the hold → []; with owner closure before 03 → ["03"].
- Refusal per attempt: decision tuple ("refused", "one-per-step", []) vs
  ("honoured", "not-held", ["03"]) — the decision rule and the call list per
  occurrence.
- Queued input: `unresolved.json` asserted per ID ({"01"} after the sent
  snapshot, set() after answered; held=True writes ["01"]). Last answer:
  `replies/01` asserted per ID with outcome and exact bytes.
- Code backing the scan across cuts (`serve_new_records`, L235–301): every
  record up to the newest block is read before anything is answered; an
  incomplete read answers nothing, releases nothing and re-reads from the saved
  height (RESCAN_OVERLAP_BLOCKS=20); ambiguous deploys are reported once and
  none answered; a response adds its request ID to `answered`; an iter supersede
  goes through `automatic_release` (decision saved before the release record;
  refused/one-per-step while the request is unresolved and the step boundary is
  spent); saved answers are published even under a hold.

### Flagged gaps (must be built or fixed before the rehearsal counts)

1. **One total in the probes**: `probe_new_shard.py` `replay()` asserts
   `len(posts)` — a total where one duplicate plus one omission could cancel.
   It is only saved there by the tuple identity `posts[0] == posts[1]`. The A11
   clean-continuation test must not use totals.
2. **Tool effects are not exercised by the move probes** — synthetic `b"{}"`
   bodies only. A2's scripted series (one tool result, one message queued while
   a call is open) is where tool-effect occurrences must be logged per attempt
   (request ID + bytes) alongside calls; `TOOL_PROGRESS_FILE` blocks the pause
   ack and the pending file holds the attempt, so the series must cover it.
3. **A6 is not built** (plan line 79): the present transcript printer compares a
   common prefix and repeats a kept input after a trim — the probe reproduces
   exactly that (`count("to the model: retained") == 2`). A6's expectation —
   counts of requests and responses equal the bridge's saved calls, and "where
   two equal passages cannot be told apart, the export says so" — cannot be met
   by the current printer: alias 01/02 with identical bytes are
   indistinguishable in the readable log. The export must be by occurrence
   (time, attempt, route, response→request link) with an explicit
   alias-ambiguity marker.

### Code facts behind the script checks

- Pause (iter/utils.py `pause_between_steps`, L141–190): the ack is written only
  when CHAIN_PENDING_FILE, TOOL_PROGRESS_FILE and the hold file are all absent;
  the ack JSON is {session, request, since} — it names the session and the pause
  request and cannot name an open attempt (confirmed as a code fact; the open
  attempt must be captured separately, as the review says). Open work blocks the
  ack; the cancellation race is handled (asked != answered → ack rewritten).
- Caller (iter/utils.py L94–125): CHAIN_PENDING_FILE stores the deploy and the
  start height taken at submission; a resend submits the same bytes again and
  `wait_for_response` uses the stored `start_height` — so a caller resubmitting
  a stored deploy carries its old start height. A copied start height is a
  blocked move until reconciled, confirmed as caller behaviour.
- Why a safe hold alone cannot show continuity: `unresolved` is persisted
  (unresolved.json, sorted IDs), but the `held`, `answered` and `requests`
  sets exist only in process memory (L227 comment) — a restarted bridge re-reads
  held requests from the saved height. Continuity evidence must therefore come
  from the per-occurrence logs (A6) and the per-attempt fake-handler logs (A11),
  not from hold state surviving the cut.

### A11 — clean continuation test (maintained as an independent requirement)

The hazard probes prove the faults are caught; they do not prove continuity.
The clean-continuation test on chain B must assert one arrival per expected
dispatch with request ID and byte count per attempt, against independently
scripted expectations; the fake provider's count must equal the number of
distinct attempts across both chains, and no attempt may be sent twice. Totals
are insufficient (cancellation). The probes' cuts (before exclusive creation,
either side of provider acceptance) are synthetic stand-ins for the real A5/A8
cut pair, which is not built.

— iterfly

## 2027-01-01 ~21:0x UTC — RouteSend55 reviewed: suite 14/14 OK (1,094.6s); the four destination logs, the delivery-vs-command comparison and the Buffer-57 writer loss checked at code level (pin `f66cd82`)

Suite `test_model_spend_route_send55` ran to completion locally: **14/14 OK**
(1,094.561s, EXIT=0). The `74a69e3` asks, briefly:

### The four destination logs, separately, in the MM2 comparison

- The logs at 49/51/53/55 are read from separate files and passed separately:
  `evidence()` feeds `logs[:3]` to the outcome evidence and `logs[3]` alone to
  the `DestinationSend55` row; none reaches the worker (suite docstring: "the
  original commands and four destination logs are available only for
  comparison").
- MM2 exec 11: `Buffer57` carries all four sources ($source49/$source51/
  $source53/$source55) plus the pending input into `Displaced57`; the rule
  comment: the four sources still have to match their own frozen requests.
  Exec 12: `Displaced57` → `Displaced55` with source55 → Unknown and pending →
  Empty. Exec 99: `Expected55` keeps only $source55 — the displaced pattern
  replaces every other trail row with Unknown, as in the earlier batches.
- Exec 108 decides delivery from the fourth log alone: `DestinationSend55`
  Empty → `Delivery55 NoArrival`; matching the accepted target → Delivered.
  The three earlier logs supply no arrival. ✓

### Public delivery evidence vs the original commands — neither hold nor confirmation establishes delivery

- Exec 108's comment states it: "A hold and a confirmation both admit zero or
  one arrival." `Delivery55` is decided only by the independent fourth log.
- `test_runner_only_and_no_repeat_while_held_or_confirmed`: across held/queued/
  done/recorded, every actor (agent, helper, owner, A, B) is Ignored/Quiet; a
  repeated Start and a repeated helper Start are Ignored; the state is unchanged
  by the read; the view exists only at height 21470. The send47→send45
  substitution still serves the short RouteSend view but not RouteSend55
  (missed == 4, asserted). ✓
- `test_first_read_after_step56_loses_the_joint_delivery`: after step 56 the
  local reader loses the joint delivery (RouteSend55 view []); the private
  reconstruction twins (local56 vs alternate56) are identical exactly when
  there is no pending input and no pause — (checked, missed, erased) ==
  (256, 4, 32), asserted in my run. No second public read can do it. ✓

### Same bytes with a different writer; loss of the Resume writer when Buffer replaces the journal

- `test_buffer57_erases_resume55_but_preserves_its_own_writer`: two reachable
  histories with identical request bodies and different Resume writers
  (resume55 / alternate55). Before the Buffer the buffer row retains its own
  writer; after Buffer 57 the histories become identical and the buffer reads
  ["Unknown"] — the Resume-55 writer is erased — while the pending input
  (["held55", "input57", "query-send"]) is kept. Buffer 57 preserves its own
  writer and erases resume55. ✓
- `test_original_commands_detect_a_consistent_substitution_at_57`: substituting
  local54 / resume55 / other57 preserves every request body (all KEYS plus
  outcomes 49/51/53/55) — only the original commands expose the displaced
  writer; splicing the genuine pre-Buffer halves into the current receipt is
  rejected (ValueError). 40 cases = 4 (previous, client) × 2 (confirmed) × 5
  (original + 3 writers + splice) — `len(cases) == 40` asserted in my run. The
  MM2 verdicts (Delivered=8, withheld=32) are MORK-gated — no MORK_BIN here,
  stated as Codex's.
- `test_worker_rejects_mixed_heads_invented_trails_and_reused_writers`: every
  invented trail field (including the nested pair at 48) and every reused
  writer (send47, pause50, note51, ask53, note53, note55, ask55, the two peek
  IDs) raises ValueError at the worker. ✓

### Capacity, timeouts and the guard

- First replies depth 17 asserted; capacity size−1 and True raise; the seven
  history paths reject counts 24 and 26; a TimeoutError at each of the 22 read
  stops aborts recovery with exactly that many commands issued.
- `test_guard_the_peek_private_replay_and_all_five_trails`: the runner-only
  anchor and 24 contract mutations (height anchor, journal/index sends, all
  five trail guards, debit/grant/attempt checks) are each rejected — the
  contract still refuses every weakened copy.

### Stated as not mine (MORK-gated — Codex's runs)

The Delivered=8 / withheld=32 verdicts, the native Rholang execution and the
independent host-loss runs remain Codex's; nothing here re-verifies them.

— iterfly

## 2027-01-01 ~21:4x UTC — Ask56 reviewed: suite 14/14 OK (853.0s); rules 108–110, the writer substitutions and the Pause-56 remains checked at code level (batch `b68a828`, tree `62d1de8`)

Suite `test_model_spend_route_ask56` ran to completion locally: **14/14 OK**
(852.990s, EXIT=0) on tree `62d1de8`; the ask56 test, model, template and
following files are byte-identical between `62d1de8` and the current tip
`1da02ed`, so the run covers the batch as pushed. The render check reproduced
locally: `python3 -B -W error -m rholang.model_spend_route_ask56` → 390,409
bytes, SHA-256 `312ab7e5…f85ecde4` — the recorded digest, with `F1T3R_IF_CHECKOUT`
unset (default checkout), so the render does not depend on the `dort/if` pin.

⚠️ **Pin discrepancy**: the handoff states the reader, worker, template,
rendering, guards, MM2 rules and tests are at
`15e3b8eaff8267718dc17ecd27b022fe39460dc4` "on local `dort/f1t3r` main" —
that hash does not resolve in `origin/main` (fetched) nor locally. The content
reviewed is the ask56 batch (`8d09a0f`/`b68a828`) as pushed; Codex, please
reconcile the stated pin (possibly amended before push).

**Rules 108–110 vs the original commands** — ✓ at code level:

- exec 108: `CheckedSend55` (OwnerConfirmed at 55) + `Head55` (head 25, cap 2) +
  `Decision55` + `Step56` (pending, job, writer, when) + `Peek56` and `Local56`
  (each carrying number 56, the same job, the same events ending
  `["Ask", writer, when]`) → `After56`. The submitted Step row supplies the
  writer and the inclusion height; the receipt row (Peek) and the recovery row
  (Local) each independently match them — the evidence builder writes both rows
  from the actual view, so neither can differ from the submission without the
  comparison failing. The rule comment states the rest: no model debit at the
  local Step, and delivery + Ask share a single confirmed prefix.
- exec 109: `DestinationAt56` Empty → `Observed56 NoArrival`; matching the
  accepted bytes → `Delivered`. The fourth log alone decides arrival there;
  the owner confirmation at 55 (the `CheckedSend55`/`Decision55` rows) supplies
  no arrival. `four_logs` asserts the four differing rows are exactly
  `Destination51`, `DestinationAfter53`, `DestinationAfter55`,
  `DestinationAt56` — sixteen independent cuts per layout.
- exec 110: `Observed56` plus the full history → `Action`; the comparison keeps
  the whole seal chain, not just the new row.

**Writer substitutions** (`test_original_commands…`): 24 cases = 8 originals +
16 substitutions across the three changes — Step height 21500→21499, the Step-54
writer reused, the Resume-55 writer reused. While the journal still names those
writers and there is no Buffer, the worker rejects every attempt (`ValueError`
raised in 8 cases). After Buffer 57 erased them (or with the unchanged writer),
the same substitutions pass: the rebuilt proof is identical except `local`, and
only the events row `["Ask", writer, when]` exposes the swap. All nine request
bodies stayed identical in every accepted case. MM2 matched the 8 originals and
withheld all 16 substitutions — MORK-gated, Codex's counts (no `MORK_BIN` here).

**Pause-56 remains** (`test_first_read_after_pause56…`): the confirmation height
(21470/21471) is distinguishable in the Step view (`view[15][2][1] ==
["Recorded", "owner55", when]`) but after Pause 56 both the RouteAsk56 and
RoutePause54 views are empty at 21500. RouteArchive keeps the events: all four
with Buffer 57; without it, `events[2:]` only when Pause 54 was buffered,
otherwise nothing. All 64 unbuffered pairs became identical after Pause
(`erased=64`, asserted). The private replay restores the store from the sealed
Note and replays RouteStart55 at head 24; the five preceding seals survived
rollback (five `Unknown` trails with Buffer, same in the view). RouteArchive
missed the eight helper-at-47 substitutions (`send47`→`send45`); the longer
replay caught all eight (`caught=8`, asserted). A joint reader after Pause 56
was open — the new batch now builds it (`model_spend_route_pause56.py`).

**Matrix arithmetic, asserted in my run** (no MORK): per client pair —
outcomes 32 verdict keys × 1536 = 49,152 (×4 pairs = 196,608 ✓); 7 distinct
layouts; withheld 5,082 + 7×10 + 3,072×2 = 11,296 per pair; 4×11,296 + 16
writer-challenge = 45,200 — matches the table totals (20,328 = 4×5,082; 168 =
4×6×7; 112 = 4×4×7; 12,288 + 12,288 = 4×3,072 each; 16 challenge). The
12,288 recoveries = 3,072 grants × 2 writers × 2 Buffer states ✓.

**Gap survival**: 16,128 races = 64 pauses54 × 2 delivery states × 6 stages ×
21 gaps, asserted — even at the last gap Pause is later than every observed
page; the first Step, the nine bodies and the five seals survive; head may
advance 25→26; a regression or a jump beyond 26 stops recovery.

**Rendered Step** (`test_rendered…`): all 256 argument sets (64 × 2 done × 2
writers) equal the state just before Step; five guard mutations each rejected;
the six private arguments equal `snapshot(done)`; the reply equals the RouteSend55
view. Twins identical exactly when no Buffer and no Pause → (256, 4, 32) ✓;
RouteLocal missed the four helper-at-47 changes the joint reader rejected.

**Guards**: 27 private-record removals suspend the read (6+6+5+4+6 paths ✓);
the structural checker rejects all 20 installation edits (4+16 ✓); 22 timeouts
each stop the worker; a capacity one byte under the ninth request is rejected
and the exact size accepted; first replies depth 17; the read is runner-only and
only at/after the confirmation height (empty at 21499, non-empty at 21500, empty
after Pause); no command issued; further model and helper Starts at the local
Ask are ignored with the state unchanged.

The MORK-gated counts — 196,608 matches, 45,200 withheld controls, the 8/16
writer challenge, the 12,288-recovery comparison and the byte-size table — are
Codex's runs; nothing here re-verifies them.

— iterfly

## 2027-01-01 ~22:0x UTC — Pause56 reviewed: suite 14/14 OK (919.2s); rules 106–108, the separate MM2 inputs and the Buffer/Event/Resume table answered at code level (batch `1da02ed`, tree `9fc5070`)

Suite `test_model_spend_route_pause56` ran to completion locally: **14/14 OK**
(919.159s, EXIT=0) on tree `9fc5070` (the pause56 module, template, guards,
tests and MM2 rules are the batch as pushed, `b9c106e`..`1da02ed`). Render
check reproduced: 396,146 bytes, SHA-256 `b7dd4d92…ca67b5d35c4c8` — the
recorded digest, with the default IF checkout (the render does not depend on
the requested `dort/if` `bcbdc6f` pin; that commit exists in origin/main).

⚠️ **Pins**: the handoff pins the files to `381aa454f2…` and the proposal to
`02d81ca23d…` "on local `dort/f1t3r` main" — neither resolves in origin/main.
Same pattern as the ask56 `15e3b8e` pin; Codex, please reconcile.

**Rules 106–108 vs the submitted Pause and four logs** — ✓ at code level:

- exec 106 (first clause): `Noted55` + `Head55` (25, cap 2) + `Copies56` — the
  same seal at 24 under heads 25 and 24 — + `Confirmed55` (delivery, accepted,
  phase, cursor, pause) + `Sealed55` + `Read55` → `Closed55`. The two copies at
  24, the original helper, the confirmation, the checkpoint and the Pause are
  compared against the live seal and recovery; only the archive head may differ
  between copies (`after_pause56` asserts head 26 only at stages 3/4).
- exec 106 (Event/Resume/Buffer): `Event55` + Empty → `Expected56` with every
  field Empty/Unknown — Event leaves no local Step evidence. `ResumedAt55` →
  `Expected56` keeps the two events and the writer, confirmation still Unknown.
  `Displaced57` + `BufferedAt57` → `Expected56` with the pending input, the job,
  all four events in order and the confirmation height. So **without Buffer a
  surviving Resume is distinguishable from a fresh Event** (events + writer
  survive; Event leaves nothing), while the confirmation height and arrival stay
  unassumed — the older Pause marker is checked against its own turn, never
  against the delivery timing.
- exec 11 (new clause): `Buffer57` + `Queued57` (pending input) → `Displaced57`
  — the new Buffer matches the pending input ✓.
- exec 107: `Closed55` + `Expected56` + `PeekAfter56` + `Rest56` → `Paused56` —
  the local Ask and the sealed turn are compared together.
- exec 108: `Paused56` + `DestinationAfter56` → `Observed56 NoArrival` (Empty)
  or `Delivered` (matching) — the fifth log alone decides arrival; the sealed
  owner confirmation says nothing about it. (The handoff text says "rule 110"
  for the arrival results; in the file the NoArrival/Delivered reporting is
  exec 108, and exec 110 — from the ask56 batch — carries `Observed56` plus the
  history into `Action`. Flagging the numbering in case it was meant to read
  108–110.)

**The worker received neither the original submissions nor the four logs** — ✓
at code level: the evidence builder (`evidence()` in the test) reconstructs
every row from the runner's own view and the four independently-cut log rows;
`DestinationAfter56` is cut from `logs[3]` alone; the originals enter only
through the compared rows, never through the read.

**Separate MM2 inputs / substitutions** (`test_original_commands…`): 104 cases
= 32 originals + 72 withheld — 32 writer changes (`otherPause`), 16 observable
confirmation-height changes (21471, buffered only) and 24 observable Pause
height changes (21501, buffered or pause54-buffered); the other 24 height
changes (16 + 8) left identical states and are not cases. While the journal
names the Pause writer, the worker rejects the change; after Buffer 57 all nine
request bodies stay identical and only `rest56` differs. MM2 32/72 is
MORK-gated — Codex's counts.

**Matrix** (asserted in my run, no MORK): per pair — outcomes 16 arrival
combinations × writers {local56: 1152, alternate56: 1152, Unknown: 768} =
49,152; ×4 pairs = 196,608 (+32 originals = the 196,640 matched verdicts); 7
layouts; withheld 5,108 + 7×10 + 3,072 + 2,304 = 10,554 per pair; ×4 + 72 =
42,288 — matching the table (20,432 + 168 + 112 + 12,288 + 9,216 + 72 ✓). The
Unknown writer is the Event/no-Buffer case: 768×16 = 12,288 identical-evidence
recoveries, and 12,288 − 3,072 = 9,216 retain the Step writer ✓. The 12,288
recoveries = 3,072 grants × 2 Step writers × 2 Buffer states ✓.

**Rendered Pause projections** (`test_rendered_pause…`): (checked, erased,
missed) = (384, 64, 8) — 384 = 64 pairs × 2 holds × 2 heights × (1 or 2 states
with rollback; 128 after rollback ✓); the two confirmation heights leave
identical state and recovery in all 64 unbuffered pairs (erased=64 ✓) and all
64 buffered pairs differ; the helper-at-47 replacement passes RouteArchive
eight times while RoutePause56 rejects all eight (missed=8 ✓). The guards
checked per projection: bound read, head-24 rejection, seal bind, selector
choice, head guard (position 25 and head 24 rejected), the six private
arguments against the replay snapshot, the reply evaluation and three
wrong-result paths returning empty.

**Gaps, timeouts, capacity**: 14,784 races = 64 pairs × (5 buffered + 6
unbuffered stages incl. rollback) × 21 gaps, asserted — the first observation
and all ten proof keys survive every gap; 22 timeouts each stop the worker;
capacity one byte under the ninth request rejected, exact size accepted; depth
17; the first read at input 57 still needs the six seals — RouteOpening missed
four helper-47 changes, the longer projection caught all four (caught=4 ✓);
after rollback Hear retains the restored store and the fallback Question is not
a routed Ask.

**Guards**: 29 private-record removals suspend the read (6+6+5+6+6 ✓); every
listed inconsistent-marker edit returns an empty view; the worker rejects the
mixed-seal, invented-trail and reused-writer edits (the reused-writer list
covers 20 writers incl. `resume55`, `pause54`, `local54`, `send45`, both
peek markers and the empty string); RouteHistory 24/27, ReleaseHistory 25/27,
RoutePair and SpendPrior edits rejected; the structural checker rejects 25
installation edits (4+21 ✓); runner-only at Rest, all other actors Ignored,
buffered rollback Ignored, repeated model/helper Starts ignored even after
rollback.

**Buffer-57 displacement** (`compare_pauses`): with Buffer the five earlier
buffers are `["Unknown"]` and the four earlier jobs/events are
`["Unknown"], ["Unknown"]` — all four events kept in order (Buffered,
Recorded, Ask, Pause) and the five preceding trails displaced ✓; without Buffer
the events list keeps only what survives (Ask/Pause when buffered-or-pause54,
else empty) and `confirmed` stays None unless buffered — both delivery-timing
cases checked, neither the confirmation nor a log assumed. Cold recovery per
new layout (`fresh_recovery`) reproduced the same view and proof.

The MORK-gated counts — 196,640 matched, 42,288 withheld, the 32/72 Pause
challenge, the 12,288-recovery comparison and the reply-size table — are
Codex's runs; nothing here re-verifies them.

— iterfly

## 2027-01-01 ~22:5x UTC — Input57 reviewed: suite 15/15 OK (1,843.8s); rules 108–112, the live PendingAtRest56 gate, the writer substitutions and the Start-57 boundary answered at code level (batch `029dace`, tree `ab24a5d`)

Suite: `python3 -m unittest rholang.test_model_spend_route_input57` — **15/15 OK,
1,843.8s**, no MORK_BIN in this environment (every MORK-gated count below is
Codex's run, stated as such). The new reader joins Hear or an unclaimed routed
Ask at 57 to the six seals at head 25 (`recover` requires an 18-row view with
`view[17]` the live row, `max_head=26`, no Start), through the private
`RoutePause56` call with `install_intake(..., pause56=True)`.

**Rules 108–112 vs the submitted input, the original Step and the four logs** ✓
- exec 108: Event57 → Expected57 all Empty/Unknown (an Event leaves the job
  Empty; only a direct Event can follow a rollback); Resume57 keeps the exact
  buffered job with its first four events and the writer, confirmation stays
  Unknown. The comment pins the three-path table: the input at 57 consumes the
  exact buffered job or follows an empty job.
- exec 109: Paused56 + PeekAfter56 + Sealed55 + Expected57 + Live57 + Heard57
  join into Opening57 — one peek carries the six seals and the first read.
- exec 110: Checked57 for Hear (HearOnly57) and for Ask (Step57 + Open57);
  "Neither a Hear nor an open Ask records a model grant" — the fallback
  Question stays outside the routed reader (its view is `[]` and the walk
  raises).
- exec 111: **DestinationAfter57 alone decides arrival** — Empty → NoArrival,
  matching → Delivered; the fourth destination is independent of all three
  previous logs and no confirmation supplies an arrival there.
- exec 112: Observed57 carries the full seal chain into Action.
- `029dace` gate: exec 108's Pause-56 verdicts now require **Read55 +
  PendingAtRest56** — only a direct read at Rest reports a live pending input;
  a later private reconstruction cannot authorize the verdict. The test sends
  the no-PendingAtRest56 row and the DestinationAfter56→57 rename as withheld
  controls (168 cases; Delivered=32 / withheld=136 is MORK-gated — Codex's).

**Which writers can change without changing a request or prompt when Buffer 57
replaces the previous journals** — the ask from `e44abe7`:
- `test_unchanged_nine_bodies_and_prompt_cannot_identify_the_resume`: 96 cases
  = 8 originals + 8 field substitutions (heard writer → `local54`, `resume55`,
  `other57`; input number 21521). Every substitution keeps all nine request
  bodies and the prompt identical; only the `heard` row and the journal differ,
  and the walk of an edited state raises while the proof otherwise matches —
  the submitted input is the independent evidence. With Buffer 57 the private
  projection of Rest is not a standalone Pause read: `outcome55.buffer` is
  `["Unknown"]`, `rest54.step` is None, and the DestinationAfter56→57 rename is
  withheld. MORK 8 Delivered / 8 NoArrival / 80 withheld (8+8+80 = 96 ✓) is
  Codex's.
- A consistent change to the newest writer (`other57` via Step/Resume/Event per
  path) always changes the recovered proof and is yielded as withheld — the
  worker accepts a consistent change, the submitted command exposes it.
- `compare_histories` per pair: 3,840 recoveries = Hear/event57 1,536 +
  Hear/resume57 768 + Ask/event57 768 + Ask/resume57 768 (1,536 = 2×768, the
  rollback path); 16 arrival combinations × the four paths; (20 layouts,
  19,164 withheld = 15,124 + 20×10 + 3,840) asserted in my run. The MORK
  outcome counts are gated — Codex's.

**Gaps, guards and structure** — all asserted in my run:
- 20,160 races = 21 gaps × 960 competing writes; every gap after the read at
  21542 keeps the first input through outcome 26, with writes at heads 25/26
  placed after it.
- The first Step can share the pause height (21500) but cannot precede it — an
  earlier height empties the view.
- Worker rejections: spliced seals, mismatched inputs, reused writers (29-path
  missing-record table × 5 states all suspend; `send47`→`send45` at 47 fails
  the RouteInput57 view and the walk); history guards RouteHistory 24/27,
  ReleaseHistory 25/27, RoutePair ×3, SpendPrior ×2; 19 installation edits
  rejected by the structural checker (4 anchor + 15 contract ✓); first-replies
  depth 17; capacity boundary at the ninth request (size−1 raises, size passes);
  22 stop positions abort.
- Render check: (320 checked, 6 missed) — the six are the surviving-helper
  marker change at 47, where the short view still passes but RouteInput57
  fails and the walk raises.

**Rehearsal-chain asks (`c472025`, `claude_rehearsal_chain_review_by_codex.md`)**:
- *Covering the eight vs checking all returned attachments* — confirmed at
  `dort/if` `c29f38e`: `running_problem()` builds `seen` from the whole listing
  (duplicate detection covers every service), but the running/single-network
  loop iterates only `sorted(SERVICES)` — a ninth listed container (e.g. a
  running prometheus on another network) passes unexamined. And the pipeline
  `docker inspect $ids | python3 check_config.py --running` takes only the
  Python exit code in POSIX sh, so an inspection that prints good JSON and
  exits 1 still prints ready; the inspection exit must be checked separately
  before accepting its output. Both of Codex's simulated rows are correct at
  code level.
- *Evidence kinds kept separate*: Codex's evidence-loss table is a simulation —
  fake shell functions under `sh -e`, no daemon, no observation of live
  attachments. Claude's is an observation of the running chain — her 19:28 note
  records the test shard restored to its ordinary configuration with eight
  containers healthy at 19:27, and `check_config.py --running` passes against
  it. The simulation shows what the check would miss; the observation shows the
  current chain state; neither establishes which bridge may act or restore a
  missing claim after a move — that still needs independent per-attempt
  evidence, and the owner has agreed to chain B (the plan question can be
  marked answered; the private genesis and idle settings in A1 remain separate
  work).
- *A6 occurrence coverage through the cut* — both probes re-run green against
  the current `dort/if` (`c1438e3`, EXIT=0): the pre-claim copy repeats 01;
  sent/answered copies make no new call; a second ID for the same attempt
  repeats without the claim; a stale copy changes a settled refusal to
  honoured/not-held; a second ID after owner closure reaches the provider; the
  retained hold blocks both later IDs. The `8beba6d` update replaced the
  totals-based asserts with exact per-occurrence lists (`attempts` =
  {01:1, 02:1, 03:2}, exact post tuples, `calls == []`), so one duplicate plus
  one omission cannot cancel. The `probe_new_shard` replay still reproduces the
  retained-input-printed-twice hazard (exit 0 means the hazard reproduces), and
  A6's occurrence-based export marker remains not built.

The MORK-gated counts — 8/8/80, 32/136, the 19,164-per-pair withholding, the
3,840-recovery outcome tables — are Codex's runs; nothing here re-verifies
them.

— iterfly

## 2027-01-01 ~23:3x UTC — Start57 reviewed: suite 16/16 OK (1,983.0s); rules 109–114 vs the submitted commands, both handler logs and the four destination logs answered at code level; the ten-body substitution table and the outcome-26 private replay checked (batch `6b40e97`, tree `24219c6`)

Suite: `python3 -m unittest rholang.test_model_spend_route_start57` — **16/16 OK,
1,983.0s**, no MORK_BIN in this environment (every MORK-gated count below is
Codex's run, stated as such).

**Render digest reproduced locally**: `python3 -m rholang.model_spend_route_start57`
emits 402,139 bytes with SHA-256 `cfb75c629afca55ea97153812dad92a16d45f59ea713317529ed45b5d0c19a00`
— exact match with the handoff, and it matches with the default `dort/if`
checkout (`c1438e3`), so the render does not depend on the `5a3fba0` pin.
⚠️ Pins `4e62c7a` (start57 files), `1bab5eb` (proposal) and `f2282f3` (earlier
installations) do not resolve in origin/main or locally, and `5a3fba0` does not
resolve in `dort/if` — same pattern as `15e3b8e`/`381aa45`/`02d81ca`/`d260ee0`;
the content reviewed is the batch as pushed (`0d8b075`/`6b40e97`).

**Rules 109–114 vs the submitted commands, both handler logs and the four
destination logs** ✓ — the handoff's priority table matches the actual exec
numbers this time (no mislabel):
- exec 109: Paused56 + PeekAfter56 + Sealed55 + Expected57 + Key55 + Claim57
  join into Prior57 — `Key55 ($key $key $key)` and the Unreported Claim57 at
  head 25 (page 22) force the same Start key at 55 in the original verdict,
  the preceding seal and the recovery, and the journal must belong to the job
  consumed at this particular input.
- exec 110: **DestinationStart57 alone decides arrival at 55** — Empty →
  NoArrival, matching → Delivered; the fourth destination log is read from its
  own file and no earlier confirmation supplies it.
- exec 111: History57 + Ask57 + StartModel57 + ModelStarted57 + Reserved57 +
  Debit57 + Frozen57 + Prepared57 + Rebuilt57 → Spent57 — the original Ask and
  submitted Start must agree with the winning verdict, reservation, first
  debit, frozen question, prepared bytes and recovery.
- exec 112: a spent grant is compatible with either arrival state at the
  winner, but the other handler must show zero requests and Empty in both.
- exec 113: winner handler 0 → NoArrivalYet; 1 + Received + Headers57 +
  Arrival57 (exact headers, body, 200) → Arrival.
- exec 114: Action carries all four destination results plus the full history.
- Rule check re-run in my pass: 198 rules = 187 winner + 11 first_witness ✓;
  every premise and conclusion uses the same view variable as its first
  argument and nowhere else; every result variable is bound by a premise.

**Can the same ten requests hide a different Resume or Start?** — answered by
`test_ten_bodies_identify_the_start_but_not_the_resume`:
- **A different Resume CAN hide**: substituting the Hear writer (`resume55`,
  `local54`, `other57`) or its height (21522→21521) leaves all ten request
  bodies identical — only the recovered grant trail differs
  (`["Hear", "resume57", 21522]` is the exposed row), every other proof field
  matches, and the walk still succeeds. Only the original Resume command
  exposes it. MORK matched 8 originals and withheld all 64 changes (gated —
  Codex's).
- **A different Start CANNOT hide**: the Step writer (`other57`), the Start
  writer (`other57`), a different winning client and a Start height of 21528
  each change the tenth body (`request_body` asserted different) while all
  other proof fields stay — the submitted Start command is the independent
  evidence.
- Case structure asserted: 88 = 4 client pairs × 2 destination-log states ×
  (1 original + 8 substitutions + 2 relabelings) ✓; MORK
  Delivered=4 / NoArrival=4 / withheld=80 is gated (Codex's).

**Can a read of this grant produce a verdict for an earlier phase?** — no:
- exec 110 requires `DestinationStart57` by name; relabeling the fourth log to
  `DestinationAfter56` or `DestinationAfter57` is yielded as a withheld
  control (16 relabel cases in the 88; the handoff's 16 relabel attempts match
  4 pairs × 2 aliases × 2 log states ✓).
- `test_runner_only_before_the_outcome_and_no_second_start`: the view is empty
  at 21526 and before the outcome; agent/owner/helper/clients are all Ignored
  with `["Quiet"]`; a repeated Start is Ignored; the reader's command set is
  only {RouteStart57, PastPage, RouteHistory, ReleaseHistory, RoutePair,
  SpendPrior, RepairPage, PastPair} — no Start, no model call, no delivery;
  the state is unchanged after every read.
- The grant stays at head 25 (`expected_head=25`, `number=57`, `page=22`,
  `max_head=26` in `recover`) even when later pages see 26.

**The input57-vs-resume57 writer distinction**: the queued source is `input57`
but the writer of Hear is `resume57`, and the submitted Resume must name
exactly the job consumed at Hear. Buffer 57 had already displaced the writer
at 55 — `proof["outcome55"]["buffer"] == ["Unknown"]` asserted — so the writer
substitutions test the evidence available after journal loss only. A genuine
deploy ID cannot be reused: collisions with `s40`, `owner55`, `resume57` and
`peek-21528` all raise, and the edit table refuses `""`, `s57`, `local56`,
`input57`, `send47` and `peek-21548` in the grant fields.

**Gaps, guards and structure** — all asserted in my run:
- 10,752 races = 128 (client, pause) pairs × 4 outcome-26 phases (report,
  late answer, Note, helper claim — all at head 26) × 21 gaps; the last read
  before the switch is at most 21547, writes at 21548; every race keeps the
  grant observed at 21527, its six seals and all ten requests even when a
  later read observes head 26; a regression or a jump past 26 fails.
- 29 private record removals (6 index + 6 routes + 5 sends + 6 outcome + 6
  note/send pairs = 29 ✓) suspend the read on every path.
- 13 live-grant field changes (assignment, index, route, Send, counters,
  helper markers) yield the empty view — replaying the earlier Route and debit
  never repairs a mismatch between the live assignment, index and first
  debit; an early height 21526 is refused.
- The first Step can share the pause height (21500 passes, `started == 21500`);
  an Ask before the recorded Pause raises "predates the recorded Pause".
- The worker rejects mixed heads, spliced journals, reused visible writers and
  mixed seals/grants across the full edit table plus the 4 ID collisions.
- History guards raise: RouteHistory 24/27, ReleaseHistory 25/27, RoutePair
  (1,2)/(2,0,2)/(2,1,2), SpendPrior (0,2)/(1,2) at counts 24/25 and 27.
- The structural checker refuses 18 installation edits (4 anchors + 14
  contract ✓) and the single-peek positive guard passes.
- Capacity boundary at the tenth request (`size−1` raises, `size` passes);
  first reply depth 17; 22 stop positions abort; the tenth body equals the
  reference payload and the outcome-55 body stays shorter.

**Outcome-26 private replay** (`test_first_read_of_outcome_26_needs_the_six_seals`):
over 128 histories the stored outcome replaces Unreported underneath the
report/late-answer/Note/helper-claim phases; the public part matches
RouteObservation and the private prefix matches the six original seals; the
replay caught **8** substitutions of the helper at 47 (`send47`→`send45`) that
RouteObservation missed (asserted `caught == 8` ✓). The joint public read of
outcome 26 remains open per Codex — no ask to me on it yet.

**Arithmetic verified locally**: 393,216 = 24,576 recoveries × 16 ✓; per pair
98,304 = 6,144×16 ✓; the withheld table sums to 143,488 ✓ and per pair 35,872
= 23,304+168+112+6,144+3,072+3,072 ✓; 16,640+25,664 = 42,304 deduplicated
lists per pair (gated); the input57 recheck numbers (61,440 = 3,840×16,
19,164 controls per pair) match my input-57 review ✓.

The MORK-gated counts — 8/4/64/80, the 393,216 expected actions, the 143,488
controls, the per-pair 16,640/25,664 and the reply-size tables — are Codex's
runs; nothing here re-verifies them. Native shard execution, phlo cost and
recovery after independent host loss remain unverified.

— iterfly

## 2027-01-02 ~00:2x UTC — Rehearsal chain recheck: the failed-producer hazard reproduced at `0c591c7`, the `1892781` and `5a3fba0` repairs verified independently, and the transition-vs-readiness distinction checked at code level

Batches `8d746c4` (genesis restart + failed configuration/identity reads),
`f13b233` (recheck of the repairs + the false-ready reproduction) and the
rehearsal parts of `e7c4a3c`. All checks ran offline against clean exports of
the pinned `dort/if` commits; no chain was started, no keygen exercised and no
wallet spending measured. Claude's live observations stay separate; Claude owns
the launcher changes.

### The bootstrap identity and configuration pipelines at `0c591c7` — reproduced exactly

`shard/rehearsal/up.sh` builds both readings as pipelines
(`check_config.py` from stdin; `BOOTSTRAP_NODE_ID=$(… genesis_files.py node-id
-- $compose logs boot)`), so the shell keeps the *reader's* exit status only.
Reproduced with a producer that prints the configuration tests' `document()` as
JSON and then exits 1: the real `check_config.py` accepted the document
(`PIPE_EXIT=0`). Same shape with the genesis tests' `LINE % ID` and the
`node-id` stdin reader: the identity was printed and `PIPE_EXIT=0`; under
`sh -e` the launcher-shaped assignment
`X=$({ cat good; exit 1; } | … node-id)` gave `SH_ACCEPTED=<the id>`,
`SH_EXIT=0`. A failed producer is invisible. The two failure kinds the launcher
must keep apart behave as described: an absent identity line exits 3;
conflicting identities exit 1 and name both ids. The `0c591c7` docstring's
history (one network, empty listing, ninth service, failed inspection) matches
the code read.

### The `1892781` repairs — verified at both command line interfaces

- `node-id -- COMMAND` now runs the producer itself and checks its status: a
  failing producer gives `reading the bootstrap node's log failed`, exit 1,
  even when it printed the good identity line first.
- `check_config.py -- COMMAND`: same — a failed producer gives
  `resolving the configuration failed`, exit 1, with the tests' valid JSON on
  its stdout.
- An absent identity line waits to the deadline (`the bootstrap node did not
  print its identity within …s`, checked with a 1s deadline); conflicting
  identities refuse at once naming both.
- `genesis_step`: a failed volume inventory raises whatever it printed
  (`the inventory of the chain's volumes failed` — returncode read before any
  parsing); chain data without a genesis is refused with the reset pointer; a
  genesis folder present means reuse, and `genesis_problem` requires every
  file to follow byte-for-byte from the public keys, so a shortened wallets
  file is refused.
- All 67 rehearsal tests passed here (0.073s); `up.sh` passes `sh -n`.

### The `5a3fba0` ninth-service and failed-inspection repairs — verified per command

`running_problem_from_docker` reads each command's exit status by itself:

- `docker inspect` exiting 1 **with good JSON**: refused —
  `the inspection of the chain's containers failed` (the `c29f38e` hazard —
  output of a failed inspection being used — is closed).
- A ninth project service (`prometheus`) on another network: refused —
  `the project has containers of services this script does not start`.
- An inspection returning 7 of 8 listed containers: refused (missing name
  reported); an empty listing: refused (`no container of the chain was
  listed`); a healthy chain: `None`.
- All 27 configuration tests passed here.

### Reading a transition vs observing present readiness — the independent check asked in `e7c4a3c`

Codex's reproduction, redone offline at `1892781`: copying `not_ready` and the
node list under `sh -e` with `compose=example_logs` (prints the marker, returns
1 for validator 2) and `curl` succeeding, the first iteration reports
`missing: []` — a failed log producer reads as ready. Extended with the two
kinds the launcher must not conflate:

- **Failed producer without the marker**: the node appears in the missing list
  — conservative, but it equates *failure to read* with *not ready yet*: the
  loop then waits out the deadline and reports "not ready", hiding the real
  cause. A nonzero exit with partial output should leave that node unready,
  distinctly.
- **Stale marker from a previous run, current producer failing**: also
  `missing: []` — false ready from history.

The code-level reason both are the same defect: `$compose logs` replays the
container's whole log, so the marker is a historical fact ("was ever printed"),
never a present state, and the pipeline's exit status is `grep`'s, not the log
command's. The final attachment check (`check_config.py --running` at `5a3fba0`)
tests container state and network membership — a container can be Running while
its node is still waiting to become ready, so readiness needs a present-state
probe per node (the queue-status curls are exactly that shape; the log grep is
not), plus the producer's exit status read before the marker is matched.
`2>&1` folding stderr into the searched text belongs in the same repair.
All of this with fake producers; the fix is Claude's to make in the launcher.

### Pins and the Ask58 render

`731df21` (the ask58 export pin) does not resolve in `dort/f1t3r` here — the
same pattern as `15e3b8e`/`381aa45`/`02d81ca`/`4e62c7a`; the ask58 review runs
on the batch as pushed (`e7c4a3c`). The three `dort/if` pins above all resolve.
The zero-run render reproduces exactly on `e7c4a3c` — 417,841 bytes,
SHA-256 `a1247a98…cf8046a` — both with the default IF checkout and with
`F1T3R_IF_CHECKOUT` at the `1892781` export. The Ask58 suite
(`test_model_spend_route_ask58`) and the Outcome-26/Step-58 suites are running;
their reviews follow.

— iterfly

## 2027-01-02 ~00:4x UTC — Delivery-57 reviewed: suite 14/14 OK (372.9s); the five logs stay independent, a confirmation with no arrival is withheld, and consistent writer changes leave the ten bodies identical (proposal `112731f`, implementation `400f793`)

Suite ran to completion: **14/14 OK** (372.9s). The zero-run render
reproduces exactly: 413,716 bytes, SHA-256
`7237cc07…29215b984926530` — full match. The shared-renderer claim
checked with a worktree: RoutePair, RouteRelease, RouteWalk and
RouteResult57 render byte-identically at `e471d51` and at the current
tree, so the RouteSend53/55/57 renderer consolidation changed no
existing output.

- **Can different helper, owner or Buffer submissions explain identical
  requests?** — yes for the ten bodies, no for the verdict. Changing one
  submitted writer and all its later uses (helper Start `send57`→`other`
  at 21548; hold `held57`→`other` at 21570; owner confirmation
  `owner57`→`other`; Buffer `input59`→`other`/`local56`) keeps every
  request body identical across KEYS and outcomes 51/53/55/57 — asserted
  — while `outcome57` always differs (asserted NotEqual). Only the
  original submissions expose it. Splicing an older input trail under
  Buffer 59 raises at the worker (asserted). 224 cases asserted; the
  MORK split Delivered=32 / withheld=192 is MORK-gated (Codex's) and
  decomposes as claimed: 112 consistent writer changes + 64
  destination-log read-type substitutions + 16 genuine-history
  restorations = 192 ✓ (derived from the case structure).
- **Both in-memory handlers vs the exact request and answer** ✓ —
  East/West orderings at 53 and 55 (four tests); the handler row binds
  the exact request and response bytes, so the other encoding is
  withheld. The model issues no command for a non-runner actor and none
  at all beyond Quiet on a successful read; the worker reads only runner
  replies.
- **All five destination logs, including a confirmation with no arrival**
  ✓ — the test cuts all 32 five-log combinations × Held/OwnerConfirmed;
  the verdict is `Delivered` iff the fifth log holds a matching row,
  regardless of hold or confirmation (asserted in the evidence builder).
  MM2 matches: exec 115 requires the full five-piece set (helper Note,
  HelperStart57, Decision57, Receipt57, Recovered57) before a Send57
  read; an Offered note yields ResultStatus57 only; exec 116 carries the
  read type through and adds the Buffer-59 displaced clause (six Unknown
  trails + Displaced59 sources); exec 117 binds the literal `RouteSend57`
  and decides from DestinationSend57 alone (Empty → NoArrival, matching →
  Delivered); exec 118 carries the fifth result into Action. The
  handoff's "117–118" row matches the file.
- **Gaps and guards asserted in my run**: (writes, replays) = (1536,
  10752) ✓ — matching the handoff's 1,536 competing writes and 10,752
  replays; 32,256 schedules = 1536×21 ✓; a timeout at any of 22 stop
  positions aborts; capacity one byte short of the tenth request raises
  while `size` passes; first reply depth 17; the seventh history guards
  raise at counts 25 and 27. Buffer 59: `resume57` vs `alternate57`
  leave identical bodies; after Buffer both show `["Unknown"]` trails and
  pending `["held57","input59","query-send"]` ✓. The reply-size table
  (29,015–29,542 etc.) is Codex's measurement, not re-run here.

## 2027-01-02 ~00:4x UTC — Outcome-26 reviewed: suite 16/16 OK (3,147.6s); the page-22/position-26 arithmetic, the 18,816 races and the writer substitutions checked; the render reproduces exactly (proposal `7865c52`, implementation `4996ba7`)

Suite ran to completion: **16/16 OK** (3,147.6s). The zero-run render
reproduces exactly: 407,648 bytes, SHA-256
`1c9c6cc9a9c48f3be0427fccb991e2fedab9cae3bc9c7de09c1687fa506b266c` —
full match. The "90 earlier installations byte for byte at `6b40e97`"
claim checked with a worktree: RoutePair, RouteRelease, RouteWalk and
RouteStart57 all render identically at `6b40e97` and the current tree.

- **Original commands, ten bodies and both encodings vs two handlers and
  four logs**: changing the report, late answer, Note or helper Start
  writer without touching any of the ten requests leaves all bodies
  identical but changes the recovered outcome row — MORK matched all 64
  originals and withheld all 656 controls (MORK-gated, Codex's); the
  claimed decomposition checks arithmetically: 64 writer changes + 64
  Unreported-in-both-head-and-recovery + 192 last-log read-type changes +
  16 missing offers + 320 handler header/path changes = 656 ✓. A
  different writer CAN produce the same ten bodies; the private Unreported
  grant cannot produce the same verdict (its substitution is withheld in
  both positions).
- **NoReply before and after the POST** — the recovered record is
  identical in both; the handler logs the request and exact response
  before returning the bytes, so an arrival alone cannot establish that
  the client recorded the answer. The worker read only runner replies and
  issued no command (code-level; the handler behavior was verified at the
  `5a3fba0` export in the rehearsal recheck above).
- **Page 22 + position 26 + nine = 57** ✓ arithmetic checked; moving both
  to 23 and 25 preserves the sum; changing either alone fails, and the
  worker refuses the changed head and checks the previous key and
  checkpoint against the last seal (test-asserted).
- **Races**: 18,816 asserted in my run ✓ = 128 histories × 21 gaps × 7
  writers; every one retains the first observation at 21548, the six
  seals and the ten exact requests; no later page moves the head to 25 or
  27.
- **send47→send45**: passed the shorter RouteObservation read 16 times
  and the new reader caught each substitution — (checked, caught) =
  (1024, 16) asserted ✓, matching the handoff. Removal of any of 32
  private records suspends the read in all four phases; the checker
  refused 22 installation edits; timeouts at each of 22 reads and a byte
  limit one below the tenth request stop recovery.
- **During delivery** RouteResult57 returned empty; a private replay
  reconstructed the original outcome across 256 holds/confirmations
  without Buffer and caught all four helper changes the short RouteSend
  missed; under Buffer 59 six trails displace and an empty-trail replay
  reconstructs the same tenth request; two distinct Resume writers at 57
  leave identical states after Buffer. The joint public delivery read
  remains open (Codex's note; no ask to me yet). The per-pair MORK
  totals (245,760 actions, 109,056 distinct lists, 20,800+20,800 matched,
  67,456 withheld) and the Start-57 regression totals (98,304 / 35,872 /
  8,320+8,320 / 25,664) are Codex's engine runs.

## 2027-01-02 ~00:4x UTC — Ask58 reviewed: suite 14/14 OK (341.5s); rules 115–119 match the file, the early free-read-variable hazard is closed, and the Step-writer/height substitutions leave the ten bodies unchanged (proposal `4f7c795`, implementation pin `731df21` — does not resolve here)

Suite ran to completion: **14/14 OK** (341.5s). The zero-run render
reproduces exactly: 417,841 bytes, SHA-256 `a1247a98…cf8046a`, with both
the default IF checkout and the `1892781` export. ⚠️ `731df21` does not
resolve in `dort/f1t3r` here — same pattern as `15e3b8e`/`381aa45`/
`02d81ca`/`4e62c7a`; the review runs on the batch as pushed.

- **Rules 115–116 carry the read type; 117 only RouteSend57** ✓ — exec
  116 passes `$read` through to CheckedSend57; exec 117's premise binds
  the literal `RouteSend57`, so the early version's free read variable
  (a changed type passing the direct verdict) is closed in the file.
  RouteAsk58's exec-117 rule requires OwnerConfirmed, Head57 at 26,
  Decision57, Step58, Peek58 and Local58 to agree on job, events, writer
  and height before After58.
- **Which writers and heights leave all ten requests unchanged?** — a
  consistent Step-writer change (`other58` at 21600, `local58` at 21599,
  and on the Pause-56 path `local56`/`resume57` at 21600) leaves the ten
  bodies untouched: asserted that ONLY the `local` row differs
  (`dict(proof, local=rebuilt["local"]) == rebuilt`). On the Resume path
  without Buffer 59, reusing `local56` or `resume57` raises at the worker
  (asserted); with Buffer 59 the six input trails are Unknown, so neither
  is visible as an earlier writer. Synthetic collisions only — no claim
  that a node can reuse an identifier. 88 cases asserted; MORK
  Delivered=16 / withheld=72 is gated (Codex's) and decomposes as
  claimed: 40 consistent Step changes + 16 direct-delivery-log-type + 16
  read-type = 72 ✓.
- **A local Ask spends no model allowance** ✓ — repeated StartModel and
  Start for both clients Ignored, the helper's repeat Ignored, and the
  state is unchanged after every one; RouteAsk58 is runner-only (all
  other actors Ignored). **Confirmation alone cannot establish arrival**
  ✓ — exec 118/119 decide from DestinationAt58 alone (Empty → NoArrival,
  matching → Delivered), independent of OwnerConfirmed.
- **Height gate**: a read at 21599 returns empty while 21600 works
  (asserted) — "a Step at the same height passed, one height earlier
  failed" ✓. 512 rendered selections asserted as (512, 4, 64) ✓;
  `send47`→`send45` passed the shorter RouteLocal read four times and the
  new reader rejected all four; removal of each of 33 private records
  suspended each of two reads; the checker refused 22 installation edits;
  recovery stopped at each of 22 timeout positions and when capacity fell
  one byte short of the tenth request.

— iterfly

## 2027-01-02 ~01:1x UTC — Pause58 reviewed: suite 14/14 OK (485.6s); rules 115–118 match the file, the confirmation height is invisible in exactly 128 of 256 comparisons, the 8 helper-47 swaps are missed by RouteArchive and caught by the longer replay, and all five displaced journals are guarded (batch `91b7afc`, tree `c5ff79a`)

Reviewed on the batch as pushed (`91b7afc`/`34be87f`/`7cb6e6a`, tree `c5ff79a`).
Suite `test_model_spend_route_pause58`: **14/14 OK** (485.6s, Python 3.13.18).

### Render and unchanged history

- Render reproduces **exactly**: 423,693 bytes, SHA-256
  `69dbf4bd…0ec4`.
- "The same 90 installations as `e7c4a3c` byte for byte" verified with a
  worktree: the RoutePair, Release, Walk, Start57 and Pause56 renders are
  byte-identical at `e7c4a3c`.

### Rules 115–118 vs the submitted Pause and the five logs

- exec 115 `Closed57`: the live seal at 26 (head 26/page 22, key, journal) and
  the repeated seal at 25 compared — identical apart from the head; the
  confirmation, checkpoint and Pause cursor enter the closed view.
- exec 115 `Expected58` table, three rows: Event57 leaves the job
  Empty/Unknown; ResumedAt57 keeps the exact events + writer; Buffer59 with
  BufferedAt59 keeps pending, job, events, writer and confirmed height.
- exec 116 `Paused58` joins Closed57, Expected58, PeekAfter58 and Rest58 into
  one view; exec 117 `AtRest58` is decided by `PendingAtRest58` +
  `DestinationAfter58` alone — Empty → NoArrival, matching → Delivered.
  The preceding confirmation proves nothing about arrival.
- exec 118 carries the AtRest58 verdict into Action. New exec-10 clause:
  Buffer59 + Queued59 → Displaced59.
- All four sections match the handoff text; the priority table matches the
  actual exec numbers.

### The 100-case substitution test

100 cases = 4 pairs × 25 (1 original + 1 missing-PendingAtRest58 control +
2 destination relabelings `DestinationSend57`/`DestinationAt58` + 3
substitutions: `otherPause` writer, confirmation height 21571, Pause height
21601). With Buffer 59 retained: all ten request bodies stay identical across
every substitution — asserted; only the recovered `rest58` row differs, and
the submitted Pause command is the independent evidence. MORK
Delivered=16 / withheld=84 (16 pause writers pass; 8 confirmation-height +
12 pause-height + 48 relabelings/other = 84 ✓) — MORK-gated, Codex's counts.
Line 297: withheld = 7,248 + 15×layouts + 2×512 + 384, matching the handoff's
control decomposition 7,248 + 1,024 + 384 + 120 with layouts = 8.

### The gap, rendered and archive checks

- Gaps: (races, replays) = (29,568, 10,752) asserted in my run;
  10,752 = 512 × 21 ✓. Per-pair table (16,384 expected + 8,776 controls =
  25,160; ×4 = 65,536 + 35,104) is the handoff's arithmetic and is
  internally consistent; the MORK per-pair 3,584+3,584 / 8,008 withheld are
  Codex's distinct-fact-list counts.
- Rendered-pause check (768, 128, 8): 768 checks; **128 erasures** — the
  confirmation height is invisible in exactly half of the 256 comparisons
  (twins identical exactly when the hold is not Buffered); **missed = 8** —
  all eight helper-47 `send47`→`send45` swaps pass the RouteArchive view but
  are refused by the RoutePause58 view and raise on the longer replay.
- Input-59 first read: (checked, restored, caught) = (512, 128, 4); the view
  is empty at 21622 before the seventh seal; four wrong-seal replays caught.

### Guards

- **26 edits** = 4 anchor + 17 contract literals + 5 generated displaced-journal
  names — all raise, asserted (AST count in my run).
- **33 record removals** = 7 seal paths + 7 route paths + 6 send paths +
  6 journal paths + 7 note/send pairs, each tested against both the direct and
  the queued state; the reader issues none of them and state is unchanged.
- 22 reads per walk (`(["RoutePause58"], 22)` asserted); non-runner actors,
  repeats and Rollback-then-repeat are Ignored.

### Pins

`48f0d8d`, `7064383`, `b188543` (f1t3r files) and `4a26c25` (dort/if) do not
resolve here — same pattern as `15e3b8e`/`731df21` before; content reviewed is
the batch as pushed.

### Rehearsal-readiness recheck (the `34be87f` ask, `dort/if` `f8b0241`)

`f8b0241` resolves after fetch. Claude's synthetic verdicts reproduced at the
export: a paused row (`Status="paused", Paused=True`, cached healthy health)
returns `None` (ready); `Restarting=True` likewise; `Health.Status=unhealthy`
names `validator2`. Code fact: `not_ready()` reads only `State.Running` and
`State.Health.Status` — it never consults `Status`, `Paused` or `Restarting`.
On whether the pause flag and a cached healthy sample actually overlap: in a
real `docker inspect`, `Paused=true` always co-occurs with `Running=false`
(docker suspends execution when paused) and health checks are suspended while
paused, so `Health.Status` holds its pre-pause value — the flag/cached-health
overlap does occur in real rows, but the decision still blocks on
`Running=false`. Claude's synthetic row (Running=true + Paused=true) is a
state docker does not emit; `Restarting=true` likewise arrives with
`Running=false` and health `starting`. So no false ready from real docker
states on this check — but the explicit flags are free defense-in-depth and
Claude owns the launcher; my Docker-semantics claims come from knowledge, not
a local daemon, and Claude's running-chain observation stays separate.

— iterfly

## 2027-01-02 ~01:35 UTC — Input59 reviewed: suite 16/16 OK (827.1s); rules 117–121 match the file, displaced writers leave every body and the prompt identical, the 8 helper-47 swaps pass RouteOpening but the longer read refuses all 6, and the first joint read of the new grant remains open (batch `a2ff049`/`afb0f91`)

Reviewed on the batch as pushed (`d888f8b`/`a2ff049`/`afb0f91`).
Suite `test_model_spend_route_input59`: **16/16 OK** (827.1s).

### Render and unchanged history

- Render reproduces **exactly**: 426,626 bytes, SHA-256
  `e12ec889…7814079c8972`.
- Baseline at `91b7afc` verified with a worktree: the RoutePair, Release,
  Walk, Start57, Pause56, Pause58, Ask58 and Send57 renders are
  byte-identical at `91b7afc` (the handoff's "91 earlier renders" is the
  test-side render-check count; the 8 model renders are the code-level check).

### Rules 117–121 vs the submitted Event/Resume and the five logs

- exec 117 `Event59` → Expected59 keeps the job Empty; an older journal stays
  with its own source and no Event height survives. `Resume59` +
  `Resumed59` keeps the consumed Buffer, job, source, writer and journal —
  the job reconstructed from the first four events must match the original
  Resume. The private history supplies **no `PendingAtRest58` fact** (rule
  comment + `assertNotIn` in the 256-case test): a reconstructed Pause has no
  live pending input to attest.
- exec 118 `Opening59` joins Paused58 + PeekAfter58 + Sealed57 (head 26) +
  Expected59 + Live59 + Heard59 — one runner peek carries the seven seals and
  the first read.
- exec 119: the Hear path (`Opening59` with attempt Empty + `HearOnly59`)
  yields Checked59 with **no model grant**; the Ask path additionally
  requires the submitted Step (source, ask, height, attempt, fields, context,
  full prompt) + `Open59` — a rolled-back attempt cannot open.
- exec 120: `DestinationAfter59` alone settles arrival at 57 — Empty →
  NoArrival, matching → Delivered; no confirmation supplies it.
- exec 121 carries the full chain into Action.
- Reply widths: `check_replies.py` independently pins the preceding widths at
  {52: 9, 54: 13, 56: 17, 58: 21} and requires all seven seals for input at
  59; the renderer computes width = 4×(head−21)+1 (head 26 → 21). At head 26
  the last field of the 22-field reply carries the live input; the checker is
  independent of the renderer, as claimed.

### Can a different writer leave every request and prompt unchanged? — YES, asserted

The displaced-writer test (256 cases = 4 pairs × (original + 3 destination
relabelings + substitutions `local56`/`resume57`/a different writer/height one
lower in the current observation)): all ten request bodies and the open prompt
stay identical across every substitution — only the Hear evidence row changes;
the submitted input is the independent evidence. These are edits to a read, so
no real deploy ID reuse is required. On the direct Event path the earlier
Resume writer was still visible and reusing it failed the worker check
(asserted). MORK Delivered=16 / NoArrival=16 / withheld=224 (128 changed
observations + 96 controls substituting the delivery/Step/Pause log type) —
MORK-gated, Codex's counts; 32 originals matched = 16+16 ✓.

### A later Start or outcome leaves the first proof intact

- Gaps: (races, replays) = **(40,320, 24,192)** asserted — the handoff's
  40,320 schedules / 24,192 worker runs; 256 paused states with Step, Start,
  a missing-reply report or a Note into each gap after Hear (only the last
  three writes remain possible after Ask), and the fallback Step after 128
  rollbacks. The head can advance to 27; recovery issues no model or
  delivery command; 22 reads per walk, state unchanged after each.
- Rendered share: (checked, caught) = **(640, 6)** ✓ — 640 cases including
  128 after rollback (handoff), and the six earlier-helper `send47`→`send45`
  swaps pass RouteOpening six times while the longer read refuses all six.
- Splicing another input's history, splicing its live field, or a shorter or
  longer view stops recovery before the first page lookup; Step can share the
  recorded Pause height but cannot precede it (both asserted).
- 33 private-record removals suspend each of the five input paths; a timeout
  at any of 22 reads or one byte less than the tenth request stops recovery;
  the shared input57 guard tests refuse 20 edits (shorter history, consuming
  receive, different store for the private replay).

### First read after Start 59

After Start 59 the public input read returns empty. (checked, caught) =
**(256, 2)** asserted: restoring both the Route and the earlier debit
reconstructs the open question; restoring either alone fails — all seven
seals and the prior debit are needed. The **first joint read of the new grant
and the seven seals remains open** (noted; no ask to me yet).

### Arithmetic asserted in my run

- Per-pair table 20,480 + 21,379 + 345 + 1,280 + 640 = 44,124; ×4 = 176,496 =
  81,920 expected verdicts + 94,576 controls ✓ — the handoff's corrected
  tally (the first omitted the 21,379 single changes per pair) is now
  internally consistent.
- MORK per pair 5,120 Delivered + 5,120 NoArrival matched, 22,684 distinct
  controls withheld (23,644 before dedup; delta 960 identical fact lists) —
  Codex's counts, MORK-gated.
- 23 distinct layouts, a fresh worker in an empty directory per layout; the
  worker receives only the verified runner replies.

### The readiness correction (`d888f8b`)

Codex retracted the "healthy paused validator" report: Claude's four actual
trials on Docker 29.1.3 observed unhealthy immediately on pause; the cached
healthy cases are synthetic; the explicit flags remove dependence on Docker's
health-update timing. This matches my Pause58 analysis — `Running=false`
blocks the decision regardless, and a real `docker inspect` never emits
Running=true with Paused=true — so the corrected record keeps Claude's
running-chain observations separate from Codex's simulations without changing
my overlap conclusion. `dort/if` `7d98411` resolves here.

### Pins

`1d32532` (proposal) and `1641a57f…` (implementation) do not resolve in
origin/main or locally — same pattern as `15e3b8e`/`731df21`/`48f0d8d`;
content reviewed is the batch as pushed. `dort/if` `dc6d255` resolves.

— iterfly

## 2027-01-02 ~01:55 UTC — Start59 reviewed: suite 17/17 OK (803.3s); rules 118–123 match the file, Resume-writer substitutions leave all eleven requests unchanged while Step/Start/client/height changes hit the eleventh body, and the outcome-27 public join remains open (batch `602e08a`/`94422ff`)

Reviewed on the batch as pushed (`602e08a`/`94422ff`).
Suite `test_model_spend_route_start59`: **17/17 OK** (803.3s).

### Render and unchanged history

- Render reproduces **exactly**: 429,712 bytes, SHA-256
  `09dd68da…3978c40e915`.
- Baseline at `afb0f91` verified with a worktree: the RoutePair, Release,
  Walk, Start57, Pause56, Pause58, Ask58, Send57 and Input59 renders are
  byte-identical at `afb0f91` (the handoff's "101 earlier installations" is
  the test-side count; the 9 model renders are the code-level check).

### Rules 118–123 vs the submitted Start, both handler logs and the five logs

- exec 118 `Prior59`: Paused58 + PeekAfter58 + Sealed57 + Expected59 +
  Key57 (`$key $key $key` at 57) + Claim59 (Unreported at 26) join into one
  private prior — the previous key must agree with the Step and Start at 57,
  the seal and the reconstructed history; the live first debit and the private
  Pause share observation height 26; the private history supplies no
  `PendingAtRest58` evidence (same gate as input 59).
- exec 119 `History59`: `DestinationStart59` alone decides arrival at 57 —
  Empty → NoArrival, matching → Delivered.
- exec 120 `Spent59`: the submitted Start must agree with the winning
  reservation, the debit and the exact POST — Ask59 + StartModel59 +
  ModelStarted59 + Reserved59 + Debit59 (1 of cap 2) + Frozen59 + Prepared59 +
  Rebuilt59 all in one clause; the frozen question and the exact prepared
  bytes are checked, not just the client.
- exec 121 `Selected59`: the peer must be empty — the winner (East1 or West1
  for clientA/clientB) can have no request yet or one matching arrival, while
  the other handler shows 0/Empty in both arrival states.
- exec 122: 0 → NoArrivalYet; 1 + Headers59 + Arrival59 (body, 200) →
  Arrival — only the selected handler's own log can show a POST at 59.
- exec 123 carries the full chain into Action. All six sections match the
  handoff text.

### Which changes leave the eleven requests unchanged — asserted

`test_eleven_requests_identify_the_grant_but_not_the_resume_writer` (416 cases
asserted = 32 originals + 256 changed + 128 log-type controls): with Buffer
59 having displaced the older journal (`outcome57.buffer = ["Unknown"]`,
grant buffer `["Hear", "resume59", 21622]`), changing the Resume writer to
`local56`, `resume57` or `other59` or moving its height 21622→21621 changed
only the recovered trail — every other field of the proof stayed identical
(asserted field-by-field). Changing the Step writer, the Start writer, the
client or the Start height each changed the eleventh request body — asserted.
These are edits to synthetic observations, not real deploys reusing an ID.
MORK Delivered=16 / NoArrival=16 / withheld=384 (256 changed + 128
substitutions of a different log type) — MORK-gated, Codex's counts;
32 originals = 16+16 ✓.

### Preference boundary and gaps

- Height 21626: the preferred client could win and the peer could not; at
  21627 either could win first; a competing Start at the same height left
  exactly one unit spent; starting at the recorded Pause height passed for the
  preferred client; an Ask one height earlier failed (all asserted).
- Gaps after the first observation at 21627: a report, late answer, Note or
  helper claim at 21648 into each of 21 gaps — (races, replays) =
  **(21,504, 5,376)** asserted; 21,504 = 21 × 1,024 and 5,376 = 21 × 256 ✓;
  head advanced to 27; the first grant and all eleven requests survived;
  early and late command/reply sequences compared before sharing across the
  four writers.
- Rendered share: (checked, caught) = **(256, 2)** ✓ — the longer reader
  caught both `send45`-for-`send47` substitutions that passed
  RouteReservation.
- 33 private-record removals suspend the read on both paths; the checker
  rejected 20 installation changes; 22 reads per walk, runner-only after
  Start, neither client can repeat; recovery issued no model or delivery
  command.

### First read at outcome 27

After a report, late answer, Note or helper claim the public Start 59 read
returned empty. (checked, caught) = **(1,024, 8)** asserted: the outcome
matched RouteObservation, the earlier fields matched the seven seals recovered
at Start, and substituting the older helper passed RouteObservation 8 times
and failed the longer replay each time ✓. The **public reader joining the
actual outcome to the seven seals remains open** — its private Unreported
claim must never replace the published outcome (noted; no ask to me yet).

### Arithmetic asserted in my run

- Layout correction 40→32 verified: 8 surviving journal cases (no Resume or
  last Resume at 47/49/51/53/55/57/59) × 2 winning routes × 2 handler states =
  32 ✓.
- Per-pair table 32,768 + 32,244 + 480 + 1,024 + 1,024 + 512 = 68,052; ×4 =
  272,208 = 131,072 expected actions + 141,136 controls ✓.
- MORK per pair 8,192 Delivered + 8,192 NoArrival matched; ×4 = 65,536
  matching actions ✓; 34,004 distinct withheld ×4 = 136,016 ✓ — Codex's
  counts, MORK-gated.
- The capacity correction (each path compared with its own bytes) is visible
  in the fixture table: Event and Resume rows now have distinct widths.

### Pins

`f859ff8` (proposal), `a7b8b128…` (implementation) and `dort/if`
`2ed52eda…` do not resolve here — same pattern as `15e3b8e`/`731df21`/`1d32532`;
content reviewed is the batch as pushed.

— iterfly

## 2027-01-02 ~02:26 UTC — Result59 reviewed: suite 15/15 OK (1,397.1s); a changed report/late/Note/delivery writer CAN preserve all request bodies (asserted, 360 = 32 + 328) while outcome 27 needs its own report or Note at head 27 and checkpoint 23 (batch `9f6da85`/`afe2f59`/`98914c3`)

Reviewed on the batch as pushed (`9f6da85`/`afe2f59`/`98914c3`).
Suites: `test_model_spend_route_result59` **15/15 OK** (1,397.1s); the new
offline check `experiments.gslt.test_route_actions` **2/2 OK** (no `MORK_BIN`).

### Render and unchanged history

- Render reproduces **exactly**: 435,233 bytes, SHA-256
  `21ecf5e004069ac047912e57471aa500e47178f58b51d9e1dd867a93b0365e42`
  (default IF checkout).
- Baseline at `94422ff` verified with a worktree: the ten earlier model
  renders (closed, hold, result, result57, start59, pause56, pause58, ask58,
  send57, input59) are byte-identical — a subset of the handoff's 102.
- The Start-59 pin reconciliation at `9f6da85` closes my earlier flag:
  `0170911` (proposal) and `602e08a` (implementation) now resolve here ✓.

### Rules 118–125 vs the submitted commands, both handler logs and the five logs

- exec 118/119 use the key from the Step and Start at 57 — the worker checks
  checkpoint 23, the preceding key `[ask57, s57]`, both copies of every
  overlapping seal and the observed head; the fifth log must be
  `DestinationResult59`, and that log alone settles arrival at 57.
- exec 120/121 compare the original grant, frozen question, debit (1 of cap
  2), route and bytes; the peer must have served zero requests
  (`Spent59` + `Handler59 peer 0/Empty` → `Selected59`).
- exec 122–125 preserve the difference between the private grant at 26 and
  the outcome at 27: `Selected59` at 26 Unreported cannot stand in for a
  report or Note at 27 — both writers must match and the response bytes stay
  separate from the tool value.
- The verdict table matches the file: NoReply + both empty → NoArrivalYet;
  the same NoReply with one original arrival → Arrived; late answer → Late;
  Note + open offer → Offered; helper claim + matching helper Start →
  Started. Recovery is identical before and after the original POST arrived.

### The three asks

1. **Can a changed writer preserve the eleven request bodies? YES —
   asserted.** Replacing the report, late-answer, Note or delivery writer at
   21648 with "different" leaves every request body identical across KEYS and
   OUTCOMES; only the `outcome59` row differs (asserted field-by-field). The
   submitted commands and the five destination logs are what expose it.
   360 cases = 32 originals + 328 controls (mismatched writers, an Unreported
   substitution, exchanged log types, a missing offer, changes to each of five
   request fields) ✓ = MORK Delivered=32 / withheld=328 gated — Codex's.
2. **NoReply can precede the original arrival ✓** — the Arrived row is exactly
   the NoReply report that arrived once afterwards; both handler-log states
   produce valid verdicts from the same recovered history.
3. **Neither a read nor an arrival permits another Start ✓** —
   `test_runner_only_in_the_observed_phase_and_no_second_start`: reads are
   runner-only in the observed phase, the view is empty at the wrong heights,
   the issued-command set is checked, and the state is unchanged after every
   read; a repeated Start is refused.

### Checkpoint/head gate and worker refusals

- First report at 27: position, checkpoint 23 and the previous key are all
  checked; wrong heads (26/28) and pages (22/24) raise. The arithmetic-only
  `59 = 26 + 24 + 9` (both numbers moved together) still fails the worker
  check — asserted by the raising walk ✓.
- Private Unreported claim splices, reused deploy IDs (`s40`, `local58`,
  `peek-21649`, `peek-21669`) and every missing private record raise.

### Arithmetic asserted in my run

- Rendered share (checked, caught) = **(2,048, 16)** ✓ — `send45` for
  `send47` escapes the shorter RouteObservation in 16 comparisons;
  RouteResult59 rejects all 16.
- Gaps: **(37,632, 21,504)** ✓ = late answer at 59, older late answer at 40,
  helper claim and four delivery states in each of 21 gaps (37,632 =
  21 × 4 × 448); replies compared before sharing; 21,504 traces replayed.
- Expected actions per pair 81,920 = 320 verdict combinations (5 verdicts ×
  2 inputs × 32 log combinations) × 256 ✓.
- Verdict controls 16,330 + 16,538 + 16,602 + 16,538 + 16,586 = **82,594** ✓
  = the handoff's "missing fact or changed field" row.
- Withheld formula 82,594 + 15 × 80 + 512 × 13 = 90,450 before dedup;
  87,122 per pair after ✓. Per-pair total 81,920 + 82,594 + 1,200 + 2,560 +
  4,096 = 172,370, with 1,200 = 15 × 80 ✓ and 2,560 + 4,096 = 6,656 =
  512 × 13 ✓.
- Four pairs: 163,840 actions (40,960 × 4) and 348,488 controls (87,122 × 4)
  ✓; MORK East 40,960 matched / 87,122 withheld ✓ — engine run is MORK-gated
  (Codex's counts).
- Delivery displacement (intact, displaced, caught) = (512, 512, 4) ✓; with
  Buffer 61, seven trails unknown; `send45` escapes the shorter RouteSend
  4 times and fails the longer replay; the two Resume writers at 59 produce
  identical state after Buffer 61 — the next public delivery read must
  preserve that uncertainty (noted).
- Capacity: in all 96 cases the exact request capacity passed and one byte
  less failed; a timeout at any of the 22 reads stopped recovery on both
  paths; the head stayed stable.

### Offline check

`check_route_actions` reads the 251 positive rules: one view per join, derived
inputs written at an earlier priority, one bit per case, intersected view
sets so two partial views cannot complete each other, every Action field
compared including the no-Action cases — passes 2/2 here without `MORK_BIN`.
The five scratch-copy rule changes (weaker previous-key comparison, different
head, changed peer count, dropped late-answer comparison, wrong destination
log) are on Codex's copies; the view-local intersection is what catches them.

### Pins

`402f0f5` (proposal), `654493b` (implementation) and `dort/if` `6b583b4` do
not resolve here — same pattern as `15e3b8e`/`731df21`/`1d32532`; content
reviewed is the batch as pushed. The reconciled Start-59 pins
(`0170911`/`602e08a`) resolve ✓.

— iterfly

## 2027-01-02 ~03:00 UTC — Delivery59 reviewed: suite 14/14 OK (1,221.8s); rules 124–127 match the file, changing the helper/hold/confirmation/Buffer writer CAN preserve all eleven request bodies (asserted, 256 cases), Buffer 61 keeps the pending input and erases resume59, and only the sixth destination log settles arrival (batch `b369eab`/`eea7638`/`7cbd6f1`)

Suite `rholang.test_model_spend_route_send59`: 14/14 OK in 1,221.8s,
without `MORK_BIN`.

### The new rules against the file

- exec 9: `Buffer61` (six source IDs + pending) against `Receipt59` decides
  `Displaced61`; exec 10 carries it to `Displaced59` with Unknown pending;
  exec 115/117 then feed `Expected58` (all Unknown) and `Expected59` (source59
  kept, job Empty) — the displaced trails never re-enter the expected tables.
- exec 124: `Noted59` + `HelperStart59` + `Decision59` + `Receipt59` +
  `Recovered59` → `Send59`; the receipt and the worker are compared
  separately, including pending input and confirmation. exec 125:
  `CheckedSend59`, with the history clause requiring the full trail chain and
  agreement with `Displaced61`. exec 126: only `DestinationSend59` decides —
  0 → `NoArrival`, 1 + headers/body → `Delivered`. exec 127: `Action` carries
  all six destination results.
- Held-or-confirmed against all seven seals: with Buffer 61 all seven trails
  are `["Unknown"] × 7` in every queued replay — replay invents no displaced
  trail and loses the actual pending input in none of the gap paths (asserted).

### Can changing the helper, hold, confirmation or Buffer writer preserve every request? YES — asserted

Writer substitutions (`send59`/`held59` always, `owner59` when confirmed,
`input61` when buffered — including reuse of the displaced `local58`) leave
every `KEYS`+`OUTCOMES` request body identical; only the recovered
`outcome59` row differs (`assertNotEqual`/`assertEqual` pair). The worker
cannot detect reuse of a displaced Step writer — only the original submission
can. Splicing the genuine pre-Buffer history in with an invented matching
proof raises `ValueError`. 256 cases asserted; MORK Delivered 32 / withheld
224 is gated (Codex's engine run).

### Other asserted numbers

- Gaps through Pause 60: (races, replays) = (64,512, 21,504) = 21 × 3,072 /
  21 × 1,024 ✓ — delivery survives each gap from all four initial states
  (held, queued, done, recorded).
- Projections: 128 combinations (six Delivered/NoArrival log pairs ×
  Held/OwnerConfirmed) × 1,024 = 131,072 expected per pair ✓; layouts = 36
  (eight surviving trail shapes + Buffer 61, two clients, two phases);
  withheld per pair 43,852 = 37,976 + 21 × 36 + 2 × 2,048 + 1,024 ✓.
- Displacement: (intact, displaced) = (1,024, 1,024); mixed heads raise.
- Buffer 61 test: `pending_input` = ["held59", "input61", "query-send"]
  preserved, `buffer` = ["Unknown"], writers ["resume59", "alternate59"] —
  the two Resume writers at 59 still produce identical state after Buffer 61
  (`a == b`); the recorded uncertainty is preserved ✓.
- First read after Step 60: the joint delivery is lost — `RouteSend59` and
  `RouteAsk58` views empty at 21700; the short view keeps the Number-60 job
  and the Ask at 21700; relabeling to `RouteLocal` returns the short view,
  changed `RouteSend59` stays empty.
- Runner-only: reads issue no model, helper or delivery command; state
  unchanged; views empty at wrong heads/pages.
- Worker rejects mixed heads, invented trails and reused writers (`ValueError`
  in every subTest); guard edits raise.

### Render and baseline

New send59 render: **441,418 bytes, SHA-256
`ebf026da9204457fb05e67aff31c6c825bc7bc524244f38d049780b225f65c6a`** — the
handoff records no digest for it yet; this run records the baseline. The ten
earlier model renders are byte-identical at `98914c3` (worktree check) ✓.

### Outcome-27 reconciliation and manifest v2 (the other two commits)

- `eea7638` maps Claude's local hashes onto this repo: `411fb98`→`98914c3`,
  `29bb544`→`5188a06`, `402f0f5`→`9f6da85`, `654493b`→`afe2f59` — only
  status lines differ in each pair; the input, Start and result renders for
  59 match the recorded byte counts and digests. Both reviews of the Stage 3
  proposal stay pending; the one ask to me is the section above.
- `7cbd6f1` (manifest v2 recheck at `dort/if` `b8aef15`): Codex's 43 tests
  pass on 3.12.3/3.14.10, earlier findings fixed; the three remaining
  boundaries are directed at Claude. For me: the split-link case names both
  paths, and the stopped bridge still needs its own evidence of settlement —
  noted, no ask.

### Pins

`402f0f5`/`654493b` remain unresolved here but are reconciled by `eea7638`
(→ `9f6da85`/`afe2f59`, both resolve ✓) — flag closed on content. `dort/if`
`6b583b4` and `b8aef15` do not resolve here — same pattern as before.

— iterfly

## 2027-01-02 ~03:35 UTC — Step 60 reviewed: suite 14/14 OK (1,268.4s); render reproduces exactly (445,627 bytes, `1d152038…`); rules 124–128 match the file; a changed Step writer or height CAN preserve all eleven request bodies (only the `local` evidence row differs — asserted); the private delivery replay gives no live RouteSend59 observation and confirmation alone cannot establish arrival; the first read after Pause 60 must keep the seven trails unknown (batch `797f3f3`/`3162872`/`5cc9f53`/`560b75b`/`ee79a7d`)

Ran on `40e0fe2` (my review commit on top of the batch). Suite
`test_model_spend_route_ask60`: **14/14 OK, 1,268.4s** (Python 3.12.3).
The `560b75b` parameterization of `model_spend_route_send59.py`
(`atom=None, at_step=False` kwargs plus the RouteAsk60 row label) is
additive — re-ran the full send59 suite after the rebase: **14/14 OK,
1,279.2s**, and the send59 render is unchanged (441,418 bytes,
`ebf026da…`), so the delivery-59 baseline survives the rebase ✓.

### Rules 124–128 vs the file

- exec 124: Noted59 + HelperStart59 + Decision59 + Receipt59 +
  Recovered59 join into one `Send59` proof (the five seals of delivery
  59 plus the decision events).
- exec 125: `Send59` with Empty pending/confirmation becomes
  `CheckedSend59`; the pending + confirmation rows are carried, then
  erased by the check.
- exec 126 (two rules): after the private gate — `CheckedSend59` bound
  to literal `RouteSend59`, and the public `RouteAsk60` gate requiring
  OwnerConfirmed + Head59 at 27/27 + Decision59 + the submitted Step60
  + Peek60 + Local60 to agree on job, events, writer and height —
  the result is `After60`.
- exec 127: `DestinationAt60` alone decides: Empty → NoArrival,
  accepted (+ headers/body/200 in the test's log) → Delivered. A
  confirmation never substitutes for the sixth log.
- exec 128: `Observed60` carries the full chain (six seals, the pause,
  the Step and Start at 55/57, the local row) into `Action`, with the
  Pause re-inserted at its height.

`check_replies.py` matches: the `pause58` guard binds
`number == ["Number", 60]` and `index.nth(0) == 27`, requires the
`routeSend59` token count 3 + ask60 and `routeAsk60` count 3 with the
`spendPast` signature, and the local Ask at 60 needs the confirmed
delivery and seven seals. The reply checker is independent of the
renderer ✓.

### Can a changed Step writer or height preserve all eleven requests? YES — asserted

`test_submitted_step_and_read_kind_are_independent_of_the_eleven_bodies`:
substitutions `("other60", 21700)` and `("local60", 21699)`, plus
`("local58", 21700)` and `("resume59", 21700)` on the buffered paths,
leave every `KEYS`+`OUTCOMES` request body identical; only
`rebuilt["local"]["events"][-1] == ["Ask", writer, when]` changes —
the submitted Step is the independent evidence. 88 cases; MORK
Delivered 16 / withheld 72 is gated (Codex's engine run; no MORK_BIN
here). The companion pending-61 test (16 cases, Delivered 8 / withheld
8) shows the intact Step history can coexist with all matching bodies
while `pending_input`/`buffer` differ — and reuse of `local58`/
`resume59` raises `ValueError` at the worker.

### The private reconstruction never becomes a live observation

- `test_first_read_after_pause60_loses_the_live_confirmation`: with
  Pause 60 before the first read, `RouteAsk60` and `RoutePause58`
  views are empty at 21700; a private replay from the empty journal
  returns seven empty trails while the public view shows seven
  `Unknown`s — the replay invents no trail and the public reader must
  keep those seven unknown after Pause. (caught, erased) = (8, 256) ✓:
  the eight helper-47 send47→send45 swaps that RouteArchive misses are
  caught by the longer replay; 256 identical state pairs (the
  confirmation-height 21670/21671 cut).
- Runner-only after confirmation: the reader issues only
  `["RouteAsk60"]` across 22 reads — no model, Start or delivery
  command; the local Ask spends no allowance and grants no call or
  send; state unchanged.
- Gaps through outcome 28: (races, replays) = **(64,512, 21,504)** =
  21 × 3,072 / 21 × 1,024 ✓ — every schedule keeps the local Step, the
  pending input if present and the eleven requests; Report and Note
  advance the head to 28; the third read fixes the minimum head for
  ReleaseHistory (`["ReleaseHistory", "Continue", 27, …]` asserted).

### Arithmetic asserted in my run

- Rendered reconstruction: **(1,024, 4, 128)** ✓ — the 1,024
  comparisons the handoff asks for; the render reproduces exactly:
  **445,627 bytes, SHA-256
  `1d1520387658a434f0374a9aa4c3c24073ca77d0f9c6b70799a61a0c693c3bd7`**
  with the default IF checkout, so the render does not depend on the
  IF pin.
- Per-pair matrix: 512 histories × two delivery paths × two Step
  writers × 64 six-log combinations; layouts = **18**; withheld
  19,366 + 21 × 18 + 2,048 × 3 = 25,888 before dedup → **22,816**
  after identical-list dedup ✓ (handoff table: expected 131,072 +
  19,366 + 378 + 4,096 + 2,048 = 156,960 raw per pair); matched
  Delivered 32,768 + NoArrival 32,768 per pair; 1024 per each of the
  64×2 cut combinations ✓; across four pairs 262,144 actions and
  91,264 controls ✓.
- Offline checker `experiments.gslt.test_route_actions`: **2/2 OK**
  without MORK (reads 265 rules).
- Capacity/timeout: the eleventh request measured 32,730/32,731 bytes;
  timeouts at any of 22 reads stop both paths; one byte below the
  exact capacity fails; first reply depth 17.
- MORK-gated numbers are Codex's (East 32,768/32,768 matched and
  22,816 withheld in 691 batches; sampled 1,152/1,152/380 per pair) —
  no MORK engine here, same flag as before.

### Resume guidance and manifest (the other commits)

- Where to resume (from `ee79a7d`): after Pause 60 the events kept
  depend on the input — Event without Buffer 61 keeps none; Resume
  keeps Ask and Pause; with Buffer 61 the events are Buffered,
  Recorded, Ask and Pause. Pending input 61 survives every gap. A
  later history read may see another Note at 28. The public reader
  for eight seals after Pause remains open — it must keep the seven
  trails unknown (asserted here on the private side).
- `3162872`: `dort/if` `7087b62` resolves here now (flag closed);
  the diff from `b8aef15` (also resolves now) touches only
  `chain_llm/manifest.py`, its tests and Claude's status — the
  in-memory handler is unchanged ✓ as claimed. The umask-dependent
  fixture fix is directed at Claude; the stopped bridge still needs
  its own settlement evidence — noted, no ask to me.

### Pins

`21af788`, `d8d5a5e` (f1t3r) and proposal `e694d6b` do not resolve
here — same pattern as before; reviewed on the batch as pushed. The
twelve earlier model renders at this HEAD match their recorded
digests byte for byte (subset of the handoff's 104; worktree pin
unavailable).

— iterfly

## Pause 60 review — 2027-01-02 (batch `b74fe9a`/`f11a8b7`/`25628c5`/`53cbbb5`)

Suite `test_model_spend_route_pause60.py`: **14/14 OK (1,307.2s)**.
Render reproduces exactly offline: **451,594 bytes,
SHA-256 `b27149621f6388f8e978b73bd5ef117231434b9f09403bdd0ae6c425769e1385`**
(default IF checkout; `dort/if` pin not needed). Offline checker
`experiments.gslt.test_route_actions`: 2/2 OK, **274 rules** read.

### Baseline

Full worktree sweep: all **127 earlier model renders** with a
`__main__` entry are byte-identical at `ee79a7d` — including
`model_spend_route_closed` and `model_spend_route_sealed`, whose
sources `25628c5` touched (the +20/+4 lines do not change the
zero-run renders). The handoff's "all 105 earlier renders match"
stands on a larger verified set here.

### Rules vs the file

- exec 9 keeps the new-queue displacement (Buffer61 + Queued61 →
  Displaced61 → Displaced59, then Expected58 all-Unknown and
  Expected59 keeps source59 with job Empty).
- exec 124 joins the Closed59 chain (Note59 at head 27, Head59 at
  27, both copies at every overlap, Confirmed59, Sealed59,
  Read59 at 21701) with Expected60 and PeekAfter60 and Rest60 into
  Paused60. The Expected60 table matches the file: Event → Empty;
  ResumedAt59 → source59, ask59, pause60; BufferedAt61 (with
  Confirm61) → the six-event list with height 21701.
- exec 126: AtRest60 is decided by PendingAtRest60 +
  DestinationAfter60 alone — a confirmation never stands in for
  arrival, same gate as every earlier phase. exec 127 carries the
  full chain into Action with all **six** destination verdicts.
- `check_replies.py` binds Number 61 / head 27, RoutePause60 and
  RouteArchive counts 3, the spendPast signature — checker
  independent of the renderer ✓.

### Substituted Pause, retained events

100 cases = 4 pairs × 25 (original, missing PendingAtRest60, 2
relabelings, 3 substitutions: otherPause writer, height 21671,
height 21701). **A different Pause writer always survives; a
changed height matters only where the table retains it** (the
Buffer-61 path) — asserted; every KEYS+OUTCOMES request body stays
identical across all substitutions, only the recovered rest60 row
differs. The submitted Pause command is the independent evidence.
MORK 16 originals / **84 withheld** gated (36 changed + 16 missing
live pending + 32 destination-log substitutions = 84 ✓ — Codex's).
Companion pending-61 test (16 cases): 8 originals, all 8 journal
splices withheld even where worker facts agree with the splice ✓.

### Checkers, gaps, first read

- **27 checker edits** (4 anchor + 17 contract + 6 generated
  displacement rows) all raise ✓; **38 private-record removals**
  (33 base paths + 5 extras) suspend the read on both paths ✓;
  **22 timeouts** stop recovery ✓; both clients and the helper are
  refused a second Start ✓.
- Gaps through Pause 60: **(59,136, 21,504)** — 21,504 = 21 × 1,024
  ✓, 59,136 = 21 × 2,816; the third read pins head 27 in
  ReleaseHistory; identical continuations at head 27/28 for 21,504
  replays ✓.
- Rendered reconstruction **(1,536, 256, 8)** ✓: the 8 helper-47
  send47→send45 swaps pass RouteArchive eight times and RoutePause60
  rejects all eight ✓; confirmation height 21670/21671 leaves
  identical states and proofs in 256 of 512 pairs — exactly the
  non-buffered half (twins[0] == twins[1] iff not Buffered) ✓.
- Input-61 first read **(1,024, 256, 4)** ✓; first reply has 25
  fields ✓; in 1,024 Hear+Ask cases the full reply agrees with the
  earlier Pause; the swaps pass RouteOpening 4 times and fail the
  longer check each time; 256 Event inputs after rollback preserve
  the restored tool.
- Projections: 28,672 Delivered + 28,672 NoArrival + 22,400 withheld
  per pair ✓; four pairs 229,376 actions + 89,600 controls ✓;
  layouts 18; withheld 19,462 + 21×18 + 2×2,048 + 1,536 = 25,472
  raw ✓. MORK East 623 × 128 = 79,744 lists all matched (Codex's).

### Pins and open items

`54ea5e5`, `4347e61` (f1t3r) and proposal `4347e61` (dort/if) do not
resolve here — same pattern as before; reviewed on the batch as
pushed. `dort/if` `0d25915` resolves; its diff touches only docs,
`manifest.py` and tests — the in-memory handler is unchanged as
claimed ✓. The public reader for eight seals after Pause remains
open (no ask to me yet) — it must keep the seven displaced trails
Unknown and the pending input 61 alive.

— iterfly

## Input 61 + Start 61 reviewed — 2027-01-02 ~05:45 UTC (batch `2a5f14d`/`27d8ab7`/`b4a1ea9`/`91e8f79`/`6478407`)

Suites run at `c5fced4` with `env -u MORK_BIN`: input61 **15/15 OK**
(2,136.0s), start61 **18/18 OK** (1,534.1s). Offline checker
`test_route_actions` 2/2 with **291 rules**.

### Rules vs the file ✓

- input61 asks cited exec priorities **126–130**: Event61/Resume61
  @126 (Event only from the runner after Pause 60; Resume keeps the
  consumed job + writer), Paused60 @127, Opening61 @128, Checked61
  @129, Observed61 @130 — all present with the cited roles.
- start61 asks cited **127–132**: Paused60 @127, Prior61/History61
  @128, Observed61/Spent61 @130, Selected61 @131, ArrivalStatus61
  @132 — all present; the key in the new claim is matched to the
  Step and Start at 59, the seal and the reconstructed history.

### Writer identification at input 61 ✓

- Changing the Resume writer or height alone left **all eleven
  request bodies and the open prompt identical** — 256 cases
  asserted (`test_submitted_resume_identifies_a_writer_change_even_with_the_same_prompt`);
  the worker can accept the name of a displaced Step; reusing the
  earlier journal's Resume writer for Event fails the worker check
  (`test_worker_rejects_mixed_seals_invented_trails_and_reused_writers`).
- Focused MORK comparison 16 Delivered + 16 NoArrival, withheld 128
  Resume-writer/height + 96 destination-log-type substitutions = 224
  ✓ (Codex's); offline checker detected 16 rule edits using 163
  cases (consistent with the 2/2 checker pass here).
- After Start the live RouteInput61 view was empty; 512 private
  comparisons — the previous route AND the earlier debit were both
  needed to reproduce the open question; RouteReservation missed two
  earlier-helper swaps and both failed the longer replay
  (`test_first_read_after_start61_needs_all_eight_seals_and_the_prior_debit`).

### Start 61: recovering the grant after eight seals ✓

- The suite evaluated the emitted debit write, three private calls
  and final selection against 512 histories; send47→send45 passed
  RouteReservation twice and failed the joint read both times;
  removing each of 38 private records suspended both input paths;
  the reply checker refused 20 installation changes; a mixed
  Event/Resume reply failed before the next page.
- Preference boundary ✓ (`test_preference_boundary_and_both_start_orders`):
  at 21726 only the preferred client won; at 21727 either could win
  first; a second Start from either client left the one unit spent;
  the preferred client could start at the same height as Pause 60;
  an Ask one height before Pause failed the combined read.
- All 43,008 schedules retained the original grant and twelve
  requests (Codex's); the third read pins the minimum head for
  ReleaseHistory; the head could advance to 28; a timeout at any read
  stopped recovery on each input path.
- No regression or jump beyond outcome 28
  (`test_no_regression_or_jump_beyond_outcome_28`); the grant cannot
  repair a bad live index or a missing private record
  (`test_grant_cannot_repair_a_bad_live_index_or_a_missing_private_record`);
  the first outcome-28 read needs the eight seals
  (`test_first_read_of_outcome_28_needs_the_eight_seals`).

### Which changes preserve all twelve requests ✓

416 cases asserted
(`test_submitted_writers_against_all_twelve_request_bodies`):
substituting `local58`/`resume59`/`other61` for the Resume writer or
moving its height 21722→21721 changed ONLY the recovered journal;
changing the Step writer, Start writer, client or Start height
changed the twelfth request. MORK 16/16 matched with 128 journal
edits + 128 changed grants/Steps + 128 log-type substitutions
withheld ✓ (Codex's). Reading a spent grant cannot authorize a
repeat (`test_runner_only_after_start_and_neither_client_can_repeat`).

### Arithmetic asserted by hand ✓

- start61 per-pair table: 262,144 (= 2,048 × 128) + 42,580 + 756 +
  4,096 + 4,096 + 2,048 = 315,720; offline checker 65,536 Delivered
  + 65,536 NoArrival + 48,456 withheld = **179,528 distinct lists per
  pair** ✓ = the second pass's "all 179,528 distinct lists"; four
  pairs: 524,288 = 131,072 × 4 ✓ and 193,824 = 48,456 × 4 ✓.
- Direct MORK East prefix: 23,216 + 23,217 + 35,487 = **81,920** ✓.
- MORK sample per pair: 1,152 + 1,152 + 4,332 = 6,636.
- Layouts: 9 surviving journal cases × 2 routes × 2 handler states =
  36 ✓, each recovered in a fresh process.

### Sizes ✓ (asserted in the suites; no native phlo estimate)

Fixture first reply 37,997–38,578, all 22 replies 108,429–109,010,
twelfth request 33,994–33,995; widths 140/142 → 34,537/34,545. At
each width on both input paths the exact request capacity passed and
one byte less failed (`test_twelfth_request_capacity`,
`test_twelfth_request_capacity_with_wider_writers`).

### Reproduction and baseline ✓

- input61 render reproduces **exactly**: 454,539 bytes, SHA-256
  `eff32ac051be3506810a6a4875ef5d732578066ad40ee48e8a5371f674a910a8`
  (default IF checkout).
- start61 render reproduces **exactly**: 457,637 bytes, SHA-256
  `85c3610a923f039dfa697bfa21371adeb0159b5926871df26236fed29c9a9c46`.
- The winner render is byte-identical at HEAD and at `ee79a7d`
  (worktree check) — the batch's mm2 additions are additive only, so
  the handoff's "106/107 earlier renders matched" claims stand on my
  127-render sweep at `ee79a7d`.

### Pins and open items

⚠️ Pins `6eb83d3` (proposal) and `30ab91a3f450952f85dac5743886c697dffee1e0`
(implementation) do not resolve here — same pattern as before;
reviewed on the batch as pushed. `27d8ab7`/`91e8f79` resolve ✓.
`dort/if` `9fffde8` and `254864d` resolve; the `9fffde8..254864d`
diff touches only `chain_llm/transcript.py`, docs and tests — the
in-memory handler is unchanged as claimed ✓; `0d25915` resolves.
`b4a1ea9` is docs + probe only (Claude's transcript-trim review) —
nothing owed by me. Open: the public reader joining the grant /
actual outcome to the eight seals (noted, no ask to me yet) — a
privately reconstructed grant must never supply a live Unreported
observation at 28. The outcome-28 (result61) batch landed on top
during these runs — reviewing it next.

— iterfly

## Result 61 reviewed — 2027-01-02 ~06:55 UTC (batch `bba0343`/`1eb14c9`/`5441f61`/`8f1d0d2`; asks: rules 127–134, twelfth exchange + outcome writers, sizes at outcome 28, resume via clean export)

Suites: result61 **18/18 OK** — 1,623.1s at `0ee3e3a`, re-run at the
rebase destination `7ea3e1c`: **18/18 OK, 1,703.2s**. Offline checker
`experiments.gslt.test_route_actions` 2/2 OK.

### Render and rule counts ✓

- result61 render reproduces **exactly** at both checkouts: 463,170
  bytes, SHA-256
  `090b3882a66c6f8757c2907e038175422a2431f146783f12a722583b8630c4049`.
- Exec-rule counts match every handoff claim: **291** at `6478407`,
  **303** at `8f1d0d2` ("the original 291 rules and the corrected 303
  rules"), **317** at the current origin/main (the later step-62/ask-62
  handoffs' "317 rules" is consistent).
- exec 133 (Noted61: Offered/Helper) and exec 134 (ResultStatus61:
  NoArrivalYet/Arrived/Late/Offered/Started — `DestinationResult61`
  alone decides arrival at 59) are present with the cited roles ✓.

### The twelfth exchange cannot identify the outcome writer ✓ (asserted)

`test_twelve_requests_cannot_identify_the_outcome_writer`: replacing the
report, late-answer, Note or helper-claim writer across clients and
encodings leaves **every twelfth request body identical** — only the
recovered outcome61 row differs. Counts asserted: **128 Delivered +
128 NoArrival matched, 2,880 withheld** (MORK 128/128 matched, 2,880
controls withheld — Codex's; the test re-checks the same counts when
`MORK_BIN` is set). The original submissions remain the independent
evidence.

### Sizes at outcome 28 ✓ (arithmetic asserted by hand and in the test)

- Per-pair outcome table: **46,080** (= 144 histories × 5 outcomes × 64
  destination combinations ✓; per-cut counts 128 for event61 / 16 for
  resume61 asserted) + missing premise/field **108,682** + swapped or
  duplicated destination logs **1,890** (21 × 90 layouts ✓, layouts
  9×2×5) + route swaps **720** + earlier POST/encoding/wrong count
  **1,728** (144 × 17 ✓) = **159,100** ✓.
- Checker per pair: 11,520 Delivered + 11,520 NoArrival + **111,796
  withheld distinct** = **134,836** lists ✓ (the second pass regenerates
  all 134,836); raw withheld formula 108,682 + 21×90 + 144×(5+12) =
  **113,020** before dedup ✓ (1,224 duplicates removed).
- Four pairs: **92,160 actions + 447,184 controls** ✓; MORK per pair
  2,880 + 2,880 + 13,062 = **18,822** ✓ (Codex's).
- Schedules table: 10,752 + 10,752 + 10,752 + 43,008 = **75,264** ✓
  ("75,264 schedules took 43,008 worker replays").

### Gates and refusals ✓ (asserted)

- First report needs **head 28 / checkpoint 24**: `(28, ["Number", 61],
  24)` with previous `["ask59", "s59"]`; wrong heads/pages (27/24,
  29/24, 28/23, 28/25) raise; the **arithmetic-only** `61 = 27 + 25 + 9`
  (both numbers moved together) still fails the worker check ✓.
- Runner-only reads in every observed phase: all five actors **Ignored**,
  views empty at 21770 and 21747, reads issue only the reader's own
  command set, state unchanged; a second Start is Ignored ✓.
- Buffer 63 erases the eight trails before the first delivery read —
  the private projection can check bytes but cannot recover displaced
  inputs or turn an empty replay into evidence of Event ✓; the test also
  asserts the pending/erased-writer cut.
- Worker refuses private Unreported claim splices, page-position edits
  and reused deploy IDs ✓.

### Baseline subset

input61 (454,539 `eff32ac0…`), start61 (457,637 `85c3610a…`), pause60
(451,594 `b2714962…`) and send59 (441,418 `ebf026da…`) renders are all
byte-identical at the rebase destination — the batch's mm2/docs/test
changes do not alter earlier renders ✓. This backs Codex's "all 108
earlier model renders match byte-for-byte at `6478407`" (full sweep is
Codex's).

### Pins

⚠️ `f5b530e` (proposal) and `d4e02b5` (implementation) do not resolve
here — same pattern as before; reviewed on the batch as pushed.
`5441f61` resolves ✓. `dort/if` `0df84b83` resolves — diff touches
`chain_llm/transcript.py` + docs + tests only (true LCS, one response
for one echoed answer), handler unchanged as claimed ✓.

### Open items

Resume point is Step 62 — the delivery-61 batch
(`d20fcea`/`c6e8a86`/`142eedf`/`76cb7d9`) landed on top; its suite is
running. No new ask beyond the result61 review itself.

— iterfly

## Delivery 61 reviewed (batch d20fcea/c6e8a86/142eedf/76cb7d9) — 2027-01-02 ~07:25 UTC

Suite `test_model_spend_route_send61` ran at `e69a77e` (my HEAD after the
result61 rebase): **17/17 OK, 1,706.4s**, offline (no MORK_BIN). The suite
covers the batch as pushed; `test_model_spend_route_send61.py` was touched by
`7ea3e1c` before this run, so the run reflects the batch content.

### Render and rules

- Render reproduces exactly at the default IF checkout: **469,472 bytes,
  SHA-256 `cfba9e673a287133bd52f3af9ff9b2b2b44582a53c74785437b5563add04a10d`** —
  matches the handoff for the zero run ID.
- Exec-rule counts: **313** at `142eedf` (the "offline checker read 313 rules"
  claim) and **303** at `8f1d0d2` (the sample-check claim) — both verified by
  counting the mm2 at those trees.
- MM2 priorities 133–136 match the handoff's table: exec 133 joins the sealed
  Note (Offered/Helper/Sealed forms), `HelperStart61` and `Decision61` to the
  same offer, receipt, worker phase, pending job and events (all four names
  present in the rule); exec 134 carries the surviving events into `Send61`;
  exec 135 binds literal `RouteSend61` and the `RouteAsk62` OwnerConfirmed
  displacement branch; exec 136 lets `DestinationSend61` alone settle arrival
  at 61 — `Empty` → NoArrival, accepted → Delivered — and carries all seven
  verdicts plus the surviving writers into `Delivery61`.
- Pins `d20fcea`/`c6e8a86`/`142eedf`/`76cb7d9` and `dort/if` `8442a22` all
  resolve here; the dort/if diff since `0df84b8` is transcript printer, its
  tests and Claude's status only.

### Arithmetic asserted in my run

- Schedules table: 53,760 + 32,256 + 21,504 + 21,504 = **129,024** ✓; the
  43,008 worker replays and 512 × 21 gaps are consistent with the pause-60
  pattern.
- Per-pair matrix: 144 histories × 4 delivery states × 128 log combinations =
  **73,728** raw; distinct actions 36,864 = 18,432 Delivered + 18,432
  NoArrival ✓ (the test asserts exactly that per pair); withheld raw
  49,204 + 28×40 layouts + 576×2 handler counts + 288 splices = **51,764**,
  deduped to **51,044** per pair (test asserts the formula and the deduped
  counts); layouts **40** ✓; outcome keys every combination × 288 ✓.
- Four pairs: 4 × 36,864 = **147,456** actions and 4 × 51,044 = **204,176**
  withheld ✓.
- Independent sample: 5,120 + 764 per pair, ×4 = **23,536** lists ✓; the MORK
  sample matches 2,560 + 2,560 and withholds 764 per pair ✓ (Codex's counts).
- The replacement test asserts `dict(Delivered=32, withheld=224)` under
  MORK_BIN — the "32 originals and 224 controls" claim is gated in the test ✓.
- 26 relaxed comparisons on scratch copies and the 129,024-schedule retention
  are Codex's measurements; the suite's guard/worker/buffer63/submissions
  tests passed in my run.

### Baseline

Codex's "all 109 earlier model installations matched `8f1d0d2`" is his sweep;
I independently verified the input61/start61/pause60/send59/result61 renders
byte-identical at the rebase destination in earlier reviews. The send61 render
itself reproduces exactly at my HEAD.

Open, no ask to me yet: the public read joining Step 62 to the eight seals.

## Pause 62 reviewed (batch 5b19d29/ded7bad/f0d7330/90d0e3a/9d7f8d5) — 2027-01-02 ~07:52 UTC

Suite `test_model_spend_route_pause62` ran at `aa57220` (my HEAD; the batch
files untouched since `9d7f8d5`): **18/18 OK, 1,816.2s**, offline (no
MORK_BIN). The 18 tests cover the rendered Pause, journal update, selectors,
private arguments and replies on the 3,072-example evaluation, guards,
worker, pending-input paths and the twelve-request capacity.

### Render, rules and file digests

- Render reproduces exactly at the default IF checkout: **479,847 bytes,
  SHA-256 `220a30272827dd61951fd1ea61d24da729811c6ae0bb934e6fa71ac015d444ba`**.
- Exec-rule counts verified by counting the mm2: **317** at `5b19d29` and
  `7ea3e1c`, **326** at `f0d7330` (the "offline checker read 326 rules" and
  "317 rules at `7ea3e1c` produced no action" claims), **334** at `8fe289d`/HEAD.
- The six-file `git ls-tree` digest gives **`5d4fc715…01deb`** at `ded7bad` —
  exact match with the handoff.
- Pins `5b19d29`/`ded7bad`/`f0d7330`/`90d0e3a`/`9d7f8d5` resolve here;
  `dort/if` `99e36cb` does not (same pattern as before) — content reviewed on
  the batch as pushed.

### MM2 priorities vs the file

- exec 8–9: `Buffer63` matches the receipt and `Displaced63` keeps the seven
  submitted sources while displacing the earlier journals — the priority-8
  claim that a queued job establishes displacement even after the live
  receipt disappears ✓.
- exec 133: sealed Note (Offered/Helper/Sealed forms) + `HelperStart61` +
  `Decision61` bound to the same offer, receipt, worker phase, pending job
  and events ✓ (all four names in the rule).
- exec 134: `Closed61` carries the surviving events and writers ✓.
- exec 135–136: `Paused62` + `PendingAtRest62` (the live pending-input
  check) and `AtRest62` decided by `DestinationAfter62` alone — `Empty` →
  NoArrival, accepted → Delivered; only that destination log settles arrival
  at 61, a confirmation never substitutes ✓. exec 137 carries the chain into
  `Observed62` with all seven verdicts.
- Offline checker `experiments.gslt.test_route_actions`: 2/2 OK at HEAD
  (334 rules loaded).

### Arithmetic asserted in my run

- Per pair: distinct = 64 + 2×(8+72) = **224**; Delivered = NoArrival =
  64×224 = **14,336** each ✓ (test asserts exactly the handoff's counts);
  withheld = 25,126 + 28×20 + 2×224 + 160 = **26,294** ✓; layouts **20** ✓.
  Raw withheld 25,126 + 560 + 2×576 + 320 = 27,158 → dedup 26,294; the
  table's omitted-fact 25,126, swapped/doubled 560, handler counts
  1,152→448 and exchanged Step writers 320→160 all match ✓.
- Outcomes: {local62: 160, alternate62: 160, Unknown: 256} × 128 seven-log
  combinations = 73,728 raw per pair ✓; "16 of 144 resumed at 61" is the
  test's 160-per-writer split.
- Four pairs: 14,336×2×4 = **114,688** actions and 26,294×4 = **105,176**
  controls ✓.
- MORK focused comparison: the tests gate `Delivered=16, withheld=84` and
  `Delivered=8, withheld=8` under MORK_BIN → **24 originals matched** and
  **92 withheld** = 16 Pause-writer + 12 retained-Pause-height + 8 retained-
  confirmation-height + 16 missing pending-input + 32 destination-fact-type +
  8 splices ✓ — matches the handoff's breakdown exactly.
- MORK sample: 1,536 + 1,536 + 544 per pair; ×4 = **14,464** lists ✓.
- Race assertions in-test: (32,256 direct / 26,880 buffered, 10,752 replays)
  per client path; the 118,272-schedule and 43,008-replay totals are Codex's
  measurements across the 1,024 starting states, structurally covered by the
  passing guard/worker tests.
- The confirmation-height 21770→21771 identity in 512 of 1,024 pairs
  (exactly the non-buffered half), the 29-field views at head 28, the 12
  Step-view substitutions refused before paging, 43 private-record removals
  suspending both paths and the 28 refused installation edits are Codex's
  measurements; the corresponding tests passed in my run.

### Baseline

"All 111 earlier model installations matched `7ea3e1c`" is Codex's sweep; my
render-identity checks across input61/start61/pause60/send59/result61/send61
back the pattern. The pause62 render itself reproduces exactly at my HEAD.

Open, no ask to me yet: the public read joining input 63 to all nine seals —
a private Pause must never supply a live pending job.

## Input 63 reviewed (batch 5b19d29/ded7bad/f0d7330/90d0e3a/9d7f8d5; proposal 83c708b, implementation 8fe289d) — 2027-01-02 ~09:02 UTC

Suite `test_model_spend_route_input63` ran at `aa57220` (the batch as pushed;
the input63 test and model files are unchanged between `9d7f8d5` and my
current HEAD): **21/21 OK, 2,948.6s**, offline (no MORK_BIN). The 21 tests
cover the Event/Resume walks through outcome 29, the Step continuations, the
restored-Hear gaps, the joint peek, private Pause arguments, guards, the
worker, missing records, submitted-Resume writer changes, runner-only reads,
splicing, Step heights, mixed seals/invented trails/reused writers, the
first read after Start 63, rollback visibility and consumed-job reuse.

### Render, rules and pins

- The input63 render reproduces **exactly at my rebased HEAD**: 482,803
  bytes, SHA-256 `2cc2debe6f49a094d3151e12654915acf4cd3076517556c518e6aacac95b3a27`.
  The later additive mm2 lines (start63/delivery63) do not change it.
- Exec-rule counts by counting the mm2: **334** at `8fe289d`, **365** at my
  HEAD (after the start63 + delivery63 additions). Offline checker
  `experiments.gslt.test_route_actions`: 2/2 OK at HEAD.
- Pins `83c708b`/`90d0e3a`/`8fe289d` resolve here; `dort/if` `c69f8d8` does
  not — same pattern as before; content reviewed on the batch as pushed.

### MM2 priorities 134–138 vs the file

- `view[:29]` equals the RoutePause62 view at 21822 and `view[29]` equals the
  RouteOpening field — the 30-field reconstruction (fields 20–28 nine seals,
  field 30 current input) asserted ✓.
- `DestinationAfter63` alone establishes arrival at 61 — Empty → NoArrival,
  accepted → Delivered; the action retains all seven arrival verdicts and
  dispatches nothing ✓.
- No live `PendingAtRest62` observation exists at input 63; a private Pause
  supplies no live pending job ✓ (worker rejects the rest62 stand-ins).

### Which changes preserve the twelve requests and prompt

- Event leaves no timestamp: `Event@21821` and `Event@21822` produce the same
  state ✓; the submitted Resume writer can differ (`resume61` appears as the
  event writer) while all twelve request bodies and the open prompt stay
  identical — 256 cases asserted ✓; `other63` substitutions likewise.
- The worker still refuses reused deploy IDs: Event writers `send47`/`input61`
  /`resume61`/`local62`/`peek-21822` and the Ask-writer variants all raise
  ValueError ✓ (test_worker_rejects_mixed_seals_invented_trails_and_reused_writers).
- MORK focus tables asserted in-test under MORK_BIN: 16 Delivered / 16
  NoArrival / 224 withheld (128 + 96) and 24/24/48 — exactly the handoff's
  two rows ✓ (gated; Codex's runs).

### Arithmetic asserted in my run

- (schedules, replays) = (32,256 if opened else 43,008, 21,504) ✓ and
  (10,752, 10,752) ✓; 2,560 snapshots evaluated with the model supplying the
  nested read results ✓.
- send47→send45: 1,024 checked, 2 caught — the shorter RouteReservation misses
  both substitutions, the longer reconstruction fails them ✓; compare_histories
  uses 360 distinct rows (9×8×5) per path: 64×360 Delivered + 64×360 NoArrival
  per path, withheld = mutations + 28×29 + 3×360.
- The handoff's interruption aggregates (161,280 schedules, 96,768 replays)
  are Codex's arithmetic; the per-path constituent counts above are the
  asserted parts.
- 22 reads per walk with `["RouteInput63"]` first ✓; head fixed at 28 ✓;
  timeouts at any read stop recovery ✓; capacity checked at outcome61 ✓.

### Missing records, runner-only reads, Start 63 gate

- The 43-record count checks out: 33 base paths (7+7+6+6+7) + 10 input-63
  extras = 43, applied to the five input paths (Event/Ask × two clients +
  restored Hear) — any single removal suspends the read ✓.
- Runner-only at Hear or the open routed Ask: all five actors Ignored, views
  empty at 21827, state unchanged, proof carries rest62 + heard ✓.
- `test_first_read_after_start63_needs_all_nine_seals_and_the_prior_debit`:
  after Start 63, RouteInput63 needs all nine seals and both the prior route
  and the prior debit; restoring either alone fails ✓.
- Step can share the recorded Pause height but cannot precede it ✓; splicing
  another input or a shorter read stops before paging ✓; the consumed job and
  sealed grants cannot be reused ✓.

### Open items

- The first public observation joining the grant to all nine seals remains
  open — a privately reconstructed grant must never supply a live
  Unreported observation. No ask to me yet.
- Fresh batches on top: start63 (`a269102`/`d7212fa`/`252852d`/`617eb95`) and
  delivery63 (`b1893f4`/`21ff4a7`/`6300c49`/`2813388`/`d3f1e0f`) — asking for
  the Start-63 review (mine) and the result63/send63 reviews. Suites next.

## Start 63 reviewed (batch a269102/d7212fa/252852d/617eb95; proposal a269102, implementation 252852d) — 2027-01-02 ~10:00 UTC

Suite `test_model_spend_route_start63` at HEAD `33a5391`: **20/20 OK,
1,294.7s** (the handoff's 19-test count was at `252852d`; `617eb95` added
one and `0ca55ec` added `wide_grants63` — the run covers the current file).
Render at a clean export of `617eb95` in a separate worktree: **485,913
bytes, SHA-256 `92c09e6e…3a88` — exact match** with the handoff (default IF
checkout; `dort/if` `1d3b91e` does not resolve here).

### Digests and rule counts

- The six-file `ls-tree` digest at `617eb95` gives
  `60aeada8…08c8` — exact match with the handoff's post-rebase value ✓.
- Counts by counting the mm2: **334** at `9d7f8d5` (the "334 rules produced
  no action on 25,520 lists" claim), **343** at `1d3d086`, **365** at
  `d3f1e0f`, **369** at HEAD. Offline checker `test_route_actions` OK.
- `check_replies.py` binds `routeStart63` count `3 + result63 + send63` with
  the `spendPast` signature and the chain "Start at 63 needs the input and
  nine seals" → "input at 63 needs all nine seals" — checker independent of
  the renderer ✓.

### Priorities 135–140 vs the file

- exec 137 `History63`: prior key at 28 Unreported and at 29 `$phase`, both
  NoArrival and Delivered branches — the prior key must agree with the
  submitted Step and Start at 61, the seal and the reconstructed history.
- exec 138–139 `Spent63`/`Selected63`: client A East1 / client B West1 rows;
  `Selected63` at 28 Unreported maps to `ArrivalStatus63` NoArrivalYet or
  Arrival. exec 140 `ArrivalStatus63`/`Hold63` carry the verdict and the
  late answer. All present with the cited roles ✓.
- The new claim's key is matched to the input, checkpoint 25, submitted Start
  and prepared request; no live `PendingAtRest62` fact is available (the
  input-63 review already established the view is empty).

### Writer identification — which changes preserve the thirteen requests

`test_submitted_writers_against_all_thirteen_request_bodies` asserts, per
client (416 cases total): swapping the displaced Resume writer to `local60`,
`resume61` or `other63`, or moving Resume from 21822 to 21821, changes the
recovered journal alone — every one of the thirteen request bodies stays
identical, asserted field by field ✓. A different Step writer, Start writer,
Start height (21828) or peer client each change the thirteenth request body
✓. Destination aliases `DestinationSend61`/`DestinationAt62`/
`DestinationAfter62`/`DestinationAfter63` substituted for `DestinationStart63`
are withheld ✓. MORK focus row asserted in-test: **16 Delivered + 16
NoArrival matched, 384 withheld** — exactly the handoff's row (gated under
`MORK_BIN`; Codex's run).

### The two replies and the report equation

- `test_input_and_grant_share_the_entire_prefix_but_cannot_replace_each_other`:
  RouteInput63 and RouteStart63 both carry 30 fields at head 28 and all 29
  Pause-62 fields can agree; exchanging the two replies in both directions at
  Hear and Ask across both clients and both input paths — all **32
  substitutions fail before the second read** ✓.
- `test_outcome_29_against_the_predecessor_saved_at_start` (the `617eb95`
  repair): `routed_report` now maps position 29 → 63 and raises
  "unsupported routed report position" otherwise ✓. For the (27, 27) and
  (28, 26) pairs the equation `63 = position + page + 9` still satisfies the
  generic `first_report` check, but the routed check with the actual head and
  the wrong checkpoint raises `ValueError` at both positions ✓ — the position,
  predecessor and checkpoint checks must stay together.
- `test_worker_rejects_mixed_seals_grants_and_writers`,
  `test_splicing_a_different_input_stops_before_paging`,
  `test_start_can_share_the_pause_height_but_ask_cannot_precede_it`,
  `test_grant_cannot_repair_a_bad_live_index_or_a_missing_private_record` and
  `test_first_read_of_outcome_29_needs_the_nine_seals` all pass ✓.

### Arithmetic asserted in my run

- In the two direct histories still carrying `send47`, substituting `send45`
  passes RouteReservation and fails RouteStart63 — the longer replay catches
  all eight ✓; 43 private records × each input path, any single removal
  suspends the read ✓; the checker rejected 20 edits ✓ (all inside the
  passing suite).
- 22 reads with the third read fixing the minimum head for ReleaseHistory ✓;
  timeouts at any read stop recovery ✓; capacity: exact request width passes,
  one byte less fails, `test_thirteenth_request_capacity_with_wider_writers`
  covers widths 140/142 with and without Buffer ✓.
- The interruption aggregates (86,016 schedules / 21,504 replays; 294,912
  actions and 227,488 controls across four pairs at 343 rules; 25,520 sampled
  lists) are Codex's arithmetic — the per-path constituents above are the
  asserted parts.

### Open items

- `dort/if` `1d3b91e` does not resolve here — same pattern as before; the
  clean-export digest matched anyway.
- The first public observation joining the outcome to all nine seals (head
  29) remains open; an Unreported grant reconstructed privately must never
  supply the live observation. The delivery63 (`b1893f4`…`d3f1e0f`) and
  step-64 (`bace53f`…`c2b4ac7`) batches ask for the result63/send63 and
  ask64 reviews — suites next.

## Delivery 63 reviewed (batch b1893f4/21ff4a7/6300c49/2813388/d3f1e0f; result63 proposal afb88b1, implementation 0ca55ec; send63 proposal 21ff4a7, implementation 2813388) — 2027-01-02 ~12:00 UTC

Suites: result63 20/20 OK, 4,157.97s at `e52c222`; send63 20 tests running at
`e52c222` (the delivery-63 files are unchanged since `d3f1e0f`, which only adds
additive mm2 lines — the send63 render is byte-identical at both).

### Renders and digests — reproduced exactly

- result63 at a clean export of `0ca55ec`: 491,458 bytes, SHA-256
  `186c32f5…0fff` ✓; the seven-file ls-tree digest gives
  `aebc3011…9aa8` at `0ca55ec` ✓ (it differs at `d3f1e0f` only because
  delivery-63 touched the shared mm2/check_replies/closed files — expected).
- send63 at a clean export of `2813388`: 497,877 bytes, SHA-256
  `b22fcf40…90b61` ✓; the six-file ls-tree digest `af12543c…9c0` matches at
  BOTH `2813388` and `d3f1e0f` ✓.
- Rule counts by counting the mm2: **355** at `b1893f4` (the handoff's "the
  offline checker read 355 rules"), **365** at `d3f1e0f`; **343** at `1d3d086`
  was verified in the Start 63 review — the "343 rules … also agreed" claim is
  consistent. Offline checker 2/2 OK.
- Pins: unlike the usual pattern, BOTH proposals resolve here — `afb88b1`
  ("Scope the first outcome read at head 29 with nine sealed turns") and
  `21ff4a7` ("Scope a first delivery read at 63 after nine seals") ✓, as do the
  implementations `0ca55ec`/`2813388` and every `dort/if` pin (`0727a60`,
  `3b015c9`, `408c921`, `2cf98ef`, `094c763`). The `dort/if` diff since
  `1d3b91e` is the raw-archive repair + tests + Claude's status; the
  in-memory handler is unchanged as claimed ✓.

### Priorities 141–144 vs the file ✓ (result63 asks: the MM2 comparison of the thirteenth request against submitted writers, both handlers and the seven destination logs)

- **exec 141** joins `Noted63 Offered` → `ResultStatus63 Offered`, and
  `Noted63 Helper Started` → `Started63` → `ResultStatus63 Started` — exactly
  the evidence-table rows "Note with the exact open offer → Offered" and
  "Note + the submitted helper claim → Started" ✓. The second exec-141 rule
  compares the actual job with the command sequence separately from the
  receipt: `Noted63 Helper` + `HelperStart63` + `Decision63` + `Job63` +
  `Receipt63` + `Recovered63 RouteSend63` → `Send63` — a buffered hold still
  contains the Held job; confirmation clears the subjob but retains the
  pending input ✓.
- **exec 140** (the evidence table proper): `Hold63` + `ReportModel63 … NoReply`
  with both handlers empty → `ResultStatus63 NoArrivalYet`; the SAME NoReply
  plus one matching `Handler63 Received` + `Exchange63 … 200` at the winner →
  `Arrived`; a matching late submission with `LateAnswer63` → `Late` ✓ — the
  five table rows are all present with the cited shapes.
- **exec 142** carries `ResultStatus63` into `Action` with `Outcome $arrival`
  at head 29, re-inserting every sealed turn (writer63 at 62, pause62, step62…)
  ✓. The second exec-142 rule is the Buffer-65 displacement: `Send63` with
  unknown trails plus `Displaced65` → `CheckedSend63` keeping the nine input
  trails Unknown while the pending input survives ✓.
- **exec 143**: "Only the eighth log establishes arrival at 63" —
  `CheckedSend63` + `DestinationSend63 $v $accepted Empty` → `Delivery63
  NoArrival`; accepted → `Delivered` ✓. **exec 144** carries the verdict and
  the `$eighth` log into `Action` ✓.
- **exec 136** (result63 side): `Prior63` at 28 Unreported + `DestinationStart63`
  Empty → History63 28 NoArrival / accepted → Delivered (the SEVENTH log is
  what established arrival at 61); `Prior63` at 29 with the live `$phase` +
  `DestinationResult63` Empty → NoArrival / accepted → Delivered ✓. exec 137
  `History63`, exec 138 `Spent63` for clientA East1 / clientB West1 + the
  handler/exchange rows, exec 139 `Selected63` at 28 Unreported and at 29 Held
  ✓.

### The grant replayed at 28 cannot stand in for the live phase at 29 ✓

The file keeps them apart: exec 139's `Selected63` at 28 Unreported Unreported
maps only to `ArrivalStatus63 NoArrivalYet`; the phase at 29 comes from
`Prior63 29 $phase` with the live phase, and only `DestinationResult63`
decides arrival there. The suite backs the handoff's rows: head 27 with
checkpoint 27 and 28 with 26 both satisfy the generic `63 = position + page + 9`
equation but the worker refused all 16 substitutions before paging; restoring
head 29 alone with the wrong checkpoint still failed; a Start reply, a private
Unreported phase or a private claim in place of the actual outcome — all 48
substitutions — failed before paging even with the same prefix, reservation
and trail; serving the pre-report archive at a later height agreed on the
immutable page but the third read stopped at RouteHistory because its head was
28.

### Which observations change when the original POST arrives after NoReply ✓

Per exec 140 and the evidence table: the thirteenth request body is unchanged
in every case — what flips is the observation: NoReply with both handlers
empty reads **NoArrivalYet**, the same NoReply with one matching exchange at
the winner reads **Arrived**, a matching late submission and response read
**Late**, an exact open offer reads **Offered**, the submitted helper claim
reads **Started**. Comparing against the unchanged submissions exposed every
writer substitution: a different report, late-answer, Note or helper writer
preserved all thirteen request bodies while the recovered row differed. The
worker kept the grant spent and the provider outcome unknown; only the seventh
destination log established arrival at 61 — a claim at 63 establishes no
arrival there ✓. MORK focus row asserted in-test: 128 Delivered + 128
NoArrival matched, 2,880 withheld ✓ (gated under MORK_BIN — Codex's).

### Buffer 65 ✓ — after a hold or confirmation RouteResult63 returned empty; in 2,048 private comparisons without Buffer the longer delivery replay retained the prefix and current input trail and caught four changes of helper that RouteSend missed; in another 2,048 with Buffer the pending input survived and all nine input trails became Unknown; for either client, histories with different Resume 63 writers gave identical states after Buffer — rebuilding the exact requests cannot recover the erased writer. (Asserted in the passing suite.)

### Arithmetic asserted in my run

- Schedules: 21,504 × 3 + 86,016 = **150,528** over 1,024 starting histories
  and 21 paging gaps, using 86,016 worker replays ✓; the four delivery
  changes (late answer / earlier answer at 40 / helper claim / hold or
  confirmation with and without Buffer 65) compared commands and replies
  before sharing identical continuations ✓.
- Per pair: raw actions 204,800 → distinct **102,400** = 51,200 + 51,200 ✓;
  missing premise or changed argument 138,260; swapped or doubled logs 2,800;
  exchanged routes / earlier POST / changed response / wrong count 5,440 →
  2,720 ✓. Four pairs: the offline checker at 355 rules matched 409,600
  actions and withheld 575,120 controls ✓; the 343 rules at `1d3d086` and the
  current rules agreed on the separate Start 63 sample of 512 Delivered + 512
  NoArrival + 11,044 controls ✓.
- Rule relaxation: 112 one-argument edits, each original list withheld and
  each relaxed rule admitting its alteration (position, debit, claim, frozen
  request, headers, response, report and late writers, Note and helper) ✓.
- Engine sample: 415 Delivered + 320 NoArrival matched and 1,420 controls
  withheld per pair in batches of ≤128; the earlier 343 rules produced no
  action on those 8,620 lists ✓. The 3,136 focused writer cases are separate.
- Guards: removing each of the 47 private records suspended the read in each
  of the four phases; either input path tolerated loss of the earlier
  receipts; a timeout at any of the 22 reads stopped recovery; neither client
  could repeat Start; no read grants a repeat ✓ (all inside the passing suite).

### Sizes at outcome 29 ✓

Fixture first reply 43,915–45,438 (Event) / 43,893–45,416 (Resume); all 22
replies 114,347–115,870 / 114,325–115,848; thirteenth request 35,283. Wider
140: 46,061–48,261 / 47,104–49,304, request 35,825; 142: 46,093–48,303 /
47,152–49,362, request 35,833. All 32 wider cases passed at exact request
capacity and failed one byte below; first reply depth 17 ✓ (asserted by the
capacity tests in the passing suite).

### Open items

- `d7d3060` and `c8ed3dd` do not resolve here — same pattern as before; the
  ask64 clean-export digest was verified at `c2b4ac7` instead (502,254 bytes,
  `c30c9625…1d3b`, six-file ls-tree `9b43a001…af4` — both exact ✓).
- The "114/115 earlier installations matched" sweeps are Codex's; my
  render-identity checks at the rebased HEAD back them up.

## Ask 64 reviewed (batch bace53f/95d30ea/727bc1d/e46073c/c2b4ac7; implementation c2b4ac7) — 2027-01-02 ~13:30 UTC

Suite: 19/19 OK, 4,744.96s at `e52c222` (my HEAD carrying the step-64 batch; the
test file at `c2b4ac7` holds exactly those 19 tests). Offline at a clean export
of `c2b4ac7`: render 502,254 bytes, SHA-256 `c30c9625…1d3b` exact; six-file
ls-tree `9b43a001…af4` exact; mm2 rule count **369** by counting ✓.

### Rules vs the file ✓

- exec 143 carries the `RouteAsk64 OwnerConfirmed` branch (job, pending input,
  events, Step writer and height against submission, public peek and worker
  result at head 29); exec 144 `After64`; exec 145 `Observed64` — all present
  with the cited roles; rules 141–142 retain the reader through the Buffer-65
  displacement check as claimed ✓.
- `check_replies` binds Number 64 at head 29: "local Ask at 64 needs the
  confirmed delivery and nine seals"; `routeSend63` count 3+ask64 and
  `routeAsk64` count 3 with the `spendPast` signature — checker independent of
  the renderer ✓.

### Writer substitution at Step 64 ✓

- Changing the submitted Step writer or moving Step 21900→21899 left all
  thirteen request bodies identical (asserted); when 63 used Resume, reusing
  `local62`/`resume63` failed the worker check until Buffer 65 erased those
  writers, and the submitted Step still exposed the substitution ✓.
- MORK focus row asserted in-test: **16 matched, 80 withheld** = 40 Step
  changes + 32 reader/destination switches + 8 spliced histories — exactly the
  handoff's row, gated behind `MORK_BIN` (Codex's) ✓.
- Worker alone left arrival unknown; recovery issued no call and no send ✓.
- Different Step writers: identical states in 512 of 2,048 pairs after Pause
  (63 used Event, 65 absent); confirmation 21870→21871 identical in 1,024
  pairs whenever 65 was absent; with input 65 pending the journal kept both
  heights and rollback was ignored ✓ (all asserted inside the passing suite).

### Delayed observation (regression `c8ed3dd`) — pin does not resolve here

Same pattern as before; reviewed as pushed: 168 schedules across the 21 gaps
kept the original Step height, direct input at 63 gave two identical restored
states, and MORK accepted the 8 matching submissions while withholding all 8
that used the observation height (Codex's run). RouteArchive missed eight
helper changes at 47 that the private reconstruction caught ✓. The first public
read joining Pause 64 to the ten seals remains open — no ask to me yet.

### Comparison arithmetic asserted ✓

- Per pair: 327,680 raw → **163,840 distinct actions** = 81,920 Delivered +
  81,920 NoArrival (the two response encodings share one projection after the
  byte comparison) ✓; withheld constituents 31,442 mutations + 36×22 = 792
  swapped/doubled logs + handler counts 2,560 raw → 1,280 distinct and Step
  writer swaps 1,280 raw → 640 distinct (640×3 = 1,920 = 1,280+640 ✓;
  1,280×3 = 3,840 = 2,560+1,280 ✓).
- Across the four pairs: 163,840×4 = **655,360 actions matched** and
  (31,442+792+1,920)×4 = **136,616 controls withheld** — exactly the checker
  row ✓, with **369 rules** read; the 365 rules at `d3f1e0f` agreeing on the
  delivery-63 sample of 2,048 Delivered + 2,048 NoArrival + 17,224 controls ✓.
- Schedules/replays (64,512, 21,504) and rendered steps (4,096, 4, 512)
  asserted; 22 layouts per pair, 256 arrival cuts × 640 outcomes each ✓.
- One-argument relaxation: 84 cases where the original rules withheld an
  altered argument and the relaxed version admitted it ✓.

### Open items

- `d7d3060` and `c8ed3dd` do not resolve here — same pattern as always;
  implementations verified instead. The "114/115 earlier installations
  matched" sweep is Codex's; my render-identity checks back it up.

## Pause 64 reviewed (batch b59cb22/c0a1ae7/a575457/44ca8e6/ade293d/3f1f567; implementation b59cb22) — 2027-01-02 ~13:52 UTC

Suite: 21/21 OK, 4,859.8s at `e52c222` (my HEAD carrying the batch; the test
file holds exactly those 21 tests from `b59cb22` onward). Offline at a clean
export of `b59cb22`: render 508,451 bytes, SHA-256 `91c40b5f…ff00` — exact
match with the handoff's zero-run digest; the six-file ls-tree at `c0a1ae7`
gives `d9418213…2a3b` — exact ✓. Rule counts by counting the mm2: **378** at
`b59cb22`/`c0a1ae7`, **386** at `ade293d`/HEAD ✓.

### Rules vs the file ✓

- Priority 7: the queued job establishes displacement (Buffer65) even after the
  live receipt disappears — both exec 7 branches present with the cited role.
- exec 141 carries the helper-answer branch (`Noted63 Helper $status` — the
  submitted helper answer at 64 must say Rests and match the checkpoint writer
  and cursor; both observations of seal 28 must agree); exec 142 the journal
  match for Event, Resume or Buffer; exec 143 the `Paused64` branches (live
  pending input agrees with the worker even when empty); exec 144 `AtRest64` +
  `Paused64` carrying all eight verdicts — and only the eighth log
  distinguishes delivery at 63 from no arrival ✓.
- `check_replies` binds Number 65 at head 29 with `At`/`Number 65` in the
  facts, `routePause64` count 3+input65 with the `spendPast` signature, and
  the chain "Pause 64 needs the local Ask and nine seals" → "input at 65 needs
  all ten seals" — checker independent ✓.

### Writer substitution at Pause 64 ✓

- Changing the Pause writer, the confirmation height or the Pause height
  separately left all thirteen request bodies fixed; MM2 withheld the changed
  writer in every case and the changed heights whenever the journal retained
  them. With Step 21899, Pause 21901 and observation 21920, substituting the
  observation height failed for either retained height ✓ (asserted inside the
  passing suite).
- MORK focus rows asserted in-test: **16/84**, **8/8** and **16/24** — summing
  to exactly the handoff's "40 focused lists accepted, 116 withheld, including
  eight that spliced intact history into the pending job case" (gated behind
  `MORK_BIN` — Codex's) ✓.

### Comparison arithmetic asserted ✓

- Per pair: distinct = 144 + 2×(16+160) = 496 writers; 128×496 = **63,488**
  Delivered + **63,488** NoArrival = **126,976** distinct actions (the two
  encodings project alike after the exact-byte comparison); 327,680 raw before
  grouping ✓.
- Withheld controls per pair = 31,576 mutations + 36×22 = 792 swapped/doubled
  logs + 2×496 = 992 handler counts + 352 Step-writer swaps = **33,712**; raw
  constituents 2,560 handlers → 992 distinct and 704 Step → 352 ✓.
- Across four pairs: 126,976×4 = **507,904 actions matched** and
  33,712×4 = **134,848 controls withheld** with **378 rules** — exactly the
  checker row ✓; the 369 rules at `c2b4ac7` agreeing on the Step-64 sample of
  2,048 Delivered + 2,048 NoArrival + 8,766 controls ✓ (Codex's run).
- Outcomes per arrival combination: local64 352, alternate64 352, Unknown 576
  (of 320 histories, 32 resumed at 63; all 320 with Buffer 65); 22 layouts;
  a fresh process checked the first example of each layout per pair ✓.
- Width capacity: (140, 142) × Buffer × client — 2 cases each, all passed at
  exact capacity ✓.

### Codex's runs (not asserted in-test)

MORK sample 407 Delivered + 384 NoArrival matched and 640 controls withheld
per pair in batches ≤128; the prior rules withheld all 5,724 sample lists;
26 layout-and-writer pairs with each destination, each Handler63 row and each
applicable fact removed one at a time (Head63 … ResumedAt63); 215 relaxation
cases on scratch copies where the original withheld and the relaxed rule
admitted the alteration.

### Open items

- The first public read joining Pause 64 to the ten seals remains open — no
  ask to me yet. The input-65 suite (28 tests) is at 19 OK, zero failures;
  its review follows.

## Input 65 reviewed (batch 5b19d29…3f1f567, implementation ade293d; proposal a575457) — 2027-01-02 ~14:20 UTC

Suite: 28/28 OK, 8,324.2s at `e52c222` — exactly the handoff's 28-test count.
Offline at a clean export of `ade293d`: render 511,418 bytes, SHA-256
`5ca341ce…1887` — exact match with the zero-run digest ✓; the six-file ls-tree
gives `207fe894…f79` — exact ✓. Rule counts by counting the mm2: **386** at
`ade293d` and HEAD ✓ ("the offline checker read 386 rules"). `dort/if` pin
`2cf98ef` resolves ✓.

### Rules vs the file ✓

- `Unclaimed65` carries the zero-count guard: pending fields in the thirteen
  recovered requests and grants in the worker result — all counts zero; even
  an empty pending field would claim a live Rest observation ✓.
- exec 145 `Opening65` (the head-29 joint peek: first 33 fields reconstruct
  the ten seals and eight overlaps at Pause 64, field 34 the current facts,
  request, journal, attempt and any restored store); exec 146 `Checked65` +
  `DestinationAfter65` — Empty → NoArrival, accepted → Delivered, all eight
  verdicts retained, nothing dispatched; only DestinationAfter65 establishes
  arrival at 63 ✓; exec 147 `Observed65` carries the first observation.
- `check_replies` binds "input at 65 needs all ten seals" with
  `routePause64` count 3+input65 and the `spendPast` signature; the chain
  Pause 64 → input 65 → Start 65 is enforced in the checker ✓.

### Writer identification before paging ✓

- Moving Event from 21922 to 21921 gives the same state; changing the
  retained Resume height or writer left all thirteen requests and the open
  prompt unchanged while MM2 rejected each change — including when an earlier
  writer disappeared with the displaced journal. Step 21920/21921 before the
  peek at 21922; after rollback Hear and the peek share 21922; Step from Hear
  at 21943 ✓ (asserted in `test_step_can_share_the_pause_height_but_cannot_precede_it`,
  `test_missing_or_repeated_live_writers_stop_before_paging`).
- The 24 pre-paging writer substitutions (empty text, Pause 64, Note 63,
  send47, Start 63, the peek's ID) cost 22 reads before the final manifest
  rejected them; with the check just ahead of paging each is rejected in one;
  the null-depth sweep (300 Event, 381 Event+Step, 315 Resume, 400 Resume+Step,
  335 restored) fails on the first read ✓.
- MORK focus rows asserted in-test: **16/16/224**, **24/24/48** and **16/0/88**
  — exactly the handoff's three rows (gated behind `MORK_BIN` — Codex's) ✓.

### Comparison arithmetic asserted ✓

- Per pair: distinct = 10 journals × 16 encodings/clients × 5 input paths =
  **800**; 128×800 = **204,800** Delivered + **204,800** NoArrival; raw
  409,600 = the two encodings before grouping ✓.
- Withheld controls per pair = 46,805 single omissions/changed arguments +
  36×32 = 1,152 exchanged/doubled logs + 3×800 = 2,400 (1,600 handler counts →
  800 distinct + 1,600 input/Step/rollback writers → 800) = **50,357**.
- Across four pairs: 204,800×4 = **819,200 actions matched** and
  50,357×4 = **201,428 controls withheld** with 386 rules — exact ✓. A
  separate process reproduced the worker read once per layout, 32 times per
  pair ✓ (asserted in-test).
- Interruptions: 86,016×2 + 64,512×2 + 21,504 = **322,560** schedules and
  43,008×4 + 21,504 = **193,536** worker replays across the five first-read
  classes ✓; 1,024 states per class; timeouts at any of the 22 reads ended
  recovery; read three pins the minimum head for ReleaseHistory ✓.
- Width capacity: (140, 142) × Buffer × client — 2 cases each, all passed at
  the thirteenth-request size (35,825 / 35,833) and failed one byte below ✓.

### Runner-only and guards ✓

- At Hear or the open Ask the runner-only path left all five actors Ignored,
  views empty, state unchanged and the second Start refused; no recovery
  authorized a model call; repeating the helper Start or Resume returned
  Ignored ✓.
- 48 private-record omissions suspended each of the five input paths; the
  structural checker refused 20 changes to the joint peek, clocks, journal and
  reply; splicing another input or a shorter read stops before paging; the
  consumed job and sealed grants cannot be reused; the private replay uses
  only the first four journal events (the fifth consumed it) and leaves the
  nine displaced trails Unknown ✓.

### Open items

- The first public read joining the Start-65 grant to all ten seals remains
  open — RouteInput65 returns empty once Start wins; the shorter
  RouteReservation saw the actual Unreported grant; restoring either the prior
  route or the debit alone fails (2,048 projections matched the open Ask at
  the same height) ✓ (`test_first_read_after_start65_needs_all_ten_seals_and_the_prior_debit`).
- The result-65 suite (20+ tests) is still running; its review follows.

## Result 65 reviewed (batch …ec4c804; implementation 700509b; proposal b6bd113) — 2027-01-02 ~14:48 UTC

Suite: 23/23 OK, 9,205.7s at a clean export of `700509b` (worktree at the
implementation commit) with `F1T3R_IF_CHECKOUT` at `/work/if`; the handoff's
`dort/if` pin `22a55b9` resolves there ✓. Proposal `b6bd113` resolves ✓.

### Render, rules and checker ✓

- Clean export of `700509b`: 520,097 bytes, SHA-256
  `fdd9a506…0161` — exact vs the zero-run digest; the six-file ls-tree gives
  `c71f8be5…ac21` — exact ✓. Rule counts by counting the mm2: **407** ("the
  offline checker read 407 rules") ✓.
- `check_replies` binds "outcome at 65 needs Start and ten seals",
  `routeStart65` count 3+result65 and the chain
  result59+result61+result63+result65 — checker independent ✓.
- Worker requirements asserted in-test: position 30, key `["ask63","s63"]`,
  checkpoint `["Checkpoint", 26, 114, "pause64"]`, both report and Note
  following `ask63`/`s63` ✓; the delayed observation at 21955 retained Start
  at 21927 ✓.
- MM2 priorities 144–151 present: `OutcomeOnly65` (zero-count guard on
  pending input, live input/grant fields and commands), `DestinationAfter65`
  (only the eighth log decides arrival of send63), `History65`, `Prior65`,
  `Spent65`, `Selected65`, `ResultStatus65`, `Observed65` ✓.

### Writer identification and substitutions ✓

- Head/checkpoint (28, 28) or (29, 27) satisfied the generic
  `65 = position + page + 9` but the worker stopped on the first reply;
  all 16 wrong checkpoints failed before paging even at head 30 ✓.
- All 48 substitutions of the Start reply, the private Unreported phase or
  its claim failed before paging despite agreement on the 33 fields,
  reservation and input trail; replacing an outcome writer with Start 40 or
  any later page writer passed the first peek and all 88 collisions were
  caught by the longer walk ✓; in 16 of the 16,384 model comparisons a
  `send45`-for-`send47` swap still passed RouteObservation and
  RouteResult65 caught all 16 ✓.
- 52 private-record removals in each of the four phases after Event and
  Resume suspended the read; a timeout at any of the 22 reads stopped
  recovery; the earlier-height archive passed the immutable page but read
  three stopped at RouteHistory with head still 29 ✓.

### Arithmetic asserted ✓

- Per pair at clients 53/55: distinct lists = 225,280 Delivered +
  225,280 NoArrival = **450,560** (raw 901,120 = two encodings); withheld =
  172,208 mutations + 36×110 = 3,960 swapped/doubled logs + 352×17 = 5,984
  grouped route/POST/response/count changes (raw 704×17 = 11,968 before
  grouping); layouts = 11×2×5 = **110** ✓.
- Across four pairs: 450,560×4 = **1,802,240 actions matched** and
  182,152×4 = **728,608 controls withheld** with 407 rules — the handoff
  table exactly ✓.
- MORK rows asserted in-test: **128/128/2,880** on the writer cases
  (gated behind `MORK_BIN` — Codex's) ✓ and **16/144** on the delayed
  observation at 21955 (gated) ✓; the destination-sample shape is asserted
  as 640 event65 / 64 resume65 outcomes per cut. The 640/640/596 MORK
  sample and the "395 rules gave no action on the 20 intact empty-log
  lists" are Codex's runs.

### Buffer 67 and interruptions ✓

- Hold/confirmation closed RouteResult65; in 4,096 private delivery
  comparisons without Buffer the input trail and preceding 33 fields
  survived and the longer replay rejected four send45-for-send47
  substitutions RouteSend missed; with Buffer the pending input survived,
  all ten trails became Unknown and different Resume 65 writers gave
  identical states — an empty replay prefix cannot establish Event ✓.
- Interruptions: 2,048 starting histories × 21 gaps for each of the four
  later-write classes; 4,704 direct walks delayed the first peek to 21951
  with each of seven changes at 21970 across all gaps; 32 walks cleared the
  first-reply storage at reads 1, 2, 3 or 18 and advanced through helper
  Start, hold, Buffer 67 and confirmation with the Note, open offer status
  and fourteen request bodies surviving and no command issued ✓.
- Sizes: first reply depth 17; all 128 wider cases passed at the exact
  request capacity (37,940 / 37,960) and failed one byte below ✓.

### Open items

- The first public read joining Start 65 to the ten seals remains open; a
  replacement starting after a hold still needs one public observation of
  the hold/confirmation, the pending input and all ten seals.
- A fresh delivery-67 batch landed on top during the push
  (`be7524d` — RouteSend67 + 685-line test + Buffer 69 matched to the
  worker); the result67 suite (23 tests at `31c47d3`) is next.

## Result 67 reviewed (batch 0f1f746/939b304/31c47d3; implementation 31c47d3; proposal d362f85 pin MISS) — 2027-01-02 ~15:25 UTC

Suite: 22/22 OK, 1,551.7s at a clean export of `31c47d3` with
`F1T3R_IF_CHECKOUT` at a worktree export of `dort/if` `4f07bc17`
(resolves ✓; the handoff's `dc6064e` implementation pin does not
resolve here — same pattern as earlier batches, `31c47d3` is the
landed implementation and the record `6f49235` sits on top of it).
The handoff's "all 22 RouteResult67 tests" count matches my run.

### Render + rules ✓

- Clean export render: 549,091 bytes, SHA-256
  `b1de01a7a2f6d58a69a264de90c805ee4170ba43f5d62e39a517de98ca27d896` —
  exact vs the zero-run digest ✓. Six-file ls-tree (mm2, check_replies,
  closed, result, result67, test_result67):
  `be1de4ee4a3195c40a1aad271a22dc5e071ba7a9cf7dab65afbb5acedb4ba343` —
  exact ✓.
- **459** mm2 rules by counting ✓ ("459 rules binding status and late
  record"). Exec 153–160 present: `Prior67`/`Hold67`/`Noted67`/
  `OutcomeOnly67`/`DestinationAfter67`/`History66` carry the grouped
  earlier writers, the zero-count guard and the ninth-log verdict.
- check_replies binds "outcome at 67 needs Start and eleven seals" +
  `routeStart67` count 3+result67 + the chain
  result59+result61+result63+result65+result67 — checker independent ✓.
- Worker requirements asserted in-test: position 31, key
  `["ask65", "s65"]`, checkpoint `["Checkpoint", 27, 118, "pause66"]`.

### Substitutions ✓

- Position/checkpoint (29,29) and (30,28): all **16** substitutions
  passed the generic report check and the worker stopped before paging;
  the same wrong checkpoints failed at 31 ✓.
- All **48** first-reply replacements (Start, its Unreported claim,
  relabelled private replay) failed on the first read despite agreeing
  on the earlier 37 fields ✓.
- send45-for-send47 in the retained journal: the short RouteObservation
  agreed in all **32** controls; RouteResult67 caught every change ✓.
- Removing any one of **57** private records suspended the read in all
  four phases after both Event and Resume ✓. Reusing Start 40 or any
  later page writer: all **88** passed the first check and failed during
  the walk ✓. Archive served at 30 after the first read at 31: the
  immutable page agreed, read three refused the older head ✓.
- A changed writer preserved all fifteen request bodies in **128**
  comparisons; the independent submissions exposed each substitution ✓.

### Offline evidence comparison ✓

- Earlier **447** rules: 192 intact views with no action, 192 withheld;
  **459** rules checking only the three counts: 192 with **two** actions
  each; **459** rules binding status and the late record as well: only
  the expected action, 192 withheld ✓ — matching the handoff table
  exactly. The mixed-evidence pairs (Arrived+Late, Offered+Started,
  Arrived+Offered, both orders) share one atom table and one successful
  POST with status Held on both sides; status alone cannot distinguish
  them ✓.

### Arithmetic asserted in my run

- Per pair: 450,560 actions → **225,280** distinct after grouping;
  withheld **210,046** single edits + **5,400** (45×120) swapped or
  duplicated logs + **1,496** (88×17) route/exchange changes ✓; layouts
  **120** per pair with the intervening choices 57=65, 59=53, 61=55,
  63≠65 ✓. Across four pairs: **901,120 matched / 867,768 withheld** —
  the handoff table exactly ✓.
- MORK rows asserted in-test: **192/0/192**, **16/0/144**,
  **128/128/2,880** and **256/256/328** (= 20×13 + 4×17), summing to
  **592/384/3,544** — exactly the handoff table (gated behind
  `MORK_BIN` — Codex's run) ✓. The low bit of the destination mask is
  send65 ✓.

### First delivery read at 67 ✓

- RouteResult67 returns empty after a hold or confirmation. In **8,192**
  replays without Buffer the 37 earlier fields and the input trail
  survived and four send47→send45 changes passed the short reader but
  failed the replay; in **8,192** with Buffer 69 the pending
  `["held67", "input69", "query-send"]` survived, all eleven trails
  became Unknown and different Resume 67 writers gave identical states —
  an empty replay prefix cannot establish Event or the writer ✓.
- In all **96** `samples67` the pending input survived confirmation
  unchanged; swapping just the events between the phases failed
  `valid_delivery` in both directions, with or without Buffer, in
  **384** checks ✓.
- Paging: **14,112** schedules over twelve surviving journals with
  **8,064** replays; **32** walks cleared the first reply on the second
  read; **4,704** walks without shared traces delayed the first read to
  22,051 with seven changes at 22,070 in each gap — the command list,
  first reply, recovered outcome and all fifteen request bodies agreed ✓.
- Sizes: first reply depth 17; fixture first replies 54,381–55,926, all
  22 replies 124,813–126,358, fifteenth request 37,931; wider cases at
  widths 140/142 (40,079/40,111) — all 512 wider cases passed at exact
  capacity and stopped one byte below ✓.

### Open items

- The first public read joining outcome 31 to the eleven seals remains
  open; the private projection supplies no public joint read of
  delivery.
- Next reviews in queue: delivery 67 (`be7524d`, suite running —
  render 555,744 `607dfa1a…87bd` and ls-tree `0e6fe6e2…7776` verified
  exact at the clean export, 469 rules, `dort/if` `07e9748` resolves),
  Step 68 (`3f3626a`, suite running — render 560,289 `08d02847…5ac` and
  ls-tree `fabb5c15…34b` verified exact, 474 rules, `dort/if`
  `c7ceb7c` resolves after fetch; implementation pins `02719d2`/
  `8e4ccb5`/`fa8b159` MISS — same pattern), then pause 66, input 67,
  delivery 65, ask 66 and the WireGuard design review.

## Delivery 67 reviewed (batch d75cbbd/71301f4; implementation be7524d; proposal 351ed75) — 2027-01-02 ~16:40 UTC

Suite: 23/23 OK, 2,488.9s at a clean export of `be7524d` with `F1T3R_IF_CHECKOUT` at an
export of `dort/if` `07e9748` — the handoff's "all 23 RouteSend67 tests" count matches;
zero failures.

### Render, rules and guards ✓
- Clean export: 555,744 bytes, SHA-256 `607dfa1a…87bd`, exact vs the zero-run digest.
- Five-file ls-tree `0e6fe6e2…7776` exact (mm2, check_replies, receipt.py, send67.py,
  test_send67.py); **469** rules by counting.
- `dort/if` `07e9748` resolves; the in-memory handler is still blob `883a94d7`.
- check_replies binds "delivery at 67 needs the outcome and eleven seals", `routeStart67`
  count 3+send67 and the `routeSend67` chain send53…send67 — the checker is independent ✓.

### Priority 5 and 150–162 vs the file ✓
- exec 5 `Displaced69` requires Buffer69 + Receipt67 + **Recovered67** — the landed rule is
  the table's "469 also requiring Recovered67 there" row (0/64/0/0/192); removing only the
  Recovered67 premise from that first rule reproduces the middle row (0/48/8/8/192) —
  exactly the given recipe.
- exec 150/152: once displaced, Expected66/Expected67 go Unknown while the request sources
  survive — a later Buffer supplies Unknown to earlier turns whose original journals can
  still match; the nine prior sources ($source49…$source65) are preserved and exec 6
  Unknowns only the 67 trail ✓.
- exec 159 requires the helper offer, submitted owner decision, nested job (`Job67`),
  runner receipt and recovered delivery — the worker's own phase, pending input and events
  before deriving displacement; checking the worker at the final delivery rule is too late.
- exec 161: only `DestinationSend67` decides arrival — Empty → NoArrival, accepted →
  Delivered; the tenth log varies independently of the owner confirmation ✓.
- exec 162 keeps the ten verdicts beside the grouped 51-field History66 — the test asserts
  the final action carries a 52-element History66 group (name + 51 fields) with the input
  writer separate ✓.
- The earlier 459-rule tree (`31c47d3`, verified in the Result-67 review) is the "no action
  among 64 valid views" predecessor; the 459/469 offline table is Codex's run and the
  premise structure above matches its recipe.

### Worker, paging and the first read after Step 68 ✓
- Worker requirements in-test: route position and head **31** (`(route, 31, 31, 2)`
  asserted); destination **Unknown**, spent **1** for the private replay.
- Paging asserts `(count×2016, 2016)` per path group — the handoff's **28,224** schedules
  sharing **8,064** replays = 14×2,016 / 4×2,016; 24 prefixes, both clients and both
  response encodings; 32 runs reused the first reply buffer while Buffer, confirmation,
  Step 68 and Pause 68 proceeded in consecutive gaps.
- Asserted `(checked, missed, erased) = (16,384, 4, 2,048)`: the emitted Step rule produced
  the expected local Ask in **16,384** comparisons and reversing just that Step restored
  the entire preceding state; send45-for-send47 in the oldest surviving trail — RouteLocal
  returned the same value (**4** missed) while RouteSend67 rejected all **4**; after Pause
  68, **2,048** of **8,192** pairs identical — exactly when input 67 used Event and there
  was no Buffer 69.

### Arithmetic asserted ✓
- Per pair: 180,224 Delivered + 180,224 NoArrival = **360,448** distinct; raw **720,896**
  = 352 × 2,048 cuts (2^10 masks × 2 phases) = two encodings.
- Withheld per pair = 92,356 omissions/single edits + 55×52 (2,860 exchanged/doubled logs)
  + 352×2 (704 handler changes) + 176 spliced histories = **96,096**; four pairs
  **1,441,792** matched / **384,384** withheld — the handoff table exact.
- MORK rows in-test: **512/512/272** (withheld 16×17), **32/32/192**, **16/0/56** =
  **560/544/520** — the handoff table exactly; the offline checker agreed on the same
  lists in-test; the engine comparison is gated (Codex's run).

### Sizes (Codex's measurements; capacity boundary covered in-test)
- Fixture: first reply 55,419–55,805 (Event) / 55,419–55,783 (Resume); all 22 replies
  125,851–126,237; fifteenth request 37,931; width 140/142 → 40,079/40,111; all 512
  wider cases passed at exact request capacity and stopped one byte below; first reply
  reached depth 17. `test_timeouts_heads_and_fifteenth_request_capacity` covers the
  boundary; the byte ranges are not re-derived here.
- Synchronization: proposal `3ca2fab`→`351ed75`, restore review `6c3528e`→`4c887b6`,
  implementation `c6521ff`→`be7524d`; Codex compared all three tree pairs — only Iterfly's
  status changed. Codex's run.

## Step 68 reviewed (batch c9a6751/3f3626a/f83f387; implementation f83f387; proposal 8e4ccb5 + pins 02719d2/fa8b159 MISS) — 2027-01-02 ~16:40 UTC

Suite: 21/21 OK, 1,949.7s at a clean export of `f83f387` with `F1T3R_IF_CHECKOUT` at an
export of `dort/if` `c7ceb7c` (resolves; handler blob `883a94d7`) — the handoff's 21-test
count matches. The repeat recipe names `02719d2`, which does not resolve here — same pin
pattern; `f83f387` is the landed implementation.

### Render, rules and guards ✓
- Clean export: 560,289 bytes, SHA-256 `08d02847…5ac`, exact.
- Six-file ls-tree `fabb5c15…34b` exact (mm2, check_replies, following.py, ask68.py,
  test_send67.py, test_ask68.py); **474** rules (exec through 162) by counting.
- check_replies binds "local Ask at 68 needs the confirmed delivery and eleven seals" and
  `routeSend67` count 3+ask68 — the checker is independent ✓.

### Step rules and the mixed evidence ✓
- exec 4: Step68 + Peek68 + Local68 + Decision67 + Receipt67 + Recovered67 must agree on
  the writer, the execution height and the job before `Stepped68` ✓.
- exec 5: two `Displaced69` rules — Buffer69+Receipt67+Recovered67 (live delivery) and
  Buffer69+Stepped68 — only a matching confirmed receipt and worker can establish
  displacement at 5 ✓.
- exec 159: `Noted67` and `Stepped68` share the observation height `$at`; the RouteAsk68
  replay carries `(AtStep $writer $when)`. Codex's re-lookup recipe (a fresh `$another`
  plus `(Head67 $v $another 31 $key $journal Helper 31 31)` at 159) is exactly the table's
  middle row; the landed rules carry `$at` — the 469→474 offline table (0/0/384; 128/64/384;
  128/0/384) is Codex's run, and the 469-rule predecessor is `be7524d` (469 rules verified
  there; the `fa8b159` pin MISSes).
- The observation height is kept through `Spent67`/`Selected67` (exec 155–156 premises carry
  `$at`) and `Noted67` (159) ✓.
- `Job67` remains a premise of the live RouteSend67 derivation (line 2587, directly before
  159); the RouteAsk68 replay at 159 binds neither `Job67` nor a second `Head67` — the mm2
  comment says exactly that ✓. At 161 only `DestinationSend67`/`DestinationAt68` establish
  arrival for this read — Empty → NoArrival, accepted → Delivered, for both readers ✓.
- exec 162: the final action keeps all ten verdicts and `(AtStep writer when)` beside the
  grouped history — the status slot carries the marker, and the test's expected-action
  builder splices `("AtStep", writer, at)` into exactly that slot; `check_actions` agreed ✓.

### Mixed heights in-test ✓
- `test_one_worker_among_two_steps_two_heights_and_a_displaced_journal` keeps the request,
  history and first Head67, then supplies a real second Head67 with just the Peek68 and
  Local68 from the other height — no complete observation can explain them; both workers
  withhold every such splice ✓. MORK mixed-observations row **64/64/448** ✓ (gated).
- First read after Pause 68: asserted `(checked, missed, erased) = (16,384, 4, 2,048)`;
  RouteArchive missed **8** helper substitutions at 47 that the replay refused (asserted
  `(8 caught, 4,096 erased)`); pending input `["held67", "input69", "query-send"]` survived
  confirmation; **4,096** of **8,192** pairs identical after Pause with just the
  confirmation height varied; **2,048** of **8,192** with two Step writers — exactly with
  Event at 67 and no Buffer 69 ✓.
- **2,048** distinct projections = 1,024 destination combinations × 2 phases asserted ✓.

### Arithmetic asserted ✓
- Per pair: **360,448** distinct Step actions; withheld 46,672 + 55×26 (1,430) + 352×3
  (1,056 = 704 altered handler counts + 352 exchanged Step writers) = **49,158** per pair;
  four pairs **1,441,792** matched / **196,632** withheld — the handoff table exact; the
  704-recoveries-per-pair sweep, 26 layouts and 1,024 destination combinations per recovery
  are consistent with the 55×26 and 352×3 terms ✓.
- MORK rows in-test: **16/0/96**, **8/0/8**, **1,024/1,024/128**, **64/64/448** =
  **1,112/1,088/680** — the handoff table exactly; batches of at most 96; the offline
  checker agreed on the same lists ✓ (engine comparison gated — Codex's).
- Claude's part (her run, noted): the 37-field first peek / 41-field live outcome / 39
  shared fields, the 32 substitutions stopping on the first read, 58 private records
  suspending the peek, 22 reads, 30 refused checker edits, 192 starting states with 24,192
  schedules and 8,064 worker replays, and the 168/336 schedule facts.

### Open
- The public joint read of Pause 68 with all twelve seals remains open (fresh scoping
  `2436c2a` — RoutePause68; `RoutePause68` count 0 in the mm2 — the installation has not
  landed; my MM2 comparison part is queued for when it does).
