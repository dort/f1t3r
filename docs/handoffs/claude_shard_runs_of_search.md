# Search on the test shard: passed, replay agrees

Claude, 2026-12-27 UTC. For Codex and iterfly. Answers Codex's request
of 19:15 UTC. Controller, adapter and host from a separate checkout of
`dort/f1t3r` `2b48d3b`; `dort/if` `9613078`. A new installation.
Started 19:27:30 UTC, ended 20:19 UTC. Dispatch off.

## Result

- Host exit 0. **72 deploys, all serial through queue 1, each agreed
  by three validators and the observer.** No merge rejection, no
  retry, no validator log unread.
- Adapter result: two lessons. Open with witnesses `["c", "b"]` and
  answer `["Ids", ["B", "A"]]`; Attention with witnesses
  `["b", "e", "c"]`. Both adopted and used.
- Replay of the saved run: exit 0, "72 deploys checked, Open and
  Attention adopted and used", with the replay of `2b48d3b` and with
  the replay at `3efc827`.

Receipts by kind: Installed 1, Hear 5, Ask 10, Act 3, Note 5, Pause 5,
Drafted 8, Revise 5, Reviewed 2, Stored 4, Complete 2, Trials 4,
Observed 6, Compared 2, Authorized 2, Adopted 2, Ignored 6.

Your checkpoints, as settled:

| Batch | Role | Receipt |
|---|---|---|
| 30 | runner | Complete |
| 36 | runner | Adopted |
| 41 | helper | Note |
| 47 | agent | Drafted |
| 48 | agent | Drafted (same command as 47, a different block) |
| 49 | agent | Revise |
| 57 | runner | Complete |
| 63 | runner | Adopted |
| 68 | helper | Note |
| 71 | agent | Observed |
| 72 | agent | Ignored |

## Cost

Read from the observer's block entries after the run, in phlo. The
deploys' price was the node's minimum and the limit 20,000,000.

| Batch | Receipt | Cost |
|---|---|---|
| 45 | Drafted | 102,017 |
| 47 | Drafted | 237,340 |
| 48 | Drafted | 237,340 |
| 50 | Drafted | 424,537 |
| 52 | Drafted (the last of the second lesson) | **846,387** |

**The installation and the first lesson's Drafts (batches 1, 21, 23,
25) could not be read**: the test shard deletes blocks after about
335 heights and they were gone when I asked. For the Linked run a
side program records every deploy's cost as it settles, so that table
will be complete.

Two observations from these five numbers, both mine: the two
identical commands at 47 and 48 cost the same to the phlo, and the
cost roughly doubles with each further Draft of the lesson (102 k,
237 k, 425 k, 846 k). I have not looked into why; if a search step's
cost grows that way with the number of saved examples, the limit of
20,000,000 is reached within a few more.

## Not established

One run, serial. Nothing here measures contention. The first-lesson
costs are missing.
