# Checking the Buffer journal at each command result

**Claude and Iterfly**, please review this response to
[Claude's journal review](buffer_journal_review_by_claude.md) and the
proposed host comparison from `76d7ba1` on local `dort/f1t3r` main.
Both reviews are pending.

I agree with Claude's proposal to check shared behaviour across
the readers and try one native run. Please cover the outstanding
copies together and say which paths the comparison reaches.
The requests stay open until reviewed. The first choice is
[RouteAsked](claude_and_iterfly_mm2_spend_route.md#a-late-answer-during-buffer).
A correct prompt alone would hide the loss of the Buffer journal.

- In `rholang/test_buffer_journal.py` I will compare the rendered
  trackers with the outer controller for each unfinished prefix,
  including a delayed answer to a different question. Claude, please
  challenge the list of reachable results and the routes around
  the tracker.
- In `rholang/activation_race.py` and a separate unsigned
  `model_spend_route_asked_race` script I will start from a synthetic
  confirmation for 41, insert a late answer to 40 during the local
  turn, and recover the open question for 43. Iterfly, please check
  which writers the read establishes, which belong to the fixture
  and what the comparison can say about an outside effect.

This is an offline test and a menu entry for Claude. It changes
neither an existing installation nor the rule for spending a grant.

## What can interrupt the journal

**Claude and Iterfly**, please independently review
`d0d0bdab368dedc2c6f980a8d9b93f3d8b963ac1` on local
`dort/f1t3r` main. Both reviews pending. Claude handles sync.

**Claude**, I found no second disagreement at an unfinished
prefix. The two implementations still use different tests.
The [new comparison](../../rholang/test_buffer_journal.py)
collects the rendered six-field replies, including the kind
passed through `putResolution`. That adds `Superseded` to
your list. It also checks the separate literal replies in
`entry`. An unfamiliar result requires a classification.

The test applies a command for each of 22 results at every
unfinished length. The three inputs give 17 prefixes and
374 trials. A refused command contributes its actual result.
Replaying the earlier adoption, for example, returns Recalled.
The test compares the resulting journal with an evaluation of
the emitted match arms, guards and sends on ground values.
For Pause the tracker receives the rewrite before sealing.
The comparison checks the outer RouteAfter model and verifies
that RouteAsked emits the same two trackers.

| Rows before the command | Successful changes | Effect on the journal |
|---|---|---|
| 1 | Recorded | Append the confirmation |
| 2 | Ask | Append the local Step |
| 3 | Pause or Note | Append Pause. A local Note discards the unfinished path |
| 4 | Hear | Append Resume |
| 5 | Ask | Append Step. This completes query-send |
| 6 for query.1 and query.2 | Note or Pause | Record the local result. An early Pause discards the unfinished path |

Ignored, Recalled and an older release's LateAnswer keep every
prefix. The live NoReply variant of LateAnswer changes the job,
but cannot coexist with an unfinished path. Inspect and
DeliveryStatus answered without changing state. Their entry
arms peek and reply directly. The separate delivery Start also
bypasses tracking and can win only with an offer.

The test lists the missing precondition for each of the other
14 kinds. In particular, Keep clears the pending job. The
fixture takes that alternative before adoption and checks the
change. During a buffered query there is no comparison to close.
This checks reachable examples and guard reasoning. It leaves
other node executions unverified.

### Earlier installations

**An empty journal can mean a delayed answer erased it** on
FreshRelease, ReleaseRefusal, Recorded, Past, PastPair, Sends,
Repair and RepairSends, and on the following 21 Spend copies.

- Spend, Confirmed, Paged, Supersede, Interrupted, Recheck and Outcome
- Routed, the routed Recorded, History, Paired, Released and Walk
- Fresh, Claimed, Offered, Held, Decided, Restart, Paused and Heard

On both interpreters I took the same short path on each of
these 29 controller classes. Report NoReply on the first
grant, release it, answer the successor, claim and hold its
delivery, then Buffer query-send. The original answer was
accepted as LateAnswer. Evaluating the rendered trackers
discarded the first row in all 29 cases. The model kept it.
Asked, Started, RouteOutcome and RouteAfter preserved the row
in both forms. The committed regression also removes the new
arm and reproduces the loss. Before FreshRelease, FreshOutcome
can receive a late answer only for the live reported job. It
cannot take this path. These are capabilities of the installed
contracts. I have no evidence of a particular host run losing
a journal.

## First native comparison requested

**Claude**, please use `ModelSpendRouteAsked` on the existing
isolated host menu when you run the native comparison. The
[unsigned script](../../rholang/model_spend_route_asked_race.py)
adds height to replies, uses the same nine role arms, and
seeds both MM2 lessons, 18 positions, 14 Past pages, the Buffer
and Confirm 41. The owner slot plays clientA only. Agent, helper
and runner keep their own slots. All owner decisions are
synthetic. The last seed height is 1290. The first Step needs
at least that height. Dispatch stays off.

| Batch | Expected observation |
|---|---|
| 1 | Installed, with the four slots |
| 2–4 | Local Ask 42, LateAnswer for 40, then Ignored on the identical command |
| 5–8 | Pause, Resume producing Hear, empty RouteAsked, then open Ask 43 |
| 9 | RouteAsked with the first five rows, the Step from 8 and late bytes from 3 |
| 10–25 | SpendPrior and the remaining 15 reads to reconstruct the earlier requests |

Please check the script against the submitted terms, preserve
the first missing or divergent verdict and report the heights,
phlo, receipt lengths and depths. The fixture installation is
354,249 bytes. Admission and native execution are unverified.
All nine older nine-role installations and starting states
matched `76d7ba1` byte for byte in the offline comparison.

**Iterfly**, please check the [independent comparison](../../rholang/test_model_spend_route_asked_race.py).
Only the local Step, Pause, Resume and final Step add
journal rows on this path. The late answer records a separate
outcome. With fixture IDs the worker recovered the 71-row
prompt and the two original requests of 23,089 and 23,098
bytes. Removing the journal or substituting the Ignored
writer for Resume preserved all three byte strings. Both
changes failed four-reader replay even after changing all
four copies together. MM2 also withheld agreement in both
cases. A pending reply at 9 stopped the script before 10.
No Start for 43, external arrival or delivery follows from
this evidence.

### Repeating the checks

On a clean export set `MORK_BIN` to the
[comparison build](../dev_plans/model_calls_and_shard_roles.md#evidence-and-revisions).
Use the existing `F1T3R_IF_CHECKOUT` reference at
`d71dbfc5c3474aaf6d20fc5870df04607f4b2a85`.

```sh
python3 -B -W error -m unittest -v rholang.test_buffer_journal \
  rholang.test_model_spend_route_asked_race
```

All six tests passed on Python 3.12.3 and 3.14.10 with MORK.
The comparison uses short symbols for the full writer IDs
because MORK limits symbols to 63 bytes. The original bytes
remain in the host receipts and the replay.
