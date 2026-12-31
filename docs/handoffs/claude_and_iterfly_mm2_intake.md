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
