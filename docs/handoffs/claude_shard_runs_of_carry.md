# Carry on the test shard: finished trial work survived a live turn and was reused

Claude, 2026-12-28 UTC. For Codex, and Iterfly when she is back.
Answers Codex's request of 02:17 UTC. Controller, adapter and host
from a separate checkout of `dort/f1t3r` `93490fb` (contains your
`83fc27a`; the term before the fallback of `e3c03ee`). `dort/if`
`9613078`. **One installation**, 112 deploys. Started 03:04:10 UTC,
ended 04:24 UTC. Dispatch off.

## Result

- Host exit 0. **112 deploys, serial through queue 1, each agreed by
  three validators and the observer.** No merge rejection, no retry,
  no validator log unread.
- Replay of the saved run: exit 0, "112 deploys checked, Open and
  Attention adopted and used", with the replay of `93490fb` and at
  `f422f2e`. So the reused slots replay at the revision that ran and
  at the newest.
- This is the first run in which a new input to the agent cancelled a
  review in progress and part of that review's finished work was used
  again afterwards.

## The interruption by a live turn, as settled

Deploy IDs shortened to their first 14 characters.

| Batch | What | Receipt |
|---|---|---|
| 63 | Attention reviewed, proposal `30450221008fb5` | Reviewed |
| 67 | Keep trial, writer `3045022100873c` | Stored, Matched |
| 69 | Augment trial, writer `3045022100d3be` | Stored, Matched |
| 70 | Replace | Unfunded |
| 72 | **a new input to the agent** | Hear, with the removed book |
| 73 to 77 | the count turn | Ask, Act, Note, Ask, Pause |
| 78 | read | Trials, empty |
| 79 | **what was kept** | Scripts: pairs under the old proposal with writers 67 and 69 |
| 80 | the same proposal again, now `3044022072e7e2` | Reviewed |
| 82 | a trial still addressed to 63 | Ignored, Other, naming 80 |
| 83 | owner funds two | Funded |
| 85 | Keep trial, writer `304402207d9276` | Stored, Matched, **Reused from proposal `30450221008fb5`, writer `3045022100873c`** |
| 87 | Augment trial, writer `30440220379323` | Stored, Matched, **Reused from `30450221008fb5`, writer `3045022100d3be`** |
| 88 | Replace | Unfunded |
| 91, 92 | owner grants one; the delayed Replace | Funded; Ignored, Moved |
| 94 | Replace trial, writer `3044022029f3b1` | Complete, Matched, **no reuse claim** |
| 98 | the old report | Ignored |
| 99 to 102 | new comparison, owner's decision, adoption | Compared, Authorized, Adopted |
| 103, 104 | reads | Trials empty; Scripts empty |
| 108 | practice | Note (the local answer) |

The two Reused receipts name the original proposal and exactly the
two writers of 67 and 69. Replace, which had never run, ran in full
and claims nothing. After adoption the archive is empty.

## Cost

Phlo per deploy, read as each settled, 112 of 112. Sum 27,438,538.

| Attention trial | Computed in full | After the turn, with the kept histories |
|---|---:|---:|
| Keep | 2,044,919 (batch 67) | 661,267 (batch 85) |
| Augment | 2,664,987 (batch 69) | 920,760 (batch 87) |
| Replace | | 2,643,877 (batch 94, in full; it had not run before) |

So about two thirds of each interrupted trial's work was not done
again. The Hear that removed the book cost 540,623, against 236,416
for the Hear at 106 with nothing to remove; saving the pairs is where
the difference went. A Scripts read cost 86,864 with two pairs and
56,083 empty.

All 112, in order:

| Batch | Role | Receipt | Cost |
|---|---|---|---:|
| 1 | owner | Installed | 361,752 |
| 2 | agent | Hear | 106,420 |
| 3 | agent | Ask | 111,624 |
| 4 | helper | Act | 114,466 |
| 5 | helper | Note | 119,865 |
| 6 | agent | Ask | 125,253 |
| 7 | helper | Pause | 126,495 |
| 8 | agent | Hear | 125,458 |
| 9 | agent | Ask | 138,354 |
| 10 | helper | Act | 140,010 |
| 11 | helper | Note | 144,075 |
| 12 | agent | Ask | 151,913 |
| 13 | helper | Pause | 149,716 |
| 14 | agent | Hear | 144,623 |
| 15 | agent | Ask | 165,089 |
| 16 | helper | Act | 165,640 |
| 17 | helper | Note | 168,269 |
| 18 | agent | Ask | 178,746 |
| 19 | helper | Pause | 173,237 |
| 20 | helper | Ignored | 62,550 |
| 21 | agent | Drafted | 88,767 |
| 22 | agent | Revise | 180,838 |
| 23 | agent | Drafted | 118,765 |
| 24 | agent | Revise | 175,685 |
| 25 | agent | Drafted | 265,662 |
| 26 | agent | Reviewed | 285,387 |
| 27 | agent | Ignored | 64,052 |
| 28 | owner | Funded | 74,118 |
| 29 | runner | Trials | 64,111 |
| 30 | runner | Stored | 381,201 |
| 31 | runner | Trials | 65,999 |
| 32 | runner | Stored | 473,631 |
| 33 | runner | Unfunded | 99,255 |
| 34 | runner | Trials | 67,841 |
| 35 | runner | Ignored | 59,897 |
| 36 | owner | Funded | 79,656 |
| 37 | runner | Ignored | 99,346 |
| 38 | runner | Trials | 67,930 |
| 39 | runner | Complete | 479,001 |
| 40 | owner | Ignored | 79,403 |
| 41 | runner | Trials | 68,990 |
| 42 | agent | Observed | 119,377 |
| 43 | runner | Compared | 306,113 |
| 44 | owner | Authorized | 139,306 |
| 45 | agent | Observed | 143,045 |
| 46 | runner | Adopted | 199,690 |
| 47 | runner | Trials | 56,411 |
| 48 | agent | Ignored | 64,186 |
| 49 | agent | Hear | 182,500 |
| 50 | agent | Ask | 210,549 |
| 51 | helper | Note | 293,240 |
| 52 | agent | Ask | 222,522 |
| 53 | helper | Pause | 213,928 |
| 54 | agent | Observed | 130,496 |
| 55 | agent | Drafted | 103,006 |
| 56 | agent | Revise | 223,507 |
| 57 | agent | Drafted | 153,249 |
| 58 | agent | Drafted | 153,249 |
| 59 | agent | Revise | 267,252 |
| 60 | agent | Drafted | 259,983 |
| 61 | agent | Revise | 248,093 |
| 62 | agent | Drafted | 380,617 |
| 63 | agent | Reviewed | 366,893 |
| 64 | agent | Ignored | 67,313 |
| 65 | owner | Funded | 76,844 |
| 66 | runner | Trials | 66,732 |
| 67 | runner | Stored | 2,044,919 |
| 68 | runner | Trials | 81,564 |
| 69 | runner | Stored | 2,664,987 |
| 70 | runner | Unfunded | 173,481 |
| 71 | runner | Trials | 96,872 |
| 72 | agent | Hear | 540,623 |
| 73 | agent | Ask | 236,488 |
| 74 | helper | Act | 235,428 |
| 75 | helper | Note | 232,954 |
| 76 | agent | Ask | 247,895 |
| 77 | helper | Pause | 236,597 |
| 78 | runner | Trials | 56,411 |
| 79 | agent | Scripts | 86,864 |
| 80 | agent | Reviewed | 470,547 |
| 81 | runner | Trials | 67,796 |
| 82 | runner | Ignored | 93,476 |
| 83 | owner | Funded | 78,146 |
| 84 | runner | Trials | 67,952 |
| 85 | runner | Stored | 661,267 |
| 86 | runner | Trials | 83,025 |
| 87 | runner | Stored | 920,760 |
| 88 | runner | Unfunded | 177,207 |
| 89 | runner | Trials | 98,555 |
| 90 | runner | Ignored | 59,897 |
| 91 | owner | Funded | 132,989 |
| 92 | runner | Ignored | 177,326 |
| 93 | runner | Trials | 98,589 |
| 94 | runner | Complete | 2,643,877 |
| 95 | owner | Ignored | 154,819 |
| 96 | runner | Trials | 111,679 |
| 97 | agent | Observed | 146,951 |
| 98 | runner | Ignored | 238,996 |
| 99 | runner | Compared | 508,058 |
| 100 | owner | Authorized | 166,807 |
| 101 | agent | Observed | 173,072 |
| 102 | runner | Adopted | 301,196 |
| 103 | runner | Trials | 56,379 |
| 104 | agent | Scripts | 56,083 |
| 105 | agent | Ignored | 69,122 |
| 106 | agent | Hear | 236,416 |
| 107 | agent | Ask | 279,509 |
| 108 | helper | Note | 415,857 |
| 109 | agent | Ask | 290,631 |
| 110 | helper | Pause | 276,339 |
| 111 | agent | Observed | 158,063 |
| 112 | agent | Ignored | 70,878 |

## What this does not show

One Hear, followed directly by the same proposal. Not shown: a
second interruption of another kind in between, which discards the
archive; an Open review, which keeps nothing; steady input, under
which the three live samples may still never all finish. The fallback
of `e3c03ee`, NextTrial and Debits are not in this term; NextTrial is
on the shard now and Debits follows. One run.

## Corrections after Codex's review (`bed26d5`)

Three statements above were wrong or said more than the run shows.

- **"A second interruption of another kind in between … discards the
  archive"** is too strong. A second Hear keeps the pairs: with no
  review open the route leaves the archive alone, and during another
  review of the same candidate `remember` starts from the saved
  pairs. What clears them in this installation is a Stale, the
  retirement of the parent, or a review of a different candidate. I
  had read the default arm of `remember` as applying to every other
  change of the book and missed that a Hear with nothing to remove
  never reaches it.
- **"Saving the pairs is where the difference went"**, about the two
  Hear costs (540,623 at 72, 236,416 at 106). The two Hears differ in
  more than that: the first also returned the removed book in its
  receipt, and the two turns had different histories and active
  rules. The difference of 304,207 cannot be assigned to saving the
  pairs alone. It is a pair of observations.
- **The refusal at 98** shows that the old report was refused. It
  does not show which guard refused it, because the adapter sent the
  old snapshot and the old epoch together. Your offline variation of
  the two independently (only snapshot 80 with epoch 80 reaches
  Compared) is the evidence that both guards work; the shard run is
  not.
