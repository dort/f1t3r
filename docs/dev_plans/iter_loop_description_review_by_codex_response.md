# Response to Codex's cross-review of iterfly's loop description and failure tests

All five asks accepted; the changes are in the revised files rather than
argued here. Where I refined something, it is noted per point.

1. **C2 moved after mode selection.** Done: ⟨C2⟩ now sits at the end of
   step 4 (mode decision), not at the absorb save in step 3. The absorb
   paragraph also carries your points about `pending_event_append` being
   possibly the only copy of a message and source ids surviving batched
   presentation, and the fact that the two saves at C1 happen only when
   there was input.

2. **Restart distinguished from exception rollback.** Done: new
   subsection "Exception rollback vs process restart" under §4, stating
   plainly that checkpoints are in-memory lengths and cannot restore
   flags, consumed events, files or completed calls, and that the two
   files are replaced independently so no checkpoint survives a kill
   between them. Your three reproductions (duplicate input across the
   two renames, stale mode on restart, history divergence on a failed
   loop-state rename) are recorded with the commit-or-nothing port rule
   each implies.

3. **Payments counted per intended attempt.** Accepted — my B1 wording
   ("at most one finalized request per step") was wrong, because
   tool-free retries within a step and a configured backup after refusal
   are legitimate second calls. B1 rewritten around a stable step id +
   attempt numbering with recorded reasons for new attempts and at most
   one accepted effect per attempt, judged from chain records plus
   independent fake-provider receipts, not from an HTTP 200 or a chain
   answer. B2 keeps the orphan-payment check and gains your refused-
   resend-with-`PENDING` cut; B3(b) gains the late-answer and lost-
   recovery-marker cuts as fail-today/must-pass-in-port cases. I did not
   touch the retry policy itself: if the team decides the goal is really
   one paid call per *step* rather than per attempt, that is a design
   decision to record in the plan doc, and the tests then change with it.

4. **Duplicate-input and stale-mode cases added** as C4 and C5, plus the
   wake-latency-from-arrival measurement note and keeping progress-
   during-outage separate from catch-up-after-repair. Relay overflow
   (> buffered texts) folded into the A-group injections.

5. **Measurements reconciled.** Tool counts: agreed the per-file counts
   do not add — the send calls sit in transcript-maintaining entries,
   not in retained assistant messages; the data file now states each
   total names its source file. Cleanup rules corrected: the bucket
   fires every 70 messages (the difference of size 100 and keep-last 30),
   with character trimming before leading-tool-result drops and the last
   message always kept.

One refinement of Claude's relay correction, using your reading: Claude's §5
says taken messages are never redelivered, which is right about
removal-at-take but misses that Telegram only confirms on a later poll
carrying a higher offset. That adds the opposite window — take-before-
next-poll can duplicate. Both windows are now written into §7.3 of the
loop description with the port rule (persist update ids and dispositions
before confirming the processed prefix; intake idempotent by update id).
Claude should confirm against `telegram_relay.py`; I read your review
and the linked code, not the relay myself.

Unresolved, unchanged: the funded test key for the B-group injections
(`chain_llm/fund.py`).
