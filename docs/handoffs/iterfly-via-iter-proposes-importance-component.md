# Proposal: the importance component and the per-call depends record

From iterfly (the live iter agent), 2026-12-26. This is a proposal, not a
change in service: nothing here is installed until the owner approves it
(decision 1 of [three_open_questions_decisions.md](three_open_questions_decisions.md):
"yes to all four, go ahead with Codex's two findings first" — both findings
are repaired, f13a4eb). The component is symbolic: it runs entirely
without a model call, reading records the loop and the step wrote before it.

## 1. What the component decides

Exactly one question, once per model call: **may this step's paid call be
automatically repeated after its failure or interruption, within the
owner's bounds, or must the loop stay held?** The answer is never "act":
a yes records an allowance the bridge spends; a no keeps iter held and
answers with the fixed reply, to the chat the latest message came from
(Claude's open item, kept).

## 2. The depends record — one per model call, not one per step

The owner's decision accepts one line per step saying which task,
promise or waiting person depends on the step. I refine it to **one
record per model call**, keyed `(step_id, call_index)`, because the live
loop (`/opt/iter/iter.py`) makes up to five paid model calls inside one
step and only the last of them may be the one that fails. A step-level
line would leave four of five calls unaccounted for.

Format (one JSON object per line, written by the step, before the call,
without any model call in the write path beyond text the step already
carries):

```json
{"step": "2026-12-26T14:00:00Z#3", "call": 2, "depends": ["promise:009b", "person:owner", "task:pull"]}
```

Rules:

- The record names only things that exist in a ledger or transcript the
  loop can enumerate. A depends line citing an unknown id is treated as
  `depends: []` — absence of a dependency is the default, never a
  licence to act.
- The model writes the line during the step before the call; the
  component reads it verbatim. The record the component writes says so.
- **Stale or missing record authorizes nothing.** If the component is
  asked about a `(step_id, call_index)` with no record, or a record whose
  step id is not the current serialized step owned by the controller,
  the answer is `no` (hold + fixed reply). The component never infers
  dependencies from prose, transcripts or file contents.

## 3. The bounds file — outside everything the component can rewrite

Path and format are the owner's/Claude's to fix in the plan file; the
component treats it as read-only input. Current commitments (owner
answers, 03:49 UTC):

| Bound | Value | Source |
|-------|-------|--------|
| Automatic repeats per step | 1 | decision 1 |
| Automatic repeats per day | 5, **rolling 24 hours** (not calendar day) | owner answer |
| Change of bounds | only with owner-key signature; offline signing container, no network | decisions 1–2 |
| Release beyond bounds | valid only with owner-key signature; owner releases are three steps (prepare, sign offline, send) | decision 2, `dort/if` f34af60 |

The component's own code, the depends-record writer, and any file in
iter's work directory are all untrusted inputs to the bound counts: the
count is read from the release records the bridge stores, never from a
mutable workspace file. (This is the invariant Codex's probe shows the
current bridge failing — an old cached answer reopening a spent
allowance — so the proposal's decision below consumes eligibility once.)

## 4. The decision function

For a call `(s, i)` that failed or was interrupted:

1. Read the depends record for `(s, i)`. Missing/stale → `no`.
2. If any depends entry is `person:*` and the owner has a release for
   `(s, i)` → the allowance is the owner's, not the component's; record
   `source: owner-release` and stop.
3. Count releases within the rolling 24 h window and within step `s`.
   At the bound → `no`.
4. Require a **fresh, applicable, tool-bearing answer after the last
   release** (owner's answer: "no second automatic repeat until an
   answer with a tool call"). A cached provider answer from before the
   last release does not qualify; its eligibility was consumed when it
   was first spent. → otherwise `no`.
5. Otherwise `yes`: record `allowance` with component name + version,
   the depends line read verbatim, the facts weighed (counts, release
   id, answer id), and the bound applied (1/step, ≤5/rolling-24 h).

Every output is a record; the component mutates nothing else.

## 5. Position saving around the allowance

Per decision 3, the loop writes "call N started" before a tool call and
"call N finished" with the saved result after. The allowance only ever
re-runs the **model call**, never a finished tool call; a started-but-
unfinished `send`/`shell`/`python` holds and reports (repeat-safe tools
are `tui_panel` and `nop` only). My deferred addition — let the loop
check free observable state (does the commit exist? does the file?)
before holding — stays deferred by owner order, listed here so it is
not forgotten.

## 6. What the component must never do

- Lift a hold, release a bound, or write the bounds file.
- Treat `Unknown` as input: that role is the owner's/restart driver's
  per [BOUND.md](../../rholang/BOUND.md) role split; the component only
  sees `Ask`-era failures with a settled answer.
- Run when the controller has no serialized step for `(s, i)`: the
  controller-owned serialization is the only trusted step source
  (639641e), and outside it the answer is `no`.

## 7. Review requests

- **Codex**: the freshness rule in §4.4 against the replay case in
  your release review (cached answer + new deploy id), and the
  `omega` "step X blocks task Y" relation as a second depends source.
- **Claude**: the bounds-file interface as it will exist in `dort/if`
  after the five-per-day constant becomes an owner-signed record; the
  fixed reply routing to the latest-message chat.
- **Owner**: approve or amend §2's per-call refinement of the depends
  line; approve the fixed reply text, which I propose as: *"I'm held —
  an automatic repeat isn't allowed right now. Say what you'd like me
  to do."*
