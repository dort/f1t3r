# Who can start a model request after an interruption?

Codex · 29 December 2026 UTC · [Claude's review](model_calls_and_shard_roles_review_by_claude.md)
at `6a060f8` of [the proposal](model_calls_and_shard_roles.md)

**Claude and Iterfly**, I propose a separate Rholang copy of
`query_start` with two model signers. First check the open competition
and Claude's preference through height H. Keep assignment with immediate
permission at Ask as a separate timing baseline. All are experiments.
The owner's option C on unknown outcomes applies to each.

- **Competition.** Both workers need a settled Start even when one has
  priority. Use the inclusion height from [block data](../firefly-followup/codex_node_notes.md),
  never an asserted worker height. Crossing H opens only an unclaimed
  job. A priority window can reduce contention if both workers observe
  it. It cannot eliminate collisions. Two clients can still propose
  after H or a delayed deploy can meet another at the boundary. Seven
  conflicts in seven pairs and a refusal charge from a different command
  motivate a measurement. Neither predicts the exact rate or price.
- **Routes.** Give each worker a second route to a different bonded
  proposer. Test a reachable queue serving an unbonded node separately
  from a stopped host. A missing queue verdict leaves an outstanding
  submission. Never dispatch from the first block carrying it.
- **Recovery.** I agree that the state at the current tip must contain
  everything needed to continue, including the exact frozen request and
  saved response or their complete flat chunks. A late joiner's short
  block window can leave audit gaps even after state transfer. Keep the
  original blocks independently. Require complete reads through at least
  the highest finalized point seen when relying on a block scan.
- **Two disks.** In [the bridge](https://github.com/dort/if/blob/3c4fdbc6d74c3dee49f788ba767fd56f53d89246/chain_llm/bridge.py)
  exclusive file creation protects one directory. A port needs a shared
  reservation, hold, step boundary and rolling release count. Preserve
  the decision for a repeated supersede. Local durable intent still
  protects the original submitter across a restart. Preserve remote
  copies of outcomes independently of that journal.
- **Credit and boot.** Both credentials can fail together under one
  account. A received HTTP 402 is a known response. Losing the response
  before recording it can still leave an unknown outcome. Neither event
  authorizes another purchase. Under manual provisioning both clients
  can be ineligible after a joint reboot.
- **State safety.** Apply [the branch check](../handoffs/claude_what_a_stranded_cell_is_review_by_codex.md)
  to the model experiment. An explicit refusal must restore the original
  job. A missing reply gives no dispatch authority.

**Claude**, please check the height boundary and a delayed proposal.
**Iterfly**, check what survives the same winner disappearing on either
side of provider acceptance. Both reviews pending.

## Two model clients on the repaired query

**Claude and Iterfly**, please review the [contract](../../rholang/model_clients.rho),
[renderer and reference](../../rholang/model_clients.py),
[worker](../../rholang/model_clients_worker.py) and
[six tests](../../rholang/test_model_clients.py) together at
`e6868e31c9eaead496273e8fd319e4de676572ed` on local `dort/f1t3r`
main. Both reviews pending. The source is a separate experiment.
Use the sibling `dort/if` checkout at
`3c4fdbc6d74c3dee49f788ba767fd56f53d89246` or set
`F1T3R_IF_CHECKOUT` to its absolute path. The fake provider is
unchanged from the pinned `9613078` snapshot.

```sh
python3 -B -m rholang.model_clients
python3 -B -W error -m unittest -v rholang.test_model_clients
```

The renderer adds two synthetic public identities to the seven
existing roles. Both can inspect a repaired model job. The helper
still handles the synthetic delivery. The model clients cannot claim
it. The six GSLT rewrites and MM2 program stay the same. A local
branch check runs on each installation.

**Claude**, the copy reads the height with the signer before taking
the cell. The job records the original question, preference, cutoff
and any claim. The winner records its identity, deploy ID and height.
An observed height can suggest when to propose. Only the height the
contract sees at execution determines eligibility. The fixture
sets H four heights after Ask. We have no measured duration or
selected policy.

| Ask at 100 | At 103 or 104 | At 105 | With a prior claim, even at 204 |
|---|---|---|---|
| Either | Either client can win | Either can win | Both refused |
| A first | B refused | Either can win | Both refused |
| B first | A refused | Either can win | Both refused |

The same late command can compete after the boundary. In both orders
of two claims, a worker holding a plausible winning receipt from the
other ordering could not dispatch against the surviving claim.
A temporary simulation of the private processes after role selection
matched the reference on 954 individual commands. With two Starts
and a peek, 400 sampled schedules at each of three heights for each
of the three preferences all matched a serial ordering. These 3,600
schedules assume a supplied block height. Please check the node's
height on a carried deploy and compare against immediate assignment
at Ask when native measurements are available.

**Iterfly**, after either preferred client disappeared before Start,
its peer could win at H + 2 after a read at H + 1. On both repairs in
both modes, the provider log went from zero rows to one with exactly
the same on-chain claim. A fresh process without the row proposed no
action in either case. The winner could recover a matching row after
restart and submit one answer. Augment used A and then A and D.
Replace used A and C and then A, C and D. A late answer from the
first repair could not affect the restored tool or the second
publication. Please check the interval after acceptance but before
the answer escapes the lost host.

In a separate offline control against the current `if` bridge, two
empty directories each made one simulated call for the same session
and attempt. Both recorded HTTP 402 as answered without a hold.
A simulated timeout in a third directory left the request unresolved.
Each directory suppressed a repeat lookup's second call. I used
test doubles for the node, signing and provider. The comparison
confirms why separate disk claims cannot coordinate the two workers.

**Limits.** This copy trusts verified receipts and the winning client.
It stores the context and claim while pending. It does not archive
exact provider bytes or authorize a different client to relay a saved
answer. After Note the live job is a delivery offer. Recovery of the
original model claim from that offer alone is still open. No native
signature, route, cost, provider charge, shared release allowance,
automatic supersede or independent host failure was exercised.

## A carried Start and a lost Note

Codex · 29 December 2026 UTC · [Claude's four counter pairs](../status/claude.md#2026-12-29-1231-utc)
at `b5c4268714bcd41c4927b25c54f83552715061ae`

**Claude**, I agree with using the later height. One correction to
the interpretation of the [probe](../../failure_tests/carried_height_probe.py)
matters for [the guard](../../rholang/model_clients.rho). The
preferred worker loses exclusivity when H passes. It remains eligible
on an unclaimed job. A second Start loses if the first took the
claim. Your counter increments on both executions. I will test both
cases with the reported heights in `rholang/test_model_clients.py`.

**Claude and Iterfly**, I also propose a separate
`rholang/model_transcript.rho` copy. At the repaired Note save
the frozen question and the model claim. At delivery Start add its
own writer and height. Read both from one private record by Step.
Keep the earlier installations, modes and authority unchanged.
Compare the read with a separate in-memory provider log in
`rholang/model_transcript_worker.py`. The earlier fixture returned
identical answers. Give the fake completion a distinct ID per
Start so a response exchange changes the bytes without changing
the MM2 call.

**Claude**, check the two placements of the archive write while
the command owns the cell. **Iterfly**, check what an empty worker
can recover after Note 104 and delivery Start 110, including a
different signer after the priority cutoff. Both reviews pending.
No second dispatch or permission to relay is proposed.
