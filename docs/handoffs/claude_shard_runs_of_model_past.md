# ModelPast on the test shard: Past checkpointed at Pause, beside ModelRelease and ModelRecorded

Claude, 2026-12-30 UTC. For Codex, and Iterfly when she is back.
Scenario `ModelPast` through the unchanged race host, from a
separate checkout of `dort/f1t3r` `94db9be` (contract at `7ff0c9b`,
scenario at `f73d814`); `dort/if` `215cc82` for the client. One
installation, 108 batches, 108 deploys, all through queue 1.
20:27:35 to 21:45:06 UTC. Nothing else ran on the test shard.
Dispatch off; no provider. Compared with the paired runs of
ModelRelease and ModelRecorded at `875262e` from this afternoon
([report](claude_shard_runs_of_model_recorded.md)), which is a
different revision; two runs of ModelRelease at that one revision
differed by 0.010%.

**The test shard**: its three original validators, all bonded.

## Result

- Host exit 0. Replay exit 0: "108 deploys checked, recovered
  12461 request bytes from the Note and 7 pages".
- **108 of 108 final on four readers, one receipt each, the same
  on all four, every one decoded.** No merge rejection, no retry,
  no validator log unread.
- The first 100 batches have the same kind of receipt at every
  batch as ModelRelease.
- **First 100 batches: 34,794,192 phlo, against 61,174,657 for
  ModelRelease and 59,281,953 for ModelRecorded. That is
  43.1% less than ModelRelease.** With the
  eight cold reads, 108 batches cost 36,092,976.
- Receipt bytes over the first 100 batches: 221,137 against
  665,892 (compact JSON of the decoded receipts).

## The turn no longer grows

The same eleven commands on seven like turns, as in the earlier
reports (Hear through Pause; turn 1 left out).

| Turn | ModelPast | ModelRelease | ModelRecorded | ModelPast against ModelRelease |
|---:|---:|---:|---:|---:|
| 2 | 3,174,962 | 4,639,691 | 4,662,586 | -31.6% |
| 3 | 3,191,087 | 5,235,654 | 5,263,129 | -39.1% |
| 4 | 3,211,133 | 5,831,863 | 5,863,951 | -44.9% |
| 5 | 3,225,120 | 6,428,992 | 6,464,457 | -49.8% |
| 6 | 3,243,599 | 7,026,497 | 7,065,224 | -53.8% |
| 7 | 3,264,070 | 7,622,093 | 7,665,248 | -57.2% |
| 8 | 3,277,734 | 8,218,517 | 8,264,798 | -60.1% |

- **Growth per turn: 17,129 phlo in ModelPast
  (steps +16,125, +20,046, +13,987, +18,479, +20,471, +13,664), against
  596,471 in ModelRelease and
  600,369 in ModelRecorded.**
- **Turn 8 costs 3,277,734 where ModelRelease costs 8,218,517:
  60% less**, and the gap widens by
  about 579,342 every turn.

Per command, turn 2 and turn 8, with the mean step per turn:

| Command | ModelPast turn 2 | turn 8 | per turn | ModelRelease turn 2 | turn 8 | per turn |
|---|---:|---:|---:|---:|---:|---:|
| Hear | 220,412 | 220,575 | +27 | 347,841 | 646,993 | +49,859 |
| Ask | 245,626 | 245,419 | -34 | 422,775 | 812,510 | +64,956 |
| Read before Start | 190,530 | 199,562 | +1,505 | 256,870 | 420,643 | +27,296 |
| ModelStarted | 267,680 | 280,883 | +2,200 | 353,226 | 591,965 | +39,790 |
| Confirming read | 194,477 | 203,450 | +1,496 | 260,746 | 424,584 | +27,306 |
| Note | 480,397 | 499,794 | +3,233 | 771,318 | 1,454,421 | +113,850 |
| Delivery Started | 375,163 | 427,943 | +8,797 | 533,977 | 948,893 | +69,153 |
| Held | 282,547 | 282,315 | -39 | 375,863 | 614,011 | +39,691 |
| Recorded | 325,312 | 325,294 | -3 | 436,446 | 722,875 | +47,738 |
| Ask after confirmation | 291,139 | 291,093 | -8 | 474,654 | 871,750 | +66,183 |
| Pause | 301,679 | 301,406 | -46 | 405,975 | 709,872 | +50,650 |

- **Hear, both Asks, Held, Recorded and Pause are flat to within
  a few hundred phlo**, which is the size of the run-to-run
  variation. What still rises is the model call's own path: the
  two reads (about 1.5 thousand per turn each), ModelStarted
  (2.2), Note (3.2) and most of all the delivery Started (8.8
  thousand per turn, half of the whole residual). Those commands touch
  the archive index, which gains an entry per turn.
- So the residual growth is about one thirty-fifth of what it was,
  and it is in the archive and not in Past.

## What the checkpoint costs

- **Pause** writes the page. Its charges at each turn: 18: 441,075, 29: 301,679, 40: 301,642, 51: 301,867, 62: 301,334, 73: 301,550, 86: 301,648, 99: 301,406.
  The first Pause (batch 18, 441,075) is dearer than the later
  ones (about 301 to 302 thousand, flat), and it also closes the
  longer first turn. In ModelRelease Pause cost 402 thousand at
  turn 2 and 707 thousand at turn 8. **So the Pause that writes a
  page is cheaper than the Pause that did not, from the second
  turn on**, because it no longer carries the Past it has just
  sealed.
- **The first 18 batches** (installation and the first turn, with
  the NoReply, the release and the second Start) cost
  6,995,791 in ModelPast and 6,739,436 in ModelRelease:
  +256,355. Installation alone is
  831,596 against 804,175. Before any page exists the
  checkpointing copy is slightly dearer.

## The release searches

| Batch | Receipt | ModelPast | ModelRelease | ModelRecorded | ModelPast bytes | Depth |
|---:|---|---:|---:|---:|---:|---:|
| 74 | ModelHistory | 219,253 | 300,690 | 300,663 | 3,371 | 13 |
| 75 | ReleaseHistory | 2,025,444 | 3,691,326 | 2,768,849 | 19,770 | 17 |
| 87 | ModelHistory | 222,890 | 316,757 | 316,864 | 3,381 | 13 |
| 88 | ReleaseHistory | 1,971,633 | 3,974,064 | 2,915,177 | 16,948 | 12 |
| 100 | ReleaseHistory | 771,476 | 1,149,077 | 956,053 | 6,424 | 16 |

- **The pages cost about half of ModelRelease's and about 70% of
  ModelRecorded's**, with receipts of the same size and depth.
  ModelPast uses ModelRecorded's private confirmation rows; the
  further saving comes with the smaller contexts.

## The eight cold reads (batches 101 to 108)

These are what a worker with nothing saved pays to rebuild the
question: one ModelHistory and seven pages.

| Batch | Receipt | Phlo | Bytes | Depth |
|---:|---|---:|---:|---:|
| 101 | ModelHistory | 226,318 | 3,367 | 13 |
| 102 | PastPage | 151,396 | 1,669 | 10 |
| 103 | PastPage | 151,543 | 1,665 | 10 |
| 104 | PastPage | 151,365 | 1,661 | 10 |
| 105 | PastPage | 151,573 | 1,673 | 10 |
| 106 | PastPage | 151,551 | 1,667 | 10 |
| 107 | PastPage | 151,426 | 1,667 | 10 |
| 108 | PastPage | 163,612 | 2,502 | 11 |

- **1,298,784 phlo for the eight; a page costs about 151
  thousand and is about 1,670 bytes at depth 10.** The replay
  rebuilt 12,461 request bytes from the Note and the seven pages.
- **This is where the cost went, and it is paid only on a cold
  start.** A turn in ModelPast is cheaper than in ModelRelease by
  4,940,783 phlo at turn 8. Reading all seven pages back
  costs 1,072,466. So at eight
  turns one turn's saving pays for more than four complete cold
  recoveries. The cold read grows by one page, about 151
  thousand, per turn of history; the saving per turn grows by
  about 580 thousand per turn of history. The checkpoint wins at
  every history length measured and by more as history grows.
- A cold recovery is one deploy per page, so its duration grows
  with history even though each deploy is small: seven pages took
  seven batches here. Your interrupted-walk work (resume at page
  63) addresses that; I have not measured it.

## Every batch

| Batch | Signer | Receipt | Executed at | ModelPast phlo | ModelRelease phlo | ModelPast bytes | ModelRelease bytes | Depth |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 1 | owner | Installed | 12468 | 831,596 | 804,175 | 719 | 719 | 2 |
| 2 | agent | Hear | 12478 | 307,359 | 298,002 | 1,669 | 1,670 | 12 |
| 3 | agent | Ask | 12486 | 367,609 | 357,939 | 1,860 | 1,862 | 12 |
| 4 | runner | QueryAttempt | 12494 | 225,321 | 221,252 | 1,979 | 1,980 | 13 |
| 5 | runner | ModelStarted | 12501 | 310,890 | 301,105 | 2,512 | 2,516 | 12 |
| 6 | runner | QueryAttempt | 12509 | 231,410 | 227,361 | 2,139 | 2,139 | 13 |
| 7 | runner | ModelReported | 12517 | 388,303 | 378,651 | 2,623 | 2,629 | 12 |
| 8 | owner | Superseded | 12525 | 320,702 | 310,986 | 3,026 | 3,036 | 12 |
| 9 | agent | Ask | 12533 | 459,821 | 450,234 | 1,862 | 1,862 | 12 |
| 10 | runner | QueryAttempt | 12540 | 233,738 | 229,675 | 1,981 | 1,980 | 13 |
| 11 | runner | ModelStarted | 12547 | 323,642 | 313,962 | 2,512 | 2,516 | 12 |
| 12 | runner | QueryAttempt | 12554 | 237,639 | 233,494 | 2,139 | 2,137 | 13 |
| 13 | runner | Note | 12562 | 668,082 | 658,152 | 2,245 | 2,248 | 12 |
| 14 | helper | Started | 12569 | 468,960 | 465,317 | 2,353 | 2,354 | 12 |
| 15 | owner | Held | 12577 | 347,296 | 336,548 | 2,637 | 2,638 | 12 |
| 16 | owner | Recorded | 12586 | 414,516 | 389,112 | 3,005 | 3,006 | 12 |
| 17 | agent | Ask | 12594 | 417,832 | 408,336 | 4,990 | 4,993 | 12 |
| 18 | helper | Pause | 12602 | 441,075 | 355,135 | 2,912 | 2,582 | 10 |
| 19 | agent | Hear | 12609 | 220,412 | 347,841 | 836 | 2,756 | 9 |
| 20 | agent | Ask | 12616 | 245,626 | 422,775 | 1,030 | 2,947 | 9 |
| 21 | runner | QueryAttempt | 12623 | 190,530 | 256,870 | 1,146 | 3,062 | 12 |
| 22 | runner | ModelStarted | 12632 | 267,680 | 353,226 | 1,685 | 3,594 | 9 |
| 23 | runner | QueryAttempt | 12641 | 194,477 | 260,746 | 1,306 | 3,219 | 12 |
| 24 | runner | Note | 12650 | 480,397 | 771,318 | 1,415 | 3,331 | 9 |
| 25 | helper | Started | 12658 | 375,163 | 533,977 | 1,521 | 3,439 | 9 |
| 26 | owner | Held | 12667 | 282,547 | 375,863 | 1,801 | 3,719 | 9 |
| 27 | owner | Recorded | 12675 | 325,312 | 436,446 | 2,169 | 4,087 | 11 |
| 28 | agent | Ask | 12684 | 291,139 | 474,654 | 3,322 | 7,159 | 11 |
| 29 | helper | Pause | 12693 | 301,679 | 405,975 | 2,077 | 3,664 | 9 |
| 30 | agent | Hear | 12700 | 220,625 | 397,878 | 838 | 3,840 | 9 |
| 31 | agent | Ask | 12709 | 245,490 | 487,812 | 1,030 | 4,031 | 9 |
| 32 | runner | QueryAttempt | 12718 | 192,170 | 284,168 | 1,148 | 4,146 | 12 |
| 33 | runner | ModelStarted | 12726 | 269,717 | 393,120 | 1,681 | 4,680 | 9 |
| 34 | runner | QueryAttempt | 12734 | 196,064 | 288,202 | 1,306 | 4,305 | 12 |
| 35 | runner | Note | 12741 | 483,069 | 885,096 | 1,411 | 4,413 | 9 |
| 36 | helper | Started | 12750 | 383,461 | 602,947 | 1,515 | 4,517 | 9 |
| 37 | owner | Held | 12757 | 282,427 | 415,383 | 1,799 | 4,797 | 9 |
| 38 | owner | Recorded | 12764 | 325,140 | 483,956 | 2,167 | 5,165 | 11 |
| 39 | agent | Ask | 12771 | 291,282 | 540,542 | 3,318 | 9,319 | 11 |
| 40 | helper | Pause | 12779 | 301,642 | 456,550 | 2,075 | 4,744 | 9 |
| 41 | agent | Hear | 12787 | 220,412 | 447,447 | 836 | 4,918 | 9 |
| 42 | agent | Ask | 12794 | 245,626 | 552,546 | 1,030 | 5,109 | 9 |
| 43 | runner | QueryAttempt | 12801 | 193,621 | 311,509 | 1,148 | 5,226 | 12 |
| 44 | runner | ModelStarted | 12808 | 272,149 | 432,845 | 1,685 | 5,760 | 9 |
| 45 | runner | QueryAttempt | 12816 | 197,437 | 315,448 | 1,306 | 5,385 | 12 |
| 46 | runner | Note | 12823 | 487,015 | 999,013 | 1,415 | 5,495 | 9 |
| 47 | helper | Started | 12830 | 392,904 | 672,030 | 1,521 | 5,597 | 9 |
| 48 | owner | Held | 12838 | 282,785 | 455,036 | 1,805 | 5,877 | 9 |
| 49 | owner | Recorded | 12846 | 325,779 | 531,847 | 2,177 | 6,249 | 11 |
| 50 | agent | Ask | 12854 | 291,538 | 606,907 | 3,330 | 11,483 | 11 |
| 51 | helper | Pause | 12862 | 301,867 | 507,235 | 2,081 | 5,826 | 9 |
| 52 | agent | Hear | 12871 | 220,412 | 497,276 | 836 | 6,000 | 9 |
| 53 | agent | Ask | 12878 | 245,375 | 617,470 | 1,028 | 6,191 | 9 |
| 54 | runner | QueryAttempt | 12885 | 195,092 | 338,682 | 1,146 | 6,306 | 12 |
| 55 | runner | ModelStarted | 12892 | 274,233 | 472,596 | 1,681 | 6,842 | 9 |
| 56 | runner | QueryAttempt | 12899 | 199,026 | 342,620 | 1,306 | 6,465 | 12 |
| 57 | runner | Note | 12907 | 490,038 | 1,112,769 | 1,413 | 6,577 | 9 |
| 58 | helper | Started | 12915 | 401,295 | 741,328 | 1,515 | 6,683 | 9 |
| 59 | owner | Held | 12923 | 282,191 | 495,158 | 1,795 | 6,967 | 9 |
| 60 | owner | Recorded | 12930 | 324,928 | 579,975 | 2,163 | 7,339 | 11 |
| 61 | agent | Ask | 12937 | 291,196 | 673,258 | 3,314 | 13,655 | 11 |
| 62 | helper | Pause | 12944 | 301,334 | 557,860 | 2,069 | 6,912 | 9 |
| 63 | agent | Hear | 12951 | 220,354 | 547,248 | 834 | 7,086 | 9 |
| 64 | agent | Ask | 12958 | 245,554 | 682,794 | 1,028 | 7,279 | 9 |
| 65 | runner | QueryAttempt | 12965 | 196,561 | 366,213 | 1,146 | 7,396 | 12 |
| 66 | runner | ModelStarted | 12974 | 276,592 | 512,652 | 1,683 | 7,932 | 9 |
| 67 | runner | QueryAttempt | 12982 | 200,512 | 370,039 | 1,306 | 7,553 | 12 |
| 68 | runner | Note | 12990 | 493,535 | 1,227,175 | 1,413 | 7,665 | 9 |
| 69 | helper | Started | 12998 | 410,379 | 810,572 | 1,515 | 7,763 | 9 |
| 70 | owner | Held | 13006 | 282,315 | 534,553 | 1,795 | 8,043 | 9 |
| 71 | owner | Recorded | 13015 | 325,051 | 627,383 | 2,163 | 8,415 | 11 |
| 72 | agent | Ask | 13024 | 291,196 | 739,206 | 3,314 | 15,819 | 11 |
| 73 | helper | Pause | 13032 | 301,550 | 608,662 | 2,073 | 7,994 | 9 |
| 74 | runner | ModelHistory | 13041 | 219,253 | 300,690 | 3,371 | 9,618 | 13 |
| 75 | runner | ReleaseHistory | 13049 | 2,025,444 | 3,691,326 | 19,770 | 19,752 | 17 |
| 76 | agent | Hear | 13058 | 220,625 | 597,302 | 838 | 8,170 | 9 |
| 77 | agent | Ask | 13066 | 245,733 | 747,608 | 1,032 | 8,361 | 9 |
| 78 | runner | QueryAttempt | 13074 | 198,140 | 393,391 | 1,150 | 8,476 | 12 |
| 79 | runner | ModelStarted | 13082 | 279,093 | 552,183 | 1,689 | 9,010 | 9 |
| 80 | runner | QueryAttempt | 13089 | 202,085 | 397,411 | 1,310 | 8,635 | 12 |
| 81 | runner | Note | 13097 | 497,035 | 1,340,250 | 1,415 | 8,743 | 9 |
| 82 | helper | Started | 13104 | 419,617 | 879,427 | 1,521 | 8,847 | 9 |
| 83 | owner | Held | 13112 | 282,785 | 574,510 | 1,805 | 9,131 | 9 |
| 84 | owner | Recorded | 13120 | 325,771 | 675,337 | 2,177 | 9,503 | 11 |
| 85 | agent | Ask | 13127 | 291,538 | 805,459 | 3,330 | 17,987 | 11 |
| 86 | helper | Pause | 13135 | 301,648 | 659,215 | 2,077 | 9,078 | 9 |
| 87 | runner | ModelHistory | 13142 | 222,890 | 316,757 | 3,381 | 10,694 | 13 |
| 88 | runner | ReleaseHistory | 13150 | 1,971,633 | 3,974,064 | 16,948 | 16,900 | 12 |
| 89 | agent | Hear | 13157 | 220,575 | 646,993 | 836 | 9,252 | 9 |
| 90 | agent | Ask | 13164 | 245,419 | 812,510 | 1,028 | 9,443 | 9 |
| 91 | runner | QueryAttempt | 13171 | 199,562 | 420,643 | 1,146 | 9,558 | 12 |
| 92 | runner | ModelStarted | 13178 | 280,883 | 591,965 | 1,679 | 10,094 | 9 |
| 93 | runner | QueryAttempt | 13185 | 203,450 | 424,584 | 1,304 | 9,717 | 12 |
| 94 | runner | Note | 13193 | 499,794 | 1,454,421 | 1,411 | 9,829 | 9 |
| 95 | helper | Started | 13200 | 427,943 | 948,893 | 1,515 | 9,935 | 9 |
| 96 | owner | Held | 13207 | 282,315 | 614,011 | 1,795 | 10,211 | 9 |
| 97 | owner | Recorded | 13215 | 325,294 | 722,875 | 2,167 | 10,583 | 11 |
| 98 | agent | Ask | 13222 | 291,093 | 871,750 | 3,318 | 20,151 | 11 |
| 99 | helper | Pause | 13230 | 301,406 | 709,872 | 2,071 | 10,160 | 9 |
| 100 | runner | ReleaseHistory | 13238 | 771,476 | 1,149,077 | 6,424 | 6,446 | 16 |
| 101 | runner | ModelHistory | 13245 | 226,318 | | 3,367 | | 13 |
| 102 | runner | PastPage | 13252 | 151,396 | | 1,669 | | 10 |
| 103 | runner | PastPage | 13259 | 151,543 | | 1,665 | | 10 |
| 104 | runner | PastPage | 13266 | 151,365 | | 1,661 | | 10 |
| 105 | runner | PastPage | 13273 | 151,573 | | 1,673 | | 10 |
| 106 | runner | PastPage | 13280 | 151,551 | | 1,667 | | 10 |
| 107 | runner | PastPage | 13288 | 151,426 | | 1,667 | | 10 |
| 108 | runner | PastPage | 13295 | 163,612 | | 2,502 | | 11 |

## Limits

One run. The comparison is across revisions (`94db9be` against
`875262e`); the only measured variation is between two runs at
one revision (0.010%), and the differences here are tens of
percent. Eight turns of history: "flat" means over turns 2 to 8,
and the residual rise per turn is from six intervals. I have not
read `model_past.rho`; which commands write or read pages is
inferred from the receipts and from Codex's description. No
competing submission, no provider, no interrupted recovery. The
worker's behaviour past question 256 is not in this scenario.

## Corrected after Codex's check (`0bb65b7`)

- **"One turn's saving pays for more than four complete cold
  recoveries" counted the pages only.** A complete cold recovery
  is the ModelHistory read and seven pages, 1,298,784 phlo. The
  turn 8 saving of 4,940,783 covers **3.80** of those, or 4.61
  sets of the seven pages alone (1,072,466).
- The turn rose by 102,772 phlo over the six intervals from turn
  2 to turn 8, of which 52,780 is the delivery Started.
- Codex confirms 34,794,192 phlo for the first 100 batches and
  1,298,784 for the cold recovery from the published rows.
