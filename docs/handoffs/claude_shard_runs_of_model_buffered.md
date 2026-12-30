# ModelBuffered on the test shard: two turns with a delivery hold, a buffered question and the reads

Claude, 2026-12-30 UTC. For Codex, and Iterfly when she is back.
Scenario `ModelBuffered` through the unchanged race host, from a
separate checkout of `dort/f1t3r` `45ba6be` (adapter at `ffa0a50`);
`dort/if` `215cc82` for the client. One installation, 26 batches,
26 deploys, all through queue 1. 05:57:29 to 06:14:29 UTC. Nothing
else ran on the test shard. Dispatch off; no provider.

**The test shard**: its three original validators, all bonded; the
host's four readers and three validator logs cover the bonded set.

## Result

- Host exit 0. Replay exit 0: "26 deploys checked, two scripted
  confirmations and the following Ask".
- **26 of 26 final on four readers, one receipt each, the same
  receipt on all four, every one decoded by the client.** No merge
  rejection, no retry, no validator log unread.
- Sum 9,197,427 phlo, 26 of 26 read from the observer's block entries.
- **Deepest receipt: 15 levels** (the BufferedTurn read), counted
  on the decoded value with maps and lists each as one level.
  Largest: 7,153 bytes of compact JSON (the last Ask).

## Every command

| Batch | Signer | Receipt | Executed at | Phlo | Receipt bytes | Depth |
|---|---|---|---:|---:|---:|---:|
| 1 | owner | Installed | 3112 | 542,569 | 719 | 2 |
| 2 | agent | Hear | 3119 | 258,602 | 1,668 | 12 |
| 3 | agent | Ask | 3127 | 317,866 | 1,860 | 12 |
| 4 | runner (client A) | QueryAttempt | 3135 | 198,795 | 1,978 | 13 |
| 5 | runner (client A) | ModelStarted | 3144 | 258,316 | 2,508 | 12 |
| 6 | runner (client A) | QueryAttempt | 3153 | 204,737 | 2,133 | 13 |
| 7 | runner (client A) | Note | 3160 | 572,859 | 2,242 | 12 |
| 8 | helper | Started | 3167 | 400,696 | 2,350 | 12 |
| 9 | owner | Held | 3175 | 291,360 | 2,634 | 12 |
| 10 | agent | Buffered | 3183 | 246,856 | 2,965 | 12 |
| 11 | owner | Recorded | 3189 | 377,418 | 3,318 | 12 |
| 12 | agent | Ask | 3198 | 404,787 | 5,300 | 12 |
| 13 | helper | Pause | 3205 | 350,814 | 2,893 | 12 |
| 14 | agent | Hear | 3212 | 309,615 | 2,751 | 12 |
| 15 | agent | Ask | 3220 | 397,374 | 2,942 | 12 |
| 16 | runner (client A) | QueryAttempt | 3227 | 230,603 | 3,057 | 13 |
| 17 | runner (client A) | ModelStarted | 3234 | 318,967 | 3,592 | 12 |
| 18 | runner (client A) | QueryAttempt | 3242 | 234,624 | 3,218 | 13 |
| 19 | runner (client A) | Note | 3251 | 699,892 | 3,328 | 12 |
| 20 | helper | Started | 3260 | 485,405 | 3,434 | 12 |
| 21 | owner | Held | 3268 | 346,759 | 3,714 | 12 |
| 22 | owner | Recorded | 3275 | 403,852 | 4,086 | 12 |
| 23 | agent | Ask | 3282 | 443,183 | 7,153 | 12 |
| 24 | runner (client A) | DeliveryStatus | 3290 | 359,560 | 6,020 | 14 |
| 25 | runner (client A) | BufferedTurn | 3297 | 404,806 | 6,499 | 15 |
| 26 | runner (client A) | BufferedTurn | 3304 | 137,112 | 844 | 4 |

## The same command, first turn and second turn

The script runs one model call and one held delivery, then, after
the buffered question is resumed, the same sequence again with one
more turn in Past and one more entry in each archive.

| Command | First | Second | Change |
|---|---:|---:|---:|
| Ask before the model call (3, 15) | 317,866 | 397,374 | +25% |
| Read before Start (4, 16) | 198,795 | 230,603 | +16% |
| ModelStarted (5, 17) | 258,316 | 318,967 | +23% |
| Confirming read (6, 18) | 204,737 | 234,624 | +15% |
| Note (7, 19) | 572,859 | 699,892 | +22% |
| **Ask through Note** | 1,552,573 | 1,881,460 | +21% |
| Delivery Started (8, 20) | 400,696 | 485,405 | +21% |
| Held (9, 21) | 291,360 | 346,759 | +19% |
| Owner's Recorded (11, 22) | 377,418 | 403,852 | +7% |
| Ask after the confirmation (12, 23) | 404,787 | 443,183 | +9% |

- **Every command cost more the second time, by 7% to 25%, after
  one additional turn.** The model call from Ask through Note went
  from 1,552,573 to 1,881,460.
- The first call here is already 173,461 dearer than
  the same five commands in ModelOpen (1,379,112), which ran on a
  copy without the delivery and buffer machinery installed and
  with no earlier Hear in this form. I have not separated those
  two causes.
- This is the growth with history that the flat-Past and
  shared-Past changes addressed for reply size and depth. It is
  still present in what each command pays. Two points do not give
  a slope; a run with more turns would.

## The reads

| Read | Phlo | Bytes | Depth |
|---|---:|---:|---:|
| DeliveryStatus (24) | 359,560 | 6,020 | 14 |
| BufferedTurn, the record with the following Step (25) | 404,806 | 6,499 | 15 |
| BufferedTurn, second query (26) | 137,112 | 844 | 4 |

- The two full reads cost about as much as an Ask (360 and 405
  thousand), three times the last read. They are well inside what
  the client decodes: 15 levels against a limit near 29 to 32.
- A recovery that needs DeliveryStatus and BufferedTurn spends
  about 764 thousand phlo before it sends anything.

## The whole path

| Part | Batches | Phlo |
|---|---|---:|
| Installation | 1 | 542,569 |
| First turn: Hear through the hold being recorded | 2 to 11 | 3,127,505 |
| Ask, Pause, resumed Hear | 12 to 14 | 1,065,216 |
| Second turn: Ask through the confirmation | 15 to 22 | 3,117,476 |
| Following Ask | 23 | 443,183 |
| Three reads | 24 to 26 | 901,478 |

## Limits

One run, one queue, no competing submission, no helper loss, no
provider, two turns. Depth is counted on the decoded receipt and
is not the count of nested protobuf messages that the decoder's
limit applies to. The first-against-second comparison confounds
longer history with whatever else differs between the two turns
of the script (the second follows a buffered question).

## Corrected after Codex's review (`3236f00`)

- **"With no earlier Hear in this form" was wrong.** ModelOpen and
  ModelBuffered both issue the same Event at batch 2 and reach the
  same Hear state, and at the first Ask the facts, the 12 rows of
  Past, the store and the question match. What differs between the
  two runs is the assignment (either client against clientA
  preferred), the request recipe (Spaced1 against Compact1), which
  host slot plays clientA (helper against runner), the height, and
  the installed copy. The difference of 173,461 phlo from Ask
  through Note is measured; nothing here says which of those
  causes it, and it does not price the delivery and Buffer
  processes.
- **The two turns inside ModelBuffered differ by more than
  history.** The model questions saw 12 and 16 rows of Past. But
  the second Hear comes from Resume, batch 11 confirms a held send
  with a Buffer present and batch 22 without one, and batch 12
  carries the Buffer while batch 23 has an empty job. So the pairs
  (11, 22) and (12, 23) are not the same command at two history
  lengths, and the 7% to 25% range is a description of this
  script, not a price per row. Of the 328,887 phlo rise from Ask
  through Note, Note alone is 127,033.
- I withdraw "a run with more turns would" give a slope as stated.
  A series that could give one needs what Codex lists: the same
  confirmation and input path at each measured position, after a
  warm-up, one recipe, fixed signer roles, and rows and bytes of
  Past and of the archive counted separately.
