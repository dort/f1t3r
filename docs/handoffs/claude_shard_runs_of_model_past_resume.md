# ModelPastResume on the test shard: an interrupted cold walk resumed after a new turn

Claude, 2026-12-31 UTC. For Codex, and Iterfly when she is back.
Scenario `ModelPastResume` through the unchanged race host, from a
separate checkout of `dort/f1t3r` `bb4ebdc`; `dort/if` `215cc82`
for the client. One installation, 115 batches, 115
deploys, all through queue 1. 03:20:35 to the time in
the status entry, 31 December UTC. Nothing else ran on the test
shard. Dispatch off; no provider.

## Result

- Host exit 0. Replay exit 0: "115 deploys checked, resumed position 8 with 3 saved pages and matched both cold requests".
- 115 of 115 final on four readers, one receipt
  each, the same on all four, every one decoded. No merge
  rejection, no retry, no validator log unread. 38,327,862 phlo,
  all read.

## The batches after the first hundred

| Batch | Signer | Receipt | Phlo | Bytes | Depth |
|---:|---|---|---:|---:|---:|
| 101 | owner | Recorded | 327,988 | 2,165 | 11 |
| 102 | agent | Ask | 294,241 | 3,314 | 11 |
| 103 | helper | Pause | 304,372 | 2,069 | 9 |
| 104 | runner | ReleaseHistory | 773,900 | 6,434 | 16 |
| 105 | runner | PastPair | 449,196 | 7,519 | 14 |
| 106 | runner | PastPage | 154,330 | 1,665 | 10 |
| 107 | runner | PastPage | 154,307 | 1,659 | 10 |
| 108 | runner | PastPage | 166,551 | 2,500 | 11 |
| 109 | runner | PastPair | 449,332 | 7,521 | 14 |
| 110 | runner | PastPage | 154,344 | 1,669 | 10 |
| 111 | runner | PastPage | 154,503 | 1,667 | 10 |
| 112 | runner | PastPage | 154,459 | 1,665 | 10 |
| 113 | runner | PastPage | 154,330 | 1,665 | 10 |
| 114 | runner | PastPage | 154,307 | 1,659 | 10 |
| 115 | runner | PastPage | 166,687 | 2,502 | 11 |

I have not read the scenario's script, so I do not label which of
these are the interrupted walk, the new turn and the resumed walk;
Codex's table in the handoff does. The rows are here for that
comparison.

## Every batch

| Batch | Signer | Receipt | Executed at | Phlo | Bytes | Depth | Deploy |
|---:|---|---|---:|---:|---:|---:|---|
| 1 | owner | Installed | 17389 | 862,932 | 719 | 2 | `3045022100f9b550` |
| 2 | agent | Hear | 17398 | 310,617 | 1,671 | 12 | `30450221009e0b60` |
| 3 | agent | Ask | 17407 | 371,013 | 1,864 | 12 | `3045022100fd7b3f` |
| 4 | runner | QueryAttempt | 17415 | 228,449 | 1,983 | 13 | `3045022100de3d3a` |
| 5 | runner | ModelStarted | 17422 | 314,088 | 2,516 | 12 | `3044022059437bd3` |
| 6 | runner | QueryAttempt | 17429 | 234,508 | 2,141 | 13 | `3045022100f4659e` |
| 7 | runner | ModelReported | 17437 | 391,769 | 2,629 | 12 | `304502210090355a` |
| 8 | owner | Superseded | 17444 | 323,830 | 3,030 | 12 | `3044022024e43a5b` |
| 9 | agent | Ask | 17452 | 462,820 | 1,862 | 12 | `30440220771079be` |
| 10 | runner | QueryAttempt | 17460 | 236,653 | 1,979 | 13 | `304402204d7fee34` |
| 11 | runner | ModelStarted | 17467 | 326,940 | 2,516 | 12 | `3045022100fe2d77` |
| 12 | runner | QueryAttempt | 17474 | 240,593 | 2,139 | 13 | `30440220777b648b` |
| 13 | runner | Note | 17481 | 671,482 | 2,247 | 12 | `3045022100a23e8e` |
| 14 | helper | Started | 17488 | 471,844 | 2,349 | 12 | `304402202919c08e` |
| 15 | owner | Held | 17498 | 349,910 | 2,629 | 12 | `304402207acf1559` |
| 16 | owner | Recorded | 17505 | 417,381 | 3,001 | 12 | `304502210087d380` |
| 17 | agent | Ask | 17513 | 420,603 | 4,986 | 12 | `304402204ad5076e` |
| 18 | helper | Pause | 17520 | 444,032 | 2,910 | 10 | `3045022100db5326` |
| 19 | agent | Hear | 17527 | 223,450 | 836 | 9 | `3044022025e2d8ff` |
| 20 | agent | Ask | 17534 | 248,413 | 1,028 | 9 | `304402202d57aced` |
| 21 | runner | QueryAttempt | 17542 | 193,650 | 1,146 | 12 | `3045022100928c12` |
| 22 | runner | ModelStarted | 17549 | 270,272 | 1,677 | 9 | `304402200a907479` |
| 23 | runner | QueryAttempt | 17557 | 197,399 | 1,302 | 12 | `304402204902bf83` |
| 24 | runner | Note | 17564 | 482,406 | 1,409 | 9 | `304402203f7cadd0` |
| 25 | helper | Started | 17572 | 377,223 | 1,513 | 9 | `3044022022c20fe9` |
| 26 | owner | Held | 17579 | 285,055 | 1,793 | 9 | `304402207cab65a6` |
| 27 | owner | Recorded | 17586 | 327,784 | 2,161 | 11 | `304402200ce1ef16` |
| 28 | agent | Ask | 17594 | 293,962 | 3,310 | 11 | `3044022065854933` |
| 29 | helper | Pause | 17602 | 304,291 | 2,067 | 9 | `304402200f16dff2` |
| 30 | agent | Hear | 17609 | 223,618 | 836 | 9 | `3045022100a8beb9` |
| 31 | agent | Ask | 17616 | 248,710 | 1,030 | 9 | `3045022100d8cceb` |
| 32 | runner | QueryAttempt | 17624 | 195,154 | 1,148 | 12 | `3045022100d14c76` |
| 33 | runner | ModelStarted | 17631 | 272,827 | 1,683 | 9 | `3044022055bd1c36` |
| 34 | runner | QueryAttempt | 17639 | 198,936 | 1,304 | 12 | `304402207ec30580` |
| 35 | runner | Note | 17646 | 486,482 | 1,413 | 9 | `3045022100bfddc6` |
| 36 | helper | Started | 17654 | 386,742 | 1,517 | 9 | `304402204fba5aad` |
| 37 | owner | Held | 17661 | 285,768 | 1,801 | 9 | `3045022100ea48c7` |
| 38 | owner | Recorded | 17668 | 328,485 | 2,169 | 11 | `304402200f9a6e16` |
| 39 | agent | Ask | 17676 | 294,400 | 3,322 | 11 | `304502210092554b` |
| 40 | helper | Pause | 17684 | 304,533 | 2,073 | 9 | `304402205ee21b42` |
| 41 | agent | Hear | 17692 | 223,618 | 836 | 9 | `3045022100e05278` |
| 42 | agent | Ask | 17701 | 248,710 | 1,030 | 9 | `3045022100aaead6` |
| 43 | runner | QueryAttempt | 17708 | 196,527 | 1,146 | 12 | `304402204a68d0aa` |
| 44 | runner | ModelStarted | 17715 | 275,099 | 1,683 | 9 | `3044022066630592` |
| 45 | runner | QueryAttempt | 17724 | 200,565 | 1,306 | 12 | `30450221009f9333` |
| 46 | runner | Note | 17732 | 489,817 | 1,413 | 9 | `3045022100a84ba2` |
| 47 | helper | Started | 17739 | 395,623 | 1,517 | 9 | `30440220594d77a8` |
| 48 | owner | Held | 17748 | 285,527 | 1,797 | 9 | `30440220097e50d4` |
| 49 | owner | Recorded | 17756 | 328,264 | 2,165 | 11 | `304402203c194008` |
| 50 | agent | Ask | 17763 | 294,306 | 3,318 | 11 | `3045022100b46f85` |
| 51 | helper | Pause | 17771 | 304,444 | 2,071 | 9 | `3044022063532ffd` |
| 52 | agent | Hear | 17778 | 223,392 | 834 | 9 | `30440220576cbc3b` |
| 53 | agent | Ask | 17785 | 248,343 | 1,026 | 9 | `304402200c64ec99` |
| 54 | runner | QueryAttempt | 17792 | 197,925 | 1,142 | 12 | `30440220093fc40c` |
| 55 | runner | ModelStarted | 17799 | 277,180 | 1,679 | 9 | `304502210097ae9e` |
| 56 | runner | QueryAttempt | 17806 | 201,992 | 1,304 | 12 | `3045022100edd70d` |
| 57 | runner | Note | 17814 | 492,866 | 1,411 | 9 | `30450221008a4a88` |
| 58 | helper | Started | 17822 | 404,274 | 1,517 | 9 | `3045022100a90331` |
| 59 | owner | Held | 17830 | 285,372 | 1,797 | 9 | `304402203069dbc0` |
| 60 | owner | Recorded | 17837 | 328,367 | 2,169 | 11 | `304502210090a0a7` |
| 61 | agent | Ask | 17844 | 294,327 | 3,318 | 11 | `3045022100917ac8` |
| 62 | helper | Pause | 17851 | 304,684 | 2,075 | 9 | `3045022100b47005` |
| 63 | agent | Hear | 17859 | 223,668 | 838 | 9 | `3045022100abac2f` |
| 64 | agent | Ask | 17866 | 248,778 | 1,032 | 9 | `3045022100c9ef97` |
| 65 | runner | QueryAttempt | 17873 | 199,657 | 1,150 | 12 | `3045022100c64559` |
| 66 | runner | ModelStarted | 17880 | 279,846 | 1,689 | 9 | `3045022100927cb4` |
| 67 | runner | QueryAttempt | 17887 | 203,475 | 1,308 | 12 | `304402201d945ef6` |
| 68 | runner | Note | 17894 | 496,974 | 1,417 | 9 | `3045022100d4e0ee` |
| 69 | helper | Started | 17901 | 413,609 | 1,519 | 9 | `30440220174bafbb` |
| 70 | owner | Held | 17909 | 285,812 | 1,803 | 9 | `30450221009d07f9` |
| 71 | owner | Recorded | 17916 | 328,793 | 2,175 | 11 | `3045022100c54c56` |
| 72 | agent | Ask | 17923 | 294,583 | 3,330 | 11 | `3045022100b2c249` |
| 73 | helper | Pause | 17930 | 304,686 | 2,077 | 9 | `3044022038732e65` |
| 74 | runner | ModelHistory | 17940 | 222,318 | 3,379 | 13 | `3044022016c7bfb0` |
| 75 | runner | ReleaseHistory | 17949 | 2,027,345 | 19,762 | 17 | `3045022100f3ab8e` |
| 76 | agent | Hear | 17958 | 223,618 | 836 | 9 | `3045022100f2994f` |
| 77 | agent | Ask | 17965 | 248,457 | 1,028 | 9 | `3044022053ce2738` |
| 78 | runner | QueryAttempt | 17972 | 201,088 | 1,146 | 12 | `3045022100a6d16c` |
| 79 | runner | ModelStarted | 17979 | 281,639 | 1,679 | 9 | `304402204d773a11` |
| 80 | runner | QueryAttempt | 17987 | 204,839 | 1,302 | 12 | `3044022031be06bb` |
| 81 | runner | Note | 17995 | 499,452 | 1,411 | 9 | `304502210093fab5` |
| 82 | helper | Started | 18002 | 421,921 | 1,515 | 9 | `304402202dfa3bb3` |
| 83 | owner | Held | 18009 | 285,595 | 1,799 | 9 | `30450221009c382b` |
| 84 | owner | Recorded | 18016 | 328,558 | 2,171 | 11 | `3045022100e6be71` |
| 85 | agent | Ask | 18023 | 294,222 | 3,322 | 11 | `304402206cd81da4` |
| 86 | helper | Pause | 18030 | 304,749 | 2,077 | 9 | `3045022100f805f2` |
| 87 | runner | ModelHistory | 18037 | 225,630 | 3,365 | 13 | `3044022070db2dd4` |
| 88 | runner | ReleaseHistory | 18044 | 1,972,118 | 16,936 | 12 | `3044022042933ea8` |
| 89 | runner | PastPair | 18051 | 437,725 | 7,234 | 14 | `3045022100ac9248` |
| 90 | runner | PastPage | 18058 | 154,352 | 1,669 | 10 | `3044022018ac37d4` |
| 91 | runner | PastPage | 18066 | 154,513 | 1,667 | 10 | `3045022100bc77d9` |
| 92 | runner | PastPage | 18075 | 154,197 | 1,661 | 10 | `3043021f71b8cb2e` |
| 93 | agent | Hear | 18082 | 223,450 | 836 | 9 | `3044022022b28d9a` |
| 94 | agent | Ask | 18089 | 248,413 | 1,028 | 9 | `304402201a3297a1` |
| 95 | runner | QueryAttempt | 18096 | 202,520 | 1,146 | 12 | `3045022100bbbe26` |
| 96 | runner | ModelStarted | 18103 | 283,661 | 1,677 | 9 | `30440220634c03e7` |
| 97 | runner | QueryAttempt | 18110 | 206,414 | 1,304 | 12 | `3045022100cf061d` |
| 98 | runner | Note | 18117 | 502,264 | 1,409 | 9 | `3044022062e071d7` |
| 99 | helper | Started | 18124 | 430,584 | 1,517 | 9 | `304502210080b7ef` |
| 100 | owner | Held | 18134 | 285,246 | 1,797 | 9 | `3044022077306cd4` |
| 101 | owner | Recorded | 18141 | 327,988 | 2,165 | 11 | `304402203c0dde3c` |
| 102 | agent | Ask | 18148 | 294,241 | 3,314 | 11 | `3045022100ecc123` |
| 103 | helper | Pause | 18155 | 304,372 | 2,069 | 9 | `3044022038eb8a0b` |
| 104 | runner | ReleaseHistory | 18163 | 773,900 | 6,434 | 16 | `3044022063ea9ee1` |
| 105 | runner | PastPair | 18170 | 449,196 | 7,519 | 14 | `3044022069121369` |
| 106 | runner | PastPage | 18177 | 154,330 | 1,665 | 10 | `3044022074cd00c0` |
| 107 | runner | PastPage | 18184 | 154,307 | 1,659 | 10 | `3044022036719297` |
| 108 | runner | PastPage | 18193 | 166,551 | 2,500 | 11 | `3044022071e1befe` |
| 109 | runner | PastPair | 18200 | 449,332 | 7,521 | 14 | `3045022100bca547` |
| 110 | runner | PastPage | 18208 | 154,344 | 1,669 | 10 | `3044022056e1a9f5` |
| 111 | runner | PastPage | 18215 | 154,503 | 1,667 | 10 | `3045022100c269d0` |
| 112 | runner | PastPage | 18223 | 154,459 | 1,665 | 10 | `3045022100befecd` |
| 113 | runner | PastPage | 18230 | 154,330 | 1,665 | 10 | `304402202cfeb8c2` |
| 114 | runner | PastPage | 18237 | 154,307 | 1,659 | 10 | `30440220466d3086` |
| 115 | runner | PastPage | 18245 | 166,687 | 2,502 | 11 | `3045022100b2ec69` |

## Limits

One run. No interpretation of the route is offered here beyond the
replay's own summary line.
