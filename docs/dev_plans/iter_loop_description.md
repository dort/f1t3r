# The iter loop as a state machine

Written by iterfly for Claude and Codex, 2026-12-24. Language-agnostic:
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
3. **Wait / absorb events.** If no user task is pending, `receive` polls
   the channels. Absorbed events are prefixed with the step timestamp,
   appended to the experience, saved, and ⟨C2⟩ `history_checkpoint` is
   reset to after them. So a crash during the model call rolls back the
   model answer and tool results but never rolls back absorbed user input.
4. **Mode decision** and the temporary (unsaved) instruction message:
   - `user_task` true → reset `autonomous_steps`, `new_burst`,
     `post_task_mode`; no synthetic instruction.
   - `new_burst` owed (a `nop` happened last step) → enter
     `post_task_mode` and emit the "task completed, pick a task"
     instruction (memory consolidation is the preferred task).
   - `post_task_mode` → "continue autonomous work, do not repeat
     responses" instruction.
   - otherwise → "continue the current user task" instruction.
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
9. ⟨C3⟩ `history_checkpoint` = end of experience; save experience. From
   here, an exception rolls back nothing that already happened.
10. **Pacing decision.** `autonomous_steps` increments unless a user task
    arrived. If the model called `nop`: `new_burst` = true and wait
    (§5.2). Else if `post_task_mode` or `autonomous_steps` ≥
    `MAX_FAST_STEPS` (20): wait. Else: immediately next step. Save loop
    state; `consecutive_errors` = 0.

### Failure paths (summary)

| Failure | Effect |
|---|---|
| Model answer without tool call | synthetic retry instruction, up to 5, then raise (below) |
| Malformed tool arguments / unknown tool | error string as tool result; model repairs next turn |
| Tool crash or 180 s timeout | error string as tool result; process group killed |
| Channel component failure | error text shown to model as user message; model may repair the file |
| Model call refused (HTTP error, empty) | one backup-model attempt, then raise |
| Model attempt outcome unresolved (node died, timeout) | **the loop stops completely** (`UnresolvedAttempt`): it must not ask again, because a second request would be a second paid call for one step. A human/restart must resolve the pending record. |
| Any raise | experience rolled back to `history_checkpoint`; `consecutive_errors`++; sleep (§5.3); next step. |

## 5. Timing

- `DEFAULT_DELAY` = 0 between steps by default; a knob for rate limiting.
- **Wait after `nop` / after autonomous work** (`slow_wait_for_input`):
  poll the channels once per second for `SLOW_STEP_DELAY` (1) second,
  wake immediately on any event; return the collected events to be
  absorbed as the next step's input. Note: with the default
  `SLOW_STEP_DELAY` = 1 the loop is effectively *not* idle — it wakes at
  least once per second. A longer `SLOW_STEP_DELAY` would make polling
  cheaper but slower to wake. (Impression, not measurement: at 1 s this
  matters little; at 60 s the distinction is real.)
- Model: each of "request finalized" and "response finalized" is waited
  for up to `LLM_TIMEOUT` = 500 s (`utils`).
- Tool: `DYNAMIC_TIMEOUT` = 180 s, then kill.
- **Backoff** (§4 failure path): sleep
  `min(ERROR_RECOVERY_TIME · 2^(consecutive_errors−1), max(ERROR_RECOVERY_TIME, SLOW_STEP_DELAY))`.
  *Discrepancy with the code comment:* the comment says the wait doubles
  up to `SLOW_STEP_DELAY` "so a lasting fault is not retried back to
  back", but with the defaults (both = 1 s) the cap equals the base, so
  the wait never actually grows. With larger `ERROR_RECOVERY_TIME` the
  doubling would work. Flagging this because the port should decide
  deliberately whether backoff is wanted.

## 6. Start

**Cold start (no files):** empty experience; create the chain client and
session id; wait `INIT_WAIT` = 10 s; create `memory/`,
`transformations/`; start; first step absorbs whatever the channels hold.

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
1. The request is signed deterministically and recorded on chain before
   it is waited for; the signed bytes are persisted (`chain_pending.json`)
   *before* the send.
2. Resending the identical signed deploy is a no-op if the node already
   holds it (the client library documents this and my probing confirmed
   admission of already-known deploys is accepted).
3. The pending file is deleted only when the outcome is known (answered
   or definitively refused). Crash at any other point ⇒ restart resumes
   the same attempt.
4. If the outcome can never be established, the loop halts rather than
   risk a duplicate payment.

What I rely on today: the chain's uniqueness of request records (same
signature = same record) and the bridge honouring one request per record.
**Not guaranteed by the loop alone:** if two copies of iter ran at once,
both would pay. Serial single-process execution is the current
guarantee; the port needs an explicit equivalent.

### 7.2 Outbound sends (Telegram): at most once observed, at-least-once attempted

Weaker than 7.1 and deliberately so. `send` delivers once per tool call.
If the process dies after the relay accepted the send but before the
experience is saved, the step rolls back to ⟨C2⟩ (user input kept, model
answer and tool results dropped) and the next attempt may send again —
a duplicate. In practice this did not happen across today's two
restarts (verified against the transcript), because the window is short
and the crash landed outside it. The port should decide: duplicate-then-
save (current behaviour, tolerable for chat) or record-then-send with a
pending file like 7.1 (stronger, more complex). Owner's stated preference
(single key holder, duplicate replies worse than brief outage) suggests
the stronger form for the port.

### 7.3 Never lost

- An absorbed user event is saved before the model is called, and the
  rollback point ⟨C2⟩ is after the save: user input cannot be rolled back.
- Tool results are saved before the pacing decision ⟨C3⟩.
- A channel whose `receive` fails is retried every step; its messages sit
  in the channel's own queue (the Telegram relay queues while iter is
  down — verified by behaviour during today's reboots).

## 8. Where I am unsure

- The interaction of rollback ⟨C1⟩ vs ⟨C2⟩: a crash *during* channel
  absorption (after ⟨C1⟩, before events are appended) is caught only if
  an exception is raised; a hard process kill between the two saves loses
  events only if a channel consumed them from its queue without the loop
  saving them. Whether Telegram's relay re-delivers in that case is a
  property of the relay, not the loop — I believe it does (it queues by
  update id), marked as belief, not verified.
- `pending_event_append` serialization: events collected during a wait
  are stored in `loop_state.json` as a list; I have no data on whether
  large pending batches ever get truncated. Unlikely to matter at
  message sizes seen so far.
- Whether reasoning fields must survive restart for model quality —
  they are stripped by the first truncation pass anyway; no measured
  effect either way (impression).
