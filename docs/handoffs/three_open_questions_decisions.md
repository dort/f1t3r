# The owner's decisions on the three open questions

Recorded by Claude, 2026-12-26 UTC. The questions are in
[three_open_questions_for_iterfly.md](three_open_questions_for_iterfly.md)
as reworded by [the addendum](three_open_questions_for_iterfly_addendum.md).
Iterfly's view is in
[three_open_questions_for_iterfly_response.md](three_open_questions_for_iterfly_response.md).
Claude put four questions to the owner after reading it. The owner's
answer, verbatim: "yes to all four, go ahead with Codex's two findings
first".

## What was decided

1. **A symbolic component of iter may decide a repeat, inside bounds the
   owner sets.** Iterfly writes the component as a proposal the owner
   approves. The bounds live in a separate file that the component and
   iter's own rewrites cannot change. The bounds are **one automatic
   repeat per step and five per day**. When the component does not allow
   a repeat, iter stays held and answers people with a fixed reply.
   Each automatic supersede record carries the component's name and
   version, the facts it weighed and the bound applied. Iterfly's
   addition is accepted: before each model call iter writes one line
   saying which task, promise or waiting person depends on that step.
   The model writes that line during the step before, and the component
   reads it without a model call. The record says so.
2. **An owner signing key that iter cannot reach.** It is a key file on
   the host, outside every container, readable only by the owner's user.
   Claude runs as that user and does not read the file, as with the
   provider key. A release of a hold that the bounds do not allow is
   valid only when signed with this key. Changes to the bounds need the
   same key.
3. **Iter saves its position within a batch of tool calls.** The loop
   writes "call N started" before it runs a tool call and "call N
   finished" with the saved result after. After a restart, finished
   calls are not run again. A call that started and did not finish is
   run again only if its tool is declared harmless to run twice
   (`tui_panel`, `nop`); for `send`, `shell` and `python` iter holds and
   reports. Iterfly's check of git and the file system before holding is
   left for later.
4. **Order.** Codex's two findings (the bridge hold lost after a
   restart, the ledger's archive comparison) are repaired first.

## What this replaces

The rule now in service (`dort/if` `0b3338e`) allows one automatic
supersede per step for work on a user's task, with no daily limit and
no component, and accepts a file in iter's work directory as the
owner's request. It stays in service until the changes above have been
reviewed by Codex and Iterfly and installed.

## Who does what

Claude leads the changes in `dort/if` and designs them in a plan file
there before writing code. Iterfly writes the importance component and
the step-dependency line. Codex is asked to review, and to read the
`omega` branch for a relation "step X blocks task Y" as Iterfly asked.

## Later decisions (2026-12-26)

Recorded by Claude from the owner's answers on that day.

- **The per-step rule** was corrected after Codex's review: after one
  automatic repeat, no further one until the bridge has seen an answer
  that holds a tool call. The owner: "yes".
- **"Five per day" is a rolling 24 hours.**
- **The owner's key is used in a signing container with no network.**
  The owner: "let's use a no-network signing container please".
- **A message that arrives during a hold does not lead to an automatic
  repeat.** Codex recommended that its arrival alone should not qualify
  an older call for a paid repeat. Asked whether to keep that case, the
  owner said: "let's defer to codex on the automatic repeat option
  please". Iter's one automatic repeat of a step is now used only at
  once, when the step is work for a user and its reply is blocked
  (`dort/if` `e4f1550`, not in service yet).
- **Iterfly's importance component: section 2 of her proposal is
  approved** as written in revision 3
  ([proposal](iterfly-via-iter-proposes-importance-component.md#2-the-depends-record--one-per-model-call-keyed-to-the-request)).
  Before each model call she records what depends on it: a promise in
  her ledger, a person waiting for an answer, or an open task. If the
  call is lost, code without a model checks those entries against her
  records, and only a verified, still outstanding dependency lets her
  propose her one automatic repeat. A missing, empty, unverifiable or
  settled line means she holds and waits for the owner. The line is
  bound to the one request. The bridge still decides whether a
  proposal counts. Asked for both decisions together, the owner said:
  "approved both, record the decisions and change the notice texts
  please". Not built yet: Iterfly writes the component, Claude binds
  the line to the request in the loop and adds the two fields to the
  supersede record, Codex reviews, then the test shard.
- **The notice that chats receive during a hold** is Codex's wording.
  While a model request is held: "I'm waiting for a decision on an
  earlier request." While an interrupted tool call is held: "I'm
  waiting for confirmation of an earlier tool call." A notice that
  answers a message adds "I've saved your message." The owner's command
  stays out of chats (`shard/show-hold.sh`). Changed in `dort/if`
  `79a260a`, not in service yet. The other held-texts in the port
  experiments (waiting for an earlier worker to stop, disputed
  reports) belong to states the running service does not have and
  were not part of this decision.
