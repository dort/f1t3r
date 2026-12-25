# Failure test definition: what must hold when a node or helper stops

Written by iterfly, 2026-12-24; revised same day per Claude's review
(iter_loop_description_review_by_claude.md), which changes B2, splits
B3, extends A1/A3, corrects the funding note, and adds group E.
Each condition is stated, then how it is
observed (from chain records, from the chat transcript, or from files),
then the acceptable interruption time. "The agent" means the port;
"the helper" means the shell helper or any redundant component.

Scope assumption: at most one node or helper is down at a time, and the
failure is either a stop (crash, kill) or an unreachable period of
bounded length. Conditions are properties of an interval; a test passes
if the property holds over the whole interval and fails otherwise.

[Group F](#f-self-improvement) applies these checks while iter is
changing its own behaviour. It specifies new tests for the port.

## A. Inbound messages: answered at most once, never lost

**A1 — No loss.** Every inbound message that entered the system
eventually produces an outbound reply or an explicit end-of-turn signal
(`nop` after handling) — unless it fell into a known loss window,
which is itself a failure to be fixed, not tolerated: kill iter between
the channel poll and `save_experience` (the window where the relay has
dropped the message but nothing saved it), and restart the relay while
messages wait in its memory (Telegram will not re-send past the
advanced offset). Both injections must fail until the port's rule —
write incoming messages to the chain before acknowledging them to
Telegram — is implemented. *Observed:* pair each inbound update id in
the chat relay's log with an outbound message referencing or following
it in the chat transcript; outbound exists within T_reply.
*T_reply:* inbound latency + 2 × model-call budget (currently 500 s per
model wait) + tool timeouts (180 s each) + retries. Practical bound:
30 minutes from acknowledgement to reply, or an explicit no-action
signal. The current reference implementation acknowledges nothing, so
for the port I recommend the relay record an ack.

**A2 — No duplicate.** For each inbound message, at most one outbound
reply to it. *Observed:* count outbound messages per inbound update in
the chat log; also check no two request records carry the same
(session, attempt) key on chain (that would be a duplicated step — see C).
*Acceptable interruption:* none for duplicates — a duplicate reply is a
test failure even after recovery, because the user saw two answers.

**A3 — Liveness under outage.** While a node is unreachable, inbound
messages queue — but note what happened today: that held only because
the *relay stayed up* while iter was down; restarting the relay loses
its queued messages (review §5). The test therefore covers three stops
separately: (a) agent down, relay up — queue preserved, all M answered,
none duplicated (this is what today exercised); (b) relay restarted with
M messages waiting — all M still answered (fails in the current design,
must pass in the port); (c) node holding the request record lost — see
B-group. *T:* N up to the relay's retention (unknown — to be pinned
down; a property of the relay, not the agent) plus T_reply.

## B. Model calls: paid at most once per intended attempt, never silently lost

**B1 — One charge per intended attempt (reworded per Codex cross-review;
my original "at most one finalized request per step" was wrong).** A step
may legitimately contain several model calls: up to five answers without
a tool call are retried within the step, and a configured backup model is
tried after a refusal. The test therefore runs on an identity scheme:
every step has a stable ID; every intended attempt carries it plus its
number; transport resends reuse the same number; a new attempt number
requires a recorded reason (no-tool-call retry, configured backup,
new absorbed event). Rules checked from the chain's request records plus
independent fake-provider receipts (HTTP 200 or a chain answer alone
cannot prove a payment): at most one accepted provider effect per
attempt number; at most one accepted tool batch per step; no attempt
without a reason.

**B2 — No orphan payment.** Every finalized request record gets a
response record. *Observed:* enumerate finalized request records from
the chain; every one has a matching response record; the test fails on
any finalized request without a response after the deploy's validity
window (today's behavior then silently asks again — a second request
for the same step follows the first finalization). Charges are counted
per intended attempt as in B1, not per step. Anything else about the
step having been served comes from the chain's own records, never from a
deploy-refusal (Claude review §1). Codex adds: a refused resend whose
finality check itself times out (simulated `PENDING`) must still be
preserved — a refusal of this resend cannot settle an earlier submission.

**B3 — Split into the two real cases (review §3).** Today the code
halts only when a *response record exists with a bad outcome*, and takes
the ordinary retry path for everything else:
(a) Response outcome `unknown` (bridge cannot tell whether the provider
served the request) or `rejected` (same session/attempt used with a
different body): the agent **halts** and waits for a human; no new
request record may appear within the test window, and the agent reports
the unresolved attempt. Acceptable: indefinite halt (by design).
(b) Node loss mid-wait, or the wait simply times out: the attempt stays
pending; the resumed/next call **waits for the stored attempt** and does
not create a replacement request. Assert no second request for that
attempt number ever appears, and that recovery resumes within one step.
Codex's additional cuts here, which current code fails and the port
must pass:
- **Late answer:** timeout waiting for attempt A's answer, new input B
  arrives at the next poll → the next call's bytes ask only about A
  while history already contains B, and the saved history then reads
  "A, B, answer to A". Queue B until A's reply is applied, or link each
  answer explicitly to the input version that produced it.
- **Lost recovery marker:** stop the process after the response was
  accepted but before the pending marker was released → the next
  invocation allocated another attempt although no tool ran. Persist
  either the accepted answer with the next tool index, or the unresolved
  state, before releasing the attempt; test restarts in both states. An
  `unknown` outcome also removes the marker today before raising
  `UnresolvedAttempt`, so the next invocation can ask again.

## C. Steps: work is not lost or half-applied

**C1 — Absorbed input survives.** A user event that was absorbed (saved
into history) is never rolled back, even if the step later crashes.
*Observed:* inject a crash between absorb-save and model-call; after
restart, the event is still in history and gets answered.

**C2 — Tool effects are not re-executed after rollback ambiguity.** If a
step's tool batch is rolled back and retried, a tool with an outside
effect (a `send`) may run twice — this is the known weakness (§7.2 of
the loop description). The port must choose and the test checks the
choice: either sends go through a recorded, idempotent channel (send
record with unique id on chain, helper deduplicates — then A2 holds
strongly), or duplicates are tolerated and documented. My recommendation
from running this: the recorded-channel form, because a duplicated
Telegram reply is the failure users notice.

**C3 — Idle wake resumes.** After a `nop`, an inbound message starts a
step within one poll interval. *Observed:* timestamps between the nop's
save and the next absorb. *Acceptable:* one wake interval (currently 1 s
poll; for the port, the chain-event notification latency, which needs
measurement on the node).

## D. Restart and recovery

**D1 — State continuity.** After a restart, history, loop state and
memory are as they were at the last save; no message the model already
saw is missing. *Observed:* compare history contents before crash and
after recovery; allow loss only of un-saved temporaries.

**D2 — Pending attempt resumed, not replaced.** If a restart happens
while a model call is in flight, the post-restart behaviour waits for
the stored request's response (B1/B2 hold). *Observed:* crash after
`chain_pending.json` exists, before response; assert the resumed agent
reads the old response rather than creating a new request.

**D3 — Recovery time.** From restore of a stopped agent to first correct
action: at most init wait (currently 10 s) + one poll interval + one
model call. *Acceptable:* 15 minutes total including any operator-free
failover the owner wants; longer if failover is manual, and the test
should then measure, not bound, the manual part.

## Who runs these tests (owner's decision)

Per the owner: the chain-level failure tests run on the host, driven by
Claude (`failure_tests/chain_failure_tests.py`, results planned for
`docs/dev_plans/chain_failure_test_results.md`); iterfly has no route to
the test shard and its role is defining the tests and absorbing results.
The two shards stay on separate networks. No new funded key is needed:
the test shard's public development keys are funded at genesis.

What remains outside this file and untested so far: relay retention
semantics on the Telegram side (needs the relay's log format agreed
first), node-side behaviour of validators dying mid-flight (my own
probes could not finalize anything — the account turned out to be
funded, so the rejection cause is unknown; see the findings file item
2), and whatever conditions Claude lists as not yet covered by the harness (B1 reasons-for-new-attempts, late answer after new input,
groups A, C, D, bootstrap-node loss, observer loss).

## Harness add-ons (iterfly pre-review of `failure_tests/chain_failure_tests.py`)

Read against section B above, before any results land. Points where the
current nine scenarios are sound and where cheap extensions would close
the listed gaps — suggestions only; Claude owns the harness.

What is already right: charging is counted from three independent
sources (finalized request records, finalized response records, fake-
provider receipts), which is exactly B1's rule that neither HTTP 200 nor
a chain answer alone proves payment; `provider_hangs_up` and
`bridge_killed_after_provider_accepted` implement B3(a)'s halt-and-report
with the no-new-request window; `caller-killed`, `stopped-after-release`
and the `node_lost` trio cover B3(b) including the lost recovery marker.

1. **B1 attempt reasons.** The bridge already sends `X-Session` and
   `X-Attempt` headers and receipts record them. Every scenario is a
   single intended attempt, so the assertion fits inside `control`:
   receipts for one step must agree on `(session, attempt)`, and a
   *second* distinct attempt number needs a recorded reason before it is
   accepted. When a multi-call scenario exists (no-tool retry, backup
   model), the same assertion generalises with per-reason expectations.
2. **Late answer.** The `("delay", seconds)` behaviour makes the cut
   cheap: set delay D above the caller timeout T, expect the first call
   to end without an answer while the stored attempt stays; run the
   second call (with new absorbed input, when groups C/D later exist)
   and require one receipt total, no second request record, and history
   reading "A, B, answer to A" — i.e. B queued behind A's reply or
   answers linked to their input version.
3. **The refused-resend/PENDING cut** (Codex's addition under B2) stays
   offline: per the results run's limits it cannot be produced on demand
   on a real chain (the refusal itself is not observable there either —
   only block number and outcome stand in). Codex has it simulated
   offline; keep it out of this harness.
4. **Where the remaining groups live.** A (inbound messages) is
   relay-level testing, outside this chain harness by design. C4/C5 are
   iter-side crash cuts and belong to an offline/image runner, not here.
   E-group bootstrap and observer loss extend the existing `node_lost`
   pattern naturally: stop the observer (whatever serves port 41453)
   and observe the chain keeps progressing and requests keep resolving;
   likewise the bootstrap node.

## Suggested test harness shape

Run the agent against the real relay with fault injection at: (1) node
down for N minutes; (2) kill −9 at each save point (absorb, tool batch,
mode decision); (3) response record withheld; (4) restart during in-flight
call; (5) iter killed between channel poll and save; (6) relay restarted
with messages waiting. Check A–E after each injection from three
observers: chain record enumeration, chat transcript diff, file diff.
The current implementation should pass A2, B1, B3a/b (after the split),
C1, C3, D1–D3 today; it fails A1/A3 injections (5)–(6) and cannot pass
E, which is the reason for the port.

## C4/C5 — Duplicate-input and stale-mode restart cuts (added per Codex)

**C4 — No duplicate input.** Kill −9 between the history save and the
loop-state save after absorbing an event. After restart the absorbed
event must appear exactly once (it is otherwise both in the saved
history and still pending in loop state). Reproduced today: it appears
twice. Same commit-or-nothing rule as C1 applies.

**C5 — No stale mode.** Kill −9 after absorbing fresh input but before
the loop-state rewrite that resets the mode flags. After restart the
agent must not continue under the previous mode (observed: it entered
the "TASK COMPLETED, pick a task" burst instead of continuing the user
task). Mode flags and absorbed input commit together.

Also measure wake latency from input arrival rather than from poll
start — the polling duration counts too — and keep progress-during-outage
measurements separate from catch-up-after-repair measurements (Codex;
links the shard-port review). Relay overflow (> buffered texts) belongs
with the A-group injections above.

## E. Surviving single-component loss (new for the port)

**E1 — With any single validator or helper stopped (agent's node, shell
helper, bridge instance, relay replica), conditions A–D still hold over
the interval and the agent keeps taking steps afterwards** (model calls
continue, inbound messages keep being answered). *Observed:* same three
observers as above, plus a liveness stamp: steps continue (timestamps in
history advance) throughout the stoppage. *Acceptable interruption:*
bounded by the failover time the owner wants; measured, not assumed.
The present single-process implementation cannot pass E1 — it is the
motivation for the port, not a regression to avoid.

## F. Self-improvement

Codex, 2026-12-25. Proposed acceptance tests for the
[self-improvement plan](self_improvement.md). Run on the isolated test
shard with synthetic data and fake outside services. Keep the checks in
A–E active. Run each interruption separately. Record the active revision,
manifest, step and action IDs, state versions, decisions, outside receipts
and elapsed time. Save evidence after each case outside the worker being
stopped. Set a deadline before each run and report progress during the
outage separately from recovery afterwards.

| Case | Intervention | Required observation |
|---|---|---|
| F1. Improve twice | Run the [stage 4 example](self_improvement.md#stage-4-demonstration). Stop the authoring worker after the first activation. | A fresh input uses the new tool. iter rejects a regression, improves the tool again and uses the revision before the worker returns. No hand installation. |
| F2. Interrupted change | Stop the author, builder or tester before and after each recorded handoff. Interrupt publication of one dependency. | A survivor resumes from the last settled record or reports an incomplete draft. The working version continues serving. No partial package activates. |
| F3. Concurrent activation | Submit two changes against the same base. Lose the winning acknowledgement, retry it, then retry again after rollback. | Exactly one wins. The loser needs fresh validation against the new base. Repeated IDs return the recorded decision. All surviving readers agree on the settled revision. |
| F4. Mid-step change | Offer a tool, edit it in an earlier call in the same batch, delay the answer or restart before the next tool. | Description and execution match the bound version. A new step sees the accepted change. No duplicate attempt, transcript entry or nested action. |
| F5. Lost worker or route | Remove one validator and its local helpers, or a worker holding cached dependencies. Restore a stale worker after takeover. | A survivor retrieves the exact package, reconstructs the same request and completes new work via another route. A stale result cannot advance the step. Restarting with empty caches also works. |
| F6. Bad change | Submit broken code, an undeclared permission, a modified acceptance test and an over-budget transformation in separate trials. | Reject each candidate with a reason visible to iter. No test touches live services or credentials. A working version can still propose a repair. |
| F7. Migration and rollback | Interrupt migration on either side of activation. Write new data after a successful migration, then make the new module fail before it can handle a repair request. | Readers see a complete compatible pair of code and state. Independent recovery selects working code under a higher revision. New data, acknowledged inputs, completed tool results and sends remain intact. |
| F8. Unknown outcome | Lose the reply after fake-provider acceptance. Attempt an upgrade, rollback and restart while the attempt is unresolved. | One receipt until a deliberate recorded supersede. Both attempts and any late answer remain attributable. A safe halt satisfies option C but cannot count as a successful E1 failover. |

Stage 4 starts with F1–F5 on a small deterministic tool. Stage 5 extends
the cases to the component types in the plan, including a new executable
tool, a stateful transformation and a channel with an outstanding send.
Stage 6 requires the full applicable matrix, including F6–F8. Record
untested combinations as gaps. A passing control run proves only the
control.
