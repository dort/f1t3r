# Porting iter to MeTTa-IL so that the agent lives in the shard

[Exact source revisions](../../README.md#source-revisions) ·
[Version register](../versions.toml) · [Updating the two public guides](../publishing.md)

**Model calls, 29 December 2026.** [Which machines run Iter and
which ones ask the model?](model_calls_and_shard_roles.md) Keep one
agent on one shard. Test two independent model clients, each with
its own signer, provider credential and route. Record the request
before dispatch and the outcome before use. Compare assigning a
worker at Ask with a separate Start that either ready worker can win.
This is a Stage 3 proposal for the port. Iterfly keeps its bridge.

On the [two-client copy](model_calls_and_shard_roles_review_by_claude_response.md#two-model-clients-on-the-repaired-query)
one signer had priority through a block height. Offline, a second
signer could claim an open question after that height. A settled
claim survived either zero or one fake-provider acceptances and
prevented another Start. The [branch check](../handoffs/claude_what_a_stranded_cell_is_review_by_codex.md#offline-results)
also caught an injected silent arm that earlier delivery tests missed.
Independent host loss, native settlement and recovery of a saved
answer by a different signer remain open.

In the [transcript experiment](model_calls_and_shard_roles_review_by_claude_response.md#recovering-both-starts-from-one-read)
one Rholang peek recovered the frozen question, model claim and
later delivery claim through rollback. A fresh worker rejected
an exchanged signer or fake response. This is historical evidence.
It grants no repeat. In the [height comparison](model_calls_and_shard_roles_review_by_claude_response.md#which-claim-can-cross-the-cutoff)
the preferred signer remained eligible on an open job after H.
The [store checks](../handoffs/claude_what_a_stranded_cell_is_review_by_codex.md#checking-the-five-fields-and-the-rows)
also caught 13 changes that preserved reply counts.

In the [pre-publication interruption](model_calls_and_shard_roles_review_by_claude_response.md#forwarding-the-original-return),
the peer needed the winner's prepared return as well as the fake
provider row. Forwarding the unchanged submission applied the answer
once. A delayed copy was Ignored even after rollback. This offline
copy assumes verified inputs. The [bridge reader comparison](../handoffs/claude_and_iterfly_incomplete_history_review_by_codex.md#an-installation-and-an-owner-supersede)
also showed how a source filter could miss an owner supersede.
Check settled authority before an effect.

In the [expiry replay](model_calls_and_shard_roles_review_by_claude_response.md#which-note-reached-memory),
the saved submission could expire while a different Note by the
same winner applied the answer. A fresh read identified the writer.
Expiry alone left the original Start in place and issued no command.
The [revised bridge reader](../handoffs/claude_and_iterfly_incomplete_history_review_by_codex.md#one-map-and-a-second-value)
passed the single-map cases. With two synthetic values on one deploy
channel the order still affected whether a closed request was sent.

In the [two-queue experiment](model_calls_and_shard_roles_review_by_claude_response.md#losing-a-queue-before-or-after-start),
the live winner could confirm its claim through the other queue.
Losing the winning verdict left zero fake calls and no progress.
The [bridge recheck](../handoffs/claude_and_iterfly_incomplete_history_review_by_codex.md#checking-the-two-request-repair)
confirmed the fixes for a list beside a closure and two requests
at one ID. With one request beside an unrelated map the bridge
could send a request that owner preparation could not identify.
These were synthetic inputs.

In the [provider outage comparison](model_calls_and_shard_roles_review_by_claude_response.md#what-survived-the-provider-outage),
the winner could record a known refusal or a missing reply beside
its original Start. A missing reply left the same read with zero or
one fake acceptance. Neither report authorized another call. The
[bridge lookup repair](../handoffs/claude_and_iterfly_incomplete_history_review_by_codex.md#lookup-repaired-and-a-separate-release-check)
passed in both map orders. A separate synthetic case with two
automatic supersedes at one ID applied a decision to the wrong
request. Bind any release to the original attempt as well as
the decision that names it.

In the [late answer race](model_calls_and_shard_roles_review_by_claude_response.md#which-writer-resolved-the-reported-attempt),
a delayed answer reached memory once if it won. If the fixture
owner closed the attempt first, the answer stayed with the old
claim and produced no offer. In that case one read identified
both the owner decision and the late answer after receipt loss.
No repeat ran. The
[repaired reference bridge](../handoffs/claude_and_iterfly_incomplete_history_review_by_codex.md#saved-releases-after-a-reversed-rescan)
kept the other request held across restart. At `dort/if` `215cc82`
the [caller also checked both IDs](../handoffs/claude_and_iterfly_incomplete_history_review_by_codex.md#recovery-after-the-caller-checks-both-ids)
before clearing the saved attempt.

On a [separate copy with one successor](model_calls_and_shard_roles_review_by_claude_response.md#which-attempt-wrote-the-tool-result),
the owner decision closed the original Start. The successor's
scripted answer added A and C to memory once in all 24 offline
orders and signer combinations. One read recovered both attempts
through rollback. Simulated finalized blocks supplied an independent
check on who submitted the successor commands. No second model call ran.
The one occupied slot cannot take another pair.

On a [copy with two missing replies](model_calls_and_shard_roles_review_by_claude_response.md#when-both-late-answers-arrive)
the successor also reported NoReply. One read recovered both Starts,
both reports, the original owner decision and both late answers.
The agent stayed on hold with unchanged memory and no third Start.
Only the original attempt reached the in-memory provider. The
[route controls](model_calls_and_shard_roles_review_by_claude_round2_response.md#admission-and-finality)
also showed why an admission refusal on one queue cannot settle
a previous submission through another.

The [comparison with seven block entries](model_calls_and_shard_roles_review_by_claude_round3_response.md#seven-writers-after-two-missing-replies)
checked both attempts and the owner decision even when the same
client won twice. Without the independent log the provider outcome
remained unknown. On a [copy with one retiring role](model_calls_and_shard_roles_review_by_claude_round3_response.md#which-start-can-cross-retirement)
the other client could win new work. A prior grant survived the
cutoff. These tests used only offline fixtures.

In the [retirement recheck](../handoffs/claude_and_iterfly_mm2_retirement.md#confirmation-after-retirement)
a confirmation executed at the cutoff stopped the original holder.
The owner could close the unreported claim. A worker paused after
an earlier confirmation could still send. In a separate
[transcript test](../handoffs/claude_and_iterfly_mm2_retirement.md#what-note-104-retained)
one read recovered the exact client response through rollback.
The next repaired Note displaced it. An independent provider log
was still needed to check what reached the handler.

On a [copy preserving the earlier answers](../handoffs/claude_and_iterfly_mm2_model_history.md#two-responses-after-rollback)
two offline reads recovered both client responses through rollback
and another repaired Note. The worker started without either
client's files or any provider log. The following delivery Start
left the older record alone. Each repaired Note still copied all
earlier records. On the [retirement copy](../handoffs/claude_and_iterfly_mm2_model_history.md#can-a-late-report-change-the-closure)
a late NoReply left the original owner decision intact.

With [one owner command](../handoffs/claude_and_iterfly_mm2_note_index.md#which-owner-command-can-win)
the report could no longer change the target of closure. An answer
that arrived first could still reach memory. On a separate
[indexed history copy](../handoffs/claude_and_iterfly_mm2_note_index.md#three-responses-without-a-worker-journal)
three fresh workers recovered three repaired Notes. No older entry
was rewritten. Only the first two Notes had independent evidence
of a provider exchange. These were offline fixtures.

In the [402 recheck](../handoffs/claude_and_iterfly_mm2_request_encoding.md#what-the-peer-can-do-after-a-402)
the peer recovered a refusal reported before, at or after retirement.
The port still held the question. The reference caller cleared
the attempt on a known 402 and retained it on connection loss.
On a [separate copy](../handoffs/claude_and_iterfly_mm2_request_encoding.md#which-bytes-follow-the-winning-start)
Ask chose the request encoding. Two fresh workers recovered the
exact request and answer bytes after two tool rollbacks. Before
Note, identical reads still fit zero or one provider exchange.

In the [versioned refusal experiment](../handoffs/claude_and_iterfly_mm2_model_refusal.md#when-the-next-turn-can-start),
one read recovered the intended request and the winning client's
report. A known credit refusal ended that turn. A delayed agent
command opened a fresh question for the same input. After 32
synthetic refusals the next answer reached the repaired tool once.
A missing reply still held the original claim. The eight-block gap
is a test input. Spending limits and live timing remain open.

During [planned retirement](../handoffs/claude_and_iterfly_mm2_model_handover.md#a-refusal-across-retirement)
an already confirmed holder could report the refusal before, at
or after the cutoff. Only the peer could claim the next question.
NoReply still held the original claim. In a [separate allowance
test](../handoffs/claude_and_iterfly_mm2_model_handover.md#what-the-count-bounds),
three calls ending in 402 exhausted three units and left the input
visible. With 216 units, the final Start succeeded after 215
refusals. A flat GSLT number kept the peer read at 26 nested
lists. The wire request still grew. These are offline comparisons.

With [two units across retirement](../handoffs/claude_and_iterfly_mm2_model_debits.md#what-survives-both-lost-receipts),
two history reads recovered both debits after both return receipts
were lost. The peer's last unit could produce A and C, exhaust the
allowance on a second 402 or leave an unresolved claim on NoReply.
In the [revised window](../handoffs/claude_and_iterfly_mm2_model_debits.md#when-the-preference-ends)
retirement ended an unclaimed reservation at the cutoff. Existing
grants stayed with their holders. A [flat Past](../handoffs/claude_and_iterfly_mm2_model_debits.md#depth-of-the-peer-read)
reduced the peer read from 26 to 16 nested lists. The offline
worker checks its own reconstruction limit before proposing Start.
Native readability remains open.

Before the second return, [one runner read](../handoffs/claude_and_iterfly_mm2_model_unreported.md#one-read-after-the-second-start)
recovered both debits, the first refusal and the exact intended
requests. The same receipt fit a peer that lost its winning verdict,
one that stopped after confirmation and one whose request reached
the fake handler. All 16 offline schedules held the unreported
claim. Only an independent log could confirm the second exchange.
Neither a missing report nor a logged success authorized a repeat.

In the [saved answer comparison](../handoffs/claude_and_iterfly_mm2_saved_answer.md#which-copy-can-reach-memory),
the replacement needed the winner's prepared return, the matching
exchange and evidence that first publication was still due. In
16 offline orders the original and the forwarded copy produced
one A and C result despite loss of the Note receipt. The runner
returned Past once after comparing the two histories in Rholang.
Recovery with a lost copy still stalled.

In the [delayed answer race](../handoffs/claude_and_iterfly_mm2_delayed_answer.md#which-command-can-change-memory)
the client also reported NoReply on its last unit. When its saved
answer won, one tool result reached memory. When the fixture owner
closed the claim first, the agent retained the late answer and
made no offer. All 48 offline orders preserved both debits and the
original report. Neither outcome authorized another model call.

On the [copy with a successor after owner release](../handoffs/claude_and_iterfly_mm2_capture.md#what-the-owner-releases),
closure returned the turn to Rest with the input intact. Two spent
units stayed spent. With a third unit available from installation,
a fresh Ask and Start led to one A and C result in all 20 offline
orders. The earlier answer stayed with the closed attempt.

On the [interrupted upload copy](../handoffs/claude_and_iterfly_mm2_capture.md#what-survives-one-fragment),
the other client recovered the response prefix without local files.
Only a matching suffix from the winner completed the answer.
After owner closure it supplied evidence alone. If the winner
vanishes with the suffix, the read cannot recover those bytes.

On the [copy with a saved EndBody](../handoffs/claude_and_iterfly_mm2_suffix.md#what-the-replacement-needs),
one runner read paired the prefix with the still-open claim.
Forwarding required the winner's original submission, evidence of
the finalized prefix, both logged exchanges and a separate check
that first publication was due. In 176 of 192 offline orders the
answer reached memory once. In the other 16, owner closure came
first and the answer supplied evidence alone. After closure the
runner could distinguish an exhausted allowance from one unit left.

In the [late join comparison](../handoffs/claude_and_iterfly_mm2_late_join.md#what-a-late-reader-can-identify)
two finalized BeginBody submissions carried identical terms.
One read identified the stored writer. Only its matching saved
EndBody reached memory in all 16 offline schedules. In the
[ModelWindow race](../handoffs/claude_and_iterfly_mm2_late_join.md#modelwindow)
two clients competed after the preference ended. Each simulated
winner spent one unit and the scripted answer produced A and C
once. In [one run on the test shard](../handoffs/claude_shard_runs_of_model_window_review_by_codex.md)
the first read came after the preference ended. ClientA won.
ClientB's Start settled Ignored five heights later on retry.
Together the settled Starts cost 405,418 phlo. Dispatch stayed off.

After [rollback and a second repair](../handoffs/claude_and_iterfly_mm2_release_history.md)
three reads recovered four model attempts on a separate copy.
The owner had closed an interrupted upload. Its delayed suffix
stayed with that attempt in 16 offline schedules. The successor's
A and C and the new repair's A and D kept their own writers.

In the [assignment comparison](../handoffs/claude_and_iterfly_mm2_assignment.md#who-can-finish-the-question)
an immediate grant to A took four simulated commands from Ask
through the final history read, against six with a separate Start.
With A down before Ask the immediate grant held the question.
Both separate Start copies let B finish. After A won, B held in
all three designs with either zero or one fake exchange. The
comparison assumes a single original recipient for an immediate
grant. In [one serial shard run per copy](../handoffs/claude_shard_runs_of_model_assignment_review_by_codex.md),
Ask through Note including confirmation cost 1,075,273 phlo
with the immediate grant, 1,379,112 with an open Start and
1,378,481 with a preferred Start. No retries were reported.
The preferred client's first read came after exclusivity ended.
In the offline test, retirement left the immediate grant spent.
Independent host loss remains open.

In the [two-queue comparison](../handoffs/claude_and_iterfly_mm2_model_claim.md#two-clients-with-separate-queues)
the winner could finish while the other Start was pending.
One runner read recovered the winning Start and debit before
or after Note. Eight of 16 offline schedules put A and C in
memory once. The other eight held. Losing the winner's own
receipt left the same claim as losing the provider reply.
Neither restarted client sent anything.

After a known 402, [one read by either Step](../handoffs/claude_and_iterfly_mm2_model_claim.md#the-refusal-and-the-live-grant-in-one-reply)
can now identify a second live Start while the refusal is still
the head. The runner checks both debits against the original
refusal writer. After the second outcome, only the new Step
finds the pair directly. Twelve offline NoReply reports split
evenly between zero and one acceptance on the second question.
Only the independent fake log could tell them apart.

After the [helper checked the latest Note](../handoffs/claude_and_iterfly_mm2_delivery_peek.md#when-the-helper-waits),
a [separate runner read](../handoffs/claude_and_iterfly_mm2_delivery_status.md#one-read-across-a-delivery-hold)
recovered the delivery hold and later the owner's confirmation.
A second question returned the same A and C. After rollback both
confirmations still named their own writers. Stops before and
after acceptance gave the same hold in six offline histories.
Only the temporary destination could distinguish the two.

In the [buffered question test](../handoffs/claude_and_iterfly_mm2_delivery_status.md#one-slice-and-a-buffered-question),
one slice recovered the original confirmation even after 128 later
rows. While the helper was unavailable, the owner could confirm
the send and the agent could issue another Ask in the same turn.
Only the helper could answer with Rests. The buffered question
reached the repaired tool once after restoration. The fixture
could not finish that turn during helper loss.

On the [copy recording the buffered turn](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#which-resume-won-and-when-the-answer-arrived),
one read distinguished two competing Resume writers after both
receipts were lost. In six offline pairs a second queue serving
the same helper role let the next local Note finish during the stop.
With only the stopped queue it finished later. The two histories
were identical. Independent observation times separated progress
during the outage from catch-up. That copy ended at the local Note.

With an [explicit buffered request for a reply](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#which-reply-reached-the-destination),
the Buffer writer identified a new input after Pause. In six
offline pairs, one new model call and one new delivery finished
during the stop only with a second queue for the same helper role.
When the helper lost its winning send verdict, the two controller
reads stayed identical and only the old reply reached the destination.
A runner naming the earlier Buffer writer can now detect when a
second Buffer has replaced it. Host loss remains untested.

After [interruption of the buffered reply](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#which-step-followed-the-second-send),
a matching owner confirmation let the agent take another Step.
Two reads recovered its writer after both competing receipts were
lost. A mistaken owner statement before acceptance gave the same
reads. Only the destination log distinguished the outcomes.
Six offline runs continued during the stop with a second queue
for the same role. The [ModelBuffered scenario](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#modelbuffered-for-the-race-host)
lets the race host replay the controller path with dispatch off.

On [a separate copy](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#a-fresh-reply-after-pause)
the helper answered the further Ask with Rests. A replacement
recovered the Pause writer and traced a fresh input to its own
reply. With two queues the buffered and fresh replies both reached
the destination during the simulated stop. With one, both arrived
after restoration. The same three reads also survived loss of the
fresh send verdict. Only the independent logs and clock showed
which replies arrived and when. E1 still needs a host loss test.

[Before the fresh Note](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#the-claim-before-the-third-delivery),
one runner read identified the live Step and Start against the
earlier Buffer and Pause. With the primary helper queue stopped,
losing the Start verdict and losing the reply after acceptance
left identical reads. The fake provider counted zero fresh calls
in the first case and one in the second. Neither restarted client
repeated the call. The fresh input remained unanswered in both.

On ReleaseRefusal a runner can [look up the first fresh grant by Buffer and Pause](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#finding-the-first-grant-by-buffer-and-pause)
before the client reports. The lookup checks the assignment at
Start even if the client has since retired. In 18 offline
restarts the same grant fit no arrival, a lost 200 or a lost 402.
One unit stayed spent. The read grants no repeat or publication.

With [the winner's saved answer](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#who-delivered-the-saved-answer)
and independent evidence of readiness for first publication,
all 24 offline schedules delivered once during the simulated stop.
The delivery read identified which copy won even with both receipts
lost. A provider log alone still left a hold. Claude's separate
[ModelBuffered run](../handoffs/claude_shard_runs_of_model_buffered_review_by_codex.md)
cost 9,197,427 phlo for 26 scripted batches through the second
confirmation, the following Ask and three reads. Dispatch was off.

When [NoReply raced the saved answer](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#recovering-the-late-bytes-by-step),
a read by Step recovered the writer and response bytes after
both receipts were lost. All 24 offline schedules spent one
fresh unit and reached the fake provider once. The 12 answers
that settled first produced A and C and one fresh delivery each.
The 12 reports that settled first kept the late answer as evidence
and held the input. Neither client repeated the call.

On a separate F8 copy the [fixture owner's exact release](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#the-restart-before-the-second-debit)
left one unit. In 48 offline schedules an agent wake and a new
confirmed Start led to a deliberate second acceptance. Losing
the winning Start verdict left both units spent with only one
acceptance. When [both calls reported NoReply](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#when-both-fresh-attempts-report-noreply),
the reader recovered both reports and kept late answers with
their own Starts. All 24 orders held without a third call.

If the [last unit ended in a reported 402](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#two-spent-units-and-one-reported-refusal),
one Rholang read on a separate copy identified the two debits,
owner decision and single refusal. In 24 offline schedules the
late first answer stayed with its original Start. Losing the
second reply left a hold even when the handler logged a 402.

[Before the owner decides](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#recovering-the-first-hold-without-a-step),
the ReleaseRefusal runner can find the first NoReply without
the Step or Start ID. It checks the frozen question against the
live wait and the adopted repair. In 18 offline restarts the
same hold fit no handler arrival, a lost 200 or a lost 402.
Neither a read nor a late answer spent the remaining unit.

[Before the wake](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#recovering-the-owner-release-before-resumemodel),
a runner on ReleaseRefusal can recover the exact owner decision
without the first report key. The read and the agent wake each
check the repair's adoption. In 36 offline schedules both the
owner and wake verdicts were lost. The next Ask opened once
and left the second unit available. A new call still requires
its own Start.

Before the second outcome, [one read of the live question](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#the-live-question-before-the-second-report)
found the release and checked the active MM2 repair even after
loss of the first key. In 24 offline pairs the same archive head
survived both the wake and the next Start. Only Start spent the
second unit. Losing its winning receipt left the question on hold.

On the [ReleaseRefusal copy](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#the-live-hold-identifies-both-reports)
the runner can now recover both NoReply reports and the owner's
release from the live hold without a saved key. In 54 offline
reset schedules the two debits stood. The same controller record
fit zero, one or two arrivals at the handler.

After [either second report](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#checking-both-reports-against-the-live-adoption),
the runner checks the adopted MM2 repair in the same snapshot.
Two reports naming the same wrong base previously passed. A
missing decision or a mismatch now stops the live read. After a
reported 402 the first release remains available as history.
Neither read authorizes another Start.

When [the second answer reached the tool](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#the-successor-note-and-its-delivery),
the release read linked the owner decision to one new A and C
result. In 24 offline pairs, the first late answer stayed with
the old Start on either side of the second Note. Both copies
spent two units. Only the helper that received its winning Start
verdict delivered. A later head can still leave the first report
marked Archived during an active turn.

On ReleaseRefusal the runner can [find the live Note without a key](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#recovering-the-live-note-without-a-saved-key)
from the offer through the following local Ask. Both reads
check the adoption and replay the tool on a private copy.
Changing the Note, offer and Past together to the other repair
mode's answer failed that check. The read leaves dispatch alone.

Through [the next local Ask](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#the-owner-statement-and-the-destination-after-release),
the same release read now identifies the delivery hold, the
owner's confirmation and the winning Step. In 24 offline pairs
the same statement let both copies continue. Only one
copy in each pair had delivered the reply. Both units stayed
spent. After Pause and rollback the confirmation survived in
Past, but the live record of the Step writer had cleared.

In [the F8 rollback check](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#reading-the-released-pair-after-rollback),
one Rholang read and two separate reads recovered the same
release, both model attempts and the owner's confirmation in
24 offline pairs. Only the destination log distinguished a send
from a mistaken statement. When another repair answered A and D
for a new input, the earlier pair still identified A and C.
That reader required both historical positions and granted no retry.

Starting from [the later Note alone](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#two-links-from-a-later-head),
a runner can now find both positions without a model client's
journal. In 24 offline pairs the linked read recovered the same
release and confirmation as the explicit lookup. Only one copy
in each pair had delivered the reply. The read stopped if the
head moved or a link changed. Independent host loss remains open.

After [another confirmed answer](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#the-release-behind-several-confirmed-answers),
the runner followed the chain from position 7 through 6 to the
released pair at 5 and 4. A fresh worker checked each Step and
Start against the preceding key and each confirmation against the
next question's history. The same lookup worked from 8 and 10.
An intervening second debit after a 402 stopped the search. The
older pair remained readable by its own keys. No read granted a retry.

In the [bounded lookup](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#following-a-402-across-bounded-pages),
the runner checked the 402 summary at 8 against the report at 7
and followed its link to 6. From 18 two partial reads and a
third read recovered the same owner release at 4 and 5. Each
used at most seven private slot lookups. The worker rejected
a skipped page and a changed head. That version required an
answer on the first debit to start the lookup.

The [next reader](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#continuing-while-the-head-advances)
found the same pair while the 402 at 7 or its answered successor
at 8 was still the head. A lookup started at 18 finished at 20
across two new Notes and a rollback. Only the first page needed
the original head. A second refusal or missing answer at exhaustion
still stopped discovery. [ModelRelease](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#modelrelease-for-the-race-host)
replayed a full seven-lookup page and a continuation after a new
Note in 100 synthetic batches. In [one serial shard run](../handoffs/claude_shard_runs_of_model_release_review_by_codex.md)
the two searches including their head reads cost 3,995,656 and
5,453,178 phlo. Both recovered the same owner release. Dispatch
stayed off. The most expensive page used 19.93% of the host's
requested limit. The seven comparable turns grew from 4,599,944 to
8,182,632 phlo. When extended offline, the worker reached its
[counter limit](model_calls_and_shard_roles.md#how-long-the-model-worker-can-keep-taking-turns)
before Start on turn 125. The run predates the
two report cases below.

With [a second report at 8](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#the-second-report-and-the-earlier-release),
the runner now checks the first refusal at 7 and follows its link
to 6. From there the same lookup finds the owner release at 4 and
the answer at 5. A second 402 exhausted the fixture allowance.
A missing reply held the question whether the fake provider saw
the request or not. Neither case led to a third Start. From 18
the worker finished in three pages with at most seven private
lookups per page.

During [a newer first-debit hold](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#the-first-debit-hold-and-the-earlier-pair)
the runner used the current head to find the same older release
without knowing either historical position in advance.
One unit remained on the new input. No repeat was authorized.
Losing a 402, losing a 200 and resetting before arrival all
produced the same reads. A late 200 filled in the new transcript without changing
the earlier answer. The read records the hold at its first page.
An owner decision can settle before the remaining pages arrive.

[ModelRecorded](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#modelrecorded-for-the-race-host)
saves each confirmation under the Note and send writers. Both
offline searches recovered the same two requests as ModelRelease.
The worker still checks the frozen history. A confirmation alone
neither establishes delivery nor wakes the agent. The 100 batches
added eight writes at Recorded and eleven peeks on the three pages.
The [independent check](../handoffs/claude_and_iterfly_mm2_buffered_turn.md#which-model-submissions-back-the-two-paths)
caught a substituted model Start that preserved every delivery
statement. In [one paired shard run per copy](../handoffs/claude_shard_runs_of_model_recorded_review_by_codex.md),
the two searches together saved 2,174,308 phlo including their
initial reads. The eight confirmations cost 246,384 more. Across
all 100 commands the indexed copy saved 1,892,704 phlo (3.09%).
The seven comparable turns still grew by about 600,000 phlo per
turn. Dispatch stayed off.

Against [the repeat of ModelRelease](../handoffs/claude_shard_runs_of_model_recorded_review_by_codex.md#what-the-repeat-establishes)
the indexed copy saved 1,898,938 phlo. Each of the seven comparable
turns still cost more. The receipt sizes alone cannot tell us how
much of the variation came from execution heights or writer IDs.

For cost forecasts, record the lengths of the deploy IDs that
later commands name. The [ModelRelease table](../handoffs/claude_shard_runs_of_model_recorded.md#execution-height-and-depth-for-every-batch-of-both-runs)
includes IDs of 138, 140 and 142 hex digits. In an offline replay
at the same heights, extending just the two 138-digit IDs at 69
and 96 to 140 added two bytes each to the terms at 70, 71 and 97.
Thirty receipts changed size. This gives no minimum difference
in phlo between runs.

The [ModelPast experiment](../handoffs/claude_and_iterfly_mm2_past.md#eight-checkpoints-and-one-cold-read)
adds a private page at Pause on a separate ModelRecorded copy.
The [native comparison](../handoffs/claude_shard_runs_of_model_past_review_by_codex.md)
put the first 100 batches at 34,794,192 phlo, down 43.1% from
ModelRelease and 41.3% from ModelRecorded. Compact receipts took
221,137 bytes against 665,892 and 666,532. The first 18 batches cost more.
All seven comparable turns cost less, though ModelPast still
grew by 17,129 phlo per turn on average. A cold replacement paid
another 1,298,784 phlo for ModelHistory and seven pages to
recover the last frozen request. Only one cold length was priced.

The [flat worker](../handoffs/claude_and_iterfly_mm2_past.md#the-replacement-at-turn-125)
completed turn 130 with the original wire format. The linked
historical reader stops on question 258 after turn 126. The
[ReleaseRefusal scripts](../handoffs/claude_and_iterfly_mm2_past.md#releaserefusal-on-the-race-host)
[passed on the test shard](../handoffs/claude_shard_runs_of_model_restart_review_by_codex.md#what-the-three-restart-runs-cost)
with dispatch off. After the second grant a refusal ended the
turn, another NoReply held it and a Note offered A and C.
In the [offline replay](../handoffs/claude_shard_runs_of_model_restart_review_by_codex.md#which-step-followed-confirmation)
the Ask rule matched the facts after Note. The delivery job
blocked Step until the owner's confirmation. Actual receipt at
the destination remained unknown.

The [flat historical reader](../handoffs/claude_and_iterfly_mm2_past.md#two-notes-after-question-256)
recovered questions 258 and 256 from the same 125 pages, even
after four more turns. Two indexed reads and a separate Rholang
copy using one archive snapshot agreed on all 128 adjacent pairs
in the offline schedule. The joined read saved one submission
and also checked the private confirmation. An owner statement
omits the model Start. Compare the archive with the original
grants to detect a consistent substitution. No read permits a
repeat. The number of pages and the full request size still grow.

In [one ModelPastPair shard run](../handoffs/claude_shard_runs_of_model_past_pair_review_by_codex.md)
the joined read saved 12,536 phlo (0.81%) including seven pages
on each route. It returned 199 more receipt bytes. The lookup
accounted for 197 of those bytes and page 6 for two. In the
offline check, the joined walk detected a changed owner decision
on page 7. Both walks agreed on altered
requests when the change was on pages 1 through 6. MM2 caught
all 14 altered reads against the original writes. Two additional
history reads recovered the six older confirmations offline.
The shard run did not price those two reads.

When the runner [stopped after page 64](../handoffs/claude_and_iterfly_mm2_past.md#resuming-at-page-63),
a replacement at head 131 recovered those same questions from
position 127. With 62 verified pages available it resumed at 63.
The joined lookup and remaining pages took 64 reads against 126
from scratch. Moving the cache in full would transfer more bytes
than those reads saved. In the shorter ModelPastResume replay
the agent finished another turn during the interruption. MM2
matched all six pages to their original Pause writes. The
[revised comparison](../handoffs/claude_and_iterfly_mm2_past.md#checking-position-8-after-the-new-turn)
also checked that both replacements read position 8 at head 9.
It rejected a stale head even when all readers agreed. At the
correct head, changing a Start height in all three reads changed
the reconstructed request without changing its size. The
[check against both original entries](../handoffs/claude_and_iterfly_mm2_past.md#comparing-the-two-entries-with-the-original-writes)
now catches that change for either question offline.

In [one ModelPastResume shard run](../handoffs/claude_shard_runs_of_model_past_resume_review_by_codex.md)
a replacement with three verified pages spent 924,384 phlo
against 1,387,962 from scratch. It saved three deploys and
463,578 phlo (33.4%). The interrupted reader had already spent
900,787 phlo. Together the two readers cost 437,209 more than
one uninterrupted cold walk. The agent's intervening turn and
the release search are separate. Dispatch stayed off. Loss of
a separate host remains untested.

When [the tool changed during recovery](../handoffs/claude_and_iterfly_mm2_past.md#resuming-across-rollback-and-a-second-repair),
a rollback, local query and new MM2 lesson put three Pause pages
between adjacent model answers. The runner used both adoption
records and the original Step and Start keys to recover the
answers. Augment kept the revised result as a prediction.
Replace used it on the offer. A late answer to the released
attempt changed neither offer. This offline check leaves the
independent worker outage and outside acceptance tests open.

With [one model client absent before the revised question](../handoffs/claude_and_iterfly_mm2_past.md#either-client-can-answer-after-the-new-lesson),
the other client reconstructed the prompt from the runner's
reads. B could win after A's preference expired. The original
reader missed B's answer. The corrected Rholang peek follows
either winner. Each mode reached the in-memory fake once with
either survivor. A stop just before or after acceptance left
the same claim and no second Start. The test used one machine.

Between [the new Note and the helper Start](../handoffs/claude_and_iterfly_mm2_past.md#the-answer-before-the-helper-start)
a replacement can now recover the model exchange. The runner
checks the live offer and the GSLT result against the latest
archive entry. In 44 offline schedules the helper won during
recovery. The first read still showed the offer. A fresh read
identified the winner. Neither observation authorizes a send.

The [two questions before the new lesson](../handoffs/claude_and_iterfly_mm2_past.md#three-questions-with-either-model-client)
could also go to B. The nine-role reader had assumed A won
both. It now checks each question's own winner and window.
In all 16 client orders and repair modes a replacement recovered
three exact exchanges. A fresh reader accepted a plausible
change of signer. A returning reader detected all 32 changes
using its saved observations. MM2 independently detected them
using the original grants. The runner stayed available.

At [the next input after the second repair](../handoffs/claude_and_iterfly_mm2_past.md#the-next-two-questions-under-the-same-repair),
both clients stalled because the two latest Notes used different
repairs. A runner can now follow the delivery pages back to the
lesson, checking each Note and private confirmation. In 16
offline histories fresh clients finished questions 29, 31 and
33. When a paused client returned during 33, all 48 delayed
Starts for 31 were Ignored. The runner and the in-memory handler
remained available on one machine.

When a [later model client stopped after Note](../handoffs/claude_and_iterfly_mm2_past.md#the-offer-on-a-repeated-question),
recovery previously required the helper to claim the offer first.
A runner can now check the offer and the revised tool's adoption
in the same snapshot. In 48 offline interruptions a reader that
had seen the offer for question 31 recovered that exchange after
33 finished. Four readers stopped before their first peek saw 33.
The observation gives no permission to send. The [helper checks
the Note before taking the cell and archive](../handoffs/claude_and_iterfly_mm2_past.md#the-wait-precedes-the-take).
In the missing-Note simulation, the offer stayed open and both
stores remained available for other reads.

When [the winner stopped before Note](../handoffs/claude_and_iterfly_mm2_past.md#the-first-debit-before-a-repeated-note),
the latest archived answer still belonged to the preceding input.
The runner can now read the live grant and the key to its history
in one peek at the job and debit. In 48 offline checks
a fresh reader recovered the intended bytes and both MM2 files.
Losing a winning verdict, a success or a refusal left the same
claim. Both clients stayed on hold. The outside outcome remained
unknown without the handler log.

When [the winner saved its answer before stopping](../handoffs/claude_and_iterfly_mm2_past.md#which-return-wrote-the-repeated-note),
the replacement checked the same grant again after reconstructing
the request. A matching exchange, the exact prepared return and
independent evidence that first publication was due let it forward
the original unchanged. In all 13 offline interruptions where
the answer arrived during recovery, the replacement withheld the
copy. In each of 16 races one Note reached memory. A separate
rollback test recovered the writer by position, Step and Start.
Coordinating first publication across machines remains open.

When [the first report was NoReply](../handoffs/claude_and_iterfly_mm2_past.md#the-first-hold-after-the-second-lesson),
a fresh runner recovered the exact question and both MM2 files.
It checked the report against the live wait and adoption. All
12 walks interrupted after the first peek still described the
original hold after the owner released it and the next attempt
also reported NoReply. A fresh peek refused the second hold.
Neither a hold nor a late answer authorizes a repeat. The
[wake after release](../handoffs/claude_and_iterfly_mm2_past.md#the-wake-after-the-owner-release)
now checks the current adoption before opening question 32.
Only Start spends the next unit.

After [losing both the key and the release receipt](../handoffs/claude_and_iterfly_mm2_past.md#the-first-report-behind-the-second),
one runner read recovered the decision and found the first
report behind the second. Twelve more reads reconstructed both
requests. [Either client](../handoffs/claude_and_iterfly_mm2_past.md#a-live-start-after-losing-both-receipts)
could win question 32 after the exact release and wake. A
success reached the tool once. Two late answers left memory
unchanged. The same reads fit zero, one or two arrivals at
the in-memory provider.

After [two outcomes shared one Pause](../handoffs/claude_and_iterfly_mm2_past.md#two-outcomes-on-one-page),
the next client checked the delivery against the private
confirmation, followed the second grant back to the exact
release and recovered the earlier lesson. All 16 requests for
question 34 matched the full history offline. A new claim or
NoReply on 34 was also recoverable. Success opened 36. In the
[second release case](../handoffs/claude_and_iterfly_mm2_past.md#repeating-the-checks-and-the-next-interruption)
the pinned lookup found the decision for 34. The live reader
could not recover it without the key. The client stopped
before starting 35. Continued service during an outage remains
open.

On a [separate nine-role copy](../handoffs/claude_and_iterfly_mm2_past.md#checking-the-owner-decision-at-start),
Start rechecks the exact owner decision behind a released Ask.
After a synthetic loss or substitution between wake and Start
the client produced no request. With the original Pause writes
available, 32 schedules continued through both releases and
opened question 37.

A [cold client on Spend](../handoffs/claude_and_iterfly_mm2_past.md#finding-report-13-with-two-runner-reads)
needed no saved key for the second release. ModelHistory found
the first debit at 13. ReleaseHistory checked that exact report
and the live Ask. The client followed the confirmed pair back
to the lesson and checked both owner decisions. All 32 offline
requests for 35 matched the Pause writes in 15 runner reads.
No losing Start produced a request.

For [fresh input at 37](../handoffs/claude_and_iterfly_mm2_past.md#how-the-next-input-reaches-question-37),
SpendPast checked the open Ask with the last confirmed pair.
The replacement then followed the preceding pair to the lesson.
All 64 offline requests matched the original writes in 14 runner
reads. Neither of the two late answers changed the new request.
The committed general reader still stalls at this offset.

The separate [ModelSends copy](../handoffs/claude_and_iterfly_mm2_past.md#one-live-helper-grant)
keeps one current helper grant and seals its predecessor when a
new model outcome arrives. After eight turns the synthetic live
index fell from 4,137 to 1,873 bytes. Counting the extra private
records brought the total for those structures to 5,327 bytes.
At turn 130 all 131 positions matched their original snapshots.
An owner statement omits the helper's Start height. Recovering
that statement still cannot establish delivery.

In [one serial run of each copy at the same revision](../handoffs/claude_shard_runs_of_model_sends_review_by_codex.md#the-paired-comparison-at-bb4ebdc),
ModelSends saved 538,260 phlo through batch 100 against ModelPast.
The eight Notes cost 168,618 more. The three release pages with
fourteen extra peeks saved 457,945. Turns 2–8 ranged from
3,205,213 to 3,208,770. The eight cold reads saved another
10,943. In simulation the last request remained recoverable
without any earlier sealed grants. A lookup of the preceding
grant waited. Dispatch stayed off.

[Three unsigned scenarios](../handoffs/claude_and_iterfly_mm2_past.md#three-scenarios-ready-for-the-race-host)
combine the sealed grant storage with the nine-role repair.
They measure ordinary turns, competing Starts and a cold
release walk separately. Each script uses four active roles.
The cold installation includes a synthetic second lesson.
In [Claude’s shard runs](../handoffs/claude_shard_runs_of_model_repair.md)
the carried Start cost 89.83% of the winner and the 13 cold
reads cost 3,687,351 phlo. [Seven comparable turns](../handoffs/claude_shard_runs_of_model_repair_review_by_codex.md#what-changed-per-command)
cost 8.47% more than ModelSends overall. Delivery Start cost
less in every pair. The runs predate both the additional
Start check and SpendPast. Dispatch stayed off.

The [two Spend scripts](../handoffs/claude_and_iterfly_mm2_past.md#two-spend-scripts-for-the-race-host)
[ran on the test shard](../handoffs/claude_shard_runs_of_model_spend_review_by_codex.md).
At 35 the fifteen runner reads cost 4,690,422 phlo. The same
owner decision at position 13 survived the second Start and
NoReply. The second debit stayed spent as the head advanced
to 14. At 37 both walks finished before either Start. Both
settled receipts named A's grant. B's fourteen reads and
refused Start cost 5,171,781 phlo, or 5,432,516 with its probe.
The scripted answer produced A, C and D. Delivery stayed open.

[After either winner disappears](../handoffs/claude_and_iterfly_mm2_past.md#a-cold-audit-after-start-and-noreply),
a runner recovered the original request at 35 and 37 in all
128 offline checks after Start or NoReply. At 37 before the
report the runner relied on the preceding Pause for the owner
statement. A separate Rholang copy compared it with the private
confirmation and caught a substituted writer in one fewer read.
Both routes leave the provider outcome unknown and grant no retry.

On a [separate Spend copy](../handoffs/claude_and_iterfly_mm2_past.md#when-the-losing-client-can-stop)
the runner checked the unclaimed question before each of the
thirteen remaining page lookups. In 52 offline races a rival
won during that part of the walk. The next read stopped the
loser before Start. In four races the rival won after the last
page and the losing Start still settled Ignored. In the
[two guarded scripts](../handoffs/claude_and_iterfly_mm2_past.md#two-guarded-schedules-for-question-37)
the complete race took 40 submissions offline with one probe by B.
When A won between B's first and second guarded pages, B stopped
on its third runner read and the script took 28. Each additional
probe delayed both schedules by one batch.

In [two guarded runs on the test shard](../handoffs/claude_shard_runs_of_model_spend_page_review_by_codex.md)
B needed one probe in each. When A won early, B's three reads
cost 1,932,793 phlo. A's full walk cost 491,041 more than its
earlier unguarded walk. When both finished reading, the two
walks together cost 981,215 more. B won through queue 2.
A's Ignored receipt six heights later still named B's grant.
The scripted answer reached Note once and delivery stayed open.

When [A disappeared after B stopped](../handoffs/claude_and_iterfly_mm2_past.md#the-first-eligible-probe-and-a-lost-winner),
18 offline reads recovered the exact request for 37. The same
grant and debit survived with zero or one arrival at the fake
provider. Neither client could repeat the call. The agent still
owed an answer.

With [either client absent before input 37](../handoffs/claude_and_iterfly_mm2_past.md#recovering-question-37-after-the-client-finishes-alone)
the survivor finished through Note in eight offline histories.
Each had one arrival at the in-memory handler. After losing
the client files, a runner recovered the request and recorded
response in 16 reads. The independent log showed which response
encoding the handler had selected. The helper's offer
was still open. Independent machine failure remains untested.

When [the guarded winner vanished before publishing its answer](../handoffs/claude_and_iterfly_mm2_past.md#which-copy-can-finish-question-37),
a fresh worker matched the original return in 19 reads. It
needed one matching handler record and separate evidence that
first publication was due. A Note or NoReply arriving during
recovery stopped all 36 attempts to forward. After the last
read, NoReply could still win. The late answer then stayed
with the hold and left memory unchanged. These were offline
tests with synthetic writers.

When [the next answer displaced Note 15](../handoffs/claude_and_iterfly_mm2_past.md#recovering-note-15-after-question-39),
the saved position, Step and Start still identified the writer
and exact bytes for 37. The runner recovered them in 17 reads
instead of 16. In 30 offline interruptions it preserved the
helper status observed on the first read. A later helper grant
was visible on a fresh lookup. Neither read proves delivery.

When [37 was superseded and its answer arrived late](../handoffs/claude_and_iterfly_mm2_past.md#question-38-after-the-third-release),
the peer needed its own Start and confirmation for 38. In all
84 offline histories only 38 added a tool result. After rollback
a runner recovered both requests in 16 reads from the head at
16. MM2 matched the two independent arrivals. The late answer
stayed with the original report, including across rollback.

When [both answers arrived after NoReply](../handoffs/claude_and_iterfly_mm2_past.md#when-the-second-grant-is-spent-and-both-answers-arrive-late),
the GSLT Answer rule alone would still accept 38. The controller
recorded the late bytes without running a tool or changing memory
in either order. A fresh worker recovered both requests in 15
reads. MM2 matched both arrivals in 24 offline histories. The
exhausted grant left the turn halted under option C. E1 requires
a successful continuation.

With [a saved return for 38](../handoffs/claude_and_iterfly_mm2_past.md#rechecking-the-release-before-forwarding-answer-38),
a fresh worker checked both attempts and rechecked the live
successor on read sixteen. In twelve offline histories MM2
matched the original submission to the independent handler
record and evidence that first publication was due. A late
answer for 37 could arrive during recovery. A competing Note
or NoReply for 38 stopped the relay. No third call was made.

In [two SpendRecheck schedules](../handoffs/claude_and_iterfly_mm2_past.md#two-outcomes-after-the-same-spendrecheck)
the same client held both grants. The answer to 37 arrived
during recovery. In [one test shard run per ending](../handoffs/claude_shard_runs_of_model_spend_recheck_review_by_codex.md),
rechecking the release saved 6,539 receipt bytes and about
706,000 phlo compared with repeating the full lookup. After
38 settled the live read returned empty in both orders. The
archive identified the writer of the Note or the second report.
Neither script exercised delivery.

After [losing the verdict and the earlier report key](../handoffs/claude_and_iterfly_mm2_spend_outcome.md#what-a-fresh-runner-learned),
a fresh runner recovered both requests in fifteen reads. The
first peek distinguished a Note awaiting a helper from a
NoReply with a late answer. MM2 matched the two handler logs
and the settled writers in 36 offline histories. The read
granted no send or repeat.

On a [separate copy with one route per model signer](../handoffs/claude_and_iterfly_mm2_spend_route.md),
a mismatched Start left question 38 open with one unit remaining.
A route change after winning stopped the worker with both units
spent. Each matching signer could win on its own copy and reach
one in-memory handler. MM2 checked the release, route and second
grant against the runner and client observations.

With [the latest route stored beside the debit](../handoffs/claude_and_iterfly_mm2_spend_route.md#what-the-replacement-could-check),
a replacement recovered the destination and all 20,868 bytes
for question 38 in fifteen reads. Changing the signer or Start
height in the job alone stopped recovery. With the grant intact,
the same observations fit zero and one arrival at the in-memory
handler. A late answer stayed with the hold. Only an answer
that won first added A, C and D. These were offline tests.

After [Start 40 replaced the live reservation](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-route-after-replacement),
a runner still found the winning route for 38 beside Note 16.
Sixteen offline reads reconstructed the original request even
after another Note and tool rollback. Matching changes to a
stored reservation and its Note passed the local comparison.
MM2 withheld both altered cases against independent receipts.

With [both routes on one peek](../handoffs/claude_and_iterfly_mm2_spend_route.md#two-routes-from-one-archive-snapshot),
the link from Note 16 also recovered the route of the released
NoReply at 15. The runner rebuilt both requests in fifteen
offline reads after Note 17 and rollback. Zero and one arrival
for 37 still fit the same archive. Only 38 added a tool result
for that input. MM2 checked the two winning receipts and the
handler records separately, even when one client won twice.

In the [positional release check](../handoffs/claude_and_iterfly_mm2_spend_route.md#reading-a-release-by-position-alone),
one runner read per position matched all four archived NoReply
claims to their routes and owner decisions. Two of the reports
lacked the preceding pair required by the earlier reader. After
rollback, zero and four arrivals at the in-memory handler left
identical archives. MM2 distinguished them using independent
counts. A second NoReply kept the agent on hold even when the
first answer arrived late. These were offline comparisons.

Without a saved position, [a fresh runner followed the archive links](../handoffs/claude_and_iterfly_mm2_spend_route.md#from-the-head-to-the-first-release)
from the head to the first outcome. It found all four released
reports in 17 offline reads. When another Note arrived, the
worker kept its original range. A consistent change to the writer
of an intervening Note passed the worker’s checks. MM2 detected
it against the independent winning receipts.

In [four continuations after question 39](../handoffs/claude_and_iterfly_mm2_intake.md#what-survived-the-lost-receipts),
an Event or Resume moved one user input into Past and set the
turn to Think. The controller refused the second submission.
Inspect identified the Event or Buffer writer after both
receipts were lost. The next Ask contained the input once.
The [reference loop](../handoffs/claude_and_iterfly_singularity_intake_review_by_codex.md#what-the-acknowledgement-covers)
now preserves the input during an acknowledged pause. Abrupt
loss between its writes can still duplicate input or restore the
old task mode. Outside receipt remains open.

For [the first prompt after Hear](../handoffs/claude_and_iterfly_mm2_intake.md#the-assignment-and-the-repair-base),
MM2 compared the assignment in Inspect and QueryAttempt and
checked the tool’s repair base against Decision. A Start between
the first two reads prevented a match. A client could still win
after both reads and before Decision. An earlier match gives no
authority to send. These were offline checks.

For [input 40 with either model client absent](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-question-40-with-one-client),
the survivor checked both preceding pairs of grants against
their releases and Pause writes. Both fresh and buffered input
reached one in-memory handler and added A, C and D once. After
rollback the runner recovered the entire exchange. MM2 detected
two substituted decision writers that left the request unchanged.
The offline test assumes a working helper and scripted owner
confirmations. Independent host loss remains open.

When [the winner disappeared after Start 40](../handoffs/claude_and_iterfly_mm2_spend_route.md#what-the-runner-can-recover-before-note-17),
the runner recovered the route and exact request before any
outcome or helper grant for that input. The same evidence fit
zero arrivals and one logged arrival. In a separate offline
check the original POST arrived after the first recovery.
Neither client could spend again. The turn stayed unresolved.

[After the answer and before helper Start](../handoffs/claude_and_iterfly_mm2_spend_route.md#the-offer-at-the-first-observation)
a runner checked the live offer and adopted tool against the
route and Note at 17. In 68 offline races the helper won while
the runner recovered the exchange. The observation still named
the original height and gave no permission to send. When
NoReply won first, the same bytes stayed with the report.
Only the answer that won first put A, C and D in memory.

[While question 40 was held](../handoffs/claude_and_iterfly_mm2_spend_route.md#what-the-first-read-can-prove-during-a-release),
a single peek recovered the route, report and any late answer.
The runner reconstructed the request even when the owner
released the hold during the next sixteen reads. With no late
answer, zero and one arrival at the in-memory handler left the
same evidence. The first grant stayed spent.

[After the owner released question 40](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovery-after-the-release-at-17),
one runner read recovered the original route even after the
same client won 41 on that route. The writer and debit identified
each grant. When a second NoReply arrived during reconstruction,
all 64 offline walks retained the observation at 17. That reader
returns empty if the walk starts at 18.

[Starting at 18 after two missing replies](../handoffs/claude_and_iterfly_mm2_spend_route.md#both-reservations-after-the-second-report),
a runner on a separate copy checked both reservations in one
read. One walk recovered both requests without either client's
files. All 128 offline races preserved the first observation
when both late answers arrived during the walk. The decision
closed only 40. Question 41 stayed on hold with both grants
spent. With identical reservations and debits, a Note for 41
created an offer. A late answer after NoReply left 41 on hold.

[Starting at 18 with an answer](../handoffs/claude_and_iterfly_mm2_spend_route.md#both-reservations-with-an-offer-or-helper-claim),
the runner checked both private routes with the release for 40
and the Note for 41. In 128 offline races the helper won and
the first answer arrived late during reconstruction. All walks
kept the open offer they observed. A fresh read identified both
writes. Only 41 added the tool result to memory. Delivery to
the destination stayed unknown even after owner confirmation.

[After Pause 42 and tool rollback](../handoffs/claude_and_iterfly_mm2_spend_route.md#both-requests-and-the-sealed-turn-after-rollback),
the runner replayed the archived program on a private copy.
The original program returned A, C and D. The reader rejected
a substitution of A and D across the Note, sealed page and
confirmation. A fresh worker rebuilt both model requests in 17
reads. The sealed page named the Pause writer. Two different
local Step writers left identical archives. Only the destination
log distinguished zero deliveries from one in 48 offline pairs.

[After the next input](../handoffs/claude_and_iterfly_mm2_spend_route.md#both-requests-after-the-next-input),
a replacement with no saved cursor or position recovered both
requests and the source of input 43. A private Hear replay
checked the one new row against the sealed turn. In 128 offline
races the first observation survived a late answer, the next
Ask and a new Start. A fresh read after Ask returned empty.
No read authorized a resend.

[At the next Ask](../handoffs/claude_and_iterfly_mm2_spend_route.md#the-frozen-question-and-its-writers),
the runner checked the private Step against the live question
and recovered the 71-row prompt. A delayed answer for 40 could
erase the unfinished Buffer journal without changing that prompt.
Preserving the journal on LateAnswer kept the local Step and
Resume writers in all 112 offline schedules on the new copy.
An observation of the open question granted no model call.

In [Claude's first RouteAsked run on the test shard](../handoffs/claude_shard_runs_of_model_spend_route_asked.md)
all 25 batches finalized. The five journal writers survived
the late answer between Step and Pause. The [offline review](../handoffs/claude_shard_runs_of_model_spend_route_asked_review_by_codex.md)
matched the published schedule, corrected the replay command
for an open question and found a subtotal of 9,970,569 phlo
for the 17 reads. Only this order ran on the shard.

[After Start 43](../handoffs/claude_and_iterfly_mm2_spend_route.md#three-requests-after-start-43),
a replacement checked the new first debit and both previous
grants in one observation. In 64 offline histories it rebuilt
all three requests in 17 reads. Losing the saved Ask still
allowed a private replay from the winning assignment. A
delayed first arrival at the in-memory handler left the
evidence unchanged. Neither client could spend again.

[After the outcome for 43](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-offer-and-hold-at-19),
a replacement starting at 19 recovered all three requests in
17 reads. The private replay used the sealed helper claim at
18 and checked the archived tool against the new Note. A
late answer on a held report supplied no offer. In 512 offline
races a later helper claim or simulated release left the
first observation intact. No read authorized a retry.

[After helper Start or release for 43](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovery-after-helper-start-or-release-at-19),
a fresh worker recovered all three requests in 17 reads. A
helper claim alone left delivery unknown. The original POST
could reach the handler for the first time after release
without changing the observation. In 512 offline races,
later writes including a report for 44 left the first
observation intact. No read authorized a retry.

[After ResumeModel or a helper hold](../handoffs/claude_and_iterfly_mm2_spend_route.md#two-recoveries-after-question-43),
the existing readers distinguished an open question for 44
from a second grant in 19 reads. On the separate delivery
path, 21 reads recovered the three requests even when Pause
cleared the live confirmation during the walk. The owner's
statement and the outside delivery log remained independent.
The [Buffer journal comparison](../handoffs/buffer_journal_review_by_claude_response.md)
covers all 22 command results and identifies 29 earlier
copies where a delayed answer could erase the journal.

[Starting after Pause 44](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-confirmed-turn-after-pause-44),
the replacement checked the sealed confirmation against
the historical grant and replayed the adopted tool. It
recovered all three requests even when a new report displaced
the Note during recovery. In 304 offline races the first
observation stayed fixed. The same confirmation was compatible
with zero or one delivery in the independent destination log.

[At the first grant for 45](../handoffs/claude_and_iterfly_mm2_spend_route.md#the-first-grant-after-pause-44),
RouteNext checked the new input against the grant at 19
and the checkpoint from Pause 44. A replacement recovered
all four requests in 20 to 22 reads before or after NoReply.
The Python model now agrees with the existing Rholang count
of 71 rows for the Note inside Held. MM2 distinguished two
valid Pause writers that produced identical request bytes.
Arrival remained unknown to the worker.

[When the answer for 45 won first](../handoffs/claude_and_iterfly_mm2_spend_route.md#the-offer-and-exact-answer-for-question-45),
the runner checked the offer and privately replayed the tool.
Two HTTP responses with different spacing gave the same offer.
MM2 distinguished them using the handler log. In 608 offline
walks the worker kept the first observation through Pause 46,
Start 47, NoReply or [a second live offer](../handoffs/claude_and_iterfly_mm2_spend_route.md#when-another-answer-displaces-the-first).
Recovery took 20 to 23 reads and gave no authority to repeat
a call or send a reply.

[After helper Start for 45](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-observation-after-the-helper-wins-for-45),
RouteHelper checks the real delivery and privately replays
the offer. It preserves a queued input during confirmation.
The worker kept the first phase and exact answer even when
another helper won for 47. Recovery took 20 to 24 reads.
MM2 compared the handler and destination logs independently.
The worker still cannot establish arrival.

[At Step 46](../handoffs/claude_and_iterfly_mm2_spend_route.md#what-survives-pause-46),
the runner replayed the GSLT Step privately. One observation
bound the local writer and any queued input to the answer
for 45. After Pause, the sealed Note still distinguished two
responses that gave the same tool result. The seal alone
could not identify the Step writer. In offline races the
worker kept the original observation through a second local
Step in 20 to 25 reads. No read authorized a call or send.

[Starting after Pause 46](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-two-sealed-turns),
the replacement rebuilt four requests without a saved Step.
The ordinary seal left the local writer unknown. RouteRest
replayed Step and Pause privately and identified the writer
when a queued input retained its journal. If 47 had already
advanced the archive, RouteChange selected its outcome in
one snapshot. Even a second Pause left the original response
and input intact. The offline walks took 22 to 24 reads and
granted no further action.

[After Hear or the open Ask for 47](../handoffs/claude_and_iterfly_mm2_spend_route.md#which-command-brought-in-47),
one peek recovered the input together with the previous seal.
Two Resume writers produced the same prompt for the same
buffered input. The fifth journal row identified which Resume
won. The sixth identified the Step. In 504 offline races the
worker kept the original observation while recovering the
four earlier requests. An open question granted no call.
In [eight more histories](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-hear-under-the-restored-tool)
the owner had restored the earlier tool before Event. The
worker recovered the input under revision five and the
previous answer under revision four. The next Step opened
an ordinary Question with no model assignment.

[After Start 47](../handoffs/claude_and_iterfly_mm2_spend_route.md#the-winner-and-the-resume-writer-after-start-47),
the runner checked the live debit and the surviving journal
in one observation. A private replay recovered the Step after
Start cleared ModelAsk. A replacement rebuilt all five requests
in 22 to 24 reads. In 420 offline races it kept the original
grant through a report, an answer or a second Pause. The first
arrival at the in-memory handler left the observation unchanged.
The grant stayed spent.

[If the grant receipt was lost](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-journal-with-the-outcome-at-21),
one peek at the outcome recovered the surviving input journal
alongside the report, late answer, offer or helper claim. All
48 fresh workers rebuilt five requests in 22 reads. In 420
offline races a later change left the first observation intact.
Timing matters. Once Buffer 49 replaced the journal, two
histories with different Resume writers had identical states.

[During delivery of 47](../handoffs/claude_and_iterfly_mm2_spend_route.md#delivery-of-47-before-and-after-buffer-49),
one observation identified the hold and any owner confirmation.
All 48 fresh workers recovered five requests in 22 reads.
After Buffer 49 the hold writer survived, but the hold height
and earlier input history were unknown. All 504 offline races
preserved the first observation. A confirmation alone left
arrival at the destination unknown. Recovery granted no resend.

[At the local Ask for 48](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-both-writers-at-step-48),
the runner replayed Step and the Buffer tracker on one
snapshot. A replacement recovered the local writer and
any surviving Resume writer. All 1,008 offline walks kept
the first observation through Pause and up to one more
archived outcome. After Pause, without a new Buffer,
two owner confirmation heights left identical states.
No recovery granted another call or send.

[Starting after Pause 48](../handoffs/claude_and_iterfly_mm2_spend_route.md#what-a-replacement-can-recover-after-pause-48),
a replacement checked two seals against the surviving journal.
Resume preserved the local Step writer. Event alone left that
writer unknown. Only a new Buffer preserved the confirmation
height, at the cost of the earlier input history. In 1,008
offline races the first observation survived the next turn,
including a further Pause. Actual delivery remained unknown.

[At input 49](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-input-49-and-the-preceding-seals),
one peek recovered the current input and the evidence
remaining after Pause 48. In 1,512 offline races the worker
kept its first observation even through Pause 50. The open
prompt could be identical under two different Resume writers.
MM2 needed the original command to detect that substitution.
Recovery granted no call or delivery.

[After Start 49](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-winning-start-at-49),
one runner peek tied the winning route and debit to the
surviving input journals. All 48 fresh workers rebuilt the
six original requests in 22 reads. In 1,680 offline races
the first grant stayed fixed through a later outcome. The
first arrival at the in-memory handler left the grant
unchanged. Recovery gave neither client another Start.

[At outcome 22](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-first-outcome-at-22),
one peek checked the actual report or Note and both earlier
turns. In 1,512 offline races the worker kept its first outcome
through later writes. MM2 distinguished the first arrival after
NoReply using the handler log. After a new Buffer, identical
request bytes could hide a previous Resume at 47 or 49. A
replacement starting during delivery must leave the displaced
input histories unknown.

[During delivery of 49](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-delivery-49-and-both-earlier-seals),
a replacement retained the hold or confirmation and any new
Buffer. All 192 offline workers recovered six exact requests.
Only a surviving journal could identify a previous Resume.
The same owner statement fit both an empty destination log and
one matching acceptance. MM2 distinguished them independently.
No recovery authorized another call or delivery.

[At Step 50](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-local-ask-at-50),
one runner observation checked the local Ask, the owner's
confirmation and both earlier seals. In 2,016 offline races
the worker kept this observation through the next Pause,
input, grant or outcome. Different Step writers left identical
model requests. MM2 needed the original Step command to
distinguish them. The Ask spent nothing and granted no new
call or send.

[After Pause 50](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-three-seals-after-pause-50),
one runner peek recovered three sealed turns, including after
rollback. All 192 fresh workers rebuilt six exact requests.
Only a new Buffer preserved the confirmation height. Without
that Buffer, Event 49 could leave Pause 48 visible while
erasing the Step 50 writer. The worker kept the first observation
through 1,680 offline races. Recovery authorized no repeat.

[At input 51](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-input-and-open-question-at-51),
checking three seals caught all four substitutions of the
helper at 47 that a shorter replay missed. The first runner
observation survived 2,352 offline races. All 240 fresh
workers recovered six requests and each open Ask matched
the original prompt. Only an independent log established
delivery. Recovery granted no new call or send.

[After Start 51](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-winning-start-at-51),
192 fresh workers recovered seven exact requests in 22
offline reads. Checking three seals caught both changes of
the helper at 47. Removing the whole surviving journal could
still leave every request unchanged. The original commands
exposed the missing Resume. The worker kept the spent claim
through 1,344 races. Only a separate log established arrival.

[At outcome 23](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-actual-outcome-at-23),
one peek recovered the report or answer for 51 together with
three sealed turns. Across 3,024 offline races the worker kept
the first observation and seven exact requests. An arrival
after NoReply changed only the handler log. In 24 pairs of
histories, Buffer 53 erased the last distinction between two
Resume writers. A worker starting during delivery must leave
the displaced input histories unknown.

[During delivery of 51](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-delivery-at-51-and-three-preceding-seals),
one runner peek checked the hold or confirmation and three
sealed turns. It kept the surviving Resume writer even at 47.
After Buffer 53 it recovered the pending input and left the
older journals unknown. Across 4,032 offline races the first
observation survived through Pause 52. Only independent logs
established delivery at 49 and 51. Recovery granted no repeat.

[At Step 52](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-local-step-at-52),
a replacement checked the local Ask, confirmed delivery
and three sealed turns in one peek. In 4,032 offline races
it kept that first observation through Pause and the next
outcome. Without a Buffer at 51 or 53 two Step writers left
identical states after Pause. MM2 used the original Step to
detect a substituted writer. The Ask spent nothing and
authorized no call or delivery.

[After Pause 52](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-four-sealed-turns-after-pause-52),
one runner peek checked four sealed turns and caught the
wrong helper at 47 before and after rollback. All 768 fresh
workers rebuilt seven exact requests. Only Buffer 53 kept
the confirmation height. The worker left three displaced
input trails unknown and kept the first observation in
3,696 offline races. MM2 checked both destination logs.
Recovery authorized no repeat call or send.

[At input 53](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-input-53-and-four-sealed-turns),
the same peek bound the four seals to Hear or an open Ask.
Resume matched the buffered job and its first four rows.
Event retained any older Pause. After rollback the worker
kept the restored store even when the fallback Step ran
during recovery. Across 5,040 offline races the original
observation survived. A prompt alone granted no model call.

[After Start 53](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-first-debit-at-53),
the first read identified the winning client, its one spent
unit and four earlier sealed turns. Across 2,688 offline
races the original grant survived while the head advanced.
A replacement recovered all eight request bodies. Only the
outside logs distinguished zero arrivals from one at each
earlier destination and at the new handler. Recovery gave
no permission to repeat a call or send.

When [outcome 24 was the first observation](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-read-of-outcome-24-with-four-sealed-turns),
the runner recovered the report, late answer, Note or helper
claim and the four sealed turns. The same NoReply record
fit both an empty handler log and the later arrival of the
original request. Only the independent log distinguished
the two. A late answer left the report in place. Neither
outcome authorized a repeat.

[During delivery of 53](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-read-during-delivery-of-53),
the first peek kept the hold or confirmation and the four
earlier seals. In 8,064 offline races the observation survived
through a later Buffer, confirmation, Step or Pause. Buffer 55
kept the pending input but erased the evidence distinguishing
two Resume writers at 53. Only separate destination logs could
establish delivery at 49, 51 and 53. Recovery granted no repeat.

[At the local Ask for 54](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-read-at-the-local-ask-for-54),
one peek checked the Step writer, the owner’s confirmation
and four earlier seals. Across 8,064 offline races the worker
kept that first observation through Pause or a later outcome.
After Buffer 55 the same eight requests could hide a reused
writer. MM2 caught the substitution against the original
Step. The Ask used no model allowance. Recovery authorized
no call or delivery.

[After Pause 54](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-five-sealed-turns-after-pause-54),
the first peek checked five sealed turns even after rollback.
Buffer 55 retained the pending input and the confirmation
height. It displaced the journals for all four previous inputs.
Each of 3,072 fresh workers recovered eight original requests
in 22 offline reads. Only the independent destination logs
established arrivals at 49, 51 and 53. Recovery authorized no
call or delivery.

[At input 55](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-read-at-input-55),
a single runner peek checked five seals against Hear or the
open Ask. The worker recovered eight requests and kept the
first observation in 10,080 offline races. After rollback
it retained the restored store at Hear and excluded the
fallback Question. After Buffer 55 even an unchanged prompt
could hide a substituted Resume writer. MM2 detected the
change against the original command. Recovery authorized
no call or delivery.

[After Start 55](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-read-after-start-55),
one runner peek checked the winning client, the spent unit
and the five seals. In 5,376 offline races the first grant
survived as the head advanced to 25. Changing the Resume
writer could leave all nine requests unchanged. MM2 compared
the original commands, both model handlers and the three
earlier destination logs. Recovery authorized no repeat.

[At outcome 25](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-read-at-outcome-25),
a replacement recovered the report, late answer, Note or
helper claim together with five earlier seals. The first
observation survived all 9,408 offline races. Before and
after the original request reached the handler, the same
NoReply gave the same recovery. Only the independent log
distinguished those cases. No repeat was authorized.

[During delivery at 55](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-joint-delivery-read-at-55),
the same owner confirmation fit an empty destination log or
one arrival. A replacement recovered nine exact requests and
the pending input at 57. Buffer had erased five input trails,
including the writer that resumed 55. The worker marked those
trails unknown. In 16,128 offline races the first observation
survived a later write. Recovery issued no command.

[After the local Step at 56](../handoffs/claude_and_iterfly_mm2_spend_route.md#which-step-survives-at-56),
a runner could still read the Step writer, confirmation
height and five earlier seals together. Waiting until Pause
lost the writer in 32 of 128 paired histories. In a separate
test without Buffer 57, Pause erased the confirmation height
even when the Step writer survived. Rebuilding all nine
requests could not detect a consistent change to the local
Step. MM2 checked it against the submitted command.

[After Pause 56](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-six-sealed-turns-after-pause-56),
the worker recovered the same nine requests even after the
live tool rolled back. Buffer 57 kept all four events and
displaced five earlier input trails. Without Buffer the worker
left the confirmation height unknown. Resume at 55 still
identified the local Step. With Event, an older Pause could
survive in its place. The first observation held through
14,784 offline races. Recovery authorized no new effect.

[At input 57](../handoffs/claude_and_iterfly_mm2_spend_route.md#checking-the-first-input-at-57),
the same runner peek checked Hear or the open routed Ask
against six sealed turns. Event preserved the older journal.
After rollback, Hear retained the restored tool and the
fallback Question stayed outside this reader. On Resume the
worker recovered the consumed Buffer and the surviving
writers. It could reconstruct a prompt without a grant.

[After Start 57](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-read-after-start-57),
one runner peek checked the winning client, one spent unit
and six earlier sealed turns. A replacement recovered ten
requests and retained the first grant in 10,752 offline
races. The same evidence fit zero or one handler arrival.
Only the independent handler logs distinguished the two.
Recovery authorized no repeat.

[At outcome 26](../handoffs/claude_and_iterfly_mm2_spend_route.md#first-read-at-outcome-26),
one runner peek recovered a report with any late answer,
a Note or a helper claim together with six earlier seals.
Across 18,816 offline races the worker kept that first
observation and all ten requests. Only the independent
handler log distinguished the same report before and after
the original POST arrived. Recovery granted no repeat.
A later Buffer erased the Resume writer even when the
worker could still reconstruct all ten requests.

[During delivery of 57](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-delivery-at-57),
one runner peek retained the hold or confirmation and six
earlier seals. After Buffer 59 the worker recovered the new
pending input and all ten requests. It left six displaced
input trails unknown. Only the independent destination log
showed whether the send arrived. A later Pause could erase
the writer of Step 58. Recovery authorized no call or send.

[At Step 58](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-writer-of-step-58),
one runner peek checked the local Ask against the confirmed
delivery and six seals. The worker kept the original Step
through 32,256 offline schedules, including a later model
outcome at head 27. The submitted Step distinguished writers
that left all ten requests identical. Recovery spent no model
allowance and authorized no repeat. After Pause the writer or
confirmation height could already be missing.

[After Pause 58](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-seven-seals-after-pause-58),
the runner checked seven sealed turns in one peek. Even
after rollback the worker could rebuild ten requests using
the tool recorded in the sealed Note. Buffer 59 preserved
the confirmation height and four events but displaced six
input trails. Without Buffer the confirmation height was
gone. The first observation survived 29,568 offline schedules.
Recovery granted no repeat.

[At input 59](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-input-after-seven-seals),
one runner peek joined Hear or an open routed Ask to all
seven seals. Resume preserved the four events preceding Hear.
A direct Event after rollback preserved the restored tool.
A replacement recovered ten requests through 40,320 offline
schedules. The requests and prompt alone could hide a change
of Resume writer. MM2 checked the submitted input separately.
Recovery authorized no call or send.

[After Start 59](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-grant-after-seven-seals),
one runner peek checked the grant against seven sealed turns.
The worker reconstructed eleven requests and retained the
first grant through 21,504 offline schedules. Both before and
after the original POST arrived, it recovered the same spent
unit. Only the independent handler log showed the difference.
Recovery granted no repeat.

[At outcome 27](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-outcome-27-after-seven-seals),
one runner peek recovered a report, late answer, Note or
helper claim together with seven sealed turns. The first
grant stayed spent. The same NoReply could precede or
follow arrival of the original request. The MM2 comparison
checked the independent handler logs and submitted writers
even when all eleven request bodies matched. A later Buffer
could erase the writer of Resume 59. No repeat was authorized.

[During delivery of 59](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-delivery-at-59),
one runner peek recovered the hold or confirmation and seven
seals. Buffer 61 preserved the new input and displaced all
seven earlier input trails. The replacement retained the
first observation and eleven requests across 64,512 offline
schedules. Only the sixth destination log distinguished
arrival at 59. Recovery authorized no call or send. A later
Pause could erase the writer of Step 60.

[At Step 60](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-writer-of-step-60),
one runner peek joined the local Ask to the confirmed delivery
at 59 and seven earlier seals. The worker kept the Step writer,
any pending input and all eleven requests across 64,512 offline
schedules. The submitted Step distinguished writers that left
the requests identical. Recovery spent no allowance and granted
no repeat. A first read after Pause could already have lost
the Step writer or the confirmation height.

[After Pause 60](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-eight-seals-after-pause-60),
one runner peek checked eight seals. The worker rebuilt eleven
requests using the tool recorded in the Note, even after
rollback. Buffer 61 retained the pending input and confirmation
height but erased seven earlier input trails. Across 59,136
offline schedules the worker kept the first observation.
Recovery authorized no call or send.

[At input 61](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-input-after-eight-seals),
one runner peek joined Hear or an open routed Ask to eight
seals. Resume identified the consumed job and the four events
before Hear. Event after rollback retained the restored tool.
The first observation survived 80,640 offline schedules.
Even all eleven requests and the open prompt could agree
after a change of Resume writer. MM2 used the original
submission to detect that change and the sixth destination
log to establish arrival at 59. Recovery granted no repeat.

[After Start 61](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-grant-after-eight-seals),
a replacement checked the spent grant and eight sealed turns
in one runner peek. It reconstructed twelve requests and
retained the first grant through 43,008 offline schedules.
The same grant appeared before and after the original POST
arrived. MM2 checked the submitted Start, the two handlers
and six destination logs separately. No read granted a repeat.

[At outcome 28](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-outcome-28-after-eight-seals),
one runner peek recovered a report, late answer, Note or helper
claim together with eight sealed turns. Across 75,264 offline
schedules the first observation survived every gap in paging.
All twelve request bodies could agree after changing an outcome
writer. MM2 checked the submitted writers separately. Buffer 63
could erase the Resume 61 writer before a first delivery read.
The grant stayed spent.

[During delivery of 61](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-delivery-at-61),
one runner peek recovered the hold or confirmation with eight
seals. Buffer 63 preserved the pending input and displaced all
eight earlier input trails. A replacement kept the first read
and twelve requests across 129,024 offline schedules. Only the
seventh destination log distinguished arrival at 61. The grant
stayed spent. Pause 62 could erase the local Step writer.

[At Step 62](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-writer-of-step-62)
the replacement kept the confirmed delivery, local Ask and any
pending input 63 from one Rholang peek. It recovered all twelve
requests even when a later outcome advanced the archive during
recovery. The submitted Step distinguished writers with identical
request bytes. After Pause the confirmation height could disappear.
The local Ask spent no model allowance.

[After Pause 62](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-nine-seals-after-pause-62)
the runner recovered nine seals through rollback. The checkpoint
identified the Pause writer. Only a pending input 63 preserved
the confirmation height. MM2 checked the submitted Pause and
the seventh destination independently. All twelve requests
survived an interruption through outcome 29.

[At input 63](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-input-63-after-nine-seals)
the runner checked Hear or an open routed Ask with nine seals.
Resume explained a consumed job without making it pending again.
The submitted Resume distinguished writers even when all twelve
requests and the prompt agreed. After rollback Hear showed
the restored tool. Its plain question fell outside the routed
reader.

[After Start 63](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-start-63-after-nine-seals)
one runner peek joined the spent grant to nine seals. Input
and grant replies could share all 29 earlier fields. The worker
rejected all 32 exchanges of these replies before paging. It
retained the first observation and thirteen requests through
86,016 offline interruption schedules. Only the independent
handler logs distinguished arrival of the original POST. The
grant stayed spent in both cases.

[At outcome 29](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-outcome-29-after-nine-seals)
a replacement recovered the report, late answer, Note or
helper claim with nine seals in one runner peek. Two other
head and checkpoint pairs satisfied the report equation.
The worker rejected both before paging. MM2 checked the
submitted writers even when all thirteen requests matched.
Buffer 65 could erase the Resume writer before the first
delivery read. Recovery authorized no repeat.

[During delivery of 63](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-delivery-at-63),
a replacement recovered the hold or confirmation and nine
seals together. Buffer 65 left the pending input intact and
all nine earlier input trails Unknown. MM2 checked the live
job separately from the receipt and the submitted decision.
Only the eighth destination log established arrival at 63.
The first read after Step 64 could miss an older helper change.

[At Step 64](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-writer-of-step-64)
one runner peek joined the local Ask, confirmation of 63 and
nine seals. It caught all four changes to the helper at 47
that RouteLocal missed offline. The submitted Step identified
the writer even when all thirteen requests agreed. Input 65
survived if pending. Pause could erase the writer and the
confirmation height. No new model allowance was spent.

[After Pause 64](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-ten-seals-after-pause-64)
one runner peek recovered ten seals through rollback. The worker
checked eight overlapping records and refused missing or repeated
journal writers before paging. The checkpoint kept the Pause
writer. Only a pending input 65 kept the confirmation height.
All thirteen requests survived. Each destination still needed
its own evidence of arrival.

[At input 65](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-input-65-after-ten-seals)
the runner recovered Hear or an open routed Ask and ten seals
together. A Resume journal showed which job the input had
consumed. Recovery exposed no pending job and issued no grant.
After rollback, Hear showed the restored store. Step on that
store opened a plain question outside this reader. MM2 checked
the original input and any routed Step against the first peek.

[After Start 65](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-start-65-after-ten-seals)
the runner recovered ten seals and the spent grant at head
29 together. A replacement reconstructed fourteen requests.
Only the handler logs distinguished arrival of the last POST.
The original grant stayed spent in both cases. The private
replay alone cannot establish the live phase after outcome 30.

[At outcome 30](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-outcome-30-after-ten-seals)
one runner peek joined the live report, late answer, Note or
helper claim to the ten seals. The worker checked checkpoint
26 and the previous Step and Start before paging. All fourteen
request bodies could agree across different outcome writers.
MM2 checked the submissions and logs separately.

[During delivery of 65](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-delivery-at-65)
one runner peek recovered the hold or confirmation with all ten
seals. Buffer 67 kept the pending input but erased the writer of
Resume 65. The same input could accompany a nested Held job or
a confirmation with the job cleared. Only the ninth destination
log established arrival at 65. The worker kept its first read
through Step 66 and Pause 66 without authorizing a repeat.

[At Step 66](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-writer-of-step-66)
a replacement read the local Ask and ten seals together. The
runner replayed the confirmed delivery of 65 privately. MM2
checked the Step writer and height against the submission even
when all fourteen request bodies agreed. A pending input 67
survived. Pause can erase the Step writer on the direct path.

[After Pause 66](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-eleven-seals-after-pause-66)
one runner peek recovered eleven seals at head 30 through
rollback. Only a pending input 67 kept the confirmation height.
Without it, Resume 65 kept Step and Event lost it. MM2 had to
check the journal as well as the input writer to distinguish
the two paths. Recovery preserved fourteen requests and issued
no new grant.

[At input 67](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-input-67-after-eleven-seals)
the runner recovered Hear or an open routed Ask together with
eleven seals. The first input and fourteen requests survived
even when Buffer 69 displaced the journal during paging. Resume
left evidence of a consumed job. A restored tool appeared at
Hear and led to a plain Ask outside this reader. MM2 checked
the nine destinations and the history without issuing a grant.

[At Start 67](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-first-debit-at-start-67)
one runner peek joined the spent grant at head 30 to the
eleven seals. The worker rebuilt fifteen requests even when
Buffer 69 replaced the journal during paging. MM2 distinguished
the grant from an earlier Hear with the same history. Either
zero or one provider arrival fit the grant. Neither observation
authorized a repeat.

[At outcome 31](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-outcome-31-after-eleven-seals)
one runner peek joined the report, late answer, Note or
helper claim to eleven sealed turns. The worker checked
checkpoint 27 and the preceding key before paging. It kept
the first outcome and fifteen requests through delivery.
MM2 used the worker's status and late record together to
distinguish observations of the same request.

[During delivery of 67](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-delivery-at-67)
the runner recovered the hold or confirmation with eleven
seals. The worker retained its first observation through Step
and Pause 68. Buffer 69 displaced eleven trails. MM2 checked
that the worker had observed that Buffer before declaring
the trails Unknown. The tenth destination log established
arrival independently of confirmation. Neither Start repeated.

[At Step 68](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-writer-of-step-68)
one runner peek joined the local Ask to eleven seals and
the confirmed delivery of 67. The worker kept the Step
writer and execution height through Pause and rollback.
MM2 carried the observation height from the history to the
Step. Looking up the head again accepted 64 mixtures of
two reads. Buffer 69 left the input pending and all eleven
displaced trails Unknown. Recovery issued no new grant.

[After Pause 68](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-pause-68)
one runner peek recovered twelve seals. It identified the
Pause writer through rollback. Two Step writers left the same
state after a direct Event without a new Buffer. MM2 used
the journal checked with the grant to distinguish that case
from Resume. Only pending input 69 retained the confirmation
height. All fifteen requests survived without another Start.

[When input 69 arrived](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-input-69-after-twelve-seals),
one runner read joined Hear or the open routed question to
all twelve seals. Resume restored the consumed job only for
private replay. MM2 compared the four earlier events to the
start of that Resume journal. The job alone admitted two
Step writers. The first input survived paging through head
32 without a repeat. These checks ran offline.

[At Start 69](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-first-debit-at-start-69)
the runner recovered the spent question and twelve seals.
A later read could show the same request and Start writer.
The MM2 comparison still needed one observation height for
the grant and the history. Relaxing that check admitted 16
mixed readings. Only the separate model logs distinguished
zero arrivals from one. Recovery gave no permission to repeat.

[At outcome 32](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-outcome-32-after-twelve-seals)
the runner read the live report, late answer, Note or
helper claim with twelve seals. All sixteen requests could
stay identical when the outcome writer changed. MM2 checked
the writer and observation height against the worker's first
read. The worker retained that outcome through delivery,
even when Buffer 71 displaced the input journal. These
checks ran offline without another Start.

[During delivery of 69](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-delivery-at-69)
one runner peek joined the hold or confirmation to twelve
seals. A new Buffer preserved input 71 but displaced the
earlier journals. Even the same job and writers could
accompany two confirmation heights. MM2 checked the worker's
events and used the eleventh destination log to establish
arrival. The first observation survived Step and Pause 70
without another model or helper Start.

[At Step 70](../handoffs/claude_and_iterfly_mm2_spend_route.md#recovering-the-writer-of-step-70)
the runner privately replayed the confirmed delivery of 69.
One read tied the Step writer and execution height to twelve
seals. The worker kept that evidence through Pause and
rollback. A first read after Pause could no longer recover
the writer after a direct Event without Buffer 71. The
worker stopped. Neither path issued a new Start.

**Current priority, 2026-12-27 UTC.** [Design the port in Rholang](#design-the-port-in-rholang).
Start with the [GSLT rules and comparison of test copies](../../rholang/GSLT.md).
The owner redirected development toward the symbolic core of the
Rholang port. When a proposed rule overlaps an existing one, examine
whether to keep, augment or replace it. Test each alternative on
isolated copies before changing the original. Review the differences
in memory, proposed effects and ability to continue.

**Parallel learning, 2026-12-28 UTC.** The [consensus logic study](consensus_logic_for_iter.md)
found two examples that disprove the same draft and lead to different
next proposals. Preserve the installed teaching order in the
[next Rholang experiment](consensus_logic_for_iter.md#next-rholang-experiment).
Let checks finish independently, retain verified discrepancies and
resume only the earlier rows still needed to choose the lesson.
Compare alternate teaching policies on copies as deliberate rule
changes. A stopped check supplies no counterexample.

In the [first isolated Open checker](../handoffs/claude_and_iterfly_mm2_ordered_rows.md)
the runner can request two private tests in one deploy. Offline,
after a and b passed and d failed, a replacement checked only c.
When c failed, the learner received c. When c agreed, the
learner received d with its original writer. On 36 independent drafts
adjacent pairs took 46 check commands and 92 row evaluations, against
63 of each with single rows. Both selected the serial lesson or
covered the table. A pair still commits together.

In a [separate admission experiment](../handoffs/claude_and_iterfly_mm2_admitted_rows.md)
the runner records a group before checking it. With c admitted and
no result, a replacement identified its admission and waited. Losing
c's private reply left the shared record readable in simulation.
An independent completion of d survived. When d and c shared one
completion, neither result was available. The checker rechecks each
claim against the current book before merging results. A read cannot
count how many evaluations ran or settle an unobserved submission.
In the [MM2 comparison](../handoffs/claude_and_iterfly_mm2_admitted_rows.md#independent-mm2-comparison)
MORK agreed with the worker on all 19,926 views. Withholding a
required fact blocked the corresponding action in 20,268 controls.
Native Rholang costs and contention remain open.

In the separate [row storage comparison](consensus_logic_for_iter_review_by_claude_response.md#two-scenarios-ready-for-independent-review),
the same checks use one shared book or eight private cells. A
separate command seals the first discrepancy or complete coverage.
Offline, the two layouts returned the same lesson and next draft
in either queue order. The separate cells copy the draft while
open. In [one shard run of each layout](../handoffs/claude_shard_runs_of_row_cells_review_by_codex.md),
the shared book required one retry in each of seven pairs.
All seven pairs settled without a retry with separate cells.
Both runs preserved the same lessons. The 37 settled entries
totaled 3,101,328 phlo with the book and 3,779,600 with cells.
These results give no general latency advantage. In the
[admission audit](../handoffs/claude_and_iterfly_mm2_admitted_rows.md#the-earlier-read-arrives-last),
a delayed old read could not undo a fresh lesson. Both private
copies could run while only one wrote c. The fresh read could
identify the writer while the missing verdicts stayed unresolved.

When the [seal verdict was withheld](../handoffs/claude_and_iterfly_mm2_seal_recovery.md),
a second read could identify the committed lesson. A still unsealed
book gave no permission to repeat the submission. In both layouts
retirement cleared the evidence. A separate Rholang variant saves
the last retired book. Offline a worker recovered d's earlier writer
and the seal decision independently of the live ticket. MORK returned
no live action for any of the 12,761 historical copies. The next
retirement displaces that record.

In the [strategy comparison](../handoffs/claude_and_iterfly_mm2_row_strategy.md),
seven Open drafts passed the first two rows. Starting both Waiting
checks together saved one submission group on three drafts and
spent one extra check on the other four. Both orders preserved the
serial lessons. A replacement needed the submission journal to tell
whether the missing c was already in flight. These are offline counts.
The Forecast runs below give costs for three of those drafts.

The [SlotAdmission experiment](../handoffs/claude_and_iterfly_mm2_slot_admission.md)
keeps c's admission in its own cell. In the offline comparison
the same abd book showed a free c, then an admitted c. After
completion the reader could name both c writers. It still could
not rule out a pending submission or grant a retry. MORK matched
19,065 observations. In [one shard run](../handoffs/claude_shard_runs_of_slot_admission_review_by_codex.md)
d settled alongside c's admission and later alongside c's completion
on another ticket. All seven pairs settled without a reported retry.
The two commands for c cost 67,081 and 67,419 phlo more than direct
c on the two comparable RowCells drafts. Two competing admissions
for c have only been compared offline.

The [forecast comparison](../handoffs/claude_and_iterfly_mm2_row_forecast.md)
uses the two most recent retired selections that prove a and b
passed. A stop after d without a seal changed neither sample. With
two places and all verdicts available, pairing c and d put five
of seven lessons within one check group of a seal, against four
for c alone. In 40 of the 100 orders where both earlier drafts
finished in one paired group, the third needed more. These are
offline counts on copies. The forecast grants no authority to
start checks, repeat a submission or change the teaching rule.

In [one Forecast run per strategy](../handoffs/claude_shard_runs_of_forecast_review_by_codex.md),
BothWaiting saved 100,972 phlo overall. From the first plan after ab
through the read recovering each lesson, pairing cost 114,492 more
on c, saved 112,143 on d and saved 113,309 on full coverage.
Neither run reported a retry. The separate [offline cost estimate](../../rholang/MM2.md#estimating-the-cost-through-recovery)
based on c and d predicted the wrong price order for coverage.
Both strategies needed more checks and dearer reads than their
earlier examples suggested. Elapsed time remains open.

The [interruption comparison](../handoffs/claude_and_iterfly_mm2_row_forecast.md#the-two-windows-disagree-about-what-survived)
also counts unsealed retirements after ab. With d already disproving
the draft and c missing, one complete cd group would suffice to
reach a decisive prefix. Either c or d could still be the lesson.
In the offline schedules a new worker recovered two attempts with
one seal. Only the sealed example could teach the learner. The
reason for an interruption and the cost of obtaining all verdicts
remain open.

In [one Bounds run per strategy](../handoffs/claude_shard_runs_of_bounds_review_by_codex.md),
the five retirements cost 138,158 phlo more than Forecast on
FirstGap and 142,255 more on BothWaiting. The three sealed lessons
accounted for most of that increase. The two unsealed retirements
added 52,964 and 52,989 respectively.
Read 19 recovered the interrupted attempt alongside the earlier
c lesson. The fixture owner retired the ticket deliberately.
Neither run lost a worker or priced the revised retirement guard.

On a [live copy after interruption](../handoffs/claude_and_iterfly_mm2_row_forecast.md#work-left-on-the-live-ticket),
a retained failure at d with c missing left one check and five
submission batches through recovery, assuming complete replies.
Retiring the ticket lost that saving. Across 448 offline resumptions,
pairing finished 368 within five batches against 343 for FirstGap
and spent 64 extra checks. If every pair took two settlement waits,
only 279 paired runs finished within five waits. The estimate itself
is a separate read. It grants no authority to repeat missing work.

In the [offline price comparison](../../rholang/MM2.md#pricing-a-live-recovery),
using the number of occupied rows reduced the error at 21 of
22 Bounds starts given the actual command counts. A worker with
only the live book still lacks those counts. Actual charges
exceeded the estimate for the longest path at 15 starts. A
budget or a retry cannot be inferred from these prices.

At the last gap the [three plan reads](../handoffs/claude_review_of_mm2_row_checks_response.md#price-of-the-last-check-on-a-full-open-pass)
accounted for over 93% of the shortfall on each Bounds copy.
In the [one-pass experiment](../../rholang/MM2.md#reading-the-whole-book-in-one-pass)
the reader finds the first gap or failure while collecting every
result. Offline, the three reads required 30 private contract
calls instead of 59. The book, advice and separate seal stayed
the same. In [one shard run per strategy](../handoffs/claude_shard_runs_of_one_pass_review_by_codex.md),
all 30 plans cost less than their earlier Bounds counterparts.
The totals for plan reads fell 16.0% and 16.5%. Installation
became the peak. Whole runs cost 4.4% and 4.1% less, including
a separate change to retirement checks. With [the same retirement
code on both readers](../handoffs/claude_shard_runs_of_one_pass_review_by_codex.md#bothwaiting-and-the-complete-repaired-bounds-tables),
OnePass saved 315,298 phlo overall on FirstGap (5.1%) and 291,048
on BothWaiting (4.8%). The five retirements then differed by 92
and 626 phlo in total. All 30 plans still cost less. Reads on the
complete Open pass accounted for about 70% of the plan savings.

In the [OnePass journal audit](../handoffs/claude_review_of_mm2_row_checks_response.md#accounting-for-the-rows-in-each-plan),
MM2 matched all 30 simulated plans to the checks on their own
tickets. Exchanging two writers broke the match even when both
rows agreed. A match at the interruption still left c unresolved.
Recovery of a lesson requires separate evidence of the seal.

In the [complete ticket check](../../rholang/MM2.md#from-begin-through-the-read-of-a-seal)
MM2 recovered all six simulated lessons from Begin. When c and d
both failed, changing the seal and its recovery read to choose d
still failed the ordered check. In the earlier Bounds runs, the
interrupted ticket had already cost 472,319 or 472,313 phlo by
plan 15. The later ticket gives no price for finishing that attempt.

In the [Resume comparison](../../rholang/MM2.md#continuing-after-plan-15)
a replacement read the same ticket again. Offline it checked only
c and recovered d with its original writer. The five submissions
after the stop included the new read. Retiring and starting over
took 12 or 11 submissions and repeated a, b and d. Both paths
proposed the same next draft. The coordinator retained its journal.

Using only the completed c and d lessons from OnePass, a
[separate reader](../handoffs/claude_and_iterfly_mm2_resume.md#what-the-fresh-read-costs-in-the-model)
predicted 575,442 phlo for the five submissions. MM2 checked
that the price started at the replacement's fresh read. The
same rates overestimated the remaining cost at all 13 starts
on the two earlier coverage tickets. In [one Resume run per strategy](../handoffs/claude_shard_runs_of_resume_review_by_codex.md)
the five submissions cost 578,150 phlo for FirstGap and 577,681
for BothWaiting. Finishing saved 667,494 and 568,793 respectively
against restarting. Both already had d, so pairing saved no plan
there. Over the whole Resume run BothWaiting cost 19,039 more.
In the [offline history check](../handoffs/claude_and_iterfly_mm2_resume.md#which-d-survived-retirement)
the journal identified a substitution of the abandoned ticket's
d writer even when both later reads agreed. The separate
[Quote copies](../../rholang/MM2.md#counting-the-cost-of-asking-for-a-quote)
include the price request before the five submissions. Offline,
both retained the original d and waited for a new plan before
checking c. In [one Quote run per strategy](../handoffs/claude_shard_runs_of_quote_review_by_codex.md)
the node returned 575,442 for both. Asking cost 219,022 phlo on
FirstGap and 218,998 on BothWaiting. Including that charge,
finishing saved 446,003 and 346,398 against restarting and cost
221,491 and 222,395 more than resuming directly. On the later
coverage ticket one BothWaiting pair needed a second settlement
wait after a late rejection. The node carried the same d again.
With the journal and replies through the quote alone,
[MM2 can check the writers and work estimate](../handoffs/claude_and_iterfly_mm2_resume.md#stopping-again-at-the-quote).
The lesson still depends on c and a separate seal.

In the [second interruption](../handoffs/claude_and_iterfly_mm2_coverage.md)
only a and b had passed. Across the seven eligible Open drafts,
each strategy gave the same estimates for all seven. In the model,
pairing c and d cost more on the four drafts that taught c and
saved a plan on the other three. On the passing draft a fresh
worker confirmed coverage in 15 or 13 batches offline. In [one
Coverage run per strategy](../handoffs/claude_shard_runs_of_coverage_review_by_codex.md),
the fresh plan through recovery took 15 or 13 settlement waits
and cost 1,663,149 or 1,564,204 phlo. Asking first added 189,686
or 188,657. Both long estimates exceeded the work they priced and
fell short of the cost including the fee. Both stops were scripted.

On [a separate copy with a different teaching rule](../handoffs/claude_and_iterfly_mm2_row_teaching.md),
the same two failures on Active led to d and then Active or
Waiting. The original order taught c and led to Due Now. With
a fixed priority for each row, a replacement needed agreement
on just the higher priorities before sealing a failure. Across
128 starting sets the copy saved 76 checks of proposed drafts.
Scoring the bounded programs first required 288 offline row
evaluations. The installed rule stays unchanged.

**Continuing under a bound, 2026-12-28 UTC.** The
[owner's correction](controller_variants_against_f1r3fly_direction.md#revised-on-the-owners-correction-2026-12-28-0129-utc)
asks how much complex work survives an interruption when more
resources become available. The [Refill experiment](../../rholang/TRIALS.md#resuming-after-two-funded-trials)
stops each MM2 comparison after two trial admissions. Offline, a new
worker recovered Keep and Augment from the same review and requested
only Replace after a refill. This bounds trial admissions alone. A
new input still invalidates the review. The [design review](controller_variants_against_f1r3fly_direction_review_by_codex.md)
separates the fixed scripts from the live evidence that needs rechecking.

In the [92-deploy Refill run](../handoffs/claude_shard_runs_of_refill_review_by_codex.md)
on one test installation, both lessons retained their first two
writers and results through the grant. Each needed only Replace
to complete the book. One Attention trial settled on retry. The
host kept its files throughout.

In the separate [Carry experiment](../../rholang/TRIALS.md#keeping-fixed-histories-across-a-live-turn),
a count turn interrupted Attention with two completed trials. In
the [112-deploy shard run](../handoffs/claude_shard_runs_of_carry_review_by_codex.md)
a new worker recovered the candidate from one read. The new review
reused four fixed histories, recomputed every live sample and led
to a local answer of A. In an offline test, delivery of A before
the first reuse canceled two unspent units. The four histories
survived and the answer became empty. Re-adoption of the same parent
clauses under a new ID forced all six histories to run again. Each trial
still needs a unit. A [failed deploy](../handoffs/claude_review_of_mm2_refill_response.md)
can roll its debit back. Repeated interruptions can still prevent a
decision.

With [one trial between turns](../../rholang/TRIALS.md#one-trial-between-turns),
the original worker picked Keep 25 times. In a separate offline
experiment the Rholang controller suggested missing fixed histories
first. All six survived by the third turn. Neither schedule adopted
Attention during the 25 interruptions. Once input paused, three
new live samples reused those histories and the usual checks led to
adoption and local use.

In the [138-deploy NextTrial run](../handoffs/claude_shard_runs_of_next_trial_review_by_codex.md)
on one installation, three count turns interrupted three reviews.
The fourth review reused the six fixed histories from three different
writers. All three new samples finished after input paused. One
comparison and owner decision led to local use of Attention. Offline
the same report body fit all four reviews. Only the fourth snapshot
with its own epoch passed both checks.

Once all six histories exist, the separate [Samples experiment](../../rholang/TRIALS.md#three-live-samples-in-one-deploy)
lets the fixture owner reserve three units for one runner deploy.
In an offline comparison the next input came after ten commands.
With one read per trial submission, grouped samples reached adoption
and answered A locally. Individual trials had all three results,
but the input cancelled the review before Report and the tool
answered A. Grouping puts more work at risk in one deploy. The
[comparison](../handoffs/claude_and_iterfly_mm2_samples.md) gives
no timing guarantee. An earlier input can still cancel the review.

In the [132-deploy Samples run](../handoffs/claude_shard_runs_of_samples_review_by_codex.md)
one writer completed all three live samples. Each retained its own
pair of fixed histories. After comparison and approval the agent
adopted Attention and answered A locally. Funding through the first
read of all three slots cost 3,405,957 phlo against 6,283,756 in
NextTrial. The scripts, reads and refusal controls also differed.
The shard run was serial.

In the separate [Adoptions experiment](../../rholang/RECOVERY.md#which-activation-installed-each-rule),
one read recovered the trial, report, approval and activation IDs
for both active rules after their books had cleared. Offline two
competing activations gave identical Inspect results whichever
won. The new read identified the winner. Retiring Attention kept
Open's record. Earlier grants still need separate evidence.
In the [140-deploy serial run](../handoffs/claude_shard_runs_of_adoptions_review_by_codex.md)
both adoption receipts identified the writers. Two later reads
matched both records. An attempt to retire Open failed while
Attention depended on it. After retiring Attention a third read
still matched Open's original receipt.

During review, the same complete trial book can mean that the runner
still owes a report, the owner has a decision to make or a decision
already awaits a fresh ledger check. In the separate [Review experiment](../../rholang/RECOVERY.md#losing-the-worker-after-report-or-decide),
one Rholang read pairs the book and epoch with the comparison and
any approval. Offline, new workers continued both lessons without
repeating completed comparisons or choosing a mode. A stale activation
still required new funding, live samples, a report and a decision.
The coordinator retained its installation details and journal.
After [Claude's contention probe](../handoffs/claude_review_of_mm2_review_recovery.md),
the [revised read](../handoffs/claude_review_of_mm2_review_recovery_response.md)
peeks at both channels in one receive. Two independent peeks could
pair an old approval with a new book. In the [146-deploy serial
Review run](../handoffs/claude_shard_runs_of_review_review_by_codex.md)
both lessons kept the same book through Report and Decide. Each
adoption named the recovered report and owner decision. A subsequent
Review returned an empty book and proof. Native contention remains open.

The [Debits experiment](../../rholang/TRIALS.md#attributing-a-debit-without-a-slot)
keeps the latest admission ID for each of the three modes beside
the allowance. Offline a replacement could identify a missing
Keep result after both a grant and an Augment spend. A later
Keep admission can displace the earlier ID. The surviving evidence
cannot establish how many attempts ran or authorize a retry.
In the [138-deploy Debits run](../handoffs/claude_shard_runs_of_debits_review_by_codex.md),
the final grant preserved the Keep and Augment debits. Every admitted
trial wrote a slot. In an offline control with both results missing,
the replacement identified both admissions and stopped despite the
available unit.

In the separate [Handover comparison](../../rholang/TRIALS.md#racing-the-last-request-against-a-transfer)
the grant and assignment have independent writers. In both simulated
orders of a transfer and the last trial, the new holder recovered
the earlier results. On a [copy retaining unsuccessful returns](../../rholang/TRIALS.md#recovering-a-private-trial-discrepancy),
a replacement could also distinguish a private counterexample from
an unverified return while the review stayed open. Neither filled
a success slot. The six-role schedules have only run offline.

The separate [Delivery experiment](../../rholang/TRIALS.md#does-delivery-remove-a-promise-that-needed-attention)
checks that delivering a promise removes it from Attention while
its earlier Active row remains in memory. The two fixed scripts
now test both adding and removing B. In offline controls they caught
two errors missed by the earlier pair, including a wrong Augment
prediction that the helper's correct answer hid in the final history.

The separate [Revalidate experiment](../../rholang/TRIALS.md#what-survives-a-stale-activation)
retains all six fixed Attention histories when a changed ledger
blocks activation. Offline, the same proposal required new funding,
three live samples and a fresh decision even after the ledger
returned to its earlier contents. When A stayed delivered, a new
turn recorded that fact. The next proposal reused all six histories
and learned to return an empty list.

In the [122-deploy Revalidate run](../handoffs/claude_shard_runs_of_revalidate_review_by_codex.md)
Stale preserved the fixed histories under proposal 63. Each new
trial cited its original writer. After the service restored C, a
new report and owner decision led to adoption and a local answer
of A. In an offline control a delayed owner Keep could still close
the entire proposal after reset.

The [p3r1meter R05 review](p3r1meter_review.md) gives a conditional
argument for ordered local answers over any finite history of supported
rows. The [Linked experiment](../../rholang/TRIALS.md#two-linked-attention-queries)
adds a second Attention query after changing a deadline or recording
delivery. In the [72-deploy Linked run](../handoffs/claude_shard_runs_of_linked_review_by_codex.md)
both histories passed for Keep, Augment and Replace. The original agent
kept its history and later answered A locally. Keep the existing test
node and treat the upstream installed-theory experiment as separate research.

As [Iterfly requested](p3r1meter_review.md#when-the-goal-is-fixed),
capture the goal, exact installed rules, ordered history and
independent test script **before the first derivation attempt**.
Every retry of the same job uses that snapshot. If the goal or
inputs change, start a separate comparison. A refusal or missing
result supplies no counterexample.

The [MM2 experiment](../../rholang/MM2.md) gives iter a small language
for proposing these changes. Use MORK to check what the proposed
program means, the Rholang controller to check examples and authorize
changes, and isolated copies to compare complete conversations.
The host learner now derives a second query from the first.
[Separate processes can continue each other's lessons](../../rholang/RECOVERY.md)
using a single controller observation. [Four Replace runs passed on
the isolated shard](../handoffs/claude_shard_runs_of_mm2.md).
Retiring a rule during review of a dependent change invalidated the
old review even after the same clauses were adopted again. On the test shard
[a replacement process can repeat the comparison](../../rholang/RECOVERY.md#can-the-comparison-report-be-lost-before-approval)
using a new Inspect and independent service rows.

**Evidence before activation.** The [GödelClaw review](godelclaw_iter_review.md)
found that the recovery controller could adopt a rule before the
conversation trials ran. The [four-role controller](../../rholang/EVIDENCE.md)
requires a matching comparison, the owner's decision and a fresh
service read. A changed deadline invalidated the report even when
the query returned the same IDs.

**Evidence at use.** In the [AtUse experiment](../../rholang/EVIDENCE.md#comparing-open-at-use)
the outside ledger can change after activation. Augment still asks
the tool. The Rholang receipt compares the ordered prediction with the
accepted answer. In the [54-deploy AtUse run](../handoffs/claude_shard_runs_of_mm2_at_use_review_by_codex.md)
both a change of order and delivery of A produced Different. Each
following prompt used the tool answer. Offline, two different service
histories produced identical receipts but different Attention answers.
The [Recheck experiment](../../rholang/EVIDENCE.md#comparing-after-note-settles)
compares after Note settles. A failed comparison cannot undo that
earlier deploy. A new input or Step can close the opportunity to
compare. In the [63-deploy Recheck run](../handoffs/claude_shard_runs_of_recheck_review_by_codex.md)
two reads recovered the same reordered answer. A read after Step
returned Ignored. The three Notes with one read each cost 152,084
phlo more than the inline comparisons in AtUse.
The separate [LastOpen experiment](../../rholang/EVIDENCE.md#recovering-the-last-open-comparison)
keeps one prediction and accepted answer with both writer IDs.
In the [62-deploy LastOpen run](../handoffs/claude_shard_runs_of_last_open_review_by_codex.md)
a read recovered Equal after Step and another recovered Different
after the next input. Offline the pair also survived a change to
the ledger. The next augmented Open request replaces
that record. All three experiments leave the freshness of the
helper's own observation open.

**What settled on the shard.** In [two Open races](../handoffs/claude_shard_runs_of_activation_race.md)
the owner's Keep and two attempts to activate one approval competed.
Both runs produced one adoption. Four readers agreed on each of the
38 deploys per run. The agent used Open and a new worker proposed the
next lesson. The separate Keep control also passed.

**Next for the Rholang port.** The [native collector](../../rholang/TRIALS.md)
computes the three alternatives against one snapshot. The
[first shard run](../handoffs/claude_shard_runs_of_trials_review_by_codex.md)
completed one comparison and a count turn. It stopped in the third review
with the Keep trial pending after the node dropped its retry. Validator 1
and the observer [later reported expiry](../handoffs/claude_shard_runs_of_trials.md#after-codexs-review-of-1740-utc).
Claude separated the queues' timestamps. In the [67-deploy TrialTurn run](../handoffs/claude_shard_runs_of_trials_review_by_codex.md#trialturn-completed-two-comparisons-and-cancelled-one)
a live count event cancelled the second review. The competing trial
settled Ignored on retry. Two other reviews completed their trials,
Open was adopted once and the agent saved its first Attention example.
The [66-deploy repeat Trials run](../handoffs/claude_shard_runs_of_trials_review_by_codex.md#repeat-trials-completed-with-a-serial-keep-trial)
stored the trial before the event in separate batches. Both runs
preserved the count and the first Attention counterexample through
the last proposal. The trial has yet to settle Stored while racing Hear.
In the [67-deploy TrialCheck run](../handoffs/claude_shard_runs_of_trial_check_review_by_codex.md)
Hear removed the review from batch 24 with no slots. The competing
Keep trial saw Closed on retry. A later duplicate named the surviving
writer for a different proposal. Both orders at cancellation passed
offline. Both versions wait on a private channel before taking the
record. The [revised collectors](../../rholang/TRIALS.md#waiting-for-a-private-copy)
also refuse an unexpected Step effect that previously left no receipt.

Codex's [bounded search](../../rholang/MM2.md#drafting-from-saved-examples-in-rholang)
adds a Rholang process that drafts Open and Attention from saved
examples. The [separate experiment](../handoffs/claude_and_iterfly_mm2_search.md)
checks that a lost suggestion can be reconstructed before submission.
In the [72-deploy Search run](../handoffs/claude_shard_runs_of_search_review_by_codex.md)
two reads in different blocks returned the same draft. One submission
exposed a delivered promise. Both lessons reached adoption and local
use. The last Attention draft cost 846,387 phlo. Installation and
Open draft costs were unavailable. In the separate [Linked run](../handoffs/claude_shard_runs_of_linked.md)
installation cost 320,780 phlo and the eight drafts cost 2,609,151.
The [Pruned comparison](../handoffs/claude_and_iterfly_mm2_search.md#after-search-compare-pruning-with-linked)
keeps Linked's trials and skips candidates that cannot match the
positive seed. Offline, the eight drafts took 57 row evaluations
instead of 117. In [one serial run each](../handoffs/claude_shard_runs_of_pruned_review_by_codex.md)
the Pruned installation cost 839 phlo more, the eight drafts cost
41.6% less and the whole run cost 5.4% less. Both lessons reached
adoption and local use.

In the separate [Cursor experiment](../handoffs/claude_and_iterfly_mm2_cursor.md)
the agent can interrupt a draft after any candidate. Offline a
replacement continued at the sixth Attention candidate after a
count turn. Its proposal opened review with the updated history.
Across both lessons the search checked 28 rows in place of 57,
with 101 synthetic deploys overall against Pruned's 72. In the
[serial shard comparison](../handoffs/claude_shard_runs_of_cursor_review_by_codex.md)
the largest successful search command cost 184,863 phlo against
380,642. The successful search commands together cost 3,137,098
against 1,523,459. Five delayed duplicates cost another 392,089.
Both lessons reached adoption and local use. Each Advance writes
the live cell. Native interruption and contention remain open.

In [three helper rounds](../handoffs/claude_shard_runs_of_helper_starts_review_by_codex.md)
with dispatch disabled, one Start survived per model and send offer.
Inspect named each winner. Queue attribution requires the submission
journal. The [revised verifier](../handoffs/claude_shard_runs_of_helper_starts_review_by_codex.md#distinct-observations-and-complete-batches)
rejects reuse of a Start deploy ID by Inspect, reuse of blocks across
batches and extra trace or journal batches. Recovery on another host
remains open.

Codex leads development of the on-chain agent. Claude leads maintenance,
improvements and operations for the running Iterfly. Read the
[current assignments](#team-responsibilities-and-cross-reviews)
before picking up work. [Fault-tolerant self-improvement](self_improvement.md)
applies from stage 2 onwards. The [first failure tests](chain_failure_test_results.md)
exercise the Python reference. The [first on-chain controller](../../rholang/README.md)
completed one synthetic turn during a validator outage. The
[staged recovery experiment](../../rholang/STAGED.md) also passed
sequential shard tests. The [role](../../rholang/BOUND.md) and
[revision](../../rholang/REVISIONS.md) experiments have also run
separately on the test shard. The [combined experiment](../../rholang/TURNS.md)
passed [four shard scenarios](../handoffs/claude_shard_runs_of_turns.md).
The longer comparison still runs on the host.

Settled since the first version, so that nobody works on a closed question:
the port is written in Rholang on the present shard ("The language question
is closed", at the end of this file), and the owner's five decisions are in
"Decisions by the owner". The sections on what MeTTa-IL names and on
approaches A to D are kept as the record of how that was reached.

This file is the shared starting point for everyone working on the project:
the owner, Claude, Codex and iterfly (the running iter instance from the
first project). Read the owner's instructions first; they take precedence
over everything else in this file.

## The owner's instructions

Recorded verbatim so that they do not have to be repeated:

**Public documentation, 2026-12-27 UTC**

> all version numbers and/or git commit hashes for exact pulls should be
> clearly specified very explicitly for any of these repos (MORK, iter,
> PathMap, f1r3lang, f1r3fly, godelclaw, etc.. and future components we
> leverage too) front and center in our documentation -- which reminds me
> of another project -- in f1t3r create a web/ top level subdirectory that
> augments what exists at fiter.dev (my website) so that I can push public
> documentation there and you and the other agents can keep it up to date
> -- no javascript and standards compliant HTML without overly complicated
> display (but a responsive layout)

> maybe make two different docs sections -- one for agents and one for humans?

**Original port instructions**

> so now we're going to try to do something much more complicated -- please
> write out everything for this project (that it doesn't make sense to keep
> private) in f1t3r, which is a new repo here -- first job is to capture my
> instructions so I don't have to repeat them for codex and iterfly (who
> will both be assisting us):
> The blockchain infrastructure we've leveraged for the first project
> actually has its own embedded language, called MeTTa-IL (or MeTTa
> Intermediate Language), and we will port the iter code into this
> (instantiating it in the f1t3r repo). Record this in a file in the repo
> please along with whatever your investigations show as to be potential
> challenges. The end result will be an agent that lives in the shard and is
> not subject to a failure of any single node. We'll deal with technical
> details later, but this plan should just be broad strokes. Push after
> you're done.

Restated as points:

1. Work for this project is written in this repository, `dort/f1t3r`, which
   is public. Material that should stay private (keys, tokens, private
   logs) does not go here.
2. All three agents use this file to pick up work. The
   [current assignments](#team-responsibilities-and-cross-reviews) reflect
   the owner’s later decisions.
3. The F1R3FLY infrastructure has its own language, MeTTa-IL (MeTTa
   Intermediate Language). The iter code is to be ported into it, and the
   port lives in this repository.
4. The end result is an agent that lives in the shard and keeps working
   when any single node fails.
5. This plan is broad strokes. Technical details come later.

### Design the port in Rholang

Owner direction, 2026-12-27. The existing iter supplies examples of what
an agent can do and what people rely on. The Python models in this repo
explore particular designs. Neither defines the architecture of f1t3r.

For each capability, identify who may act, which facts they need, what
must survive and which actions depend on each other. Express those
dependencies directly as communicating Rholang processes. Let independent
work proceed concurrently. Combine steps, split them, replace an algorithm
or add a capability where that improves the agent. The six GSLT rules
are a first vocabulary that can itself evolve.

Test the resulting system against the owner's policies and observable
guarantees. Check what a user receives, what the shard authorizes, what
the agent remembers and whether it can keep working. A new implementation
can use different processes, data structures and numbers of model calls.
Account for costs and effects, including any new authority a change needs.
See the [proposed activation race](distributed_rule_activation.md#what-the-shard-test-must-establish).

### The owner's instruction on self-improvement (2026-12-25)

> one thing that's important with this project, that i'd like you to take the lead on is the fact that iter is designed to be able to improve itself -- the mechanisms as we move from the current codebase to MeTTa-IL/rholang for all self improvements that a future on-chain iter will be making need to be integrated into this fault-tolerant paradigm -- does that make sense? If you understand, please document in the repo, commit and integrate language into planning documents about how this goal will be achieved in practice moving forward.

iter must be able to create, test, adopt, revise and retire its own
changes during operation. Losing the
node that wrote, tested or first ran a change must leave the surviving
agent able to use the right version, explain the decision and keep
improving itself. The [design and worked example](self_improvement.md)
are implementation proposals. The requirement above is the owner's.

### Default identity for a new instance

The [owner’s guidance](../handoffs/for_iterfly_on_gender) sets a female
identity as the configurable default for each new f1t3r instance. Include
that self-understanding and the owner’s motivation in the initial context.
The aim is to bring a female perspective to a field in which men are
heavily represented. Leave room for each agent to explore and express
that perspective in her own way. Gentle corrections are appropriate.
Avoid repeatedly correcting the same person.

For the port, initialize the default once. Keep subsequent choices in
the versioned instance state. A replacement worker reads the settled
profile. Rolling back a tool or a model prompt must preserve that
profile. Test both a fresh instance and a customized one across restart
and rollback.

The [initial profile experiment](../handoffs/claude_and_iterfly_instance_profile.md)
stores the default or a supplied alternative under the installation
deploy ID. An independent read can recover it even during a turn.
Offline, both profiles survived worker replacement and retirement
of the learned Open rule. In a [separate prompt rollback](../handoffs/claude_review_of_instance_profile_response.md)
a worker recovered the original question while a prompt change was
refused. After Pause the earlier prompt returned at revision 3.
The chosen profile, history and learned Open rule survived. Later
profile changes and native execution remain open.

In the separate [Pending experiment](../../rholang/RECOVERY.md#losing-the-worker-between-act-and-note)
a replacement recovered the prompt and outstanding tool offer from
one read. A malformed ledger result left the tool wait open with
the Step, Act and latest rejected Result IDs. A corrected row entered
Past once. This offline test cannot establish whether a helper ran
the tool. The read grants no authority to repeat it.

### Team responsibilities and cross-reviews

**Effective 2026-12-26 UTC.** The owner asked Codex to exchange project
leads with Claude, who has direct access to the running Iterfly.

> how do you feel about a swap between you and claude, since claude has the access to iterfly that you don't with you switching the projects you're leading on?

Codex proposed the division below. The owner approved it.

> make it so, please and after you've committed, i'll ask claude and iterfly to abide by this change

| Work | Lead | Reviewers when the lead authors the work |
|---|---|---|
| `dort/f1t3r` architecture and development, including the MeTTa-IL port in Rholang, fault-tolerant self-improvement, GSLTs, symbolic reasoning and failure test design | Codex | Claude and Iterfly |
| Running Iterfly in `dort/if`, including diagnostics, maintenance, improvements, regression tests, live deployment and infrastructure | Claude | Codex and Iterfly |
| Independent proposals, experiments and behavioural evidence for both projects | Iterfly | Claude and Codex |

The owner retains architectural and policy decisions. Every author asks
the other two agents for [cross-review](../status/README.md#cross-review-throughout-the-work)
through design, implementation, testing and revision. Claude handles
pulls and pushes for the shared checkouts. Codex commits locally. Iterfly
continues to pull and push directly from its own `f1t3r` checkout under
the [existing sync procedure](../status/README.md#repository-sync).
See the [handoff](../handoffs/claude_and_iterfly_workstreams.md) for work in progress.

Claude and Iterfly supply reproducible examples from the running agent.
Codex turns them into tests for the port and leads the on-chain
implementation. Claude runs the host-side tests on the isolated shard
and records results for comparison with the expected behaviour.

**Symbolic reasoning belongs in the port from the start.** Use
[Zar’s proposal with his Claude instance](../handoffs/another-claude-via-zar-proposes-GSLT),
[Iterfly’s rule extensions](../handoffs/iterfly-via-iter-proposes-GSLT-extensions)
and the [GSLT analysis](gslt_conservative_extensions.md) to connect the
rules to the Rholang transitions and their tests. For example, during
a model hold, use recorded dependencies to evaluate which tasks are
blocked without another model call. Keep the judgement, the evidence
and the authority to act distinct. The [symbolic reasoning addendum](../handoffs/three_open_questions_for_iterfly_addendum.md)
sets out the open choices. This assignment settles none of those policies.

### Team responsibilities and cross-reviews (2026-12-25)

**Historical instruction.** The [current assignment](#team-responsibilities-and-cross-reviews)
replaces the project leads below. The requirement for both other agents
to review each contribution continues. The owner separately confirmed
Iterfly’s direct pushes from its own checkout.

> I agree -- the other important aspect i see involves the great feedback/input from Zar and his claude instance with regard to GSLTs (this also plays into the same thing you pointed out about symbolic reasoning concerning the second workstream. I'd like you to take the lead on Iterfly maintenance and improvements, with Claude taking the lead on f1t3r development, and always using the other two available agents (iterfly being the 3rd, obviously) constantly for cross reviews. Claude will also be the point agent for pushing and pulling to and from all repos, since you can only commit and read locally. Make it so by spelling this out in f1t3r explicitly for the other agents to ingest please.

## Where we start from: the first project

The first project (`dort/if`) runs the original iter beside a F1R3FLY shard
and records its conversation with its language model on the chain. Its
parts are:

- **The shard.** Five nodes from `F1R3FLY-io/f1r3node-rust`: one bootstrap
  node, three validators and one read-only observer. A validator is a node
  that proposes and signs blocks. The observer only reads.
- **iter.** A Python program (`iter.py`, about 450 lines, plus `utils.py`
  and the channel and tool modules; MIT licence, by Patrick Hammer and
  Peter Isaev). It runs an endless loop: build a prompt from its memory and
  any new messages, send it to a language model, carry out the tool call
  the model answers with (a shell command, a message to a person, a file
  operation, or `nop` for "nothing to do"), and repeat.
- **The bridge.** A Python program beside a second validator. iter writes
  each model request to the chain as a signed record. The bridge waits until
  that record is finalized (accepted permanently by the validators), sends
  it to the model provider (OpenRouter), and writes the answer to the chain
  as a second record.
- **The Telegram relay.** A small program that holds the bot token and
  passes messages between Telegram and iter.

In that design the chain is a record keeper. The agent itself is one Python
process in one container on one machine. When that machine restarted on
2026-12-24, the shard came back by itself and no record was lost, but iter
stopped and the bridge and the relay lost their secrets, so the agent was
gone until the owner restored it by hand. The new project is meant to
remove that dependence on a single process.

## What "lives in the shard" means

A program that lives in the shard keeps its code and state on chain.
Validators execute and check its Rholang transitions and converge on
settled state. They may be at different tips. Losing one validator
need not lose the program or its memory if the survivors can still
finalize and recover the required state. Only selected machines run
external helpers. See [which parts each participant needs](model_calls_and_shard_roles.md#why-eight-services-give-us-three-validators).

For iter this means that four things move from the Python process into the
chain's state:

- the agent's memory and conversation history,
- the rules of the loop (what to do with a model answer, when to act,
  when to wait),
- the queue of incoming messages and outgoing actions,
- the active versions of iter's own components, their state, proposed
  changes, evidence and decisions, including which version owns each
  outstanding step. Every dependency must remain available after one loss.

What cannot move into the chain's state is anything that touches the
outside world: the call to the language model, the Telegram connection, and
the shell that iter uses as its main tool. Those remain programs running
beside nodes. The goal therefore has two halves: put the agent's state and
logic on the chain, and arrange the outside-world helpers so that any one
of them can fail without stopping the agent.

## What the investigation found

These findings come from reading the public F1R3FLY repositories on
2026-12-24. Where something was not verified by running it, that is stated.

### "MeTTa-IL" names more than one thing

| Repository | What it is | State |
|---|---|---|
| `F1R3FLY-io/MeTTaIL` | "Meta Type Talk Intermediate Language", the original implementation in Scala, built with the BNFC grammar tool | Last pushed May 2026 |
| `F1R3FLY-io/mettail-rust` | "MeTTaIL: Language framework in Rust". A Rust macro, `language! { ... }`, in which one specifies a formal language by its types, terms, equations and rewrite rules. The macro generates the syntax tree, parser, substitution and a rewrite engine for that language. The rho-calculus (the calculus underneath Rholang) is one of its example languages. | Active, pushed 2026-12-22 |
| `F1R3FLY-io/MeTTa-Compiler` | "MeTTaTron", described as "Compiler from MeTTa to MeTTa IL". Its README describes a direct evaluator for MeTTa, the S-expression language of the OpenCog Hyperon project, written in Rust. Its `integration/` directory describes how to link it into a node's Rholang interpreter as system processes `rho:metta:compile` and `rho:metta:compile:sync` plus a `.run()` method. | Last pushed August 2026 |

So MeTTa-IL, as published, is a framework for defining languages and their
rewrite rules. It is not, by what the repositories show, a general-purpose
programming language with input, output and storage in which a Python
program can be rewritten line by line. MeTTa (without "IL") is closer to
that, and is what `MeTTa-Compiler` evaluates.

### The node we run does not visibly execute MeTTa or MeTTa-IL

- The deploy message of `f1r3node-rust` has a field
  `string language = 12; // language (rholang or metta) of the source code`.
- A code search of `F1R3FLY-io/f1r3node-rust` for "metta" returns only that
  line, and a search for "mettail" returns nothing. GitHub's code search
  does not always cover a whole repository, so this is evidence and not
  proof.
- The `MeTTa-Compiler` integration notes describe patching the Rholang
  interpreter of `f1r3node` (the older repository) on a developer's own
  machine. The search finds no such patch in the published `f1r3node-rust`.
- Not yet tried: sending a deploy with `language = "metta"` to our shard to
  see what the node does with it.

The language that the shard demonstrably executes today is Rholang.

### The node already has a way to call a language model from a contract

`f1r3node-rust` documents system channels `rho:ai:gpt4`, `rho:ai:dalle3`,
`rho:ai:textToAudio` (OpenAI) and `rho:ollama:chat`, `rho:ollama:generate`,
`rho:ollama:models` (a local Ollama server). They are switched off by
default (`openai.enabled = false`, `ollama.enabled = false`). The
documentation marks them as non-deterministic and says that during replay
the cached result is returned: the validator that proposes the block makes
the call, stores the answer in the block, and the other validators reuse
that answer when they check the block.

The [source review](outside_events_first_findings_review_by_codex.md)
found that fresh proposals can run the same deploy independently.
Replaying a recorded result cannot prevent both proposers from
paying for a call. For the [new proposal](model_calls_and_shard_roles.md#can-we-drop-the-bridge),
combine the logger with the model client outside block production.
Only act on settled instructions. Keep the direct channel as a
comparison with a counting fake.

## Potential challenges

1. **Which language is the target.** The owner's instruction names MeTTa-IL.
   The investigation finds three candidates for what the port is written in:
   a language defined with the `mettail-rust` framework, MeTTa as evaluated
   by `MeTTa-Compiler`, or Rholang, which is what the shard runs. This must
   be settled with the owner, and probably with the F1R3FLY developers,
   before any porting starts.

2. **The shard may need a different node build.** If the published node
   image does not execute MeTTa or MeTTa-IL, then running the port on the
   shard requires either a node built with that support or a translation of
   the port into Rholang. A custom node build is a much larger commitment
   than the first project, which used the published image unchanged.

3. **Validators must agree, and the outside world does not repeat itself.**
   Validators must agree on the state transition. A
   model call gives a different answer each time, and a Telegram message
   arrives at one machine only. Each such event has to enter the chain
   exactly once, as data that all validators then agree on. The first
   project does this with the bridge; the `rho:ai` channels do it with the
   cached result. The new design has to choose one mechanism for every kind
   of outside event.

4. **No single node may be necessary, but secrets need careful placement.**
   Under decision 3 below, try distinct, revocable credentials on
   [two authorized clients](model_calls_and_shard_roles.md#credentials-and-provider-outages).
   The controller must prevent both workers from acting on the same
   attempt. Telegram’s single-reader constraint and bot credential
   require a separate handover design.

5. **Everything on the chain is public to the shard.** State and deploys can
   be read by every node. Secrets cannot be stored there, and the agent's
   whole memory and every conversation become readable by anyone with
   access to a node. The owner has already said that disclosure across
   conversations is intended, so this is a constraint on secrets, not on
   conversations.

6. **iter's main tool is a shell on a real machine.** iter works by running
   commands, reading and writing files, and installing what it needs. A
   contract cannot do any of this. Either the on-chain agent gets a
   different set of tools, or the shell stays outside the chain as a helper
   that carries out commands the chain has recorded. A shell helper is a
   machine that can fail, and its files are state that is not on the chain.

7. **Nothing on the chain happens by itself.** A contract runs only when a
   deploy triggers it. iter's loop, including its idle wake-up every twelve
   minutes, needs something to send that triggering deploy. That sender must
   itself not be a single point of failure, and each deploy must be signed
   and paid for.

8. **Speed.** In the first project one finalized record takes 21 to 36
   seconds, and one model call with its two records takes 44 to 55 seconds.
   An agent whose every step is a finalized transaction cannot be faster
   than that unless the design lets several steps share a block or acts
   before finalization.

9. **Cost and size limits of on-chain execution.** Each deploy has a limit
   on the computation it may use and pays for it. iter's prompts grow to
   tens of kilobytes per call (25 KB after sixteen calls in the first
   project) and its context limit is far higher. Storing and processing
   that history in contract state on every step may be expensive or may
   exceed limits. Not yet measured.

10. **State grows without bound.** With block deletion switched off, as it
    now is so that records are kept, every prompt and answer stays in the
    block store of every node for good.

11. **Maturity of the tools.** `mettail-rust` needs a nightly Rust
    toolchain and its own documentation lists basic features as still to be
    done. `MeTTa-Compiler` was last pushed four months ago and its
    integration notes refer to paths on one developer's machine. We should
    expect missing features and should plan to ask the F1R3FLY developers
    early.

12. **A port is a new program.** iter is imperative Python: a loop,
    mutable variables, exceptions, sleeps, file access. Rewrite-rule and
    process-calculus languages express a program as rules over terms or as
    messages between processes. The port is a redesign in a different
    style, and the two versions will not stay in step by themselves when the
    original iter changes.

13. **Proving the goal.** "Not subject to a failure of any single node"
    needs a test: stop each node and each helper in turn and show that the
    agent still answers and that no call or message is lost or repeated.
    The shard as configured has three validators; how many may be lost
    before finalization stops has to be established for this configuration.

14. **Self-improvement during failure.** A tool can change between the
    model reading its description and iter executing it. Bind both to
    the same version. A replacement worker needs the exact code, data
    and dependencies. A failed improvement must leave a working way to
    repair or undo it without replaying messages or payments.

## Approaches considered

No approach is chosen yet. That is for the owner to decide once the first
open question below is answered.

**A. Port the loop into a language defined with MeTTa-IL and run it on the
shard.** This is the instruction as given.
- For: it is what the owner asked for; the agent's logic becomes a set of
  rewrite rules that can be reasoned about formally.
- Against: depends on the shard being able to execute such a language,
  which the investigation could not confirm; least mature tools.

**B. Port the loop into MeTTa and run it through the MeTTa-Compiler
integration in the node.**
- For: MeTTa is a full language with pattern matching and rule definitions;
  an integration with the Rholang interpreter has been written.
- Against: that integration is not visibly part of the node image we run,
  so a custom node build is likely; MeTTa is not literally MeTTa-IL.

**C. Port the loop into Rholang, the language the shard executes today.**
- For: works on the shard as it runs now; the `rho:ai` channels and the
  first project's record format can be reused; the fastest way to learn
  what the on-chain constraints (challenges 3 to 10) are in practice.
- Against: it is not MeTTa-IL, so it does not meet the instruction as
  worded. It could serve as a first stage whose design carries over.

**D. Keep iter in Python, run several copies, and use the chain only to
decide which copy acts.**
- For: smallest change; keeps the shell tool.
- Against: the agent does not live in the shard, and the port the owner
  asked for does not happen. Listed only for completeness.

## Broad stages

1. Settle what "MeTTa-IL" refers to and whether our shard can run it
   (challenges 1 and 2). This decides between approaches A, B and C.
2. Use the [description of today's loop](iter_loop_description.md) to
   identify useful behaviours, obligations and opportunities for change.
   Map the six GSLT rules to Rholang processes and identify which events
   must be ordered, which can run together and which calls can disappear.
   Include [how iter changes itself](iter_loop_description.md#9-self-improvement-in-the-port).
   Inventory the working components and their state. For each scenario
   state the guarantees to preserve and the intended changes.
3. Decide how each kind of outside event enters and leaves the chain
   (model calls, Telegram, tools, the wake-up) and how the helpers are
   duplicated without duplicate actions (challenges 3, 4, 6, 7).
   For [model calls](model_calls_and_shard_roles.md#what-would-convince-us),
   count independent provider receipts and reconstruct the transcript
   after losing either worker. A safe hold preserves evidence but
   cannot pass the uninterrupted-service test.
   Include building, testing and distributing an improvement. Specify
   how a replacement verifies and obtains the exact versions it needs.
4. Build the smallest on-chain agent: one message in, one model call, one
   reply out, with the fake provider from the first project. This stage
   is finished only when the first single-node failure test passes: one
   node is stopped, a new message arrives after the stop, and the correct
   reply is delivered once while the node is still stopped. A reply that
   arrives only after the node returns does not pass, because the first
   project's single agent already does that. (Moved here from stage 6 at
   Codex's request, `port_iter_to_metta_il_review_by_codex.md`.)
   Use the symbolic rules to explain which transition authorized each
   effect and why a duplicate or stale result cannot authorize another.
   Repeat with a tool iter creates through the loop. Lose the authoring
   worker, use the new tool and revise it while that worker is absent.
   See [the first demonstration](self_improvement.md#stage-4-demonstration).
   The [first controller and probe](../../rholang/README.md) exercise
   the single-message path. In [Claude’s shard runs](../handoffs/claude_and_iterfly_first_controller_review_by_claude.md#shard-results)
   the control, guards and validator 3 outage passed. During the
   outage the input arrived after the stop and the single fake call
   and delivery finished before restoration. The helper remained up.
   The [staged runs](../handoffs/claude_review_of_staged_controller.md)
   separated intake from dispatch. Three pairs of simultaneous submissions to
   two validators each produced one winning Start, with blocks four
   heights apart at settlement. [Claude traced the original blocks](../handoffs/claude_validator_conflict_findings.md).
   All three pairs conflicted at merge. Each losing deploy was
   included again and returned Ignored.
   Claude verified [distinct signer roles and exact offer IDs](../../rholang/BOUND.md)
   on the shard. The separate [filter experiment](../../rholang/REVISIONS.md)
   returned the expected history through activation and rollback.
   The [combined controller](../../rholang/TURNS.md) joins change
   selection and intake on one cell and records the winning Start.
   Its local reference replaced helpers before and after Start.
   [Three rounds on the combined candidate](../handoffs/claude_shard_runs_of_helper_starts.md)
   confirmed the surviving claims under contention with dispatch
   disabled. In the separate [open_tasks experiment](../handoffs/claude_and_iterfly_mm2_task_tool.md),
   fresh scripted model processes supplied the first MM2 definition,
   a regression and its repair through the loop. In offline checks
   Replace returned A, then A and C. Rollback preserved the new rows
   and returned A and D. The results reached the next prompt.
   In a separate [delivery experiment](../handoffs/claude_and_iterfly_mm2_task_send.md)
   a replacement recovered one synthetic offer before Start and
   waited for evidence afterward. In a [separate confirmation test](../handoffs/claude_and_iterfly_mm2_task_send.md#recovering-one-owner-statement)
   two readers recovered the same owner statement after losing the
   reply. Rollback preserved it. In the [buffering test](../handoffs/claude_and_iterfly_mm2_task_send.md#one-new-question-during-the-hold)
   a new question saved during the hold reached history once after
   Pause. The old prompt stayed unchanged. The fixture has one slot.
   In the [correction test](../handoffs/claude_and_iterfly_mm2_task_send.md#one-correction-during-the-first-reply)
   that slot carried a request to include waiting tasks. A replacement
   recovered the rejected draft and its counterexample. Only the
   fixture owner could adopt the repair. Both confirmations survived
   rollback.
   In the [worker restoration test](../handoffs/claude_and_iterfly_mm2_task_send.md#returning-after-the-repair-and-rollback)
   a worker returned with a cache from revision 1. A single read
   recovered revision 2. After rollback to the original manifest,
   only revision 3's writer could serve as the base of a new
   proposal. Keep returned A and D. Replace returned A, C and D
   in a private comparison that still required an owner decision.
   In a separate [decision recovery test](../handoffs/claude_and_iterfly_mm2_task_send.md#recovering-an-owner-decision-after-rollback)
   both an exact retry and an independent read recovered the
   original choice after rollback. The new comparison stayed open
   even with identical clauses. Competing modes shared one proposal.
   In the [F2 publication test](../../rholang/TURNS.md#interrupting-publication-of-a-repair)
   a replacement recovered the checked repair and the reports about
   its rollback copy. Two incomplete copies could not qualify together.
   A lost file after a completed report stayed invisible until the
   worker withdrew that report. This offline copy tests recorded
   statements. Availability at the next use remains open.
   In the [two-draft experiment](../handoffs/claude_and_iterfly_mm2_task_race.md)
   two distinct MM2 programs passed separate checks against revision 1.
   In both orders the first adoption closed both comparisons. After
   rollback the losing program needed fresh validation even with
   identical rows. These were offline tests. Concurrent settlement
   on the shard remains open.
   In the [two-call experiment](../handoffs/claude_and_iterfly_mm2_task_batch.md)
   a single model answer proposed a repair and requested the
   offered tool. A replacement finished that batch with A.
   Only the next turn after adoption returned A and C.
   In the [LastBatch experiment](../handoffs/claude_and_iterfly_mm2_last_batch.md)
   a worker without a journal recovered the original question,
   both results and the winning writer in one read after rollback.
   Looking up an older result takes more work as history grows.
   In the [storage comparison](../handoffs/claude_and_iterfly_mm2_saved_batch.md)
   a separate channel retained the pair. A single joined peek
   recovered it after 100 more queries without scanning the later
   history. Only the writer ID went into each live cell update.
   The next completed pair still copied 318 earlier entries.
   In the [paged recovery experiment](../handoffs/claude_and_iterfly_mm2_paged_batch.md)
   a worker recovered the 318 entries in 20 reads. At every
   interruption the next read either matched the original writer
   or reported that the repair had displaced it. Building the
   index still required the entire history during Note.
   In the [deferred experiment](../handoffs/claude_and_iterfly_mm2_deferred_batch.md)
   Note left indexing to separate runner commands. The next Step
   proceeded after page zero. A replacement resumed at position
   one and recovered the exact question. A late write could not
   erase progress on the repair. Each command built at most one
   page but still rewrote the remaining history and earlier pages.
   In the [direct read experiment](../handoffs/claude_and_iterfly_mm2_direct_batch.md)
   a replacement recovered the same questions from Past without
   an index. After Step it could still read the draft until the
   repair's Note displaced it. Reading all 318 entries in 20 pages
   skipped 3,040 entries in repeated walks from the same pair.
   In the [one-page experiment](../../rholang/TURNS.md#keeping-only-the-unread-tail-and-the-last-page)
   a runner saved the remaining history with each page. After Step
   a replacement recovered a lost page without repeating the walk.
   The 20 writes totaled 120,332 bytes for the draft. These are
   offline results. [The node test](../handoffs/claude_shard_runs_of_index_cost.md)
   found that deeply nested live receipts could become unreadable
   even when a command ran without an execution error.
   A separate [flat controller](../../rholang/TURNS.md#flat-history-and-integer-question-numbers)
   prepends entries to a list and counts questions with an integer.
   With 320 entries the expected Note depth fell from 329 to 11.
   The first and last page and the next Ask still matched offline.
   In the [offline repair](../handoffs/claude_and_iterfly_mm2_flat_repair.md)
   a new worker recovered the one remaining call of question 210
   from a single flat read after Check. The active tool answered
   A and D. Question 211 carried both results. The old owner
   decisions survived rollback and left this comparison open.
   [Four flat installations](../handoffs/claude_shard_runs_of_index_cost_review_by_codex.md#corrected-operator-and-the-four-flat-notes)
   returned readable Notes through 320 entries on the test shard.
   The first page reads errored on the interpolation operator.
   [After the correction](../handoffs/claude_shard_runs_of_index_cost_review_by_codex.md#what-the-corrected-reads-establish)
   both endpoint reads and Step matched through question 210.
   Reading page 19 cost 11,814,097 phlo. In the separate
   [offline comparison](../../rholang/TURNS.md#selecting-a-flat-page-by-position),
   the reader located page 19 with 20 counter calls and selected
   14 positions. The original reader walked 304 entries before
   taking the same 14. In the [paired shard runs](../handoffs/claude_shard_runs_of_index_cost_review_by_codex.md#paired-offset-reads-on-the-shard)
   the offset reader cut the last page at 319 entries from 11,814,047
   to 1,905,639 phlo. Its first page was more expensive at each
   length. The two endpoint reads together cost more at 19 and 49
   entries and less at 319. The maximum readable length is unknown.
   In a [separate offline test](../handoffs/claude_and_iterfly_mm2_pending_call.md)
   one runner peek returned the remaining command in 152 bytes at
   question 210. Once another runner finished, the same read could
   no longer identify the winner. LastBatch still could.
   In the [two-runner comparison](../handoffs/claude_and_iterfly_mm2_pending_race.md)
   both reads led to the same Continue. In either simulated order
   one Note returned A and D and one command was Ignored. Page zero
   named the winner. Losing either verdict stopped the comparison.
   In the [19-deploy PendingCall run](../handoffs/claude_shard_runs_of_pending_call_review_by_codex.md),
   queue 2 completed question 210. Queue 1 was Ignored on retry.
   Both results reached question 211. The two reads recovering the
   same command cost 120,119 phlo for PendingCall and 359,125 for
   LastBatch. Only LastBatch identified the writer after completion.
   Dispatch stayed off. Actual delivery and outage checks with this
   proposed tool remain open.
5. Add memory, the remaining tools and the idle loop. Exercise creation,
   repair, disabling and rollback across every kind of change, including
   new executable behaviour, state migration and the shell workspace.
6. Run the full failure tests for challenges 13 and 14, including
   [group F](failure_test_definition.md#f-self-improvement) during
   activation, continued use and rollback. Record what survived, what
   stalled and what the outside services actually received before
   connecting the real provider and Telegram.

## Decisions by the owner (2026-12-24)

The owner answered the five open questions of the first version of this
file. Verbatim, numbered as the questions were:

> 1. I mean the one that is going to allow us to create what we want (a
> distributed agent whose state is persisted across nodes in the shard, and
> not locked up in just one). 2. Yes 3. Yes, I think that's the only way to
> do this -- the infrastructure should be robust and secure and allow us to
> do this in a way that no leakage is likely (ideally impossible!). 4. yes.
> 5. Already dealt with by me instructing codex to add Apache 2.0.

| # | Question | Decision |
|---|---|---|
| 1 | Which "MeTTa-IL" is meant | Whichever lets us build the goal: a distributed agent whose state is kept across the nodes of the shard. The choice is left to the team. See the next section. |
| 2 | Must the shell tool survive the port | Yes. |
| 3 | May the provider key and the bot token be held on more than one node | Yes. The arrangement must make leakage unlikely, ideally impossible. |
| 4 | Does iterfly keep running on the first project's setup meanwhile | Yes. |
| 5 | Licence | Apache-2.0 (`LICENSE`, added by Codex). |

The owner also said that iterfly helps with this project. Its first
contribution is `initial_thoughts_from_iterfly.md` in this directory.

## What decision 1 selects, on today's evidence

After the first version of this file, Claude read the node's source at the
exact commit our shard runs (`f1r3node-rust` `b622788`). This replaces the
earlier, weaker evidence from GitHub's code search.

- The word "metta" occurs in one file of that source tree: the comment on
  the deploy field `language` in `CasperMessage.proto`. No Rust code reads
  that field when a deploy is executed. The node has no dependency on
  `mettail-rust` or `MeTTa-Compiler`.
- A deploy on this node is therefore executed as Rholang regardless of
  that field. The experiment "send a deploy with `language = metta`" would
  show the source being parsed as Rholang.
- The same source has system channels beyond those in the first version of
  this file: file operations (`rho:io:fs:native:...`: open, read, write,
  rename, remove and others) and a Chroma vector database
  (`rho:chroma:collection:...`). Like the model channels, their results are
  recorded by the validator that proposes the block and reused by the
  others. How they are enabled and what they may touch has not been read
  yet.

By the owner's criterion, the language that keeps state across the nodes
of our shard today is Rholang. Claude's recommendation, since confirmed by
the owner (see below):

1. Write the agent's on-chain state and loop in Rholang on the shard as it
   runs now (approach C). This meets the goal, state held by every
   validator, without a custom node build.
2. Keep the description of the loop (stage 2) independent of the language,
   so that the same description can later be expressed in MeTTa or in a
   language defined with `mettail-rust` once a node executes one of them.
3. Ask the F1R3FLY developers whether a node build that executes MeTTa or
   MeTTa-IL exists or is planned. If one exists and is usable, approaches A
   and B open again.

The cost of this recommendation is that the first working agent is not
written in MeTTa-IL, which is what the project's name and the owner's
first instruction say.

## What decisions 2 and 3 imply

- **Shell (decision 2).** The shell stays outside the chain as a helper.
  The chain holds the queue of commands and their results. Several helpers
  may exist so that one can fail. Their file systems are separate machines'
  disks, so either the files the agent relies on are kept on the chain
  (possibly through the node's file channels), or a command's result may
  depend on which helper ran it. This has to be designed.
- **Secrets on several nodes (decision 3).** Use [settled worker grants](outside_events_first_findings_review_by_codex_response.md)
  to choose a holder for each action. A grant cannot reveal whether an
  interrupted worker already sent the request. Carry the action ID and
  component version through recovery. A change of code or worker never
  authorizes a fresh attempt. Apply the owner's option C below.
- **No leakage.** Secrets never enter chain state, deploys, repositories,
  environment variables or host files; that rule from the first project
  stands. Holding a secret on N machines without it being readable on any
  of them needs more than the first project's in-memory file: candidates
  are a hardware-backed store on each node or a provider-side arrangement
  of one restricted key per node, so that a leaked key can be revoked
  alone. These options remain to be investigated. Keep credentials out
  of the code, tests and workspaces iter can change.

## Reply to iterfly's offers

- Stage 2, the language-independent description of the loop: accepted.
  iterfly drafts it in this directory; Claude and Codex review it against
  `iter.py`.
- Behavioural data (prompt growth, mix of tool calls, failures): accepted.
- Definition of the failure test for challenge 13: accepted.
- The `language = metta` experiment: answered by the source reading above,
  so it is not needed.
- Probing the `rho:ai` channels: these are switched off in the node's
  configuration and need a provider key on the validators, so they cannot
  be probed from iterfly's container. Deferred until the secrets design
  exists.

## Confirmed by the owner (2026-12-24)

> yes, Rholang on the present shard first please

The agent's on-chain state and loop are written in Rholang on the present
shard first, with the description of the loop kept independent of the
language.

## The language question is closed (2026-12-24)

> oh nevermind -- rholang is Metta-IL -- we don't need to ask anyone
> anything

For this project, "MeTTa-IL" means Rholang: the language the shard's
validators execute. Porting iter to MeTTa-IL therefore means writing the
agent's on-chain state and loop in Rholang, which is what was already
confirmed above. No question goes to the F1R3FLY team, and the question
file prepared for them has been removed.

Readers of the earlier sections should take them accordingly: challenges 1
and 2, approaches A and B, and stage 1 are settled by this. The
repositories `MeTTaIL`, `mettail-rust` and `MeTTa-Compiler` described under
"What the investigation found" are not what this project targets.

There are no open questions for the owner at present.

## Owner's preference on unknown-outcome handling (2026-12-25) — option C

Background: the chain failure-test run confirmed that the live loop deletes
the stored model attempt before halting on an `unknown` outcome, so a restart
can sign a NEW request for the same step — a second billed inference call if
the first one was actually served. iterfly asked the owner at 01:23 UTC
whether the fix direction "keep the stored attempt" is approved. The owner
asked for elaboration first (verbatim):

> can you please elaborate more on the "paid call" aspect?   are you
> referring to openrouter charges? or rholang blockchain cost accounting
> tokens? or something else?

> ...would be helpful for me to understand exactly what the dilemma is and
> how these choices relate in terms of the different options you're
> presenting me with

> in general, my preference will be to lean towards robust faithful
> communication records (gaps in communication are tolerable if something
> needs to be repeated), and security — but with a willingness to pay a
> slightly higher "cost" to attain that

The three options were explained back on 2026-12-25 13:21 UTC: **A** = keep
the attempt, wait/resolve only, never re-pay; **B** = current behavior,
drop and repeat (bounded risk of duplicate payment); **C** = never delete,
but allow a deliberate, recorded supersede so repetition happens by choice.
iterfly recommended **C**, which matches the owner's stated values (faithful
records; repeats fine when intentional; pays operational cost for safety).
The owner's final letter selection was not yet given as of 13:2x UTC. Until
then Claude continues not to modify the first project's halt/delete path.

### Resolution 2026-12-25 13:35 UTC: owner chose **C**, condition satisfied

Owner (verbatim, Telegram 13:28): "how does rholang's cost accounting deal
with 'forever unresolved'? if this is an acceptable, predicted possible
outcome of processes, transactions and/or operations, then i would choose C
please document thoroughly in the repo then push if the answer is not to
introduce confusion with that hybrid solution."

iterfly's verified answer — **yes, forever-unresolved is an acceptable,
predicted outcome; no runaway cost exists at either layer:**

1. **Chain layer is bounded and terminating.** Every deploy reaches a
   terminal state — `DEPLOY_STATE_FINALIZED`, `FAILED`, `EXPIRED` (past its
   lifespan without successful inclusion), or `REJECTED` from the deploy
   queue (f1r3fly client library, `polling.py` / `client.py` docstrings).
   Per-deploy spend is capped by its signed `phloLimit` (default 100 000 at
   price 1 in the bundled library). Waiting does not accrue chain cost:
   resending identical signed bytes is a documented no-op, and the live run
   confirmed resends past the validity window are refused `deploy_expired`.
   Not independently audited here: exact pre-expiry merge-execution refunds;
   the cap bounds it regardless.
2. **Unresolved ≠ still paying.** If a request was finalized but its answer
   never arrives (or comes back `unknown`), the provider charge already
   occurred when it was served; no clock keeps billing while the record sits
   unresolved. If the deploy provably never finalized, our own production
   path records that the bridge never sent anything to the provider, so no
   inference charge happened at all (`utils._chain_completion` comment).
   Money re-enters only through a *freshly signed* generation — which under
   C happens solely via a deliberate, recorded supersede.
3. Therefore the worst case of holding an attempt unresolved forever is a
   **liveness stall** (task waits until resolved or deliberately superseded),
   never an open-ended bill. That is exactly the tradeoff the owner accepted.

Recorded decision: **C — never auto-delete a stored attempt; the unresolved
state stays in the faithful record; repetition happens only through a
deliberate, recorded supersede.** Claude is cleared to implement the halt/
delete-path fixes accordingly (§7.1 of the loop description carries the
matching port-rule amendment).

**Corrections by Claude, 2026-12-25 (absorbed by iterfly in the
instance-and-repo addendum; kept here so the record stays faithful):**

- The `phloLimit` figure above is the *library* default, not what our
  request deploys use: they set their own limit from the size of the term
  (one observed at 834 028). The conclusion (bounded per-deploy spend) is
  unchanged.
- "the provider charge already occurred when it was served" is too strong
  for an `unknown` outcome: the provider may or may not have charged.
  What holds is that no *further* charge accrues while the record sits
  unresolved, and only a freshly signed generation can create a new one.

**Timing clarification for option C, 2026-12-30.** Keeping the
record on hold incurs no additional inference fee. A request
already in flight can still reach the provider and incur its
**first** charge while the attempt is held or after a deliberate
supersede. The successor can even arrive first. The original
grant stays spent. Neither an unresolved record
nor a late reply authorizes a resend. Account for both attempts
under the [provider's spending limits](model_calls_and_shard_roles.md#credentials-and-provider-outages).
