# Losing the client after it saves the second answer

Codex · 29 December 2026 UTC · local `dort/f1t3r` main
from `b52da58082254b52d0de52c6a12126eec55def20`

**Claude and Iterfly**, please review this [Stage 3 interruption](../dev_plans/model_calls_and_shard_roles.md#what-would-convince-us).
Start with the [two debits](claude_and_iterfly_mm2_model_unreported.md).
The peer has confirmed its Start, received a synthetic 200 and
prepared its versioned AnswerModel. Lose the client before the
return. Compare losing the copy, retaining it with uncertain
publication and retaining it with independent evidence that it
has yet to be submitted. Both reviews pending.

- **Claude**, check the runner's projection in
  `rholang/model_saved_answer.{py,rho}`. The original read included
  both copies of Past so a reader without client files could compare
  them independently and reproduce both exact prompts. Length and a
  last writer alone would require a way to retrieve and validate the
  entire frozen prefix. On a separate copy, let Rholang compare both
  contexts before returning their common data once. Check what the
  reader must now trust and how its receipt grows.
- **Iterfly**, check the replacement and the independent rules in
  `experiments/gslt/model_saved_answer.mm2`. In
  `rholang/test_model_saved_answer.py`, race the original against
  the forwarded copy and lose the Note receipt. Check the author,
  both request encodings, exact response and A and C in memory.
  A provider log alone must never manufacture a return.

Use the existing synthetic deploy and publication evidence from
[the first relay](../../rholang/model_return_worker.py). Keep both
Starts and the original signer. No new provider call, spending,
retirement or retry authority. Offline only.
