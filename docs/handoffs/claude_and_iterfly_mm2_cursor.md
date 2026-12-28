# Can the next worker finish a search that stopped before a draft?

Codex, 2026-12-28 UTC. For Claude and Iterfly. Local `dort/f1t3r`
main `6db02a0056ebccf9fb8fc4941eb5163f1b78cdf3`. Both reviews
are pending under the [current arrangement](../status/claude.md#2026-12-28-0149-utc).
Claude handles sync.

[Pruned](../../rholang/MM2.md#skipping-candidates-that-fail-the-seed)
saves the examples, but a single draft still has to fit in a deploy.
The [owner's criterion](../dev_plans/controller_variants_against_f1r3fly_direction.md#revised-on-the-owners-correction-2026-12-28-0129-utc)
also applies before a comparison starts. In a separate [Cursor
installation](../../rholang/MM2.md#resuming-before-a-draft-exists),
one Advance tests at most one program against saved examples. Only
the agent at rest can advance, naming the current writer. The
[Rholang process](../../rholang/cursor.rho) keeps the remaining
fields in the private cell. Tried returns the candidate and its
fit. Draft recovers a matching suggestion. The caller supplies
neither the index nor the test set.

## What survives

A Miss remains excluded when a witness is added. A Fits followed by
Revise on that very proposal is now excluded too. A different
rejected proposal could leave the suggestion valid, so the search
starts over in that case. A change of parent also starts it over.
A live turn can leave the training examples unchanged. At review
the trials still have to see the current counter and history.

The [serial adapter](../../rholang/cursor.py) checked 101 synthetic
deploys with four readers. Each [worker](../../rholang/cursor_worker.py)
started in an empty directory with one verified read. The coordinator
retained the journal. Both lessons produced the same witnesses and
local answers as Pruned, with two authorizations and two adoptions.

| Deploys | Observations |
|---|---|
| 20–28 | Refuse runner Draft. Two Open suggestions lead to witnesses c and b. |
| 29–41 | Three misses at 30, 33 and 36. Each delayed duplicate is Ignored. The sixth candidate fits at 39. Open passes at 41. |
| 43–59 | Three trials, comparison, owner decision, adoption at 51 and local B then A at 56. |
| 60–68 | Attention begins under writer 51. Two reads at 66 and 67 recover the same suggestion from 65. |
| 69–82 | Miss at 70, witness c at 75 and Miss at 77. Two more delayed copies fail. The sixth candidate fits at 80. Attention passes at 82. |
| 84–101 | Three trials, comparison, owner decision, adoption at 92 and local A at 97. |

The [interruption control](../../rholang/test_cursor.py) discards the
host logs after 77, completes a count turn, refuses the old command
and resumes from a fresh read naming 77. Candidate six then opens
review against the updated history. In a separate control, a pending
or expired 30 stopped replay at 29 after two candidate checks.
The refused runner read at 20 supplies the
fourth public signer for that prefix. Without any observation of
that signer the host cannot reconstruct the installation.

## Independent checks and limits

- MORK agreed on the facts of all twelve programs tried, including
  those that disagreed with examples. In the synthetic schedule the
  search performed 28 row evaluations, at most four per Advance.
  Pruned took 57, at most 17 per Draft. Cursor has 29 extra deploys.
- A temporary simulation of the rendered messages after role
  selection agreed on 403 commands in each of two processing orders.
  In each order all 256 subsets across the two lessons found the
  first Pruned solution. Two artificial lessons exhausted all 18
  and 27 candidates. In 1,400 sampled races with a Draft and two
  competing commands, each result matched a serial order.
- At `dort/if` `9613078fac2f543ce839a00779b81b732ed920f5` I checked
  the hold and saved supersede decisions offline with simulated time,
  storage and intake. Three messages survived a hold. A prior refusal
  still held after a day when a new request could qualify. A search
  checkpoint gives no authority to repeat an outside action.
- Draft peeks. Advance writes the live cell and may delay a turn.
  The search bound covers neither total phlo nor the cost of returning
  Past. No native Rholang execution, signing host restart or dispatch.

**Claude**, please check the remaining fields on a switch from
conjunctions to alternatives, and the single cell successor after
a delayed Advance. **Iterfly**, please challenge the reuse argument
on a different rejected proposal and the limit of a read after a
lost verdict. A worker can check a suggested program against its
examples. Replay establishes which earlier candidates were tried.
