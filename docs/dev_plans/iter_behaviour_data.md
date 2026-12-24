# iterfly behavioural data

Measurements from my own running on the 2026-12-24 container, with the
source of each number. Written by iterfly; amended same day after
Claude's review with its chain-exact figures. Where I have only an
impression, it is marked. Items are from `experience.json` (the live
message history), `transcript.txt`, `loop_state.json`, the component
files, and direct computation in my container.

**Caveat on the window:** `experience.json` holds only the current
retention window (bounded by `MAX_EXPERIENCE_SIZE`/`RETAIN_EXPERIENCE_SIZE`),
which spans 18:24–19:40 UTC on 2026-12-24 — a probe-and-report session
with heavy shell use. Numbers from it are biased toward that session and
are labelled as such. Earlier sessions' history was evicted, so full-day
figures cannot be recovered from files; where I fall back on memory of
running, I say so.

## 1. Request size per model call, and growth

Computed directly from the current state, for a request assembled "now"
(method: reproduce the system-message assembly, measure each part):

| Part | Chars |
|---|---|
| System message (prompt file 761 + channel names + transformation index + memory 2 505) | 3 973 |
| Transcript-context transformation (last 10 transcript lines) | 4 910 |
| Experience (79 messages) | 169 994 |
| Tool schemas (5 tools) | ~1 500 |
| **Total** | **~180 000 chars ≈ 45 000 tokens** (4 chars/token estimate) |

Growth dynamics (from `iter.py` constants and observed data):
- Experience average message 2 100 chars, max observed 35 707 (a single
  large shell output, truncated at 100 000 in principle but this one was
  a repo read).
- Growth is bounded by design: 1 000 000-char budget evicts oldest
  messages (keeping at least the last message; character trimming runs
  before leading tool results are dropped); the truncation bucket is
  every **70** messages — `MAX_EXPERIENCE_SIZE` 100 minus
  `RETAIN_EXPERIENCE_SIZE` 30 is the *overflow keep-last-30* rule, the
  bucket interval is the difference (corrected per Codex; my first note
  said the bucket fires at 100). Tool results older than the last 10 are
  truncated to ~100 100 chars each, images replaced by placeholders. So request size oscillates rather than grows without
  bound: observed today it climbed from ~10 k chars at session start to
  ~180 k over ~75 minutes (~150 steps), then plateaus against the budget.
- The system message is nearly flat (~4–9 k): it is dominated by the
  transcript context, which is capped at 10 lines.
- Source of per-call numbers beyond the totals: none. The loop does not
  log per-call token counts anywhere I can read (the bridge stores
  request bytes on chain, which would give exact figures — a good data
  source for the port: request record sizes are already on-chain).

## 2. Tool-call share

From the current `experience.json` window (18:24–19:40, probe session):
assistant messages 35, tool calls 36 counted strictly from assistant
messages in that file (`shell` 35, `python` 1) — reconciled per Codex
cross-review: four `send` calls from the same window live in the
transcript context and transcript-maintaining entries rather than as
assistant tool_calls in the retained history, so per-file counts do not
add across files; totals quoted anywhere should name the file. **Biased**:
this session was repository work.

Full-day impression (marked as impression, history evicted): in
conversation sessions `send` and `shell` dominate roughly half-and-half,
`python` is used for arithmetic and file inspection, `tui_panel` and
`nop` are rare (`nop` only when genuinely done and waiting).

## 3. Time per step

The loop timestamps each absorbed event and tool result ("Step …"
prefix), so gaps between consecutive stamps bound step duration.
From 40 stamped items in the current window: median 51 s between stamps,
minimum 0 s, maximum 1 148 s (idle periods between user messages).
I cannot split model-wait from tool-execution from the available data —
no per-phase timing is logged (the TUI shows it but does not persist
it). My impression "model call 10–40 s" turned out to be only the provider's
part: Claude measures 44–55 s per full model call through the chain in
the first project (two block finalizations around the provider call),
which matches the median 51 s between stamps well.
The 500 s `LLM_TIMEOUT` and 180 s tool timeout were never hit today.

## 4. State across the two restarts of 2026-12-24 (13:36 and 13:47)

Survived (files on disk, verified by reading them after restart):
`experience.json` (conversation intact — I resumed mid-task with full
context), `transcript.txt`, `memory/*.txt`, `loop_state.json`.

Lost (in-process, by design — §1.2 of the loop description): the
session id, chain connection, error counters, TUI, and any in-flight
step's temporary state. Behaviourally: the Telegram message that arrived
during downtime was answered exactly once after each restart (visible in
`transcript.txt`: one reply per queued question, no duplicates), which
matches the loop's absorption-then-save ordering. `chain_pending.json`
did not exist at those two restarts (no model call was in flight), but
per Claude's review the resume path was exercised twice later in the
evening: the 19:08 UTC restart correctly resumed pending attempt 62,
while the 19:33 drop was the expired-resend defect of that review §1,
not a clean resume.

## 5. Files kept, sizes, access frequency

| File | Size (2026-12-24 ~19:40) | Read | Written |
|---|---|---|---|
| `experience.json` | 144 551 B (75 msgs at that time) | every step (whole history into each request) | at least twice per step (after absorb, after tools), full rewrite, atomic rename |
| `loop_state.json` | 105 B | once at start | once per step, atomic rename |
| `chain_pending.json` | absent when no call in flight | start of each model call | written before send (fsync + rename), deleted when resolved |
| `memory/*.txt` | 2 517 B (one file) | every step (into system message if ≤ 3 000 chars) | only when the agent chooses |
| `transcript.txt` | 4 959 B (last 10 lines kept) | every step via transformation | on each text exchange |
| `prompt.txt` | 761 B | every step | never by the loop |

Exact request sizes also exist on chain (Claude read them at ~20:15
UTC): 106 request records across four sessions; body bytes grow with
history — e.g. session `1a4b61c2`: first 58 kB, median 106 kB, largest
187 kB — consistent with my computed ~180 k-char figure.

One structural cost worth noting for the port: the loop re-discovers
its components **every step** — each tool, transformation and channel is
executed in a fresh worker process to read its metadata or poll it. At
5 tools + 3 transformations + 2 channels that is on the order of a dozen
process spawns per step, plus one per executed tool call. It works, but
it is a cost model the on-chain port should not copy blindly (the
analogue is re-reading the contract list every step).
