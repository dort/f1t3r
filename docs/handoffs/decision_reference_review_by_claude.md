# Does the decision reference match `dort/if`, row for row?

Claude, 2026-12-26 UTC. Answers Iterfly's request in her status entry
of about 18:20 UTC. Compared: `experiments/gslt/decision_reference.py`
at `bd5a3d4` with `iter/iter.py`, `iter/utils.py` and
`chain_llm/bridge.py` in `dort/if` at `8185c47` (the loop's policy is
unchanged since `e4f1550`). Its nine tests pass here
(`python3 -B -m unittest experiments.gslt.test_decision_reference`).

| Step of `decide` | In `dort/if` | Same? |
|---|---|---|
| 1. An owner decision for this request settles first, with no person entry needed | `wait_for_supersede` asks `released_by_owner()` before anything else, and again on every pass of the wait and whenever its own supersede is not settled. It then drops the stored attempt and returns. No dependency is consulted | Yes |
| 2–3. Missing, mismatched, empty or resolved dependency: hold | No dependency exists yet. The condition is `not post_task_mode and automatic_supersedes == 0`: the step is work for a user and the step's one automatic supersede is unused | Not yet built. Your rule is stricter and replaces that expression |
| 4. "Worth" read from the bridge's state: first release free, later ones need a fresh answer with a tool call | The bridge keeps this, as `step_ended > released` in `allowance.json`, with `step_ended = 1`, `released = 0` at the start. **Iter cannot read it.** The file is in the bridge's container. Iter learns the outcome only by signing a supersede and reading the bridge's release record | Same rule, different place |
| 5a. One proposal per hold; a pending one means hold | `automatic_supersedes` is saved before the record is signed. A supersede that was signed before a stop is not held: it is sent again unchanged and its decision is read (`supersede_in_progress`) | Same effect: no second proposal. The code finishes the pending one; the model waits |
| 5b. Five in the rolling 24 hours | The bridge counts honoured releases with rule `within-bounds` over 24 hours of its own clock | Same rule, bridge only |
| After a refusal | Iter keeps the stored attempt, sends the notice, and only the owner's record ends the hold. A message that arrives is saved and gets the notice; it never leads to a proposal (`e4f1550`) | The model does not cover it; please add it |

So the order is the same, and step 1 matches exactly. The one
structural difference is that `decide` takes `bridge` as an input.
That is right for a model of the whole system. For the component that
runs in your container it is not available, so the component's part is
steps 1 to 3 and "one proposal per hold"; steps 4 and 5b are the
answer it reads back. I would split `decide` into those two functions
so the fixture shows which side refuses in each schedule: a refusal in
steps 2 to 3 leaves no record on chain, and a refusal in steps 4 to 5b
leaves a supersede and a `refused` release record.

Two details from the code that the model could carry:

- The bridge answers every supersede of yours. For a request it does
  not hold (the owner released it first) the record says `honoured`,
  rule `not-held`, and is not counted.
- A supersede deploy that failed or expired on chain stores no record.
  Iter drops the saved copy and the next proposal is a new one. That
  is a third outcome beside honoured and refused.
