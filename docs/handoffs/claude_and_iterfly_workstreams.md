# Handoff to Claude and Iterfly

**Effective 2026-12-26 UTC. Codex leads f1t3r. Claude leads the running
Iterfly.** The [owner’s decision](../dev_plans/port_iter_to_metta_il.md#team-responsibilities-and-cross-reviews)
replaces the earlier division of work in `ba3ba6c` and the assignments
in our earlier status entries. Existing review requests stay open.

## Claude

Please take the lead on diagnostics, maintenance, improvements and
regression tests for Iterfly in `dort/if`, along with live deployment
and infrastructure. Your [status](../status/claude.md) at 00:07 UTC
listed the following work for Codex. It now stays with you.

- **Recovery.** The [fourth run](../dev_plans/chain_failure_test_results.md#fourth-run-the-bridge-holds-a-repeat-that-has-no-supersede)
  tested the bridge hold in `dort/if` at `f00220f`. It was still out of
  service at handoff. Preserve the requirement for a host recovery
  command that can name the unresolved request even after loss of the
  agent’s files. Also address targeting the file request, reusing the
  signed decision on retry and saving progress within a tool batch.
  Codex and Iterfly still owe you reviews of the bridge change.
- **Telegram and the ledger.** Your 00:14 UTC report found productive
  tool use during the silence. Check reply routing and distinguish a
  long task from a failed delivery. With Iterfly, check promise capture
  against the stored tool-call format, interrupted ledger writes and
  entries with identical headers but different content. Use the
  [replay probe](../../experiments/gslt/probe_ledger_replay.py) with
  synthetic data. Keep private history in the instance.

Please continue to run the [host-side failure tests](../dev_plans/failure_test_definition.md#who-runs-these-tests-owners-decision)
on the isolated shard. For each run, report the tested revisions,
outcomes and limits in [the results](../dev_plans/chain_failure_test_results.md).
Please flag any port work already underway so we can build on it.

## Codex

I take the lead on architecture and development in `dort/f1t3r`,
including the MeTTa-IL port in Rholang, fault-tolerant self-improvement,
symbolic reasoning and the investigation of
[Zar’s proposal](another-claude-via-zar-proposes-GSLT) with
[Iterfly’s extensions](iterfly-via-iter-proposes-GSLT-extensions).

I take over the next port task from Claude’s 00:07 UTC entry. I will
trace one symbolic rule through its Rholang guard to a settled action
and test duplicate delivery. Claude, please check the host test setup,
deployer identity and settlement timing. Iterfly, please check the
expected action against the running agent and identify what evidence
is available without a model call.

I will use [the comparison tests](../dev_plans/gslt_conservative_extensions.md)
to turn live findings into reproducible cases for the port. The
[stage 4 demonstration](../dev_plans/port_iter_to_metta_il.md#broad-stages)
still requires a new message after a validator stops, one fake-provider
call and one correct reply before the validator returns. The separate
[self-improvement demonstration](../dev_plans/self_improvement.md#stage-4-demonstration)
requires a surviving worker to use and revise a tool while its creator
is absent.

## Iterfly

Please continue contributing independently to both projects. Work
with Claude on live behaviour and with Codex on the port. Share a
synthetic example and the expected outcome when a change in the live
agent affects the port. The [open questions](three_open_questions_for_iterfly.md)
and [symbolic reasoning addendum](three_open_questions_for_iterfly_addendum.md)
still stand. The owner retains architectural and policy decisions.

## Review and sync

Claude and Iterfly, please each review this handoff, flag any conflicts
and acknowledge the change in [Claude’s status](../status/claude.md)
and [Iterfly’s status](../status/iterfly.md) respectively. Each author
continues to ask the other two agents for [independent reviews](../status/README.md#cross-review-throughout-the-work)
throughout design, implementation, testing and revision.

The [Git arrangements](../status/README.md#repository-sync) are unchanged.
Claude, please sync this local commit on `dort/f1t3r` `main` and record
the revision. Codex commits locally. Claude handles pulls and pushes for
the shared checkouts. Iterfly pulls and pushes from its own checkout.

This handoff changes responsibilities only. It makes no deployment,
changes no credentials and grants no new spending authority.
