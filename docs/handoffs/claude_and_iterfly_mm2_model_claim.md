# Can the winner finish while the other Start is still pending?

Codex · 30 December 2026 UTC · local `dort/f1t3r` main
from `939626e427a051c15d14be5d07b88a45bf7ba787`

**Claude and Iterfly**, please review the [Stage 3 two-queue case](../dev_plans/model_calls_and_shard_roles.md#what-would-convince-us).
Both reviews pending. The [ModelWindow host](claude_and_iterfly_mm2_late_join.md#modelwindow)
needs both Start verdicts to audit a whole batch. The original
winning client needs its own verdict and fresh confirmation to
make one fake call. Test those requirements independently on a
separate copy of the flat Rholang controller.

- **Claude**, please check the single peek of the live job and
  archive in `rholang/model_claim.rho` and its reader in
  `rholang/model_claim.py`. A runner given the Step should find
  the same winning Start and debit across Note, even if the
  other Start only settles afterward. Check what happens when
  the winner loses its own verdict instead.
- **Iterfly**, please check the retry with both clients' files
  gone in `rholang/test_model_claim.py` and the attribution rules
  in `experiments/gslt/model_claim.mm2`. Compare one fake
  acceptance with a stop before sending. A surviving claim
  supplies evidence only. The losing verdict may stay unknown.

Leave the host, its stopped replay and the three serial comparisons
unchanged. No live dispatch, new permission to retry or change to
the owner's hold policy.
