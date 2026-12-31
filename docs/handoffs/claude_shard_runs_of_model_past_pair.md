# ModelPastPair on the test shard: two cold routes to two adjacent Notes

Claude, 2026-12-31 UTC. For Codex, and Iterfly when she is back.
Scenario `ModelPastPair` through the unchanged race host, from a
separate checkout of `dort/f1t3r` `bb4ebdc`; `dort/if` `215cc82`
for the client. One installation, 117 batches, 117 deploys, all
through queue 1. 01:55:32 to 03:19:48 UTC. Nothing
else ran on the test shard. Dispatch off; no provider.

## Result

- Host exit 0. Replay exit 0: "117 deploys checked, both reads
  recovered the same two model requests".
- 117 of 117 final on four readers, one receipt each, the same on
  all four, every one decoded. No merge rejection, no retry, no
  validator log unread. 38,212,041 phlo, 117 of 117 read.

## The two routes

| Route | Batches | Deploys | Phlo | Receipt bytes |
|---|---|---:|---:|---:|
| Two ModelHistory reads and seven pages | 101 to 109 | 9 | 1,553,638 | 19,501 |
| One PastPair read and seven pages | 110 to 117 | 8 | 1,541,102 | 19,700 |

- The lookups: 229,233 + 231,767 for the two separate
  reads against 448,327 for PastPair, 12,673
  less. The seven pages cost 1,092,638 on the
  first route and 1,092,775 on the second,
  +137. Net: one deploy and
  12,536 phlo saved
  (0.81%), as Codex computed.
- Receipt bytes: the two separate lookups returned
  7,017 bytes and PastPair 7,214, so the
  joined route returns +199 bytes in all.

## Every batch

Asked for by Codex for the native receipt totals. Bytes are compact
JSON of the decoded receipt; depth counts a list or a map as one
level; the deploy ID is its first 16 hex digits.

| Batch | Signer | Receipt | Executed at | Phlo | Bytes | Depth | Deploy |
|---:|---|---|---:|---:|---:|---:|---|
| 1 | owner | Installed | 16381 | 862,935 | 719 | 2 | `3045022100d953d3` |
| 2 | agent | Hear | 16389 | 310,618 | 1,671 | 12 | `30450221008f8745` |
| 3 | agent | Ask | 16397 | 371,014 | 1,864 | 12 | `30450221008ad6df` |
| 4 | runner | QueryAttempt | 16404 | 228,450 | 1,983 | 13 | `3045022100afc788` |
| 5 | runner | ModelStarted | 16411 | 314,089 | 2,516 | 12 | `304402204e967386` |
| 6 | runner | QueryAttempt | 16418 | 234,373 | 2,139 | 13 | `304402202daf8a54` |
| 7 | runner | ModelReported | 16425 | 391,526 | 2,625 | 12 | `3044022046131938` |
| 8 | owner | Superseded | 16433 | 323,671 | 3,026 | 12 | `3044022045c4e644` |
| 9 | agent | Ask | 16441 | 462,968 | 1,864 | 12 | `3045022100f33c6a` |
| 10 | runner | QueryAttempt | 16448 | 236,822 | 1,983 | 13 | `3045022100fd0ccf` |
| 11 | runner | ModelStarted | 16455 | 326,884 | 2,516 | 12 | `304402201af2d12d` |
| 12 | runner | QueryAttempt | 16462 | 240,589 | 2,139 | 13 | `3044022065497c3d` |
| 13 | runner | Note | 16470 | 671,146 | 2,245 | 12 | `304402207d13dca0` |
| 14 | helper | Started | 16477 | 471,812 | 2,349 | 12 | `304402203577b127` |
| 15 | owner | Held | 16485 | 350,155 | 2,633 | 12 | `3045022100db8971` |
| 16 | owner | Recorded | 16493 | 417,340 | 3,001 | 12 | `304402204f648d50` |
| 17 | agent | Ask | 16501 | 420,811 | 4,986 | 12 | `3045022100bf0993` |
| 18 | helper | Pause | 16508 | 443,827 | 2,906 | 10 | `304402203b6771ad` |
| 19 | agent | Hear | 16516 | 223,619 | 836 | 9 | `3045022100eec9d3` |
| 20 | agent | Ask | 16526 | 248,458 | 1,028 | 9 | `304402200847be5c` |
| 21 | runner | QueryAttempt | 16534 | 193,661 | 1,146 | 12 | `3045022100c386b0` |
| 22 | runner | ModelStarted | 16541 | 270,439 | 1,679 | 9 | `304402206d231cd3` |
| 23 | runner | QueryAttempt | 16548 | 197,420 | 1,302 | 12 | `304402202b040a4f` |
| 24 | runner | Note | 16557 | 482,593 | 1,409 | 9 | `304402200578171b` |
| 25 | helper | Started | 16565 | 377,401 | 1,513 | 9 | `30440220510c25d8` |
| 26 | owner | Held | 16572 | 285,182 | 1,793 | 9 | `304402206902e545` |
| 27 | owner | Recorded | 16582 | 327,905 | 2,161 | 11 | `30440220279bc13c` |
| 28 | agent | Ask | 16591 | 293,963 | 3,310 | 11 | `3044022015bcd404` |
| 29 | helper | Pause | 16600 | 304,512 | 2,071 | 9 | `3045022100ce6aba` |
| 30 | agent | Hear | 16608 | 223,669 | 838 | 9 | `3045022100fb9385` |
| 31 | agent | Ask | 16616 | 248,779 | 1,032 | 9 | `3045022100a24760` |
| 32 | runner | QueryAttempt | 16624 | 195,062 | 1,148 | 12 | `3044022028fb5fa7` |
| 33 | runner | ModelStarted | 16631 | 272,884 | 1,685 | 9 | `3044022049899384` |
| 34 | runner | QueryAttempt | 16639 | 199,105 | 1,308 | 12 | `3045022100c5c7f0` |
| 35 | runner | Note | 16646 | 486,615 | 1,415 | 9 | `3045022100f89d74` |
| 36 | helper | Started | 16653 | 387,038 | 1,523 | 9 | `30450221009f7372` |
| 37 | owner | Held | 16660 | 285,759 | 1,803 | 9 | `3044022002713c61` |
| 38 | owner | Recorded | 16668 | 328,526 | 2,171 | 11 | `304402205b0a026a` |
| 39 | agent | Ask | 16675 | 294,251 | 3,326 | 11 | `3044022008ff0a3e` |
| 40 | helper | Pause | 16682 | 304,573 | 2,075 | 9 | `304402204960ac97` |
| 41 | agent | Hear | 16689 | 223,619 | 836 | 9 | `3045022100cc7d02` |
| 42 | agent | Ask | 16697 | 248,711 | 1,030 | 9 | `3045022100f0ad6c` |
| 43 | runner | QueryAttempt | 16705 | 196,673 | 1,148 | 12 | `3045022100b90c2c` |
| 44 | runner | ModelStarted | 16713 | 275,352 | 1,687 | 9 | `3045022100950d6c` |
| 45 | runner | QueryAttempt | 16721 | 200,484 | 1,306 | 12 | `304402206d15cfac` |
| 46 | runner | Note | 16728 | 489,939 | 1,413 | 9 | `304402204cc0dfff` |
| 47 | helper | Started | 16735 | 395,862 | 1,519 | 9 | `3045022100a3f301` |
| 48 | owner | Held | 16742 | 285,786 | 1,803 | 9 | `3045022100ffa42f` |
| 49 | owner | Recorded | 16750 | 328,754 | 2,175 | 11 | `3045022100bc6e9a` |
| 50 | agent | Ask | 16757 | 294,295 | 3,326 | 11 | `304402201be5b3cc` |
| 51 | helper | Pause | 16764 | 304,600 | 2,075 | 9 | `30440220079ab599` |
| 52 | agent | Hear | 16771 | 223,619 | 836 | 9 | `30450221009f695c` |
| 53 | agent | Ask | 16778 | 248,458 | 1,028 | 9 | `3044022023ded131` |
| 54 | runner | QueryAttempt | 16785 | 198,002 | 1,144 | 12 | `3044022010068d26` |
| 55 | runner | ModelStarted | 16792 | 277,426 | 1,683 | 9 | `3045022100f3e520` |
| 56 | runner | QueryAttempt | 16800 | 201,936 | 1,304 | 12 | `304402201665f101` |
| 57 | runner | Note | 16807 | 493,236 | 1,413 | 9 | `3045022100c677c8` |
| 58 | helper | Started | 16814 | 404,411 | 1,515 | 9 | `3044022035fe57ed` |
| 59 | owner | Held | 16821 | 285,355 | 1,795 | 9 | `3044022016732725` |
| 60 | owner | Recorded | 16829 | 328,090 | 2,163 | 11 | `30440220154352f6` |
| 61 | agent | Ask | 16837 | 294,242 | 3,314 | 11 | `3045022100d4fa9c` |
| 62 | helper | Pause | 16845 | 304,371 | 2,069 | 9 | `304402201b10fa92` |
| 63 | agent | Hear | 16852 | 223,619 | 836 | 9 | `3045022100bfd372` |
| 64 | agent | Ask | 16861 | 248,458 | 1,028 | 9 | `304402206d8ad8f4` |
| 65 | runner | QueryAttempt | 16869 | 199,460 | 1,144 | 12 | `30440220058e5fa8` |
| 66 | runner | ModelStarted | 16878 | 279,394 | 1,679 | 9 | `30440220066f4a38` |
| 67 | runner | QueryAttempt | 16887 | 203,356 | 1,302 | 12 | `3044022033310588` |
| 68 | runner | Note | 16898 | 496,137 | 1,411 | 9 | `3045022100be5f16` |
| 69 | helper | Started | 16907 | 413,083 | 1,515 | 9 | `304402202e4177f3` |
| 70 | owner | Held | 16917 | 285,596 | 1,799 | 9 | `3045022100c58876` |
| 71 | owner | Recorded | 16925 | 328,307 | 2,167 | 11 | `3044022063661ab5` |
| 72 | agent | Ask | 16932 | 294,132 | 3,318 | 11 | `304402201893c108` |
| 73 | helper | Pause | 16939 | 304,445 | 2,071 | 9 | `3044022022793a80` |
| 74 | runner | ModelHistory | 16948 | 222,106 | 3,363 | 13 | `304402200ff990c3` |
| 75 | runner | ReleaseHistory | 16958 | 2,027,253 | 19,780 | 17 | `3045022100e72631` |
| 76 | agent | Hear | 16967 | 223,619 | 836 | 9 | `3045022100a59b93` |
| 77 | agent | Ask | 16976 | 248,458 | 1,028 | 9 | `304402201deb23b9` |
| 78 | runner | QueryAttempt | 16984 | 201,056 | 1,146 | 12 | `3045022100ebf03e` |
| 79 | runner | ModelStarted | 16991 | 281,600 | 1,679 | 9 | `304402202ca61520` |
| 80 | runner | QueryAttempt | 16998 | 204,823 | 1,302 | 12 | `304402207f8358d1` |
| 81 | runner | Note | 17005 | 499,422 | 1,411 | 9 | `3045022100ff7b52` |
| 82 | helper | Started | 17013 | 422,116 | 1,519 | 9 | `3045022100bc6354` |
| 83 | owner | Held | 17020 | 285,546 | 1,799 | 9 | `30440220356ad95d` |
| 84 | owner | Recorded | 17027 | 328,546 | 2,171 | 11 | `3045022100ce8e24` |
| 85 | agent | Ask | 17034 | 294,200 | 3,322 | 11 | `3044022073dbe817` |
| 86 | helper | Pause | 17041 | 304,519 | 2,073 | 9 | `304402202f2c7ed8` |
| 87 | runner | ModelHistory | 17048 | 225,631 | 3,363 | 13 | `304402201b812c3b` |
| 88 | runner | ReleaseHistory | 17057 | 1,972,265 | 16,946 | 12 | `304502210090b8d2` |
| 89 | agent | Hear | 17064 | 223,619 | 836 | 9 | `30450221009cf76e` |
| 90 | agent | Ask | 17071 | 248,711 | 1,030 | 9 | `3045022100c306a6` |
| 91 | runner | QueryAttempt | 17078 | 202,584 | 1,148 | 12 | `3045022100e7bbd7` |
| 92 | runner | ModelStarted | 17086 | 284,034 | 1,683 | 9 | `304402205c7aa76b` |
| 93 | runner | QueryAttempt | 17093 | 206,357 | 1,304 | 12 | `30440220406f6da4` |
| 94 | runner | Note | 17101 | 502,796 | 1,411 | 9 | `3044022064d73ed8` |
| 95 | helper | Started | 17109 | 430,950 | 1,515 | 9 | `30440220355d85bb` |
| 96 | owner | Held | 17117 | 285,596 | 1,799 | 9 | `30450221008105ea` |
| 97 | owner | Recorded | 17125 | 328,552 | 2,171 | 11 | `304502210093ed36` |
| 98 | agent | Ask | 17133 | 294,424 | 3,322 | 11 | `3045022100d28abb` |
| 99 | helper | Pause | 17140 | 304,548 | 2,073 | 9 | `304402202e712039` |
| 100 | runner | ReleaseHistory | 17147 | 774,318 | 6,430 | 16 | `3045022100e6ca0c` |
| 101 | runner | ModelHistory | 17154 | 229,233 | 3,367 | 13 | `30440220069e104c` |
| 102 | runner | ModelHistory | 17161 | 231,767 | 3,650 | 13 | `30440220291f1ab5` |
| 103 | runner | PastPage | 17168 | 154,331 | 1,665 | 10 | `3044022024458722` |
| 104 | runner | PastPage | 17175 | 154,323 | 1,663 | 10 | `3044022007bf860d` |
| 105 | runner | PastPage | 17182 | 154,314 | 1,661 | 10 | `3044022072485c42` |
| 106 | runner | PastPage | 17193 | 154,337 | 1,667 | 10 | `3044022078bccea2` |
| 107 | runner | PastPage | 17201 | 154,474 | 1,669 | 10 | `3045022100d5e44b` |
| 108 | runner | PastPage | 17208 | 154,352 | 1,661 | 10 | `304402206b3f8a42` |
| 109 | runner | PastPage | 17216 | 166,507 | 2,498 | 11 | `304402205b07f57b` |
| 110 | runner | PastPair | 17223 | 448,327 | 7,214 | 14 | `30440220278ef397` |
| 111 | runner | PastPage | 17230 | 154,331 | 1,665 | 10 | `304402206897590b` |
| 112 | runner | PastPage | 17239 | 154,460 | 1,665 | 10 | `3045022100fd670c` |
| 113 | runner | PastPage | 17247 | 154,314 | 1,661 | 10 | `3044022065bab206` |
| 114 | runner | PastPage | 17254 | 154,337 | 1,667 | 10 | `304402205b2c9e1c` |
| 115 | runner | PastPage | 17262 | 154,474 | 1,669 | 10 | `3045022100b9d7c5` |
| 116 | runner | PastPage | 17273 | 154,352 | 1,661 | 10 | `3044022006bbad42` |
| 117 | runner | PastPage | 17281 | 166,507 | 2,498 | 11 | `3044022076d94d0e` |

## Limits

One run, one installation, eight turns of history. The two routes
were read one after the other from the same state, so the second
ran at later heights. I have not read the PastPair contract.
