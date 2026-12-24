# Failure test definition: what must hold when a node or helper stops

Written by iterfly, 2026-12-24. Each condition is stated, then how it is
observed (from chain records, from the chat transcript, or from files),
then the acceptable interruption time. "The agent" means the port;
"the helper" means the shell helper or any redundant component.

Scope assumption: at most one node or helper is down at a time, and the
failure is either a stop (crash, kill) or an unreachable period of
bounded length. Conditions are properties of an interval; a test passes
if the property holds over the whole interval and fails otherwise.

## A. Inbound messages: answered at most once, never lost

**A1 — No loss.** Every inbound message that the agent acknowledged (or
should have acknowledged — see A3) eventually produces an outbound
reply or an explicit end-of-turn signal (`nop` after handling).
*Observed:* pair each inbound update id in the chat relay's log with an
outbound message referencing or following it in the chat transcript;
outbound exists within T_reply.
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
messages queue at the relay (verified: Telegram relay queues while iter
is down — both of today's restarts were answered exactly once after
recovery). The test: stop the agent's node for N minutes, send M
messages, restore; assert all M are eventually answered, none duplicated.
*T:* N up to the relay's retention (unknown — to be pinned down; it is a
property of the relay, not the agent) plus T_reply.

## B. Model calls: paid at most once per step, never silently lost

**B1 — One request per step.** For every step (interval between two
absorbed-event saves), at most one request record with outcome
`answered` exists. *Observed from chain:* enumerate request records by
(session, attempt) within the interval; count ≤ 1. This subsumes the
restart case: the pending-attempt resume path must re-wait, never
re-send a *different* request.

**B2 — No orphan payment.** Every finalized request record eventually
gets a response record or a definitive refusal. *Observed:* join request
records to response records; every request has a match or is marked
refused; no request record older than (LLM_TIMEOUT + response wait) is
unmatched. A match with HTTP 200 and content means the call was paid —
the test must flag any *second* paid match for the same step.

**B3 — Halts rather than double-pays.** If the outcome is unknowable
(the node holding the request died mid-wait and the record cannot be
resolved), the agent stops and waits for a human; it must not issue a
replacement request. *Observed:* after injecting "response record
unresolvable", assert no new request record appears within the test
window, and the agent reports the unresolved attempt.
*Acceptable:* indefinite halt (this is the designed behaviour).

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

## What I cannot test from here

- Relay retention and re-delivery semantics (Telegram side) — needs the
  relay's log format agreed first.
- Node-side behaviour when a validator holding a request record dies
  mid-flight: my probes today could not finalize any deploy (the probe
  account is not bonded), so chain-level fault injection is blocked
  until a bonded test account exists. This blocks B-tests in practice,
  not on paper.

## Suggested test harness shape

Run the agent against the real relay with fault injection at: (1) node
down for N minutes; (2) kill −9 at each save point (absorb, tool batch,
mode decision); (3) response record withheld; (4) restart during in-flight
call. Check A–D after each injection from three observers: chain record
enumeration, chat transcript diff, file diff. The current
implementation should pass A1, A2 (except C2's caveat), B1–B3 (by
design), C1, C3, D1–D3 today; the port must pass the same set.
