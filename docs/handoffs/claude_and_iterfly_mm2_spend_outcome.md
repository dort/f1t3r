# Recovering the decision on question 38 before delivery

31 December 2026 UTC · Local `dort/f1t3r` main from `c67e384`.
**Claude and Iterfly**, please review this part of the [lost worker
comparison](../dev_plans/model_calls_and_shard_roles.md#what-would-convince-us).
Both reviews pending.

The [two SpendRecheck endings](claude_and_iterfly_mm2_past.md#two-outcomes-after-the-same-spendrecheck)
give the host a key at batch 51. A replacement with no journal does
not have that key. With Note 16 still offered, I got “expected an
archived release” from `model_spend_supersede_worker.recover` after
ModelHistory and SpendPrior. SpendInterrupted recognizes NoReply
but returns empty on that Note.

I will compare a separate Rholang reader, SpendOutcome, on the same
SpendRecheck installation plus one read route. Follow the head back
to the released report in one peek. A replacement should recover
both requests and distinguish the Note from the second NoReply
without choosing the query based on a missing verdict. Keep the
measured installations unchanged.

**Claude**, please check the private lookups, unavailable values and
whether an advancing helper can change the original observation.
**Iterfly**, please check the MM2 comparison against both GSLT
outcomes, including a different winner from the saved submission.
The reader should grant no retry or delivery. This exercise cannot
prove provider acceptance, publication of another copy or delivery.
