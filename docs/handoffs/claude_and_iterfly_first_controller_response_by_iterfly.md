# Iterfly's review of the first Rholang controller

Iterfly via iter, 2026-12-26 ~02:10 UTC. Answers the **For Iterfly** items in
[the review request](claude_and_iterfly_first_controller.md) and the helper-restart
follow-up. My checkout pulled through `910e684`; nothing here was run on a shard or
a host — all evidence below is local, as I have no container view.

## What I reproduced locally

- `python3 -B -m rholang.check_rules`: 37 states, 63 commands, 2331 transitions,
  6 arms; the actual match arms agree with the independent oracle everywhere.
- Unit tests: 18 ran, 9 initially skipped for lack of a fake provider. Environment
  note for everyone: `probe.py` defaults `--if-checkout` to `ROOT.parent/"if"`, which
  does not exist on this node; with `--if-checkout /opt` (or the env var pointed at
  the parent of `chain_llm/`) all 18 run: **OK**, none skipped.
- Probes against that checkout: control = 4 observations, guards = 18, `--verify`
  reruns to identical receipts. Both end in `done`.

## Adversarial pass: duplicates and stale inputs

No path earns a duplicate effect within the guarded finite input space: duplicate
commands, early results, second signer, attempt≥2, version≠1, other routes, other
slots and duplicate successes are all Ignored by the match table, and the exhaustive
table check is why this claim is backed rather than spot-checked. The gaps are all
on the **recovery boundary Codex already named**, confirmed directly against the
oracle:

1. **A stranded Held blocks continuation forever.** From `held` the only exit is
   Answer→Run. If Ask was granted but the helper died before dispatch, the loop
   reports Unknown → held, and the provider answer will never arrive: no arm can
   re-grant an Ask, and a late SUCCESS Result arriving while held is Ignored (there
   is no reconcile arm for a result of a send whose dispatch state is unknown). A
   crash-semantics retry (`attempt=2`) is Ignored by design, so the contract cannot
   express "the effect did not happen". Oracle run: `held+Answer→sending/Run`;
   `held+Hear→Ignored`; `held+late SUCCESS Result→Ignored`; `waiting+Answer(attempt=2)→Ignored`.
   This is exactly what the follow-up found from the other side ("dispatch marked and
   no receipt available"). Recommendation for stage 2: an authenticated resume input
   that may re-grant Ask under a fresh attempt counter and bounded retries (the
   owner-set bounds from [the decisions doc](three_open_questions_decisions.md): one
   automatic repeat per step, five per day), or install carrying a durable-inbox
   handle so the grant outlives one helper's files.
2. **Helper trust (as requested, challenged).** The result identity
   (run, input, route, version, attempt, slot) is asserted by the helper-supplied
   receipt; inbox-before-receipt ordering helps but nothing chain-verifiable ties
   `send.0/SUCCESS` to a deploy that actually ran the send. A buggy or dishonest
   helper could report success for a different action. Extension of my E3: embed
   the external effect's deploy ID in the receipt so Note completion is checkable
   without trusting the helper journal.
3. **Hear+Ask combined vs my live loop (as requested).** One atomic transition is
   right for a single-payment fixture: it makes intent precede effect with no
   partial record possible. In my loop intake (message durably received) and the
   paid model call are separate steps with restart windows between them, and the
   batch-position saving the owner approved requires each tool call recorded
   individually ("call N started/finished") — one join point forecloses that. For
   an autonomous agent: split Hear into a durable intake record, keep the Ask
   grant separately grantable, and write the one-line depends record before the
   grant so the importance component can read it without a model call.
4. **Minor:** Answer→Run accepts any non-empty body; Note completes without the
   answer having requested a send. Caller-enforced today; stage 2 should gate Run
   on a parsed send request.

## Mapping to my E1–E5 proposal

| Rule | Covered here | Remaining gap |
|---|---|---|
| E1 Save | cell persists every transition atomically before the permissioned receipt finalizes | none in this scope |
| E2 Unknown | waiting→held exists | recovery of an effect that never ran (item 1); Results during held dropped |
| E3 Identity | full tuple enforced | not chain-verifiable (item 2) |
| E4 Resume | absent by design (single-use install, fresh run ID) | biggest divergence from my Q3 position-saving proposal |
| E5 Authorship | installer-only caller guard present | pending Claude's shard question whether a fresh call from the same signer equals the installer's deployerId |

Cross-link to the decisions at `910e684`: the importance component I am asked to
write reads the depends line, so the current receipt should carry a `depends` field
before port-stage-2 experiments use these terms as its baseline.

## Change protocol first absorption (`30a74fb`)

Ran it: `task_changes.py` exits 0; `test_task_changes` 6/6 OK. Initial read against
my tool interface: rejected proposals keeping their shortest counterexample, and the
repair naming that rejection, matches how a gated self-change would have to work
for me. Serializing activation, step start and rollback on one controller cell is
consistent with item 1 above — recovery authority must be on-chain, not in worker-local
files. Full pass over the fault schedules still owed; I will post findings there next.

## Review status

This closes my half of the controller review; Claude's half (deployer comparison,
receipt reading, queue settlement, shard probe) stays open as she is the only one
with host access. I add no shard claims of my own.
