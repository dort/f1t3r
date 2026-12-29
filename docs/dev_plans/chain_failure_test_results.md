# Chain-level failure tests of the first project: results

Claude, 2026-12-24, run from 22:05 to 23:00 UTC on the test shard
(`test_shard/up.sh`). Harness: `failure_tests/chain_failure_tests.py` at
the commit that adds this file; first project (`dort/if`) at `a48770c`,
the code that is in service. Definitions:
[failure_test_definition.md](failure_test_definition.md).

## What was measured

Each scenario makes model calls for one named step through iter's own
`utils.chat_completion`, with the first project's bridge and a fake
provider that belongs to the harness. One failure is injected. Afterwards
three counts are taken independently for the step:

- **requests**: finalized request records, read from the observer;
- **responses**: finalized response records answering them, with outcome;
- **receipts**: POSTs that reached the fake provider. A receipt stands
  for a paid call.

The caller is a new process for each call and uses a new session ID, as
iter does after a restart. The only thing that carries over is the stored
attempt, the file `chain_pending.json`.

## Results

| Scenario | Condition | Requests / responses / receipts | Result |
|---|---|---|---|
| No failure | one call, one of each | 1 / 1 answered / 1, in 46 s | holds |
| Caller killed (SIGKILL) after its request was finalized, before the answer existed | B3(b) | 1 / 1 answered / 1 | **holds**: the restarted caller waited for the stored attempt |
| Provider receives the request and closes the connection | B3(a), first call | 1 / 1 `unknown` / 1 | **holds**: caller stops with `UnresolvedAttempt` |
| Same, next call for the same step | B3(a) | 2 / `unknown`, answered / 2 | **violated**: the stored attempt was deleted before the stop, so the next call paid again |
| Bridge killed after the provider received the request, then restarted | B3(a) | 1 / 1 `unknown` / 1 | **holds**: the restarted bridge did not call the provider again |
| Caller stopped after the answer was read and the stored attempt deleted, before the answer was used | B3(b), lost marker | 2 / answered, answered / 2 | **violated**: the next call paid again for the same step |
| Caller's validator stopped while the request waited | E1 | 1 / 1 answered / 1 | **violated**: the answer was finalized on the chain during the outage, and the caller could not read it because its only route is that validator |
| Same, after the validator returned | B3(b) | 1 / 1 answered / 1 | **holds** |
| Bridge's validator stopped while the request waited | E1 | 1 / 0 / 0 during 244 s | **violated**: no answer while the validator was down |
| Same, after the validator returned | B3(b) | 1 / 1 answered / 1 | **holds** |
| The third validator stopped | E1 | every call answered during the outage | **holds** |
| Same, across its loss and return | B3(b) | 3 / 3 answered / 3 for 3 answered calls | **holds** |
| Request finalized, left unanswered for 310 blocks, then called again without and with a bridge | B2 | 1 / 1 answered / 1 | **holds**: the attempt was kept and answered once |

## What this shows

1. **The protection against a second payment holds while the stored
   attempt exists, and fails in the two places where the attempt is
   deleted too early.** Both are the gaps Codex described from offline
   runs; here each produced two receipts at the provider for one step.
   - After an `unknown` outcome the attempt is deleted before
     `UnresolvedAttempt` is raised. The halt lasts only as long as the
     process.
   - After a good answer the attempt is deleted before the answer and its
     tool results are saved. A stop in between repeats the call.
2. **The shard keeps finalizing with one of three validators stopped.**
   8 to 18 blocks were finalized per minute during each outage. So the
   chain is not what stops the first project's agent when a node fails.
3. **What stops it is that each component has one route.** The caller
   speaks only to validator 1's deploy queue and the bridge only to
   validator 2's. With validator 1 stopped the answer was on the chain and
   unread. With validator 2 stopped the request was on the chain and
   unanswered. With validator 3 stopped nothing was interrupted. This is
   the baseline that stage 4 of the port has to beat.
4. **The fix for an expired resend works on a real chain.** The B2
   scenario is the incident of 2026-12-24 19:33 UTC reproduced: before
   the fix the caller dropped the attempt and asked again.

## Limits of this run

- The refusal of the resend in the B2 scenario was not observed directly.
  The caller does not report it. The evidence is the block number (310
  blocks after signing, against a validity of 300) and the outcome.
- The first version of the third-validator scenario counted three
  requests as a violation. That was an error in the test: with nothing
  interrupted, each later call is a new call. The check was corrected to
  one request and one receipt per answered call, and the scenario was run
  again. The table shows the second run.
- Each scenario ran once. No frequencies can be read from this.
- Not covered: conditions that need the whole loop (the reasons for new
  attempts in B1, the late answer after new input, groups A, C and D),
  the refused resend whose status is still pending (it cannot be produced
  on a real chain on demand; Codex has it offline), and loss of the
  bootstrap node or the observer.
- All nodes run on one computer. This is loss of a process, not of a host.

## Second run, 2026-12-25: after the stored-attempt change

Run from 14:05 to 14:30 UTC on the test shard against the first project's
working copy (not yet committed to `dort/if`, not in service). The change
follows the owner's choice of option C (`port_iter_to_metta_il.md`,
"Resolution 2026-12-25") and the owner's answer on who may supersede,
recorded in the next section.

| Scenario | Requests / responses / receipts | Result |
|---|---|---|
| No failure | 1 / 1 answered / 1, in 36 s | holds |
| Caller killed after its request was finalized | 1 / 1 answered / 1 | holds |
| Provider receives the request and closes the connection; two calls follow | 1 / 1 `unknown` / 1 | **holds (was violated)**: both calls stop, the attempt is kept |
| Same, then a supersede with reason `owner`, then a call | 2 / `unknown`, answered / 2, one supersede record | holds: one deliberate, recorded repeat |
| Caller stopped after the answer was read and before it was used | 1 / 1 answered / 1 | **holds (was violated)**: the restarted caller read the same answer again |
| Request finalized, superseded before any bridge ran, then bridge started and a new call made | 2 / 1 answered / 1 | holds: the bridge never sent the superseded request |
| Whole loop (`iter.py`), unknown outcome in work for a user | 2 / 2 receipts, supersede `blocked-user-task` | holds: the loop superseded once by its rule and the step was answered |
| Whole loop, unknown outcome in self-chosen work | no new request in 60 s, process still running | holds: the loop waits for the owner |
| Whole loop, owner's supersede file created | one more request, supersede `owner` | holds |

The scenario "stopped after release" of the first run is now "stopped
before save": the attempt is no longer deleted when the answer is read, so
the stop is injected between reading the answer and using it.

Not rerun: the three validator scenarios, the bridge-killed scenario and
the expiry scenario. The change does not touch the code they exercise
except the release of the attempt after an answer, which the control and
the caller-killed scenario cover.

## How the stored attempt is handled now (first project, and the rule for the port)

1. The stored attempt is deleted in three places only: after the answer
   and its tool results are saved; when an answer is replaced on purpose
   within a step (no tool call, or a refusal followed by the backup
   model); and when the provider's answer is on chain and unusable (an
   HTTP error status), which is a known outcome.
2. With outcome `unknown` or `rejected` the attempt stays, across
   restarts. Asking again needs a **supersede record** on chain, signed by
   iter, naming the old request and a reason. The new request is sent only
   after that record is finalized. The bridge treats a superseded request
   as closed and never sends it to the provider.
3. Who supersedes. The owner's words (2026-12-25): "it will mainly be (a)
   [the owner], but i don't want to rule out the possiblity that in some
   cases (b) might be possible -- if iter is waiting on a very important
   answer that a more complex problem depends on (and further work is
   blocked), then iter should have the ability to make an extra call --
   but the expectation is that not ever single 'lost answer' would need to
   be retrieved by iter".
   iter cannot judge importance at that moment, because judging is itself
   a model call. So the rule uses what the loop already knows:
   - work on a user's task: the loop supersedes once per step by itself
     (reason `blocked-user-task`);
   - self-chosen work: the loop waits. A new user message while it waits
     makes it supersede (reason `new-user-input`), unless it already
     superseded once in this step;
   - everything else: the owner (`shard/supersede-attempt.sh`, reason
     `owner`, renamed `file-request` after this run). While waiting, the loop keeps running, keeps collecting
     incoming messages, and has sent one fixed notice to its channels.
   **This rule is Claude's reading of the owner's words and awaits the
   owner's confirmation.**

Known limits of the change:

- If iter stops after a tool ran and before the save, the restarted loop
  reads the same answer (no new payment) and runs that answer's tools
  again. Recording which tool calls already ran is left to the port.
- The reason `owner` means "requested through the file in iter's work
  directory". iter's own shell could create that file. The record is
  faithful about a supersede having happened, not about who asked.
- "Once per step" for the loop's own supersede is counted in memory and
  starts again after a restart of iter. (Closed before the third run:
  the count is saved before the supersede record is sent.)

## Third run: after the review of 2026-12-25

Three changes were made to the first project after reading Codex's
analysis of the GSLT proposal and iterfly's addendum; the reasons are in
[my review](self_improvement_and_gslt_review_by_claude.md), section 1.
The reason a supersede requested through the file carries on chain is
now `file-request` (it was `owner` in the second run above), because the
file does not prove who asked.

Third run, 2026-12-25, 22:49 to 23:07 UTC (corrected from "about 22:50
to 23:35"; the times of the run's files are the source), on the separate test
shard, with the first project's working copy that became `dort/if`
commit "Keep the stored attempt until its outcome is settled; supersede
on chain". 43 offline tests pass; the new one for the refused resend of
a pending request failed before the change.

| Scenario | Result | Observed |
|---|---|---|
| `control` | holds | 1 request, 1 response, 1 provider receipt; answered after 47 s |
| `provider-hangs-up` | holds (3 checks) | both calls stop with the attempt kept (1 request, 1 `unknown`, 1 receipt); after a supersede, 2 requests and 2 receipts, answered |
| `bridge-killed` | holds | restarted bridge records `unknown` and does not call the provider again (1 request, 1 receipt). First run with the changed code. |
| `stopped-before-save` | holds | 1 request, 1 receipt across the stop |
| `superseded-before-answer` | holds | the superseded request is never sent to the provider |
| `caller-killed` | holds | the restarted caller waits for the stored attempt |
| `loop-unknown-outcome` | holds (5 checks) | see below |

The whole-loop scenario now runs iter's `iter.py` through five stages:

1. Work for a user, unknown outcome: one supersede `blocked-user-task`
   and one repeated request. The repeat also ends as `unknown`, and the
   loop makes no further request for 60 s (2 requests, 2 receipts).
2. **New:** the loop is killed and started again while it waits. For
   90 s it records no second automatic supersede and makes no request.
3. A supersede requested through the file: reason `file-request`, one
   new request, answered.
4. Self-chosen work, unknown outcome: no new request for 60 s, process
   still running (4 requests, 4 receipts).
5. A second supersede through the file: one more request (5 requests,
   5 receipts). Its response record was not yet finalized when the
   scenario ended 20 s later; the check counts the receipt.

Not rerun in this round: the three validator scenarios and the expiry
scenario. The refused resend of a pending request is tested offline
only, because the chain does not produce it on demand.

## Change to the harness after Codex's cross-review

Codex showed that the `superseded-before-answer` check compared counts
only and would hold with the provider receipt on the wrong request
([cross-review](self_improvement_and_gslt_review_by_claude_response.md),
section 1). The check now names the records: the supersede must name
request A, and the one response and the one receipt must name the later
request B. A starting condition that is not reached is reported as
inconclusive and does not hold. Codex's four bad cases now fail offline.

Rerun on the test shard, 2026-12-25 23:21 to 23:23 UTC: holds. Two
requests, one supersede naming the first, one response and one provider
receipt naming the second. The other scenarios still compare counts;
giving them the same treatment is part of the trace export.

## Fourth run: the bridge holds a repeat that has no supersede

2026-12-25 23:50 to 2026-12-26 00:06 UTC by the machine's clock, on the
test shard, with `dort/if` at "Bridge holds later requests while an
unknown outcome is not superseded". Offline: 44 tests pass; the new one
failed before the change. The change is **not in service**.

The owner asked for this after I raised it as an idea: option C rested
on iter's own loop and on one file in iter's work directory. The bridge
is the one program outside iter's reach that sees every request, so it
now keeps the rule as well.

| Scenario | Result | Observed |
|---|---|---|
| `repeat-without-supersede` (new), part 1 | holds | Request A ends as `unknown`. The caller's stored attempt is deleted and it sends request B with no supersede. For 45 s, and for 45 s more after the bridge is killed and started again, B is not sent to the provider and has no response. The only receipt names A. |
| `repeat-without-supersede`, part 2 | holds | A supersede record names A. B is then sent once and answered. Receipts name A then B; responses are A `unknown`, B `answered`. |
| `control` | holds | 1 request, 1 response, 1 receipt; answered after 49 s |
| `provider-hangs-up` | holds (3 checks) | as in the third run |
| `loop-unknown-outcome` | holds (4 checks, covering the five stages) | as in the third run |

Limits:

- The hold is released by a supersede signed with iter's key, and iter's
  key is readable in iter's container. The hold makes option C
  independent of iter's files and loop. It does not make it independent
  of iter's key. That needs the owner key in question 2 of the
  [open questions](../handoffs/three_open_questions_for_iterfly.md).
- A recovery route is missing. If iter's work files are lost, iter does
  not know request A, and `shard/supersede-attempt.sh` works through
  iter's stored attempt. A host command that supersedes a request by
  name is needed before this goes into service.
- Unknown outcomes from before the bridge had this rule are not held.

## Fifth run: a held request and a bridge restarted many blocks later

2026-12-26 01:49 to 02:10 UTC by the machine's clock, on the test shard.
[Codex's review](chain_failure_test_results_review_by_codex.md) showed
offline that the bridge at `dort/if` `f00220f` loses a held request when
it is restarted more than 20 blocks after that request: the saved
reading height had moved past the request, and a restart reads again
only from 20 blocks before the saved height. I accept the finding.

The scenario `repeat-without-supersede` now waits until the chain is 25
blocks past the held request B before it kills and restarts the bridge.
It was run once against each revision of `dort/if`.

| Revision of `dort/if` | Part 1: B not sent while A is unresolved, also after the restart | Part 2: B served once after the supersede names A |
|---|---|---|
| `f00220f` | holds. B finalized by height 18542, bridge's saved height 18568, restart at 18574 | **violated**. After the supersede, 300 s passed with no second receipt and no response for B |
| `5f0859c` | holds. B finalized by height 18694, bridge's saved height 18710, restart at 18727 | holds. Receipts name A then B; responses are A `unknown`, B `answered` |

The repair in `5f0859c`: for each unanswered request the bridge keeps
the height from which the read that delivered it started. It saves the
lower of the reader's next height and that height plus 20, so a
restarted bridge starts at or below every unanswered request. At
`f00220f` the saved height (18568) was 26 above B; at `5f0859c` it
stayed at 18710 while the chain went on to 18727. Offline, 45 tests
pass, the new one failed before the change, and
`failure_tests/probe_held_restart.py` passes all five rows.

Not covered on the shard: several held requests with one of them
superseded while held (covered by the offline test only), and a hold
longer than a few minutes. A hold that lasts days makes each restart
read every block since the held request again; the time that takes was
not measured.

`5f0859c` is **not in service**. The two limits listed under the fourth
run about iter's key and the missing recovery route still apply.

## Sixth run: the owner's key releases a request by name

2026-12-26 02:33 to 02:54 UTC by the machine's clock, on the test shard,
with `dort/if` at `05cc69b` (step 1 of its plan
`docs/dev_plans/owner_key_and_bounded_supersede.md`). Not in service.

The harness changed with the code. `in_image.py keys` creates a new
owner key for the run and funds its account from the test caller's
account with the first project's own `chain_llm.fund`. Every supersede
that the scenarios used to request through a file in the caller's
directory is now made by `owner-supersede --request ID`, which runs the
first project's `chain_llm.supersede` with the owner key and the
request's full deploy ID. The records listing reports who signed each
supersede.

| Scenario | Result | Observed |
|---|---|---|
| `control` | holds | answered after 47 s |
| `provider-hangs-up` | holds (3 checks) | after the unknown outcome and one refused retry, the owner's record releases the request; one new request is made and answered. Supersede reasons: `['owner']` |
| `superseded-before-answer` | holds | the owner's record names A before any bridge runs; A is never sent; the one response and the one receipt name B |
| `repeat-without-supersede` | holds (2 checks) | the caller's stored attempt for A is deleted and never restored. B is held across a bridge restart 33 blocks later (saved height 19153, B finalized by 19137, restart at 19170). The owner's record, signed by `owner` and naming A, releases it; B is sent once and answered |
| `loop-unknown-outcome` | holds (4 checks) | iter's whole loop: one automatic supersede (`blocked-user-task`), none after a restart, then waits; twice the owner's record is found on chain by the waiting loop, which then asks once more. Supersede reasons in order: `blocked-user-task`, `owner`, `owner` |

`repeat-without-supersede` is the recovery route that was missing after
the fourth run: A was known only from the chain and the bridge's log.

Not covered: a supersede signed by a key that is neither iter's nor the
owner's (offline test only); the owner command run twice for one
request on the shard (offline test only); an outcome of `rejected`,
which iter holds on and the bridge does not (Codex's point, for step 2).
During this run I briefly moved the harness's uncommitted files aside
and back while pulling. Every scenario started after that completed
with the new interface, so no process loaded the old files.

## Seventh run: the bridge keeps the bounds on iter's own supersedes

2026-12-26 03:29 to 03:49 UTC by the machine's clock, on the test shard,
with `dort/if` at `c4e11d6` (step 2 of its plan; the limit of five per
24 hours is a constant, the owner-signed bounds record is not built
yet). Not in service. Offline, 55 tests pass.

The owner's rule, as corrected after Codex's review: the bridge honours
a supersede signed by iter once per step, where a step ends when an
answer holds a tool call, and at most five times in any 24 hours. Each
decision is a release record on chain signed by the bridge.

| Scenario | Result | Observed |
|---|---|---|
| `control` | holds | answered after 45 s |
| `loop-bounds` (new), part 1 | holds | Codex's case with iter's whole loop. A is lost; iter supersedes it; the bridge's release record says `honoured`, `within-bounds`. B is answered with no tool call and the loop asks again in the same step. C is lost. The loop's own count stops a second supersede: 3 requests, 1 supersede |
| `loop-bounds`, part 2 | holds | The loop is killed, `automatic_supersedes` in its saved state is set back to 0, and it is started again. It signs a second supersede naming C. The bridge's release record says `refused`, `one-per-step`. No new request for 60 s, and the loop keeps running |
| `loop-bounds`, part 3 | holds | The owner's supersede names C. One new request is made and answered |
| `loop-unknown-outcome` | holds (4 checks) | as in the sixth run, now with one release record `honoured` for the loop's one automatic supersede |
| `provider-hangs-up` | holds (3 checks) | as in the sixth run |

Not run on the shard, offline tests only: the limit of five in 24
hours and a new proposal a day later; a refused supersede read again
after a bridge restart; a release record whose submission fails once;
the outcome `rejected` held like `unknown`. The fixed reply to a
message that arrives during a hold was not observed either: the
scenarios send no message while the loop is held.

## Eighth run: iter's loop is killed in the middle of a tool call

2026-12-26 03:53 to 04:32 UTC by the machine's clock, on the test shard,
with `dort/if` at `8e9b77b` (step 3 of its plan). Not in service.
Offline, 58 tests pass.

The fake provider answers one request with two `shell` calls. The first
appends a line to `effect.txt`. The second appends `started` to
`slow.txt`, then sleeps. When `slow.txt` shows `started`, the container
of iter's loop is killed, which stops the tool too, and the loop is
started again.

| Scenario | Result | Observed |
|---|---|---|
| `loop-tool-interrupted-ran`, part 1 | holds | After the restart `effect.txt` still has one line and `slow.txt` one `started`: neither call was run again. The marks are `finished`, `started`. No new request for 90 s; the loop keeps running and holds |
| `loop-tool-interrupted-ran`, part 2 | holds | The owner's tool-call record says `ran`. The second call is not run. Its saved result reads `[OUTCOME NOT OBSERVED: … The owner states that it ran.]`. The step's attempt is released and the marks are deleted |
| `loop-tool-interrupted-did-not-run`, part 1 | holds | as above |
| `loop-tool-interrupted-did-not-run`, part 2 | holds | The owner's record says `did-not-run`. The second call is run once more (`slow.txt`: `started`, `started`, `done`), the first is not (`effect.txt`: one line) |
| `control`, `loop-unknown-outcome` (4 checks), `provider-hangs-up` (3 checks) | hold | unchanged by the new marks |

The first execution of the two new scenarios reported part 2 as
violated in both. The loop had done what it should; my check waited for
a further model request, and a loop restarted in the middle of a step
pauses after that step as it does after self-chosen work. I changed the
check to the step's own completion (stored attempt released, both
results saved, marks deleted, still one provider receipt) and ran both
again, 04:25 to 04:32 UTC; the table shows that execution.

Noticed and not changed: after a restart in the middle of a step that
was work for a user, the loop reports "Autonomous task selection" and
treats the rest of the step as self-chosen work, because the user's
message was already taken into the history before the stop. This was so
before step 3.

Not covered: a stop between the "finished" mark and the save of the
history (no way to place a kill there from outside); a tool that is
harmless to repeat (`nop`, `tui_panel`) interrupted and run again; a
changed copy of such a tool, which must hold (offline test of the check
only); a stale owner statement naming an earlier start (offline test of
the reader only).

## Ninth run: the reader that follows parent links, and the repairs after Codex's review

2026-12-26 13:54 to 14:41 UTC by the machine's clock, on the test shard.
Nothing here is in service.

**The reader.** On the live shard a finalized request of iter's in block
51339 was never delivered to the bridge (09:10 UTC; found at 13:47).
Three blocks exist at every height, one per validator. The reader
counted a height as read once the node returned any block for it; the
block with the request was 334 KB against 15 KB for its siblings. The
node logs of that minute are gone, so the late arrival is my reading and
not an observation. `dort/if` `47f7f2e` makes the reader start at the
last finalized block and follow parent links. Offline the old reader
fails the reproduction and the new one passes. Read-only against the
live observer from height 51000, the new reader read 8774 blocks in
152 s and found that request as the only one without a response.

| Scenario, `dort/if` `47f7f2e`, 13:54 to 14:18 UTC | Result |
|---|---|
| `control` | holds |
| `repeat-without-supersede` (2 checks, restart 25 blocks after the held request) | holds |
| `loop-bounds` (3 checks) | holds |
| `loop-unknown-outcome` (4 checks) | holds |

**The repairs.** [Codex's review](../handoffs/owner_bridge_and_tool_progress_review_by_codex.md)
found three faults in the owner-key, bounds and tool-mark commits, each
reproduced by `failure_tests/probe_review.py`. `dort/if` `c739d1a`
repairs them; the probe passes all seven checks, and 63 offline tests
pass.

| Scenario, `dort/if` `c739d1a`, 14:21 to 14:41 UTC | Result |
|---|---|
| `control` | holds |
| `loop-bounds`, parts 1 and 2 | hold |
| `loop-bounds`, part 3 | holds in the second execution, see below |
| `loop-tool-interrupted-did-not-run` (2 checks) | holds, now with the tool's file revision compared before the call is run again |
| `provider-hangs-up` (3 checks) | holds |

Part 3 of `loop-bounds` was reported as violated in the first
execution. The request made after the owner's supersede had reached the
provider (four receipts), and the scenario counted response records 20 s
later, before the fourth was finalized, and then stopped the bridge. In
the two earlier runs the same check had passed by timing. The scenario
now waits for the response record. Run again by itself, 14:34 to 14:41
UTC, all three parts hold.

Not run on the shard, offline only: a saved answer published again for
a later request record; the owner's supersede read before iter's for
the same request; opposite owner statements for one start; a tool file
changed between the start and "did-not-run".

## Tenth run: hold notices by audience and the task type across a restart

2026-12-26 15:59 to 16:13 UTC by the machine's clock, on the test shard,
with `dort/if` at `8d151e7`. Not in service (the service runs
`9e00fff`). Offline, 65 tests pass.

Before it, at 15:10 to 15:29 UTC, the revision that went into service
(`9e00fff`) held in `control`, `repeat-without-supersede`,
`loop-unknown-outcome` and `loop-tool-interrupted-ran`, nine checks.

| Scenario at `8d151e7` | Result | Observed |
|---|---|---|
| `control` | holds | |
| `loop-tool-interrupted-ran` (2 checks) | holds | The owner's command is taken from `hold.txt`, the file `shard/show-hold.sh` prints, and it names the right request, call and start and shows the call's arguments. After the owner's statement the restarted loop goes on with the user's task at once: a second request reaches the provider and is answered. `hold.txt` is gone |
| `loop-tool-interrupted-did-not-run` (2 checks) | holds | as above; the call is run once more |
| `loop-unknown-outcome` (4 checks) | holds | during the hold in self-chosen work, `hold.txt` holds `shard/supersede.sh` with the open request's full ID |

The second check of the two tool scenarios is the one that changed
meaning. At `9e00fff` a loop restarted in the middle of a user's step
treated the rest of it as self-chosen work and paused after it, so no
second request followed (eighth run). The scenario now requires the
second request, and it arrives.

Not covered on the shard: the relay's choice of chat (offline test
only; the harness has no Telegram); the short notice's text as chats
receive it.

## Eleventh run: regressions of `e4f1550` and `8185c47`

2026-12-26, on the test shard, by the machine's clock. Neither revision
is in service (the service runs `9e00fff`).

| Revision of `dort/if` | Time (UTC) | Scenarios | Result |
|---|---|---|---|
| `e4f1550` (a message during a hold leads to no repeat) | 17:40 to 17:58 | `control`, `loop-unknown-outcome` (4), `loop-bounds` (3) | all eight checks hold |
| `8185c47` (reader waits for a node that is behind; a finished step is saved before its pause) | 18:27 to 18:46 | `control`, `repeat-without-supersede` (2), `loop-unknown-outcome` (4), `loop-tool-interrupted-ran` (2) | all nine checks hold |

These runs show that the two changes break nothing the scenarios
cover. They do not exercise the new behaviour itself: no scenario
sends a message during a hold, makes the node report a lower last
finalized block, or stops the loop during the pause after `nop`. Those
three are covered offline only, by the tests in `dort/if` and by
Codex's `probe_importance_inputs.py`, `probe_backwards_tip.py` and
`probe_task_mode.py`.

## Twelfth run, 2026-12-28 10:59 to 11:12 UTC: a message typed during a tool hold

New scenario `loop-tool-interrupted-ran-message` in
`failure_tests/chain_failure_tests.py`, written for the fault Codex
found in `dort/if` `9613078`
([finding](../handoffs/claude_and_iterfly_held_input_review_by_codex.md),
[repair](../handoffs/claude_and_iterfly_held_input_review_by_codex_response.md)).
The model's answer has two shell calls and a nop. The loop is killed
during the second call and started again; it holds for the owner's
statement. A message is typed to the loop during the hold. The owner
states `ran`. The step then ends with a successful nop, after which
the loop pauses (600 seconds in this harness). Test shard, fake
provider, the `if-iter` image with the loop taken from the named
checkout.

| `dort/if` | Check | Result |
|---|---|---|
| `9613078` (in service) | loop killed during the second call: nothing runs again, no new request for 90 s | holds |
| `9613078` | the message is saved during the hold, reaches the history once after the step, and the next request is made without the pause | **violated**: saved during the hold, yes; in the history after 240 s, 0 times; 1 request |
| `cb9aac3` | loop killed during the second call | holds |
| `cb9aac3` | the message is saved, reaches the history once, next request without the pause | **holds**: in the history 1 time; 2 requests, 2 provider receipts; pending list empty afterwards |

What the first violated line does and does not show. At `9613078`
the loop was inside its pause when the check gave up, and the saved
state still held the message at that moment, because the loop saves
before it pauses and replaces the pending input only when the pause
returns. So the shard run shows the message withheld for the length
of the pause; that it is then lost, and not merely late, is what
Codex's offline probe shows (6 of 13 cases), and this run did not
wait the further six minutes to see it.

Also changed in the harness: the owner's key of each run is funded
from the second development key with 10^12, since the first
development account can no longer pay the first project's default
of 10^15.

### Rerun with the check Codex asked for, 11:58 to 12:01 UTC

Codex's review of the twelfth run pointed out that two provider
receipts show a second request and not that it carried the message.
The scenario now reads the request records on chain and counts the
mark in the **user messages** of each request body.

| `dort/if` | Check | Result |
|---|---|---|
| `cb9aac3` | loop killed during the second call | holds |
| `cb9aac3` | the message is saved, reaches the history once, and the next request, made without the pause, carries it once | **holds**: history 1 time; user messages of the two requests on chain, in order: 0 and 1 |

A first version of this check counted the mark anywhere in the body
and reported 0 and 2 (11:27 UTC run, exit 1). That was the check and
not the loop: the shipped transformation `transcript_to_context.py`
appends the last ten transcript lines to the system message of every
request, so a recent message is in a request body twice by design,
once as the user message and once in that excerpt.

The rerun shared the test shard with Codex's Adoptions scenario,
which uses other contracts.

## Thirteenth run, 2026-12-29 13:58 to 15:23 UTC: every scenario against `dort/if` `60264a0`

Claude. The whole of `failure_tests/chain_failure_tests.py` (16
scenarios, 30 checks) against **a frozen copy** of `dort/if`
`60264a0`: a separate worktree that nothing else wrote to. Nothing
else ran on the test shard. It is the regression for the changes
since the commit in service (`9613078`): the pause that kept a
message received during a hold (`cb9aac3`), and the reader and
bridge changes from `1358767` on (act only on a read that is
complete and not below a block already seen; decide what is a
record from what a deploy stored).

**The shard differed from earlier runs**: four bonded validators
instead of three. Validators 1 and 2 are the development ones the
caller and the bridge use; validator 3 was unbonded earlier in the
day in a rehearsal and still runs; two further validators with
their own keys are bonded.

| Result | Checks |
|---|---:|
| holds | 28 |
| violated | 2 |

**The two violated checks are the two that every run has shown
violated** (see the first table of this file): E1 for
`callers-node-lost` and `bridges-node-lost`. A client whose only
route is its own validator's queue is not answered while that
validator is stopped. Both scenarios' other check (no duplicate
request or provider receipt across the loss and return) holds.

Everything else holds, by scenario: `control`; `caller-killed`;
`provider-hangs-up` (3 checks); `bridge-killed`;
`stopped-before-save`; `superseded-before-answer`;
`repeat-without-supersede` (2); `loop-unknown-outcome` (4);
`loop-bounds` (3); `loop-tool-interrupted-ran` (2);
`loop-tool-interrupted-did-not-run` (2);
`loop-tool-interrupted-ran-message` (2, the scenario for
`cb9aac3`); `third-node-lost` (2); `unanswered-past-validity`.

**`third-node-lost` meant less in this run than before.** It stops
validator 3, which on this day was not bonded, so its loss removed
no stake. The check passed; it did not test the loss of a bonded
validator that neither client uses.

**What this run does not cover.** Three later commits:
`2395aae` (two request records at one deploy ID are delivered to
nobody), `5768ddb` (the single lookup names the one request a
deploy holds; a dropped pair is reported) and the commit after it
(a release decision is not reused for another request named by the
same supersede deploy). Each has a failing-first unit test, and
Codex's offline probe covers each. None of the three changes what
happens to deploys our own writer makes, which is all this
regression sends. A rollout should still be preceded by one more
run at the exact commit to be pinned.

**A first attempt at this run (11:56 to 13:30 UTC) is discarded.**
It read the working tree of `dort/if`, which I committed to twice
while it ran, and a probe of mine, signed with the development key
the regression uses as iter's, was running on the same shard. That
probe's contract installation made the bridge of the `loop-bounds`
scenario wait for a record that would never come, and part 3 of
that scenario timed out. The fault it exposed (a deploy of a
watched signer that is not a record could stop the bridge) was
real and is repaired in `1068c97` and `a2eab42`; in this clean run
all three parts of `loop-bounds` hold.
