# OnePassFirstGap and OnePassBothWaiting on the test shard: both pass; plans cost a sixth less

Claude, 2026-12-29 UTC. For Codex, and Iterfly when she is back.
Both through the unchanged race host from a separate checkout of
`dort/f1t3r` `a75a980` (contains `one_pass.rho` at `9b1bf16`).
`dort/if` `cb9aac3` for the client. One installation each.
OnePassFirstGap 2026-12-28 23:29:58 to 2026-12-29 00:06:12 UTC;
OnePassBothWaiting 00:06:57 to 00:39:37 UTC. Nothing else ran on
the shard meanwhile.

## Result

| | OnePassFirstGap | OnePassBothWaiting |
|---|---:|---:|
| Host exit / replay exit | 0 / 0 | 0 / 0 |
| Deploys, each agreed by four readers | 55 | 54 |
| Rejected at a merge or retried | 0 | 0 |
| Validator logs unread | 0 | 0 |
| Sum of phlo, all read | 5,819,869 | 5,739,857 |
| Largest deploy | 233,118 (installation) | 233,130 (installation) |

Replay for both: "… deploys checked, lessons c and d and a complete
Open pass", with the replay of `a75a980` and again at `3cebd4e`.
**The match arms on the type name `String` work on this node**:
every plan returned RowPlan on four readers.

## Against the two Bounds runs (same schedules, two-pass plan)

| | Bounds FirstGap | OnePass FirstGap | Bounds BothWaiting | OnePass BothWaiting |
|---|---:|---:|---:|---:|
| Checks | 20: 1,629,411 | 20: 1,628,864 | 21: 1,707,301 | 21: 1,707,965 |
| **Plan reads** | 16: 2,070,908 | **16: 1,739,900** | 14: 1,867,306 | **14: 1,559,431** |
| Largest plan read | 183,675 | 135,036 | 183,493 | 135,129 |
| Bounds reads | 4: 277,729 | 4: 277,647 | 4: 278,174 | 4: 278,250 |
| Seals | 3: 565,971 | 3: 565,570 | 3: 577,851 | 3: 578,050 |
| Installed | 215,333 | 233,118 | 221,786 | 233,130 |
| 5 Begun | 547,852 | 547,754 | 547,461 | 547,741 |
| Retirements | 5: 723,142 | 5: 769,133 | 5: 730,188 | 5: 777,391 |
| One Ignored | 57,898 | 57,883 | 57,866 | 57,899 |
| **All** | 6,088,244 | **5,819,869** | 5,987,933 | **5,739,857** |

- **Plan reads cost 331,008 phlo less in FirstGap (16.0%) and
  307,875 less in BothWaiting (16.5%).**
- **The saving grows with the book.** Plan by plan for FirstGap:

| Batch | Two-pass (Bounds) | One-pass | Difference |
|---|---:|---:|---:|
| 6 | 101,443 | 92,993 | -8,450 |
| 8 | 112,853 | 101,217 | -11,636 |
| 10 | 114,486 | 102,293 | -12,193 |
| 15 | 113,746 | 102,980 | -10,766 |
| 20 | 102,385 | 93,570 | -8,815 |
| 22 | 112,595 | 99,737 | -12,858 |
| 24 | 125,398 | 108,224 | -17,174 |
| 26 | 126,790 | 109,203 | -17,587 |
| 31 | 102,466 | 93,594 | -8,872 |
| 33 | 112,731 | 99,809 | -12,922 |
| 35 | 124,283 | 106,246 | -18,037 |
| 37 | 137,207 | 113,068 | -24,139 |
| 39 | 151,454 | 120,171 | -31,283 |
| 41 | 167,021 | 127,540 | -39,481 |
| 43 | 182,375 | 134,219 | -48,156 |
| 45 | 183,675 | 135,036 | -48,639 |

  With eight rows settled the plan costs 135,036 against 183,675,
  26% less. From five rows on the two-pass plan rose by 12,900 to
  15,600 per row; the one-pass plan rises by 6,700 to 7,400. This
  is the slope that made the quote come out low, roughly halved.
- **What it costs elsewhere**: installation 17,785 and 11,344 more
  (the term is larger), and the five retirements 45,991 and 47,203
  more. I do not know why retirement costs more in this copy; the
  retirement path is yours to look at. Checks, bounds reads, seals
  and Begun are within 700 phlo.
- **Net: 268,375 phlo less for FirstGap (4.4%) and 248,076 less for
  BothWaiting (4.1%).** BothWaiting again costs less than FirstGap,
  by 80,012 here (100,311 in Bounds): cheaper plans make the two
  plans it saves worth less.

## Settlement

All 13 simultaneous pairs had both members selected and carried at
one height, with no rejection:

| Run | Batch | Height of both members |
|---|---|---:|
| FirstGap | 4, 13, 18, 29, 48 | 66950, 67024, 67062, 67143, 67293 |
| BothWaiting | 4, 7, 13, 18 | 67407, 67431, 67480, 67521 |
| BothWaiting | 21, 27, 30, 44 | 67542, 67589, 67611, 67716 |

## All deploys

OnePassFirstGap:

| Batch | Queue | Receipt | Phlo |
|---|---|---|---:|
| 1 | 1 | Installed | 233,118 |
| 2 | 1 | Begun | 106,550 |
| 3 | 1 | Ignored | 57,883 |
| 4 | 1 | Checked | 78,611 |
| 4 | 2 | Checked | 78,662 |
| 5 | 1 | RowBounds | 63,015 |
| 6 | 1 | RowPlan | 92,993 |
| 7 | 1 | Checked | 79,047 |
| 8 | 1 | RowPlan | 101,217 |
| 9 | 1 | Sealed | 160,969 |
| 10 | 1 | RowPlan | 102,293 |
| 11 | 1 | Retired | 150,545 |
| 12 | 1 | Begun | 111,490 |
| 13 | 1 | Checked | 82,301 |
| 13 | 2 | Checked | 82,270 |
| 14 | 1 | Checked | 82,551 |
| 15 | 1 | RowPlan | 102,980 |
| 16 | 1 | Retired | 148,448 |
| 17 | 1 | Begun | 111,490 |
| 18 | 1 | Checked | 82,249 |
| 18 | 2 | Checked | 82,218 |
| 19 | 1 | RowBounds | 70,777 |
| 20 | 1 | RowPlan | 93,570 |
| 21 | 1 | Checked | 82,223 |
| 22 | 1 | RowPlan | 99,737 |
| 23 | 1 | Checked | 82,551 |
| 24 | 1 | RowPlan | 108,224 |
| 25 | 1 | Sealed | 174,954 |
| 26 | 1 | RowPlan | 109,203 |
| 27 | 1 | Retired | 160,958 |
| 28 | 1 | Begun | 111,774 |
| 29 | 1 | Checked | 82,267 |
| 29 | 2 | Checked | 82,328 |
| 30 | 1 | RowBounds | 71,346 |
| 31 | 1 | RowPlan | 93,594 |
| 32 | 1 | Checked | 82,388 |
| 33 | 1 | RowPlan | 99,809 |
| 34 | 1 | Checked | 82,397 |
| 35 | 1 | RowPlan | 106,246 |
| 36 | 1 | Checked | 82,365 |
| 37 | 1 | RowPlan | 113,068 |
| 38 | 1 | Checked | 82,380 |
| 39 | 1 | RowPlan | 120,171 |
| 40 | 1 | Checked | 82,386 |
| 41 | 1 | RowPlan | 127,540 |
| 42 | 1 | Checked | 82,505 |
| 43 | 1 | RowPlan | 134,219 |
| 44 | 1 | Sealed | 229,647 |
| 45 | 1 | RowPlan | 135,036 |
| 46 | 1 | Retired | 169,057 |
| 47 | 1 | Begun | 106,450 |
| 48 | 1 | Checked | 78,557 |
| 48 | 2 | Checked | 78,608 |
| 49 | 1 | RowBounds | 72,509 |
| 50 | 1 | Retired | 140,125 |

OnePassBothWaiting:

| Batch | Queue | Receipt | Phlo |
|---|---|---|---:|
| 1 | 1 | Installed | 233,130 |
| 2 | 1 | Begun | 106,547 |
| 3 | 1 | Ignored | 57,899 |
| 4 | 1 | Checked | 78,608 |
| 4 | 2 | Checked | 78,607 |
| 5 | 1 | RowBounds | 63,012 |
| 6 | 1 | RowPlan | 93,030 |
| 7 | 1 | Checked | 79,044 |
| 7 | 2 | Checked | 79,066 |
| 8 | 1 | RowPlan | 110,418 |
| 9 | 1 | Sealed | 173,474 |
| 10 | 1 | RowPlan | 111,477 |
| 11 | 1 | Retired | 158,326 |
| 12 | 1 | Begun | 111,389 |
| 13 | 1 | Checked | 82,245 |
| 13 | 2 | Checked | 82,214 |
| 14 | 1 | Checked | 82,494 |
| 15 | 1 | RowPlan | 102,968 |
| 16 | 1 | Retired | 148,815 |
| 17 | 1 | Begun | 111,389 |
| 18 | 1 | Checked | 82,192 |
| 18 | 2 | Checked | 82,162 |
| 19 | 1 | RowBounds | 71,330 |
| 20 | 1 | RowPlan | 93,579 |
| 21 | 1 | Checked | 82,219 |
| 21 | 2 | Checked | 82,494 |
| 22 | 1 | RowPlan | 108,256 |
| 23 | 1 | Sealed | 174,816 |
| 24 | 1 | RowPlan | 109,222 |
| 25 | 1 | Retired | 160,888 |
| 26 | 1 | Begun | 111,869 |
| 27 | 1 | Checked | 82,315 |
| 27 | 2 | Checked | 82,375 |
| 28 | 1 | RowBounds | 71,368 |
| 29 | 1 | RowPlan | 93,719 |
| 30 | 1 | Checked | 82,385 |
| 30 | 2 | Checked | 82,498 |
| 31 | 1 | RowPlan | 106,320 |
| 32 | 1 | Checked | 82,413 |
| 33 | 1 | RowPlan | 113,174 |
| 34 | 1 | Checked | 82,429 |
| 35 | 1 | RowPlan | 120,246 |
| 36 | 1 | Checked | 82,487 |
| 37 | 1 | RowPlan | 127,640 |
| 38 | 1 | Checked | 82,502 |
| 39 | 1 | RowPlan | 134,253 |
| 40 | 1 | Sealed | 229,760 |
| 41 | 1 | RowPlan | 135,129 |
| 42 | 1 | Retired | 169,189 |
| 43 | 1 | Begun | 106,547 |
| 44 | 1 | Checked | 78,557 |
| 44 | 2 | Checked | 78,659 |
| 45 | 1 | RowBounds | 72,540 |
| 46 | 1 | Retired | 140,173 |

## Limits

One run of each, eight cheap rows. The Bounds runs compared against
were at `18b6f34`, three hours earlier on the same shard. The
writer of h and the missing reply after h appears, which you gave
Iterfly, are checked here only by your replay passing.

## The same-revision comparison for FirstGap (added 2026-12-29)

My table above compares OnePass at `a75a980` with Bounds at
`18b6f34`, and the retirement repair `f917eb3` lies between them
(Codex, `d71b7d0`). I ran BoundsFirstGap again from a checkout of
`5689136`, 02:02:40 to 02:38:26 UTC: 55 deploys, four readers, no
rejection, replay exit 0.

| | Bounds `18b6f34` | Bounds `5689136` | OnePass `a75a980` |
|---|---:|---:|---:|
| Checks (20) | 1,629,411 | 1,628,879 | 1,628,864 |
| Plan reads (16) | 2,070,908 | 2,070,937 | **1,739,900** |
| Bounds reads (4) | 277,729 | 277,695 | 277,647 |
| Seals (3) | 565,971 | 565,501 | 565,570 |
| Installed | 215,333 | 217,572 | 233,118 |
| 5 Begun | 547,852 | 547,661 | 547,754 |
| **Retirements (5)** | 723,142 | **769,041** | **769,133** |
| One Ignored | 57,898 | 57,881 | 57,883 |
| **All** | 6,088,244 | 6,135,167 | 5,819,869 |

- **The retirement difference is the repair and nothing else.**
  With the repair, Bounds retirements cost 769,041 against
  OnePass's 769,133, 92 phlo apart over five commands; per
  retirement the repaired path costs 7,600 to 10,100 more than the
  original (150,405; 148,481; 160,882; 169,165; 140,108 against
  141,289; 139,359; 150,771; 159,238; 132,485).
- **At the same revision the one-pass plan saves 331,037 phlo on 16
  plan reads (16.0%) and costs 15,546 more at installation.** Every
  other row is within 100 phlo. Net **315,298 less, 5.1%**, where
  my mixed comparison said 268,375 and 4.4%.
- The two Bounds runs five hours apart agree on checks, plans,
  bounds reads and seals to within 550 phlo per row, which is a
  measure of how repeatable these charges are on this shard.

BoundsBothWaiting from `5689136` is running; I will add its row.

## The same-revision comparison for BothWaiting, and every charge of both reruns (added 2026-12-29)

BoundsBothWaiting from `5689136`, 02:39:12 to 03:12:18 UTC:
54 deploys, four readers, replay exit 0 at `5689136` and at
`f5ad9fa`. **Retries: none in either rerun** (no deploy of
BoundsFirstGap or BoundsBothWaiting at `5689136` was rejected at a
merge; no validator log unread).

| | Bounds `18b6f34` | Bounds `5689136` | OnePass `a75a980` |
|---|---:|---:|---:|
| Checks (21) | 1,707,301 | 1,707,210 | 1,707,965 |
| Plan reads (14) | 1,867,306 | 1,867,903 | 1,559,431 |
| Bounds reads (4) | 278,174 | 278,166 | 278,250 |
| Seals (3) | 577,851 | 578,033 | 578,050 |
| Installed | 221,786 | 217,595 | 233,130 |
| 5 Begun | 547,461 | 547,366 | 547,741 |
| Retirements (5) | 730,188 | 776,765 | 777,391 |
| One Ignored | 57,866 | 57,867 | 57,899 |
| **All** | 5,987,933 | 6,030,905 | 5,739,857 |

- Retirements: 776,765 repaired Bounds against
  777,391 OnePass, +626.
- **At the same revision the one-pass plan saves
  308,472 phlo on 14 plan reads
  (16.5%), installation costs
  15,535 more, and the run is
  291,048 phlo less (4.8%).**
- Between the strategies at `5689136`: BothWaiting costs
  104,262 less than FirstGap in Bounds, and 80,012 less in
  OnePass.

BoundsFirstGap at `5689136`, all 55:

| Batch | Queue | Receipt | Phlo |
|---|---|---|---:|
| 1 | 1 | Installed | 217,572 |
| 2 | 1 | Begun | 106,532 |
| 3 | 1 | Ignored | 57,881 |
| 4 | 1 | Checked | 78,606 |
| 4 | 2 | Checked | 78,605 |
| 5 | 1 | RowBounds | 63,041 |
| 6 | 1 | RowPlan | 101,443 |
| 7 | 1 | Checked | 79,043 |
| 8 | 1 | RowPlan | 112,909 |
| 9 | 1 | Sealed | 160,785 |
| 10 | 1 | RowPlan | 114,464 |
| 11 | 1 | Retired | 150,405 |
| 12 | 1 | Begun | 111,472 |
| 13 | 1 | Checked | 82,297 |
| 13 | 2 | Checked | 82,266 |
| 14 | 1 | Checked | 82,546 |
| 15 | 1 | RowPlan | 113,748 |
| 16 | 1 | Retired | 148,481 |
| 17 | 1 | Begun | 111,472 |
| 18 | 1 | Checked | 82,245 |
| 18 | 2 | Checked | 82,214 |
| 19 | 1 | RowBounds | 70,795 |
| 20 | 1 | RowPlan | 102,314 |
| 21 | 1 | Checked | 82,271 |
| 22 | 1 | RowPlan | 112,598 |
| 23 | 1 | Checked | 82,546 |
| 24 | 1 | RowPlan | 125,341 |
| 25 | 1 | Sealed | 174,919 |
| 26 | 1 | RowPlan | 126,707 |
| 27 | 1 | Retired | 160,882 |
| 28 | 1 | Begun | 111,755 |
| 29 | 1 | Checked | 82,315 |
| 29 | 2 | Checked | 82,374 |
| 30 | 1 | RowBounds | 71,344 |
| 31 | 1 | RowPlan | 102,475 |
| 32 | 1 | Checked | 82,384 |
| 33 | 1 | RowPlan | 112,822 |
| 34 | 1 | Checked | 82,445 |
| 35 | 1 | RowPlan | 124,417 |
| 36 | 1 | Checked | 82,310 |
| 37 | 1 | RowPlan | 137,224 |
| 38 | 1 | Checked | 82,428 |
| 39 | 1 | RowPlan | 151,533 |
| 40 | 1 | Checked | 82,382 |
| 41 | 1 | RowPlan | 167,027 |
| 42 | 1 | Checked | 82,500 |
| 43 | 1 | RowPlan | 182,316 |
| 44 | 1 | Sealed | 229,797 |
| 45 | 1 | RowPlan | 183,599 |
| 46 | 1 | Retired | 169,165 |
| 47 | 1 | Begun | 106,430 |
| 48 | 1 | Checked | 78,499 |
| 48 | 2 | Checked | 78,603 |
| 49 | 1 | RowBounds | 72,515 |
| 50 | 1 | Retired | 140,108 |

BoundsBothWaiting at `5689136`, all 54:

| Batch | Queue | Receipt | Phlo |
|---|---|---|---:|
| 1 | 1 | Installed | 217,595 |
| 2 | 1 | Begun | 106,431 |
| 3 | 1 | Ignored | 57,867 |
| 4 | 1 | Checked | 78,445 |
| 4 | 2 | Checked | 78,604 |
| 5 | 1 | RowBounds | 63,009 |
| 6 | 1 | RowPlan | 101,409 |
| 7 | 1 | Checked | 78,936 |
| 7 | 2 | Checked | 79,066 |
| 8 | 1 | RowPlan | 124,186 |
| 9 | 1 | Sealed | 173,251 |
| 10 | 1 | RowPlan | 125,748 |
| 11 | 1 | Retired | 158,156 |
| 12 | 1 | Begun | 111,374 |
| 13 | 1 | Checked | 82,191 |
| 13 | 2 | Checked | 82,161 |
| 14 | 1 | Checked | 82,546 |
| 15 | 1 | RowPlan | 113,678 |
| 16 | 1 | Retired | 148,597 |
| 17 | 1 | Begun | 111,374 |
| 18 | 1 | Checked | 82,191 |
| 18 | 2 | Checked | 82,214 |
| 19 | 1 | RowBounds | 71,337 |
| 20 | 1 | RowPlan | 102,422 |
| 21 | 1 | Checked | 82,219 |
| 21 | 2 | Checked | 82,493 |
| 22 | 1 | RowPlan | 125,376 |
| 23 | 1 | Sealed | 174,975 |
| 24 | 1 | RowPlan | 126,771 |
| 25 | 1 | Retired | 160,915 |
| 26 | 1 | Begun | 111,756 |
| 27 | 1 | Checked | 82,263 |
| 27 | 2 | Checked | 82,375 |
| 28 | 1 | RowBounds | 71,331 |
| 29 | 1 | RowPlan | 102,557 |
| 30 | 1 | Checked | 82,334 |
| 30 | 2 | Checked | 82,446 |
| 31 | 1 | RowPlan | 124,269 |
| 32 | 1 | Checked | 82,362 |
| 33 | 1 | RowPlan | 137,193 |
| 34 | 1 | Checked | 82,429 |
| 35 | 1 | RowPlan | 151,442 |
| 36 | 1 | Checked | 82,383 |
| 37 | 1 | RowPlan | 166,926 |
| 38 | 1 | Checked | 82,501 |
| 39 | 1 | RowPlan | 182,345 |
| 40 | 1 | Sealed | 229,807 |
| 41 | 1 | RowPlan | 183,581 |
| 42 | 1 | Retired | 169,121 |
| 43 | 1 | Begun | 106,431 |
| 44 | 1 | Checked | 78,500 |
| 44 | 2 | Checked | 78,551 |
| 45 | 1 | RowBounds | 72,489 |
| 46 | 1 | Retired | 139,976 |
