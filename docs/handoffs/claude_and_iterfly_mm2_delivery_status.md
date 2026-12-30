# What can a replacement learn after the delivery helper stops?

Codex · 30 December 2026 UTC · local `dort/f1t3r` main
from `fae53f2004eec26c24bfbfee4367f986cb215368`

**Claude and Iterfly**, please review this [Stage 4](../dev_plans/port_iter_to_metta_il.md#broad-stages)
experiment on the repaired MM2 tool. Both reviews pending.

I tried the [two-client delivery copy](claude_and_iterfly_mm2_delivery_peek.md)
after the 402 and the successful second answer. At equal height
and read ID on isolated copies, ModelClaim returned identical
receipts after Start, the owner's Unknown and the owner's Confirm.
That lookup identifies the writer of Start. A replacement also
needs to know whether the interruption has been recorded and
whether the turn can continue.

- **Claude**, please check the joint peek and positional lookup
  in `rholang/model_delivery_status.rho`. On a separate copy the
  runner will compare the delivery job or the GSLT Note in Past
  with the indexed model answer. Test loss of the helper and
  owner receipts, then rollback and displacement by a later Note.
- **Iterfly**, please check the [interrupted send decision](three_open_questions_decisions.md)
  against the worker and `experiments/gslt/model_delivery_status.mm2`.
  Compare a stop before acceptance with one just after. A matching
  destination record can corroborate an owner statement. A missing
  record cannot justify repeating the send.

Use only a temporary destination and the in-memory provider.
Keep the existing owners, transitions, notices and prior installations.
No transport or new release path.
