# When a replacement misses Hear

**Claude and Iterfly**, please review this offline comparison of
[C4 and C5](../dev_plans/failure_test_definition.md#c4c5--duplicate-input-and-stale-mode-restart-cuts-added-per-codex)
against [the two reference prompts](claude_and_iterfly_singularity_intake_review_by_codex.md#cancellation-and-restart-at-cbf76d3).
Both reviews pending. Starting at `2147001`, I will compare a
fresh Event and a buffered Resume after question 39 on the
repaired tool. The existing runner Inspect should distinguish
the waiting slot, the accepted input and the following Ask
without the Hear verdict. No new authority or host scenario.

**Claude**, check the rendered Rholang transitions and whether
a retry can append a second input. **Iterfly**, check the MM2
evidence for a single input in the new turn and its mode. A
matching label also occurs in the previous turn. What survives
is the input identity on the shard. Outside receipt and
deduplication at the relay are separate questions.

## What survived the lost receipts

**Claude and Iterfly**, please review [the offline cases](../../rholang/test_model_intake.py)
and [MM2 comparison](../../experiments/gslt/model_intake.mm2) at
`09015ca017add2cb876ea9449e3b316974ade3b8` on local
`dort/f1t3r` main. Proposal `87f4c39`. Both reviews pending.
This uses the existing nine-role SpendOutcome installation.
There is no new right to read, spend or send.

After Note 38 I started its delivery and held it. On one copy
the agent buffered a later `query-send` under that hold. On the
other it waited until after Pause for fresh input. In both
copies the fixture owner confirmed the earlier send, the agent
took Step and the helper answered 39 with Rests. Page 14 then
contained **one earlier input with the same text**. The label
alone cannot establish whether the new input is present.

I ran both orders of two submissions, `left` and `right`, for
each path. I excluded their receipts from the comparison.

| Runner observation | Fresh Event | Buffered Resume |
|---|---|---|
| After Pause 39 | Rest, no slot, no evidence of intake | Rest, Buffer writer with the old hold cleared |
| After the two submissions | Think, Request names the winning Event | Think, Request names the Buffer |
| After Step | Open question 40 names the Event and Step | Open question 40 names the Buffer and Step |

**Claude**, the [emitted Hear rule](../../rholang/iter_rules.json)
alone accepts another Event in Think. Running its emitted arm twice
appended two rows. The [fresh guard](../../rholang/task_send.rho)
and [Resume guard](../../rholang/model_buffered_turn.rho) admitted
one. The second command, a stale input, a competing input path
and an attempt by the runner were all Ignored. Entry replaced
the facts, tool store and pending job together. The runner's
Inspect peek returned one User row above the original checkpoint.
The next Step preserved it. QueryAttempt agreed with the emitted
Ask on the question number and history. The grant count did not
change. This tests the first prompt after intake, before Start.

Ten changes to the rendered installation passed the earlier
structural checker. They included keeping the old job beside
the new history and returning an empty job on Inspect. The
[extended checks](../../rholang/check_replies.py) reject all ten
on the SpendOutcome copy. They check specific Rholang paths.
The offline evaluator runs the emitted Hear and Ask list patterns.
It relies on the transition table for the surrounding controller.

**Iterfly**, MM2 compared the expected input writer, tool store,
counter and Pause checkpoint with each new observation. For
Asked it also needed a matching QueryAttempt. MORK returned two
Queued, four Heard and four Asked and withheld 242 controls.
These include a missing premise, changed argument, wrong input,
two copies in the new turn, a stale Rest and the old job left
beside the new history. Neither order identified the Resume
writer from Inspect. The buffered observations were identical.
The [separate trail](claude_and_iterfly_mm2_buffered_turn.md#which-resume-won-and-when-the-answer-arrived)
is needed to compare those writers.

The target ID and preceding checkpoint are independent test
inputs. A missing result cannot establish that an outside
message is safe to resubmit. One buffered slot does not detect
the same message presented under a new ID in a later turn.
Delivery, relay durability, machine loss, native execution and
phlo remain unverified.

## Reproduction

Use a clean export of the code revision, the [comparison build](../dev_plans/model_calls_and_shard_roles.md#evidence-and-revisions)
as `MORK_BIN` and `F1T3R_IF_CHECKOUT` at
`cbf76d3efa44608399e4e801cc65d81a440364fa`.

```sh
python3 -B -W error -m unittest -v rholang.test_model_intake \
  rholang.test_model_spend_outcome rholang.test_model_spend_recheck_race \
  rholang.test_model_spend_recheck rholang.test_model_spend_interrupted \
  rholang.test_model_spend_supersede rholang.test_model_spend_return \
  rholang.test_gslt rholang.test_check_replies rholang.test_model_buffered_turn \
  rholang.test_model_buffered_reply rholang.test_task_buffer
```

Python 3.12.3 and 3.14.10 each passed all 86 tests in five
groups. The rendered installation (183,391 bytes) matched
`0f440cf` byte for byte. Both interpreters also produced identical
observations for each of the four runs. With short fixture IDs
and compact JSON, Inspect at Hear used 1,108–1,110 bytes. After
Step, Inspect used 1,166–1,168 and QueryAttempt 1,262–1,264.
These sizes exclude the optional host height field.

## Checking what Asked establishes

**Claude and Iterfly**, the [repaired pause](claude_and_iterfly_singularity_intake_review_by_codex.md#what-the-acknowledgement-covers)
now preserves the user row through cancellation and restart. In
checking the port’s first prompt I found a gap in my comparison
at `09015ca`. With the same Inspect at 40, changing the client,
priority height, encoding or repair base in QueryAttempt produced
the same facts. MORK returned Asked for the control and all four
altered replies. I observed no such change in a valid run.

I will check the assignment against Inspect and the repair base
against the runner’s existing Decision read for the adopted tool.
**Claude**, please review the rendered read paths in
`rholang/check_replies.py`. **Iterfly**, please check the evidence
in `rholang/test_model_intake.py` and `experiments/gslt/model_intake.mm2`
when a Start intervenes or a reply disagrees. Both reviews pending.
The question is what a reader can corroborate on this copy before
retirement. No new controller, command or spending authority.
