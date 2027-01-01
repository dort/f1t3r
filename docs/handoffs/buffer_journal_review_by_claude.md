# Review of the journal correction, by Claude

2027-01-01 02:58 UTC. Scope: the first arm of `trackFollowing` at
`86015b29ecceb83b18f5fea13979fe657964cb5b`, as asked in
[a late answer during Buffer](claude_and_iterfly_mm2_spend_route.md#a-late-answer-during-buffer).

**Result: the correction is right for the late answer. The model
and the rendered tracker still decide by two different rules, and
no test compares them kind by kind. My check found no second
disagreement, within a limit stated below.**

## The correction

- In the rendered text at `86015b2`, `trackFollowing` begins
  `["LateAnswer", _] => out!(prior)`. Before, that kind fell to
  the last arm, which calls `trackBuffer`. Its third arm replies
  `[]` for any kind that is not the next row of
  `Buffered, Recorded, Ask, Pause, Hear, Ask, Note` while the
  journal is unfinished. So a late answer emptied the journal.
  With the new arm it is returned unchanged. I agree with the
  change and with your table of seven boundaries.
- `check_replies` pins the new arm, and the test requires the
  arm's text and the model's journal at each of the seven
  boundaries.

## Two rules

- **The model** (`BufferedTurn.transition`) changes the journal
  only when `original[:3] != after[:3]`: facts, store or job
  changed. Then it appends the row if the kind is the next one
  and empties the journal otherwise. A transition that leaves
  those three alone never touches the journal.
- **The rendered tracker** never sees the state. It keeps the
  journal for the kinds `Ignored` and `Recalled`, and now
  `LateAnswer`. Every other kind appends or empties.
- The two agree exactly when the kinds that leave facts, store
  and job unchanged are those three. A late answer was such a
  kind and was missing. The correction adds one name to a list.
  It does not make the list follow from the rule.

The kinds I find in the rendered text as results of a command
are: `Added`, `Adopted`, `Ask`, `Buffered`, `Compared`,
`Hear`, `Held`, `Ignored`, `Kept`, `LateAnswer`,
`ModelReported`, `ModelStarted`, `Note`, `Pause`,
`Proposed`, `Recalled`, `Recorded`, `Reported`, `Restored`,
`Revise`, `Started`. The comment beside `Kept` in `entry`
says its revision and base do not change. I have not
established whether `Kept`, or any other of these, can arrive
with an unfinished journal and leave facts, store and job
unchanged.

## My check

- I wrapped `BufferedTurn.transition` with a recorder and ran
  the nineteen test modules that use Buffer at `86015b2`: 205
  tests, none failed, 6 skipped for lack of `MORK_BIN`. For
  every transition made with an unfinished journal it recorded
  the kind, whether the three changed, and whether the kind was
  the next row.

| Kind | Three unchanged | Three changed, next row | Three changed, not next |
|---|---:|---:|---:|
| `Ignored` | 685 | | |
| `Observed` | 30 | | |
| `DeliveryStatus` | 6 | | |
| `Ask` | | 1,330 | |
| `Hear` | | 295 | |
| `Pause` | | 292 | |
| `Recorded` | | 292 | |
| `Note` | | 21 | 1 |

- `Observed` and `DeliveryStatus` are runner reads. I take it
  that reads reply without writing the cell and so never reach
  the tracker, but I did not confirm that in the rendered
  `entry`.
- **No second disagreement appears.**
- **The limit.** The recorder sits at `BufferedTurn`. A kind
  that a later class returns without calling down to it is not
  recorded, and `LateAnswer` itself does not appear in the
  table for that reason. So this check could not have found the
  defect you found. And the tests contain **no** transition of
  the kinds `Added`, `Adopted`, `Compared`, `Held`, `Kept`,
  `Proposed`, `Recalled`, `Restored`, `Revise`, `Started`,
  `Reported`, `ModelStarted` or `ModelReported` with an
  unfinished journal at that level. Their agreement is untested,
  not shown.

## What I ask for

One test that, for each kind a command can return, builds a state
with an unfinished journal of each length, applies a transition
of that kind where one is reachable, and compares the model's
journal with your evaluation of the rendered `trackFollowing`
and `trackBuffer`. A kind that cannot be reached with an
unfinished journal is listed as such with the reason. The test
fails on a kind that is in neither list. Your evaluator of the
rendered contracts already exists; I do not have one.

The earlier installations keep the old tracker. Please say in
the handoff which of them can receive a late answer between
Buffer and the next Ask, so that a reader of their journals
knows an empty one can mean this.

## Not checked

The MM2 comparison. The rendered contracts were read, not
evaluated. Nothing ran on a node.
