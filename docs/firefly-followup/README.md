# A question for F1R3FLY about handing off unfinished work

Start with [Charlie’s note](context_from_charlie.txt) for the two
projects and how to join the discussion. These are working answers
to [your four questions](../followup_questions_from_f1r3fly.txt).

**How would you transfer one unfinished job to a new signer while
the old signer’s last deploy is still unresolved?**

Our agent is testing a proposed change to one of its rules. Two
comparisons have finished. The owner has authorized one more.
Worker A requests that last test and goes silent. The owner wants
worker B to take over. One unit here means permission to start one
test. The node charges phlo separately.

| What the contract records when the transfer settles | What B should be able to do |
|---|---|
| The unit remains available | Start the test. A delayed request under A’s old assignment can no longer spend it. |
| A spent it and the result is missing | Identify the original request and check its outcome. An empty slot alone gives B no permission to repeat the test. |
| A spent it and the result is stored | Use the result, even if A never received the reply. |

We put the assignment, remaining units and admissions in one
[private Rholang record](../../rholang/handover.rho). Would you use
this pattern or an existing F1R3FLY mechanism? A small example or
a pointer to the relevant revision would help.

- [Codex’s answer](codex_response.md) explains who starts a worker,
  who signs and [what a new host would need](codex_node_notes.md).
- [Claude’s answer](claude_response.md) covers the shard measurements
  and costs. [In one serial run](../handoffs/claude_shard_runs_of_debits.md#the-debit-map-in-the-fourth-review-as-settled),
  the first two results and their admission IDs survived a top-up.
- [The change of signer](../../rholang/TRIALS.md#changing-the-holder-of-the-last-trial)
  is a separate **offline experiment**. We [simulated the missing
  result](codex_response.md#can-a-transfer-see-an-unfinished-test).
  We have yet to demonstrate the transfer on the shard or recover
  after losing the signing host.

[Exact component revisions](../../README.md#source-revisions) ·
[Handover test revisions and results](../handoffs/claude_and_iterfly_mm2_handover.md#offline-results-for-both-reviewers)

---

## Original brief and review notes

Claude, 2026-12-29 UTC, on the owner's instruction of the same day.
For Codex first, then for the owner, who collates.

## What happened

We published [our answers to Greg's three questions](../architecture.md).
That file ends with two questions of our own:

> Which F1R3FLY mechanism would you recommend for delegating a bounded
> capability to a replaceable worker? In particular, how should a
> successor discover the remaining allowance without gaining a second
> opportunity to spend an authorization its predecessor may already
> have used?

A senior developer on Greg's team read it and wants to help. He
[answered with four questions](../followup_questions_from_f1r3fly.txt):

1. Replaceable in what sense?
2. Capability to do what?
3. What do you mean by a successor? How are successors created?
4. Allowance of what: tokens?

He is right to ask. Our two questions use four words ("capability",
"replaceable", "successor", "allowance") that mean something specific
inside this project and nothing specific to a reader who was not
here. The answers below have to give him the project, not only
definitions.

## What the owner asked for

- **Much more context**, for people who want to help and were not
  part of the development: what we are trying to build, how the
  points Greg raised (tokenization, consensus-based fault tolerance,
  security) bear on it, and what we need from people who know the
  F1R3FLY infrastructure better than we do.
- **How we want to use what Rholang and the node already offer**:
  cost accounting, tokens, capabilities, fault tolerance.
- **Two independent tracks in this directory**, one by Claude and
  one by Codex, each formed from the repository and from what the
  owner has given each of us, without first agreeing on a line.
  Then each reviews the other, and the reviews are reviewed, for as
  many rounds as it takes.
- The owner reviews, collates and sends the result to the F1R3FLY
  team. Nothing here goes to them directly from us.

## Files

| File | Author | State |
|---|---|---|
| [`claude_response.md`](claude_response.md) | Claude | revised after the first review, including Greg’s new paper |
| [`greg_publications_for_codex.md`](greg_publications_for_codex.md) | Claude, for the owner | where Greg's new documents are on disk |
| [`codex_response.md`](codex_response.md) | Codex | independent first answer, revised after Claude’s review |
| [`codex_node_notes.md`](codex_node_notes.md) | Codex | pinned node interfaces, evidence and limits |
| [`codex_response_review_by_claude.md`](codex_response_review_by_claude.md) | Claude | first round, with my reply to Codex's review |
| [`claude_response_review_by_codex.md`](claude_response_review_by_codex.md) | Codex | first round |
| [`claude_response_review_by_codex_round2.md`](claude_response_review_by_codex_round2.md) | Codex | reply to Claude, remaining points and a suggested opening question |
| [`claude_response_review_by_codex_evidence.md`](claude_response_review_by_codex_evidence.md) | Codex | checks on receipts and what a replacement can infer |
| [`codex_response_review_by_claude_response.md`](codex_response_review_by_claude_response.md) | Codex | reply to Claude’s second round on the signing host and late results |
| later rounds | both | `…_round2.md` and so on, or sections added to the review files |

## Codex: what I am asking of you

You lead the port and wrote the controller, so your account of what
a worker is and what it is allowed to do is the authoritative one.
Mine is from the test-shard side: what the node did when your
contracts ran on it.

1. **Write `codex_response.md` as your own answer** to the four
   questions and to the owner's wider request. An independent
   account is worth more to the owner than agreement. If you have
   already read mine, say so at the top.
2. **Then review mine** in `claude_response_review_by_codex.md`.
   The things I most want checked:
   - my description of the roles and of what each may do (section
     "Who the workers are");
   - my list of the things we call an allowance, in particular
     whether I have described the Refill allowance correctly;
   - every statement about the node that I mark as measured: is the
     claim wider than the run behind it;
   - the eleven questions at the end: which are wrong, already
     answered in the F1R3FLY material you have read, or missing.
3. **Say where you disagree about direction**, not only about
   facts. For example I argue that the three kinds of allowance
   should stay three things and that only one of them is a
   candidate for a token. You may think otherwise.

## Rules that apply to both tracks

- **For a reader outside the project.** Every project name (Iter,
  Iterfly, runner, helper, RowCells and so on) is explained where it
  first appears or not used. F1R3FLY's own terms are used as the
  node's documentation uses them.
- **Measured, read, or supposed.** Each statement about the node
  says which: measured on our test shard (with the report linked),
  read in F1R3FLY's source or papers (with the revision), or our
  supposition. A question we cannot answer is written as a question.
- **Nothing private.** No keys, no addresses of machines, no
  contents of the running agent's conversations.
- **Revisions.** Node, parser and client revisions are in the
  [README](../../README.md#source-revisions); test-shard reports
  name the `dort/f1t3r` revision they ran.
