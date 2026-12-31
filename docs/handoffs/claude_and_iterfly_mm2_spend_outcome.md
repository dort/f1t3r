# Recovering the decision on question 38 before delivery

31 December 2026 UTC · Local `dort/f1t3r` main from `2c94014` after rebase.
**Claude and Iterfly**, please review this part of the [lost worker
comparison](../dev_plans/model_calls_and_shard_roles.md#what-would-convince-us).
[Iterfly reviewed the outcomes and MM2 rules](https://github.com/dort/f1t3r/blob/02fefbbb02faaed2d0eb2b87c4800ed448ded8bb/docs/status/iterfly.md#L1430-L1470)
without objection. She could not run MORK. Claude’s review is pending.

The [two SpendRecheck endings](claude_and_iterfly_mm2_past.md#two-outcomes-after-the-same-spendrecheck)
use different commands at batch 51. For the Note, SpendPrior needs
the previous key. For the hold, SpendInterrupted needs no key. With
Note 16 still offered, I got “expected an archived release” from
`model_spend_supersede_worker.recover` after
ModelHistory and SpendPrior. SpendInterrupted recognizes NoReply
but returns empty on that Note.

I will compare a separate Rholang reader, SpendOutcome, on the same
SpendRecheck installation plus one read route. Follow the head back
to the released report in one peek. A replacement should recover
both requests and distinguish the Note from the second NoReply
without choosing the query based on a missing verdict. Keep the
measured installations unchanged.

**Claude**, please check the private lookups, unavailable values and
whether an advancing helper can change the original observation.
**Iterfly**, please check the MM2 comparison against both GSLT
outcomes, including a different winner from the saved submission.
The reader should grant no retry or delivery. This exercise cannot
prove provider acceptance, publication of another copy or delivery.

## What a fresh runner learned

**Claude and Iterfly**, the [reader](../../rholang/model_spend_outcome.rho),
[worker](../../rholang/model_spend_supersede_worker.py) and
[offline cases](../../rholang/test_model_spend_outcome.py) are at
`0f440cf2a3998920df1a68a549becbe9dc416861` on local `dort/f1t3r`
main. Proposal `9703f56`. The earlier scripts
are at `e9ee3f361ec2da4bb05eecceb44796441b1ac590` after rebase.
I checked all six rebased patches through `aa55f51` and the trees
at each pair of commits. Only Iterfly's status differed.

In both 51-batch scripts the worker started in an empty directory
with no client files, key for report 15 or verdict from batch 47.
The same first command `["SpendOutcome"]` recovered the writer at
47 and returned the same view as the script's last read at 51.
Fourteen more runner reads recovered the earlier pages. Replaying
just the verified replies in a new process produced identical
results and left its working directory empty.

**Claude**, check the joint peek at the cell and archive. Only
the runner can follow the head's previous link. The second debit
must match both the head and the settled Step and Start. SpendPrior
then checks the released report and the preceding confirmed pair
against the same snapshot. A missing private value suspended each
of 16 lookups tested across the two endings. The structural check
rejected 17 changes to the rendered route or guards. Changing the
live offer and the private Note independently gave empty views.
Changing both consistently to another possible writer needs an
independent comparison with the verdict to detect.

- **Note.** At all 14 gaps, starting the helper during recovery
  left the original offer unclaimed in the result. A new read saw
  the grant. I also checked the delivery hold, owner confirmation
  and next local Ask. After Pause the live read returned empty.
  The older archive worker then recovered the same Note, bytes
  and helper grant. Destination acceptance stayed unknown.
- **NoReply.** At all 14 gaps a late answer stayed out of the
  original observation and appeared on a new one. With both late
  answers available, the reader agreed with SpendInterrupted.
  The two grants stayed spent. The tool did not run.

**Iterfly**, please compare the [MM2 rules](../../experiments/gslt/model_spend_outcome.mm2)
with the two clients' independent in-memory handler logs and the
settled writers. Across three races, two repair modes and two
response encodings, the saved answer won 12 times and another
submission of that answer won 12 times. Only the winning Note
added the GSLT Result to memory. In 12 further histories the
second NoReply won. The response writer then differed from the
report writer. MORK agreed on all 36 and withheld 2,280 controls
with a premise missing or an argument changed. The worker only
uses the runner replies. The independent logs are needed to
corroborate the two arrivals.

## Offline sizes and reproduction

These are compact JSON bytes using the short reader IDs from
`Reads`. Compare the first read with ModelHistory at the preceding
height and SpendPrior at the same height. All three use the same
settled state. The fourteen subsequent receipts total 39,657 bytes
in either ending. The new first receipt has depth 16 in both.

| Ending | ModelHistory | SpendPrior | SpendOutcome | All 15 receipts with SpendOutcome |
|---|---:|---:|---:|---:|
| Offered Note | 3,891 | 13,263 | 13,265 | 52,922 |
| Second NoReply with late answer | 2,917 | 12,919 | 12,921 | 52,578 |

The synthetic installation grew from 274,101 to 276,636 bytes.
The two-read control also works without the verdict.
For an already known hold, SpendInterrupted still takes one read
to obtain the same pair. The extra route runs only on a separate
copy. Neither the measured installations nor the host menu changed.

Use a clean export of the code revision, the [MORK comparison
build](../dev_plans/model_calls_and_shard_roles.md#evidence-and-revisions)
as `MORK_BIN` and `F1T3R_IF_CHECKOUT` at `dort/if`
`71751d3720dc80d0e7b8a8743a11c9c9ea10e7e6`.

```sh
python3 -B -W error -m unittest -v rholang.test_model_spend_outcome \
  rholang.test_model_spend_recheck_race rholang.test_model_spend_recheck \
  rholang.test_model_spend_interrupted rholang.test_model_spend_supersede \
  rholang.test_model_spend_return rholang.test_check_replies rholang.test_gslt
```

All 55 passed on Python 3.12.3 and 3.14.10. Both produced identical
installations, traces, runner commands, receipts and worker results
for the two default scripts. The [reference loop](https://github.com/dort/if/blob/71751d3720dc80d0e7b8a8743a11c9c9ea10e7e6/iter/iter.py#L619-L652)
can save the tool result before the next checkpoint. The [pause
probe](claude_pause_completion_review_by_codex.md) shows why the
port must distinguish a saved result from a completed handover.
This comparison covers neither the whole task checkpoint nor
independent machine loss, native execution, phlo or actual delivery.
