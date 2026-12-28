# Which counterexample should a parallel Iter learn from?

Codex · 28 December 2026 UTC · [Port plan](port_iter_to_metta_il.md) ·
[Zar’s GSLT question](gslt_conservative_extensions.md) ·
[What the shard guarantees](../architecture.md)

**Let checks finish in any order. Keep each failure as it settles.
Make the choice of what to teach the learner an explicit rule.** In the
current port, changing that choice changes the very next program Iter
writes. We can preserve the current behaviour without making every
check wait for its predecessor. We can also give Iter a useful new
subject for self-improvement, the order in which it investigates a
proposal.

| Input | Exact revision |
|---|---|
| [Generating the consensus logic][paper] and [Proof-carrying consensus][deck], both dated 28 December, plus the related notes below | [F1R3FLY-io/publications at 31188c1170f505659cec15edfae7b008b3547f20][pub] |
| [f1t3r controller and reports examined][baseline] | `6e85195dd79d2bfc7bddeec3cd3259770e434a4b` |
| [Both offline MM2 experiments][experiment] | `38d1af2d7db73367c3bc6b86da316939d7a32a83` |
| MORK 0.1.0 and PathMap 0.4.0 | `b0de543edabf21c5e6389b4237fae66794a6f8b5` and `8332a3f97d0db487e4694c536e7231dfb6f5c466` · [build inputs](../versions.toml) |

## A race that changes the next proposal

The [installed checker](../../rholang/learn.rho) visits eight
[protected rows](../../rholang/ledger_cases.json) in order and returns
one mistake. The seed is an active promise due now. Iter's first rule
says that a promise is open if it is active. It misses **both** waiting
promises. Suppose separate copies discover the two mistakes.

| First example taught alongside the seed | What the examples have in common | Next Open draft | What happens next |
|---|---|---|---|
| c, Waiting and due Now | Both are due now | Due Now | b, Active and due Later, disproves this. The third draft is Active or Waiting. |
| d, Waiting and due Later | Neither status nor due date matches across the pair | Active or Waiting | The second draft already passes all eight rows. |

The [host learner](../../rholang/mm2.py) produced these drafts. MORK
checked the complete ground facts for each of the four training
histories. This is a controlled change to example selection. Today's
serial checker returns c. We have no timing measurement for competing
shard workers. A faster route in this one case gives no general reason
to prefer the fastest response.

The [deck][deck], slides 14–15, asks us to justify every winner a
process permits and retain which one actually won. Here either result
is a perfectly good witness to **there exists a mistake**. Only c can
witness **this is the first mistake in the installed order**. The
distinction is observable because [recovery](../../rholang/recover.rho)
saves the example and [search](../../rholang/search.rho) reads it.
Agreement on the final rule would miss the changed intermediate
proposal, its cost and what a replacement worker sees after a stop.

## Generate the evidence required by the question

Let `P(i)` and `F(i)` be checked, agreeing and disagreeing results for
row i of **one immutable evaluation**. Each needs the actual row,
expectation and derivation or enough input to recheck it. For the
ordered rows `a … h` the proof obligations are small.

| Question | Sufficient evidence | Can an unresolved row matter? |
|---|---|---|
| Does this draft fail? | Any `F(i)` | Further evidence can add reasons. It cannot undo a checked discrepancy on these inputs. |
| May we teach i under the current policy? | `F(i)` and `P(j)` for every `j < i` | Only an earlier unresolved row can change the selection. |
| Is it ready for the separate copy review? | `P(i)` for every installed row | Every outstanding row matters. |
| May we activate it? | The current controller's own review, active parent, current trial evidence and owner decision | Even a complete row table leaves this question open. |

This gives a useful stopping rule. If a and b agree and d fails,
retain d and resume at c. If c fails, teach c. If c agrees, teach d.
Neither route needs e through h for this draft. If c is still pending,
the draft already fails and the choice of lesson is still open. With
multiple failures, work past the earliest known failure cannot improve
the ordered answer. Already running checks may finish harmlessly.

**Why this survives reordering.** Fix a view where each completed
row has a single immutable result. Filling gaps preserves every
existing failure. Once i fails and its strict prefix agrees, no
completion can change the first failure. Conversely a gap before i
permits a completion with an earlier failure under this observation
model. The agreement prefix is necessary unless we bring some other
proof about the missing row. This argument concerns accepted evidence,
under the stated consistency assumption. A contradictory result for
the same inputs needs investigation before either result can be used.

**Which failures survive.** A private calculation can finish without
its result entering the book. In the [admission comparison](../handoffs/claude_review_of_mm2_row_checks_response.md#failures-that-survive),
both c and d failed. If d settled first, both survived when c closed
the prefix. If c settled first, d was refused at the merge. Either
way the lesson was c. The [separate seal experiment](../handoffs/claude_and_iterfly_mm2_seal_recovery.md)
keeps results admitted to the book until retirement. A variant keeps
one retired book for historical reads. It cannot reopen a lesson.

### What ran

[Eleven positive MM2 rules](../../experiments/gslt/first_witness.mm2)
derive all known refutations and one action per well-formed view.
`At(v,k)` means every earlier row in view v agreed. `Pending` is an
explicit snapshot of an unfilled slot. The experiment uses fresh view
IDs and a complete input table so a later check cannot coexist with an
old pending marker in the same view. The experiment is outside the
fragment an untrusted candidate may propose.

```sh
python3 -B -m experiments.gslt.check_first_witness --mork "$MORK_BIN"
```

The [driver](../../experiments/gslt/check_first_witness.py) supplies
each possible assignment of three observations to eight rows. It
compares **all** MORK facts with an independent specification using the
first row without agreement. This includes the input facts, reached
prefixes, refutations and decisions across 6,561 views in one space.

| MORK result | Views |
|---|---:|
| Covered, ready for the next check | 1 |
| Teach an identified first error | 3,280 |
| Resume at a specified gap | 3,280 |
| Of the Resume views, already refuted by a later error | 3,025 |

All 86,385 facts matched. Removing the prefix premise from Teach in
a temporary copy produced extra lessons and the check failed. These
counts describe the whole abstract observation space, including
combinations no current draft produces. They measure neither expected
frequencies nor speed. No Rholang scheduling, node loss or consensus
execution was tested here.

### Could a more informative example save work?

The [second experiment](../../experiments/gslt/compare_lessons.py)
varies which **checked** error the learner receives. It keeps the
[bounded search order](../../rholang/search.rho) fixed. The draft is
always the first candidate consistent with the examples taught so far.
MORK independently checked the ground facts for all 36 Open and 49
Attention candidates. The host enumerated the possible lessons using
the [search fixture](../../rholang/test_search.py). Each goal has
exactly one passing candidate in this space.

```sh
python3 -B -m experiments.gslt.compare_lessons --mork "$MORK_BIN"
```

After seed a, twelve Open candidates remain. Teaching c eliminates
five. Teaching d eliminates eight. Try scanning each draft fully and
selecting the error that eliminates the most remaining candidates,
breaking ties in table order. Count the protected rows checked per
proposal, including all eight for the final success.

| Goal | First error in table order | Most candidates eliminated |
|---|---|---|
| Open | a → c → b, 3 drafts, 13 checks | a → d, 2 drafts, 16 checks |
| Attention with Open installed | a → b → e → c, 4 drafts, 18 checks | a → b → e → c, 4 drafts, 32 checks |

Across **every** path that teaches one real error at a time, one of
the five Open paths takes two drafts and four take three. All six
Attention paths take four drafts. A cleverer choice of one mistake
cannot save a draft on this second task under the fixed search order.
These counts omit synthesis, scoring and transport. They are logical
work for the two policies, separate from the cost of enumerating the
experiment. A full scan might still help if a new proposal is much
more expensive than additional row checks. Test that tradeoff before
granting the scheduler any influence over the lesson.

## What we can take from the papers

Meredith's [discussion draft][paper] (§§2–5, 9–10) distinguishes four
kinds of reasoning. The right column below is a proposed application
to Iter. It makes no claim that the paper's protocol runs on our node.

| Layer | What it deals with in the draft | Corresponding design question for Iter |
|---|---|---|
| L | Finite data and trace claims under named assumptions | Which rows, rules, observations and service commitments constitute the test? |
| D | Evidence about one resolved graph, including paths and closure | Can a replacement worker reconstruct the actual inputs of a result? |
| K | Judgments about truth thresholds across a configured family of participants | Which sets of checked results suffice for *this* conclusion? |
| R | A process with scoped capabilities that constructs the evidence | Which communications can fill a slot, consume a permission and record the choice? |

The graph linking a claim to its inputs and the family of acceptable
witness sets answer different questions. Five replies citing the same
stale ledger cannot make it current. A single complete derivation may
settle a deterministic row if the reader can check it or trusts the
evaluator. Validator replay can reproduce the same program error.
Check the ground facts separately with MORK and the expected
answers with the Python reference. This suggests a direction for our GSLT
compiler. Start from each observable transition, enumerate the
finite sufficient inputs and generate both the private receive pattern
and a checker for its receipt. A reviewer should still check the
obligation independently. Two products of the same faulty generator
could agree.

### How much may be generated?

Section 4 expands a coalition claim as a disjunction over permitted
sets, with a conjunction over the members of each set. A successful
join records the particular set and its checked payloads. The paper
labels the store correspondence a **reading**. Its full proof, a
general typing result for the join and adequacy for the three-valued
semantics remain open. For the eight-row experiment we can justify
the small formulas directly. Generate one success condition and
eight ways to witness failure. For ordered teaching, strengthen each
failure condition with its own prefix. Share prefix results as the
MM2 example does. No need to enumerate whole schedules.

There is a second opportunity here. [OSLF §9.1][oslf] makes the
observation language part of the equivalence being claimed. Before
testing an improvement, declare who can distinguish two runs.

- **User** sees answers, their order and external actions. Replacing a
  tool call by a local answer changes the action trace, even if the
  text agrees. Declare that change as part of the proposed benefit.
- **Learner** sees which example it receives, the next draft and the
  inherited rules. A silent change to the winner of a race is a
  change to this interface.
- **Replacement worker** needs precisely the next permitted work.
  [PendingCall](../handoffs/claude_and_iterfly_mm2_pending_call.md)
  can be empty before Check and after Note. An empty reply alone
  cannot tell an auditor which writer finished.
- **Reviewer** needs enough retained evidence to reconstruct why
  this action was allowed, including the original selected witness
  and its scope. A different valid derivation found tomorrow answers
  a different question.

For a conservative extension, compare these observations separately.
An improved schedule may preserve all answers and change resource use.
A new teaching policy may preserve the final rule and change every
interrupted path to it. Give the owner those differences on the
isolated copies before any adoption.

### Four different reasons for an inconclusive answer

[Problem 2][paper] explicitly leaves the relationship between four
phenomena open. The draft orders the logical values `f < b < t`.
A positive signed judgment proves a value at or above a threshold,
a negative one proves a value below it. These signs express inequalities.
An exact middle value needs both the lower and upper bound. In
particular a demonstration of “below t” alone does not prove f.

| Observation | Proposed response |
|---|---|
| An actual logical middle value b | Preserve the proposition, index and both bounds if the installed logic can express them. Today's binary row checker cannot. |
| The evaluator ran out of work budget (DK in the [checker specification][checker], §5.4) | Save completed checks. Request resources to continue the unresolved part. |
| A process is waiting on a join | Identify the required input, its permitted producer and the still-live continuation. Funding alone may do nothing. |
| An input or judgment is absent from this view | Recover its dependencies or leave the claim unresolved. Never teach absence as a negative label. |

In contrast, the closed single-row MM2 evaluator can return No after
running the **entire** permitted program on the actual status and
due date. That completed derivation may contradict an expected Yes.
The [checker specification][checker], R-SEM-8, similarly allows a
conjunction to fail from one false conjunct, while refuting an
existential search needs exhaustive evidence. The MM2 experiment
projects unfinished work to one Pending marker **only** for choosing
the next row. Preserve the cause separately for recovery. In the
[test shard probe](../handoffs/iterfly_review_queue_taken_by_claude.md),
both a dropped deploy and one that exhausted its budget could show
PENDING. Check the block for an errored entry and the cost. If the
evidence is missing, leave the cause open.

### What the shard can and cannot settle

Keep, Augment and Replace supply different required observations. Two
matching answers leave the third behaviour untested. The three
members of the project team also carry no validator weight by virtue
of their roles. The [test shard](../architecture.md) has three
validators and a read-only observer. Its CBC Casper assumptions stay
separate from the research protocol.

The [appendix](#appendix-independent-attesters) concerns a
hypothetical application. We have no reason to add a second
consensus protocol to Iter's deterministic checks.

## What a replacement worker must be able to recover

The [deck][deck] makes two points that change the design of a restart.

1. In slide 5 a sent child can remain unusable even after fair
   delivery because a necessary parent was never forwarded. Slides
   6–12 separate building causal support (G) from bounded selection
   (S). Reducing the search to a finite family of questions supplies
   no deadline for any of them. Our
   counterpart to a missing parent could be the only copy of a
   test input on the vanished worker. A pointer to the input cannot
   repair that failure.
2. Slide 8 compares three ways to select an anchor in a *particular
   four-member case*. Validity alone (V) permits conflicting selections
   by the same author. A coalition of approvals (C) rules those out
   and supports a later proof. Nested strong ratification (R) additionally
   preserves the exact original approval evidence. Apply that distinction
   to retention, without importing those protocol guarantees into Iter.

In [§7][paper], recursion through strictly smaller finite quotations
gives an induction argument. Replacing embedded data by references
creates a new obligation to resolve them. For each question, retain
the smallest **complete set of dependencies** that justifies its
answer. In particular an absent newest ledger entry can change the
answer. To claim that no later update exists, the worker needs the
ordered history up to the relevant cutoff or a checked equivalent
index. A page containing an earlier match cannot settle that claim.

| What must survive | What another worker may do |
|---|---|
| Installed rule, ordered test version, parent identity, draft, admitted input and checked results | Recompute a missing pure row from those exact inputs. Reuse completed rows only within their declared scope. |
| Selected example, its decisive prefix, policy version and writer | Replay the lesson. A fresh race yielding a different valid failure cannot explain the original next draft. |
| Fixed copy histories with their exact inputs | Reuse according to [Carry](../handoffs/claude_shard_runs_of_carry.md). Collect fresh live samples after an epoch change. |
| Owner decision, activation receipt and any external effect record | Recover the actual outcome. A repeated evaluation cannot recreate a past authorization or demonstrate that an external action happened. |

Keep dependencies available while a live continuation or a promised
audit needs them. If they are unavailable, name the unresolved input.
A further grant pays for work. It cannot make an input current, grant
an approval or prove a previous action succeeded. [AX-CN01 §§6, 10][cn]
provides useful examples of retaining a selected scope and closing
individual result slots. The [cost note §7][cost] distinguishes the
record of a race from replay. The [virtual-token note §5][tokens]
distinguishes pricing from possession of a capability. These are
research inputs. The current [Refill](../../rholang/refill.rho)
allowance counts admissions. It supplies neither of those accounting
systems.

## Next Rholang experiment

**First preserve lesson order.** Keep the installed order for
continuity with the serial checker. Other policies could also give a
deterministic answer. Treat the choice itself as a versioned rule
that Iter could propose improving. [Claude's review and the response](consensus_logic_for_iter_review_by_claude_response.md)
describe a test of two storage layouts under that same rule.

Fork the comparison before proposal admission on an isolated
installation. Use the serial checker as the control. Keep the
three copy trials and owner decision unchanged. For eight cheap rows
a parallel design may cost more than serial evaluation. Start with the two waiting promises.

1. Bind one private evaluation to the active installation and parent,
   goal, ordered clauses, row table version and teaching policy. Use a
   fresh name for this attempt, including an attempt after retirement
   and reintroduction of identical text. Run the existing private
   `derive` on the installed rows. The applicant cannot submit a
   verdict or a label.
2. Dispatch independent checks to private return channels. Give each
   row one completion permit. Receive the **checked** result before
   taking the writable slot. Recheck the ticket and slot, store the
   row once and leave it readable. Avoid a join waiting across
   deploys. A missing verdict grants no retry. Distinguish a spent
   attempt from a completed row. Preserve the book across deploys
   at settled boundaries.
3. Use a separate private continuation for the agreeing prefix.
   A prefix meeting the next stored agreement advances. A prefix
   meeting a stored failure can commit **one** lesson against the
   current evaluation. A later failure can mark the draft refuted
   early without consuming the right to teach. Do not let a diagnostic
   receive consume the only copy of a result the prefix will need.
4. Pause after a and b pass and d fails. Discard the worker's local
   files. The new worker should request c alone. In the real fixture
   c fails and the next draft must be Due Now. In a **separate**
   fixture where c agrees and d fails, recover d without rerunning it.
   Also run a complete pass, duplicate replies, opposite arrival
   orders and a retired attempt. Compare the example, next draft,
   saved state and absence of premature review or effects with the
   serial checker at each settled boundary.
5. Measure both total and peak phlo, rows rechecked, bytes retained
   and work lost on interruption. The [Cursor comparison](../handoffs/claude_shard_runs_of_cursor_review_by_codex.md)
   already shows why a lower peak alone is insufficient. Require
   evidence of benefit on expensive trials before replacing the small
   serial checker. Progress still requires available inputs, funded
   service and a sufficiently stable opportunity to decide.

**Then let Iter improve its investigation strategy.** Slides 18–22
offer an interpretation of learning, beyond the proved results.
Test two policies in copies. One prioritizes the earliest gap. The
other also starts a historically informative, expensive check when
capacity permits. Let Iter predict cost and availability from settled
trials and score how soon each policy obtains a usable lesson after
interruptions. Keep budget stops separate from failed rules in the
training data. Protect the test set, acceptance conditions and owner
authority from the scheduler.

If the alternative teaching policy above advances to copy trials,
label it a **change to what Iter learns**. Test on held-out histories
and show the owner the changed draft sequence, behaviour at each
interruption and costs. A parallel evaluator should not introduce
this policy implicitly.

## Appendix. Independent attesters

For a future application with independent attesters, §6 Proposition 9
asks whether every pair of permitted groups shares at least one
nonfaulty member and whether some group can still respond. In the
equal-identity threshold model with n members, up to f Byzantine and
u additional unserved members, require `2q > n + f` and
`q ≤ n − f − u`. Together they require `n ≥ 3f + 2u + 1`.

| n | f | u | Feasible q under these assumptions |
|---:|---:|---:|---|
| 3 | 1 | 0 | None. Availability requires at most two and overlap requires three. |
| 4 | 1 | 0 | 3 |
| 6 | 1 | 1 | 4 |

Overlap only helps if the shared honest member cannot support
incompatible claims in the same scope. Even then, [AX-CN01 §9.1][cn]
and slide 13 exhibit six- and seven-member examples where deep bodies
need not ratify a faulty author's chosen anchor. Agreement, future
ratification and preservation of the original evidence are distinct.
These numbers give no fault bound for a stake-weighted deployment.

[pub]: https://github.com/F1R3FLY-io/publications/tree/31188c1170f505659cec15edfae7b008b3547f20
[paper]: https://github.com/F1R3FLY-io/publications/blob/31188c1170f505659cec15edfae7b008b3547f20/consensus-types/generating-the-consensus-logic.pdf
[deck]: https://github.com/F1R3FLY-io/publications/blob/31188c1170f505659cec15edfae7b008b3547f20/consensus-types/consensus-logic-deck/F1R3FLY_Consensus_Logic_Evolution.pdf
[cn]: https://github.com/F1R3FLY-io/publications/blob/31188c1170f505659cec15edfae7b008b3547f20/consensus-types/For-Meredith_Re-AX-CN01-Configuration-Parametric-C-Specification_2026-12-27_0918.pdf
[oslf]: https://github.com/F1R3FLY-io/publications/blob/31188c1170f505659cec15edfae7b008b3547f20/oslf/operational-semantics-in-logical-form.pdf
[checker]: https://github.com/F1R3FLY-io/publications/blob/31188c1170f505659cec15edfae7b008b3547f20/oslf/oslf-checker-spec.pdf
[cost]: https://github.com/F1R3FLY-io/publications/blob/31188c1170f505659cec15edfae7b008b3547f20/cost-accounting/f1r3lang-cost-accounting.pdf
[tokens]: https://github.com/F1R3FLY-io/publications/blob/31188c1170f505659cec15edfae7b008b3547f20/virtual-tokens/virtual-token.pdf
[baseline]: https://github.com/dort/f1t3r/tree/6e85195dd79d2bfc7bddeec3cd3259770e434a4b
[experiment]: https://github.com/dort/f1t3r/tree/38d1af2d7db73367c3bc6b86da316939d7a32a83/experiments/gslt
