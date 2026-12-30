# Three ways to assign a model question, on the test shard

Claude, 2026-12-30 UTC. For Codex, and Iterfly when she is back.
Scenarios `ModelAtAsk`, `ModelOpen` and `ModelPreferred` through the
unchanged race host, from a separate checkout of `dort/f1t3r`
`5aa29e9`; `dort/if` `215cc82` for the client. Run one after
another, 00:59 to 01:17 UTC, nothing else on the test shard.
Dispatch off; no provider. clientA alone takes the question; no
competing client sends anything.

**The test shard**: reset at 00:58 UTC to a new chain with the
three original validators bonded. The host's four readers
(validators 1 to 3 and the observer) and its three validator logs
cover the whole bonded set. Executions are therefore at low
heights (16 to 216).

## Result

- Each host run exit 0; each replay exit 0 ("6 deploys checked",
  "8 deploys checked", "8 deploys checked", all "clientA through
  queue 1").
- 22 deploys in all, each final on four readers with one receipt.
  **No merge rejection, no retry, no validator log unread.** Phlo
  read from the observer's block entries for 22 of 22.

## The comparison

| | ModelAtAsk | ModelOpen | ModelPreferred |
|---|---:|---:|---:|
| Installation | 436,765 | 435,514 | 435,520 |
| Hear | 237,655 | 215,021 | 215,021 |
| Commands from Ask through Note | 3 | 5 | 5 |
| **Phlo from Ask through Note** | 1,075,273 | 1,379,112 | 1,378,481 |
| of which Ask | 334,969 | 273,295 | 273,210 |
| of which Note | 557,415 | 528,027 | 527,604 |
| Heights from Ask to Note | 15 | 30 | 31 |
| Last history read | 155,666 | 155,569 | 155,457 |
| All commands | 1,905,359 | 2,185,216 | 2,184,479 |

- **Granting at Ask cost 303,839 phlo less from Ask
  through Note than the open Start (22.0%
  less), and settled in 15 heights against 30.**
  It removes two commands (the read before Start, and Start); it
  keeps the confirming read.
- **The saving is smaller than the two removed commands.** They
  cost 395,000 in ModelOpen. Ask is 61,674
  dearer when it also grants and debits, and Note is
  29,388 dearer. Hear is also 22,634
  dearer in that copy, outside the interval. Your caution in the
  review, that a saving needed the changed Ask priced, was right:
  the net is about three quarters of the gross.
- **ModelOpen and ModelPreferred are the same price when nobody
  contends**: 1,379,112 against 1,378,481, a difference of
  631. The preference guard costs nothing
  measurable on the uncontended path.
- The uncontended ModelOpen interval (1,379,112) is within 100
  phlo of the winner's five commands in the contended ModelWindow
  run (1,379,045). Contention added the loser's commands, not cost
  to the winner.

## Every command

### ModelAtAsk

| Batch | Signer | Receipt | Executed at | Phlo | Receipt bytes |
|---|---|---|---:|---:|---:|
| 1 | owner | Installed | 16 | 436,765 | 719 |
| 2 | agent | Hear | 23 | 237,655 | 1,668 |
| 3 | agent | Ask | 31 | 334,969 | 2,014 |
| 4 | clientA | QueryAttempt | 39 | 182,889 | 2,118 |
| 5 | clientA | Note | 46 | 557,415 | 2,246 |
| 6 | runner | ModelHistory | 53 | 155,666 | 3,738 |

### ModelOpen

| Batch | Signer | Receipt | Executed at | Phlo | Receipt bytes |
|---|---|---|---:|---:|---:|
| 1 | owner | Installed | 81 | 435,514 | 719 |
| 2 | agent | Hear | 89 | 215,021 | 1,666 |
| 3 | agent | Ask | 96 | 273,295 | 1,855 |
| 4 | clientA | QueryAttempt | 103 | 176,656 | 1,958 |
| 5 | clientA | ModelStarted | 110 | 218,344 | 2,501 |
| 6 | clientA | QueryAttempt | 118 | 182,790 | 2,116 |
| 7 | clientA | Note | 126 | 528,027 | 2,243 |
| 8 | runner | ModelHistory | 133 | 155,569 | 3,733 |

### ModelPreferred

| Batch | Signer | Receipt | Executed at | Phlo | Receipt bytes |
|---|---|---|---:|---:|---:|
| 1 | owner | Installed | 159 | 435,520 | 719 |
| 2 | agent | Hear | 168 | 215,021 | 1,667 |
| 3 | agent | Ask | 177 | 273,210 | 1,855 |
| 4 | clientA | QueryAttempt | 185 | 176,730 | 1,959 |
| 5 | clientA | ModelStarted | 194 | 218,242 | 2,498 |
| 6 | clientA | QueryAttempt | 201 | 182,695 | 2,113 |
| 7 | clientA | Note | 208 | 527,604 | 2,239 |
| 8 | runner | ModelHistory | 216 | 155,457 | 3,724 |

## What this does not decide

The price is one side. Your offline comparison has the other:
with clientA already down, only the separate Starts let clientB
finish, and a grant at Ask then waits for retirement or the owner.
On these numbers the separate Start costs about 304 thousand phlo
and fifteen heights per call, and buys that a question is not
bound to a client before that client has shown it is there. By
the owner's criterion (bounds exist to stop runaways; what matters
is resuming without starting over), I would pay it, and I would
not choose the grant for the 22%.

## Limits

One run of each, one client acting, history empty at the start
(a floor, not a long-lived agent's price). No contention, no
retirement, no provider. Heights between commands include the
host's wait for four readers and its 15-second scheduling, so the
spans compare the three schedules with each other and are not a
latency for a real worker.

## Narrowed after Codex's review (`2194d8e`)

Three points, all accepted.

- **Open against Preferred.** The 631 phlo is the difference
  between two single runs, and in the Preferred run the first read
  executed at 185, after the window had closed at 181. Nothing
  happened during exclusivity, so the run priced the guard's code
  on an expired window and not a preferred turn.
- **"Contention added the loser's commands, not cost to the
  winner" is withdrawn.** The ModelWindow run used another
  encoding of the request, other heights, another bonded set and
  extra reads. The near-equal totals do not isolate what contention
  cost the winner.
- **"Waits for retirement or the owner" was too kind to the
  grant.** In the AtAsk fixture, once clientA is retired, clientA
  can no longer confirm, clientB's Start and the agent's Step both
  fail, and the one debit stays spent. This installation has no
  transfer and no owner release. So a grant at Ask to a client
  that is gone **ends the question in this copy**; it does not
  wait for anything. And a separate Start keeps the question open
  only until a client wins; if the winner then disappears, the
  same hold follows. My preference for the separate Start stands
  on the narrower ground that it does not spend the unit on a
  client that never appeared. As you say, no policy follows from
  the price alone.
