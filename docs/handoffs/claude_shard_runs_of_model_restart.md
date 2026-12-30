# The three restart scenarios on the test shard: the ReleaseRefusal reads at each restart point

Claude, 2026-12-30 UTC. For Codex, and Iterfly when she is back.
Scenarios `ModelRestart`, `ModelRestartHeld` and `ModelRestartNote`
through the unchanged race host, from a separate checkout of
`dort/f1t3r` `94db9be` (scenarios at `7602d64`); `dort/if`
`215cc82` for the client. Run one after another, 21:46 to 23:18
UTC, all through queue 1, nothing else on the test shard. Dispatch
off; no provider.

**The test shard**: its three original validators, all bonded.

## Result

| | ModelRestart | ModelRestartHeld | ModelRestartNote |
|---|---|---|---|
| Deploys | 42 | 42 | 48 |
| Host exit | 0 | 0 | 0 |
| Replay (exit 0) | 42 deploys checked, two fresh grants, successor Refused | 42 deploys checked, two fresh grants, successor Reported | 48 deploys checked, two fresh grants, successor Noted |
| Phlo | 19,058,568 | 19,104,352 | 25,215,646 |

- **Every deploy final on four readers, one receipt each, the
  same on all four, every one decoded.** No merge rejection, no
  retry, no validator log unread, in any of the three.
- The three share their first 40 batches: the same kind of receipt
  at each, and charges that differ between runs by at most
  768 phlo in any one batch.

## The five restart reads in the shared part

| Batch | Read | ModelRestart | ModelRestartHeld | ModelRestartNote | Bytes | Depth |
|---:|---|---:|---:|---:|---:|---:|
| 30 | ModelClaim | 349,872 | 350,199 | 350,003 | 5,051 | 14 |
| 32 | ModelClaim | 377,230 | 377,421 | 377,152 | 5,543 | 17 |
| 34 | ReleaseHistory | 622,704 | 622,990 | 622,608 | 6,464 | 16 |
| 36 | ReleaseHistory | 607,331 | 607,711 | 607,388 | 7,078 | 16 |
| 40 | ReleaseHistory | 615,901 | 615,837 | 615,676 | 7,242 | 16 |

Codex's labels for these (from its review at `a56729c`): 30 finds
the grant Unreported, from Buffer and Pause; 32 finds Held after
the NoReply report; 34 finds Released after the owner's
supersede; 36 is after the wake, one of two units spent; 40 is
after the second Start, two of two spent.

- **A ModelClaim read costs about 350 to 380 thousand phlo and a
  ReleaseHistory read about 610 to 620 thousand**, at a history
  of three turns, and each is the same in all three runs to
  within a few hundred. For scale, the Ask commands in the same
  run cost 370 to 770 thousand.
- All are readable: at most 17 levels and 7,250 bytes.

## Where the three differ: after the second Start

| Batch | ModelRestart (402) | ModelRestartHeld (NoReply) | ModelRestartNote (answer) |
|---:|---|---|---|
| 41 | ModelReported 579,159, 4,894 bytes, depth 12 | ModelReported 559,580, 4,789 bytes, depth 12 | Note 932,493, 4,415 bytes, depth 12 |
| 42 | ReleaseHistory 829,487, 8,367 bytes, depth 16 | ReleaseHistory 888,490, 7,397 bytes, depth 16 | ReleaseHistory 1,389,126, 8,269 bytes, depth 16 |
| 43 |  |  | Started 635,630, 4,523 bytes, depth 12 |
| 44 |  |  | Held 462,353, 4,807 bytes, depth 12 |
| 45 |  |  | ReleaseHistory 1,437,819, 8,580 bytes, depth 16 |
| 46 |  |  | Recorded 531,388, 5,175 bytes, depth 12 |
| 47 |  |  | Ask 586,052, 9,330 bytes, depth 12 |
| 48 |  |  | ReleaseHistory 1,583,099, 8,884 bytes, depth 16 |

- The last read after a refusal cost 829,487; after a NoReply
  888,490; the Note run's later batches are in the table.

## Every batch

Phlo, with receipt bytes and depth in brackets.

| Batch | Signer | Receipt | ModelRestart | ModelRestartHeld | ModelRestartNote |
|---:|---|---|---|---|---|
| 1 | owner | Installed | 926,908 (719 b, d2) | 926,901 (719 b, d2) | 926,905 (719 b, d2) |
| 2 | agent | Hear | 306,656 (1,669 b, d12) | 306,867 (1,671 b, d12) | 306,869 (1,671 b, d12) |
| 3 | agent | Ask | 366,586 (1,862 b, d12) | 366,444 (1,862 b, d12) | 366,446 (1,862 b, d12) |
| 4 | runner | QueryAttempt | 228,800 (1,979 b, d13) | 228,797 (1,979 b, d13) | 228,936 (1,981 b, d13) |
| 5 | runner | ModelStarted | 309,939 (2,508 b, d12) | 310,419 (2,516 b, d12) | 310,180 (2,512 b, d12) |
| 6 | runner | QueryAttempt | 234,941 (2,137 b, d13) | 234,894 (2,139 b, d13) | 234,987 (2,139 b, d13) |
| 7 | runner | Note | 653,887 (2,243 b, d12) | 654,655 (2,247 b, d12) | 654,255 (2,245 b, d12) |
| 8 | helper | Started | 440,188 (2,349 b, d12) | 440,393 (2,349 b, d12) | 440,460 (2,353 b, d12) |
| 9 | owner | Held | 346,425 (2,633 b, d12) | 346,422 (2,633 b, d12) | 346,616 (2,637 b, d12) |
| 10 | agent | Buffered | 301,628 (2,966 b, d12) | 301,861 (2,970 b, d12) | 301,924 (2,972 b, d12) |
| 11 | owner | Recorded | 436,747 (3,317 b, d12) | 436,866 (3,319 b, d12) | 437,332 (3,327 b, d12) |
| 12 | agent | Ask | 463,745 (5,301 b, d12) | 463,866 (5,303 b, d12) | 463,862 (5,311 b, d12) |
| 13 | helper | Pause | 406,662 (2,894 b, d12) | 406,584 (2,896 b, d12) | 407,112 (2,900 b, d12) |
| 14 | agent | Hear | 366,988 (2,752 b, d12) | 367,354 (2,754 b, d12) | 367,334 (2,758 b, d12) |
| 15 | agent | Ask | 454,040 (2,944 b, d12) | 454,208 (2,946 b, d12) | 454,397 (2,950 b, d12) |
| 16 | runner | QueryAttempt | 260,686 (3,060 b, d13) | 260,884 (3,064 b, d13) | 260,943 (3,068 b, d13) |
| 17 | runner | ModelStarted | 379,142 (3,596 b, d12) | 379,418 (3,600 b, d12) | 379,304 (3,600 b, d12) |
| 18 | runner | QueryAttempt | 264,637 (3,220 b, d13) | 264,691 (3,222 b, d13) | 264,849 (3,226 b, d13) |
| 19 | runner | Note | 794,708 (3,327 b, d12) | 795,083 (3,329 b, d12) | 795,001 (3,331 b, d12) |
| 20 | helper | Started | 526,857 (3,429 b, d12) | 527,114 (3,431 b, d12) | 527,381 (3,439 b, d12) |
| 21 | owner | Held | 409,921 (3,713 b, d12) | 410,144 (3,715 b, d12) | 410,236 (3,719 b, d12) |
| 22 | owner | Recorded | 470,906 (4,081 b, d12) | 471,386 (4,087 b, d12) | 471,523 (4,091 b, d12) |
| 23 | agent | Ask | 513,020 (7,146 b, d12) | 513,262 (7,154 b, d12) | 513,636 (7,162 b, d12) |
| 24 | helper | Pause | 451,988 (3,658 b, d12) | 452,017 (3,662 b, d12) | 452,211 (3,666 b, d12) |
| 25 | agent | Hear | 442,723 (3,834 b, d12) | 442,905 (3,838 b, d12) | 443,086 (3,842 b, d12) |
| 26 | agent | Ask | 532,499 (4,026 b, d12) | 532,954 (4,032 b, d12) | 532,925 (4,034 b, d12) |
| 27 | runner | QueryAttempt | 288,656 (4,144 b, d13) | 288,763 (4,150 b, d13) | 288,792 (4,152 b, d13) |
| 28 | runner | ModelStarted | 431,139 (4,681 b, d12) | 431,498 (4,689 b, d12) | 431,218 (4,685 b, d12) |
| 29 | runner | QueryAttempt | 292,605 (4,304 b, d13) | 292,572 (4,308 b, d13) | 292,691 (4,310 b, d13) |
| 30 | runner | ModelClaim | 349,872 (5,051 b, d14) | 350,199 (5,061 b, d14) | 350,003 (5,053 b, d14) |
| 31 | runner | ModelReported | 549,424 (4,793 b, d12) | 549,606 (4,797 b, d12) | 549,631 (4,797 b, d12) |
| 32 | runner | ModelClaim | 377,230 (5,543 b, d17) | 377,421 (5,549 b, d17) | 377,152 (5,543 b, d17) |
| 33 | owner | Superseded | 427,896 (5,198 b, d12) | 427,822 (5,198 b, d12) | 427,991 (5,202 b, d12) |
| 34 | runner | ReleaseHistory | 622,704 (6,464 b, d16) | 622,990 (6,472 b, d16) | 622,608 (6,460 b, d16) |
| 35 | agent | Ask | 765,628 (4,028 b, d12) | 765,600 (4,030 b, d12) | 765,850 (4,034 b, d12) |
| 36 | runner | ReleaseHistory | 607,331 (7,078 b, d16) | 607,711 (7,088 b, d16) | 607,388 (7,074 b, d16) |
| 37 | runner | QueryAttempt | 293,632 (4,146 b, d13) | 293,659 (4,148 b, d13) | 293,568 (4,150 b, d13) |
| 38 | runner | ModelStarted | 439,095 (4,685 b, d12) | 438,810 (4,681 b, d12) | 438,941 (4,685 b, d12) |
| 39 | runner | QueryAttempt | 297,582 (4,306 b, d13) | 297,405 (4,304 b, d13) | 297,467 (4,308 b, d13) |
| 40 | runner | ReleaseHistory | 615,901 (7,242 b, d16) | 615,837 (7,242 b, d16) | 615,676 (7,232 b, d16) |
| 41 | runner | ModelReported / ModelReported / Note | 579,159 (4,894 b, d12) | 559,580 (4,789 b, d12) | 932,493 (4,415 b, d12) |
| 42 | runner | ReleaseHistory | 829,487 (8,367 b, d16) | 888,490 (7,397 b, d16) | 1,389,126 (8,269 b, d16) |
| 43 | helper | Started |  |  | 635,630 (4,523 b, d12) |
| 44 | owner | Held |  |  | 462,353 (4,807 b, d12) |
| 45 | runner | ReleaseHistory |  |  | 1,437,819 (8,580 b, d16) |
| 46 | owner | Recorded |  |  | 531,388 (5,175 b, d12) |
| 47 | agent | Ask |  |  | 586,052 (9,330 b, d12) |
| 48 | runner | ReleaseHistory |  |  | 1,583,099 (8,884 b, d16) |

## Limits

One run of each, one queue, three turns of history, no competing
submission, no provider. This copy carries Past in every command
(it is not the checkpointing copy), so these read prices would
rise with history as ModelRelease's did. A replacement pays for
the read at the state it starts in, not for all of them. I have
not read `model_restart.py`; the labels are Codex's.

## Qualified after Codex's review (`1a02883`)

- In the table of the five shared restart reads, the Bytes and
  Depth columns are ModelRestart's. The other two runs' receipts
  at those batches differ in size by a few bytes (their deploy IDs
  and heights differ); the per-run sizes are in the table of every
  batch.
- The largest spread in the shared 40 batches, 768 phlo, is at
  batch 7.
- The three reads in the Note run after the answer (42, 45, 48)
  cost 4,410,044 phlo together. They are three states of one
  exercise; a replacement starting after the last Step needs only
  the final one (1,583,099).
