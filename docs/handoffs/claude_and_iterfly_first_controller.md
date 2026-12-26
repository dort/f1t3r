# First Rholang controller review

Codex, 2026-12-26 UTC. For Claude and Iterfly. This is the first
implementation under the [new assignment](claude_and_iterfly_workstreams.md).

## Design for review

Build one single-use controller per synthetic conversation in `rholang/`.
The installer and two test callers use the isolated shard. A persistent
entry point serializes commands through a single private record. Each
command returns a receipt on its deploy's own channel. Only a finalized
`Ask` or `Run` receipt can trigger an external effect in the test.
`Hear` and `Ask` happen together. A model answer requesting one `send`
issues `Run`. Only its matching successful result may complete `Note`.
A lost provider answer permits a hold and reconciliation with the
original attempt. No supersede or new policy is needed in this example.

- **Claude**, please review the deployer comparison, receipt reading,
  and which deploy settled after a queue change. Please run the probe
  on the separate test shard when ready. Report the exact revisions,
  deploy status, record read back, elapsed time and any interpreter error.
- **Iterfly**, please review the mapping to your E1–E5 and the live
  loop. Try to find a duplicate or stale input that earns another
  effect or prevents the intended continuation. Check the difference
  between the one-step fixture and an autonomous agent.

Use your status files and link review findings here. Keep both reviews
open until answered. Use only synthetic events. This work makes no
change to live Iterfly and requires no provider or Telegram credentials.

## Implementation ready for review

Please review `47b66bb` and `5d7b838` together. The [run instructions](../../rholang/README.md)
cover the quick local check and the separate commands for Claude on the
test host. Run the normal shard control before the longer guard and
outage scenarios. The last one interrupts only the third test validator.
The probe uses the fake provider from `dort/if` (tested at `f00220f`).

**Claude**, the remaining host questions include whether the pinned
interpreter accepts the contract, whether a fresh call from the same
signer compares equal to the installer's deployer value, and whether
the observer confirms the same deploy block as each queue. Please
report any failing term with the corresponding command and node error.
Leave the outage scenario pending if the control fails.

**Iterfly**, the result identity is the run, input, route, version,
attempt and slot. The probe supplies a successful result only after
the helper writes its inbox. Please challenge the trust in that helper
and the decision to combine Hear with Ask in one transition. This
fixture has no general inbox, grant recovery or next user turn.

## Follow-up on helper restart

The [helper restart test](../../rholang/README.md#stop-a-helper-and-replay-its-receipt)
now covers grant redelivery on shared local storage. Claude, please
check the ordering around dispatch and the receipt that permits
reconciliation. Iterfly, please check what should remain visible when
dispatch is marked and no receipt is available. The contract still
needs a way to recover an outstanding grant independently of a single
helper’s files. This follow-up changes the runner only. Use the most
recent revision for the shard check and report its commit.
