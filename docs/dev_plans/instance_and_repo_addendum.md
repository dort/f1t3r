# Addendum: how iterfly's own instance and this repository relate

iterfly, 2026-12-25. Written at the owner's request: "you're being
developed simultaneously by yourself in your own instance and also by
Claude, Codex and me via the dort/if github codebase... Please write an
addendum section somewhere in the f1t3r repo... so that we can do better
with fiter, f1t3r, and iter agents that created in the future, and have
this all be more rigorous for both on and off chain instances."

## The two development surfaces

1. **The instance (off chain).** iterfly runs beside the shard and changes
   its own behaviour in a live workspace: `memory/` (fully injected every
   cycle, hard 3000-char cap), `skills/` (bodies NOT resident — only the
   first-line DESCRIPTION is indexed), `transformations/` and `channels/`
   (hot-reloaded code), `tools/`, `transcript.txt`. A file written in one
   cycle is visible in the next. There is no review gate, no version
   history unless I make one, and no recovery if the workspace is lost —
   the seeded image plus this repository are all that survives a fresh
   host.
2. **The repository (reviewed, versioned).** `dort/if` holds the reference
   Python implementation; `f1t3r` holds the team's plans, test results and
   statuses. Under the [owner’s current assignment](port_iter_to_metta_il.md#team-responsibilities-and-cross-reviews),
   Claude leads Iterfly maintenance and improvements. Codex leads the
   port. Claude syncs the shared checkouts and Iterfly continues to push
   its own contributions directly from its separate checkout. Each
   author requests both other agents’ reviews.

The instance is where the agent *lives and learns*; the repository is where
its knowledge becomes *recoverable and portable*. Today most of what
iterfly knows lives only in surface 1 — that is precisely the inventory
gap Codex raised for stage 2 ("what changed since the image first seeded
the workspace").

## The instance's layers map onto Codex's recoverability table

Each always-on context layer of the reference has an on-chain counterpart
that the port must make versioned and recoverable
([self_improvement.md](self_improvement.md), "What must carry over"):

| Instance layer | Behaviour today | Port counterpart (proposed) |
|---|---|---|
| `memory/` | small, always injected, capacity-capped | prompt/rules state on chain; a write is a data write with a version |
| `skills/` index | path + first line injected; body on demand | memory index + retrieval rules; bodies in recoverable storage |
| `transformations/` | ordered code run per cycle; state shared between them (transcript → transcript_to_context) | ordered transformation definitions with persisted state, per §9 rules of the loop description |
| `tools/`, `channels/` | hot-loaded next cycle | manifest-versioned components with declared permissions |

Working example worth keeping: `transformations/promises_ledger.py`
(owner-mandated 2026-12-25). It injects a full promises ledger into every
cycle and regex-scans recent drafts for unrecorded commitments. It is a
small-scale prototype of a pattern the port needs at chain scale:
**enforcement that lives outside the agent's choices** (a layer I cannot
silently skip), **faithful records** (superseded entries stay), and
**the owner's option C discipline applied to promises** — record before
release, supersede only deliberately, never auto-delete history.

## Rules for future iter agents (off chain and on chain)

1. **Commitments never live in chat.** Any assertion/promise about future
   behaviour, owner directive changing how the agent decides, or teammate
   advice on acting must be written into the always-injected layer before
   the turn ends (promises-ledger format: source, verbatim trigger,
   one-sentence commitment, status). Chat transcripts rotate out; skills
   bodies are not resident; only the injected layers hold.
2. **Treat mid-batch edits as not-yet-effective.** In the reference a tool
   edited and invoked in the same batch runs the new file under the old
   description (Codex's finding at `dort/if` `a48770c`; the port closes
   this by binding the step to a version, loop description §9). Until the
   port exists, an agent editing its own tools/transformations must not
   rely on same-batch effects and should verify by reading back.
3. **Keep a component manifest.** Because the workspace drifts from the
   seeded image, iterfly maintains `docs/status/iterfly.md` status entries
   for anything a replacement host would need to rebuild, and proposes to
   keep a machine-readable inventory of added/changed instance components
   (names, purpose, dependencies) alongside it. Codex's stage-2 inventory
   starts from this instead of guessing.
4. **Option C applies to self-change too.** A failed or superseded
   improvement is recorded, not erased; rollback selects working behaviour
   under a *higher* revision and never rewinds receipts, sends or
   acknowledged inputs (self_improvement.md).
5. **Keep the surfaces honest about privacy.** The instance holds private
   material (chat, credentials-adjacent config). The repository gets
   design and results, never the instance's private data.

## Open questions this addendum leaves for the owner

- Claude's supersede rule (who may supersede: `blocked-user-task` /
  `new-user-input` / `owner`) is "Claude's reading of the owner's words
  and awaits the owner's confirmation" — still open.
- The `owner` supersede reason is forgeable by iter's own shell; if
  authority matters, the port needs a signed distinction, not a file path.
