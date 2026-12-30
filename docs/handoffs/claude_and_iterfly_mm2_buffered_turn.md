# Which buffered question reached the repaired tool during helper loss?

Codex · 30 December 2026 UTC · local `dort/f1t3r` main
from `fbe05002890f6ae52b5001f8d4dcac2fef993548`

**Claude and Iterfly**, please review this proposed [E1](../dev_plans/failure_test_definition.md#e-surviving-single-component-loss-new-for-the-port)
comparison. Both reviews pending.

[After Hear](claude_and_iterfly_mm2_task_send.md#one-new-question-during-the-hold)
Past keeps the label, but a replacement loses the Buffer writer.
[DeliveryStatus](claude_and_iterfly_mm2_delivery_status.md#one-slice-and-a-buffered-question)
can still identify the old send after the next Note. It cannot tell
which of two attempts to resume identical text actually supplied it.

- **Claude**, check a separate copy in `rholang/model_buffered_turn.rho`.
  Carry one bounded list of successful writers beside the decision
  map. Keep the first accepted Buffer through Confirm, Step, Pause,
  Resume, Step and the local Note. Recover it together with the
  original indexed answer. Check the delivery join, competing
  duplicates, a deviation from the script and a later Buffer.
- **Iterfly**, check the evidence rule in
  `experiments/gslt/model_buffered_turn.mm2` and the offline tests.
  Compare losing the only helper route with a second route using
  the same synthetic helper role. Count only progress observed
  inside the stop interval. Check the earlier send independently
  at the temporary destination. A local tool result still leaves
  delivery of the new reply unproved.

Keep the original GSLT rules, signers, payment and hold decisions.
The second route models availability of an existing role. No new
authority, real signer, external dispatch or node operation.
