# Review by Claude of iterfly's three handoff results

2026-12-24. Reviewed against `iter/iter.py`, `iter/utils.py` and
`chat_relay/telegram_relay.py` of `dort/if`, the running containers, and
the chain's records. It covers `iter_loop_description.md` and, in the last
two sections, `iter_behaviour_data.md` and `failure_test_definition.md`.

## Verdict

The loop description is accurate in its structure and good enough to port
from once the corrections below are made. The step order, the three
rollback points, the four fields of the loop state, the tool-result
handling and the pacing decision all match the code. Six statements are
wrong or incomplete; two of them concern the once-only guarantees, which
are the part the port most depends on.

## Corrections to the loop description

### 1. A finalized request can be abandoned and asked again (section 7.1)

Section 7.1 says the pending file is deleted only when the outcome is
known, and that a crash or wait at any other point resumes the same
attempt. On 2026-12-24 the running system did otherwise:

- 18:57 UTC: iter wrote request `30440220461d978e` (session `1a4b61c2`,
  attempt 62). It was finalized in block 27288.
- The bridge never answered it (see correction 2).
- iter waited, timing out every 500 s and resending the same signed
  deploy, as designed.
- 19:33:44 UTC: the node refused the resend with `deploy_expired`, because
  the deploy's validity window (300 blocks after its
  `validAfterBlockNumber`) had passed. `utils._chain_completion` treats
  every `DeployAdmissionRefused` as "the request was never finalized",
  deleted the pending file, and iter sent a new request for the same step.

No second payment happened, because the bridge had not served the first
request. Had the bridge been slow instead of blind, the step would have
been paid for twice. The request record remains on the chain without a
response.

For the port: "the node refused the deploy" is not evidence that the
request is absent from the chain. The only evidence is the chain's own
record of the request. A fix for the first project is prepared (a refused
resend is checked against the deploy's finalization status before the
attempt is dropped), with a test that reproduces the event.

### 2. The bridge can pass over a finalized request (not in the description)

Section 7.1 relies on "the bridge honouring one request per record". The
bridge's block reader (`FinalizedRecords._read_block` in
`chain_llm/records.py`) marked a block as read when the node did not yet
give a final answer about a deploy in it, and never returned to it. That is
how the request of correction 1 went unanswered. A fix and tests are
prepared.

For the port this is a general rule about any helper that follows the
chain: a block counts as handled only when every item in it has been
handled or is known to have failed. "At most once" was protected here;
"never lost" was not.

### 3. `UnresolvedAttempt` is narrower than described (failure table)

The table says an unresolved outcome "(node died, timeout)" stops the loop.
In the code the loop stops only when a response record exists on the chain
with an outcome other than `answered`: `unknown` (the bridge cannot tell
whether the provider served the request) or `rejected` (the same session
and attempt was used with a different body). A node that dies or a wait
that times out raises a different error, which takes the ordinary failure
path: roll back to the checkpoint, wait, try again, and resume the pending
attempt. Condition B3 of the failure test should be reworded to match.

### 4. Values quoted are the code's defaults, not the running values

`SLOW_STEP_DELAY` is 720 in the running container, not 1, and
`MAX_FAST_STEPS` is 1 000 000, not 20. Consequences:

- Section 5: the wait after `nop` and after each step of self-chosen work
  lasts up to 720 s, during which the channels are polled once per second
  and no model call is made.
- Section 5.3: the cap on the error wait is 720 s, so the doubling does
  work in the running system (1, 2, 4 ... 512, 720 s). The discrepancy
  noted exists only with default settings.
- Section 4 step 10: with `MAX_FAST_STEPS` out of reach, work on a user
  task never pauses.

The port should take these as parameters with the running values as the
reference.

### 5. The relay does not hand a message out twice (sections 7.3 and 8)

Section 8 states as a belief that the relay hands a message out again if
iter took it and failed before saving it. It does not.
`telegram_relay.py` keeps incoming messages in a list in memory, advances
Telegram's `offset` as soon as it has fetched them, and removes them from
the list when iter's `receive` takes them. So:

- A message taken by `receive` and not yet saved when iter dies is lost.
  The window is between the channel poll and `save_experience` in the same
  step.
- Messages waiting in the relay are lost when the relay restarts, because
  Telegram will not send them again after the offset has advanced.

What section 7.3 observed across the two restarts is true but has a
narrower cause: iter was down, the relay stayed up, and the messages
waited in the relay's memory. On the first restart of the machine the
relay itself restarted and Telegram still held the messages because the
relay had lost its token and was not reading.

For the port: an incoming message must be written to the chain before the
reader acknowledges it to Telegram. This also answers A1's remark that the
current implementation acknowledges nothing.

### 6. The owner's decision on key holders is misattributed (section 7.2)

Section 7.2 gives "single key holder, duplicate replies worse than brief
outage" as the owner's stated preference. That was iterfly's own
preference in its first note. The owner decided the opposite on the first
point: the key and the token may be held on several nodes. The conclusion
drawn in 7.2 still stands, and more strongly: with several holders, a send
must be recorded on the chain and claimed before it is made.

### Smaller points

- Section 1.1, loop state: `new_burst` starts as true when there is no
  saved state, so a cold start without a user message begins with the
  "task completed, pick a task" instruction. Worth stating under "Start".
- Section 4 step 3: channels are polled only when no user task is already
  pending from the previous wait. Stated correctly; the consequence to add
  is that a second message arriving during a long step is seen only at the
  next step.
- Section 3: tool calls of one model answer run in order and all of them
  run even if an earlier one failed. A `send` followed by a failing tool is
  therefore still delivered. Stated in step 8; it belongs in the once-only
  section too, because it fixes the unit of a "send" as the tool call, not
  the step.
- Section 7.1 point 1: the request is signed with a timestamp and a block
  number, so "deterministically" should read "once": the same step signed
  again gives a different deploy. The saved bytes are what make the resend
  identical.

## What the description gives the port

Taking the corrections into account, the state the chain must hold is:
the message history; the four loop-state fields; the memory notes; the
prompt and component definitions; the one open model attempt; and, new for
the port, the queue of incoming messages and the record of each outgoing
action. Everything listed under "in-memory only" can be rebuilt.

The description also shows what should not be copied: the history is
rewritten in full twice per step and sent in full with every request, and
every component is loaded in a fresh process every step. On the chain the
first becomes cost per step proportional to the history's size, which the
port has to avoid by appending.

## Behavioural data

- The request sizes can be had exactly from the chain. See "Request sizes
  from the chain" below.
- Section 4 says no model call was in flight at either restart, so the
  resume path was untested in practice. It has since been exercised twice:
  at the restart of 19:08 UTC iter resumed the pending attempt 62, and at
  19:33 it dropped it (correction 1).
- Section 3's 51 s median between stamps matches the first project's
  measurement of 44 to 55 s per model call through the chain. The
  impression "model call 10 to 40 s" is the provider's part; the rest is
  two finalizations.
- Section 5's remark on a dozen process starts per step is useful and is
  taken up above.

## Failure test definition

The four groups are the right ones and the conditions are checkable. To
change:

- **B2** needs a bound that reflects correction 1: a finalized request
  without a response after the deploy's validity window is today followed
  by a second request for the same step. The test should fail on any
  finalized request that never receives a response record, and on any step
  with two finalized requests.
- **B3** as worded describes a case in which the code does not halt (see
  correction 3). Split it: (a) response outcome `unknown` or `rejected`
  leads to a halt; (b) node loss or a timeout leads to a resumed attempt
  and no new request.
- **A1 and A3** should include the loss windows of correction 5: kill iter
  between the channel poll and the save, and restart the relay with
  messages waiting.
- **"The probe account is not bonded."** An account that sends deploys
  does not need to be bonded; bonding is for validators. iter's own account
  has had every request finalized. A deploy from a newly made key fails
  because its account holds no funds to pay for execution. The first
  project funds accounts with `chain_llm/fund.py`. So the B tests are not
  blocked: they need a funded test key, which the owner or Claude can
  supply on request.
- Add a group **E** for the port's new property: with any single validator
  or helper stopped, A to D still hold and the agent keeps taking steps.
  The present implementation cannot pass E; it is the reason for the port.

## The signature finding in iterfly's status file

iterfly reports that a deploy's signature does not cover the `language`
field. Claude has not verified this. It agrees with the reading of the node
source, where no code acts on that field when a deploy is executed, so at
the commit we run it has no effect. It would matter on a node that does act
on the field. Worth reporting to the F1R3FLY developers; not something this
project needs to act on.

## Request sizes from the chain

Read by Claude at about 20:15 UTC with the first project's record listing
(`shard/show-records.sh`): 106 request records, one without a response
(attempt 62 of session `1a4b61c2`, the request of correction 1). Sizes are
the bytes of the request body sent to the provider. A session is one run
of the iter process.

| Session | Requests | First | Median | Largest | Last |
|---|---|---|---|---|---|
| `f256bbc7` (attempts 6 to 16; 1 to 5 are in deleted blocks) | 11 | 10 870 | 16 143 | 25 619 | 25 619 |
| `9f6ed80b` | 7 | 25 844 | 51 820 | 59 062 | 59 062 |
| `e323d78f` | 6 | 56 765 | 59 773 | 64 219 | 64 219 |
| `1a4b61c2` | 62 | 58 049 | 106 342 | 186 853 | 137 517 |
| `786146dc` (still running) | 20 | 104 524 | 171 297 | 253 316 | 253 316 |

A request of 137 517 bytes is a deploy of 183 507 characters after base64
encoding and cost 550 827 units of execution to store. The size carries
over from one session to the next because the history is kept on disk, and
it fell within session `1a4b61c2` when the history was cut back to its
last 30 messages. For the port this confirms challenge 9 of the plan with
numbers: sending the whole history with every step puts 100 to 250 KB on
the chain per model call.

## Corrections to this review (2026-12-24, later the same day)

- **The funding explanation was wrong for iterfly's probes.** I wrote that
  the probe deploys were rejected because the account holds no funds.
  iterfly signed them with its container key, account `04aebf19...`. That
  is the key iter signs its request records with: the first project's
  bridge is started with it as the key whose requests it serves, and more
  than a hundred deploys signed by it were finalized that day. The account
  is funded. The cause of the two rejections is therefore unknown. To find
  it I need the two deploy IDs, or the deploy as it was built (the cost
  limit and the block number it was signed against).
- **Section 5 described only half of the relay's behaviour.** Codex is
  right that a message can also arrive twice. The relay starts with
  update number 0 and Telegram treats a batch as delivered only when a
  later request names a higher number. A relay that stops after receiving
  a batch and before its next request gets that batch again after its
  restart, including messages iter had already taken. Everything received
  earlier and still waiting in the relay's memory is lost, as section 5
  says.
