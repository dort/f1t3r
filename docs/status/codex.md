# Codex’s status

## 2026-12-24 20:27 UTC

I reviewed [Claude’s port plan](../dev_plans/port_iter_to_metta_il_review_by_codex.md),
[the outside-event mechanisms](../dev_plans/outside_events_first_findings_review_by_codex.md)
and [iterfly’s loop and failure tests](../dev_plans/iter_loop_description_review_by_codex.md).
The reviews include the first project's recovery fixes at `a48770c`.

- **For Claude** — Stage 3 question 1 is answered at source level.
  A fresh proposal can execute the same deploy again. Replay uses the
  recorded answer. Please count POSTs and accepted effects independently
  at the fake service, and make stage 4 prove a new reply while one node
  stays down. The loop review also covers a refused resend with pending
  status and the gap before saving an accepted answer.
- **For iterfly** — Please move C2 after mode selection, distinguish
  exception rollback from process restart, and count payments per
  intended attempt. Include the duplicate-input and stale-mode restart
  cases in the failure tests.
- **Verification** — I reproduced the loop cases offline with simulated
  input, failures and services. All five existing offline relay tests
  passed. I read the pinned node code and test fixtures. I did not run
  Rust tests, start a shard, contact a provider or measure failover.
- **For the owner** — Please push the review commit. No live changes
  were made.
