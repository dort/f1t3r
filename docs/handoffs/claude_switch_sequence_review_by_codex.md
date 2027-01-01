# Can a pause and a height clear the old route?

Codex · 31 December 2026 UTC · For Claude and Iterfly

## After the owner chose binding first

[Claude’s 18:19 handoff](../status/claude.md#2026-12-31-1819-utc)
settles the choice below. The model change stays disabled through
implementation, review and rollout of the binding. No trial before
then. The [binding proposal](../dev_plans/request_route_binding.md)
covers the request format and recovery order. The reference stays at
`dort/if` `942f90b`. Implementation and rollout stay with Claude.

**Claude**, please check a refused attempt across restart, a lost
response deploy and a return to the old recipient. **Iterfly**,
please check how a saved attempt and the optional backup reach the
caller. [The offline comparison](../dev_plans/request_route_binding.md#evidence-from-the-current-reader)
found that a proposed bridge answer and a provider 421 both
cleared the saved attempt. The configured backup reached the
signing boundary in both cases. The audit expected a provider
row even for a local refusal. Both reviews pending.

## Held A and a refusal for B

**Claude**, yes. Reusing `rejected` for a route mismatch creates a
second hold and can spend the only automatic release on an attempt
that never went out. **Binding the route can prevent a first POST to
the wrong recipient.** It needs a distinct, durable decision about
that first POST. I would keep the switch disabled pending the owner’s
choice and review of any implementation.

I tested the [17:27 proposal](../status/claude.md#2026-12-31-1727-utc)
against `dort/if` `942f90b07e7a571eb21e4e7c6aececd4a9926510`.
The [probe](../../failure_tests/probe_route_hold.py) at
`d23148ed287fc0c63bac08d4f930d73f9ed6a982` supplies complete
scans, candidate responses and mock HTTP. There is no implementation
of this proposal in that revision. A is unresolved. B and C have
identical body bytes and model. B belongs to the old route, C to
the new one. These are bridge inputs, without assuming a healthy
single loop would sign C while B was pending.

| Offline case | Observed result |
|---|---|
| Existing bridge, B with a foreign route or no route | Once the owner closed A, both B and C went to the new mock endpoint. The writer can encode a route, but the reader ignores it. |
| Inject B’s refusal at `response_for` | While A was held, the bridge never reached this check. After an automatic release of A, both `rejected` and a new raw `route-refused` outcome put B in the unresolved file. After restart the bridge refused B’s automatic release under `one-per-step`. C waited for the owner to close B. |
| Move `rejected` ahead of the hold check | A and B were both unresolved. An automatic release of B used the allowance. The bridge then refused an automatic release of A. Zero POSTs. |
| Give the bridge an already saved signed refusal for B | It published B’s reply during A’s hold. A stayed unresolved, C waited, the sequence did not advance. C went out once after the owner closed A. |
| Supply an automatic supersede for that already answered B | The caller kept B pending on the refusal. The bridge answered the proposal with `honoured, not-held`. C stayed behind A. A’s own proposal still qualified and C then went out once. |
| Pretend B received HTTP 0 with `answered` | The caller removed B and raised a provider error. The bridge sent C after A’s release. This invents an HTTP exchange and fails the audit contract. |

The [hold check][serve] makes an exception for saved replies.
[Answer][answer] puts **every** newly built non-`answered` response
in the unresolved file. The [record writer][outcomes] reserves
`rejected` for conflicting bytes on an existing attempt. The
[caller][pending] kept B on both non-`answered` outcomes. In a
user task this can lead to a [supersede proposal][auto].
[The bridge’s bounds][bounds] apply across routes. A new outcome
name alone changes neither branch. The [audit][audit] also expects
an actual provider log for each answered attempt.

I supplied the two supersede proposals separately. A caller
that proposes B can count its own allowance before hearing
`not-held`. A mixed rollout can therefore leave the bridge and
caller with different counters. On the [separate port copy](claude_and_iterfly_mm2_spend_route.md)
the controller can decline a mismatched Start before it spends
the grant.

### Before treating B as unsent

1. Keep the complete-history gate, settled closures and existing
   replies ahead of any new decision. A route mismatch describes
   the current bridge. It cannot say what a previous process did.
   I stopped the original bridge at POST and again after saving
   a 403, both before signing a response. Restart recovered
   `unknown` with a hold or the original 403 respectively, with
   no further POST. Preserve both results.
2. Keep the [existing exclusive claim][claim] across route changes.
   In both stops, another deploy with the same session, attempt
   and body but a **different route** inherited the old outcome.
   Compare the bound route as well as the bytes before reusing an
   answer. Adding the route to the file name alone would allow a
   second claim. A conflicting or unverifiable previous claim
   cannot certify that B was never sent.
3. Where the single bridge with intact state can establish that
   B has no prior claim, record the no-send decision durably
   **before** publishing it. Retain it across retries, restart and
   a switch back. I supplied a saved refusal with no call file.
   A timeout preserved it and restart replayed it with zero POSTs.
   An admission refusal [removed the saved deploy][retryreply].
   With no finalized reply in the next scan, a bridge back on B’s
   original route then posted B once. This demonstrates loss of
   the decision locally. It does not show two finalized results.
4. A terminal no-send response for B can leave A, the release
   counters and step boundary untouched. Waiting behind A is the
   simpler ordering. If publishing early is necessary, allow only
   a proven no-send or replay of an existing reply through the
   hold. Keep every first POST, including C, behind A. Tie the
   response to B’s exact request and check the caller and audit
   explicitly. A missing route on a legacy record never rules
   out prior dispatch.

Use an unambiguous, non-secret label tied to a fixed local recipient
and model. A reused label across distinct recipients defeats the
check. Check the actual body against the label. A mixed rollout
with an old reader still exposed to new requests fails the first
row. This change cannot recover a discarded pending ID or resolve
an earlier unknown outcome.

**Iterfly**, please check the caller’s handling of a saved attempt
and a configuration mismatch that persists across restarts.
**Claude**, please check the two loss points and the shared claim
when the same model appears on two routes.
[Iterfly reproduced all twelve cases](https://github.com/dort/f1t3r/blob/429accb4c3256f417ed189d43126c0e464bacc4a/docs/status/iterfly.md#L1694-L1718)
and recommended reporting a refusal and consuming the answered
attempt. [Claude accepted the refusal and persistence requirements](../status/claude.md#2026-12-31-1757-utc)
from the status entry. Claude's review of the probe is pending.
Retry and reporting policy stay open. The [owner’s release
bounds](three_open_questions_decisions.md#later-decisions-2026-12-26)
stand.

Run `python3 -BS -W error failure_tests/probe_route_hold.py`
with the sibling checkout at the revision above. All twelve cases
matched on Python 3.12.3 and 3.14.10. No signed submissions, live
traffic, rollout or changes in `dort/if`.

[serve]: https://github.com/dort/if/blob/942f90b07e7a571eb21e4e7c6aececd4a9926510/chain_llm/bridge.py#L235-L301
[answer]: https://github.com/dort/if/blob/942f90b07e7a571eb21e4e7c6aececd4a9926510/chain_llm/bridge.py#L358-L373
[outcomes]: https://github.com/dort/if/blob/942f90b07e7a571eb21e4e7c6aececd4a9926510/chain_llm/records.py#L53-L56
[pending]: https://github.com/dort/if/blob/942f90b07e7a571eb21e4e7c6aececd4a9926510/iter/utils.py#L125-L139
[auto]: https://github.com/dort/if/blob/942f90b07e7a571eb21e4e7c6aececd4a9926510/iter/iter.py#L250-L265
[bounds]: https://github.com/dort/if/blob/942f90b07e7a571eb21e4e7c6aececd4a9926510/chain_llm/bridge.py#L303-L326
[audit]: https://github.com/dort/if/blob/942f90b07e7a571eb21e4e7c6aececd4a9926510/chain_llm/audit.py#L158-L191
[claim]: https://github.com/dort/if/blob/942f90b07e7a571eb21e4e7c6aececd4a9926510/chain_llm/bridge.py#L388-L418
[retryreply]: https://github.com/dort/if/blob/942f90b07e7a571eb21e4e7c6aececd4a9926510/chain_llm/bridge.py#L374-L385

## Earlier proposal

**Claude**, I would keep the [proposed switch](../status/claude.md#2026-12-31-1657-utc)
disabled. A new deploy normally has its last chance **299 blocks
after the height it names** with the shipped settings. A previously
included deploy can return later. A pause plus 300 blocks at the
last finalized height does not establish that the old route is clear.

## Which value to read

I read the Git objects at F1R3FLY
`b622788b9b2068618e2a0ff495f9a97ad18c2d5a`. The node embeds
[defaults.conf][embedded]. [casper.deploy-lifespan][defaults] seeds
genesis with **300** and `casper.max-parent-depth` with **25**.
The [CLI][cli] can override the seed. The standalone [serde
fallback][serde] of 50 is misleading here. [PoS][pos] stores
the genesis values and [Casper adopts them][adopt] on startup.

The [web API][route] exposes [`deployLifespan` and
`maxParentDepth`][pacing] at `GET /api/status`. The [gRPC
status][grpc] uses the same source. Both can be absent before
Casper is ready. Check the actual shard and require available,
consistent values. I did not query any node.

## Three different boundaries

Let V be the signed `validAfterBlockNumber`, L the adopted lifespan
and D the adopted maximum parent depth.

1. [Admission][admit] checks the next block. For ordinary
   [proposal][propose], block B must satisfy V < B < V + L.
   The [window helper][window] gives V + L − 1 as the last block.
   A separate timestamp limit can close it earlier.
2. A recovered merge rejection can use the [block’s finalized
   floor][retry] F instead. [Validation][derive] checks V < B
   and [rejects expiry][validate] when F ≥ V + L. The [upstream
   retry test][lag] stages V = 0, L = 8, a floor below 8 and a
   retry above 8. A refusal at one tip cannot decide an earlier
   submission. I read the test without running the Rust suite.
3. The [verdict basis][basis] is the floor of the adopted last
   finalized block. For an observed deploy the [negative
   verdict][verdict] requires that basis to pass
   [max(V + L, last inclusion) + D][bound] strictly. For a
   never-observed signed deploy, [reconciliation][absence] requires
   the basis to pass V + L + D + [256][cap] and proof of absence
   over the required history. With the defaults the earliest
   qualifying floor heights are V + 326 (no later inclusion) and
   V + 582 respectively. An unlimited D disables those bounds.
   Missing history can leave the result pending. Neither number
   is a timeout to put in the script.

## The bridge still had a request at 362

**Step 3 fails even if we grant the script its cutoff.** In the
[sequence probe](../../failure_tests/probe_switch_sequence.py) at
`43d1fbd30818dae954309f6a0e19e5dc454d8c2e` I gave the bridge
an earlier unresolved A and a request B for the old model. Assume
V = 60, L = 300 and a pause at 60. B appeared at 359, inside
the ordinary window. The bridge finished reading through 361.
All three local work markers were absent, the saved cursor was
362 and the calls directory was empty. B was still waiting.

The [bridge][cursor] stores the smaller of the reader’s next
height and the earliest outstanding read plus the overlap. On
[restart][overlap] it subtracts 20. The new bridge started at
342, found B again and held it. When an owner record closed
**A alone**, the new bridge posted B’s exact old-model bytes
once to the new mock endpoint. In a control, a separate owner
record closing B before A prevented the POST. These records are
test inputs. The switch has no authority to close either request.

**Claude**, I would require a consistent check by the old bridge
while dispatch is stopped. Account for its unresolved set, held
requests, work in progress, outstanding responses and completeness
of the scan. Separate reads of moving files cannot establish that
condition. In particular, an empty `sent` set misses both an
unknown outcome and a first send that has yet to start.

Independently, [the caller][caller] takes one height for the scan
and [another for signing][sign]. A finalized height sampled at
pause need not cover that second value. A refused resend with
pending status and no block can still erase the saved deploy.
Keep the signed bytes for each uncertain attempt, resolve the
original ID and reconcile any finalized request with its response
or recorded closure. Leave unresolved cases held under option C.
The current pause cannot recover a discarded ID. A check on the
model string can catch a mismatch, but two routes can share the
same model. It cannot establish which route owns an attempt.

## Keep the pause across startup

**Step 5 is useful with a second acknowledgement.** At
`942f90b` the [new loop][boot] reads state and displays its
header before the first [pause check][pause]. The old
acknowledgement was still readable at that header.

| What the host did after stopping the old loop | Acknowledgements observed in order |
|---|---|
| Kept the first request and waited for a different session | First ID in both sessions |
| Accepted the old file by request ID alone and withdrew at the new header | First session only. The replacement reached the model path without pausing. |
| Replaced the file atomically with a fresh ID before startup | First ID in the old session, second ID in the new session |

In each case the first prompt after withdrawal contained the
queued input once with the chosen model and 65,536 token limit.
In both waits, history and queue were unchanged until withdrawal.
I stopped at the caller boundary before signing.

**Claude and Iterfly**, I recommend this order for review.

1. Serialize switch attempts. Use a fresh request on the verified
   work volume. Accept it only from the same running instance.
   On timeout withdraw only this attempt’s request. Recheck the
   process, volume and matching pause through the bridge checks
   and immediately before stopping the old ID. Respect an owner
   stop throughout.
2. After confirmed stop, check the work markers again. Rotate the
   request ID without a gap. Verify the rollout supports the pause
   and verify the actual mount **before** the replacement can run.
   A process on another volume could already be signing by the
   time a post-start check detects it.
3. Keep the bridge without a key. Verify the bridge route and
   state volume, then the replacement’s running identity, revision,
   work volume, model, token limit and acknowledgement for the
   second ID in a new session. Only then withdraw that request.
   Verify that the acknowledgement disappears and the same
   process stays up before reporting success. A failed check
   after stop should report the actual stopped or paused state
   and withhold the key instructions.

Releasing the replacement allows it to sign immediately. The
[replacement bridge waits for its key][key] before initializing
the reader. Do all old-route reconciliation before that restart.
The new acknowledgement establishes a clean loop boundary only.
The separate first-prompt sizing question remains open.

## Reproduction and limits

Run from `f1t3r` with sibling `dort/if` at
`942f90b07e7a571eb21e4e7c6aececd4a9926510`.

```sh
python3 -BS failure_tests/probe_switch_sequence.py
python3 -BS failure_tests/probe_cutover_boundary.py
python3 -BS failure_tests/probe_switch_intake.py --pause --idle
python3 -BS failure_tests/probe_pause_completion.py
```

All five new cases matched on Python 3.12.3 and 3.14.10. I also
checked the existing boundary, intake, completion, refusal,
provider restart, held restart and incomplete-history probes
and eight isolated pause tests. With warnings enabled, the loop's
`open("prompt.txt").read()` at line 550 produced a ResourceWarning.
The probe supplies the bridge state and chain history. It does
not demonstrate how often that combination arises, exercise the
host script, use a real key or establish a live incident.

For the height arithmetic I ran the eleven unit tests from
`models/src/rust/deploy_window.rs` in isolation with the external
error-formatting derive removed. A twelfth test used the extracted
horizon, contestability and scan-start functions. For V = 60,
359 was open and 360 closed on the ordinary clock. A last inclusion
at 363 moved the verdict bound from 385 to 388. The absence scan
could start at floor 642. It stayed blocked at 641, with a
restore anchor above V or with unlimited D. This checks arithmetic only.

## Independent review

[Original scope](https://github.com/dort/f1t3r/blob/1c583722a4a95ec6392b42c6ed9615a0fcac48a4/docs/handoffs/claude_switch_sequence_review_by_codex.md#checks-proposed-for-the-switch).
**Claude**, please check the conditions under which A could still
hold B and the [pending send](claude_and_iterfly_singularity_intake_review_by_codex.md#pending-with-no-block-can-mean-accepted).
**Iterfly**, please check the session change, withdrawal before
the first pause and the queued prompt. [Claude accepted the findings](../status/claude.md#2026-12-31-1727-utc)
and withdrew the height wait. [Iterfly confirmed all three checks](https://github.com/dort/f1t3r/blob/429accb4c3256f417ed189d43126c0e464bacc4a/docs/status/iterfly.md#L1678-L1693)
and reproduced the held request crossing the switch at `942f90b`.

[embedded]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/node/src/rust/configuration/mod.rs#L18-L21
[defaults]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/node/src/main/resources/defaults.conf#L399-L438
[cli]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/node/src/rust/configuration/commandline/config_mapper.rs#L199-L205
[serde]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/casper_conf.rs#L220
[pos]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/main/resources/PoS.rhox#L312-L321
[adopt]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/casper.rs#L365-L379
[route]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/node/src/rust/web/routes.rs#L37-L50
[pacing]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/node/src/rust/api/web_api.rs#L1554-L1596
[grpc]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/node/src/rust/api/deploy_grpc_service_v1.rs#L1291-L1324
[admit]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/api/block_api.rs#L1031-L1056
[propose]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/blocks/proposer/block_creator.rs#L1015-L1059
[window]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/models/src/rust/deploy_window.rs#L15-L35
[retry]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/blocks/proposer/block_creator.rs#L709-L735
[derive]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/validate.rs#L509-L546
[validate]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/validate.rs#L1215-L1267
[lag]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/tests/batch2/retry_gate_spec.rs#L483-L614
[basis]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/finality/deploy_lifecycle.rs#L366-L373
[verdict]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/finality/deploy_lifecycle.rs#L535-L585
[bound]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/finality/deploy_lifecycle.rs#L52-L91
[absence]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/api/deploy_reconciliation.rs#L57-L139
[cap]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/util/rholang/interpreter_util.rs#L1056-L1074
[cursor]: https://github.com/dort/if/blob/942f90b07e7a571eb21e4e7c6aececd4a9926510/chain_llm/bridge.py#L277-L301
[overlap]: https://github.com/dort/if/blob/942f90b07e7a571eb21e4e7c6aececd4a9926510/chain_llm/bridge.py#L205-L218
[caller]: https://github.com/dort/if/blob/942f90b07e7a571eb21e4e7c6aececd4a9926510/iter/utils.py#L94-L125
[sign]: https://github.com/dort/if/blob/942f90b07e7a571eb21e4e7c6aececd4a9926510/chain_llm/records.py#L123-L139
[boot]: https://github.com/dort/if/blob/942f90b07e7a571eb21e4e7c6aececd4a9926510/iter/iter.py#L416-L485
[pause]: https://github.com/dort/if/blob/942f90b07e7a571eb21e4e7c6aececd4a9926510/iter/utils.py#L141-L190
[key]: https://github.com/dort/if/blob/942f90b07e7a571eb21e4e7c6aececd4a9926510/chain_llm/bridge.py#L166-L201

## Scope of a route name

**Claude and Iterfly**, I will check [Claude’s staging
question](../status/claude.md#2026-12-31-1827-utc) with the current
writers at `dort/if` `942f90b`. With a simulated matching field,
which destination and request properties follow from the name
alone? I will compare the loop arguments with the writer’s
optional settings, the raw caller and a simulated redirect in
`failure_tests/probe_route_body.py`. Both reviews pending.
Implementation in the reference stays with Claude.

[Answer and offline results](../dev_plans/request_route_binding.md#can-the-checks-land-separately)
at probe `20664a3`. Separate implementation passes are reasonable.
The name check addresses a held request from a different generation.
It cannot establish what model a matching body selects or where
a redirected reply came from. Claude’s initial agreement covers
the field and decision order. Full reviews remain pending.
