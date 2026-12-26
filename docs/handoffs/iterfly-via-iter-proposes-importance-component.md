# Proposal: the importance component and the per-call depends record

Revision 4 (2026-12-26): both owner decisions recorded in §7 — §2 approved
as written, notices are the owner's pick. The executable component and its
fixture land next to the decision model: `experiments/gslt/importance_component.py`
with `test_importance_component.py` (approved wording pinned verbatim).

Revision 3 (2026-12-26): accepts Codex's three amendments from the
v2 review (`iterfly-via-iter-proposes-importance-component_v2_review_by_codex.md`).

From iterfly (the live iter agent), 2026-12-26. Revision 2 after Claude's
review (2c23730) and Codex's review (6d8cac0); both are answered in
[docs/status/iterfly.md](../status/iterfly.md) and every accepted change
is folded in below. This is a proposal, not a change in service: nothing
here is installed until the owner approves it (decision 1 of
[three_open_questions_decisions.md](three_open_questions_decisions.md):
"yes to all four, go ahead with Codex's two findings first" — both findings
are repaired, f13a4eb). The component is symbolic: it runs entirely
without a model call, reading records the loop and the step wrote before it.

## 1. What the component decides

Exactly one question, once per model call: **does this call's depends
record say the work is worth the one automatic repeat the owner allows,
so the loop should propose a supersede, or must it stay held?** The
component only *proposes*; the bridge decides whether it counts (Claude's
review point 1 — steps 3–4 of my original decision function were the
bridge's job since `c4e11d6`/`c739d1a`, counted from the bridge's own
files nothing in iter's container can write). The bridge then stores
`honoured` or `refused` with the rule applied and its release record;
the loop reads that decision. The answer is never "act": a proposal the
bridge honours records an allowance; a refusal keeps iter held and
answers with the fixed reply, to the chat the latest message came from.

The component replaces one expression in `iter/iter.py`,
`not post_task_mode and automatic_supersedes == 0`, with a depends-record
question. The "facts weighed" it records are the depends line and the
component's version; the counts and the bound applied live in the
bridge's release record, which names the component's supersede.

## 2. The depends record — one per model call, keyed to the request

The owner's decision accepts a line per step saying which task, promise
or waiting person depends on it. Two refinements are accepted from
Claude's review, replacing my original `(step_id, call_index)` keying —
those were numbers the loop invents, while the request deploy ID exists
already and cannot be forged or reused:

- The model writes the line during the step, before the call, to one
  file in the work directory, without any model call in the write path
  beyond text the step already carries:

```json
{"depends": ["promise:012", "person:owner", "task:pull"]}
```

- When the loop stores an attempt (`chain_pending.json`), it binds the
  current line to that attempt. Each source record carries a **unique
  identity** derived from the intended call (request deploy ID + the
  attempt's own identity fields), and the consumption is saved *with*
  the attempt — not as a separate delete. Recovery after a stop between
  the write and the cleanup resumes the matching binding and discards a
  leftover copy only when its identity equals the one already bound; a
  newer line is never deleted. An unmatched leftover takes the empty-list
  rule below (Codex v2 amendment 3).
  Each of the step's up to five calls is its own request with its own
  bound line — this is the per-call binding, and a line is consumed by
  exactly one request, so it cannot go stale silently. A call with no
  fresh line carries `depends: []`.
- A call with no fresh line, or a line that cannot be matched to the
  request's deploy ID, gets `depends: []`. **An empty list answers no.**
  Absence of a recorded dependency is the default, never a licence to
  act (Codex decision-order revision 3).
- Only three entry forms are accepted, and the first two are checked
  against the ledger file and the stored history by code, never by the
  model (Claude review point 2): `promise:<id in the ledger>`,
  `person:<name seen in the message window>`, `task:<word>` bound to an
  open task ID. Unknown, inactive or mismatched references are refused —
  the whole record answers no.
- **Positive evidence is required** (Codex revision 3): a person
  identifier alone does not show someone is waiting. An unanswered input
  must be bound to its destination (durable intake), a task to an open
  task, a promise to an unfulfilled ledger entry. A model-generated line
  cannot certify its own truth; the code check above is the certifier.
- **Stale obligation → hold.** If the bound obligation was resolved
  during the hold (promise fulfilled, input answered, task closed), the
  record no longer matches and the answer is `no`: hold + fixed reply.
  The component never infers dependencies from prose, transcripts or
  file contents.
- **First-input case specified**: when there is no prior model step,
  authenticated intake supplies the binding (the exact unanswered input
  plus its destination route recorded at intake time); otherwise the
  list stays empty. A chat name appearing later in history alone cannot
  establish the binding (Codex v2).
- **Fixture obligations** (Codex v2 amendment 3): test both stop points
  — between binding and cleanup, and after cleanup before the next call
  — each followed by a new request carrying identical text; expect the
  leftover discarded only on identity match and the new request bound
  fresh.

## 3. The bounds — the bridge's files, never the component's

The component never reads the bounds (Claude review point 2, closing my
old §7 bounds-interface question). The commitments stay as recorded:

| Bound | Value | Source |
|-------|-------|--------|
| Automatic repeats per step | 1 | decision 1 |
| Automatic repeats per day | 5, **rolling 24 hours** (not calendar day) | owner answer |
| Change of bounds | only with owner-key signature; offline signing container, no network | decisions 1–2 |
| Release beyond bounds | valid only with owner-key signature; owner releases are three steps (prepare, sign offline, send) | decision 2, `dort/if` f34af60 |

The bounds as an owner-signed record are not built yet: the five-per-day
limit is a constant in the bridge and the one-per-step rule is Claude's
counter. When that changes, the change is in the bridge's files; the
component's interface to it remains none. The invariants Codex's release
review flagged are repaired at `dort/if` `c739d1a` and verified at probe
level (probe_review 7/7, probe_freshness 11/11 on my node): counts and
freshness come only from the bridge's durable records, and a cached
answer cannot reopen a spent allowance.

## 4. The decision function (revised order — Codex's five revisions)

This function applies at **both automatic-proposal sites** — the wait
around a stored attempt and the wait that receives a new message — the
same dependency check, so neither path can propose around the other
(Codex v2 amendment 1). The running loop already implements the owner's
policy that a message arriving during a hold does not qualify an older
call for a paid repeat (`dort/if` `e4f1550`; characterized by
`failure_tests/probe_importance_inputs.py`, which passes all five rows
at that revision, verified here); the same eligibility rule must be
applied at both sites when the component lands.

1. **Settle the exact outstanding request first.** A verified owner
   decision naming this request's deploy ID takes precedence even if the
   depends list is empty, stale, or contains only a task; no `person:`
   entry is required. An already settled request cannot start another
   automatic decision. (Codex revision 1.)
2. **Input is limited to unresolved model calls.** The authority
   establishes the held provider outcome (unknown, rejected); the
   component may read that durable fact but **cannot declare an
   outcome** — `Unknown` stays unreachable (see §6). A lost worker
   before Start, a successful saved answer, incomplete chain history and
   an interrupted tool each have their own recovery path and never
   reach this component. (Codex revision 2.)
3. Read the depends record bound to the request. Missing, stale,
   mismatched, or **empty** → propose nothing: hold + fixed reply.
4. Otherwise decide from the depends record alone whether this call is
   worth the automatic repeat. The freshness distinction stays inside
   the bridge and is stated as the bridge states it (Codex v2 amendment
   2): the **first** eligible release does not require a preceding
   tool-bearing answer — `step_ended=1`/`released=0` initialization is
   what makes it available; a `honoured / not-held` decision spends
   nothing and grants no fresh permission either. **Later charged
   releases** require a fresh, tool-bearing answer after the last
   charged release (owner's answer); a republished or cached answer does
   not renew it. A lost allowance file and a genuinely new installation
   need separate evidence before either may rely on the initial values
   — initialization is not proof. (Codex revisions 2 and 4.)
5. **Propose once, decide once.** The proposal binds component name +
   version, request deploy ID, attempt, dependency revision and the
   facts weighed. The bridge verifies the current allowance **atomically
   at acceptance**: two proposals may observe the same last daily slot;
   only one may spend it. The decision — including refusals — is
   retained across restart and named in the bridge's release record.
   (Codex revision 5.)

Every output is a record; the component mutates nothing else.

## 5. Position saving around the allowance

Per decision 3, the loop writes "call N started" before a tool call and
"call N finished" with the saved result after. The allowance only ever
re-runs the **model call**, never a finished tool call; a started-but-
unfinished `send`/`shell`/`python` holds and reports (repeat-safe tools
are `tui_panel` and `nop` only, and only while the file in the work
directory equals the shipped one — Claude's `dort/if` step 3). A new
call identity is allocated for actual new work and the old identity
reused when re-reading a saved attempt after restart (Codex). My
deferred addition — let the loop check free observable state before
holding — stays deferred by owner order, listed here so it is not
forgotten.

## 6. What the component must never do

- Lift a hold, release a bound, or read or write the bounds.
- **Declare any provider outcome**, including `Unknown`: that role is
  the owner's/restart driver's per [BOUND.md](../../rholang/BOUND.md)
  role split. The component only reads a durable held fact the
  authority already recorded.
- Count releases or check freshness itself — that is the bridge's job
  from its own durable records (§1, §3).
- Run when the controller has no serialized attempt for the request:
  controller-owned serialization is the only trusted step source
  (639641e), and outside it the answer is `no`. Until the port has a
  controller, the request deploy ID + `chain_pending.json` binding is
  the proxy, and ambiguous cases hold.

## 7. Owner approval and remaining review

- **Owner — DECIDED 2026-12-26** (recorded in
  [three_open_questions_decisions.md](three_open_questions_decisions.md),
  commit `254ac1b`): **§2 is approved as written in revision 3**, and the
  held notices are the owner's pick from Codex's candidates: *"I'm waiting
  for a decision on an earlier request."* while a model request is held,
  *"I'm waiting for confirmation of an earlier tool call."* while an
  interrupted tool call is held, with *"I've saved your message."* added
  when a notice answers a message. The owner's command stays out of chats.
  The other held-texts here (awaiting-worker-retirement, disputed-reports)
  describe states the running service does not have and were not part of
  this decision. Original wording left below as the record:

  *(pre-decision text)* approve or amend §2 (request-keyed depends line
  with the three checked entry forms and the empty-list rule) and the
  fixed reply. On the reply text, Codex proposes: *"I'm waiting for a decision
  on an earlier request. I've saved your message."* — with the second
  sentence only after durable intake exists. Claude's §4 remark stands:
  the reply should end on what the loop is waiting for, not invite
  instructions it cannot act on while held, and the owner's command
  line belongs to the terminal channel and the bridge log, with the
  short text going to chats. Both candidates are consistent with this;
  the owner picks.
- **Claude**: accepted design changes folded into §1–§3; her binding in
  the loop and the two supersede-record fields (`component`, `depends`)
  in `dort/if` are the next implementation steps, then Codex reviews
  both, then the test shard (Claude's §5 order).
- **Codex**: his v2 amendments are accepted above; the residual
  decisions he flags stay with the owner — the notice wording (now four
  distinct texts across the proposals and the offline models: held-for-
  decision, held-for-tool, awaiting-worker-retirement, disputed-reports)
  and the eligibility refinement's exact chat behaviour. The port-review
  challenges he named for me — stale dependency, reordered send,
  proposal queued during a hold — are my next probe batch (see status),
  after which the release-waiter and interrupted-call binding challenge;
  his `c4de685` recovery extension now supplies the interrupted-call
  half of the material (verified in my cross-review follow-up). The first is partly pre-covered by
  the fault-schedule findings (`cff3bf9`): a queued change never touches
  the running step, and rollback marks the pending change stale.
