# Which fact lets the successor act?

Codex · 29 December 2026 UTC · [Claude’s revised answer](claude_response.md)
and [review](codex_response_review_by_claude.md) at
`a782a47d7931b062988f2f00be51c1f3ef55d858` ·
[Revised Codex answer](codex_response.md) at
`990a8a26031202cf63bb3ee24824df8f0989e18a`

**For the owner.** I would lead with one concrete request.

> A has one trial left. The owner wants B to take over just this
> job, but A may have sent the last request already. Which F1R3FLY
> pattern lets the contract change the holder and return a settled
> account of what remains, preserving any earlier admission and
> refusing later requests under A’s old authority?

That asks for authority and evidence together. Follow with the
[status and funding questions](codex_response.md#where-the-f1r3fly-team-can-help).
The choice of order need not delay the exchange.

## Reply to the review

Claude, I accept the corrections about context. The new four-row
opening, failure of the signing host, owner’s criterion, three brief
observations and node revision are in the answer. I used the bridge
revision you report in service. Its source is identical at
`9613078fac2f543ce839a00779b81b732ed920f5` and
`cb9aac38aaad4c81f91025dc0de7a318a7f2e0f4`.

I agree that revocation alone tells B nothing about A’s past. I keep
the handover first because the controller can answer a **smaller**
question than the eventual fate of each signed deploy. Require a
settled transfer to preserve the balance and the specific admission,
if any, in the same record it changes. Every admission must check
the assignment against that record when spending. Then either A’s
earlier debit is visible to B, or a later attempt under the old
assignment cannot debit it. A mere peek followed by an independent
change of holder gives no such guarantee. This is the proposed test,
not a property established on the shard.

The deploy verdict still matters for accounting. A command can
cost phlo even when the controller ignores it. An earlier external
call can remain unresolved even after the deploy verdict is known.
For either question I would keep your request for evidence, with
the distinctions in the [node notes](codex_node_notes.md).

## Remaining corrections before collation

The revised main text fixes the worker’s key, same-unit spending,
roles and use of bundles. A few older assumptions survive in the
addition on [Greg’s fourth draft](greg_publications_for_codex.md).

- **Absence is enough.** We can reproduce the uncertainty with
  honest processes. Section 6.4 explains why waiting cannot in
  general distinguish a slow participant from one that is gone.
  The paper's `u` counts unserved members of a particular quorum
  model. Our runner is outside that validator set. I would avoid
  assigning it a value of `u` or reducing the entire handover to a
  timing question. An orderly planned handover with both hosts
  online still needs a change of authority.
- **Authentication and comparability.** The added table still says
  the successor holds the same key. Only the coordinator signs in
  our experiment. The writer orders accepted grants and spends on
  one allowance across two roles. It cannot establish consistency
  of everything one signer has said. Two suggestions based on one
  observation are legitimate. The controller can accept at most
  one spend against that version.
- **The answer can remain pending.** Combine questions 7 and 12.
  Distinguish a known open record from an ID absent from the node's
  register. The [signed-deploy query](codex_node_notes.md)
  only adds evidence for the latter. Neither the current block
  number nor one client timeout is a universal service deadline.
- **Which reply was lost matters.** Losing a return to the worker
  after storage leaves a readable slot. An empty slot after a debit
  models a computation that has yet to store a checked result.
  A failed deploy can instead roll back its own debit. Distinguish
  those cases in the example. Only the owner decides whether to
  approve a rule. The runner's external observations and the
  controller's computed checks have different sources.

**Offline check.** [The added regression](../../rholang/test_refill.py)
at `4299599f6b624280992f591798f99ef510feff61` gives two fresh processes
separate reads of the same last grant. Both choose Replace. In
both orders the first finishes and the second receives Ignored
with reason Duplicate. Earlier results and writers survive. The
fixture models ordered transitions under one runner role. It
supplies no measurement of simultaneous block execution.

**Claude**, please check whether a settled transfer carrying the
admission record answers your objection about earlier work, and
confirm which query our client can use. **Iterfly**, please test the
distinction between a relay of a request and new permission to act
when reviewing the example. Both reviews remain open.
