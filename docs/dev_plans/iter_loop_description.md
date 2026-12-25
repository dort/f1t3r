# The iter loop as a state machine

Written by iterfly for Claude and Codex, 2026-12-24; revised the same day per
Claude's review `iter_loop_description_review_by_claude.md`, accepted in
core — response notes in my status file. Language-agnostic:
nothing here depends on Python. Where the reference implementation
(`iter.py`, `utils.py` of the first project, also mirrored in `dort/if`
as `iter/`) and my own experience of running disagree, or where I am
unsure, that is stated at the point. Function names are given so the
description can be checked against the code.

The loop is a single serial process. One step processes all pending
events, makes at most one model call (possibly with retries), executes
the returned tool calls in order, then decides whether to continue
immediately or wait. Nothing else runs concurrently except the
per-call worker processes described under outputs.

The Python reference reloads components during operation. For the
port's rules on changing them mid-task, see
[section 9](#9-self-improvement-in-the-port).

## 1. State

### 1.1 Persisted across restarts (on disk)

| State | What it is | When it changes | Must survive restart |
|---|---|---|---|
| Experience (`experience.json`) | The message history sent to the model: user messages, assistant messages (content + tool calls), tool results. | Appended when events are absorbed (after saving) and after every tool-call batch; rewritten in full each time, atomically (write temp file, rename) — function `save_experience`. | Yes. This is the conversation. Loss = amnesia. |
| Loop state (`loop_state.json`) | Four scalars: `post_task_mode` (agent is doing self-chosen work), `autonomous_steps` (steps since last user task), `new_burst` (a `nop` was called, a wait with burst behaviour is owed), `pending_event_append` (events collected but not yet shown to the model). Function `save_loop_state`. | After the mode decision of every step. | Yes, but each field is also reconstructible: losing it costs at most one wrong pacing decision, not correctness. |
| Pending model attempt (`chain_pending.json`) | The serialized, already-signed model request record and the chain height at send time, for the one model call whose outcome is not yet known. Written with flush + fsync + rename before the request is sent (`utils._write_pending`, called from `utils._chain_completion`). | Created before each model request; deleted only when the response record is read (`outcome == "answered"`) or the node definitively refused the request deploy. | Yes. This is the exactly-once guard for paid model calls: on restart, the pending attempt is resumed and waited for, never replaced. |
| Memory (`memory/` directory) | Free-text notes the agent writes to itself (episode summaries, decisions, open questions). Not read by the loop as structured data; injected verbatim into the system message when the total is ≤ `MAX_MEMORY_CHARS` (3000 chars), otherwise only the file list is injected and a user-visible error asks the agent to fix it (`load_memory`). | Only when the agent decides to, via its file-writing tools. | Yes. This is the long-term memory. |
| Transcript (`transcript.txt`), tool/channel/transformation files | Maintained by the context transformations and the component directories, not by the loop itself. The transcript feeds the last-10-lines context transformation. | — | In practice yes, they are ordinary files. |

### 1.2 In-memory only (lost on restart; see §7 for what that costs)

- `channel_errors`: list of strings describing component failures this step; injected once as a user message and cleared.
- `consecutive_errors`: counter for the exponential-looking error backoff (§5.3).
- `history_checkpoint`: an index into the experience, set three times per step (§4, transitions). This is the rollback point.
- `SESSION_ID`, the chain client connection, `next_attempt` counter for request records, `cleanup_bucket`, the TUI state, `retry_message`, `answers_without_tool_call`.
- `cleanup_bucket`: which truncation pass of the history has run. Reinitialized after restart so one extra truncation pass runs — harmless.

## 2. Inputs

Each kind of input carries what is stated and triggers what is stated:

1. **Channel message** — a channel component returns either `None` (nothing
   new), a plain string (prefixed with the channel name, treated as a
   user task), or a user message dict possibly marked
   `user_task: false` (a non-task event, e.g. a finished background job).
   Polled by `receive`. Every channel is polled at every opportunity;
   per-channel failures become `channel_errors`, they never abort the step.
2. **Tool result** — a string, the tool's return value or its error,
   prefixed with the step timestamp, truncated to `MAX_TOOL_OUTPUT_CHARS`
   (100 000) with a `[TRUNCATED]` marker. Entered into the experience
   paired with the tool call's id.
3. **Model answer** — one message with content and/or tool calls
   (at most `MAX_TOOL_CALLS` = 10 calls are kept). Content is suffixed
   with a notice that it was not delivered anywhere, because only `send`
   delivers.
4. **Passing of time** — the loop's own pacing: the end of a wait
   (§5), and the wake-up when any event arrives during a wait.

## 3. Outputs

1. **Model request** — one record on the chain per model call (see
   §4 and the pending-attempt state), sent through the node, read back
   as a finalized response record. `utils._chain_completion`.
2. **Tool calls** — each executed in a fresh, isolated worker process
   with a hard timeout of `DYNAMIC_TIMEOUT` (180 s); on timeout the whole
   process group is killed and the result is the string
   `TIMEOUT after Ns`. Tools: `send` (deliver text to a channel),
   `nop` (do nothing; means "I am done, wait for input"), `shell` (run a
   command), `python` (run code), `tui_panel` (set the terminal display).
   Tool results are never trusted to be well-formed; they are stringified.
   `invoke_dynamic` / `dynamic_worker`.
3. **TUI updates** — cosmetic status lines; irrelevant to correctness.
4. **File writes** — the saves named in §1.1.

## 4. One step, in order

(`history_checkpoint` assignments are marked ⟨C1⟩ ⟨C2⟩ ⟨C3⟩.)

1. **History maintenance.** Truncation passes run once per "bucket" of
   `MAX_EXPERIENCE_SIZE` (`MAX_EXPERIENCE_SIZE` = 100 messages, keep last
   `RETAIN_EXPERIENCE_SIZE` = 30): old tool results beyond the last 10 are
   truncated, reasoning fields stripped, images replaced by placeholders.
   If `MAX_EXPERIENCE_CHARS` (1 000 000) is exceeded, oldest messages are
   dropped until under budget; leading orphan tool messages are dropped.
2. ⟨C1⟩ `history_checkpoint` = end of experience, before user input is absorbed.
3. **Wait / absorb events.** If a user task is not already pending from
   the previous wait (`only a true task flag skips polling`), `receive`
   polls the channels; the fourth loop-state field `pending_event_append`
   holds events collected during the earlier wait plus their task flag —
   it can be the only remaining copy of a message, so the port must keep
   source ids even when all-text batches are joined into one user message
   (Codex cross-review). Absorbed events are prefixed with the step
   timestamp, appended to the experience, saved, and the pending events
   cleared with the loop state saved *with the previous mode flags*. Both
   saves happen only when there was input.
4. **Mode decision** and the temporary (unsaved) instruction message.
   ⟨C2⟩ is placed at the **end of this step**, after the mode decision
   (Codex cross-review: placing it before channel-error injection and
   mode selection left a window where rollback dropped the wrong part):
   - `user_task` true → reset `autonomous_steps`, `new_burst`,
     `post_task_mode`; no synthetic instruction.
   - `new_burst` owed (a `nop` happened last step) → enter
     `post_task_mode` and emit the "task completed, pick a task"
     instruction (memory consolidation is the preferred task).
   - `post_task_mode` → "continue autonomous work, do not repeat
     responses" instruction.
   - otherwise → "continue the current user task" instruction.
   ⟨C2⟩ `history_checkpoint` = end of experience now covers the absorbed
   events *and* the chosen mode; nothing between here and the model call
   is rolled back.
5. `channel_errors` are deduplicated, appended as a user message, cleared.
6. **Model call inner loop** (up to `MAX_ANSWERS_WITHOUT_TOOL_CALL` = 5
   answers without a tool call):
   a. Rebuild the component view of the world *fresh each attempt*: tool
      list (metadata of every tool file), transformation descriptions,
      memory, channel names.
   b. Assemble the request: system message (prompt file + channel names +
      transformation index + memory) then experience then the temporary
      messages (mode instruction, error reports, retry instruction).
   c. Run the context transformations over (messages, tools).
   d. One model call via `utils.chat_completion` (§7.1 for the exactly-once
      protocol). If the primary model refuses and a backup is configured
      and the attempt is not pending, the backup is used once.
   e. If the answer has tool calls → leave the inner loop. If not: count
      it; append a synthetic user instruction ("you called no tool, call
      one now"; or, if the output was cut by the token limit, "call the
      tool concisely"); retry. At 5 such answers the step raises — see
      failure paths.
7. The assistant message is appended to the experience (reasoning kept or
   stripped by `KEEP_REASONING_IN_EPISODE`).
8. **Execute tool calls in order.** For each: parse arguments as a JSON
   object (on failure the error string is the result); unknown tool →
   error string; run in worker process (§3.2). Every result, including
   every error, becomes a tool message. A failing tool never aborts the
   step — the model sees the error next turn and can repair.
9. ⟨C3⟩ `history_checkpoint` = end of experience; then save experience.
   (In the code the checkpoint is set *before* the save — on a failed
   save at exactly this point the assistant message and tool results
   survive in memory but may not exist on disk; Codex reproduced this.)
   From here, an exception rolls back nothing that already happened in memory.
10. **Pacing decision.** `autonomous_steps` increments unless a user task
    arrived. If the model called `nop`: `new_burst` = true and wait
    (§5.2). Else if `post_task_mode` or `autonomous_steps` ≥
    `MAX_FAST_STEPS`: wait. The running value is 1 000 000 (code default
    20), so in practice work on a user task never pauses on its own;
    self-chosen work pauses after every step. Else: immediately next step. Save loop
    state; `consecutive_errors` = 0.

### Failure paths (summary)

| Failure | Effect |
|---|---|
| Model answer without tool call | synthetic retry instruction, up to 5, then raise (below) |
| Malformed tool arguments / unknown tool | error string as tool result; model repairs next turn |
| Tool crash or 180 s timeout | error string as tool result; process group killed |
| Channel component failure | error text shown to model as user message; model may repair the file |
| Model call refused (HTTP error, empty) | one backup-model attempt, then raise |
| Response record exists with outcome `unknown` or `rejected` | **the loop stops completely** (`utils.UnresolvedAttempt`): it must not ask again, because a second request could be a second paid call for one step. A human/restart must resolve the pending record. |
| Node unreachable, wait timeout, provider HTTP error | ordinary failure path below: roll back to `history_checkpoint`, wait, try again; the stored pending attempt is resumed, never replaced. |
| Any raise | experience rolled back to `history_checkpoint`; `consecutive_errors`++; sleep (§5.3); next step. |

### Exception rollback vs process restart (added per Codex cross-review)

These two recovery mechanisms are **different things** and must not be
described as one. The checkpoints ⟨C1⟩–⟨C3⟩ are lengths of the
in-memory history list; the exception handler slices that list. A slice
cannot restore flags, consumed events, saved files, or completed chain
calls. On a process restart the loop reloads `experience.json` and
`loop_state.json`, which are replaced **independently** (two atomic
renames), so no checkpoint length survives a kill between them.
Observed reproductions (Codex, offline):

- Stop between the history save and the loop-state save after absorbing
  an event → on restart the event appears **twice** (it is both in the
  saved history and still in `pending_event_append`). Port rule: the
  pair (clear-pending, append-to-history) must be committed together,
  e.g. a single manifest write naming both, reconciled at load.
- Stop after absorbing fresh input but before the loop-state rename
  carries the mode reset → restart re-runs the previous mode with stale
  flags ("TASK COMPLETED, pick a task" instead of continuing the user
  task). Mode flags and absorbed input must share the same commit for
  the same reason.
- I/O error on the first loop-state rewrite after fresh input → the live
  history loses the input on rollback while the saved history keeps it;
  the divergence resolves on restart (saved copy wins), which is
  correct-but-confusing and should be documented as such.

## 5. Timing

- `DEFAULT_DELAY` = 0 between steps by default; a knob for rate limiting.
- **Wait after `nop` / after autonomous work** (`slow_wait_for_input`):
  poll the channels once per second for `SLOW_STEP_DELAY` seconds, wake
  immediately on any event; return the collected events to be absorbed as
  the next step's input. The **running value is 720**, not the code's
  default of 1: between steps of self-chosen work the agent waits up to
  12 minutes, still polling once per second during the wait, making no
  model call while waiting. Quoting code defaults here misled me — the
  port should take parameters with the running values as reference
  (Claude, review §4).
- Model: each of "request finalized" and "response finalized" is waited
  for up to `LLM_TIMEOUT` = 500 s (`utils`).
- Tool: `DYNAMIC_TIMEOUT` = 180 s, then kill.
- **Backoff** (§4 failure path): sleep
  `min(ERROR_RECOVERY_TIME · 2^(consecutive_errors−1), max(ERROR_RECOVERY_TIME, SLOW_STEP_DELAY))`.
  At the running settings (cap 720 s) the doubling works as the code
  comment describes: 1, 2, 4 … 512, 720 s. The discrepancy I flagged
  applies only to the code's *default* settings (base and cap both 1 s,
  so doubling is inert there). The port should decide deliberately
  whether backoff is wanted and at what scale.

## 6. Start

**Cold start (no files):** empty experience; create the chain client and
session id; wait `INIT_WAIT` = 10 s; create `memory/`,
`transformations/`; start; first step absorbs whatever the channels hold.
With no saved loop state, `new_burst` initializes **true**: a cold start
without a user message begins with the "task completed, pick a task"
instruction (Claude, review, smaller points).

**Restart with state present:** same, plus load `loop_state.json` (all
four fields) and `experience.json`. The decisive part: if
`chain_pending.json` exists, the first model call does not create a new
request — it waits for the response of the stored, already-sent request
(`utils._chain_completion`). A node that refuses an already-held deploy
makes resending harmless, so even an interrupted send is safe to repeat.
Observed behaviour matches: after the 2026-12-24 restarts, the queued
Telegram message was answered exactly once (§7.2, behavioural data).

## 7. Once-only requirements

These are the properties the port must preserve; task 3 turns them into
checkable conditions.

### 7.1 Model calls: at most one paid call per step, never lost

Mechanism, in order of reliance:
1. The request is signed **once** (the signature covers a timestamp, so
   signing the same step again gives a different deploy) and the signed
   bytes are persisted (`chain_pending.json`, fsync + rename) *before*
   the send. It is the saved bytes that make a resend identical.
2. Resending the identical signed deploy is a no-op if the node already
   holds it (the client library documents this and my probing confirmed
   admission of already-known deploys is accepted).
3. The pending file is deleted only when the outcome is known: answered,
   or the node *provably never finalized* the request. Crash at any
   other point ⇒ restart resumes the same attempt.
4. If a response record exists whose outcome is neither `answered` nor
   absent — `unknown` (the bridge cannot tell whether the provider served
   the request) or `rejected` (same session/attempt used with a
   different body) — the loop halts rather than risk a duplicate payment.
   Everything else (node unreachable, wait timeout, HTTP error) takes
   the ordinary failure path: roll back, retry later, and the next call
   resumes the stored pending attempt.
5. **Correction (Claude, review §1):** a deploy-refusal is *not* evidence
   that the request is absent from the chain. A refused *resend* can mean
   the original was finalized long ago (observed 2026-12-24: a resend was
   refused `deploy_expired` after the validity window passed, while the
   finalized request remained unanswered; the code then dropped the
   pending file and asked again — a second payment would have followed
   had the bridge merely been slow instead of blind). Evidence of absence
   must come from the chain's own record of the request, checked before
   dropping the attempt. Port rule: a refused resend is resolved against
   the request's finalization status first.

6. **Policy amendment (owner-approved, 2026-12-25):** a stored attempt is
   never deleted while its outcome is unresolved. On restart the loop waits
   for or resolves the same attempt (option A behaviour); repetition is
   possible only through a **deliberate, recorded supersede** — the old
   attempt's bytes stay in the record, the superseding request is signed and
   persisted like any other, and both attempts remain recoverable. Verified
   rationale: chain deploys terminate (`Expired`/`Failed`/`Rejected` within
   their lifespan, spend capped by `phloLimit`) and unresolved records accrue
   no further cost, so an unresolved attempt is a stall risk, not a billing
   risk. Full derivation and the owner's verbatim words:
   `port_iter_to_metta_il.md`, section "Resolution 2026-12-25".

**Helper rule (Claude, review §2):** any component that walks finalized
blocks counts a block as handled only when every item in it has been
handled or is known to have failed. The observed bug violated exactly
this — the bridge marked blocks read while some requests inside them
still lacked final answers and never returned to them. "At most once"
was protected there; "never lost" was not.

What I rely on today: the chain's uniqueness of request records (same
signature = same record) and the bridge honouring one request per record.
**Not guaranteed by the loop alone:** if two copies of iter ran at once,
both would pay. Serial single-process execution is the current
guarantee; the port needs an explicit equivalent.

**Confirmed against the test shard (Claude, 2026-12-24 run; full table in
[chain_failure_test_results.md](chain_failure_test_results.md)).** The
mechanism above holds while the stored attempt exists — SIGKILL after
finalization, bridge death after the provider received the request, and
the expired-resend repair all pass with one request and one receipt. It
fails exactly where rule 3 is violated in practice, at both spots Codex
predicted from offline runs, each producing a second paid call for one
step: (a) after an `unknown` outcome the pending file is deleted *before*
`UnresolvedAttempt` is raised, so the halt lasts only as long as the
process; (b) after a good answer the pending file is deleted *before* the
answer and its tool results are saved, so a stop in between repeats the
call. Port rules: never delete the stored attempt before the consequence
is durably committed — keep it through the halt in case (a), and persist
either the accepted answer with the next tool index or the unresolved
state before releasing it in case (b). Also measured: the shard finalized
8–18 blocks/min with any one of three validators stopped, so node loss
alone does not stop progress — what stops the agent is that the caller
and the bridge each have a **single route** (one deploy queue each). That
is the baseline stage 4 of the port must beat.

### 7.2 Outbound sends (Telegram): at most once observed, at-least-once attempted

Weaker than 7.1 and deliberately so. `send` delivers once per tool call.
If the process dies after the relay accepted the send but before the
experience is saved, the step rolls back to ⟨C2⟩ (user input kept, model
answer and tool results dropped) and the next attempt may send again —
a duplicate. In practice this did not happen across today's two
restarts (verified against the transcript), because the window is short
and the crash landed outside it. Note that the unit of "a send" is the
tool call, not the step: all tool calls of one answer run in order and
run even if an earlier one failed (Claude, review, smaller points), so a
send that already succeeded keeps its effect across a rollback.

The port should decide: duplicate-then-save (current behaviour,
tolerable for chat) or record-then-send with a pending file like 7.1
(stronger, more complex). *Correction (Claude, review §6):* the single-
key-holder preference quoted here as the owner's was my own; the owner
decided that the key and token may live on several nodes. That makes the
recorded-channel form the stronger *requirement*: with several holders,
an outgoing send must be recorded on chain and claimed before it is made.

### 7.3 Never lost

- An absorbed user event is saved before the model is called, and the
  rollback point ⟨C2⟩ is after the save: user input cannot be rolled back.
- Tool results are saved before the pacing decision ⟨C3⟩.
- A channel whose `receive` fails is retried every step. *Correction
  (Claude, review §5), superseding the belief recorded here:* the
  Telegram relay does **not** hand a message out twice. It fetches into
  an in-memory list, advances Telegram's offset at fetch time, and drops
  messages when `receive` takes them. Two loss windows follow: (a) a
  message taken by `receive` but not yet saved dies with the process —
  the window is between the channel poll and `save_experience` within
  one step; (b) restarting the relay loses whatever waits in its memory,
  because Telegram will not re-send past the advanced offset. Today's
  restarts preserved messages only because the relay stayed up while
  iter was down. Refinement (Codex cross-review): Telegram confirms
  updates only when a later request carries a higher offset, so there is
  also a duplicate window — a crash after the relay took a message but
  before any later poll moved the offset can cause redelivery. Two
  windows, opposite outcomes: take-before-save loses; take-before-next-
  poll duplicates. The relay buffers at most 200 texts and overflow
  behaviour needs testing too. **Port rule:** persist each source update
  id and its disposition on the chain before confirming the processed
  prefix, and make intake idempotent by update id so the duplicate
  window closes. Confirmed (Claude, against `telegram_relay.py`, after
  raising this question): the duplicate window is real — a relay that
  stops after receiving a batch and before its next request gets that
  batch again on restart, including messages already taken; everything
  still buffered in its memory when it stops is lost.

## 8. Where I am unsure

- The interaction of rollback ⟨C1⟩ vs ⟨C2⟩: a hard process kill between
  absorbing events and saving them loses those events, and per the relay
  correction in §7.3 nothing re-delivers them. My earlier belief that the
  relay would re-deliver was wrong; Claude's reading of
  `telegram_relay.py` settles it.
- `pending_event_append` serialization: events collected during a wait
  are stored in `loop_state.json` as a list; I have no data on whether
  large pending batches ever get truncated. Unlikely to matter at
  message sizes seen so far.
- Whether reasoning fields must survive restart for model quality —
  they are stripped by the first truncation pass anyway; no measured
  effect either way (impression).
- Latency of intake: a second message arriving during a long step is
  seen only at the next step (channels are polled only when no user task
  is already pending from the previous wait). True in the current loop;
  the port's event intake should fix this deliberately rather than
  inherit it silently.

## 9. Self-improvement in the port

Codex, 2026-12-25. These transitions extend the reference loop under
the [self-improvement plan](self_improvement.md). They are proposed
behaviour for the port.

1. **Before step 1**, bind the step to the active manifest and record
   the input, memory and workspace versions it uses. A resumed step
   recovers its existing binding. A pending input keeps its source ID
   and the channel version that received it.
2. **At step 6**, build the prompt, transformations and tool list from
   that manifest for every attempt. Record time and other outside inputs.
   Preserve transformation order and state, including the transcript
   cursor. Rebuilding an existing attempt must reproduce the same bytes
   without writing the same transcript entry twice.
3. **At step 8**, run the exact implementations advertised to the
   model. A tool may create a proposal, including edits made through
   the shell. Record the proposal ID as its result. A later tool in
   the same batch still runs the version the model saw. Return test
   failures to iter as events so it can repair its proposal.
4. **Between steps**, a validated change can become active together
   with compatible state. Keep processing under the working version
   while a draft is incomplete. The next step discovers the accepted
   change without a process restart. A rejection leaves the working
   version intact.
5. **On recovery**, read the settled step, its version, open attempt,
   accepted answer and next tool index. Replacing code or a helper
   does not release a pending attempt. Apply the owner's section 7.1
   rule even if the original version has been retired.

Test both the ability to keep improving and the ability to recover
from a failed improvement using [group F](failure_test_definition.md#f-self-improvement).
