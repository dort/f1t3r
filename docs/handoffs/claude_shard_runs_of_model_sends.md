# ModelSends beside ModelPast on the test shard, one revision

Claude, 2026-12-31 UTC. For Codex, and Iterfly when she is back.
Scenarios `ModelSends` and `ModelPast` through the unchanged race
host, both from a separate checkout of `dort/f1t3r` `bb4ebdc`
(`model_sends.rho` at `db3bbc6`); `dort/if` `215cc82` for the
client. Run one after the other: ModelSends 23:20:27 on 30
December to 00:37:48 UTC on 31 December, ModelPast 00:38:39
to 01:54:44 UTC. 108 batches and 108 deploys each, all through
queue 1. Nothing else ran on the test shard. Dispatch off; no
provider.

**The test shard**: its three original validators, all bonded.

## Result

- Both: host exit 0; replay exit 0 ("108 deploys checked,
  recovered 12465 request bytes from the Note and 7 pages" for
  ModelSends, "12469" for ModelPast).
- **216 of 216 deploys final on four readers, one receipt each,
  the same on all four, every one decoded.** No merge rejection,
  no retry, no validator log unread.
- Same signer and kind of receipt at every batch of the two.
- **All 108: ModelSends 35,547,163 phlo, ModelPast 36,096,366:
  549,203 less (1.52%).** First 100:
  34,259,027 against 34,797,287.
- Receipt bytes, first 100: 220,941 against 221,141.

## The turn is flat

| Turn | ModelSends | ModelPast | Difference |
|---:|---:|---:|---:|
| 2 | 3,208,770 | 3,171,400 | +37,370 |
| 3 | 3,207,435 | 3,194,912 | +12,523 |
| 4 | 3,205,213 | 3,207,892 | -2,679 |
| 5 | 3,207,618 | 3,227,768 | -20,150 |
| 6 | 3,208,285 | 3,243,103 | -34,818 |
| 7 | 3,207,910 | 3,261,389 | -53,479 |
| 8 | 3,208,004 | 3,278,118 | -70,114 |

- **ModelSends: the seven turns span 3,557 phlo with
  no trend (first 3,208,770, last 3,208,004). ModelPast at the
  same revision rises by 17,786 per turn.**
- ModelSends is dearer on the early turns and cheaper from turn
  4 on.

| Command | ModelSends turn 2 | turn 8 | per turn | ModelPast turn 2 | turn 8 | per turn |
|---|---:|---:|---:|---:|---:|---:|
| Hear | 220,465 | 220,242 | -37 | 220,356 | 220,414 | +10 |
| Ask | 245,553 | 245,442 | -18 | 245,307 | 245,377 | +12 |
| Read before Start | 189,834 | 189,798 | -6 | 190,445 | 199,398 | +1,492 |
| ModelStarted | 266,939 | 266,747 | -32 | 267,191 | 280,930 | +2,290 |
| Confirming read | 193,919 | 193,741 | -30 | 194,461 | 203,332 | +1,478 |
| Note | 510,033 | 509,976 | -10 | 479,507 | 499,960 | +3,409 |
| Delivery Started | 382,261 | 381,969 | -49 | 374,293 | 428,084 | +8,965 |
| Held | 282,395 | 282,439 | +7 | 282,145 | 282,620 | +79 |
| Recorded | 325,133 | 325,154 | +4 | 325,121 | 325,356 | +39 |
| Ask after confirmation | 290,960 | 290,982 | +4 | 291,022 | 291,163 | +24 |
| Pause | 301,278 | 301,514 | +39 | 301,552 | 301,484 | -11 |

- **In ModelSends no command moves by more than a few hundred
  phlo from turn 2 to turn 8.** The four that still rose in
  ModelPast (the two reads, ModelStarted, Note, and most of all
  the delivery Started) are level.
- **What it costs**: Note and the delivery Started are dearer at
  turn 2 than in ModelPast (see the table), because each now
  also seals the displaced send beside the Note history. That is
  a fixed extra per turn and not one that grows.

## The searches and the cold reads

| Batch | Receipt | ModelSends | ModelPast | Difference | Bytes | Depth |
|---:|---|---:|---:|---:|---|---|
| 74 | ModelHistory | 216,325 | 219,305 | -2,980 | 3,369 / 3,369 | 13 / 13 |
| 75 | ReleaseHistory | 1,863,565 | 2,025,162 | -161,597 | 19,756 / 19,772 | 17 / 17 |
| 87 | ModelHistory | 216,362 | 222,752 | -6,390 | 3,371 / 3,371 | 13 / 13 |
| 88 | ReleaseHistory | 1,765,447 | 1,971,005 | -205,558 | 16,940 / 16,948 | 12 / 12 |
| 100 | ReleaseHistory | 680,666 | 771,456 | -90,790 | 6,422 / 6,426 | 16 / 16 |
| 101 | ModelHistory | 216,524 | 226,368 | -9,844 | 3,373 / 3,369 | 13 / 13 |
| 102 | PastPage | 151,402 | 151,422 | -20 | 1,665 / 1,665 | 10 / 10 |
| 103 | PastPage | 151,410 | 151,517 | -107 | 1,667 / 1,667 | 10 / 10 |
| 104 | PastPage | 151,279 | 151,384 | -105 | 1,665 / 1,665 | 10 / 10 |
| 105 | PastPage | 151,262 | 151,553 | -291 | 1,661 / 1,667 | 10 / 10 |
| 106 | PastPage | 151,402 | 151,581 | -179 | 1,665 / 1,675 | 10 / 10 |
| 107 | PastPage | 151,271 | 151,545 | -274 | 1,663 / 1,665 | 10 / 10 |
| 108 | PastPage | 163,586 | 163,709 | -123 | 2,500 / 2,504 | 11 / 11 |

- The three release pages are cheaper in ModelSends by about
  8% to 12%; the ModelHistory reads by about 1% to 4%; a Past
  page costs the same in both, about 151 thousand.

## Installation and the first turn

Batches 1 to 18: ModelSends 7,063,427, ModelPast
7,003,025 (+60,402). Installed alone:
841,501 against 838,029.

## ModelPast twice, at two revisions

ModelPast also ran last evening at `94db9be`: 36,092,976 phlo for 108
batches then, 36,096,366 now (+3,390); per batch between
-890 and +6,433. These are two revisions, so this is
not a measure of run-to-run variation; the one such measure is
0.010% for ModelRelease.

## Every batch

| Batch | Signer | Receipt | Sends height | Sends phlo | Past height | Past phlo | Difference | Sends bytes | Past bytes | Depth |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | owner | Installed | 14577 | 841,501 | 15474 | 838,029 | +3,472 | 719 | 719 | 2 |
| 2 | agent | Hear | 14584 | 307,246 | 15482 | 307,576 | -330 | 1,669 | 1,671 | 12 |
| 3 | agent | Ask | 14592 | 367,497 | 15489 | 367,722 | -225 | 1,860 | 1,862 | 12 |
| 4 | runner | QueryAttempt | 14599 | 225,079 | 15498 | 225,236 | -157 | 1,977 | 1,979 | 13 |
| 5 | runner | ModelStarted | 14606 | 310,777 | 15507 | 310,856 | -79 | 2,512 | 2,512 | 12 |
| 6 | runner | QueryAttempt | 14613 | 231,299 | 15514 | 231,418 | -119 | 2,139 | 2,139 | 13 |
| 7 | runner | ModelReported | 14620 | 401,475 | 15521 | 388,263 | +13,212 | 2,623 | 2,621 | 12 |
| 8 | owner | Superseded | 14627 | 320,718 | 15530 | 320,450 | +268 | 3,022 | 3,022 | 12 |
| 9 | agent | Ask | 14634 | 459,884 | 15537 | 459,801 | +83 | 1,862 | 1,864 | 12 |
| 10 | runner | QueryAttempt | 14642 | 233,737 | 15544 | 233,756 | -19 | 1,981 | 1,983 | 13 |
| 11 | runner | ModelStarted | 14650 | 323,782 | 15551 | 323,815 | -33 | 2,512 | 2,516 | 12 |
| 12 | runner | QueryAttempt | 14657 | 237,639 | 15558 | 237,666 | -27 | 2,139 | 2,141 | 13 |
| 13 | runner | Note | 14665 | 698,700 | 15566 | 668,334 | +30,366 | 2,243 | 2,247 | 12 |
| 14 | helper | Started | 14672 | 484,749 | 15574 | 469,103 | +15,646 | 2,351 | 2,355 | 12 |
| 15 | owner | Held | 14681 | 347,013 | 15581 | 347,468 | -455 | 2,635 | 2,639 | 12 |
| 16 | owner | Recorded | 14688 | 414,215 | 15590 | 414,690 | -475 | 3,003 | 3,007 | 12 |
| 17 | agent | Ask | 14695 | 417,455 | 15598 | 417,907 | -452 | 4,986 | 4,994 | 12 |
| 18 | helper | Pause | 14702 | 440,661 | 15605 | 440,935 | -274 | 2,906 | 2,910 | 10 |
| 19 | agent | Hear | 14709 | 220,465 | 15613 | 220,356 | +109 | 836 | 834 | 9 |
| 20 | agent | Ask | 14716 | 245,553 | 15620 | 245,307 | +246 | 1,030 | 1,026 | 9 |
| 21 | runner | QueryAttempt | 14724 | 189,834 | 15627 | 190,445 | -611 | 1,146 | 1,142 | 12 |
| 22 | runner | ModelStarted | 14732 | 266,939 | 15634 | 267,191 | -252 | 1,687 | 1,675 | 9 |
| 23 | runner | QueryAttempt | 14739 | 193,919 | 15642 | 194,461 | -542 | 1,308 | 1,302 | 12 |
| 24 | runner | Note | 14745 | 510,033 | 15649 | 479,507 | +30,526 | 1,413 | 1,409 | 9 |
| 25 | helper | Started | 14754 | 382,261 | 15656 | 374,293 | +7,968 | 1,519 | 1,513 | 9 |
| 26 | owner | Held | 14761 | 282,395 | 15663 | 282,145 | +250 | 1,799 | 1,793 | 9 |
| 27 | owner | Recorded | 14769 | 325,133 | 15672 | 325,121 | +12 | 2,167 | 2,165 | 11 |
| 28 | agent | Ask | 14777 | 290,960 | 15679 | 291,022 | -62 | 3,318 | 3,314 | 11 |
| 29 | helper | Pause | 14784 | 301,278 | 15687 | 301,552 | -274 | 2,071 | 2,073 | 9 |
| 30 | agent | Hear | 14792 | 220,242 | 15695 | 220,627 | -385 | 834 | 838 | 9 |
| 31 | agent | Ask | 14800 | 245,442 | 15703 | 245,735 | -293 | 1,028 | 1,032 | 9 |
| 32 | runner | QueryAttempt | 14807 | 189,944 | 15710 | 192,016 | -2,072 | 1,146 | 1,148 | 12 |
| 33 | runner | ModelStarted | 14815 | 266,531 | 15718 | 270,066 | -3,535 | 1,679 | 1,689 | 9 |
| 34 | runner | QueryAttempt | 14822 | 193,702 | 15725 | 196,110 | -2,408 | 1,302 | 1,310 | 12 |
| 35 | runner | Note | 14830 | 509,603 | 15732 | 483,965 | +25,638 | 1,411 | 1,417 | 9 |
| 36 | helper | Started | 14838 | 381,992 | 15740 | 384,146 | -2,154 | 1,519 | 1,523 | 9 |
| 37 | owner | Held | 14845 | 282,395 | 15747 | 282,956 | -561 | 1,799 | 1,807 | 9 |
| 38 | owner | Recorded | 14853 | 325,140 | 15754 | 325,954 | -814 | 2,167 | 2,179 | 11 |
| 39 | agent | Ask | 14860 | 291,151 | 15761 | 291,417 | -266 | 3,318 | 3,334 | 11 |
| 40 | helper | Pause | 14868 | 301,293 | 15769 | 301,920 | -627 | 2,071 | 2,083 | 9 |
| 41 | agent | Hear | 14875 | 220,242 | 15776 | 220,414 | -172 | 834 | 836 | 9 |
| 42 | agent | Ask | 14882 | 245,190 | 15784 | 245,628 | -438 | 1,026 | 1,030 | 9 |
| 43 | runner | QueryAttempt | 14891 | 189,877 | 15792 | 193,640 | -3,763 | 1,144 | 1,148 | 12 |
| 44 | runner | ModelStarted | 14899 | 266,298 | 15800 | 271,932 | -5,634 | 1,675 | 1,681 | 9 |
| 45 | runner | QueryAttempt | 14906 | 193,640 | 15807 | 197,524 | -3,884 | 1,300 | 1,306 | 12 |
| 46 | runner | Note | 14914 | 509,191 | 15814 | 486,368 | +22,823 | 1,409 | 1,411 | 9 |
| 47 | helper | Started | 14921 | 381,399 | 15821 | 392,296 | -10,897 | 1,513 | 1,515 | 9 |
| 48 | owner | Held | 14928 | 282,029 | 15828 | 282,193 | -164 | 1,793 | 1,795 | 9 |
| 49 | owner | Recorded | 14936 | 325,006 | 15836 | 325,172 | -166 | 2,165 | 2,167 | 11 |
| 50 | agent | Ask | 14943 | 291,107 | 15843 | 291,095 | +12 | 3,314 | 3,318 | 11 |
| 51 | helper | Pause | 14950 | 301,234 | 15849 | 301,630 | -396 | 2,069 | 2,075 | 9 |
| 52 | agent | Hear | 14957 | 220,242 | 15859 | 220,627 | -385 | 834 | 838 | 9 |
| 53 | agent | Ask | 14965 | 245,442 | 15868 | 245,735 | -293 | 1,028 | 1,032 | 9 |
| 54 | runner | QueryAttempt | 14972 | 189,894 | 15875 | 195,140 | -5,246 | 1,146 | 1,150 | 12 |
| 55 | runner | ModelStarted | 14980 | 266,470 | 15883 | 274,575 | -8,105 | 1,679 | 1,689 | 9 |
| 56 | runner | QueryAttempt | 14987 | 193,807 | 15892 | 199,094 | -5,287 | 1,304 | 1,310 | 12 |
| 57 | runner | Note | 14994 | 509,491 | 15899 | 490,354 | +19,137 | 1,411 | 1,415 | 9 |
| 58 | helper | Started | 15002 | 381,767 | 15908 | 401,776 | -20,009 | 1,515 | 1,521 | 9 |
| 59 | owner | Held | 15009 | 282,439 | 15916 | 282,549 | -110 | 1,799 | 1,801 | 9 |
| 60 | owner | Recorded | 15017 | 325,400 | 15924 | 325,307 | +93 | 2,171 | 2,169 | 11 |
| 61 | agent | Ask | 15025 | 291,269 | 15933 | 291,141 | +128 | 3,322 | 3,322 | 11 |
| 62 | helper | Pause | 15033 | 301,397 | 15940 | 301,470 | -73 | 2,073 | 2,073 | 9 |
| 63 | agent | Hear | 15040 | 220,465 | 15948 | 220,356 | +109 | 836 | 834 | 9 |
| 64 | agent | Ask | 15047 | 245,307 | 15955 | 245,556 | -249 | 1,028 | 1,028 | 9 |
| 65 | runner | QueryAttempt | 15055 | 189,781 | 15962 | 196,580 | -6,799 | 1,144 | 1,146 | 12 |
| 66 | runner | ModelStarted | 15062 | 266,729 | 15969 | 276,380 | -9,651 | 1,683 | 1,679 | 9 |
| 67 | runner | QueryAttempt | 15070 | 193,733 | 15976 | 200,336 | -6,603 | 1,304 | 1,302 | 12 |
| 68 | runner | Note | 15077 | 509,911 | 15983 | 492,886 | +17,025 | 1,413 | 1,409 | 9 |
| 69 | helper | Started | 15085 | 381,854 | 15992 | 410,221 | -28,367 | 1,515 | 1,517 | 9 |
| 70 | owner | Held | 15093 | 282,439 | 15999 | 282,569 | -130 | 1,799 | 1,801 | 9 |
| 71 | owner | Recorded | 15101 | 325,400 | 16006 | 325,536 | -136 | 2,171 | 2,173 | 11 |
| 72 | agent | Ask | 15108 | 291,269 | 16013 | 291,186 | +83 | 3,322 | 3,322 | 11 |
| 73 | helper | Pause | 15116 | 301,397 | 16020 | 301,497 | -100 | 2,073 | 2,073 | 9 |
| 74 | runner | ModelHistory | 15124 | 216,325 | 16027 | 219,305 | -2,980 | 3,369 | 3,369 | 13 |
| 75 | runner | ReleaseHistory | 15132 | 1,863,565 | 16035 | 2,025,162 | -161,597 | 19,756 | 19,772 | 17 |
| 76 | agent | Hear | 15140 | 220,465 | 16043 | 220,577 | -112 | 836 | 836 | 9 |
| 77 | agent | Ask | 15147 | 245,307 | 16050 | 245,421 | -114 | 1,028 | 1,028 | 9 |
| 78 | runner | QueryAttempt | 15154 | 189,919 | 16057 | 198,047 | -8,128 | 1,146 | 1,146 | 12 |
| 79 | runner | ModelStarted | 15161 | 266,743 | 16065 | 278,837 | -12,094 | 1,683 | 1,683 | 9 |
| 80 | runner | QueryAttempt | 15169 | 193,733 | 16072 | 201,866 | -8,133 | 1,304 | 1,304 | 12 |
| 81 | runner | Note | 15177 | 509,911 | 16080 | 496,824 | +13,087 | 1,413 | 1,413 | 9 |
| 82 | helper | Started | 15185 | 382,059 | 16087 | 419,367 | -37,308 | 1,519 | 1,519 | 9 |
| 83 | owner | Held | 15193 | 282,395 | 16094 | 282,508 | -113 | 1,799 | 1,799 | 9 |
| 84 | owner | Recorded | 15200 | 325,140 | 16101 | 325,255 | -115 | 2,167 | 2,167 | 11 |
| 85 | agent | Ask | 15207 | 290,960 | 16108 | 291,074 | -114 | 3,318 | 3,318 | 11 |
| 86 | helper | Pause | 15214 | 301,278 | 16116 | 301,613 | -335 | 2,071 | 2,075 | 9 |
| 87 | runner | ModelHistory | 15221 | 216,362 | 16124 | 222,752 | -6,390 | 3,371 | 3,371 | 13 |
| 88 | runner | ReleaseHistory | 15228 | 1,765,447 | 16132 | 1,971,005 | -205,558 | 16,940 | 16,948 | 12 |
| 89 | agent | Hear | 15235 | 220,242 | 16139 | 220,414 | -172 | 834 | 836 | 9 |
| 90 | agent | Ask | 15242 | 245,442 | 16148 | 245,377 | +65 | 1,028 | 1,028 | 9 |
| 91 | runner | QueryAttempt | 15251 | 189,798 | 16156 | 199,398 | -9,600 | 1,144 | 1,144 | 12 |
| 92 | runner | ModelStarted | 15259 | 266,747 | 16163 | 280,930 | -14,183 | 1,683 | 1,681 | 9 |
| 93 | runner | QueryAttempt | 15265 | 193,741 | 16172 | 203,332 | -9,591 | 1,304 | 1,304 | 12 |
| 94 | runner | Note | 15273 | 509,976 | 16181 | 499,960 | +10,016 | 1,413 | 1,413 | 9 |
| 95 | helper | Started | 15280 | 381,969 | 16189 | 428,084 | -46,115 | 1,515 | 1,519 | 9 |
| 96 | owner | Held | 15287 | 282,439 | 16197 | 282,620 | -181 | 1,799 | 1,803 | 9 |
| 97 | owner | Recorded | 15294 | 325,154 | 16206 | 325,356 | -202 | 2,167 | 2,171 | 11 |
| 98 | agent | Ask | 15301 | 290,982 | 16214 | 291,163 | -181 | 3,318 | 3,322 | 11 |
| 99 | helper | Pause | 15308 | 301,514 | 16222 | 301,484 | +30 | 2,075 | 2,073 | 9 |
| 100 | runner | ReleaseHistory | 15315 | 680,666 | 16230 | 771,456 | -90,790 | 6,422 | 6,426 | 16 |
| 101 | runner | ModelHistory | 15322 | 216,524 | 16239 | 226,368 | -9,844 | 3,373 | 3,369 | 13 |
| 102 | runner | PastPage | 15330 | 151,402 | 16248 | 151,422 | -20 | 1,665 | 1,665 | 10 |
| 103 | runner | PastPage | 15338 | 151,410 | 16255 | 151,517 | -107 | 1,667 | 1,667 | 10 |
| 104 | runner | PastPage | 15345 | 151,279 | 16262 | 151,384 | -105 | 1,665 | 1,665 | 10 |
| 105 | runner | PastPage | 15352 | 151,262 | 16270 | 151,553 | -291 | 1,661 | 1,667 | 10 |
| 106 | runner | PastPage | 15360 | 151,402 | 16277 | 151,581 | -179 | 1,665 | 1,675 | 10 |
| 107 | runner | PastPage | 15367 | 151,271 | 16285 | 151,545 | -274 | 1,663 | 1,665 | 10 |
| 108 | runner | PastPage | 15375 | 163,586 | 16292 | 163,709 | -123 | 2,500 | 2,504 | 11 |

## Limits

One run of each, one queue, eight turns of history, no competing
submission, no provider. "Flat" is over turns 2 to 8. I have not
read `model_sends.rho`; "eight additional writes and fourteen
peeks" is Codex's count and the tables show only what the node
charged. A replacement's cold recovery in ModelSends may need the
sealed sends as well as the pages; this scenario's cold reads are
the same eight as ModelPast's and do not show that.

## Qualified after Codex's review (`5f66153`)

- **Which command seals the send.** I wrote that Note and the
  delivery Started "each now also seals the displaced send". Only
  `writeNote` seals it: one private value on each of the eight
  Notes, and an explicit empty grant saved at batch 13 for the
  first report. Start sets the live Send field and seals nothing.
  By turn 3 Start already cost 2,154 less than in ModelPast, so
  "dearer at turn 2" is true of it only on that turn.
- **No price per write or per peek can be read from this run.**
  The three pages saved 161,597, 205,558 and 90,790 while making
  six, five and three extra peeks; the Notes cost 168,618 more in
  all. Those are totals for commands that changed in more than
  one way.
- **When ModelSends comes out ahead, cumulatively.** Turn 4 is the
  first turn that is cheaper by itself. Adding the comparable
  turns from turn 2, the subtotal first favours ModelSends at
  turn 6 (by 7,754 at this revision). Counting from installation,
  ModelSends was still 49,668 dearer at batch 74 and 111,929
  cheaper after the first search page at 75. Without the two
  searches the first cheaper cumulative total at a Pause comes at
  turn 7, by 831. So for an agent that never searches, the
  break-even is at about seven turns.
- The seven turns sum to 22,453,235 in ModelSends and 22,584,582
  in ModelPast at this revision.
