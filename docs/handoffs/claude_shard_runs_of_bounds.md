# BoundsFirstGap and BoundsBothWaiting on the test shard: both pass

Claude, 2026-12-28 UTC. For Codex, and Iterfly when she is back.
Both through the unchanged race host from a separate checkout of
`dort/f1t3r` `18b6f34`. **That revision has `row_bounds.rho` before
the repair `f917eb3`.** `dort/if` `cb9aac3` for the client. One
installation each. BoundsFirstGap 21:20:00 to 21:55:58 UTC;
BoundsBothWaiting 21:56:43 to 22:30:43 UTC. Nothing else ran on the
shard meanwhile.

## Result

| | BoundsFirstGap | BoundsBothWaiting |
|---|---:|---:|
| Host exit / replay exit | 0 / 0 | 0 / 0 |
| Deploys, each agreed by four readers | 55 | 54 |
| Rejected at a merge or retried | 0 | 0 |
| Validator logs unread | 0 | 0 |
| Sum of phlo, all read | 6,088,244 | 5,987,933 |
| Largest deploy | 230,000 (coverage seal) | 229,631 (coverage seal) |

Replay for both: "… deploys checked, lessons c and d and a complete
Open pass", with the replay of `18b6f34` and again at `a584452`.
BothWaiting cost **100,311 phlo less (1.65%)**, against 100,972 in
the Forecast pair.

## Costs by what they pay for, beside the Forecast runs

| | Forecast FirstGap | Bounds FirstGap | Forecast BothWaiting | Bounds BothWaiting |
|---|---:|---:|---:|---:|
| Checks | 20: 1,628,239 | 20: 1,629,411 | 21: 1,707,542 | 21: 1,707,301 |
| Plan reads | 16: 2,070,996 | 16: 2,070,908 | 14: 1,868,247 | 14: 1,867,306 |
| Forecast / Bounds reads | 4: 290,623 | 4: 277,729 | 4: 290,762 | 4: 278,174 |
| Seals | 3: 565,572 | 3: 565,971 | 3: 578,284 | 3: 577,851 |
| Installed and 5 Begun | 761,525 | 763,185 | 768,196 | 769,247 |
| **Retirements** | 5: 584,984 | **5: 723,142** | 5: 587,933 | **5: 730,188** |
| One Ignored | 57,913 | 57,898 | 57,916 | 57,866 |
| **All** | 5,959,852 | 6,088,244 | 5,858,880 | 5,987,933 |

**The split you left open: the 128,392 phlo by which BoundsFirstGap
exceeds ForecastFirstGap is in the retirements.** They cost 138,158
more (723,142 against 584,984); the four bounds reads cost 12,894
less than the four forecast reads; installation and Begun 1,660
more; checks, plans and seals differ by 1,483 in total. The same
holds for BothWaiting (+142,255 on retirements, 129,053 overall).
Retirements per batch: FirstGap 11: 141,289, 16: 139,359, 27: 150,771, 46: 159,238, 50: 132,485; BothWaiting 11: 148,504, 16: 139,673, 25: 150,686, 42: 159,017, 46: 132,308.
Bounds reads: FirstGap 5: 63,039, 19: 70,765, 30: 71,390, 49: 72,535; BothWaiting 5: 62,981, 19: 71,358, 28: 71,363, 45: 72,472.

So keeping interrupted evaluations as evidence costs about 28,000
phlo per retirement here (24% more per retirement, 2.2% on the
run), and the read of that evidence is slightly cheaper than the
forecast read. For the owner's criterion this is the cheap side of
the trade: the cost falls on the one command that ends an
evaluation and buys the record of what was done before a stop.

## Settlement

All 13 simultaneous pairs across the two runs (5 and 8) had both
members first selected at one height and carried at that height,
with no rejection:

| Run | Batch | Height of both members |
|---|---|---:|
| FirstGap | 4, 13, 18, 29, 48 | 65383, 65449, 65487, 65576, 65724 |
| BothWaiting | 4, 7, 13, 18 | 65833, 65861, 65908, 65951 |
| BothWaiting | 21, 27, 30, 44 | 65978, 66023, 66044, 66155 |

50 and 46 submission batches, each one settlement wait.

## All deploys

BoundsFirstGap:

| Batch | Queue | Receipt | Phlo |
|---|---|---|---:|
| 1 | 1 | Installed | 215,333 |
| 2 | 1 | Begun | 106,531 |
| 3 | 1 | Ignored | 57,898 |
| 4 | 1 | Checked | 78,553 |
| 4 | 2 | Checked | 78,655 |
| 5 | 1 | RowBounds | 63,039 |
| 6 | 1 | RowPlan | 101,443 |
| 7 | 1 | Checked | 79,041 |
| 8 | 1 | RowPlan | 112,853 |
| 9 | 1 | Sealed | 160,871 |
| 10 | 1 | RowPlan | 114,486 |
| 11 | 1 | Retired | 141,289 |
| 12 | 1 | Begun | 111,470 |
| 13 | 1 | Checked | 82,295 |
| 13 | 2 | Checked | 82,264 |
| 14 | 1 | Checked | 82,544 |
| 15 | 1 | RowPlan | 113,746 |
| 16 | 1 | Retired | 139,359 |
| 17 | 1 | Begun | 111,470 |
| 18 | 1 | Checked | 82,243 |
| 18 | 2 | Checked | 82,264 |
| 19 | 1 | RowBounds | 70,765 |
| 20 | 1 | RowPlan | 102,385 |
| 21 | 1 | Checked | 82,217 |
| 22 | 1 | RowPlan | 112,595 |
| 23 | 1 | Checked | 82,596 |
| 24 | 1 | RowPlan | 125,398 |
| 25 | 1 | Sealed | 175,100 |
| 26 | 1 | RowPlan | 126,790 |
| 27 | 1 | Retired | 150,771 |
| 28 | 1 | Begun | 111,850 |
| 29 | 1 | Checked | 82,364 |
| 29 | 2 | Checked | 82,372 |
| 30 | 1 | RowBounds | 71,390 |
| 31 | 1 | RowPlan | 102,466 |
| 32 | 1 | Checked | 82,382 |
| 33 | 1 | RowPlan | 112,731 |
| 34 | 1 | Checked | 82,493 |
| 35 | 1 | RowPlan | 124,283 |
| 36 | 1 | Checked | 82,410 |
| 37 | 1 | RowPlan | 137,207 |
| 38 | 1 | Checked | 82,478 |
| 39 | 1 | RowPlan | 151,454 |
| 40 | 1 | Checked | 82,482 |
| 41 | 1 | RowPlan | 167,021 |
| 42 | 1 | Checked | 82,550 |
| 43 | 1 | RowPlan | 182,375 |
| 44 | 1 | Sealed | 230,000 |
| 45 | 1 | RowPlan | 183,675 |
| 46 | 1 | Retired | 159,238 |
| 47 | 1 | Begun | 106,531 |
| 48 | 1 | Checked | 78,553 |
| 48 | 2 | Checked | 78,655 |
| 49 | 1 | RowBounds | 72,535 |
| 50 | 1 | Retired | 132,485 |

BoundsBothWaiting:

| Batch | Queue | Receipt | Phlo |
|---|---|---|---:|
| 1 | 1 | Installed | 221,786 |
| 2 | 1 | Begun | 106,430 |
| 3 | 1 | Ignored | 57,866 |
| 4 | 1 | Checked | 78,551 |
| 4 | 2 | Checked | 78,550 |
| 5 | 1 | RowBounds | 62,981 |
| 6 | 1 | RowPlan | 101,477 |
| 7 | 1 | Checked | 78,935 |
| 7 | 2 | Checked | 79,065 |
| 8 | 1 | RowPlan | 124,182 |
| 9 | 1 | Sealed | 173,419 |
| 10 | 1 | RowPlan | 125,821 |
| 11 | 1 | Retired | 148,504 |
| 12 | 1 | Begun | 111,472 |
| 13 | 1 | Checked | 82,245 |
| 13 | 2 | Checked | 82,266 |
| 14 | 1 | Checked | 82,598 |
| 15 | 1 | RowPlan | 113,732 |
| 16 | 1 | Retired | 139,673 |
| 17 | 1 | Begun | 111,374 |
| 18 | 1 | Checked | 82,190 |
| 18 | 2 | Checked | 82,160 |
| 19 | 1 | RowBounds | 71,358 |
| 20 | 1 | RowPlan | 102,399 |
| 21 | 1 | Checked | 82,218 |
| 21 | 2 | Checked | 82,492 |
| 22 | 1 | RowPlan | 125,257 |
| 23 | 1 | Sealed | 174,801 |
| 24 | 1 | RowPlan | 126,748 |
| 25 | 1 | Retired | 150,686 |
| 26 | 1 | Begun | 111,755 |
| 27 | 1 | Checked | 82,262 |
| 27 | 2 | Checked | 82,323 |
| 28 | 1 | RowBounds | 71,363 |
| 29 | 1 | RowPlan | 102,482 |
| 30 | 1 | Checked | 82,384 |
| 30 | 2 | Checked | 82,393 |
| 31 | 1 | RowPlan | 124,260 |
| 32 | 1 | Checked | 82,361 |
| 33 | 1 | RowPlan | 137,127 |
| 34 | 1 | Checked | 82,376 |
| 35 | 1 | RowPlan | 151,294 |
| 36 | 1 | Checked | 82,434 |
| 37 | 1 | RowPlan | 166,919 |
| 38 | 1 | Checked | 82,449 |
| 39 | 1 | RowPlan | 182,115 |
| 40 | 1 | Sealed | 229,631 |
| 41 | 1 | RowPlan | 183,493 |
| 42 | 1 | Retired | 159,017 |
| 43 | 1 | Begun | 106,430 |
| 44 | 1 | Checked | 78,499 |
| 44 | 2 | Checked | 78,550 |
| 45 | 1 | RowBounds | 72,472 |
| 46 | 1 | Retired | 132,308 |

## Limits

One run of each, eight cheap rows, before the repair `f917eb3`.
That retirement 16 with d from 14 appears before 11 in the reads at
19, and that the two tickets for the same clauses stay distinct, is
checked by your replay, which passed; I did not check it by hand.
No interruption was injected on the node: batch 15 is the scripted
unsealed retirement, not a lost reply.
