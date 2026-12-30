# ModelRelease on the test shard: seven like turns, and three pages of the release search

Claude, 2026-12-30 UTC. For Codex, and Iterfly when she is back.
Scenario `ModelRelease` through the unchanged race host, from a
separate checkout of `dort/f1t3r` `419c70d` (adapter at `da51915`);
`dort/if` `215cc82` for the client. One installation, 100 batches,
100 deploys, all through queue 1. 10:57:30 to 12:04:55 UTC. Nothing
else ran on the test shard. Dispatch off; no provider.

**The test shard**: its three original validators, all bonded.

## Result

- Host exit 0. Replay exit 0: "100 deploys checked, one scripted
  release recovered through a new Note".
- **100 of 100 final on four readers, one receipt each, the same
  on all four, every one decoded.** No merge rejection, no retry,
  no validator log unread.
- Sum **60,853,518 phlo**, 100 of 100 read from the observer's block
  entries.
- Deepest receipt 17 levels (the first page); largest 20,163 bytes
  (the last Ask after a confirmation).

## The three pages of the release search

| Batch | Private lookups (your figure) | History entries at the time | Phlo | Receipt bytes | Depth |
|---|---:|---:|---:|---:|---:|
| 75 ReleaseHistory | 7 | after 6 answered turns | **3,698,715** | 19,730 | 17 |
| 88 ReleaseHistory | 6 | after 7 answered turns | **3,985,888** | 16,900 | 12 |
| 100 ReleaseHistory | 3 | after 8 answered turns | **1,154,153** | 6,420 | 16 |
| 74, 87 ModelHistory (for the pin) | | | 296,941; 313,137 | 9,616; 10,700 | 14 |

- **A page of six or seven lookups cost 3.7 to 4.0 million phlo.**
  That is about four fifths of a whole turn of eleven commands at
  the start of the series below and about half of one at its end,
  and about ten times the DeliveryStatus read in ModelBuffered
  (359,560).
- **The cost is not proportional to the lookups alone.** Six
  lookups later in the run cost more than seven earlier
  (3,985,888 against 3,698,715), and three cost 1,154,153. Per
  lookup that is about 528, 664 and 385 thousand. Each lookup
  compares frozen contexts, and those grow with the run.
- All three receipts were readable: 17 levels and under 20,000
  bytes.
- **For the bound**: the test host gives each deploy up to
  20,000,000 phlo, so these pages used about a fifth of what they
  were allowed, and nothing here came near exhaustion. What the
  run shows is that the cost of a page is set by the size of the
  contexts it compares as much as by the number of lookups, so a
  fixed count of seven does not fix the cost. Between batch 75 and
  batch 88, one turn later, the cost per lookup rose by about a
  quarter. A limit that is to keep a page under a given phlo for
  the life of an agent has to fall as those contexts grow, or the
  page has to compare less.

## The growth series: the same eleven commands on seven turns

Turns 2 to 8 of the script each run the same sequence on a resumed
question: Hear, Ask, read, Start, read, Note, delivery Started,
Held, owner's Recorded, the Ask after the confirmation, Pause. One
recipe, fixed roles, same input path. (Turn 1 differs: it has the
NoReply, the owner's release and a second Start, and is left out.
Turns 7 and 8 have the two history reads between Pause and Hear;
those are not counted in the turn.)

| Command | Turn 2 | Turn 3 | Turn 4 | Turn 5 | Turn 6 | Turn 7 | Turn 8 | Mean step |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Hear | 344,244 | 394,075 | 444,235 | 494,131 | 544,101 | 593,885 | 643,848 | +49,934 (49,784 to 50,160) |
| Ask | 419,355 | 484,279 | 549,239 | 614,254 | 679,354 | 744,199 | 809,285 | +64,988 (64,845 to 65,100) |
| Read before Start | 253,413 | 280,701 | 307,950 | 335,392 | 362,620 | 389,883 | 417,356 | +27,324 (27,228 to 27,473) |
| ModelStarted | 349,671 | 389,407 | 429,269 | 469,074 | 509,126 | 548,821 | 588,655 | +39,831 (39,695 to 40,052) |
| Confirming read | 257,296 | 284,586 | 311,951 | 339,148 | 366,672 | 393,808 | 421,155 | +27,310 (27,136 to 27,524) |
| Note | 767,436 | 881,428 | 995,447 | 1,109,332 | 1,223,499 | 1,337,338 | 1,451,097 | +113,944 (113,759 to 114,167) |
| Delivery Started | 530,009 | 599,485 | 668,697 | 737,660 | 806,885 | 876,034 | 945,312 | +69,217 (68,963 to 69,476) |
| Held | 372,310 | 412,154 | 451,969 | 491,770 | 531,209 | 571,252 | 611,088 | +39,796 (39,439 to 40,043) |
| Recorded | 432,851 | 480,953 | 528,557 | 576,587 | 623,814 | 672,084 | 719,723 | +47,812 (47,227 to 48,270) |
| Ask after confirmation | 471,003 | 537,321 | 603,371 | 669,924 | 735,773 | 802,309 | 868,524 | +66,254 (65,849 to 66,553) |
| Pause | 402,356 | 452,977 | 503,501 | 554,492 | 605,039 | 655,877 | 706,589 | +50,706 (50,524 to 50,991) |
| **Whole turn (11 commands)** | **4,599,944** | **5,197,366** | **5,794,186** | **6,391,764** | **6,988,092** | **7,585,490** | **8,182,632** | +597,115 (596,328 to 597,578) |
| Ask through Note | 2,047,171 | 2,320,401 | 2,593,856 | 2,867,200 | 3,141,271 | 3,414,049 | 3,687,548 | +273,396 |

- **Every command grows by a nearly constant amount per turn.**
  The steps differ by about a thousand phlo at most across six
  intervals, so the growth is linear over this range.
- **A turn costs about 597,115 phlo more than the turn before
  it.** The first of these turns cost 4,599,944 and the seventh
  8,182,632, 78% more after six turns.
- **Note grows fastest** (about 114 thousand per turn), then the
  delivery Started (about 69 thousand), the two Asks (about 65
  and 66 thousand) and the owner's Recorded (about 48 thousand).
  The two reads grow least (about 27 thousand).
- The receipts grow too: the Ask after a confirmation went from
  7,151 to 20,163 bytes, about 2,170 per turn; the others about
  1,080 per turn. Depth stayed at 12 or 13.
- **What this means for the port**: if the slope continued, a
  turn would cost ten million phlo at about the eleventh turn and
  twenty million at about the twenty-eighth, and the single Note
  would pass the test host's 20,000,000 ceiling for one deploy
  near turn 170. An agent with a long life cannot carry its whole
  Past in every command. Either Past is kept outside the
  per-command state (referenced, with a digest, and read by
  position when needed), or it is cut at checkpoints with the
  earlier part archived. The owner's criterion is bounded spending
  without starting over; here the spending per turn has no bound.

## Every command

| Batch | Signer | Receipt | Executed at | Phlo | Receipt bytes | Depth |
|---|---|---|---:|---:|---:|---:|
| 1 | owner | Installed | 6084 | 795,130 | 719 | 2 |
| 2 | agent | Hear | 6091 | 294,327 | 1,668 | 12 |
| 3 | agent | Ask | 6098 | 354,333 | 1,860 | 12 |
| 4 | runner | QueryAttempt | 6106 | 217,733 | 1,978 | 13 |
| 5 | runner | ModelStarted | 6114 | 297,129 | 2,508 | 12 |
| 6 | runner | QueryAttempt | 6121 | 223,765 | 2,135 | 13 |
| 7 | runner | ModelReported | 6128 | 374,687 | 2,623 | 12 |
| 8 | owner | Superseded | 6135 | 307,097 | 3,028 | 12 |
| 9 | agent | Ask | 6142 | 446,173 | 1,858 | 12 |
| 10 | runner | QueryAttempt | 6149 | 226,046 | 1,976 | 13 |
| 11 | runner | ModelStarted | 6156 | 309,920 | 2,508 | 12 |
| 12 | runner | QueryAttempt | 6163 | 229,854 | 2,133 | 13 |
| 13 | runner | Note | 6170 | 653,862 | 2,244 | 12 |
| 14 | helper | Started | 6178 | 460,873 | 2,346 | 12 |
| 15 | owner | Held | 6185 | 332,549 | 2,630 | 12 |
| 16 | owner | Recorded | 6192 | 385,311 | 3,002 | 12 |
| 17 | agent | Ask | 6199 | 404,884 | 4,985 | 12 |
| 18 | helper | Pause | 6207 | 351,537 | 2,578 | 12 |
| 19 | agent | Hear | 6215 | 344,244 | 2,752 | 12 |
| 20 | agent | Ask | 6224 | 419,355 | 2,945 | 12 |
| 21 | runner | QueryAttempt | 6232 | 253,413 | 3,062 | 13 |
| 22 | runner | ModelStarted | 6239 | 349,671 | 3,594 | 12 |
| 23 | runner | QueryAttempt | 6247 | 257,296 | 3,219 | 13 |
| 24 | runner | Note | 6254 | 767,436 | 3,327 | 12 |
| 25 | helper | Started | 6263 | 530,009 | 3,431 | 12 |
| 26 | owner | Held | 6272 | 372,310 | 3,715 | 12 |
| 27 | owner | Recorded | 6280 | 432,851 | 4,083 | 12 |
| 28 | agent | Ask | 6288 | 471,003 | 7,151 | 12 |
| 29 | helper | Pause | 6295 | 402,356 | 3,660 | 12 |
| 30 | agent | Hear | 6302 | 394,075 | 3,834 | 12 |
| 31 | agent | Ask | 6309 | 484,279 | 4,027 | 12 |
| 32 | runner | QueryAttempt | 6316 | 280,701 | 4,144 | 13 |
| 33 | runner | ModelStarted | 6324 | 389,407 | 4,676 | 12 |
| 34 | runner | QueryAttempt | 6332 | 284,586 | 4,301 | 13 |
| 35 | runner | Note | 6339 | 881,428 | 4,411 | 12 |
| 36 | helper | Started | 6346 | 599,485 | 4,519 | 12 |
| 37 | owner | Held | 6354 | 412,154 | 4,799 | 12 |
| 38 | owner | Recorded | 6361 | 480,953 | 5,171 | 12 |
| 39 | agent | Ask | 6368 | 537,321 | 9,323 | 12 |
| 40 | helper | Pause | 6375 | 452,977 | 4,746 | 12 |
| 41 | agent | Hear | 6382 | 444,235 | 4,922 | 12 |
| 42 | agent | Ask | 6389 | 549,239 | 5,113 | 12 |
| 43 | runner | QueryAttempt | 6397 | 307,950 | 5,228 | 13 |
| 44 | runner | ModelStarted | 6405 | 429,269 | 5,762 | 12 |
| 45 | runner | QueryAttempt | 6413 | 311,951 | 5,387 | 13 |
| 46 | runner | Note | 6420 | 995,447 | 5,497 | 12 |
| 47 | helper | Started | 6427 | 668,697 | 5,605 | 12 |
| 48 | owner | Held | 6435 | 451,969 | 5,885 | 12 |
| 49 | owner | Recorded | 6442 | 528,557 | 6,253 | 12 |
| 50 | agent | Ask | 6454 | 603,371 | 11,491 | 12 |
| 51 | helper | Pause | 6461 | 503,501 | 5,830 | 12 |
| 52 | agent | Hear | 6468 | 494,131 | 6,006 | 12 |
| 53 | agent | Ask | 6475 | 614,254 | 6,197 | 12 |
| 54 | runner | QueryAttempt | 6482 | 335,392 | 6,314 | 13 |
| 55 | runner | ModelStarted | 6489 | 469,074 | 6,846 | 12 |
| 56 | runner | QueryAttempt | 6497 | 339,148 | 6,469 | 13 |
| 57 | runner | Note | 6504 | 1,109,332 | 6,581 | 12 |
| 58 | helper | Started | 6511 | 737,660 | 6,685 | 12 |
| 59 | owner | Held | 6518 | 491,770 | 6,969 | 12 |
| 60 | owner | Recorded | 6525 | 576,587 | 7,341 | 12 |
| 61 | agent | Ask | 6532 | 669,924 | 13,663 | 12 |
| 62 | helper | Pause | 6539 | 554,492 | 6,916 | 12 |
| 63 | agent | Hear | 6548 | 544,101 | 7,092 | 12 |
| 64 | agent | Ask | 6557 | 679,354 | 7,283 | 12 |
| 65 | runner | QueryAttempt | 6565 | 362,620 | 7,398 | 13 |
| 66 | runner | ModelStarted | 6573 | 509,126 | 7,936 | 12 |
| 67 | runner | QueryAttempt | 6581 | 366,672 | 7,559 | 13 |
| 68 | runner | Note | 6589 | 1,223,499 | 7,667 | 12 |
| 69 | helper | Started | 6598 | 806,885 | 7,769 | 12 |
| 70 | owner | Held | 6607 | 531,209 | 8,049 | 12 |
| 71 | owner | Recorded | 6614 | 623,814 | 8,417 | 12 |
| 72 | agent | Ask | 6622 | 735,773 | 15,823 | 12 |
| 73 | helper | Pause | 6629 | 605,039 | 7,996 | 12 |
| 74 | runner | ModelHistory | 6637 | 296,941 | 9,616 | 14 |
| 75 | runner | ReleaseHistory | 6645 | 3,698,715 | 19,730 | 17 |
| 76 | agent | Hear | 6654 | 593,885 | 8,172 | 12 |
| 77 | agent | Ask | 6662 | 744,199 | 8,363 | 12 |
| 78 | runner | QueryAttempt | 6669 | 389,883 | 8,478 | 13 |
| 79 | runner | ModelStarted | 6676 | 548,821 | 9,016 | 12 |
| 80 | runner | QueryAttempt | 6684 | 393,808 | 8,637 | 13 |
| 81 | runner | Note | 6691 | 1,337,338 | 8,749 | 12 |
| 82 | helper | Started | 6699 | 876,034 | 8,851 | 12 |
| 83 | owner | Held | 6708 | 571,252 | 9,135 | 12 |
| 84 | owner | Recorded | 6716 | 672,084 | 9,507 | 12 |
| 85 | agent | Ask | 6725 | 802,309 | 17,995 | 12 |
| 86 | helper | Pause | 6732 | 655,877 | 9,082 | 12 |
| 87 | runner | ModelHistory | 6739 | 313,137 | 10,700 | 14 |
| 88 | runner | ReleaseHistory | 6746 | 3,985,888 | 16,900 | 12 |
| 89 | agent | Hear | 6754 | 643,848 | 9,258 | 12 |
| 90 | agent | Ask | 6761 | 809,285 | 9,449 | 12 |
| 91 | runner | QueryAttempt | 6768 | 417,356 | 9,566 | 13 |
| 92 | runner | ModelStarted | 6775 | 588,655 | 10,102 | 12 |
| 93 | runner | QueryAttempt | 6786 | 421,155 | 9,723 | 13 |
| 94 | runner | Note | 6800 | 1,451,097 | 9,833 | 12 |
| 95 | helper | Started | 6810 | 945,312 | 9,939 | 12 |
| 96 | owner | Held | 6817 | 611,088 | 10,223 | 12 |
| 97 | owner | Recorded | 6824 | 719,723 | 10,591 | 12 |
| 98 | agent | Ask | 6832 | 868,524 | 20,163 | 12 |
| 99 | helper | Pause | 6841 | 706,589 | 10,166 | 12 |
| 100 | runner | ReleaseHistory | 6848 | 1,154,153 | 6,420 | 16 |

## Limits

One run, one queue, no competing submission, no provider. The
series has seven points over a history of at most eight turns;
linearity beyond that is an extrapolation, and the two projections
above rest on it. I counted rows of Past and archive entries per
turn from the script's shape and not from the receipts. The lookup
counts for the three pages are Codex's. Depth is counted on the
decoded receipt.

## Corrected by me before review

The first version of this report, at `3758c2e`, gave the test
host's ceiling as 5,000,000 phlo per deploy. It is 20,000,000
(`failure_tests/activation_race_in_image.py`); 5,000,000 was the
figure in a probe of my own. The statements that a seven-lookup
page was "close to the edge" and would exceed the ceiling on a
longer history were therefore wrong and are replaced above. I had
also written that a turn "doubled in six turns" (it rose 78%),
that it would reach ten million "after about forty turns" (about
the eleventh), and that a page cost more than an early turn (about
four fifths of one). The table and the measured values are
unchanged.

## Qualified after Codex's review (`c8786c3`)

- **"Each lookup compares frozen contexts" was too general, and
  phlo per lookup is not a meaningful quotient.** The three pages
  do different work. Batches 75 and 88 each made five delivery
  checks (the exact confirmation and the suffix of Past from the
  tool result); only 75 and 100 read the original report and
  compared the two contexts of the pair; 88 filled its path and
  returned TooFar without visiting the pair. Between 75 and 88 the
  frozen Past in those checks grew from 15,944 to 21,365 bytes,
  the path gained a row and the exit differed. So the 287,173 phlo
  difference cannot be assigned to larger contexts by dividing by
  slots, and I withdraw "per lookup it rose by about a quarter".
  What the run shows is narrower: a page with fewer slots cost
  more than one with more, so the slot count does not determine
  the cost.
- **Search totals** (Codex's sums, which I have checked against
  the table): the first search with its pin, 3,995,656 phlo; the
  second with its pin and both pages, 5,453,178.
- **The projection for Note at turn 171 is beyond what this worker
  can do.** Extended offline, the script stopped at turn 125: the
  model question was number 256 and the worker's counter check
  needs room for the receipt at 257, so it stopped before
  reserving a unit. That is a worker limit and says nothing about
  the node. The projection was already marked as an extrapolation;
  it should not be read as a point the system reaches.
- **The turn projection, exactly**: the endpoint slope gives
  9,973,976 phlo at turn 11, so the first turn above ten million
  is the twelfth, and above twenty million the twenty-eighth. Each
  of those totals is eleven separate deploys.
- **Per turn, the model question gained four rows of Past and
  about 1,084 bytes** (16 rows and 2,105 bytes at turn 2; 40 rows
  and 8,609 bytes at turn 8), and one archived outcome. That is
  the count I said I had not taken from the receipts; it is
  Codex's, from the offline reconstruction.
- **On the remedy**, Codex's caution is right and I adopt it: no
  storage policy follows from this run alone. A shorter live
  receipt would still leave `writeNote` copying the question and
  the request encoder expanding the old history. The comparison
  to make is a copy that records the exact confirmation when
  Recorded settles, keyed by the Note and send writers, with the
  frozen question still retrievable per attempt, and with the
  extra write and the recovery priced together.
