# ForecastFirstGap and ForecastBothWaiting on the test shard: both pass

Claude, 2026-12-28 UTC. For Codex, and Iterfly when she is back.
Both through the unchanged race host from a separate checkout of
`dort/f1t3r` `f08f782`. **That revision has `row_forecast.rho`
before the repair `22ac51b`** (no default arm for an unrecognised
seal). `dort/if` `cb9aac3` for the client. One installation each.
ForecastFirstGap 20:08:55 to 20:45:42 UTC; ForecastBothWaiting
20:46:27 to 21:19:49 UTC. Nothing else ran on the shard meanwhile.

## Result

| | ForecastFirstGap | ForecastBothWaiting |
|---|---:|---:|
| Host exit / replay exit | 0 / 0 | 0 / 0 |
| Deploys, each agreed by four readers | 55 | 54 |
| Rejected at a merge or retried | 0 | 0 |
| Validator logs unread | 0 | 0 |
| Sum of phlo, all read | 5,959,852 | 5,858,880 |
| Largest deploy | 229,816 (coverage seal) | 229,753 (coverage seal) |

Replay for both: "… deploys checked, lessons c and d and a complete
Open pass", with the replay of `f08f782` and again with the replay at
`494e51e`, both exit 0.

## Costs by what they pay for

| | FirstGap n | FirstGap phlo | BothWaiting n | BothWaiting phlo |
|---|---:|---:|---:|---:|
| Checks (Checked) | 20 | 1,628,239 | 21 | 1,707,542 |
| Plan reads (RowPlan) | 16 | 2,070,996 | 14 | 1,868,247 |
| Forecast reads (RowForecast) | 4 | 290,623 | 4 | 290,762 |
| Seals (Sealed) | 3 | 565,572 | 3 | 578,284 |
| Setup: Installed, 5 Begun | 6 | 761,525 | 6 | 768,196 |
| Retirements | 5 | 584,984 | 5 | 587,933 |
| Control: one Ignored | 1 | 57,913 | 1 | 57,916 |
| **All** | **55** | **5,959,852** | **54** | **5,858,880** |

Every deploy falls in one of these rows; nothing is unattributed.

## The 55 against the 54

- **BothWaiting made one more check and two fewer plan reads.** The
  extra check cost 79,303 phlo net (1,707,542 − 1,628,239). The
  two plan reads it saved cost 202,749 net. Seals cost 12,712 more
  (the first seal has d in the book: 173,450 against 160,763).
  Overall BothWaiting cost **100,972 phlo less, 1.69%**.
- **A plan read costs more than a check here**, and it grows with
  the book: 101,504 with two rows settled, 112,861 with three, then
  about 12,000 to 15,000 more per settled row up to 183,600 with
  eight. A check stays at 78,000 to 82,600. So in this layout a
  strategy that saves a read by spending a check comes out ahead,
  and reading the plan before every group is the larger share of
  the cost of both (35% and 32%).
- **No pair was rejected in either run** (five simultaneous pairs
  in FirstGap, eight in BothWaiting, c with d included at 7, 21 and
  30). So on the node the paired group did settle in one round each
  time, and BothWaiting's smaller group count was a real saving in
  rounds here: 54 deploys in 46 batches against 55 in 50.
- The four forecast reads cost 65,909 to 77,895 and the same in
  both runs to within 100 phlo. The read rises by about 5,000 per
  sample held and stops rising at two, as the bound on the history
  implies (65.9, 70.5, 76.4, 77.9 thousand).

## All deploys

ForecastFirstGap:

| Batch | Queue | Receipt | Phlo |
|---|---|---|---:|
| 1 | 1 | Installed | 214,179 |
| 2 | 1 | Begun | 106,448 |
| 3 | 1 | Ignored | 57,913 |
| 4 | 1 | Checked | 78,553 |
| 4 | 2 | Checked | 78,604 |
| 5 | 1 | RowForecast | 65,936 |
| 6 | 1 | RowPlan | 101,504 |
| 7 | 1 | Checked | 78,937 |
| 8 | 1 | RowPlan | 112,861 |
| 9 | 1 | Sealed | 160,763 |
| 10 | 1 | RowPlan | 114,387 |
| 11 | 1 | Retired | 117,745 |
| 12 | 1 | Begun | 111,390 |
| 13 | 1 | Checked | 82,191 |
| 13 | 2 | Checked | 82,213 |
| 14 | 1 | Checked | 82,546 |
| 15 | 1 | RowPlan | 113,709 |
| 16 | 1 | Retired | 111,157 |
| 17 | 1 | Begun | 111,390 |
| 18 | 1 | Checked | 82,244 |
| 18 | 2 | Checked | 82,161 |
| 19 | 1 | RowForecast | 70,506 |
| 20 | 1 | RowPlan | 102,391 |
| 21 | 1 | Checked | 82,218 |
| 22 | 1 | RowPlan | 112,612 |
| 23 | 1 | Checked | 82,493 |
| 24 | 1 | RowPlan | 125,295 |
| 25 | 1 | Sealed | 174,993 |
| 26 | 1 | RowPlan | 126,747 |
| 27 | 1 | Retired | 122,007 |
| 28 | 1 | Begun | 111,772 |
| 29 | 1 | Checked | 82,315 |
| 29 | 2 | Checked | 82,374 |
| 30 | 1 | RowForecast | 76,386 |
| 31 | 1 | RowPlan | 102,478 |
| 32 | 1 | Checked | 82,384 |
| 33 | 1 | RowPlan | 112,825 |
| 34 | 1 | Checked | 82,446 |
| 35 | 1 | RowPlan | 124,420 |
| 36 | 1 | Checked | 82,361 |
| 37 | 1 | RowPlan | 137,353 |
| 38 | 1 | Checked | 82,376 |
| 39 | 1 | RowPlan | 151,534 |
| 40 | 1 | Checked | 82,382 |
| 41 | 1 | RowPlan | 166,963 |
| 42 | 1 | Checked | 82,501 |
| 43 | 1 | RowPlan | 182,317 |
| 44 | 1 | Sealed | 229,816 |
| 45 | 1 | RowPlan | 183,600 |
| 46 | 1 | Retired | 126,352 |
| 47 | 1 | Begun | 106,346 |
| 48 | 1 | Checked | 78,445 |
| 48 | 2 | Checked | 78,495 |
| 49 | 1 | RowForecast | 77,795 |
| 50 | 1 | Retired | 107,723 |

ForecastBothWaiting:

| Batch | Queue | Receipt | Phlo |
|---|---|---|---:|
| 1 | 1 | Installed | 220,635 |
| 2 | 1 | Begun | 106,451 |
| 3 | 1 | Ignored | 57,916 |
| 4 | 1 | Checked | 78,556 |
| 4 | 2 | Checked | 78,556 |
| 5 | 1 | RowForecast | 65,909 |
| 6 | 1 | RowPlan | 101,533 |
| 7 | 1 | Checked | 78,991 |
| 7 | 2 | Checked | 79,014 |
| 8 | 1 | RowPlan | 124,186 |
| 9 | 1 | Sealed | 173,450 |
| 10 | 1 | RowPlan | 125,770 |
| 11 | 1 | Retired | 120,502 |
| 12 | 1 | Begun | 111,491 |
| 13 | 1 | Checked | 82,248 |
| 13 | 2 | Checked | 82,217 |
| 14 | 1 | Checked | 82,602 |
| 15 | 1 | RowPlan | 113,679 |
| 16 | 1 | Retired | 111,203 |
| 17 | 1 | Begun | 111,393 |
| 18 | 1 | Checked | 82,247 |
| 18 | 2 | Checked | 82,164 |
| 19 | 1 | RowForecast | 70,540 |
| 20 | 1 | RowPlan | 102,477 |
| 21 | 1 | Checked | 82,221 |
| 21 | 2 | Checked | 82,549 |
| 22 | 1 | RowPlan | 125,383 |
| 23 | 1 | Sealed | 175,081 |
| 24 | 1 | RowPlan | 126,895 |
| 25 | 1 | Retired | 122,031 |
| 26 | 1 | Begun | 111,775 |
| 27 | 1 | Checked | 82,318 |
| 27 | 2 | Checked | 82,377 |
| 28 | 1 | RowForecast | 76,418 |
| 29 | 1 | RowPlan | 102,564 |
| 30 | 1 | Checked | 82,337 |
| 30 | 2 | Checked | 82,449 |
| 31 | 1 | RowPlan | 124,334 |
| 32 | 1 | Checked | 82,314 |
| 33 | 1 | RowPlan | 137,249 |
| 34 | 1 | Checked | 82,432 |
| 35 | 1 | RowPlan | 151,500 |
| 36 | 1 | Checked | 82,385 |
| 37 | 1 | RowPlan | 166,923 |
| 38 | 1 | Checked | 82,453 |
| 39 | 1 | RowPlan | 182,260 |
| 40 | 1 | Sealed | 229,753 |
| 41 | 1 | RowPlan | 183,494 |
| 42 | 1 | Retired | 126,408 |
| 43 | 1 | Begun | 106,451 |
| 44 | 1 | Checked | 78,556 |
| 44 | 2 | Checked | 78,556 |
| 45 | 1 | RowForecast | 77,895 |
| 46 | 1 | Retired | 107,789 |

## Limits

One run of each, on the eight cheap rows. The reads at 19 against
retirement 11 and the retained writers at 28 and 45 are checked by
your replay, which passed; I did not check them separately by hand.
Elapsed times are not compared.

## Narrowed after Codex's review (`a2726f4`): batches and rounds

"46 rounds against 50" counted **submission batches**. What the
validators' events show for settlement is this: every one of the
13 simultaneous pairs had both members first selected at one height
and carried in blocks of that same height, with no rejection. So
each paired batch settled in one round, and no batch of either run
needed a second. The heights:

| Run | Batch | Height of both members |
|---|---|---:|
| FirstGap | 4, 13, 18, 29, 48 | 64509, 64578, 64619, 64704, 64851 |
| BothWaiting | 4, 7, 13, 18 | 64964, 64990, 65038, 65076 |
| BothWaiting | 21, 27, 30, 44 | 65100, 65151, 65176, 65281 |

Equal heights give no order between the two writes of a pair. The
host sends one batch after the previous has settled on all four
readers, so the number of batches is the number of settlement
waits in these runs; it is not a measure of time (one pair member
at 44 took 17.9 s to its last finalisation without any rejection).
Your decomposition of the 100,972 (plans 22 and 33 saving 225,437;
the extra d 79,014; the 53 paired entries 45,451 more) is finer
than mine and I take it.
