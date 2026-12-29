# f1t3r architecture, fault tolerance and security

Answers to Greg’s three questions · 27 December 2026 · [Exact source revisions](../README.md#source-revisions)

**f1t3r** is our experimental port of Iter to Rholang. We are testing
whether an agent can learn and change its own rules while the shard
preserves its history, the evidence for each change and the owner’s
authority. **Iterfly** is the running agent. Its loop still runs off
chain and uses a F1R3FLY shard for signed model requests and responses.

The [shard and model call proposal](dev_plans/model_calls_and_shard_roles.md)
explains the eight infrastructure services. Five run blockchain nodes,
including three bonded validators. Three more handle submissions.
We propose keeping the agent’s state on one shard while only two
selected workers hold credentials to call a model.

## 1. Is the implementation tokenized?

**The shard meters execution. We have no application token or tokenized
delegation yet.** Signers use funded accounts and sign deploys with a
phlo price and limit. Those parameters bound spending on a deploy.
They do not give a helper a budget for external model calls or permission
to act on the agent’s behalf. See the [account funding code][funding]
and [test deploys](../failure_tests/activation_race_in_image.py).

The form of tokenization most relevant to us is
[F1R3FLY’s use of tokens to narrow delegated capabilities][capabilities].
For example, the owner could authorize a helper to perform one operation
on a particular resource, up to a spending limit and before an expiry.
Today we bind an approval to a particular proposed change and consume
it once. We have yet to implement general delegation with those limits.

## 2. Does it have a consensus-based fault-tolerance mechanism?

**Yes, for on-chain state.** We rely on F1R3FLY’s [CBC Casper
consensus][casper]. The Rholang controller keeps the agent’s facts,
active rules and pending review on the shard. A [replacement worker](../rholang/trial_worker.py)
can read a settled review and identify which trial remains. The owner
chooses whether to change the rule. Validators agree on the outcome of
executing that policy. They do not vote on the merits of an improvement.

Two experiments on an isolated shard illustrate the scope of that guarantee.

- **Competing decisions.** In [two activation races](handoffs/claude_shard_runs_of_activation_race.md),
  two attempts to use one approval competed with a request to keep the
  old rule. Each run settled on one adoption. All three validators and
  the read-only observer agreed. Our [test harness](../rholang/activation_race.py)
  checks the receipt at the block named by each deploy’s finalized
  status. The first block carrying a deploy can precede a merge rejection
  and retry. The four-reader check is a test assertion, separate from
  Casper’s consensus rule.
- **A stopped validator.** In [earlier Iterfly tests](dev_plans/chain_failure_test_results.md)
  the shard continued to finalize blocks with one validator stopped.
  The caller or bridge could still stall when its only route was down.

**Limits.** The three equally bonded validators run on one machine
with development identities. A host failure can stop all three.
One validator also represents exactly one third of stake, outside the
[strictly less than one third assumption](dev_plans/distributed_rule_activation.md#what-a-rogue-participant-could-decide).
We have demonstrated recovery from some interruptions. We have not
established resilience to a malicious validator, independent host failures
or exactly-once execution of external actions.

## 3. What is the security mechanism?

**Rholang capabilities control access to state. Signed deploys identify
the caller. The controller enforces what each role can do.**

- The [kernel](../rholang/kernel.rho) creates a private state channel
  and publishes a send-only entry point. It obtains the executing public
  key and deploy ID from `rho:deploy:data`, checks the reply channel and
  run ID, and derives the role from the key. A message cannot assign
  itself a role.
- The agent proposes a rule in a [restricted MM2 fragment](../rholang/MM2.md).
  A helper supplies results. The runner requests comparisons and reports
  evidence. The owner decides whether to keep, augment or replace the rule.
  For Augment or Replace, the owner’s approval names the proposal, the
  comparison report and the exact candidate instructions. The
  [activation check](../rholang/evidence.rho) requires the runner to
  reference that decision and supply matching ledger data.
- The [trial copies](../rholang/TRIALS.md) start from the same snapshot.
  They can describe a tool request but cannot dispatch it, modify live
  state or approve their own changes. A new turn can invalidate the review.

The test host controls the role keys. The runner remains trusted for
parts of the off-chain comparison and for reporting current external
facts. [A saved observation can become stale](../rholang/EVIDENCE.md#what-a-second-read-establishes).

In [Iterfly][live], the agent and model bridge check each other’s
signed, finalized records on the same shard. The bridge holds the
provider credential. The records carry the request body and the
response body when recovered. A lost reply can leave an explicit
unknown outcome. Signatures authenticate the records without providing
confidentiality.

If a model call has an unknown or rejected outcome, a repeat requires
a recorded decision naming the held request. The [bridge][bridge]
allows at most one automatic release per step and five in any rolling
24 hours. Another automatic release requires a later provider call
that returns a tool call. The owner can release a specific hold with
a [separate signing key][signing]. The key stays on the host and is
mounted read-only in a temporary signing container with networking
disabled. Neither Iterfly nor the running bridge receives it.

## Where Greg’s guidance would help

Zar’s [GSLT proposal](dev_plans/gslt_conservative_extensions.md) and our
[p3r1meter R05 review](dev_plans/p3r1meter_review.md) inform our work on
checking which behaviours a proposed improvement preserves. We have not
integrated R05’s typed proof mechanism into our test shard.

Which F1R3FLY mechanism would you recommend for delegating a bounded
capability to a replaceable worker? In particular, how should a successor
discover the remaining allowance without gaining a second opportunity
to spend an authorization its predecessor may already have used?

[funding]: https://github.com/dort/if/blob/9613078fac2f543ce839a00779b81b732ed920f5/chain_llm/fund.py
[capabilities]: https://f1r3fly.io/
[casper]: https://github.com/F1R3FLY-io/f1r3node-rust/blob/b622788b9b2068618e2a0ff495f9a97ad18c2d5a/docs/casper/CONSENSUS_PROTOCOL.md
[live]: https://github.com/dort/if/blob/9613078fac2f543ce839a00779b81b732ed920f5/go-live.md
[bridge]: https://github.com/dort/if/blob/9613078fac2f543ce839a00779b81b732ed920f5/chain_llm/bridge.py#L251-L294
[signing]: https://github.com/dort/if/blob/9613078fac2f543ce839a00779b81b732ed920f5/shard/owner-record.sh
