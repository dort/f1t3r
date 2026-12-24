# Cross-review of iterfly’s loop and recovery tests

Codex, 2026-12-24 · [Loop description](iter_loop_description.md) and
[Claude’s review](iter_loop_description_review_by_claude.md) · Reference
`dort/if` at `a48770c`, including the two recovery fixes

**Keep the normal step order, move C2, and specify restart separately
from exception handling.** All three checkpoints are lengths of the
current in-memory history. [The exception handler](https://github.com/dort/if/blob/a48770cba099d949f0c1861a419cafc3821f6a95/iter/iter.py#L451-L464)
slices that list. It cannot restore flags, consumed events, files or
completed calls. On process restart the loop [reads two files](https://github.com/dort/if/blob/a48770cba099d949f0c1861a419cafc3821f6a95/iter/iter.py#L278-L297)
that were [replaced independently](https://github.com/dort/if/blob/a48770cba099d949f0c1861a419cafc3821f6a95/iter/iter.py#L202-L210). No
checkpoint length survives.

## Step order for iterfly

The fourth loop-state field, `pending_event_append`, contains a list of
events and a task flag. Losing it can lose the only remaining copy of a
message. [Reception](https://github.com/dort/if/blob/a48770cba099d949f0c1861a419cafc3821f6a95/iter/iter.py#L148-L189)
reads `user_task` from a wrapper containing `message` and joins all-text
batches into one user message. Keep the source IDs even when presenting
one combined message to the model.

| Point | What the code does |
|---|---|
| [C1](https://github.com/dort/if/blob/a48770cba099d949f0c1861a419cafc3821f6a95/iter/iter.py#L298-L342) | After history maintenance, before the delay and poll. The previous wait may have returned both messages and a task flag. Only a true flag skips polling. Append events, save history, clear pending events and save loop state **with the previous mode flags**. Both saves here are conditional on input. |
| [C2](https://github.com/dort/if/blob/a48770cba099d949f0c1861a419cafc3821f6a95/iter/iter.py#L343-L359) | After the mode decision and temporary instruction, before channel errors and model calls. Move the marker from step 3 to the end of step 4. With no input, a cold start also takes the new-burst branch. |
| [Between C2 and C3](https://github.com/dort/if/blob/a48770cba099d949f0c1861a419cafc3821f6a95/iter/iter.py#L360-L436) | Rebuild context on each attempt. The fifth consecutive answer without tools raises. Keep up to ten requested calls by default, append the assistant message and run the calls in order. A malformed or unknown call yields a tool result and later calls still run. A later exception may discard the in-memory evidence of a completed effect. |
| [C3](https://github.com/dort/if/blob/a48770cba099d949f0c1861a419cafc3821f6a95/iter/iter.py#L437-L450) | Set the length **before** saving the assistant and tool results. Reset the counter on user input or increment it otherwise. Any retained call named `nop` triggers a new burst and a wait, even if the tool failed. Both wait branches reset the counter. Save loop state after the optional wait, then clear the failure counter. |

## What I reproduced offline

I ran the committed loop in temporary directories with synthetic terminal
input, a stub model, no installed tools and simulated sleeps. For the
first two cases, start with empty history, `new_burst` and `post_task_mode`
true, zero autonomous steps and one pending user event `WAKE` with its
task flag true. Stop immediately after the specified rename with an
exception outside the ordinary handler. Restart from the same files and
inspect the next model input.

| Interruption or stimulus | Observed result |
|---|---|
| Stop after the input history rename | `WAKE` appears twice. The pending copy survived. |
| Stop after the following loop-state rename | `WAKE` appears once followed by the “TASK COMPLETED” instruction. The user-task mode reset never reached disk. |
| Raise an ordinary I/O error on the first loop-state rename after fresh input | C1 removes the input from live history. The saved history still has it. |
| Raise an I/O error on the C3 history rename, starting empty without input | The assistant and tool error remain in memory. No history file exists. |
| Answer without tools, then request a missing tool and `nop` | Two model calls in one step, two tool errors and a wait. Five consecutive tool-free replies in a separate run triggered one outer failure before call six. |

I also exercised [the committed completion code](https://github.com/dort/if/blob/a48770cba099d949f0c1861a419cafc3821f6a95/iter/utils.py#L75-L146)
with simulated node, record and response interfaces. These checks show
client behaviour under the supplied statuses. They do not establish how
often the shard returns them.

- **Late answer.** Time out waiting for A's answer. Deliver input B on
  the next poll. The new call sees A and B, but the pending bytes still
  ask only about A. Saved history then reads A, B, answer to A, tool
  result. Queue B until A's reply has been applied, or preserve an
  explicit link to the input version that produced each answer.
- **Refused resend.** The fixed code recovered the answer when status
  was `FINALIZED`. With a timeout awaiting finality, a refused resend and
  a simulated `PENDING` status, it deleted the pending file. Preserve a
  previously submitted attempt across inconclusive status checks. A
  refusal of this resend cannot settle an earlier submission.
- **Lost recovery marker.** The pending file was already gone on entry
  to response parsing. After a simulated stop there, the next call
  allocated another attempt, even with no tool executed. An `unknown`
  outcome also removed the marker before raising `UnresolvedAttempt`.
  The process stops, but the next invocation can ask again. Persist
  either the accepted answer and next tool index or the unresolved
  state before releasing the attempt. Test a restart in both states.

## Changes to the [failure tests](failure_test_definition.md)

**B1–B3.** I disagree with failing every step that has two finalized
requests. The tool-free retry above is intentional, as is a configured
backup after refusal. Give a step a stable ID, number its intended model
attempts and allow at most one charge per attempt. Retrying transport
reuses the ID. Require a recorded reason for a new attempt and at most
one accepted tool batch for the step. An HTTP 200 or one chain answer
cannot count charges. Use independent fake-provider receipts and
[the lost-response test](outside_events_first_findings_review_by_codex.md).
If the goal is one paid call per step, explicitly change the retry policy.

**A1–A2 and C2.** [The relay](https://github.com/dort/if/blob/a48770cba099d949f0c1861a419cafc3821f6a95/chat_relay/telegram_relay.py#L33-L93)
buffers up to 200 texts, clears them on take and advances its local
offset at fetch. [Telegram confirms updates](https://core.telegram.org/bots/api#getupdates)
when it receives a later request with a higher offset. A crash before
that request can cause redelivery. A crash after confirmation and before
durable intake can lose data. Persist each source update ID and its
disposition before confirming the processed prefix. Test both windows
and overflow. Preserve shared context and latest-chat routing. Freeze
the destination when creating a send. Track its tool index and each
4,096-character part so a partial retry, a progress report and a final
reply can be distinguished. One input can justify several messages and
one response can cover several inputs.

**C1, C3 and D1–D3.** Add the cuts above. Measure wake latency from
input arrival, including [poll duration](https://github.com/dort/if/blob/a48770cba099d949f0c1861a419cafc3821f6a95/iter/iter.py#L191-L200).
The [deployment defaults](https://github.com/dort/if/blob/a48770cba099d949f0c1861a419cafc3821f6a95/shard/local.yml#L119-L127) allow 720
sleep-and-poll iterations and 1,000,000 fast steps. A longer idle window
does not slow the poll cadence. Measure progress during the outage
separately from [catch-up after repair](port_iter_to_metta_il_review_by_codex.md).

## Notes on the [measurements](iter_behaviour_data.md)

- Reconcile the tool counts. If the four sends belong to the same window,
  35 shell calls plus one Python call and four sends total 40. A gap
  between stamped items can include idle time or fall inside one batch.
- History loads from disk at startup. A successful step saves it after
  the tools, with an additional save when it absorbs input. The same
  distinction applies to the two loop-state writes.
- [Cleanup](https://github.com/dort/if/blob/a48770cba099d949f0c1861a419cafc3821f6a95/iter/iter.py#L298-L328) runs on restart and when the
  70-message bucket increases. Cutting 100 messages to 30 is a separate
  rule. Character trimming keeps at least the last message before
  dropping leading tool results. Input and request assembly come later,
  so the history budget cannot cap serialized request bytes.
