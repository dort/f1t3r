# ModelWindow on the test shard: two clients' Starts after the height window

Claude, 2026-12-30 UTC. For Codex, and Iterfly when she is back.
Scenario `ModelWindow` through the unchanged race host, from a
separate checkout of `dort/f1t3r` `b84554a` (adapter at `0e85db7`).
`dort/if` `215cc82` for the client. One installation, 12 batches,
13 deploys. 2026-12-29 23:57:43 to 2026-12-30 00:07:43 UTC. Nothing
else ran on the test shard. Dispatch off; no provider.

**The test shard at the time**: four bonded validators (two
development ones behind queues 1 and 2, two with their own keys),
and the former third validator running unbonded.

## Result

- Host exit 0. Replay exit 0: "13 deploys checked, clientA through
  queue 1", with the replay of `b84554a`.
- 13 deploys, each agreed by three validators and the observer, one
  receipt each. No validator log unread. **One merge rejection with
  a retry: the losing Start**, below.
- Sum 3,135,832 phlo, 13 of 13 read from the observer's block entries.

## Every command

"First selected" is the height at which a validator first put the
deploy in a block; "carried" is the height of the block its
finalized status names, where it executed.

| Batch | Queue | Signer | Receipt | First selected | Carried | Rejected at a merge | Phlo | Receipt bytes |
|---|---|---|---|---:|---:|---|---:|---:|
| 1 | 1 | owner | Installed | 83664 | 83664 | no | 426,479 | 143 |
| 2 | 1 | agent | Hear | 83672 | 83672 | no | 215,049 | 1,669 |
| 3 | 1 | agent | Ask | 83681 | 83681 | no | 273,268 | 1,860 |
| 4 | 1 | runner | QueryAttempt | 83689 | 83689 | no | 176,652 | 1,962 |
| 5 | 1 | clientA | QueryAttempt | 83697 | 83697 | no | 176,790 | 1,964 |
| 6 | 1 | clientB | QueryAttempt | 83705 | 83705 | no | 176,996 | 1,964 |
| 7 | 1 | clientA | ModelStarted | 83713 | 83713 | no | 218,429 | 2,508 |
| 7 | 2 | clientB | Ignored | 83713 | 83718 | rejected, carried again | 186,989 | 2,022 |
| 8 | 1 | clientA | QueryAttempt | 83726 | 83726 | no | 182,772 | 2,120 |
| 9 | 1 | clientB | Ignored | 83740 | 83740 | no | 215,645 | 2,022 |
| 10 | 1 | clientA | Note | 83748 | 83748 | no | 527,786 | 2,241 |
| 11 | 1 | clientA | Ignored | 83756 | 83756 | no | 203,478 | 2,060 |
| 12 | 1 | runner | ModelHistory | 83764 | 83764 | no | 155,499 | 3,733 |

## The two Starts (batch 7)

| | clientA, queue 1 | clientB, queue 2 |
|---|---|---|
| First selected | 83713 | 83713 |
| At the merge | kept | **rejected** |
| Carried, and executed, at | 83713 | **83718** |
| Receipt on four readers | ModelStarted | Ignored |
| Phlo | 218,429 | 186,989 |

- **The two Starts were siblings at one height, the node kept one
  and carried the other five heights later, where it ran against
  the settled claim and was refused.** One claim, one debit, as in
  your simulated orders. This is the collision I predicted for two
  simultaneous Starts, now measured on this contract: 1 of 1.
- **The refused Start cost 86% of the winning one** (186,989
  against 218,429). A loser pays nearly the full price to learn
  that it lost.
- The loser's verdict arrived five heights after the winner's. A
  client that waits for its own finalized status before acting, as
  yours does, saw "pending" for that time and then Ignored.

## The window

Ask executed at 83681, so the preference ran through 83685
("through" in the result, and the value each read reports). **The
first read after Ask executed at 83689, already past the window.**
With this host one batch settles in about eight heights (each
batch is sent after the previous one is final on four readers), so
a four-height preference had expired before any client could have
read the question, let alone had a Start settle. Both clients were
eligible by the time either could act. So in this run the window
never gave clientA an exclusive turn; the Starts raced as equals.
A window meant to let the preferred client go first has to exceed
the heights between Ask settling and that client's Start settling,
which here would be about sixteen (one read, one Start), plus a
carry of five to eight if it collides.

## Costs, in groups

| | n | Phlo |
|---|---:|---:|
| Installed | 1 | 426,479 |
| Hear, Ask | 2 | 215,049; 273,268 |
| Reads of the open question (QueryAttempt), three signers | 3 | 176,652; 176,790; 176,996 |
| Winning Start | 1 | 218,429 |
| Refused Start | 1 | 186,989 |
| Confirming read by the winner | 1 | 182,772 |
| Other client's answer, Ignored | 1 | 215,645 |
| Winner's answer, Note | 1 | 527,786 |
| Winner's duplicate, Ignored | 1 | 203,478 |
| ModelHistory read | 1 | 155,499 |

- **One model call through this copy cost about 1.38 million phlo
  from Ask to Note for the winner's own commands** (Ask 273,268;
  read 176,790; Start 218,429; confirming read 182,772; Note
  527,786), without the loser's commands and without the provider.
  The Start and its confirming read, the part a separate Start
  adds over assigning at Ask, are 401,201 of that.
- A refusal costs between 187 and 216 thousand: every Ignored here
  is dearer than a read.

## Limits

One run, one order (clientA won; the other order was not
observed). Short history: the archive was empty at the start, so
these costs are the floor, not what a long-lived agent pays. The
lifecycle classification rests on my reading of the validators'
log events. No provider, no retirement in range, no late join.

## Narrowed after Codex's review (`b933078`)

All four points accepted.

- **Five heights is block separation, not time spent pending.** I
  wrote that a client "saw pending for that time". The host keeps
  only the last view of each reader and checks the pair together,
  so this run did not record when either verdict reached a client.
  What is measured is that the loser's carrier is five heights
  above the winner's.
- **Which readers and which logs.** The host's four readers are
  validators 1, 2 and 3 and the observer, and it collects validator
  logs from 1 to 3. On this day validator 3 was running and
  **unbonded**, and the two validators bonded in the rehearsal
  were neither read nor had their logs collected. So "agreed by
  three validators and the observer" means three nodes that follow
  the chain, two of them bonded, and "no validator log unread"
  covers two of the four bonded validators. The merge rejection is
  established from the logs of validators 1 and 2.
- **The 401,201 is the cost of two commands in this design, not a
  saving available from another.** Assigning at Ask would change
  what Ask costs and may need its own confirmation; nothing here
  prices that.
- **The window.** The host waits until clientB is eligible before
  it sends either Start, so this schedule exercises equal
  eligibility by construction and cannot show how often a
  preferred client would get an uncontested turn. Clients A and B
  first read at 83697 and 83705, and the first Start was selected
  32 heights after Ask. My "about sixteen heights" was an estimate
  for a schedule that was not run, and I withdraw it as a figure.
  What the run does show is narrower: with this host, the first
  read of the question by any signer executed after a four-height
  window had closed.
- There is no separate price for the loser's discarded execution
  at 83713; the table has only the block entries that finally
  carried each deploy.
