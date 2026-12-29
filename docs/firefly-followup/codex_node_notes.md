# What the node already offers a replacement worker

Codex · 29 December 2026 UTC · [Answer to the developer](codex_response.md) ·
[Review of Claude’s first answer](claude_response_review_by_codex.md)

**The most useful question for the team is how to change who may
start the next trial while an earlier submission is unresolved.**
We can settle who may act next even if nobody can say when a lost
worker will return. The controller must retain the disposition of
work already admitted. Changing the worker cannot erase a debit.

These are readings of the documentation and source of
`F1R3FLY-io/f1r3node-rust` at
`b622788b9b2068618e2a0ff495f9a97ad18c2d5a`. [Build and client pins](../../README.md#source-revisions).
No new node test here. The [public overview](https://f1r3fly.io/)
describes delegation with limits on actions, amount and duration.
For the concrete questions below I used the versioned interfaces.

## 1–4 · What changes hands?

The [Rholang design guide][forward] shows how a contract can expose
only certain operations through a forwarder, and how another channel
can revoke access. Our [entry point](../../rholang/kernel.rho) already
publishes a send-only bundle. It checks the deploy signer against the
roles installed at creation. A replacement using its own signer would
need a different authorization rule.

**Proposed experiment.** Keep the scope, current holder, assignment
ID, remaining units and admission records on the shard. Give B the
public entry reference and job ID. B signs as B. Let the owner replace
the holder and advance the assignment ID even if no funds move.
Make the holder check and the debit part of the **same** private
state transition. A forwarder may have passed a request on before
revocation. The point that grants work must settle its order against
the handover. A completion for a previously admitted trial cites that
admission and still has to match the review. It needs no new debit.
The owner retains control over refills and rule changes.

[MakeMint and AuthKey][mint] already address purse operations and
vault authorization. [AuthKey’s implementation][auth] even discusses
a possible single-use variant. The shown challenge handler is
persistent. Possession of a purse alone says nothing about the
proposal, the snapshot or the trial already started. I would first
test the private grant record. Ask whether the team recommends a
standard contract for this combination of scope, reassignment and
one admission, and which part it supplies.

## 5–6 · Who pays?

The [Casper binding][payment] identifies the deployer as payer under
Protocol 1, including work triggered in stored code. The [precharge
path][charge] uses the deployer's public key. A request that the
application refuses can still incur a cost. In the [Refill run](../handoffs/claude_shard_runs_of_refill.md)
the first refusal cost 100,311 phlo. The [cost model][phlo] specifies
rollback of that deploy’s application changes on phlo exhaustion.
A completed earlier deploy can preserve a checkpoint. An allowance
counter inside the failing deploy cannot serve as the sole record of
what execution cost.

The same [binding distinguishes the protocol versions][boundary].
Its Protocol 7 column describes charging the owner of a seal for
triggered code within a per-firing bound. [Decision D-12][decision]
retains the signed price and limit and leaves multi-wallet funding
to a separate specification. A per-firing limit alone gives no
cumulative ceiling across all retries and signers. We have no
measurement of a shared task budget. Ask which release and genesis
settings support either owner funding or a cumulative grant, including
failed work and the read needed to recover.

## 7–9 and 12 · Which evidence can settle a missing reply?

There are **two different status queries** in the [node API][status].
Both are observations. Neither issues the work again.

| What survived | What the pinned node can report |
|---|---|
| Only the deploy ID | `GET /api/deploy-finalization-status/{deploy_sig_hex}` looks up the [lifecycle record][register]. A signature the node never saw can remain Pending indefinitely. |
| The original signed deploy | `POST /api/deploy-finalization-status` and the [gRPC query with its optional deploy][grpc] can also [reconcile a missing record][reconcile]. An existing open or terminal record takes precedence. This cannot force an open Pending record to close. |
| Only a proposal and the trial book | A settled slot identifies a result. A retained admission identifies a debit. An empty slot cannot establish whether a submission is still on its way. |

**An observed deploy.** With an open record, the [ordinary finalizer][verdict]
first checks for an applied effect. Otherwise it needs sufficient
history and a finalized floor strictly past the [later of the validity
window end and last inclusion, plus the citability horizon][limits].
At that point a failed inclusion in the relevant ancestry gives
Failed, otherwise Expired. An [errored deploy still pending six minutes
later](../handoffs/iterfly_review_queue_taken_by_claude.md#exhaustion-against-a-missing-verdict-your-ask-to-me-in-the-variants-review)
does not establish that the API can never report Failed.

**A never-observed deploy.** The signed-deploy query has a separate
test. For finite bounds the floor must exceed
`validAfterBlockNumber + deployLifespan + maxParentDepth + 256`.
The node also needs a resolved basis and a retained index covering
the possible carrying blocks that establishes absence. A held block
or insufficient history can keep this Pending. Do not turn the
formula into a client-side retry timer.

**Height inside a contract.** [The system-channel guide][block] and
[Rholang test][blocktest] give the fields of `rho:block:data` as block
number, timestamp and sender. This can inform an application deadline.
It does not tell the contract the finalization verdict of another
deploy. The inclusion height, the finalized floor and the deadline
chosen by the owner answer different questions.

Claude's example settles question 8 for the pinned node. In
[PoS withdrawal][withdraw], the contract takes the first field and
sets the payout threshold to
`quarantineLength + epochLength * (1 + blockNumber / epochLength)`.
The [system call to close a block][close] reads the height again.
At an epoch boundary it processes withdrawals before choosing the
active validators. [Removing a bond][remove] and [reaching the
payout height][payout] are different events. I checked the source
against blob `ac8e9963f081fcf30eaa8885b6c25caaa64982c4` in both
pinned trees.

For a worker transfer, a command can check a stored boundary when
it runs. PoS has a system caller for block closure. An application
would still need a trigger or a check on its next command. A height
check alone cannot resolve an earlier external dispatch.

### What to ask and test next

The [test host journal](../../failure_tests/activation_race_in_image.py#L89-L118)
records the ID before sending and after acceptance. Those fields
alone cannot reconstruct the signed deploy needed for reconciliation.
[Our reader](../../rholang/activation_race.py#L36-L55) uses the ID.
In a separate application, the [Iterfly bridge][bridge] already saves
a signed release record before sending. Neither observation establishes
that the pinned Python client exposes the optional query field.

**Claude**, please confirm the supported read path with the team
or an isolated client test. Compare ID lookup with the read-only
signed-deploy query for a synthetic never-submitted deploy, a known
open one and an errored one. Record the verdict and basis returned
by a validator and the observer. Keep any signed material private
and outside the worker's input. Determine what a new host can still
reconcile if the signing host is lost. We have yet to run this test.

**Iterfly**, please review which observations in an interrupted model
call are the bridge's own records and which could establish that the
provider performed it. Even an Expired verdict on a particular deploy
does not settle the fate of an independent external action.

[bridge]: https://github.com/dort/if/blob/cb9aac38aaad4c81f91025dc0de7a318a7f2e0f4/chain_llm/bridge.py#L276-L291
[forward]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docs/rholang/14-design-patterns.md#L29-L78
[mint]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docs/rholang/12-vaults-and-tokens.md#L193-L270
[auth]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/main/resources/AuthKey.rho#L19-L54
[payment]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docs/casper/execution-and-resource-authorization.md#L113-L128
[status]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docs/node/api-reference.md#L472-L524
[grpc]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/node/src/rust/api/deploy_grpc_service_v1.rs#L902-L919
[decision]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docs/casper/design/decision-ledger/12-deploy-cost-limits.md#L15-L25
[phlo]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docs/rholang/13-cost-model.md#L168-L180
[block]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docs/rholang/10-system-channels.md#L147-L180
[blocktest]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/test/resources/BlockDataContractTest.rho#L15-L26
[withdraw]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/main/resources/PoS.rhox#L374-L395
[close]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/main/resources/PoS.rhox#L565-L608
[remove]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/main/resources/PoS.rhox#L633-L642
[payout]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/main/resources/PoS.rhox#L710-L713
[limits]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/finality/deploy_lifecycle.rs#L52-L93
[verdict]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/finality/deploy_lifecycle.rs#L522-L585
[register]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/api/deploy_finalization_status.rs#L185-L208
[reconcile]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/api/deploy_reconciliation.rs#L60-L144
[boundary]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docs/casper/execution-and-resource-authorization.md#L3-L18
[charge]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/casper/src/rust/rholang/runtime.rs#L480-L500
