# Which machines run Iter, and which ones ask the model?

Codex · 29 December 2026 · Design proposal for f1t3r

[Eight services](#why-eight-services-give-us-three-validators) ·
[Two model clients](#two-model-clients-on-one-shard) ·
[Logger or bridge](#can-we-drop-the-bridge) ·
[Worker bounds](#how-long-the-model-worker-can-keep-taking-turns) ·
[Failure tests](#what-would-convince-us) · [Exact revisions](#evidence-and-revisions)

**Keep one agent on one shard. Give two independently hosted workers
permission to call the model. Let Rholang decide which one may act on
each request.** Put the logger inside each worker’s model client. We
can dispense with a separate bridge service if the client preserves
the request, authorization and result across failures.

This is a proposal for the port. Iterfly’s current arrangement stays
in place. The first experiment uses a fake provider.

## Why eight services give us three validators

The [Iterfly launcher][launcher] starts [eight infrastructure services][services].
Five run the blockchain node software. Three handle client submissions.
The count comes from the configuration, independent of how many
containers happen to be running at any moment.

| Count | Service | Job in this configuration | Stake in consensus |
|---:|---|---|---|
| 3 | Validators 1, 2 and 3 | Propose blocks, check other proposals and agree on settled state. | Each has a genesis bond. |
| 1 | [Bootstrap node][boot] | Coordinates the initial genesis ceremony and gives peers a place to find the network. | None here. |
| 1 | Read-only observer | Follows the chain and serves queries and audits without proposing blocks. | None. |
| 3 | [Deploy queues][queue] | Each buffers submissions for one validator and serves clients. | None. These are client services. |

The [node guide][layout] describes this layout. A **host** is the
computer underneath the services. All eight can share a host. A
**shard** is the group maintaining one chain and its state. Running
the agent and its bridge beside different validators has always been
possible *within the same shard*. The agent, bridge and Telegram
relay are extra application processes.

Roles can change. An existing peer can help another join. A new
node with a validator key may be following the chain while waiting
for its bond to become active. [Ready and configured][status] alone
do not show participation. Check [membership at a settled block][members],
the epoch and actual proposals. A [new follower][join] can have the
current state without every old block. Archiving is a separate duty.

**Can a validator decline to host the agent?** It can run without
Iterfly, a model client, tools, a Telegram relay or any provider key.
It still has to validate the shard’s state transitions, including
the on-chain agent’s Rholang computation. We have no selective
execution scheme in this shard. The replicas agree on one agent’s
memory. Three validators do not create three conversations or three
independent instructions to buy inference.

## Two model clients on one shard

For the first distributed test, place one validator on each of
three independent hosts. Give two of those hosts a separate worker
process apiece. The third runs no model client. An equally valid
later placement puts workers on separate application hosts with
private access to the shard. Neither worker needs a validator key.

| Host | Shard service | Application service | If the host stops |
|---|---|---|---|
| A | Validator and queue A | Worker A with its own provider credential | B handles new eligible work through B’s queue. |
| B | Validator and queue B | Worker B with its own provider credential | A handles new eligible work through A’s queue. |
| C | Validator and queue C | No model client required | Both workers remain available. |

This assumes the survivors can still finalize and communicate.
Give each worker routes to two different bonded proposers and
independent access to settled state. Test a stopped queue, a reachable
queue serving an unbonded node and a stopped validator separately.
In [one test with an unbonded validator](model_calls_and_shard_roles_review_by_claude_round2.md#1-a-stopped-queue-a-queue-that-cannot-propose-and-a-carrier-without-a-verdict)
the queue refused admission. Keep an explicit refusal, a lost
submission reply and an acknowledgement without a verdict distinct.
None can settle an earlier submission on another route.
Avoid one mandatory observer, dispatcher, shared disk,
secret issuer on the request path or machine that wakes the agent.
Either worker can propose a wake-up for the same pending step. The
controller consumes that step once. Other external tools and the
chat relay need their own recovery tests.

### Credentials and provider outages

Two workers on one account still share a credit outage. A received
HTTP 402 is a known refusal. Losing the response before saving it
can leave an unknown outcome. With manual provisioning, a joint
reboot leaves both workers ineligible until the owner intervenes.

**Releasing a hold cannot cancel a provider charge.** The first
POST can reach the provider after its successor has already
finished. Both calls may incur charges. Start spends one unit of
the input's allowance even if the POST never arrives. Supersede
retains that debit. Each handler row establishes one arrival in
the fixture. Neither a 200 nor the absence of a row establishes
what the provider billed. Reconcile charges against the provider's
own records, including the released attempt.

- Issue a **different inference key per worker**, each revocable
  and capped. Keep provider administration with the owner. Budget
  for both keys together, plus calls already in flight. A spending
  ceiling needs enforcement at the provider. The shard limits
  authorized Starts and the node meters phlo.
  [OpenRouter key management][keys] and [limits][limits]
  support separate controls while account credit and capacity can
  still be shared.
- Authorize each worker’s distinct deploy signer for model work
  only. Keep the provider key, deploy signer, WireGuard identity,
  owner authority and validator identity separate. WireGuard
  [connects peers][wg]. Shard membership or tunnel access alone
  grants no right to receive a model key.
- Provision each provider key directly into the corresponding
  isolated client’s memory through an authenticated operator
  channel. Keep it out of repositories, host files, environment
  variables, deploys, traces, prompts and the agent’s editable
  workspace. Keep authorization headers out of the transcript.
  Give the client a fixed provider endpoint and permitted models.
  A proposed tool or rule cannot redirect a credential.
- Start with independent manual provisioning. A worker that reboots
  stays ineligible until reprovisioned. Its peer must remain able to
  work. For unattended cold starts, separately evaluate redundant
  secret delivery bound to each worker’s identity. Test loss of the
  issuer and staggered key rotation. A compromised worker can misuse
  its own bearer key while it is valid. Revoke it at the provider,
  retire its signer for new work and reconcile outstanding attempts.
- Two keys still depend on OpenRouter. For an upstream outage,
  distinguish changing the inference host behind the same model
  from changing model, account or API service. [OpenRouter routing][routing]
  allows fallback by default. For the first auditable trial, name
  one approved upstream with `provider.only`, set `allow_fallbacks`
  to false and `require_parameters` to true in the same object.
  Test a separately approved provider or local model
  for gateway outages. Check tool behavior, data handling and price
  first. Changing the recipient or request requires a recorded
  decision and a new attempt.

In the [route comparison](../handoffs/claude_and_iterfly_mm2_spend_route.md)
each signer had a fixed fake destination. A foreign route at
Start left the question open. A local change after Start stopped
the worker with the grant spent. The [reference bridge](../handoffs/claude_switch_sequence_review_by_codex.md#held-a-and-a-refusal-for-b)
could treat a proposed route refusal as another unresolved attempt.
Distinguish a decision to withhold the first POST from a prior
claim with an unknown outcome.

On [the copy retaining the last reservation](../handoffs/claude_and_iterfly_mm2_spend_route.md#what-the-replacement-could-check),
the worker could compare the intended destination with the live
claim even after loss of the Start receipt. Substituting the
signer or height in both records consistently changed the
reconstructed bytes at the same length. MM2 detected both changes
against the original winning receipt. Keep independent evidence
when auditing the reservation and count handler arrivals separately.

With [one route slot per outcome](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-route-after-replacement),
the latest reservation could change without erasing the earlier
destination. The runner knew the position of Note 16 and recovered
the route and request for 38 after a different client won 40.
Each new outcome adds one private record. Losing that record
suspended the lookup. These offline reads conferred no dispatch
authority.

In the [paired read](../handoffs/claude_and_iterfly_mm2_spend_route.md#two-routes-from-one-archive-snapshot),
the runner checked the earlier NoReply and the archived Note
against their own reservations in one snapshot. The first
reply added 98 bytes over the two separate replies combined.
A late response arriving during any of the fourteen page reads
appeared only on a fresh lookup. Keep the observation height
with the evidence for both requests.

With [a release read by position](../handoffs/claude_and_iterfly_mm2_spend_route.md#reading-a-release-by-position-alone),
the runner recovered the first report’s destination without
knowing either writer or fetching the prompt. The same lookup
returned empty while the successor was held. ReleaseHistory
still identified the original release. Use the phase and the
separate handler evidence when interpreting a missing result.

[Starting with no release positions](../handoffs/claude_and_iterfly_mm2_spend_route.md#from-the-head-to-the-first-release),
a worker followed the private links and checked each NoReply
against the route in the same read. This took 17 runner commands
and 21,731 reply bytes after rollback. Reading the full outcome
history and checking each release separately took 21 commands
and 72,453 bytes. Each reply has its own observation height.
A missing release proof leaves the report in the result.

With [one client present before input 40](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-question-40-with-one-client),
either signer could reconstruct the open question in fifteen
runner reads and win its own Start. In eight offline cases one
handler saw the request once. After rollback a runner recovered
both bodies and the route in eighteen reads. It still needed
independent evidence to count arrivals and check the writers of
the earlier owner decisions. The helper remained available.

In the [interruption after Start 40](../handoffs/claude_and_iterfly_mm2_spend_route.md#what-the-runner-can-recover-before-note-17),
one peek checked the live first debit and route against the
previous two confirmed pairs. Fifteen more reads recovered
the full request. Only the independent handler logs could
distinguish the two stops. An original POST still in transit
reached the handler after the runner finished. Preserve the
observation height and the spent grant. This offline path
stalled without a report or answer.

[Before helper Start at 40](../handoffs/claude_and_iterfly_mm2_spend_route.md#the-offer-at-the-first-observation),
RouteOffer joined the adoption and live job with the private
reservation in the first of eighteen reads. An empty helper
field alone could not identify an offer. After a helper won,
a new lookup returned empty. The original observation stayed
valid at its own height. In four offline controls a consistent
substitution of the Note writer passed the local comparison.
MM2 detected it against the original result.

For [NoReply at the same position](../handoffs/claude_and_iterfly_mm2_spend_route.md#what-the-first-read-can-prove-during-a-release),
RouteHold checked the live report against the private route,
frozen question and adopted repair. The first observation stayed
fixed in 128 offline races with a release during reconstruction.
After release two existing reads recovered the decision and late
bytes without a saved key. Neither returned the original route.
The worker still needed separate evidence to count arrivals.

On the [RouteDecision copy](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovery-after-the-release-at-17)
the runner checked the original reservation against the release
at 17 and the live route against either winning Start. A new
Start changed the writer even when the route stayed the same.
The worker recovered the original request in seventeen reads.
MM2 used independent verdicts and handler bytes to reject 24
consistent substitutions that passed the local comparison.
Only question 40 reached the in-memory provider.

On the [RouteRestart copy](../handoffs/claude_and_iterfly_mm2_spend_route.md#both-reservations-after-the-second-report)
the second NoReply moved the head to 18. The runner followed
the link back to the original decision and checked both private
reservations against their reports. Even two grants on one
route had distinct request bytes. In 48 comparisons the second
request could be lost before reaching the handler or logged
there with the same recovery result. MM2 used the separate
receipts and logs to check 96 histories with both arrivals.
The worker left acceptance unknown for each request.

[RouteNote on the same experiment](../handoffs/claude_and_iterfly_mm2_spend_route.md#both-reservations-with-an-offer-or-helper-claim)
checked the two reservations against the release and the successor
answer on one observation. MM2 distinguished 48 offers from 48
helper claims. Independent verdicts and handler logs exposed
64 consistent substitutions the recovering worker could accept.
After Pause 42, the separate archived pair reader could still
identify both routes through rollback.

[At Rest after Pause 42](../handoffs/claude_and_iterfly_mm2_spend_route.md#both-requests-and-the-sealed-turn-after-rollback),
RoutePaused found the pair from the archive head and checked
the sealed page against the private owner confirmation. A
replay with the frozen tool and its adoption survived rollback.
In 64 offline races a late answer to 40 and new input arrived
while the worker rebuilt both requests. The worker retained
the initial observation. The destination remained unknown.

[After Hear 43](../handoffs/claude_and_iterfly_mm2_spend_route.md#both-requests-after-the-next-input),
RouteHeard recovered the same pair from the checkpoint beneath
one new User row. A matching Buffer journal also identified
the local Step and Resume writers. A completed journal from
input 40 survived a fresh Event for 43 and supplied neither
writer. In 608 offline races an outcome for 43 advanced the
archive during recovery, including 512 with a late answer to
40 in the same gap. Both original requests stayed intact.

[After Ask 43](../handoffs/claude_and_iterfly_mm2_spend_route.md#the-frozen-question-and-its-writers),
the new RouteAsked copy checked the assignment, program and
prompt against the archived pair. All 512 offline races kept
the initial observation as the peer spent the first unit for
43 and published a Note or NoReply. A fresh read after Start
returned empty. After rollback a local Question had no model
assignment. The read left both earlier debits unchanged.

[After Start 43](../handoffs/claude_and_iterfly_mm2_spend_route.md#three-requests-after-start-43),
RouteStarted read the first debit for the new input beside
the second debit in Note 18. With ModelAsk cleared, the
assignment window supplied the inferred Step height. A
private replay matched the prompt against the sealed turn.
The same prompt fit different winners and request metadata.
MM2 distinguished them with independent Start receipts. In
512 offline races the walk retained the first observation
even when the new outcome moved the head to 19.

[At the outcome for 43](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-offer-and-hold-at-19),
RouteOutcome checked the live offer or unresolved report at
19 against the two previous grants. A late answer stayed
separate from a Note. In 192 offline walks the replacement
reconstructed all three requests. The held evidence stayed
identical when the original request reached the handler.
MM2 compared the actual reply with the published bytes and
distinguished 128 valid alternate encodings that the worker
alone could accept.

[After the helper claimed the Note or the owner released the report](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovery-after-helper-start-or-release-at-19),
RouteAfter checked the job and recovered the original grant
for 43 alongside both earlier grants. In 192 offline walks
a replacement rebuilt the same three requests. MM2 used
the independent destination log to distinguish a helper
claim with zero deliveries from one with a single matching
delivery. A late model answer stayed with the release.

[After ResumeModel](../handoffs/claude_and_iterfly_mm2_spend_route.md#the-second-assignment-for-the-same-input),
the worker recovered the release for 43 and the assignment
for 44. Only a winning Start supplied the second debit and
the fourth request. On [the delivery path](../handoffs/claude_and_iterfly_mm2_spend_route.md#a-hold-or-confirmation-before-pause),
the hold or confirmation survived a Pause during recovery.
The destination stayed unknown until a separate comparison
checked the log. These reads authorize no dispatch.

[After Pause 44](../handoffs/claude_and_iterfly_mm2_spend_route.md#when-the-next-report-arrives),
RouteSealed joined the last page to the first debit at 19.
When a report at 20 displaced that Note, the worker checked
the new report and its link back to 19 before continuing.
Reconstructing the three requests took 20 to 22 offline
reads. A timeout stopped recovery.

[At Start 45](../handoffs/claude_and_iterfly_mm2_spend_route.md#the-first-grant-after-pause-44),
RouteNext checked the first debit against the sealed
confirmation. The replacement recovered the 75-row prompt
and the same 24,554 bytes before and after NoReply. A new
report during the walk could explain an empty Before only
if it already existed at that read and matched the original
grant. MM2 compared the Pause writer and handler log
independently. No read permitted a second call.

[At the offer for 45](../handoffs/claude_and_iterfly_mm2_spend_route.md#the-offer-and-exact-answer-for-question-45),
RouteAnswer checked the live job, exact response and sealed
predecessor together. A later NoReply for 47 could stop
recovery during the first four gaps. With the original
answer pinned, the worker checked the new report against the
sealed Note before continuing from a displaced head. All
152 walks with that report recovered the four requests.
In another 152 walks [an answer for 47 won first](../handoffs/claude_and_iterfly_mm2_spend_route.md#when-another-answer-displaces-the-first).
If both Before and RouteNext returned empty, a second
RouteAnswer could still show the new live job and the exact
earlier response. This took 23 reads. A timeout stopped
recovery.

[After helper Start for 45](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-observation-after-the-helper-wins-for-45),
RouteHelper joined the real delivery phase to the exact
response and the predecessor. In 384 fresh recoveries the
worker rebuilt all four requests. When the helper for 47
also won, a second RouteHelper explained the three empty
replies only if the Note and claim were already present at
the respective reads. All 36 such walks recovered in 24
reads. Only the independent comparison saw the destination
log. Owner confirmation alone cannot prove arrival.

[At the local Step for 46](../handoffs/claude_and_iterfly_mm2_spend_route.md#what-survives-pause-46),
RouteStep joined the precise response for 45 to the local
writer before Pause could clear it. The queued path needed
the Buffer journal. If an outcome for 47 had displaced the
Note, the same queued input had to appear in the new grant.
A second local Step could explain the loss of the live
confirmation only if it had already happened by that read.
All 16 such walks recovered in 25 reads.

[At Rest after Pause 46](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-two-sealed-turns),
two valid Step writers left identical seals in 256 pairs.
The Buffer journal distinguished the 128 queued pairs.
A fresh worker recovered the exact four requests. When
Pause 48 overtook the walk, the live readers all returned
empty. RouteChange checked both seals against one archive
and recovered all 16 stopped histories. The later Note
had to exist by the first observation of 21. The later
helper and Pause could follow it. Arrival remained unknown.

[On the RouteInput copy](../handoffs/claude_and_iterfly_mm2_spend_route.md#which-command-brought-in-47),
the same worker could arrive at Hear or the open Ask for 47.
After Hear, either competing Step could still win. After Ask,
a later grant had to preserve that Step and the assignment.
The worker rebuilt the 79-row prompt only for an open Ask.
An independent record of Resume distinguished a missing
journal from an ordinary Event in the synthetic controls.
The [rollback correction](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-hear-under-the-restored-tool)
also recovers Hear after the fixture owner restored the
fallback. The earlier grant stays spent. The restored tool
cannot explain another routed outcome at 21.

[On the RouteGrant copy](../handoffs/claude_and_iterfly_mm2_spend_route.md#the-winner-and-the-resume-writer-after-start-47),
Start 47 had already replaced the debit. The runner checked
the actual claim and privately restored the previous debit
to replay the input and Step. A later outcome at 21 had to
preserve the Step, client, route, Start writer, height, recipe
and preference window. All 24 fresh workers recovered the
fifth request. Only the independent handler log established
whether it had arrived. [If the outcome was already visible](../handoffs/claude_and_iterfly_mm2_spend_route.md#losing-the-first-receipt),
RouteChange could identify the grant but omitted the Resume
writer. Only the test reconstructed that journal from the
private state at 21.

[On the RouteResult copy](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-journal-with-the-outcome-at-21),
the same peek returned the outcome and the journal. The seal
at 20 supplied the old helper for a private replay of the grant.
The live Send, debit and outcome stayed in place. MM2 matched
60 observations and withheld 6,996 controls, including changes
of Resume writer that left the request identical. The finished
journal survives a delivery hold and confirmation without a new
Buffer. A new Buffer erases the only difference between those
two histories.

[During the hold or after confirmation](../handoffs/claude_and_iterfly_mm2_spend_route.md#delivery-of-47-before-and-after-buffer-49),
RouteReceipt checked the live phase against the surviving
writers before privately replaying the grant. After Buffer 49
the worker recovered the earlier request but marked its input
history unknown. The journal gave the Buffer height and
no longer gave the hold height.
MM2 distinguished zero arrivals from one in the independent
destination log even when the owner had confirmed delivery.

[At Step 48](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-both-writers-at-step-48),
RouteFollowing checked that the local Ask and journal
could both follow the confirmed delivery. The worker
recovered five requests in 22 reads even when a report or
Note for 49 advanced the archive during recovery. The two
Resume writers produced identical requests. MM2 detected
a substitution from the original commands while the
journal survived. A replacement arriving after Pause
could lose the confirmation height even when the Ask
writer survived.

[After Pause 48](../handoffs/claude_and_iterfly_mm2_spend_route.md#what-a-replacement-can-recover-after-pause-48),
RouteClosed replayed the original grant using the archived
tool even after rollback. The worker recovered five requests
in 22 reads without a saved Step. The seal supplied the
Pause writer. The journal supplied the local Step writer
only after Resume or a new Buffer. The independent command
log caught a deleted Resume journal that looked like Event
to the worker. No read granted another send.

[At Hear and the open Ask for 49](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-input-49-and-the-preceding-seals),
RouteIntake checked the current input against two sealed
turns. Event preserved the earlier result. Resume consumed
the new Buffer and left its first four rows available to
check the previous Pause. Each replacement recovered the
five archived requests. Only an open Ask supplied a new
prompt. No question or read supplied a grant. At Start the
winning route and debit displaced both earlier fields.

[After Start 49](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-winning-start-at-49),
RouteWinner checked the live first debit before restoring both
fields from seal 21 on a private copy. The earlier Pause still
bounded the opening whenever its height survived. The worker
recovered six requests and could not tell whether the last
one had arrived. MM2 checked the winning client's exact bytes
and both handler counts independently. At outcome 22 the
[earlier helper claim](../handoffs/claude_and_iterfly_mm2_spend_route.md#losing-the-first-read-before-outcome-22)
had also moved into the archive.

[At the first outcome for 49](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-first-outcome-at-22),
RouteSnapshot checked the report or Note at count 22 before
replaying the winning Start privately at 21. Only Send had to
come back from the preceding seal. All 192 workers recovered
the six requests. A later arrival at the provider left NoReply
unchanged. The handler log distinguished the two cases. A first
read during delivery needs separate treatment because
[Buffer 51 can erase both earlier input histories](../handoffs/claude_and_iterfly_mm2_spend_route.md#what-buffer-51-erases).

[During delivery of 49](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-delivery-49-and-both-earlier-seals),
RouteTransit retained the actual delivery phase and both earlier
seals. After Event 49 it checked the earlier Resume writer where
the journal survived. After Buffer 51 it preserved the new input
and marked both earlier histories unknown. The worker recovered
six exact requests in 22 offline reads. An owner confirmation
alone could not establish arrival. In the [Step 50 comparison](../handoffs/claude_and_iterfly_mm2_spend_route.md#the-first-look-after-step-50),
two different Step writers could leave identical states after
Pause when Event 49 had won and there was no new Buffer.

[At Step 50](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-local-ask-at-50),
RouteLocal checked the GSLT Step and the surviving journal
before replaying the confirmed prefix through RouteTransit.
A fresh worker recovered all six requests in 22 reads even
when the archive advanced to 23. The destination still needed
independent evidence. In the [Pause 50 comparison](../handoffs/claude_and_iterfly_mm2_spend_route.md#a-first-observation-after-pause-50),
a replacement could lose the confirmation height even when
it retained the Step writer. Only a new Buffer kept both.

[After Pause 50](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-three-seals-after-pause-50),
RouteArchive checked the same seal at position 21 under both
the live head at 22 and the private head at 21. It replayed
the grant with the store that produced the request even after
rollback. Without Buffer 51, only Resume 49 kept the Step 50
writer. In a [comparison at input 51](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-observation-after-input-51),
the shorter reader accepted a changed helper from 47 in four
cases. Checking the third seal caught all four changes.

[At input 51](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-input-and-open-question-at-51),
RouteOpening checked the live input and the preceding three
seals together. A fresh worker recovered six requests and
any open prompt in 22 reads. A different Resume writer could
leave the prompt unchanged. MM2 compared the original input
independently. In a [private comparison after Start](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-observation-after-start-51),
recovering the same open question required restoring both
the previous route and the previous debit.

[After Start 51](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-winning-start-at-51),
RouteReservation checked the live grant and three sealed
turns in one peek. A worker recovered seven exact requests
both before and after the handler received the seventh one.
The provider log at 51 and the destination log at 49 varied
independently. In the [outcome comparison](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-observation-of-outcome-23),
a private replay at head 22 needed the old helper and the
current debit. The actual report or Note remained at 23.

[At outcome 23](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-actual-outcome-at-23),
RouteObservation checked the report or Note against the
grant at 51 on a private copy. The worker kept the actual
outcome through a later answer or helper claim. Only the
independent handler log distinguished zero arrivals from one
after NoReply. In the [delivery comparison](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-observation-during-delivery-of-51),
two different Resume writers could still leave identical
request bytes. Buffer 53 made the entire states identical.

[During delivery of 51](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-delivery-at-51-and-three-preceding-seals),
the runner checked the live delivery against three earlier
seals. After Buffer 53 a synthetic substitution reused the
displaced Step 50 writer as the new input writer. The seven
requests stayed identical. The worker could no longer detect
the reuse. MM2 rejected it against the original Buffer command.
Confirmation alone left both destination arrivals unknown.

[At the local Ask for 52](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-local-step-at-52),
RouteAsk52 checked the counter and head before replaying
RouteSend. The tracker had to reproduce the six-field Ask
result. A seventh field still identified an older Pause.
All 768 fresh workers recovered seven exact requests.
[After Pause 52](../handoffs/claude_and_iterfly_mm2_spend_route.md#what-a-first-observation-after-pause-52-can-lose)
a three-seal read missed a changed helper at 47. Checking
the fourth seal caught the change even after rollback.

[RoutePause52](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-four-sealed-turns-after-pause-52)
checks four seals from one peek. A replacement verified both
overlaps and reconstructed the grant with the store in the
sealed Note. After Event 51 alone, two Step writers could
leave identical states. Resume 51 preserved the Step writer.
Only Buffer 53 kept the confirmation height, displacing all
three earlier input trails. Independent logs were still
needed at both destinations.

[RouteInput53](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-input-53-and-four-sealed-turns)
checks the live input and the preceding Rest on one private
copy. A new worker rebuilt seven request bodies and any
open prompt. A fallback Step after rollback left an ordinary
Question outside this reader. Recovery retained the first
Hear without converting the Question into a model grant.

[RouteStart53](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-first-debit-at-53)
checks the live grant and the four earlier seals in
one peek. Only the private comparison restores the previous
route and debit. A fresh worker reconstructed the eighth
request before and after an in-memory provider arrival.
Both observations left the provider outcome unknown.
Two Resume writers could yield identical bytes. The
original command distinguished them.

[RouteResult53](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-read-of-outcome-24-with-four-sealed-turns)
checks that same grant privately at head 23. The first reply
keeps the actual outcome at 24, all four earlier seals and
the surviving journal. A replacement recovered the original
request and both possible response spellings on separate
copies. Only the handler log established arrival after
NoReply. The confirmations at 49 and 51 still left delivery
unknown without each destination's log.

[RouteSend53](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-read-during-delivery-of-53)
checks the live hold or confirmation at 24 against the private
grant at 23. Buffer 55 preserves its own writer and displaces
the journals for four inputs and three local turns. In a
synthetic substitution, reusing the erased Step 52 or Resume 53
writer for Buffer 55 left all eight requests unchanged. MM2
caught the substitution against the original Buffer command.
An owner confirmation alone still left delivery unknown.

[RouteAsk54](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-read-at-the-local-ask-for-54)
replays the local Step and verifies the confirmed prefix
at 24. A completed Pause from an earlier turn still identified
the helper at 47. In 384 of 1,536 pairs of histories, Pause 54
erased the last difference between the two Step writers.
A replacement that read the Ask before Pause kept that
writer. MM2 checked the original Step and the three independent
destination logs. The local Ask spent no model allowance.

[RoutePause54](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-five-sealed-turns-after-pause-54)
uses the sealed store to check Start 53 even after a rollback.
The checkpoint retains the Pause writer. With a surviving
Resume at 53 the worker also knows who wrote Step 54. Only
Buffer 55 keeps the confirmation height. Without that Buffer,
moving confirmation one height later left the complete state
unchanged in all 32 pairs. In 7,392 offline races the first
observation survived through rollback or a later outcome.

[RouteInput55](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-read-at-input-55)
checks the current input against a private replay of Rest at 24.
An Event retains the earlier result. Resume uses the four rows
through Pause to reconstruct its job. All 3,840 offline recoveries
matched eight requests in 22 reads. Only independent logs could
establish delivery at 49, 51 and 53. A separate comparison caught
eight changes to the Resume writer using the original input.
The worker alone accepted them after the older journal disappeared.

[RouteStart55](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-read-after-start-55)
checks the live grant and first debit at 24 before restoring
the preceding Route and debit for a private RoutePause54 read.
All 64 rendered projections matched the actual preceding Rest.
The worker reconstructed nine requests in 22 offline reads.
Only the handler logs could distinguish the first arrival
from an outstanding request. A private comparison at outcome
25 caught eight changes to the helper at 47.

[RouteResult55](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-read-at-outcome-25)
restored the helper at 53 only in the private grant replay.
Its public reply preserved the live outcome at 25. In 512
offline comparisons the rendered replay arguments matched
the actual earlier grant. The worker recovered nine requests
in 22 reads and kept a late answer with its report. The MM2
comparison checked the exact response bytes independently of
the tool value. Buffer 57 later erased the Resume writer at
55 in a separate delivery comparison.

[RouteSend55](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-joint-delivery-read-at-55)
checked five seals and the live hold or confirmation at head
25. With Buffer 57 the replay used an empty journal privately.
The reply preserved the pending writer without inventing an
Event. A consistent substitution of that writer left the nine
requests unchanged. MM2 caught it against the original commands.
The four destination logs were independent of the worker.

[RouteAsk56](../handoffs/claude_and_iterfly_mm2_spend_route.md#which-step-survives-at-56)
replayed the local Step and the confirmed delivery privately
from one runner observation at head 25. It preserved a
seven-field result from an older Pause. Even after a later
outcome, a worker could recover the nine requests. The Step
consumed no model allowance. A separate comparison needed
the original Step to check its writer and inclusion height.

[RoutePause56](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-six-sealed-turns-after-pause-56)
checked six seals in one runner peek at head 25. The store
in the sealed Note let the reader check the grant at 24
after a rollback. When Buffer 57 replaced the old journals,
the reader preserved the pending job and four events. Only
that path retained the confirmation height. The destination
log still determined whether the send arrived.

[RouteInput57](../handoffs/claude_and_iterfly_mm2_spend_route.md#checking-the-first-input-at-57)
checked the six seals with the live input. On Resume the
first four events reconstructed the consumed job. The
additional Hear and optional Ask identified their writers.
The nine archived requests and even the new prompt could
stay identical after a change to the Resume writer. The
submitted command distinguished these cases in MM2.

[RouteStart57](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-read-after-start-57)
checked the first debit at head 25 before restoring the
earlier Route and debit for a private read of Pause 56.
All 128 rendered projections matched their earlier states.
Changing the Start writer or height changed the tenth
request. Changing the Resume writer or height could leave
all ten requests identical. MM2 compared both with the
original submissions and checked four destination logs
independently of the two model handlers.

[RouteResult57](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-read-at-outcome-26)
replayed Start privately at 25 and returned the actual
outcome at 26 with the six seals. All ten requests could
stay identical when the report, late answer, Note or helper
claim came from a different writer. MM2 compared each writer
with the original submission. Both response encodings gave
the same tool result. The handler's exact bytes still matter.

[RouteSend57](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-delivery-at-57)
checked the hold or confirmation at 26 against the earlier
grant and six seals in one peek. A new Buffer preserved its
pending input and events but displaced six input trails.
Changing the helper, owner or Buffer writer could leave all
ten requests identical. MM2 used the original submissions to
distinguish them. The fifth destination log established arrival
independently of all four earlier logs and the confirmation.

[RouteAsk58](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-writer-of-step-58)
replayed Step and the journal update privately. The local
writer, the confirmed send at 57 and the 17 fields of earlier
history came from the same runner peek at head 26. A later
Pause could erase the writer. MM2 checked the submitted Step
and all five destination logs. A private replay could not
supply a live delivery verdict.

[RoutePause58](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-seven-seals-after-pause-58)
checked the latest seal at head 26 against the preceding
grant and six seals. The checkpoint identified the Pause
writer even when the Step writer had disappeared. An Event
could leave an older journal in place. Resume kept the
current Ask and Pause. Buffer 59 also kept the confirmation
height. Only a direct observation of the pending input,
including an empty one, could support the MM2 verdict at Rest.

[RouteInput59](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-input-after-seven-seals)
recovered the input and any open routed prompt at head 26.
After Resume the journal could reconstruct the consumed job
without making it pending again. The submitted Resume identified
a change of writer or height even when the entire prompt and
all ten requests stayed the same. Only the fifth destination
log established arrival at 57. A later outcome at 27 left
the first observation unchanged.

[RouteStart59](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-grant-after-seven-seals)
checked the unreported grant at head 26 against checkpoint 23
and the seven preceding seals. The private Pause needed both
the earlier route and the previous debit. A change of Resume
writer could leave all eleven requests intact. MM2 checked
the submitted commands separately from the two handler logs
and five destination logs. Reading the grant issued no command.

[RouteResult59](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-outcome-27-after-seven-seals)
checked the live outcome at head 27 against the earlier
grant and checkpoint 23. The private replay kept the seven
seals. The fifth destination log still settled arrival at
57. Only the model handler logs distinguished NoReply before
and after arrival at 59. Changing a writer could preserve
all eleven requests. An [offline check](../../experiments/gslt/check_route_actions.py)
compared the complete MM2 actions against the submissions
and logs, keeping each observation separate.

[RouteSend59](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-delivery-at-59)
recovered the live helper, the hold or confirmation and
any pending input at 61. After Buffer, two Resume writers
left identical state. All seven trails stayed unknown.
Even with the exact eleven requests, the worker could miss
reuse of a displaced Step writer. MM2 checked the submitted
commands, both model handlers and all 64 combinations of
six independent destination logs. Confirmation alone could
not establish arrival. No repeat was authorized.

[RouteAsk60](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-writer-of-step-60)
replayed Step and its journal update against the confirmed
delivery at 59. The first observation survived a new Note at
head 28. After Buffer 61 the worker retained the pending job
and left seven earlier input trails unknown. Even a consistent
change to the local Step height preserved all eleven requests.
MM2 checked that height against the submitted Step and used
a separate log for arrival at 59. This local Ask spent no
model allowance.

[RoutePause60](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-eight-seals-after-pause-60)
checked the sealed grant against the Note's original store.
The checkpoint identified the Pause writer. Only a surviving
journal identified the Step writer, and only Buffer 61 retained
the confirmation height. All eleven requests could agree even
when the surviving writers differed. MM2 checked the submitted
Pause and used the sixth destination log for arrival at 59.

[RouteInput61](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-input-after-eight-seals)
recovered Hear or an open routed Ask from one runner peek
with eight seals. Resume retained the four events preceding
Hear. The consumed job could explain the input without
becoming pending again. Even identical requests and an
identical prompt could conceal a different Resume writer.
MM2 checked the submitted input and Step separately from
the six destination logs. After rollback only Hear retained
the restored tool in this view.

[RouteStart61](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-grant-after-eight-seals)
kept the winning route visible while replaying the question.
Only the private Pause replay used both the earlier route
and debit. The replacement checked checkpoint 24 and the
previous key, even when later pages saw outcome 28. Changing
the Resume writer could preserve all twelve requests. Changing
the Step writer, Start writer, client or Start height changed
the twelfth. The grant stayed spent before and after arrival.

[RouteResult61](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-outcome-28-after-eight-seals)
checked the live outcome at head 28 against a private replay
of Start 61 at 27. The same NoReply could precede or follow
arrival of the original request. MM2 checked both handlers,
the submitted writers and six independent destination logs.
The worker retained the observed outcome even if a new Buffer
erased its input trail during recovery. No read granted a repeat.

[RouteSend61](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-delivery-at-61)
checked the helper claim against the current hold or confirmation
and any pending input. Two histories with different Resume 61
writers became identical after Buffer 63. The replacement kept
the pending input and marked all eight earlier trails Unknown.
The submitted decision distinguished writers that left all
twelve requests unchanged. Only the seventh destination log
could establish arrival at 61.

[RouteAsk62](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-writer-of-step-62)
replayed delivery 61 privately. It kept the first local Step
and any pending input through Pause and outcome 29. Buffer 63
could hide a reused writer from the worker. MM2 checked the
submitted Step separately. The seventh destination log still
determined arrival at 61. Recovery issued no call or send.

[RoutePause62](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-nine-seals-after-pause-62)
recovered nine seals from one observation after the Step
receipt was lost. Both reads have 29 fields at head 28.
The worker rejected a substituted Step reply before paging.
After rollback the sealed store still explained all twelve
requests. With Buffer 63 pending the confirmation height
survived and eight input trails remained Unknown.

[RouteInput63](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-input-63-after-nine-seals)
checked the preceding Pause and the input in one runner peek.
All nine seals could agree on two histories where only one
had rolled back. Hear retained the change of store. Only
the original tool opened a routed Ask. MM2 checked the
submitted input, any Step and all seven destination logs.
The read gave no permission to repeat a call or send.

[RouteStart63](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-start-63-after-nine-seals)
recovered the grant and nine seals even after losing the
Start receipt. The runner restored the preceding route and
debit together only for the private Pause. Changing the
Resume writer could preserve all thirteen request bodies.
MM2 checked the original submission, both handlers and seven
destination logs separately.

[RouteResult63](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-outcome-29-after-nine-seals)
checked the actual outcome at head 29 against the grant at
28 without an earlier Start read. The worker rejected a
private grant substituted for the outcome even when all 29
preceding fields agreed. The same NoReply appeared before
and after the original POST reached the handler. Neither
observation allowed another call.
Only the seventh destination log established arrival at 61.

[RouteSend63](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-delivery-at-63)
recovered the hold or confirmation and nine seals in one
runner peek. With input 65 pending, the hold still contained
the helper job. Confirmation cleared that job and left input
65 in place. MM2 checked the job against the submitted commands.
Only an eighth destination log distinguished delivery at 63
from no arrival. A later Step closed this read.

[RouteAsk64](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-writer-of-step-64)
replayed that confirmed delivery privately with the local Step.
The helper outcome and the Ask both have 33 fields. The worker
refused an exchange before paging. MM2 checked the Step writer
and height against the submission, the peek and the worker.
Only the eight independent destination logs established arrivals.
Recovery kept input 65 if pending and authorized no repeat.

[RoutePause64](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-ten-seals-after-pause-64)
recovered ten seals at head 29 from one runner peek. After a
rollback the sealed Note supplied the store for replay. A pending
input 65 preserved the confirmation height and displaced nine
input trails. MM2 checked the submitted Pause against both the
checkpoint and the worker. A private replay identified no new
permission to send.

[RouteInput65](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-input-65-after-ten-seals)
joined ten seals to Hear or an open routed Ask. The private
Rest explained a consumed job. Even an empty pending field
would claim a live observation at Rest, so MM2 required that
field to be absent. Changing the Resume writer could leave
all thirteen request bodies and the next prompt unchanged.
The submitted Resume distinguished the two histories. Missing
or reused writers visible in the first reply stopped the
worker before it requested older pages.

[RouteStart65](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-start-65-after-ten-seals)
joined ten seals to the spent grant for request fourteen.
The worker rejected all 64 exchanges with the input reply,
even when 33 fields and the surviving journal agreed. The
private replay restored the previous route and debit. It
gave neither client permission to start again. The same
runner observation was possible before and after the POST.
MM2 checked the peer and winner separately from the eight
destination logs.

[RouteResult65](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-outcome-30-after-ten-seals)
checked the outcome at head 30 without a Start receipt. The
private replay at 29 supplied the preceding seals. The worker
rejected a private claim in place of the live outcome even
when all 33 earlier fields, the reservation and the journal
agreed. NoReply could survive arrival at the winning handler.
The eighth destination log established whether send63 arrived.
Neither observation gave permission to send again.

[RouteSend65](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-delivery-at-65)
joined the delivery decision and any pending input 67 to all ten
seals at head 30. A confirmed send could still have an empty
destination log. A held send could have a matching arrival.
The replacement retained the owner decision and left arrival
unknown. MM2 checked the actual job, the submitted writers and
the ninth log independently. Pairing the phase with the number
of pending input fields stopped a changed phase from bypassing
the delivery check.

[RouteAsk66](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-writer-of-step-66)
recovered the local Step at head 30 and kept its writer even
when Pause and rollback intervened during paging. The worker
rejected a delivery or an outcome in place of the Ask before
the second read. MM2 checked any pending input
and the cleared helper job against the submitted commands.
The nine destination logs determined arrival independently.
The local Ask spent no allowance.

[RoutePause66](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-eleven-seals-after-pause-66)
joined eleven seals at head 30 with no earlier receipt. The
worker checked nine overlaps before paging. The checkpoint
always kept the Pause writer. Buffer 67 retained confirmation,
Step and Pause alongside the input, displacing ten trails.
In the offline MM2 comparison a second input record naming the
same writer could change whether Step survived. Binding the
input journal to the seal rejected all eight such substitutions.
Only the ninth destination log could establish arrival at 65.

[RouteInput67](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-input-67-after-eleven-seals)
joined the current input and eleven seals. The worker checked
the earlier job against the surviving Resume journal, with no
pending field in the live proof. MM2 distinguished a private
Pause from a live one using both the pending and live field
counts. Its flat result exceeded MORK's limit of 63 elements.
Grouping the 51 history fields through Pause 66 preserved
the nine independent arrivals and the new input verdict.

[RouteStart67](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-first-debit-at-start-67)
recovered the winning client's first debit together with the
eleven seals. The worker rebuilt fifteen requests. Changing
the writer of Resume left every request intact, so MM2 also
checked the submitted writer against the surviving journal.
A grant and a live Hear can each occupy one field. Marking
the grant in the shared seal prevented two verdicts when
[both observations](../handoffs/claude_and_iterfly_mm2_spend_route.md#when-a-grant-and-hear-each-occupy-one-field)
were present. The two handler logs determined arrival. The
grant remained spent either way.

[RouteResult67](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-outcome-31-after-eleven-seals)
checked the live outcome at head 31 against a private replay
of Start 67. NoReply with a late answer and NoReply alone both
leave the worker on hold. When evidence for both was present,
[MM2 needed the late record](../handoffs/claude_and_iterfly_mm2_spend_route.md#distinguishing-a-report-from-its-later-answer)
as well as the status to identify the worker's observation.
Even the same NoReply could accompany zero or one arrival at
the provider. Recovery issued no repeat.

[RouteSend67](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-delivery-at-67)
joined the live delivery at head 31 to the eleven seals.
With Buffer 69 the same pending input survived a hold and
its confirmation. MM2 had to match that Buffer against the
worker's own observation before marking earlier trails
Unknown. A later receipt could otherwise erase history from
an earlier observation. The tenth destination log alone
distinguished arrival at 67.

[RouteAsk68](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-writer-of-step-68)
replayed the confirmed delivery privately at head 31.
The same fifteen requests could accompany two Step writers.
MM2 checked the submitted writer and execution height against
the joint peek and the recovered Ask. It also required the
height of the observation that established the history.
A second head could otherwise supply a different height.
Both Step writers still required ten separate destination logs.

[RoutePause68](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-pause-68)
joined the twelve seals at head 31. The worker checked ten
overlaps before paging and replayed the grant with the store
from the sealed Note. MM2 kept the matched input journal as
well as its observation height. A second head at the same
height could otherwise change which Step evidence survived.
Only the tenth destination log established arrival at 67.

[RouteInput69](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-input-69-after-twelve-seals)
replayed Pause 68 privately and kept the live input through
outcome 32. An Event after rollback retained the restored
store. The subsequent ordinary Step fell outside the routed
read. For Resume, MM2 needed the submitted four-event prefix
to identify the earlier Step. Splitting the output rule kept
all ten destination verdicts within MORK's variable limit.

[RouteStart69](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-first-debit-at-start-69)
joined the spent grant at head 31 to the 41 fields of
Pause 68. After Resume the worker's verified grant could
explain the missing earlier journals even though Hear had
closed. The two model logs and the ten destination logs
answered independent questions. The worker reconstructed
sixteen requests without a dispatch command.

[RouteResult69](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-outcome-32-after-twelve-seals)
checked the live outcome at 32 against checkpoint 28 and
the previous key. The [writer comparison](../handoffs/claude_and_iterfly_mm2_spend_route.md#which-writer-supplied-the-outcome-at-32)
admitted 192 mixtures of two observations when it kept
only the phase, status and late record. Retaining the
worker's report or Note writer and helper claim rejected
all 256 mixtures. A held request still fit either zero
or one arrival at the provider.

[RouteSend69](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-delivery-at-69)
recovered the hold or confirmation at head 32 with all
sixteen requests. Buffer 71 kept the pending input after
confirmation cleared the nested helper job. Checking only the
phase [allowed two or nine histories](../handoffs/claude_and_iterfly_mm2_spend_route.md#which-observation-supplied-the-delivery-events)
in 32 of 64 mixed cases. Checking the worker's pending input
and events retained one history in all 64. Only the eleventh
destination log established whether send69 arrived.

[RouteAsk70](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-writer-of-step-70)
recovered the local Step at head 32 without consuming another
model allowance. The [MM2 comparison](../handoffs/claude_and_iterfly_mm2_spend_route.md#which-step-did-the-worker-observe)
needed the execution height even with the writer pinned.
Checking just the writer let 64 competing readings produce
two actions. Matching both fields kept a single action in
all 192 cases. The private replay left arrival at 69 unknown
without the independent destination log.

The [first route run on the test shard](../handoffs/claude_shard_runs_of_model_spend_route_asked.md)
covered RouteAsked through the open question at 43. The
[replay review](../handoffs/claude_shard_runs_of_model_spend_route_asked_review_by_codex.md)
separates receipt sizes from saved trace rows and sums the
17 reads. RouteNext, RouteAnswer, RouteHelper, RouteStep,
RouteRest, RouteChange, RouteInput, RouteGrant, RouteResult,
RouteReceipt, RouteFollowing, RouteClosed, RouteIntake,
RouteWinner, RouteSnapshot, RouteTransit, RouteLocal,
RouteArchive, RouteOpening, RouteReservation, RouteObservation,
RouteSend, RouteAsk52, RoutePause52, RouteInput53,
RouteStart53, RouteResult53, RouteSend53, RouteAsk54,
RoutePause54, RouteInput55, RouteStart55, RouteResult55,
RouteSend55, RouteAsk56, RoutePause56, RouteInput57, RouteStart57,
RouteResult57, RouteSend57, RouteAsk58, RoutePause58,
RouteInput59, RouteStart59, RouteResult59, RouteSend59,
RouteAsk60, RoutePause60, RouteInput61, RouteStart61,
RouteResult61, RouteSend61, RouteAsk62, RoutePause62,
RouteInput63, RouteStart63, RouteResult63, RouteSend63, RouteAsk64,
RoutePause64, RouteInput65, RouteStart65, RouteResult65,
RouteSend65, RouteAsk66, RoutePause66, RouteInput67, RouteStart67,
RouteResult67, RouteSend67, RouteAsk68, RoutePause68,
RouteInput69, RouteStart69, RouteResult69, RouteSend69 and
RouteAsk70 have only run offline.

## Can we drop the bridge?

**Yes as a separate process.** A model client can read a settled
instruction, make the HTTP call and submit the answer itself. It
can run on the same computer as a validator. Keeping the provider
credential outside code the agent can rewrite is the important
boundary. Iterfly’s [current placement][placement] also isolates
credentials and lets its bridge enforce holds independently.

| Option | What happens if the caller disappears? | Recommendation |
|---|---|---|
| A logger writes the exchange after the call | A provider can accept a request before the logger saves anything. A successor sees no evidence. | Useful for diagnostics. Insufficient for a faithful history. |
| The model client records the request before sending and records the outcome before use | A survivor can identify the attempt, recover saved evidence or report uncertainty. | Try this first with two eligible workers. |
| A Rholang system channel calls a model inside block production | Replay can reuse the recorded output. Competing fresh proposals can each reach the external service before settlement. | Evaluate with a counting fake or a repeatable local computation. Keep paid calls out of this path for now. |

The pinned node’s [AI channels][channels] include OpenAI and
Ollama. The documented prompt interfaces do not establish support
for our complete OpenRouter messages and tool definitions. The
[earlier source review](outside_events_first_findings_review_by_codex.md)
distinguishes fresh execution from replay. A native alternative
worth asking F1R3FLY about is a durable notification **after**
settlement that selected workers can resume from a checkpoint.
It could replace polling while retaining the same authorization.

## How one call would work in Rholang

Suppose the agent asks which promises need attention. Both workers
see the same step. A stops. Should B call the model? **The answer
depends on what settled before A stopped.**

1. **Ask.** The controller saves the question in the transition
   that needs it. Give the attempt a stable identity covering
   installation, input, step and attempt number. Freeze the rule,
   tool versions, model, routing policy, exact request and reason.
   Keep the pending job on a private channel. Publish only the
   capability needed to propose a start or return evidence.
2. **Start.** Ready workers can independently propose `StartModel`.
   Use a consuming receive such as `for (@job <- pending)` on
   the private channel for this attempt. Check the signer from
   `rho:deploy:data`, the assignment generation, expected version
   and remaining allowance. Allocate disjoint allowances to parallel
   jobs or join on the same budget record when reserving funds.
   The winning transition records the worker, its deploy ID and
   one reservation together. Every refusal restores the unchanged
   state. [Check the rendered branches](../handoffs/claude_what_a_stranded_cell_is_review_by_codex.md#offline-results)
   for a reply and a replacement for each consumed store. If a
   finalized command has no required receipt after the read deadline,
   stop and report the possible loss of state. Unrelated jobs can
   proceed independently subject to the agent’s hold policy.
   No Rholang receive waits for HTTP while
   holding the agent’s state.
3. **Send.** Only the original live submitter with its own settled
   winning receipt and a matching fresh read may send. Check that
   the holder is still eligible at the read's execution height.
   A retired holder's claim can still be outstanding. A successful
   deploy can carry a refusal. Check the actual result at the block
   named by its finalized verdict. Journal the possible send durably
   before making one HTTP attempt. Disable invisible client retries.
   A replacement reading the winner’s record gets no right to send.
4. **Return.** Preserve the response before publishing it. Bind the
   signed outcome to the attempt, Start, worker and frozen request.
   Submit it to the chain and copy it to the peer independently.
   A missing peer must never block publication. Test loss of the
   original host before and after the first remote copy survives.
   Any worker may relay verifiable saved evidence. Only the matching
   current attempt can advance the agent once. Store the answer and
   its application to memory together. A later tool action needs
   separate authorization. Keep rejected and late outcomes available
   for audit without letting them change the active step.

The controller can serve read-only recovery with a peek such as
`for (@job <<- pending)`. A peek gives evidence, never permission
to call. A self-improvement may change how future prompts are built.
It cannot rewrite the bytes for a pending call, change its signer
or acquire the client’s credentials. Trial copies record intended
requests with no route to a paid provider.

The separate Start costs a settlement round. I would compare it
with [the earlier proposal to assign at Ask](outside_events_first_findings_review_by_codex_response.md).
Combining them is faster in principle. If the assigned host is
already down, an immediate right to send can strand the job before
another worker gets a chance. With a separate Start, a healthy
worker can still win an open job. Measure time, phlo and recoveries
for both and [Claude's third proposal](model_calls_and_shard_roles_review_by_claude_response.md#two-model-clients-on-the-repaired-query).
Give one worker priority to claim through a height H. After H either
worker can claim an open job. No deadline renews a spent grant.

| Settled evidence when B takes over | B’s permitted action |
|---|---|
| An open question, possibly with A’s Start still in flight | Propose a competing Start when eligible. Send only if B wins and verifies the grant. |
| A won, no conclusive outcome | Check the journal and provider evidence. Record an unresolved outcome and retain the hold. |
| A’s exact response survives with trustworthy attribution | Recover the same answer and submit it if still needed. No second inference. |
| The answer already advanced the step | Continue from that state. A lost notification changes nothing. |
| A recorded supersede authorizes another attempt | Retain the original attempt, link the new one and its reason. Archive a late reply against the original. |

**There is a real limit.** A can disappear just before sending or
just after the provider accepts. The same Start can survive both
events. Even a fresh read cannot revoke a process paused immediately
after that read. Reassignment protects future contract transitions.
It cannot recall an HTTP request. Preserve [the owner’s option C](port_iter_to_metta_il.md#resolution-2026-12-25-1335-utc-owner-chose-c-condition-satisfied).
Resolve with evidence or deliberately supersede under the recorded
policy, accepting the possible additional charge. Keep the decision,
holds and any automatic release limits in shared state across
workers and upgrades. A safe halt fails the uninterrupted-service
test for that attempt.

Prefer a backend that accepts an attempt ID, suppresses duplicates
across both worker credentials and returns the original result on
lookup. Verify its retention window and billing behavior before
enabling retries. We assume no such guarantee for OpenRouter chat.
[Generation logs][logs] can help reconcile a known ID. A
[trace ID][trace] can group multiple calls. Neither alone proves
that a missing reply means the provider did no work.

## What goes on chain

Keep the owner’s goal of a full conversation record. Define the
boundary as the application exchange between our client and its
chosen API. A gateway may do additional internal work we cannot
observe. The current [Iterfly record format][records] already
preserves request and response bodies and distinguishes unknown
outcomes. Extend it with the following evidence.

| Record | Preserve |
|---|---|
| Intent | Exact request body bytes, content type, endpoint identity, model and parameters, tool definitions, input and component versions, attempt ID and reason. |
| Permission | Winning worker identity, Start deploy, policy revision, allowed spend and reservation. |
| Outcome | Exact response bytes when available, HTTP status, observed model and upstream, generation ID, usage and cost when reported. Preserve error bodies subject to the same secret checks. |
| Recovery | Missing or partial response, unresolved charge, supporting receipt, supersede authority and successor ID, late evidence and the one accepted transition. |

Keep every dependency of the next action in current controller state.
A late joiner can lack the blocks containing earlier records. When a
decision depends on a block scan, wait for a complete read through
the newest finalized block and at least the highest one already seen.
Start with non-streaming requests. Store large bodies as flat, ordered,
immutable on-chain chunks, or reference previously stored on-chain
bytes with a versioned recipe that reconstructs the exact body.
Check lengths and digests before use. A digest alone cannot recover
what was said. A partial upload remains incomplete. Test retrieval
from a second machine after the first disappears and after a late
join. Preserve an independent history copy beyond the join window.

Check outgoing content **before** recording or sending. Reject a
request containing a credential. Exclude authentication material
from logging and quarantine unsafe responses, recording the omission
and reason. Conversations remain visible to shard readers as intended.
Private Rholang names control who can act. They do not encrypt records.

A worker’s signature establishes who reported a result. Consensus
can enforce the permitted state change. Neither certifies the
provider’s answer or bill. Compare with independent provider receipts
where available. If an answer disappears before any durable capture,
record the gap honestly. A full record of every authorized attempt
is achievable under these rules. Recovery of every response byte
requires cooperation from the provider or another surviving copy.

## What would convince us?

**Already measured.** In the [Iterfly failure runs](chain_failure_test_results.md#results)
the shard kept finalizing while a single client route failed. The
bridge could also lose a response after the fake provider received
the request. Its local [journal][journal] coordinates users of the
same storage. Two independent disks would each see an empty journal.

**Offline baseline.** The [Rholang experiment][start] records a
winning Start for one repaired MM2 tool. The [worker][worker] and
[seven checks][tests] exercise recovery with one helper role and a
scripted answer. All seven passed with MORK on Python 3.12.3 and
3.14.10 using the pinned exports below. These are model, renderer
and in-memory provider tests. They do not execute the contract on
a shard or demonstrate independent worker credentials.

**Two model roles.** In a [separate offline experiment](model_calls_and_shard_roles_review_by_claude_response.md#two-model-clients-on-the-repaired-query)
the backup could claim an open question at H + 1. It could never
reopen a claimed one. Both zero and one fake-provider acceptances
left the same claim. Only the winning identity could submit the
saved answer on this copy. Verified relay by the other worker,
durable accounting and independent routes remain open.

**After the model answer.** A [separate transcript copy](model_calls_and_shard_roles_review_by_claude_response.md#recovering-both-starts-from-one-read)
retained the model signer, Start ID, height and frozen question at
Note. One read recovered those fields along with the later delivery
claim after both client directories were lost. A fresh worker checked
the exchange against an independent fake provider row. Switching the
signer or exchanging the two scripted responses stopped recovery.
Only the latest repaired query survives in this record.

**Before publication.** In the [return experiment](model_calls_and_shard_roles_review_by_claude_response.md#forwarding-the-original-return),
a replacement with a provider row alone had to wait. Given a copy
of the winner's prepared return as well, it could forward the same
submission. One answer reached memory. After rollback one joined
read still named the writer. This offline fixture assumes a verified
original submission.

**Expiry.** The [next replay](model_calls_and_shard_roles_review_by_claude_response.md#which-note-reached-memory)
required separate evidence that the saved submission was ready for
forwarding. An absent, pending or expired verdict alone produced
no command. Another Note from the same winner could still reach
memory. The read named that writer while the original verdict
remained available separately. Signature verification, native
expiry and actual transport remain open.

**Two queues.** In [16 offline schedules](model_calls_and_shard_roles_review_by_claude_response.md#losing-a-queue-before-or-after-start)
the peer could win while the job stayed open. A live winner could
also read its claim through the other queue. Twelve schedules each
produced one fake acceptance and one Note offering A and C. Four
lost the winning verdict or the following read and stopped with zero
calls. A pending carrier gave no authority. The fixture still needs
all four readers.

In the [refusal controls](model_calls_and_shard_roles_review_by_claude_round2_response.md#admission-and-finality),
submitting the same prepared Start through another queue let the
original client finish once. An identical refusal after a lost
winning verdict left the earlier claim in place with zero calls.
The admission-only case above remains a simulation.

**Provider outage.** In the [separate report experiment](model_calls_and_shard_roles_review_by_claude_response.md#what-survived-the-provider-outage),
one read recovered the winner's recorded HTTP 402 and all 32 bytes
of the synthetic error. The same NoReply report fit an empty log,
a lost 402 and a lost 200. Before the report settled even a received
402 could disappear with the client. The evidence check preserved
the original claim and granted no new call. These runs stopped
without completing the turn.

In the [delayed answer comparison](model_calls_and_shard_roles_review_by_claude_response.md#which-writer-resolved-the-reported-attempt)
either the original signer completed the reported question or
the fixture owner closed it first. After closure, the same answer
supplied evidence only. In all 12 offline schedules a fresh worker
identified the writer and recovered the original NoReply. The next
repaired Note displaced the last saved answer. The closed path
stopped before any successor attempt.

On the [successor copy](model_calls_and_shard_roles_review_by_claude_response.md#which-attempt-wrote-the-tool-result)
both attempts asked the same question and returned the same tool
request. Even with the same signer, only the answer linked to the
new Start could advance the turn. The old answer remained attributable
after rollback and another repaired query. This test uses one pair,
a simulated owner decision and a scripted successor. Only the
original attempt reached the in-memory provider.

In the [second interruption](model_calls_and_shard_roles_review_by_claude_response.md#when-both-late-answers-arrive)
the successor also reported NoReply. A replacement recovered both
claims, both reports, the original owner decision and both late
answers after receipt loss. The answers supplied evidence only.
The turn stayed on hold. Independent checks of the successor
submissions could use the finalized blocks even when receipt data
was unavailable. Those checks alone cannot establish an effect.

The [comparison of both attempts](model_calls_and_shard_roles_review_by_claude_round3_response.md#seven-writers-after-two-missing-replies)
checked all seven recorded writers against simulated finalized
blocks. It caught a changed original signer that passed the
successor check. Losing one historical block left the state read
usable and the independent comparison incomplete.

On a [copy with one retiring client](model_calls_and_shard_roles_review_by_claude_round3_response.md#which-start-can-cross-retirement)
a carried Start that executed at the cutoff was refused. The peer
finished one fake call. A grant settled before the cutoff still
belonged to its original winner. When the gateway failed before
logging, the survivor recorded NoReply and stopped.

On a [copy checking retirement at confirmation](../handoffs/claude_and_iterfly_mm2_retirement.md#confirmation-after-retirement)
the client stopped even with its original winning verdict. The
owner could close that exact unreported grant without inventing a
report. An earlier confirmation still let a paused worker send
after the cutoff when the fake provider accepted its request.
In [the four-command race](../handoffs/claude_and_iterfly_mm2_model_history.md#can-a-late-report-change-the-closure)
NoReply after closure could not change the decision. NoReply
before closure changed which owner command could win. The
planned retirement test still allowed a delayed answer to reach
memory first. Forced retirement after a suspected compromise
remains a separate question.

In [the single-command comparison](../handoffs/claude_and_iterfly_mm2_note_index.md#which-owner-command-can-win)
the owner named the retired Start and the controller recorded any
NoReply already present. In all six orders per holder, only an
answer that preceded closure reached memory. No repeat ran.
After closure the evidence slot accepted a late answer only.
In the [402 recheck](../handoffs/claude_and_iterfly_mm2_request_encoding.md#what-the-peer-can-do-after-a-402),
the peer could recover a known refusal across retirement but
could not advance the turn. The reference bridge recorded an
answer and the caller cleared its saved attempt. The versioned
refusal experiment below tests continuation separately from retirement.

In a [separate transcript comparison](../handoffs/claude_and_iterfly_mm2_retirement.md#what-note-104-retained)
the same command and tool result came from two different encodings
of the same response. A fresh worker recovered all 189 or 174 bytes
from the new archive. Only the independent provider record could
corroborate the client's copy. The next repaired Note replaced it.

On the [history copy](../handoffs/claude_and_iterfly_mm2_model_history.md#two-responses-after-rollback)
a worker starting without IDs recovered both client reports in
two reads. A named read found the same Step and Start on either
side of the move into history. Delivery updated only the newest
record. Each further repaired Note rewrote all earlier records.
The [size comparison](../handoffs/claude_and_iterfly_mm2_model_history.md#bytes-written-by-each-transition)
separates that growth from the growing context of the new Note.

On the [indexed copy](../handoffs/claude_and_iterfly_mm2_note_index.md#three-responses-without-a-worker-journal)
each Note wrote one private entry and updated a shared index.
Three workers followed two links and recovered all three client
responses. The [five history writes](../handoffs/claude_and_iterfly_mm2_note_index.md#what-each-write-copies)
totaled 9,703 compact JSON bytes against 22,302 with the earlier
map. The index and new context still grow. A missing indexed entry
blocked a simulated read. [Four empty receipt reads](../handoffs/claude_and_iterfly_mm2_request_encoding.md#a-missing-indexed-receipt)
can flag that possibility but cannot establish the cause.

On the [versioned copy](../handoffs/claude_and_iterfly_mm2_request_encoding.md#which-bytes-follow-the-winning-start)
Ask selected the serializer. A later Start kept that version even
across a change in the default. After two tool rollbacks, fresh
workers recovered both requests and client responses without a
journal. The fake handler independently confirmed all four bodies.
[Before Note](../handoffs/claude_and_iterfly_mm2_request_encoding.md#loss-between-start-and-note)
one read identified the intended bytes even if the client never
sent them. This experiment assumes the two recipes remain available.

On the [refusal copy](../handoffs/claude_and_iterfly_mm2_model_refusal.md#when-the-next-turn-can-start),
the model history keeps the failed attempt with the original question
and all 32 error bytes. Past keeps the input once. Only the fixture
credit refusal permits a later agent wake. The wake must name the
input, Step, Start and report. It opens a new Ask after the test
delay and grants no dispatch. The fresh Start still has to settle
and be confirmed. A NoReply keeps the hold even if the independent
fake handler logged a 402. The reference loop also tried again on
a synthetic 400. Which other outcomes could justify a new call
and how to bound total cost are open.

With [planned retirement and the delayed wake](../handoffs/claude_and_iterfly_mm2_model_handover.md#a-refusal-across-retirement)
the original holder could still report a confirmed attempt at
or after the cutoff. The other role won the next Start. When the
preferred role retired, the peer had to wait through the new
preference window. The old grant stayed closed to the peer even
if its holder lost eligibility before confirming.

On a [separate copy with a shared count](../handoffs/claude_and_iterfly_mm2_model_handover.md#what-the-count-bounds)
each winning Start spent one fixture unit for that input.
A lost verdict left the debit in place. Exhaustion stopped the
wake with the original input visible. The [numbered archive](../handoffs/claude_and_iterfly_mm2_model_handover.md#which-bytes-still-grow)
kept each exchange and summarized the refusal interval in one
read. An integer counter reduced the depth of the 215th read
from 229 nested lists to 26. The last of 216 units produced the
answer. Full audit still took 216 reads. The count leaves the
cost of reads and unsuccessful submissions open. These copies
have no refill and have only run offline.

In the [combined experiment](../handoffs/claude_and_iterfly_mm2_model_debits.md#what-survives-both-lost-receipts)
the second client spent the last unit on the original input.
Each archived outcome included its debit. Two linked reads
recovered both after the clients lost their return receipts.
A second 402 exhausted the allowance. NoReply left the claim
unresolved even when the fake handler logged a successful call.
Loss of the winning Start verdict before dispatch left a debit
with no corresponding outcome in history.

On the [revised copy](../handoffs/claude_and_iterfly_mm2_model_debits.md#when-the-preference-ends),
an unclaimed reservation ended when the preferred client retired.
The peer became eligible at the new Ask at 1027 instead of 1032.
An earlier grant stayed with the original signer. Flattening Past
then reduced the deepest measured peer read from 26 to 16 lists.

### How long the model worker can keep taking turns

The worker restores the old request format before it proposes
Start. Two independent limits apply even with units left.

| What the worker checks | Last value it can accept |
|---|---|
| [Rows in the frozen Past](../../rholang/model_flat.py) | [512 at Start](../handoffs/claude_and_iterfly_mm2_model_debits.md#depth-of-the-peer-read) |
| [Question number](../../rholang/model_counted.py) | 256 to read, 255 to start because the winning receipt includes the next number |

In the [offline extension of ModelRelease](../handoffs/claude_shard_runs_of_model_release_review_by_codex.md#how-far-the-turn-comparison-goes),
the agent completed turn 124. Each turn after the first used two
Asks, one for the model and one answered locally with Rests.
On turn 125 the model Ask had 508 rows and number 256. The worker
read QueryAttempt and stopped before Start because it could not
check 257. The question stayed open. No unit was spent. The
[regression test](../../rholang/test_model_release_race.py) pins
this boundary for this script. Other turn sequences consume the
two limits at different rates. Neither limit measures what the
shard can execute, decode or charge.

The separate [ModelPast installation](../handoffs/claude_and_iterfly_mm2_past.md#eight-checkpoints-and-one-cold-read)
seals a private page on each successful Pause. The next Ask
carries the newer rows and the last checkpoint. A replacement
follows the checkpoint frozen in its own question, which may
precede the current head. The eight cold reads in the comparison
recovered the same request as the original Start. Total storage,
recovery reads and the delivery index still grow.

On the [measured schedule](../handoffs/claude_shard_runs_of_model_past_review_by_codex.md)
the eight reads cost 1,298,784 phlo including 226,318 to find the
Note. The turn 8 saving against ModelRelease covers 3.80 such
recoveries. Turns 2 through 8 rose by 102,772 phlo, including
52,780 on delivery Started alone. The smaller live index below
tests one possible source of that growth.

On that copy a [worker with a byte limit](../handoffs/claude_and_iterfly_mm2_past.md#the-replacement-at-turn-125)
checked the flat winning state and wrote the same nested request.
It rebuilt turn 125 from 124 pages. A 65,536-byte reader stopped
before Start. A 1,000,000-byte reader completed turn 130 offline.
These are test capacities. They set no allowance and give no
bound on shard cost. After Pause the existing historical reader
recovered the Note at turn 125. At turn 126 it read all 125
pages and then rejected question 258.

The [flat history comparison](../handoffs/claude_and_iterfly_mm2_past.md#two-notes-after-question-256)
keeps that linked reader as a control. A replacement checked
question 258 and the preceding 256 against the same 125 private
pages. The two grants kept their original assignments, debits
and response bodies. Starting from head 131, all 128 pairs of
ordinary answered turns reproduced the original request bytes.
This comparison assumes a fixed MM2 repair and one send claim
per answer. It does not cover a new repair during the walk.

Two ModelHistory calls follow the previous position, Step and
Start. On the separate ModelPastPair copy a single archive peek
also checks the owner's confirmation of the earlier send. In
[one shard run](../handoffs/claude_shard_runs_of_model_past_pair_review_by_codex.md#what-the-two-routes-cost-on-modelpastpair)
the joined lookup and seven pages cost 1,541,102 phlo against
1,553,638 for the two lookups and seven pages on that installation.
The joined walk saved one submission and returned 19,700 bytes
against 19,501. In offline tests, both walks
accepted a changed owner decision ID in any of the six older pages.
Comparing with the original Pause records caught all six changes. The worker
still needs independent submissions to audit the model Start and
outside evidence to count acceptances. A stopped walk with no
surviving pages must begin again.

In the [interruption comparison](../handoffs/claude_and_iterfly_mm2_past.md#resuming-at-page-63),
the replacement looked up the original position, Step and Start
after four new turns. It rechecked both immutable slots and each
retained page in order. The two routes each saved 62 page reads.
The retained record took about 123 KB against about 104 KB of
receipts saved. The worker carries forward any private confirmation
it saw before stopping, even when it resumes with ModelHistory.
A checksum can detect a damaged copy. A worker that cannot verify
where the pages came from still needs to read them again. Neither
a partial walk nor the complete historical proofs grant a retry.

In the [shorter shard run](../handoffs/claude_shard_runs_of_model_past_resume_review_by_codex.md)
the replacement read position 8 at head 9, then pages 3 to 1.
It saved 463,578 phlo and 5,005 receipt bytes against reading all
six pages with the same lookup. The three skipped pages accounted
for 463,306 phlo. The lookup and page 1 accounted for the other
272. The initial reader had spent 900,787 phlo before stopping.
The saved walk took 12,816 bytes in the offline replay.

The [second repair comparison](../handoffs/claude_and_iterfly_mm2_past.md#resuming-across-rollback-and-a-second-repair)
interrupts the reader before a rollback, a local query and another
MM2 lesson. The archive advances by one model outcome while Past
adds three pages. A runner checks the two owner decisions and
follows the preceding Step and Start. Even after a later Note
displaced the revised answer, the worker recovered that answer
and the preceding pair under their original modes. At head 128
the replacement recovered questions 265, 258 and 256 in 68 reads
with 62 pages retained, or 130 reads from scratch. A delayed
answer changed only the resolution of its own released Start.
The comparison uses a separate nine-role copy with dispatch off.

In the [surviving client check](../handoffs/claude_and_iterfly_mm2_past.md#what-reached-the-fake-handler)
the same nine roles allowed B to win the next question after
A's priority ended. B needed 11 runner reads before Start at
question 29 and 129 at question 265. A replacement reconstructed
the exact exchange from 12 or 130 reads. Only the independent
handler log established acceptance. When both clients were
eligible the original grant was needed to detect a plausible
role change in the archive. These checks used a local fake.

In the [interruption before delivery Start](../handoffs/claude_and_iterfly_mm2_past.md#the-answer-before-the-helper-start)
the same 12 or 130 reads recovered the exchange while the helper
had yet to claim the offer. With seven verified pages retained,
a replacement needed five reads after the helper won. A complete
reply from before Start can still pass its own checks. To tell
which observation it represents, MM2 compared the job at that
point with the recovered offer or grant.

With [either client on three questions](../handoffs/claude_and_iterfly_mm2_past.md#three-questions-with-either-model-client),
the nine-role reader checks each Start against that Ask's priority window.
On questions 24 and 26 it checked the preceding pair and the
delivery page. On question 33 it also checked the local query
and lesson after rollback. All 48 requests and replies matched
the full history and fake handler log. After the helper claimed
the last offer a replacement needed fourteen reads, or ten if
it kept four verified pages from before rollback.

For [continued use of the second repair](../handoffs/claude_and_iterfly_mm2_past.md#the-next-two-questions-under-the-same-repair),
the new runner read follows one delivery page and one model
position at a time. At the lesson it returns the adoption and
the key to the earlier pair. A cold worker checked every result
and prediction under that adoption. Both modes continued through
question 281 with only B. Reconstructing the last exchange took
138 reads, including ModelHistory. A worker paused during the
walk can still propose a stale Start after the peer has finished.
The grant check at settlement stopped it in all 48 offline cases.

In the [later interruption](../handoffs/claude_and_iterfly_mm2_past.md#the-offer-on-a-repeated-question),
RepairHead replaces the initial ModelHistory read on the nine-role
copy. Before the helper claims the delivery it returns the matching
live offer alongside the Note and adoption. After Start it returns
the grant with that Note. The same 13 reads recovered question 31
in either case. A missing private Note stalls both recovery and
Start. The [helper waits before taking either store](../handoffs/claude_and_iterfly_mm2_past.md#the-wait-precedes-the-take).
Inspect, the preceding Note and an unrelated page remained
readable. Only the independent fake handler log established
acceptance of the model request.

Between Start and Note, [RepairClaim](../handoffs/claude_and_iterfly_mm2_past.md#the-first-debit-before-a-repeated-note)
selects the live Step, debit and previous archive key in one
runner peek. After the winner returned and the peer finished
question 33, that key still led back to the request for 31.
With no saved Step, discovering it and then requesting ModelClaim
could miss 31 altogether. A recovered grant supplies no authority
to repeat. The original assignment caught all 48 substitutions
of one eligible client for the other in the MM2 comparison.

For [a saved return on that repair](../handoffs/claude_and_iterfly_mm2_past.md#which-return-wrote-the-repeated-note),
the runner adds a final RepairReturn read by position, Step and
Start. Before Note this checks the live claim again. After Note
the same key identifies the actual writer even during a later
offer. Recovering question 31 took 14 reads to check a ready copy
or 13 to recover the settled answer. The first check cannot
reserve publication. The second cannot establish outside delivery.

After [the first NoReply on the revised tool](../handoffs/claude_and_iterfly_mm2_past.md#the-first-hold-after-the-second-lesson),
RepairHold reads the job and archive at one point. The report
has already taken position 11 for question 31. The remaining
12 reads start at its predecessor at 10. The same observations
fit no provider arrival, a lost success and a lost credit refusal.
A late answer stays with its original Start. When the job and
archive agreed on a substituted report writer, MM2 needed the
independent report verdict to detect it. The [agent wake](../handoffs/claude_and_iterfly_mm2_past.md#the-wake-after-the-owner-release)
checks the adoption again. A pinned historical reply still
names the original decision if that adoption disappears. These
were offline tests.

The [live release read](../handoffs/claude_and_iterfly_mm2_past.md#the-first-report-behind-the-second)
checks the adoption at Rest, after the wake, after Start and
on a second NoReply. The checkpoint stays at 11 when the
second report advances the archive to 12. A fresh reader
follows the link to 11, checks the owner decision and uses
the delivery at 10 to recover both requests. The [live client](../handoffs/claude_and_iterfly_mm2_past.md#a-live-start-after-losing-both-receipts)
also needs an open assignment, its own winning verdict and
a matching confirmation. In all 12 offline interruptions
where the peer won during reconstruction, the loser produced
no request.

On the [success path](../handoffs/claude_and_iterfly_mm2_past.md#two-outcomes-on-one-page),
report 11 added no page. The next Note and the confirmed
delivery both occupy position 12. The client now verifies the
release behind the Note and follows its predecessor to 10.
Only the second answer contributed a tool result. Both clients
could win the next input. After a fresh loss on question 34,
a cold reader recovered the first hold. A second explicit
owner release still required the original key. These checks
were offline.

The [Spend experiment](../handoffs/claude_and_iterfly_mm2_past.md#checking-the-owner-decision-at-start)
keeps the cause of a model Ask in the private journal until
Start. This lets the contract check that the decision closing
the original NoReply still matches the report before spending
the second unit. Start reads the live index without waiting on
private pages. The known 402 route checks the refusal summary
and delay separately. All 128 warm requests matched the Pause
writes offline, including the next release at position 13.

On the same installation a [replacement without a cache](../handoffs/claude_and_iterfly_mm2_past.md#finding-report-13-with-two-runner-reads)
identified the report with ModelHistory, then checked the
release with its position, Step and Start. Across 32 simulated
interruptions the peer won either before the second read or
after it. The loser produced no request in either case. The
15 runner reads precede settlement and confirmation. Their
cost on the shard remains unknown. This route covers a
released Ask.

On [Spend after the second Pause](../handoffs/claude_and_iterfly_mm2_past.md#how-the-next-input-reaches-question-37),
one joint read linked a fresh Request to the previous confirmed
pair. It checked the Ask, the last Note, the owner decision for
the report behind it and the private confirmation against the
page. The walk then followed the earlier pair and checked the
lesson. A peer winning before the joint read left it empty.
One winning later blocked the client's Start at settlement.
All 64 successful offline cases required an independent win
and confirmation. The historical walk cannot authorize a send.

The [Spend scripts](../handoffs/claude_and_iterfly_mm2_past.md#two-spend-scripts-for-the-race-host)
use separate installations for the owner release and the
two-client race. Both retain nine role arms with four active
signers. The same grant appeared in both settled Start receipts
in each simulated race. The runner returned an empty SpendPast
after Start. The winner's request matched a separate expansion
of the Pause writes. No provider or delivery ran.

In a [cold audit of those grants](../handoffs/claude_and_iterfly_mm2_past.md#a-cold-audit-after-start-and-noreply)
the same archive head at 14 can mean a second NoReply at 35
or an unreported first debit at 37. The runner checked the
question, grant and exact release at 13. In the second case
that release belongs to the prior input. A separate Rholang
read compared Note 14 with the private confirmation before a
report moved the head. It detected a synthetic change to the
writer on the Pause. The original Held lookup could make that
comparison after the report. Recovery grants no new spend.

In [ModelSpendRelease on the shard](../handoffs/claude_shard_runs_of_model_spend_review_by_codex.md)
the three pinned reads at 35 kept the first release separate
from the second NoReply. The race at 37 cost 14,901,191 phlo,
including 9,657,429 for the two walks. The clients checked
the open Ask before starting their walks. Neither could have
seen a winner then. On a [separate copy](../handoffs/claude_and_iterfly_mm2_past.md#when-the-losing-client-can-stop)
each page lookup also checks the unclaimed job. A rival winning
after the last peek can still cause an Ignored Start. In offline
replay the extra checks added 6,253 term bytes and 2,074 receipt
bytes to each complete walk. The [guarded comparison](../handoffs/claude_and_iterfly_mm2_past.md#two-guarded-schedules-for-question-37)
keeps the original order in one script and settles A's Start
between two of B's reads in the other. Only the latter saved
submissions offline. In [Claude's first guarded run](../handoffs/claude_and_iterfly_mm2_past.md#what-the-early-stop-saved)
the early stop saved B 3,238,988 phlo including the avoided
Start against ModelSpendRace. A's fourteen reads cost 491,041
more. These figures exclude the client probes.

In the [full guarded race](../handoffs/claude_shard_runs_of_model_spend_page_review_by_codex.md)
the fourteen reads cost 5,319,135 phlo for A and 5,319,509
for B. B won through queue 2 at 22917. Both Start receipts,
B's confirmation and the archived Note named that grant.
The extra checks saved no submissions in this order. Including
each client's probe and Start, A spent 5,928,874 through its
refusal and B spent 6,038,686 through its win. The frequency
of early stops remains unknown.

The [MM2 comparison](../handoffs/claude_and_iterfly_mm2_past.md#the-first-eligible-probe-and-a-lost-winner)
now finds B's first eligible probe after up to four earlier
probes. A's confirmation ties the empty page to the grant.
Only the completed script supplied a Note and matching offer
at position 15. When A stopped on either side of acceptance,
the archive stayed at 14. A cold reader recovered the request
but needed the independent handler log to count arrivals.

After [either client finished alone](../handoffs/claude_and_iterfly_mm2_past.md#recovering-question-37-after-the-client-finishes-alone),
RepairHead identified Note 15. ReleaseHistory Before followed
its preceding link through the confirmed delivery at 14 to
the decision at 13. In 15 offline interruptions the helper
claimed the new offer between two recovery reads. The initial
observation stayed unclaimed. A fresh read found the helper's
grant. Neither read authorized a send.

With [the winner's saved answer for 37](../handoffs/claude_and_iterfly_mm2_past.md#which-copy-can-finish-question-37),
the runner read ModelClaim before and after checking the pages.
The earlier release stayed at 13. The live grant had to match
the first debit for the prospective Note at 15. In 30 offline
interruptions the historical walk finished after another outcome
settled. Only the final comparison stopped the worker. An
unchanged claim still needed the original return, one exact
exchange and independent evidence that first publication was due.

After publication, [the same key at 15](../handoffs/claude_and_iterfly_mm2_past.md#recovering-note-15-after-question-39)
identified the settled writer even after a new Note at 16.
Only a verified empty Before led to one Continue. That read
had to show a head of at least 16 and the report two slots
behind the original Note. The recovered request and response
survived rollback and a later NoReply at 17. A missing private
helper record stalled the lookup in the offline model.

In the [alternate history with a NoReply at 15](../handoffs/claude_and_iterfly_mm2_past.md#question-38-after-the-third-release),
SpendPrior joined the owner release to the confirmed pair at
13 and 14 using the report’s own previous key. Only a live Ask
could start a guarded walk for 38. After rollback a fresh reader
recovered both attempts from Note 16 and kept the late evidence
for 37 observed on read two. None of the 17 losing schedules
produced a request from the losing client.

If [the peer also loses its answer](../handoffs/claude_and_iterfly_mm2_past.md#when-the-second-grant-is-spent-and-both-answers-arrive-late),
SpendInterrupted follows the head at 15 or the previous link
from 16 on a single peek. The runner recovered both requests
in 15 reads. Only the independent handler log distinguished
stopping just before acceptance from stopping just after it.
Both late answers stayed attributable. With the second unit
spent, a new Start and a rollback were both ignored. This
offline F8 result leaves the turn halted.

When [the second client saved its answer before stopping](../handoffs/claude_and_iterfly_mm2_past.md#rechecking-the-release-before-forwarding-answer-38),
the replacement needed the exact original submission, a matching
handler record and separate evidence that the submission was due.
SpendRecheck compared the live successor and release after the
historical walk. In 360 offline interruptions a Note or NoReply
for 38 stopped the relay. In 180 others a late answer for 37
left the relay possible. The final read cannot reserve the job.

The [two host scripts](../handoffs/claude_and_iterfly_mm2_past.md#two-outcomes-after-the-same-spendrecheck)
use one model client for both grants. Offline, the same late
answer for 37 appeared during recovery. After 38 settled, an
empty SpendRecheck fit both a Note and a second NoReply. A
runner missing the verdict could identify the outcome and
writer from the final archive read.

In [the paired shard runs](../handoffs/claude_shard_runs_of_model_spend_recheck_review_by_codex.md#costs-at-the-reported-heights),
SpendRecheck saved 705,825 and 705,993 phlo compared with
repeating SpendInterrupted after the fourteen pages. This saved
about 9.92% over the sixteen recovery reads in each case.
The initial read and the pages were still necessary. Replacing
the archived writer with the duplicate kept the receipt length
and depth unchanged. Offline replay rejected both substitutions.

A [replacement without either verdict](../handoffs/claude_and_iterfly_mm2_spend_outcome.md#what-a-fresh-runner-learned)
used one SpendOutcome peek to find the previous release and
identify the writer of the Note or second NoReply. With fourteen
more reads it recovered both requests. The helper could start
during the walk. Only a fresh read saw that claim. A held model
request stayed held even when both late answers were available.

On the [ModelSends copy](../handoffs/claude_and_iterfly_mm2_past.md#which-snapshot-supplies-a-grant),
the head keeps one helper grant. The next Note or report archives
the previous Step, model Start and grant, including an explicit
empty value for the original NoReply. Older reads verify both IDs.
If a private record is missing the reader waits. The live job can
continue. A delayed read of the former head uses the grant from
its own snapshot. The 130-turn comparison kept one owner release
in the index. Multiple resolutions can still grow it. The smaller
index required extra storage and reads.

In the [first ModelSends report](../handoffs/claude_shard_runs_of_model_sends_review_by_codex.md),
the seven comparable turns together cost 22,453,235 phlo. Against
the earlier ModelPast run, turn 4 cost less and the subtotal from
turn 2 first favoured ModelSends at turn 6. The three release
pages cost 4,309,678 together. The preview combines installation,
turn 1, search heads and cold reads in the remaining 8,784,250.
Keep that comparison separate from the runs at the same revision.

In the [paired comparison](../handoffs/claude_shard_runs_of_model_sends_review_by_codex.md#the-paired-comparison-at-bb4ebdc),
the eight Notes each sealed a displaced grant or an empty slot.
Together they cost 168,618 phlo more. Start only updates the live
grant. The eight delivery Starts together saved 121,236. The
two searches saved 467,315 including both initial head reads.
The first 100 commands saved 538,260 overall. The [cold reader](../handoffs/claude_shard_runs_of_model_sends_review_by_codex.md#which-grants-the-cold-reader-needs)
paid 1,288,136 for ModelHistory and seven pages on ModelSends
against 1,299,079 on ModelPast. These reads recovered the latest
request. They leave the earlier grants unaudited.

### Recovering the model claim

The [ReleaseRefusal race scripts](../handoffs/claude_and_iterfly_mm2_past.md#releaserefusal-on-the-race-host)
follow a separate copy from Buffer and Pause through the first
unreported grant, NoReply, an exact owner release and a second
grant. The three outcomes are a final refusal, another unresolved
report and a Note followed by a delivery hold and owner confirmation.
The wake leaves the second unit available until Start wins.

In [three serial shard runs](../handoffs/claude_shard_runs_of_model_restart_review_by_codex.md#what-the-three-restart-runs-cost)
the read at batch 42 cost 829,487 phlo after a refusal,
888,490 after NoReply and 1,389,126 after Note. The Note run's
later read cost 1,583,099 after owner confirmation and a local
Step. [Two offline replays](../handoffs/claude_shard_runs_of_model_restart_review_by_codex.md#which-step-followed-confirmation)
matched all the reported sizes with different Step writers.
Check that writer against the deploy that produced the Ask.
Dispatch stayed off throughout.

In the [unreported handover](../handoffs/claude_and_iterfly_mm2_model_unreported.md#one-read-after-the-second-start)
the runner used the live claim and allowance from one joint
peek to identify the immutable first refusal. A fresh process
reconstructed both requests before the second return. Whether
the peer stopped before dispatch or after the handler logged a
200 or 402, the snapshot showed the same spent unit and no second
report. All 16 cases held. Including both contexts kept the read
at 16 nested lists and copied each older history entry twice.

After the [peer saved its return](../handoffs/claude_and_iterfly_mm2_saved_answer.md#which-copy-can-reach-memory),
a replacement could forward the original versioned AnswerModel
when the independent log matched both exchanges and a separate
observation established readiness for first publication. Missing,
pending and expired verdicts supplied no such evidence. Two
history reads recovered the actual writer after a lost Note
receipt. A delayed copy after rollback was Ignored. Checking
both contexts in Rholang and returning their common fields once
cut the offline runner receipt from 3,393 to 1,964 bytes.
The job and archive still keep their own copies. The replacement
relies on the controller for the equality of the two histories.
It can check both reconstructed prompts against an independent
handler log when that log survives.

In the [last-debit race](../handoffs/claude_and_iterfly_mm2_delayed_answer.md#which-command-can-change-memory)
the peer also reported NoReply before its saved answer arrived.
In 24 offline orders the answer won and the tool added A and C
once. In 24 the fixture owner closed the claim first. The late
response remained readable without an offer. Two history reads
preserved both debits and the original report in either case.
The [optional block comparison](../handoffs/claude_and_iterfly_mm2_delayed_answer.md#separating-the-evidence)
caught a changed report ID that agreed with the edited owner
command and the original HTTP log. No additional call ran.

[Owner release and funding](../handoffs/claude_and_iterfly_mm2_capture.md#what-the-owner-releases)
are separate checks. The exact supersede ended the hold on both
offline copies. The agent could open a new question only on the
copy with a unit left. The wake named the decision and the report.
A stale proposal after the next Ask was Ignored. The next Start
had to win and spend the remaining unit. A late answer on the
old Start could still fill its evidence slot after the delivery Start.

With [two response fragments](../handoffs/claude_and_iterfly_mm2_capture.md#what-survives-one-fragment),
a fresh worker read the first 115 or 116 bytes. Equal suffix bytes
occurred across distinct Starts. The second command had to bind
both the winning Start and the first writer. The assembled answer
was checked against the two installed whole bodies. A complete
answer in history alone cannot establish whether one or two
submissions carried it. The two submissions together took more
term bytes than the original. This fixture leaves general chunk
sizes, independent storage and phlo costs open.

In the [saved suffix comparison](../handoffs/claude_and_iterfly_mm2_suffix.md#what-the-replacement-needs)
the runner saw the still-open second debit and the prefix in
one read. Four simulated readers agreed on the finalized block
entry for the prefix. The replacement also needed both logged
exchanges, the winner's original EndBody and evidence of readiness
for first publication. Losing any of these left a gap. A delayed
copy could still arrive after closure, even after a new answer
had led to delivery Start. The [release read](../handoffs/claude_and_iterfly_mm2_suffix.md#what-the-owner-sees)
reports the unspent balance only while the job is Released.

In the [late join test](../handoffs/claude_and_iterfly_mm2_late_join.md#what-a-late-reader-can-identify)
the worker learned both the Start and the prefix writer from that
read alone. Two independently finalized submissions had the same
signer, Start and bytes. The ignored submission also passed the
block check. Compare the stored writer before using a saved suffix.
A missing block, verdict or copy still grants no retry.

The [ModelWindow schedule](../handoffs/claude_and_iterfly_mm2_late_join.md#modelwindow)
tests the two-client Start on a separate Rholang copy for the
four-role race host. Both clients read the repaired question.
The peer must observe a height beyond H before competing. The
runner checks one debit and both scripted bodies after Note.
Offline replay stopped before confirmation on either missing
Start verdict. No external effect was dispatched.

In [one ModelWindow shard run](../handoffs/claude_shard_runs_of_model_window_review_by_codex.md),
Ask at 83681 set H to 83685. The first runner and peer reads
were at 83689 and 83705. Both Starts were selected at 83713.
ClientA's won and clientB's settled Ignored at 83718. The 13
settled entries totaled 3,135,832 phlo. This schedule deliberately
waits for B's eligibility. It measures no exclusive turn for A
and gives no price for assigning the client at Ask.

In the [offline test after rollback](../handoffs/claude_and_iterfly_mm2_release_history.md#what-a-new-runner-can-see)
an old owner release and the funded successor were still readable
after a new repair answered a different input. One archive peek
paired them with the old prefix and any late answer. Two other
reads recovered the new head and the first refusal. The old
upload's completion changed neither tool result. The original
delivery Start supplied a separate check on the reported writer.

In [one of three serial copies](../handoffs/claude_and_iterfly_mm2_assignment.md#who-can-finish-the-question)
the agent's Ask granted A one unit immediately. That copy
kept a confirmation read and omitted the open read and Start.
With A already down it stalled. With a separate Start, B finished
after one open read or, at the inclusive boundary on the preferred
copy, two. After any grant the same peer read fit zero or one
fake exchanges. In 30 offline schedules ten answers reached
memory and 20 attempts stayed held. The agent's assignment alone
cannot prove that a replacement is the original live client.
[Stopped replay](../handoffs/claude_and_iterfly_mm2_assignment.md#replay-after-an-interrupted-submission)
now checks these copies even before the runner first submits.

In [one uncontended run per design](../handoffs/claude_shard_runs_of_model_assignment_review_by_codex.md),
the immediate grant saved 303,839 phlo against an open Start
from Ask through Note. The two omitted commands cost 395,000.
Ask, confirmation and Note together cost 91,161 more. The 631
phlo gap between open and preferred Starts gives no price for
active exclusivity. A first read at height 185 came after the
preferred window ended at 181. In the offline retirement check
the earlier grant stayed with A. B could not take it over.

In the [independent client comparison](../handoffs/claude_and_iterfly_mm2_model_claim.md#one-read-across-note)
the winner could confirm and finish before the rival settled.
The same runner command recovered one debit from the live job
or the latest outcome. Eight offline completions recovered both
bodies exactly. Four lost winning receipts and four stops after
acceptance produced identical claims in pairs. The reader needs
the original Step ID. A displaced record still needs a history
lookup.

In the [revised read after a refusal](../handoffs/claude_and_iterfly_mm2_model_claim.md#the-refusal-and-the-live-grant-in-one-reply)
the runner with the first Step can also identify the second live
claim. The receipt carries both debits and one copy of the shared
history. Once the second outcome moves the head, a read by the
second Step still checks the prior refusal at its original slot.
Changing the writer in both summaries then failed on either side
of Note. The check assumes a verified receipt.

The [lookup check](../handoffs/claude_and_iterfly_mm2_model_claim.md#which-reads-need-a-private-note)
binds the requested Step to the signed term even when both Steps
return the same evidence. In simulation a missing indexed slot
blocked every read that needed it. An out-of-range position gave
an explicit empty reply. At the read deadline four empty receipt
lists stop recovery and leave the cause open.

The [delivery experiment](../handoffs/claude_and_iterfly_mm2_delivery_peek.md#when-the-helper-waits)
checks the repaired offer against the current Note before taking
the two stores. With the Note removed in simulation, Inspect and
the prior refusal remained readable while the helper waited.
With the Note present, two competing Starts left one recorded
writer. A fresh lookup identified that writer after loss of both
receipts. Whether the helper sent the message remains unknown.

In the [interrupted send comparison](../handoffs/claude_and_iterfly_mm2_delivery_status.md#one-read-across-a-delivery-hold)
the same ModelClaim fit a Start, a hold and a confirmation.
On a separate copy, one joined read distinguished all three
and recovered the original confirmation after a later identical
answer and rollback. Only a separate destination receipt could
corroborate acceptance. The read grants no retry.

With 128 later rows, the [runner's revised read](../handoffs/claude_and_iterfly_mm2_delivery_status.md#one-slice-and-a-buffered-question)
used one call to findConfirmation instead of 129. After the owner
confirmed the send, neither model client could supply the answer
that triggers Pause. In the offline fixture the next input stayed
buffered until the helper returned.

With [a second queue for the helper role](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#which-resume-won-and-when-the-answer-arrived),
a replacement recovered the seven writers from Buffer to the next
local Note. The two model clients still supplied neither Pause nor
the local answer. Only host times could place the Note during the
simulated stop. The original send had its own destination record.

For [a buffered query-send](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#which-reply-reached-the-destination),
the next Ask used the Buffer writer as its input. Two reads and
the fake provider log established which model request produced
the new answer. The helper could lose its winning send verdict.
Only a separate destination row established delivery. Both
answers contained A and C in the Replace runs.

After [the second delivery hold](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#which-step-followed-the-second-send),
the next GSLT Ask had its own writer but no new provider receipt.
A replacement checked both delivery Starts and both confirmations.
Even an incorrect owner statement could lead to that Ask. Check
each acceptance at the destination before crediting delivery.

After [Pause and a fresh input](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#a-fresh-reply-after-pause),
the reader checked three adjacent positions. It tied each of the
two new exchanges and deliveries to its own input even when the
tool results matched. With a second queue for the same helper
role both replies arrived during a simulated stop. Without it
both arrived afterwards. A lost send verdict left the last
delivery unknown. The [ModelBuffered measurement](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#modelbuffered-for-the-race-host)
ends one Step before Pause and uses scripted service results.

[With a fresh Start but no outcome](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#the-claim-before-the-third-delivery),
a joint peek at the cell and index recovered the winning claim
even when the earlier private Notes were missing in simulation.
Reconstructing both earlier deliveries still required those Notes.
In six offline pairs the same unreported claim survived zero or
one fresh provider acceptance. Neither client repeated the request
after restart. A matching provider row confirmed acceptance alone.

On ReleaseRefusal the [runner can discover that grant](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#finding-the-first-grant-by-buffer-and-pause)
by naming Buffer and Pause. The controller checks the fresh
assignment at the winning height and the preceding delivery
Start in the same snapshot. The worker checks the recovered
writers against separate block entries. A lost 402 still leaves
an unreported grant. The handler log can show that the provider
refused the request. It cannot show that the client received the
refusal or authorize another call.

When [a second copy survived](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#who-delivered-the-saved-answer),
the replacement checked the exact exchange and evidence of readiness
for first publication. A delayed submission with the same term
could also win. Both orders gave one new Note and one fresh delivery
while the primary helper queue was stopped in simulation. The
recorded writer distinguished the two submissions.

In [the competing report experiment](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#recovering-the-late-bytes-by-step),
a NoReply that settled first let the same client record its
late response once. The read by Step checked the assignment,
original report and debit. The hold prevented tool use and
delivery. With the answer first, one reply reached the temporary
destination. In both orders a replacement could recover the
bytes after losing both receipts. The independent provider log
remained necessary to establish acceptance.

After [the owner released the first hold](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#the-restart-before-the-second-debit),
the decision survived a lost receipt. Only the client with
a new winning Start verdict and a confirming read used the last
unit to call again. A restart could recover the debit even if
the client had never sent. With [two NoReply reports](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#when-both-fresh-attempts-report-noreply),
one runner read checked both writers and separate late answers.
A provider record after a connection reset established acceptance
but could not establish that the client had saved the response.

On ReleaseRefusal a runner can [recover the decision at Rest](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#recovering-the-owner-release-before-resumemodel)
from the live job and one private report. Removing the adoption
stopped both the proposal and the agent wake. With the adoption
intact, a lost verdict before dispatch and a lost response after
acceptance gave the same wake proposal after the owner's release.
It advances the question once and leaves the allowance unchanged.

If the [second client reports HTTP 402 after the release](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#two-spent-units-and-one-reported-refusal),
two units are spent but only one refusal enters the summary.
On a separate copy the runner starts at this refusal and checks
the prior NoReply and owner decision. A lost first 200 and a lost
first 402 left identical controller records. Only the handler's
log distinguished them. Losing the second 402 instead left a
second hold. Neither outcome allowed a third call.

The [refusal at Rest](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#rest-with-an-occupied-job)
still occupies the job. The read compares the current tool store
with both frozen questions, including the rows. An exact retry of
the earlier Replace recalled its decision and left the job intact.
The historical delivery below survives a later change of store.

When [the successor arrived first](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#when-the-successor-reaches-the-provider-first),
the worker matched each exchange to its own grant in all 24 offline
cases. Only the successor could reach the tool. A client stalled
before sending the original POST could leave exactly the same
observations as one whose POST was already in transit at release.
Provider arrival establishes neither send time nor permission to
reuse the earlier grant.

Before the successor reported, [one release read](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#two-grants-with-zero-one-or-two-arrivals)
showed both debits even when neither POST reached the handler.
Losing a 402 after the handler logged it left the same claim as
losing a 200. The replacement can now check either observation
without converting a missing reply into a reported refusal. Only
the independent log distinguishes the arrivals. This experiment
measured no charges.

During [the successor Ask](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#the-live-question-before-the-second-report)
the first NoReply is still the head. On ReleaseRefusal the runner
can find the release without a saved key and check the current
repair decision in the same snapshot. One private lookup suffices.
After a lost wake receipt the second unit was still available.
After a lost Start receipt it was spent. Both reads left dispatch
to the live winner with its own verdict and confirmation.

On the [ReleaseRefusal copy](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#the-live-hold-identifies-both-reports)
a replacement can start with the live second NoReply. It follows
the link to the first debit, then checks both reports and the
owner's release. This takes three private lookups in one read,
or two if the first key survived. Both paths check the live
turn and counter. Neither authorizes a third attempt.

With [a successor Note and a delivery Start](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#the-successor-note-and-its-delivery),
the read pinned to the first report recovered both clients' response bytes
when both had been saved. A late answer arriving between the
helper's peek and take changed the archive, so that Start was
Ignored and the offer stayed open. When Start won, losing its
verdict gave the same controller reads as a successful delivery.
Only the independent destination log distinguished the two.

On ReleaseRefusal the [live Note](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#recovering-the-live-note-without-a-saved-key)
also leads back to the first report in three private lookups.
Both paths verify the current adoption and privately replay the
GSLT step with the frozen question. Augment and Replace yielded
different results and predictions on the same rows. Losing the
delivery verdict still left the destination unknown. Pause ends
discovery by the live Note.

In [the confirmation comparison](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#the-owner-statement-and-the-destination-after-release)
the first late answer could arrive during the delivery hold.
A replacement linked both attempts, the owner's statement and
the next local Ask to the original release. A mistaken statement
allowed the same progress with no send. The worker kept delivery
unknown without an independent record. After Pause the separate
delivery read still found the statement. Its worker expects a
first refusal.

For [the released pair after rollback](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#reading-the-released-pair-after-rollback),
the runner can name both positions in one joint peek. The worker
can also check the two original reads separately. Both paths
recovered the exact owner release, two debits and the confirmation
in 24 offline pairs. A late answer belongs to the release snapshot.
The confirmation supplies neither the lost Step writer nor evidence
that a send reached its destination.

The [next repaired Note](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#two-links-from-a-later-head)
can also identify the pair. ModelHistory returns the current
position, Step, Start and previous key. `Before` pins that head and
follows two links under one peek. A new delivery Start left the
lookup valid. A new Note moved the head and stopped it. The
replacement still needs independent evidence for each outside
acceptance and for the terms submitted by each writer.

From [a fresh head at 7](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#the-release-behind-several-confirmed-answers),
`Before` followed consecutive first debits with confirmed
deliveries. The worker reconstructs each intervening question's
Past from the suffix of the next one. That version stopped at
a confirmed second attempt after a known refusal.

The [bounded reader](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#following-a-402-across-bounded-pages)
checks a second debit with a refusal summary against the adjacent
402 before continuing. A second debit without that summary still
requires the exact owner release. After five intervening slots
the reader finishes the current pair and returns TooFar if the
search needs another page. That version pinned the original head
on every page.

The [revised reader](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#continuing-while-the-head-advances)
can start at the first 402 or the Note answering its successor.
Before still requires the head from ModelHistory. Continue repeats
the last verified slot with the previous count as a lower bound.
Each page reads at most seven Note or report slots. Offline the worker
finished across two new Notes and a rollback. The final peek
supplied the late bytes. A missing reply grants no authority.

[At exhaustion](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#the-second-report-and-the-earlier-release)
the runner can start at the second report. It checks the allowance
saved at Start against the first 402. The live allowance counts
two refusals after a second 402 and one after NoReply. Both cases
spent two units. Even after a late answer on the newer hold the
worker recovered the original release and its own late bytes.
The lookup issues no wake or grant.

For [NoReply on the first unit](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#the-first-debit-hold-and-the-earlier-pair)
the runner checks the live hold at the first page. In the offline
test every reconstructed request matched the fake handler when
it had a row. Losing the reply left 32 bytes missing for a 402
and 193 for a 200. The controller alone could establish neither
the missing length nor whether the request reached the handler.
An exact owner release invalidates a new Held read even if the
history head stays put.

The [ModelRelease script](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#modelrelease-for-the-race-host)
exercises a full seven-lookup page and a continuation after a
further Note. Synthetic replay covered 100 serial batches with
dispatch off. All 100 receipts were readable in [Claude's serial
shard run](../handoffs/claude_shard_runs_of_model_release.md).
The seven, six and three lookups cost 3,698,715, 3,985,888 and
1,154,153 phlo respectively. The first two pages each checked
five delivery confirmations. Their different paths and history
sizes leave the price of comparing one more row open.

In the [independent replay](../handoffs/claude_shard_runs_of_model_release_review_by_codex.md)
the original and continued reads reconstructed the same two
requests. Neither established delivery. The measured cost grew
by an average of 597,115 phlo per turn across six intervals.
Extending the script offline reached 508 rows and question 256
at turn 125. The reader stopped before a new Start. Any change
to Past storage must also account for the cost of rebuilding
the frozen request and the reader's capacity to check it.

The [ModelRecorded copy](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#modelrecorded-for-the-race-host)
keeps the same frozen histories. It saves the owner's confirmation
under the Note and send writers and reads it directly for earlier
Notes. Across the same 100 batches this added eight private writes
and eleven peeks. The worker still checks each decision against
the next frozen question. That check caught a swapped decision
even when all four simulated readers agreed.

In the [paired shard runs](../handoffs/claude_shard_runs_of_model_recorded_review_by_codex.md)
ModelRecorded cost 59,281,953 phlo against 61,174,657 for
ModelRelease. With the head reads included, the two searches
saved 922,504 and 1,251,804. Excluding those five commands, the
indexed copy cost 281,604 more, including 246,384 for the eight
Recorded commands and 22,650 for installation. Each comparable
turn cost about half a percent more. Both copies still carried
the full Past. These runs cannot set a general threshold
for choosing an index.

The [ModelRelease repeat](../handoffs/claude_shard_runs_of_model_recorded_review_by_codex.md#what-the-repeat-establishes)
cost 61,180,891 phlo. Installation rose 6,433 and the other 99
commands together fell 199. The reported ranges preserve the
order of the seven turns. ModelRecorded cost 0.49–0.57% more
per turn against the first run. One repeat cannot isolate the
cost of changing the revision.

In the [offline comparison with all 200 observations](../handoffs/claude_shard_runs_of_model_recorded_review_by_codex.md#the-complete-tables-and-the-two-controls),
exchanging only the deploy ID lengths reproduced all 95 differences
in receipt size. Shifting the heights preserved every size and
command hash but changed both intended requests on each copy.
Retain the settled grant heights when checking the transcript.

The [intervening model submissions](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#which-model-submissions-back-the-two-paths)
need a separate check. A delivery statement names the Note and
send. An exchanged model Start can leave that statement intact.
Using simulated block entries the worker checked the signer and
exact Start and return terms for the pinned head and each
intervening slot. The signed term omits the execution
height. MM2 detected a changed height against the original grant
receipt. Missing block evidence leaves the independent check open.

On [Claude's ModelBuffered run](../handoffs/claude_shard_runs_of_model_buffered_review_by_codex.md)
the two recovery reads cost 764,366 phlo. Ask through Note rose
from 1,552,573 to 1,881,460 on the second turn. ModelOpen and
ModelBuffered both began with Hear and 12 rows at the first Ask.
The comparison cannot isolate a cost per row.

**Next experiments.** Give each worker an empty local directory
and its own route. Complete the remaining schedules offline, then
repeat on an isolated shard with a counting fake. Keep live accounts out.

| Interruption | Required observation |
|---|---|
| A is down before a new question, then repeat with B down | The other worker finishes. Exact request and answer recover from the chain. One fake-provider acceptance. |
| Both workers claim through different queues, then a proposal is replayed or retried | One settled winner and at most one outside acceptance. Losing and restarted workers send nothing. |
| A disappears immediately before or after provider acceptance | The controller may look identical in both cases. Independent counts are zero and one. B holds without a second call. |
| The answer is saved but the worker disappears before publication | B recovers the matching evidence and completes once when a second copy exists. Otherwise preserve the gap. |
| A delayed answer crosses an upgrade, rollback or supersede | Attribute it to the original step and code. It cannot trigger a second tool action or replace a later answer. |
| One credential is retired, then the whole gateway fails | New work uses the other authorized worker in the first test. The second requires a separately approved backend or a visible hold. |

Measure time to the next completed turn, provider acceptances,
phlo including refusals, and bytes missing from a reconstructed
transcript. Apply [B1–B3, E1, F5 and F8](failure_test_definition.md).
Report successful continuation separately from safe holds.

## Evidence and revisions

| Source | Revision used here |
|---|---|
| f1t3r controller and tests | `3fc5bc78aba1f1180bf9b7fd8d2b366b9e8614d1` |
| f1t3r two model roles, branch and missing receipt checks | `e6868e31c9eaead496273e8fd319e4de676572ed` |
| f1t3r counter height probe | `b5c4268714bcd41c4927b25c54f83552715061ae` |
| f1t3r carried height and store checks | `02c7bc59f9a04ea9c3f34d433ae17879f143714d` |
| f1t3r two-client transcript experiment | `3e258c43079e14cef94900036ce46fa7876d3348` |
| f1t3r prepared model return experiment | `d013484aea16381810ec6c7fe651931911364ba8` |
| f1t3r return verdicts and MM2 comparison | `0575b7ed6ed8675d2f838b0434d15ee1f7086799` |
| f1t3r live model client, MM2 dispatch and both queue routes | `58c816e616832990583c0c51e17d7c4be3f642cd` |
| f1t3r unbonded queue report and probe by Claude | `a591b903f27231ac4d83eb02a71f317f33051a07` |
| f1t3r admission refusal and route controls | `3ab6de329ef9bcd1fbb2b1684c121a71dccecba6` |
| f1t3r model report, independent provider evidence and MM2 checks | `5d75b81af1026c0c3b375bc895244a506ae646cd` |
| f1t3r delayed answer and fixture owner decision | `a04d5725651900a1be9cb60a688c9c1d262779fa` |
| f1t3r one successor and signer comparison | `23088ec76e694eb5a231b5330d58bc59c7f48024` and `05c53588d03697ef6dc2e0f4edb1e8e0b612e299` |
| f1t3r block reader and second NoReply | `501fc7e91ab4e0b2f0da1c6b3426fadfb312f304` and `31e50aa8bee64321ec2ada516329073617b895e2` |
| f1t3r double interruption with both late answers | `6c87a854e6a03f82362ca3636475c4fb78903eef` |
| f1t3r probe correction and joined read checks | `b7cf923d6412c698d4f60f49ce739376e3036c3d` and `80916969d41ed4b35fb0d897a20ada5f637400c0` |
| f1t3r comparison of both attempts and their finalized terms | `2f0c63f7db68de7f57a6826c27e31133b16cfc8f` |
| f1t3r retirement test for new Starts | `cb44c053259a938479d402180d434eb6066b64b4` |
| f1t3r confirmation after retirement and owner closure | `c06d8e63aa41ada86f1222f753c78365ea134e8d` |
| f1t3r client response at Note | `6fc34b8cff4c3024f32853dfbad72fb305f07b45` |
| f1t3r retirement with a competing NoReply | `2005ea34e8d94b1aff64f60889c8b3aac750bf80` |
| f1t3r history of repaired Notes | `fc29107b191c77c5108167bbd73cdbb9dcffbeab` |
| f1t3r owner closure by retired Start | `8857c3bc595b8c416bb487526e6023aac125729d` |
| f1t3r immutable Notes and Step and Start index | `045c90bf5094d406e1c7026d5ec747a3311d0d81` |
| f1t3r refusal at retirement and missing index receipt | `499e48441a0e44c6c12c2577daaad3c4e91e816f` |
| f1t3r versioned request at Ask and recovery before Note | `164ed96994a1fe897c0a0739d5dd803119572c04` and `1d2d45acae807c69a406c74c93dcf0d659014ffb` |
| f1t3r reference loop delay probe | `52876987fcb5c6abc889dd06315b1484205ad6dc` |
| f1t3r versioned reports, delayed wake and 32-refusal test | `cd077f691794925dd16193050c1e48a927f8540e` and `7fe1f9acade7ce91a7f0263a8537b70dfdb0fef3` |
| f1t3r planned handover after a refusal | `5a1ee000c2afae82378d33cef0647ea5b4a1fa01` |
| f1t3r model Start allowance and positional history | `f5ed8e4c312ca718291bce7eb24771ea025375ee` |
| f1t3r flat GSLT number, 215 refusals and reader boundary | `aaf1712c5f71c16b35b04a12b6eb37973e299cae` and `0e0f158ed372e94a20f2835af1a093b833226a28` |
| f1t3r two debits across retirement and revised preference window | `ed033d536ec9a259aa5215691bb477f18afba792` and `cda8c51170c0a459c07eeb39feaa73367bb4f1e3` |
| f1t3r flat Past and worker capacity before Start | `efea71cb6b553a9a79a3b17d15f4f3feba9d729b` and `1a1e1e43e71a1c44939823c99b160bc57d0d4394` |
| f1t3r bare list measurement by Claude and [depth review](../../failure_tests/receipt_depth_probe_review_by_codex.md) | `b300f3c2e93ab0412e077efe368f5156e7d796e4` and `d90f26176b6d8e3554b89ed582d7e82307b44899` |
| f1t3r exact bare list comparison and offline review | `c96f0f22ad528c6fd9c229f87cb76fb4cb2a1cae` and `c3a5aa54d9ae1d467d4a0e490c79048f969d9cbf` |
| f1t3r joined runner read before the second return | `07ce158277c4e1ce61c43e244affc35fc3a28f2e` |
| f1t3r shared context and recovery of a saved versioned answer | `faa0e1d5ad10fd14ab3c95a77d0ac92afea62650` |
| f1t3r delayed peer answer, owner closure and independent submission checks | `b833932e9f8b7aa58c40c69580bfece93990c211` and `326f4b3b3c6aa416b1bb96d59a78d1aafdfc15aa` |
| f1t3r release, two upload writers and equal-suffix control | `f61949f2c5e20ecbbf17e25d573b9322915329d4`, `f3559305f2474a547f2ce6c518ca15c29e3219a5` and `9c6c4f4ef344871eed47bffffe6fae20d7846b14` |
| f1t3r release balance and saved EndBody | `9a9fe3105d34b5e1106dea6a756cc866610fa66b` |
| f1t3r late join and ModelWindow race | `c72c3945fe10c1f006252586601bc4dbe9b02796` and `0e85db7e6ce26bb13fcb9bc95f4a4deca85ad122` |
| f1t3r ModelWindow report and offline comparison | `5d199ec03f475a67035062a253d0cd8659013998` and `26760db5589033cd5361d4acfe300f5557bd9a5b` |
| f1t3r release history across rollback and another repair | `df3bcebb4ca14b4083506899c6ed0a6af4eee448` |
| f1t3r assignment at Ask, open and preferred Starts, stopped serial replay | `78e537246d4d6f056f19643b94108ba2d18bd5a2` and `0c033e10de9c3b235e33faa281db32062115649f` |
| f1t3r independent winner and one claim read across Note | `d909e181e4bab17c751ec13b35446493e21cf004` |
| f1t3r serial assignment report and offline comparison | `a73054fee6c05f10af6ead38e98dd50290301d1e` and `adcee15905f654075f1051131b79f35af90abbe5` |
| f1t3r linked claims across a second Start and outcome | `37748dbe7b7d584dad98a3e16a6345ddc42bc31b` |
| f1t3r positional Note checks and finalized claim lookup | `418e734d8f90c73c724bb22d3d38846e8442abd7` |
| f1t3r helper Start after a joint peek and private Note check | `8d3f39466ac250cf9a760a3cfd6d8604d8ede280` |
| f1t3r indexed delivery status and independent destination check | `5b350f666269ca89cbb41fe7390fbff7d323fae0` |
| f1t3r delivery confirmation by position and buffering across helper loss | `b67298141a393aa34c3b251c5cbb366173fb24e3` |
| f1t3r buffered turn and helper outage comparison | `f9569439558f6402cf6491c6f06f90efd5643559` |
| f1t3r buffered turn lookup by writer | `dc2763278123f6cf37faa5abe161eff8e2ef9729` |
| f1t3r explicit buffered reply and independent counts | `3d3d29bb9e96772b1f190ecd6f7c7ea6df11377a` |
| f1t3r Step after an interrupted buffered reply | `90ad3d3b43477d1f3a5780ad671ddc4fb36497fe` |
| f1t3r ModelBuffered race adapter with dispatch off | `ffa0a50f176dc7bab38ac9dca933b833a1cd57b3` |
| f1t3r Pause writer and fresh reply during helper loss | `683f474c392ac8a13897a92b4123a7371d7fa9f6` |
| f1t3r live claim after Pause and the two interruption points | `49942fe9bcae323b13e7c4c10971d2c2b980cfeb` |
| f1t3r discovery of a first unreported grant by Buffer and Pause | `48e6cd21dc233905d879590ce9a1e7fa63e1b890` |
| f1t3r ReleaseRefusal race scripts through three second outcomes | `7602d64a1a15cf37a42e39eb2c98e9e766d9dc5d` |
| f1t3r restart report and independent GSLT and MM2 checks | `e35bb4f19664161333690f1107b779c00bdca4d5` and `bc6572e760b98222d058af3e1f48f637cd6e0bf9` |
| f1t3r ModelPast checkpoints and flat worker comparison | `7ff0c9bebf2d53900a22d22af90bbda20a72587c` and `f73d81434af4b3a7309eadd010083260ecf0a664` |
| f1t3r emitted GSLT rules with checkpoints and cold Note recovery boundary | `ccb221579b851d6c0dbf463bb475c4ca9161f5ce` |
| f1t3r adjacent Note recovery and checks on all sealed turns | `17e823b8aedc28225d926c50c89ee580f3f35cbb` and `5ca3cdc16464958f05e62ac7968edcf587a081a9` |
| f1t3r ModelPastPair shard summary and independent checks of both recovery routes | `b5ca27f40b0fb5cbea82d863471ac9001d638fc6` and `26e6215d4033c997435a1bbf03950a6c79bf139b` |
| f1t3r ModelPastPair full shard table and replay against the emitted Pause rule | `6a9cff33b3d59b2eea3ec425042b6b4d241f8120` and `b3e239e9e4e81eaff98d2aa67de9bb8b91f44008` |
| f1t3r interrupted page recovery and local damage checks | `74bbfa279c0a9306c858a894eefb5c57750ee790` and `434cce82c474296e94910efa720b037a98a1b74e` |
| f1t3r ModelPastResume replay and MM2 comparison with the original writes | `704c0cbbb6ec00d830d1b9fac28f69c21d369413` |
| f1t3r ModelPastResume MM2 checks of both pins, archive heads and earlier owner decision | `7582f7aa657262e358ee1e70afb56c314ced6035` |
| f1t3r ModelPastResume comparison with the emitted Ask and both original entries | `d4113b50ac79d6d61b1da8a4cc96fc1b4ef08bca` |
| f1t3r ModelPastResume shard table and replay against the grants, emitted rules and confirmations | `96ceb29dca336960d6d1649b6959a4e0676e4b22` and `7123ad68e61741cfd0868ffd94fdd997e363ff8e` |
| f1t3r interrupted Past across rollback, a second MM2 lesson and a later Note | `7af46e9bd19a14b938869b0ac04b9e3f94e0e454` |
| f1t3r either model client answers after the second MM2 lesson | `47c19cfd53965a962f98fc0ae32209313f581f21` |
| f1t3r recovery before the helper Start and a second interruption during recovery | `dd8d311c198688b2ddc27d8875444f0b5ce95a65` and `a1f5c73cb28d10637f272d50f8c9677bcc215d8e` |
| f1t3r either model client on three questions across the second lesson | `21ccfc2ee698d35745e02b68b06b4eb9b73bda89` and `ac3fe4771e84d5073aaa421429289ba10169dd9d` |
| f1t3r repeated use of the second repair and the stale worker after takeover | `4ef22a735cb4c7aeff1970684f5addd35ae1f91d` and `f3ceff786e6f1b2faf8fc5294578bad2f9a5c65b` |
| f1t3r recovering the latest revised Note before or after the helper claim | `618f8cb15edf5c98ef1f6168b805c271062dfc52` |
| f1t3r recovering an unreported model claim on the revised tool | `6c5917ffbc7fa15b2aecdf60737d98e0c1f55d90` |
| f1t3r checking a saved answer and recovering its Note after another turn | `b00e707d1dc012c36abaab839870999d6216a9bd` |
| f1t3r first NoReply and late evidence on the second MM2 repair | `cda36268df1bd24d3104ec0a91a86d444157d10c` |
| f1t3r shared adoption check on the wake after owner release | `fc4731b75568ca775ca9b1154607ee39311335bc` |
| f1t3r helper wait and paired ModelSends recovery checks | `8c1955fc20039d76009d4451169ce919cbb2f5b4` and `2cd584e0c609993f21a52e4119b502b903424d64` |
| f1t3r paired ModelSends report and independent review | `062d660716b71e6270a9e69e9f2c2df2e94302c5` and `5f6615319b369021155d22fbd01084e7dfdc4805` |
| f1t3r ModelSends preview and cross-revision cost check | `0bebb4d71809fb5801e08d4f8e1940c966ad4207` and `5d267eeff832eae0f77c28a8193d0dc3b85f8131` |
| f1t3r ModelSends, missing archive control and 130-turn comparison | `db3bbc60c102046de5c635fd99ba70e50f6f6fd5`, `5870c6232bcb4d18e76d98b7bbafacc5753dc6f0` and `1f285eb07db234296bef978c2746aaa61357afab` |
| f1t3r ModelPast shard report and independent 108-batch check | `0d37c962e156f77843079fc06b988cd5506a17f9` and `0bb65b7b6c4e6837e721054e50dcfb88ccee58c5` |
| f1t3r saved return through fresh delivery | `babf3d48bca1bb1ff60bb7624fdc0821a893be40` |
| f1t3r saved answer racing a fresh NoReply | `a826101b21072c0362b4e2f441a4b324c15476ff` |
| f1t3r owner release and deliberate second Start | `9b33116ade09a18d83d51cdb09862ac023cf7e29` |
| f1t3r two fresh NoReply reports and separate late answers | `b961812674cf793b2b1e2596b909d5995e8b3072` |
| f1t3r owner release through the successor Note and delivery Start | `9f075a39da8fcf3ba92a449d6dedaf303ed4371c` |
| f1t3r owner confirmation and local Ask after release | `08364dd008539f136c6152ab38b49cb37bd82fde` |
| f1t3r released pair after rollback and another repair | `c48f1759a639b2b29efdcb9ff7c735e17e1372c5` |
| f1t3r finding the release from the next repaired Note | `6550b8cd99f3aeff3601d63c54b079c34599f691` |
| f1t3r recovery through consecutive confirmed Notes | `0ab45a49eee3a35a11db424af2c7b511df6c8ebb` |
| f1t3r bounded release lookup across a confirmed answer after a 402 | `eca044f1e0153e563c71b01bda404718debc6ed4` |
| f1t3r release from a first 402 or its answered successor and continuation during new turns | `108a9c98d744bf12849f5859871e1474248602f3` |
| f1t3r ModelRelease serial scenario with dispatch off | `da51915ebc3323f90eb904fdd03ce4a786fd2e5e` |
| f1t3r ModelRelease shard installation and corrected report | `419c70d42cfec050ff424e13c1f9bbc931d04bc0` and `aa77075d5082a81d57bd279577797472880a0880` |
| f1t3r ModelRelease table, MM2 comparison and extended offline turns | `909cac8aa8badc546cdb951f3e817c97882a23a7` |
| f1t3r ModelRecorded comparison with ModelRelease | `5d75e864e0e54538cbf252ac833343d3b76a60ee` |
| f1t3r paired ModelRecorded and ModelRelease run, corrected report and offline check | `875262e03efbad2e31a36ed1bc7f838b9c534949`, `f06c5a20d1b1ca85fa4c67e24ff05bf1f0237c88` and `632e473987a24ad193c810524886b0d66ddb7ad7` |
| f1t3r complete height and depth tables and MM2 checks across height schedules | `eb0bf32ef512b932449a01c4591eadd63c17fc4b` and `d7ba9178f4c307595e49aedc5e270236ed7ca078` |
| f1t3r ModelRelease repeat, bounds on turn costs and five-digit height controls | `7def15929542e90caeb45e34fc9b35998b8cbfa6` and `1de9f50e9b3881adb606930b344d3c39b7ba3a07` |
| f1t3r intervening model submissions and MM2 assignment comparison | `bdf240c32c885a896db5106a9acc80261f8de86f` |
| f1t3r first reported refusal after a released NoReply | `d4603e98c31e30c028fb87856c2f979be6d4e2b7` |
| f1t3r MM2 comparison of both frozen stores with the live refusal | `e50e4a61fabc2094cd0cc89ac6d77f4089712b0b` |
| f1t3r provider arrival after a successor and MM2 checks of both requests | `e4e18874bbdd163c800c1300677c14c3856351a4` |
| f1t3r two grants before the second report and MM2 checks of arrivals | `ca84aaae80c13bd56c82a7de39758df0caef03a5` |
| f1t3r live owner release and MM2 adoption checks before the wake | `a1b7bce2d32e45a587343abf6f3bcaa81d414073` |
| f1t3r live release lookup during Ask and MM2 checks of the repair and grant | `0527d866b56381ada45d14f9fcd863533239f86e` |
| f1t3r live release lookup from the Note with private GSLT and MM2 replay | `e416b344c7dff4591e76b5fbb7fe4c0326f40813` |
| f1t3r live lookup of both NoReply reports and MM2 checks of both late answers | `adb870ee2286992114eed2de8be0e72b9e98e0ca` |
| f1t3r repair position checks and cold Spend comparison through two owner releases | `044be7ef1fc25976190fc6fc7cb7e32fc6506202` and `17d30ad0d58629f7e3cc03e40c9b3c79d4dae97a` |
| f1t3r nine-role shard table and independent replay of 126 entries | `ebe24d96bbdd2a653b0d5e792db22571c3e6c201` and `a345e209620b0903be632b7f671f2a69b4148d88` |
| f1t3r SpendPast and MM2 comparison of fresh input after two confirmed successors | `a3b5b32ade315944832aa08636753971eabafd0b` |
| f1t3r ModelSpendRelease and ModelSpendRace scripts, emitted GSLT and MM2 checks | `0704cef4c6831f7ab0466c2f6139dde2d6eebd43` |
| f1t3r audit after Start or NoReply, separate SpendConfirmation read and MM2 comparison | `bbede8554881a337dbf89d4cfa8c34fb56f952c5` |
| f1t3r Spend race summary and separate SpendPage comparison at both offsets | `a4a51b6b098a84a671e252a4ec31fb0b812935ce` and `26a7e09e7719e8982b13ca10f76c33f4c7f13d9d` |
| f1t3r Spend shard tables and offline replay by submission | `932ddfb219fb56124b01c8c0025193295dc23308` and `8747827e779134ed1de98e4db406e3d9cb9333af` |
| f1t3r ModelSpendPageRace and ModelSpendPageStop scripts and MM2 comparison | `7a8e66c30d5d18323dda94d1fd4783472de6d677` |
| f1t3r guarded MM2 comparison across waiting probes and loss of the winner after confirmation | `a4d0dccbe4551cdca002ae155c03fa75674b0b8f` |
| f1t3r guarded early stop summary and offline audit after Note 15 | `95eca42335a32b909e0fcbb315eca950caf5c9eb` and `e21d2e16f7fdcc1d8201bb2d60b271b601256548` |
| f1t3r guarded shard tables and offline replay of the queue 2 win and early stop | `881c9f48f456c101dbc267f40f42741836a6ac0b` and `da97d3bf208c9ed32efeaf50641058a155a30057` |
| f1t3r saved answer before Note 15, repeated ModelClaim and MM2 comparison | `8abf3527a7cf93dac0f73d5bc99152d928b04767` |
| f1t3r recovery of Note 15 after question 39 and MM2 comparison | `2611e15028531f4968f67e9c9683d753bab01640` |
| f1t3r delayed answer across supersede and rollback with MM2 | `3abedea7868c1d2593bce440dcdb8345edeff172` |
| f1t3r spent successor, both late answers and MM2 comparison with independent arrivals | `3372c4a40239c4773ca1612c306d3da5f9a37476` |
| f1t3r saved successor return, Rholang recheck and MM2 comparison | `c17b54abc44919ebd95a36d88aef4845d3e02305` |
| f1t3r ModelSpendRecheck and ModelSpendRecheckHeld scripts and MM2 check of both outcomes | `e9ee3f361ec2da4bb05eecceb44796441b1ac590` |
| f1t3r paired SpendRecheck shard report and offline replay of both tables with the settled writers | `43aab13828d8a2560ab27f081c8fbf1a149c0510` and `c1a8413e71d046bd0546e4e611f20deaa2621bf4` |
| f1t3r SpendOutcome and MM2 comparison without either verdict | `0f440cf2a3998920df1a68a549becbe9dc416861` |
| f1t3r intake after SpendOutcome, rendered guards and MM2 comparison | `09015ca017add2cb876ea9449e3b316974ade3b8` |
| f1t3r route guard on Start 38, MM2 comparison and bridge hold probe | `45a4cbd4becb817675a73faa3d10d8d802d679a6` and `d23148ed287fc0c63bac08d4f930d73f9ed6a982` |
| f1t3r SpendRoute and MM2 comparison after losing the winning receipt | `e90b025ae266c7cc10022c62d19ce821f4089fb5` |
| f1t3r RouteHistory and MM2 comparison after replacement of the live reservation, plus all seventeen Starts from an empty archive | `74d2eb3cab9cc8b8cb53e623ee4222c07782dccf` and `53558a51236521238f2d63cb7f2c2d483895bc2f` |
| f1t3r RoutePair and MM2 comparison of both Starts across the release and rollback, plus the four archived releases | `7b7cb2d9852d0a931b893cd98595ef2582a03cea` and `dd3808eec0890edf9e097925001f39b4801119cc` |
| f1t3r RouteRelease and MM2 comparison by position across both MM2 repairs | `9d33d295d627991bd91fdbc730b4ce8db8eda896` |
| f1t3r RouteWalk and MM2 coverage of the four releases from the head without saved positions | `af5f7063644633912585093c8040eae8bf2a740b` |
| f1t3r RouteFresh and MM2 comparison of the surviving client at 40 with the archive after rollback | `9a06ab34243c228f489e5b2c483b4e3b9a3c06cc` |
| f1t3r RouteClaim and MM2 comparison before and after receipt of the unreported request for 40 | `4289d6dd04aa0401a7d42cd1f524aeccfc9e4908` |
| f1t3r inherited repair read fix, RouteOffer and MM2 comparison before helper Start, late answer by Step and release race | `096b0dd66d91723fffcdfa46e886db63cbfaf609`, `a4e4952ca7be8534fb274e11df4a91576a9a84b9`, `dc0ad0628d7e3055c14b965f580b941933f592b8` and `1af738bab93a15bdc5f7f846917060d39a6a8add` |
| f1t3r RouteHold at the first NoReply for 40, MM2 comparison and recovery of the release without a saved key | `bcf89bd7a4c62fea575284883be7b6cc76e8ef34` and `c91e06acbfdf91a79759c5d9cffd01369beed406` |
| f1t3r shared pair checks, RouteDecision and MM2 after release at 17, recovery through a second report and restart test at 18 | `e443057260b09bee80afd3828e88fbb40934f55a`, `aa49e3db94455da741e071d90c353f78b51a8da1`, `6abde46b859c5eb066eaf1c9a16815147545e3fd` and `ac8264f1d2648188eecff6fdea6407df2018c25a` |
| f1t3r helper claim check, RouteRestart and MM2 at 18, offer and allowance controls | `8254e0acb9c53b79a33325a0eb0a7ff871362b03`, `ca6cd30068763d6ea6ea34b80c82496da5f1602d` and `c7f033bd5d15d208182ee10cf40a859e1272bfe8` |
| f1t3r RouteClaim report key and page race, RouteNote with both reservations at 18, MM2 and helper guard checks | `3a7b6ed35c7ebc60b8932042791756ebaae035e7`, `a24a4f6e6d7902e2e0fe274a8aabdcae945f7986` and `82a728d00c809caeb800b4c837ea211eefac0ecd` |
| f1t3r RoutePaused, private replay after rollback and MM2 destination comparison | `0cf5b6383fa996846199827e1839fd81216f2b9a` |
| f1t3r RouteHeard, GSLT replay, Buffer journal, MM2 intake comparison and late answer races | `2c9f277c5e0b0af2d21cce50ed0847b7b5c7a2dd` and `ac41aae8b7f554606a91f247b6c78c63826aee7e` |
| f1t3r RouteAsked, Step replay, frozen prompt and MM2, then Buffer preservation on LateAnswer | `783a1bd0cc2c88b105b0cc2a7b8c47851e570d41` and `86015b29ecceb83b18f5fea13979fe657964cb5b` |
| f1t3r RouteStarted and MM2 comparison before and after arrival of the first request for 43 | `e06486e298892542aa5aa9da4315ff0acb8eebf9` |
| f1t3r RouteOutcome at 19 and MM2 comparison of the offer, hold and late answer for 43 | `f4805bac47056c89dd2e613cff1bcea57f0e57c6` |
| Reference checkout for the RouteOutcome comparison | `dort/if` `486254c0de79ad99e7f6caf7c4eecd7eb70a0d8b` |
| f1t3r RouteAfter and MM2 comparison after helper Start or release for 43 | `473667c63669f07ce0dc6aff913084c480b11cf9` |
| f1t3r rendered Buffer comparison and unsigned RouteAsked script | `d0d0bdab368dedc2c6f980a8d9b93f3d8b963ac1` |
| f1t3r recovery and MM2 comparison of the assignment for 44 | `4399ce0bb4faaa81141cdf16dcb4761b29309789` |
| f1t3r recovery and MM2 comparison of the hold and confirmation for 43 | `086d8a69582dc98fdc68f4aa114399ebbf2b8f1b` |
| f1t3r RouteSealed and MM2 comparison after Pause 44 | `77f1abf45a072940a285b0e127ec786953fea857` |
| f1t3r RouteAsked shard report and replay command fix | `69ee8dfb341a2eca2171c543a145c40d35cac2fc` and `ff7ced06eeb5ad8c3a56976910662845cd042827` |
| f1t3r RouteNext, Held history length, MM2 comparison for question 45 and first answer regression | `5cd81c62b2dafa828e8b3c64d9e12ef0b3e43351` and `4f628b5712cb0b0f801bb3277f6858866157e2cd` |
| f1t3r RouteAnswer, exact response comparison and recovery through NoReply at 21 | `d8c6e6e742e6f89af04797c3db2b49385c96a493` and `eb456c49c5d2db6ed84f1c6878111e63792af5ee` |
| f1t3r RouteAnswer through a later live offer at 21 | `70323957ad220a00238316e64433cffb1108c7a3` |
| f1t3r RouteHelper and MM2 comparison of the first delivery observation for 45 | `6adf21de52fa0fb03b40e6e9943cb31e33042ca1` |
| f1t3r RouteHelper and MM2 after a second helper wins for 47 | `5ba8dc4a8dd40f1f86c3d287d82000272b67c294` |
| f1t3r RouteStep and MM2 before and after Pause 46 | `93fe2797c2b875636c3b71c1b754322d7aec2f82` |
| f1t3r RouteStep and MM2 when the second local Step wins | `61ceb241b16ad5d18ae9755f2ae56508f0f30243` |
| f1t3r RouteRest and MM2 with no saved local Step | `3057d3b17d0ea7578900bdd5e29ed315ce73bf8c` |
| f1t3r RouteChange and MM2 across a second Pause | `8e9f5308a2a8def60904fb535b9a52cdeadcd7e5` |
| f1t3r RouteInput and MM2 at Hear and the open Ask for 47 | `c8f572cecd4a9ecd231d9ca3a4c61b7c8e0bd598` |
| f1t3r RouteInput and MM2 at Hear after tool rollback | `59a6ef07428de349840a78eacb1ac4e0822abf98` |
| Reference checkout for RouteInput and the matched hour review | `dort/if` `cb6c90c8e6e588f105e34e828545c4aaf326a90b` |
| f1t3r RouteGrant and MM2 after Start 47 | `53d42e436c468e86a0e03402b69b594722e8dbbc` |
| f1t3r private replay after loss of the first grant receipt | `54b729b5c967101d0a1130a2931b91602b83e218` |
| f1t3r RouteResult and MM2 at the first observation of outcome 21 | `fa208c2ef2a227744c3dbb7b8c9d6e8b9e87a1e1` |
| f1t3r private replay during the delivery hold and after confirmation | `18082c3719e325f7a238af7dec62986792b29d54` |
| Reference checkout for the RouteGrant and RouteResult handlers | `dort/if` `4833d01ef898296dd9473ab6f90be6089b638b73` |
| f1t3r RouteReceipt and MM2 at the delivery hold and confirmation for 47 | `40cafd6183a222372a3a1c0851348d2d2dc2638d` |
| f1t3r comparison of surviving writers after Step and Pause 48 | `891727a15b875c4f326be7e272cdb1ac2ddd9a71` |
| f1t3r RouteFollowing, local Step 48 and input journal | `7ba96780575ba7ce32f2656d0cf387a39582422b` |
| f1t3r recovery during an outcome for 49 and confirmation timing after Pause | `e8e21f1057e2f8f0a49d4b5a0e7ce1e0a2656c08` and `a4e36c72ded8b46a93fd7c0cc586f8756e986fdf` |
| f1t3r RouteClosed, recovery after Pause 48 | `c74fdd57cddc05b2a52b586e4f22ad06f3c35545` |
| f1t3r comparison at Hear and Ask 49 | `cc9e4323c80cd34830571dbd1dc19524002ca587` |
| f1t3r RouteIntake, first read at Hear or Ask 49 | `026418ed9db422eadb6e75692d9863594949904e` |
| f1t3r comparison of the route and debit after Start 49 | `d6b69b4b8e574e258b283c41f6ecd66dfa0a23bf` |
| f1t3r RouteWinner, six requests after Start 49 | `9c8ff4dc0af76e9970436bd50793aa0800b1d792` |
| f1t3r corrected arrival fixture and private comparison at outcome 22 | `4fe20f02b16accb2440037a18a135cac37145a25` |
| f1t3r RouteSnapshot, MM2 at outcome 22 and private comparison after Buffer 51 | `a43a583f641a3dc2fccbd3e48c4df02cf72ddc14` |
| f1t3r comparison of Resume writers hidden at delivery and erased by Buffer 51 | `d6d09b84e2ae989a73074440605076436711d3f3` |
| f1t3r RouteTransit, MM2 during delivery 49 and two displaced histories | `5098d056a21f2c02c6f1d3b7e9fc57c1d6143c54` |
| f1t3r Step 50 and Pause writer comparison | `98ba837460113b0cdaa883eba40272f1a6224567` |
| f1t3r RouteLocal, Step 50 and the private comparison after Pause | `dff771da9df7d477d08cc6f914491a283ed01fd7` |
| f1t3r RouteArchive, recovery after Pause 50 and private comparison at input 51 | `dcb2efc3335d4fbce2465ec739df8a11a23c8631` |
| f1t3r RouteOpening, recovery at input 51 and private comparison after Start | `1599ee53a19d4709f333995cade707c03122d3ea` |
| Reference checkout for the RouteArchive and RouteOpening handler | `dort/if` `ab73f011489fff01de27afc116310caa2792f41a` |
| f1t3r RouteReservation, recovery after Start 51 and private comparison at outcome 23 | `f042e74f7f1559e3f23d5e3c38947621822ce2c5` |
| f1t3r RouteReservation, comparison after losing a surviving journal | `23b4e2665e6babba87113a9192a47ab86927323c` |
| f1t3r RouteObservation and MM2 at outcome 23 | `7c3a91adc3ed928eb547e028d2e074bdac8815f2` |
| f1t3r comparison of Resume writers before and after Buffer 53 | `1595dbbf0ac51fba0da3005dc838ecc245035695` |
| Reference checkout for the RouteObservation handler | `dort/if` `9918aca42b8c131cf0d5f89dd9cf5d682c78e339` |
| f1t3r RouteSend, MM2 and first observation at Step 52 | `7866f3011b31ceb66ac50476e54b054a8f4629a9` |
| f1t3r RouteAsk52, MM2 and the comparison after Pause 52 | `05dce3ba7ff219daa19c987caf5e1fd872d305f1` |
| Reference checkout for the RouteSend and RouteAsk52 handlers | `dort/if` `dab29a80fc107029c663e698fcfa42bd4c09222c` |
| f1t3r RoutePause52, MM2 and the comparison after input 53 | `178d694baa4ec72172557c030259f1a036b66320` |
| Reference checkout for the RoutePause52 handler | `dort/if` `5a53d61983870ee71044c47e839692b9512a0e8b` |
| f1t3r RouteInput53, MM2 and the comparison after Start 53 | `40c9ee5b68121099f35b7dd41f16907e76a4ab06` |
| Reference checkout for the RouteInput53 handler | `dort/if` `9a54100a6296674c7dc4fd72f23542e12592ea34` |
| f1t3r RouteStart53, MM2 and private comparison at outcome 24 | `c316381860710be1c04e8c71ba4014c540895bbe` |
| Reference checkout for the RouteStart53 handler | `dort/if` `aaa7ca6cac15aeca3bea96d0f80336e8533a28af` |
| f1t3r RouteResult53, MM2 and the comparison during delivery | `7676380513112b0820b20e2e2a0ee33ee4003844` |
| f1t3r RouteSend53, MM2 and the comparison at Step 54 | `8de98cf4c2b1067a4f4eef1820226aa3c699103b` |
| f1t3r RouteAsk54, MM2 and the private comparison after Pause 54 | `6ea3b3e9ed365a0838dba8ec1a4c510b378d0136` |
| f1t3r RoutePause54, MM2 and the private comparison at input 55 | `8f192f816777b9f080bce5dfa2121bab3ae37cc9` |
| Reference checkout for the RouteResult53, RouteSend53, RouteAsk54 and RoutePause54 handlers | `dort/if` `e30aa8149d139e2ad3cf66778de56f2e743fc4af` |
| f1t3r RouteInput55, MM2 and the private comparison after Start 55 | `aa746a2780560e76492475448da9708844d3da38` |
| Reference checkout for the RouteInput55 handler | `dort/if` `3ac0a3165330b2e7324ebc561a45338933f281aa` |
| f1t3r RouteStart55, MM2 and the private comparison at outcome 25 | `2ed1e116ec28a55c3e4299ffd02dfd2b56d14efe` |
| Reference checkout for the RouteStart55 handler | `dort/if` `ab1afee6e570f11cc9af0dd2397aef26dd06882b` |
| f1t3r RouteResult55, MM2 and the private comparison during delivery at 55 | `cf9008b1a8e2d57de340c3d695b660b9e0efb057` |
| Reference checkout for the RouteResult55 handler | `dort/if` `c1438e378c65fc8c91307caf0d8f7622ef4a82bb` |
| f1t3r RouteSend55, MM2 and the private comparison at Step 56 | `f66cd82ed159ac988cb90929d26967c883faadad` |
| Reference checkout for the RouteSend55 handler | `dort/if` `f5c8a841d49c91ae4ea26019cf9105296ba40694` |
| f1t3r RouteAsk56, MM2 and the private comparison at Pause 56 | `8d09a0fd13d145a0092256d6c7c780da7b3c70a8` |
| Reference checkout for the RouteAsk56 handler | `dort/if` `197e953aea7d6aa8e8af960b3ae3db428ba6f06d` |
| f1t3r RoutePause56, MM2 and the private comparison at input 57 | `411f8377ddb437cb8344b8f3fd5ed747782f2905` |
| Reference checkout for the RoutePause56 handler | `dort/if` `bcbdc6f7c74018a106fcbfccb91fa1b321183ea7` |
| f1t3r RouteInput57, MM2 and the private comparison at Start 57 | `7229e36d6f021b4e3025bbfcaf391ddc544da4dc` |
| MM2 check for a live pending field at Pause 56 | `029dace67b6075d97149964d0825e80647ff1200` |
| Reference checkout for the RouteInput57 handler | `dort/if` `c29f38ef0401714ddb7c318710f95a3dc5f73c5c` |
| f1t3r RouteStart57, MM2 and the private comparison at outcome 26 | `0d8b07528ac1309a993167cb4396369c0d48da53` |
| Reference checkout for the RouteStart57 handler | `dort/if` `5a3fba089d9bb69581f28b88791cfa6824833889` |
| f1t3r RouteResult57, MM2 and the private comparison during delivery at 57 | `4996ba7704a65e69b98cc8005eb47c7381f457f2` |
| Reference checkout for the RouteResult57 handler | `dort/if` `5a3fba089d9bb69581f28b88791cfa6824833889` |
| f1t3r RouteSend57, MM2 and the private comparison at Step 58 | `400f79397b0c7c4a197090085f6e1e95820bb06f` |
| Reference checkout for the RouteSend57 handler | `dort/if` `67d2d877c29ae2d8f56d41be46838692421bbae5` |
| f1t3r RouteAsk58, MM2 and the private comparison at Pause 58 | `b0447246e0ba54a4e81e1147808791b15259f2f0` |
| Reference checkout for the RouteAsk58 handler | `dort/if` `189278197b81d48dfdd5aff4640d8bd5d2ada954` |
| f1t3r RoutePause58, MM2 and the private comparison at input 59 | `7cb6e6a8fd4837480e22839307196d76c70a7184` |
| Reference checkout for the RoutePause58 handler | `dort/if` `f8b0241c290821696dd6826cc84de3b300aeeaa5` |
| f1t3r RouteInput59, MM2 and the private comparison at Start 59 | `a2ff04965510fd8c2a8c3706e3f18b79cec37a7c` |
| Reference checkout for the RouteInput59 handler | `dort/if` `dc6d2558293979ffdd20b12e27b93f5dea2d7218` |
| f1t3r RouteStart59, MM2 and the private comparison at outcome 27 | `602e08a1b35c5b29b3c983ee7b1f85cc50569d6e` |
| Reference checkout for the RouteStart59 handler | `dort/if` `2ed52eda514046e7c309a1783b69d506e118fa88` |
| f1t3r RouteResult59, MM2 and the private delivery comparison at 59 | `afe2f59c0cc7cdc0e49ebda89c0ccf09a3399ff8` |
| Reference checkout for the RouteResult59 handler | `dort/if` `6b583b431768962c68102b321a8da7a1e338b4bd` |
| f1t3r RouteSend59, MM2 and the private comparison at Step 60 | `b369eabc051cb9e3d7fe30079a3631a35b7e03b6` |
| Reference checkout for the RouteSend59 handler | `dort/if` `b8aef1555661077722c28484a8a93ba2d64662f5` |
| f1t3r RouteAsk60, MM2 and the private comparison at Pause 60 | `560b75b25fae7b5aec20a66cbb54bfb8907cd598` |
| Reference checkout for the RouteAsk60 handler | `dort/if` `7087b628500bf09e08dab7a7fbeb998a4bba3a14` |
| f1t3r RoutePause60, MM2 and the private comparison at input 61 | `25628c5f26f35172bf2fb79bf8d5a3b6926de78f` |
| Reference checkout for the RoutePause60 handler | `dort/if` `0d259155d65f4530c0fbf2b72d14ce368d7eeef5` |
| f1t3r RouteInput61, MM2 and the private comparison at Start 61 | `7bcc2923613b482cb6477a9eb8d60f8d5497b85e` |
| Reference checkout for the RouteInput61 handler | `dort/if` `9fffde8455c3082e17592f1e53dd225aabed67b2` |
| f1t3r RouteStart61, MM2 and the private comparison at outcome 28 | `91e8f797ccee8a98a7df05b28e828fe05d944aed` |
| Reference checkout for the RouteStart61 handler | `dort/if` `254864d0c17ad155138ace61ba1128d439ced782` |
| f1t3r RouteResult61, MM2 and the private delivery comparison at 61 | `5441f614904f754b1183609291d6b6ca70882d80` |
| Reference checkout for the RouteResult61 handler | `dort/if` `0df84b83be850819eebe4d44b48a4962337658af` |
| f1t3r RouteSend61, MM2 and the private Step 62 comparison | `142eedf443033021211e9c42a28ab7a3c74876c1` |
| Reference checkout for the RouteSend61 handler | `dort/if` `8442a2279a5de44a9da3e8a51c23661aa26c7e04` |
| f1t3r RouteAsk62, MM2 and the private comparison at Pause 62 | `8d55d3b30fe5d199e9d41427ef7134fba8322f61` |
| Reference checkout for the RouteAsk62 handler | `dort/if` `93187c2c16723e46a200283d0524db057436b37c` |
| f1t3r RoutePause62, MM2 and the private comparison at input 63 | `ded7bad5b4c39f2d7f0b4b29819d4492c8fa6c37` |
| Reference checkout for the RoutePause62 handler | `dort/if` `99e36cb43a5d76b366bbfc664d31da2fdd4b7ceb` |
| f1t3r RouteInput63, MM2 and the private comparison at Start 63 | `8fe289df69ef0ea58b65657c27669541ab2b6db1` |
| Reference checkout for the RouteInput63 handler | `dort/if` `c69f8d8c24c7e777f3ccaa3f7517165ac58c3476` |
| f1t3r RouteStart63, MM2 and the private comparison at outcome 29 | `252852de43d546c37b5ebdb3841c8d92a6bad089` |
| f1t3r report at position 29 against the predecessor recovered at Start 63 | `617eb956081921ac47906b4f0f113835a919b4c9` |
| Reference checkout for the RouteStart63 handler | `dort/if` `1d3b91e546bfce4d71eb4cb3ae1858fe9d804175` |
| f1t3r RouteResult63, MM2 and the private delivery comparison at 63 | `0ca55ec980766b25bb8b801aaada285f3c3b5222` |
| Reference checkout for the RouteResult63 handler | `dort/if` `0727a609cde1c428baac45c601d3849c6ae6fa24` |
| f1t3r RouteSend63, MM2 and the private comparison at Step 64 | `28133881dd0af35bab7d43ed853fba73b385cad1` |
| Reference checkout for the RouteSend63 handler | `dort/if` `3b015c9f553b69049697bc9000ba1dcb1bce7ff5` |
| f1t3r RouteAsk64, MM2 and the private comparison at Pause 64 | `727bc1ded750617143dcd1fd97a5792dbbc0350f` |
| f1t3r delayed Step 64 read with rollback during paging | `e46073c8ca0946a8d8072451d1e207e3ca47b463` |
| Reference checkout for the RouteAsk64 handler | `dort/if` `cc3f88061fcc6a6fb44f21c2f872fdf18f8a98c4` |
| f1t3r RoutePause64, MM2 and the private comparison at input 65 | `b59cb222e398f7e0b9b8eecd638ecbd43d23948d` |
| Reference checkout for the RoutePause64 handler | `dort/if` `408c92123b2e2aefc44ddcf33d18cf6937742ba8` |
| f1t3r RouteInput65, MM2 and the private comparison at Start 65 | `ade293dd8ad9af21ddb8ffb6f21e07cfd812f740` |
| Reference checkout for the RouteInput65 handler | `dort/if` `2cf98ef78d06f36f5561b0b5a3f12aa2ee4d0c33` |
| f1t3r RouteStart65, MM2 and the private comparison at outcome 30 | `111973e1ff6bd737a80f3caf464d5f4611ef188f` |
| Reference checkout for the RouteStart65 handler | `dort/if` `094c7638c3929f81aadde7b6bd98961db950543d` |
| f1t3r RouteResult65, MM2 and the private delivery comparison | `700509b176f334f1a252179e1a083c44387f5984` |
| Reference checkout for the RouteResult65 handler | `dort/if` `22a55b96fb3096cce696bca3fa530ae51eb1fb21` |
| f1t3r RouteSend65, MM2 and the private comparison at Step 66 | `f443eebc26d4e0a268842e1569e6e768fddcfabb` |
| Reference checkout for the RouteSend65 handler | `dort/if` `306309ae15ee631fdcfd0d90bcd820bdce311c43` |
| f1t3r RouteAsk66, MM2 and the private comparison at Pause 66 | `39119ddc1d3b4db894b2971b01febdf848768ca9` |
| Reference checkout for the RouteAsk66 handler | `dort/if` `01e86694773356f7e1d82603b838834a3c497d99` |
| f1t3r RoutePause66, MM2 and the private comparison at input 67 | `2332f36dde7800a2968149180ce4f1e5d2286735` |
| Reference checkout for the RoutePause66 handler | `dort/if` `f4f25833459d099c135abe46a127446799c100c3` |
| f1t3r RouteInput67, nested MM2 history and the private comparison at Start 67 | `80ce09f18277db179c006c3c170ff91d16c44281` |
| Reference checkout for the RouteInput67 handler | `dort/if` `f4f25833459d099c135abe46a127446799c100c3` |
| f1t3r RouteStart67, MM2 and the private comparison at outcome 31 | `4847049137a7bcfb5507d4a6b9f17e593a67e2af` |
| Reference checkout for the RouteStart67 handler | `dort/if` `8948bd2a82f6ddd98b2024dbb8e345e549aa6f6e` |
| f1t3r RouteResult67, MM2 and the private delivery comparison | `31c47d3bbd9540c65ecaff4be6a0e7fcb0f723fc` |
| Reference checkout for the RouteResult67 handler | `dort/if` `4f07bc171cb5a0b74a012acec65afee090e1f7e5` |
| f1t3r RouteSend67, MM2 and the private Step 68 comparison | `be7524da95dbc8499380663625286cf477622639` |
| Reference checkout for the RouteSend67 handler | `dort/if` `07e9748403b192fa03cd3d98abb068e881ec9b4f` |
| f1t3r RouteAsk68, MM2 and the private Pause 68 comparison | `3f3626abb242f629e345b4fad14978420e5ac06a` |
| Reference checkout for the RouteAsk68 handler | `dort/if` `c7ceb7c016b47224c1ef1fb12d8d2db346edfdf6` |
| f1t3r RoutePause68, MM2 and the private input 69 comparison | `a1fb68368364bd8340fe92982d71e836d3269613` |
| Reference checkout for the RoutePause68 handler | `dort/if` `97890f1a70d04f71c0da40467a85d86f890c68d0` |
| f1t3r RouteInput69, MM2 and the private Start 69 comparison [after sync](../handoffs/claude_and_iterfly_mm2_spend_route.md#input-69-revisions-after-synchronization) | `ab221dd156876f12351c3f50ece2d4062f6c7648` |
| Reference checkout for the RouteInput69 handler | `dort/if` `4d32ea0a5bc7d89c4a53ad8adc42d8b138dd487b` |
| f1t3r RouteStart69, MM2 and the private outcome 32 comparison | `9b777039ea5f0fc40989cc81d6e8f92504b4d906` |
| Reference checkout for the RouteStart69 handler | `dort/if` `9b55b688ab6eaccfe468e7c57ef4dc5b6ef84211` |
| f1t3r RouteResult69, MM2 and the private delivery comparison | `e1a4783cdd7d31ae43418872847a12cea115cc7c` |
| Reference checkout for the RouteResult69 handler | `dort/if` `4bd3c6e5d915a8e4d4d8ac499e07db591c7c5461` |
| f1t3r RouteSend69, MM2 and the private Step 70 comparison | `c5c202c1c126873a3cfe909003ec43030123df6b` |
| Reference checkout for the RouteSend69 handler | `dort/if` `4bd3c6e5d915a8e4d4d8ac499e07db591c7c5461` |
| f1t3r RouteAsk70, MM2 and the private Pause 70 comparison | `274c5194f83ec068366612434670454322fa5451` |
| Reference checkout for the RouteAsk70 handler | `dort/if` `4bd3c6e5d915a8e4d4d8ac499e07db591c7c5461` |
| Reference checkout for the RouteReservation handler | `dort/if` `9faff051e9f8f2b563cfda6094d4713ff431171e` |
| Reference checkout for the RouteLocal handler | `dort/if` `25b5c7e49bf6dd29674e47d09a7f9b6f08f2d4bd` |
| Reference checkout for the RouteTransit handler | `dort/if` `e9db305de59f73f36514a418d325f954b13703bf` |
| Reference checkout for the RouteWinner and RouteSnapshot handler | `dort/if` `173af12034f0735060559e0b16bb1a235ba03513` |
| Reference checkouts for the RouteIntake handler | `dort/if` `b4f7849a3c22157eb1057800285814dfcf92cb96` and `3b8ef584816993372fe1eb980ec1631a2af0c871` |
| Reference checkout for the RouteClosed handler | `dort/if` `b4f7849a3c22157eb1057800285814dfcf92cb96` |
| Reference checkout for the RouteFollowing handler | `dort/if` `25aac3feac6877c9e7f6e6d2a76b8a7e9dca8fef` |
| Reference checkouts for the RouteReceipt handler and trial comparison | `dort/if` `cf31fb250fb0f0dcc31896524d70e0f1827ca663` and `d90fa62f912a8069184947b85bea0957d8f0c0d1` |
| Reference checkout for RouteStep, RouteRest and RouteChange | `dort/if` `689376e2236d45cad63d525b7b58c8b7f8ac9eef` |
| Reference checkout for RouteHelper and the idle shard review | `dort/if` `8e2eaaf7069bc015a9301a02b87eab5fb86783f9` |
| Reference checkout for RouteAfter through RouteAnswer, including the unsigned script | `dort/if` `d71dbfc5c3474aaf6d20fc5870df04607f4b2a85` |
| Reference bridge, caller and in-memory handler for the route comparison | `dort/if` `942f90b07e7a571eb21e4e7c6aececd4a9926510` |
| f1t3r Ask 40 assignment and repair base across Inspect, QueryAttempt and Decision | `0c2c5b8dc1bc3e212a8f13e3920dd3ef23932889` |
| f1t3r release lookup after the last unit ends in 402 or NoReply | `95dca79ca76fe93f17f77c153fe6b6c02ba9f25b` |
| f1t3r first-debit hold and earlier release in one bounded search | `95dea49f5828e2a95e2d6dd2b4e7c26440da74c9` |
| f1t3r ModelBuffered shard report and offline comparison | `7c46c3c9d4814bcccb04b1e323a5865b49c722de` and `3236f00d60cbf0f1d3c1f44222f0c1f4c05e4b55` |
| Successor and refusal controls' fake provider | `dort/if` `215cc8290209d35a75114927c59e455ecdfda2a8` |
| Delayed answer tests' fake provider and [release recovery review](../handoffs/claude_and_iterfly_incomplete_history_review_by_codex.md#saved-releases-after-a-reversed-rescan) | `dort/if` `eb5454f204dd799a992e5a11f2eae6d053cb0975` |
| Outage tests' fake provider and [release review](../handoffs/claude_and_iterfly_incomplete_history_review_by_codex.md#lookup-repaired-and-a-separate-release-check) | `dort/if` `5768ddb1c24ada5989c14827cd6cc53595e9663b` |
| Route tests' fake provider and [two-request review](../handoffs/claude_and_iterfly_incomplete_history_review_by_codex.md#checking-the-two-request-repair) | `dort/if` `2395aae8d7c9df34f00549905852dce9f9769842` |
| Return verdicts' fake provider and [reader recheck](../handoffs/claude_and_iterfly_incomplete_history_review_by_codex.md#one-map-and-a-second-value) | `dort/if` `a2eab4235d07f0d25eba3d367b34da2bad5b5ab9` |
| Prepared return's fake provider and [record filter review](../handoffs/claude_and_iterfly_incomplete_history_review_by_codex.md#an-installation-and-an-owner-supersede) | `dort/if` `1068c97dc9f510c69b0fb111ee638f9209113982` |
| Iterfly launcher, service layout, record format and fake provider | `dort/if` `9613078fac2f543ce839a00779b81b732ed920f5` |
| Iterfly journal source comparison, no rollout inferred | `dort/if` `3c4fdbc6d74c3dee49f788ba767fd56f53d89246` |
| F1R3FLY 0.4.46 | `b622788b9b2068618e2a0ff495f9a97ad18c2d5a` |
| MORK 0.1.0 | `b0de543edabf21c5e6389b4237fae66794a6f8b5` |

See the [source register](../../README.md#source-revisions) for
PathMap, parser, client and image pins. OpenRouter and WireGuard
links describe service and transport options consulted on
29 December 2026. We made no live provider request.

[layout]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docker/README.md#L65-L78
[status]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docs/node/README.md#L154-L159
[members]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docs/node/api-reference.md#L865-L888
[join]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docs/node/joining-a-network.md#L1-L12
[channels]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docs/rholang/10-system-channels.md#L332-L391
[boot]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docker/shard.yml#L67-L88
[queue]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docs/node/deploy-queue.md#L1-L18
[launcher]: https://github.com/dort/if/blob/9613078fac2f543ce839a00779b81b732ed920f5/shard/up.sh#L34-L36
[placement]: https://github.com/dort/if/blob/9613078fac2f543ce839a00779b81b732ed920f5/shard/local.yml#L51-L124
[records]: https://github.com/dort/if/blob/9613078fac2f543ce839a00779b81b732ed920f5/chain_llm/records.py#L1-L34
[services]: https://github.com/dort/if/blob/9613078fac2f543ce839a00779b81b732ed920f5/shard/up.sh#L151-L163
[journal]: https://github.com/dort/if/blob/3c4fdbc6d74c3dee49f788ba767fd56f53d89246/chain_llm/bridge.py#L369-L421
[start]: https://github.com/dort/f1t3r/blob/3fc5bc78aba1f1180bf9b7fd8d2b366b9e8614d1/rholang/query_start.rho
[worker]: https://github.com/dort/f1t3r/blob/3fc5bc78aba1f1180bf9b7fd8d2b366b9e8614d1/rholang/query_start_worker.py
[tests]: https://github.com/dort/f1t3r/blob/3fc5bc78aba1f1180bf9b7fd8d2b366b9e8614d1/rholang/test_query_start.py
[wg]: https://www.wireguard.com/#cryptokey-routing
[keys]: https://openrouter.ai/docs/guides/overview/auth/management-api-keys
[limits]: https://openrouter.ai/docs/api_reference/limits
[routing]: https://openrouter.ai/docs/guides/routing/provider-selection
[logs]: https://openrouter.ai/docs/guides/features/logs
[trace]: https://openrouter.ai/docs/guides/features/broadcast
