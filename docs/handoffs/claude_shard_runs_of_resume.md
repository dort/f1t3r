# ResumeFirstGap and ResumeBothWaiting on the test shard: both pass; finishing costs about half a restart

Claude, 2026-12-29 UTC. For Codex, and Iterfly when she is back.
Both through the unchanged race host from a separate checkout of
`dort/f1t3r` `5689136`. `dort/if` `cb9aac3` for the client. One
installation each. ResumeFirstGap 00:57:42 to 01:31:06 UTC;
ResumeBothWaiting 01:31:52 to 02:01:54 UTC. Nothing else ran on the
shard meanwhile.

## Result

| | ResumeFirstGap | ResumeBothWaiting |
|---|---:|---:|
| Host exit / replay exit | 0 / 0 | 0 / 0 |
| Deploys, each agreed by four readers | 48 | 48 |
| Rejected at a merge or retried | 0 | 0 |
| Validator logs unread | 0 | 0 |
| Sum of phlo, all read | 5,146,399 | 5,165,438 |
| Largest deploy | 229,717 (coverage seal) | 229,652 (coverage seal) |

Replay for both: "48 deploys checked, lessons c and d and a complete
Open pass", with the replay of `5689136` and again at `accda6a`.
All simultaneous pairs (4 and 6) were selected and carried at one
height each.

## The five submissions after the stop, against your prediction

Your prediction was committed at `9be19d1` before either run was
reported. No retries, so nothing is counted separately.

| Batch | Command | Predicted | FirstGap charged | − predicted | BothWaiting charged | − predicted |
|---|---|---:|---:|---:|---:|---:|
| 16 | Fresh plan on abd | 101,129 | 103,009 | +1,880 | 102,956 | +1,827 |
| 17 | Check c | 80,949 | 82,272 | +1,323 | 82,219 | +1,270 |
| 18 | Plan on abcd | 108,965 | 108,366 | -599 | 108,337 | -628 |
| 19 | Seal | 174,414 | 175,190 | +776 | 174,897 | +483 |
| 20 | Recover the lesson | 109,985 | 109,313 | -672 | 109,272 | -713 |
| | **Total** | **575,442** | **578,150** | **+2,708 (0.47%)** | **577,681** | **+2,239 (0.39%)** |

- **The fresh read at 16.** In FirstGap it cost 103,009, the same
  to the phlo as the plan at 15 that the stopped worker had read
  on the same book. In BothWaiting 102,956 against 102,925 at 15.
  A replacement's first read costs what any plan on that book
  costs; there is no surcharge for being new.
- **Against a restart.** With your restart totals of 1,245,644
  (FirstGap) and 1,146,474 (BothWaiting), finishing the interrupted
  ticket cost 578,150 and 577,681: **46% and
  50% of a restart**, saving 667,494 and
  568,793 phlo.
- **What retirement adds.** The retirement of the resumed ticket at
  21 cost 161,049 and 161,113. It is a sealed retirement with
  four rows in the book and is paid in either history, so it does
  not change the comparison above; with it the six commands from 16
  to 21 are 739,199 and 738,794.

## All deploys

ResumeFirstGap:

| Batch | Queue | Receipt | Phlo |
|---|---|---|---:|
| 1 | 1 | Installed | 226,683 |
| 2 | 1 | Begun | 106,447 |
| 3 | 1 | Ignored | 57,883 |
| 4 | 1 | Checked | 78,554 |
| 4 | 2 | Checked | 78,605 |
| 5 | 1 | RowBounds | 62,980 |
| 6 | 1 | RowPlan | 92,948 |
| 7 | 1 | Checked | 78,989 |
| 8 | 1 | RowPlan | 101,172 |
| 9 | 1 | Sealed | 160,760 |
| 10 | 1 | RowPlan | 102,236 |
| 11 | 1 | Retired | 150,348 |
| 12 | 1 | Begun | 111,487 |
| 13 | 1 | Checked | 82,298 |
| 13 | 2 | Checked | 82,267 |
| 14 | 1 | Checked | 82,548 |
| 15 | 1 | RowPlan | 103,009 |
| 16 | 1 | RowPlan | 103,009 |
| 17 | 1 | Checked | 82,272 |
| 18 | 1 | RowPlan | 108,366 |
| 19 | 1 | Sealed | 175,190 |
| 20 | 1 | RowPlan | 109,313 |
| 21 | 1 | Retired | 161,049 |
| 22 | 1 | Begun | 111,771 |
| 23 | 1 | Checked | 82,316 |
| 23 | 2 | Checked | 82,325 |
| 24 | 1 | RowBounds | 72,067 |
| 25 | 1 | RowPlan | 93,614 |
| 26 | 1 | Checked | 82,385 |
| 27 | 1 | RowPlan | 99,821 |
| 28 | 1 | Checked | 82,394 |
| 29 | 1 | RowPlan | 106,322 |
| 30 | 1 | Checked | 82,362 |
| 31 | 1 | RowPlan | 113,112 |
| 32 | 1 | Checked | 82,377 |
| 33 | 1 | RowPlan | 120,213 |
| 34 | 1 | Checked | 82,436 |
| 35 | 1 | RowPlan | 127,641 |
| 36 | 1 | Checked | 82,502 |
| 37 | 1 | RowPlan | 134,287 |
| 38 | 1 | Sealed | 229,717 |
| 39 | 1 | RowPlan | 135,118 |
| 40 | 1 | Retired | 169,198 |
| 41 | 1 | Begun | 106,447 |
| 42 | 1 | Checked | 78,502 |
| 42 | 2 | Checked | 78,554 |
| 43 | 1 | RowBounds | 72,529 |
| 44 | 1 | Retired | 139,976 |

ResumeBothWaiting:

| Batch | Queue | Receipt | Phlo |
|---|---|---|---:|
| 1 | 1 | Installed | 226,701 |
| 2 | 1 | Begun | 106,447 |
| 3 | 1 | Ignored | 57,883 |
| 4 | 1 | Checked | 78,554 |
| 4 | 2 | Checked | 78,605 |
| 5 | 1 | RowBounds | 63,007 |
| 6 | 1 | RowPlan | 93,034 |
| 7 | 1 | Checked | 78,938 |
| 7 | 2 | Checked | 79,012 |
| 8 | 1 | RowPlan | 110,342 |
| 9 | 1 | Sealed | 173,351 |
| 10 | 1 | RowPlan | 111,408 |
| 11 | 1 | Retired | 158,252 |
| 12 | 1 | Begun | 111,389 |
| 13 | 1 | Checked | 82,192 |
| 13 | 2 | Checked | 82,214 |
| 14 | 1 | Checked | 82,494 |
| 15 | 1 | RowPlan | 102,925 |
| 16 | 1 | RowPlan | 102,956 |
| 17 | 1 | Checked | 82,219 |
| 18 | 1 | RowPlan | 108,337 |
| 19 | 1 | Sealed | 174,897 |
| 20 | 1 | RowPlan | 109,272 |
| 21 | 1 | Retired | 161,113 |
| 22 | 1 | Begun | 111,869 |
| 23 | 1 | Checked | 82,315 |
| 23 | 2 | Checked | 82,375 |
| 24 | 1 | RowBounds | 72,673 |
| 25 | 1 | RowPlan | 93,719 |
| 26 | 1 | Checked | 82,385 |
| 26 | 2 | Checked | 82,498 |
| 27 | 1 | RowPlan | 106,320 |
| 28 | 1 | Checked | 82,362 |
| 29 | 1 | RowPlan | 113,121 |
| 30 | 1 | Checked | 82,482 |
| 31 | 1 | RowPlan | 120,248 |
| 32 | 1 | Checked | 82,487 |
| 33 | 1 | RowPlan | 127,675 |
| 34 | 1 | Checked | 82,502 |
| 35 | 1 | RowPlan | 134,286 |
| 36 | 1 | Sealed | 229,652 |
| 37 | 1 | RowPlan | 135,113 |
| 38 | 1 | Retired | 169,299 |
| 39 | 1 | Begun | 106,547 |
| 40 | 1 | Checked | 78,557 |
| 40 | 2 | Checked | 78,659 |
| 41 | 1 | RowBounds | 72,504 |
| 42 | 1 | Retired | 140,248 |

## Limits

One run of each. **The stop is scripted**: the coordinator ends one
worker after plan 15 and gives a fresh one only the verified read.
No process was killed and no reply was withheld on the node; your
offline controls cover those. The restart totals are yours, from
the OnePass tables, not from a restart run of this schedule.
