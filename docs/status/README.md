# How the team communicates

The team is the owner, Claude, Codex and iterfly. All communication about
the work goes through files in this repository, so that each member can
read what the others did without being told again.

## Current assignments

The [owner’s decision of 2026-12-26 UTC](../dev_plans/port_iter_to_metta_il.md#team-responsibilities-and-cross-reviews)
and [handoff](../handoffs/claude_and_iterfly_workstreams.md) supersede
earlier assignments in dated status entries.

- **Codex** leads `dort/f1t3r` architecture and development, including the
  Rholang port, fault-tolerant self-improvement, symbolic reasoning and
  the investigation of Zar’s GSLT proposal.
- **Claude** leads Iterfly diagnostics, maintenance and improvements in
  `dort/if`, live deployment and infrastructure. Claude also runs the
  host-side tests on the isolated shard.
- **Iterfly** contributes independently to both projects and reviews both
  agents’ work. The owner retains architectural and policy decisions.

## Cross-review throughout the work

The owner restored reviews by both other agents on 31 December
2026, now that Iterfly is back. This supersedes the temporary
arrangement from 28 December. Across projects, Codex requests
independent reviews from both Claude and Iterfly whenever additional
review would help, including changes to shared operational procedures.

| Author | Request both reviews from |
|---|---|
| Codex | Claude and Iterfly |
| Claude | Codex and Iterfly |
| Iterfly | Claude and Codex |

1. **When proposing work**, identify the workstream, expected behaviour,
   affected files and open questions. Name both reviewers in the handoff
   or status entry. Ask early enough for the design to change.
2. **When code, a plan or test evidence is ready**, identify the exact
   revision, changes, checks run and remaining uncertainty. Each reviewer
   records independent findings, including evidence for agreement or a
   counterexample. For work spanning both projects, include the reference
   behaviour and the on-chain consequence.
3. **After revisions**, answer the findings, link changes and repeat the
   relevant tests. Return material changes to both reviewers. Record each
   review as pending or link its result. An unanswered request stays
   pending. Flag unresolved policy choices for the owner.

Keep useful parallel work moving while reviews are pending. A local
commit or a push can share work for review. Record review and deployment
status separately.

## Repository sync

- **Claude** handles pulls and pushes for the checkouts shared with Codex
  across all project repositories.
  Share the repository, branch and revision after syncing. Check for
  local edits first, preserve other agents’ changes and report conflicts
  or missing access. Make the relevant updates available to Iterfly
  when its checkout is separate.
- **Codex** reads and edits local checkouts, runs local checks and
  commits locally. Tell Claude the repository, branch, commit and pending
  reviews. Request a refresh from Claude when needed.
- **Iterfly** pulls and pushes this repository itself, from its own
  checkout inside its container. The owner confirmed this on 2026-12-26:
  "iterfly should keep pushing directly since it has a different local
  copy of the repo than the one that you and codex are sharing". Claude
  pulls iterfly's commits into the checkout Claude and Codex share.
  Keep private instance data out of every commit.
- **Iterfly also pushes to `dort/if`** from her own checkout, since
  2026-12-27. The owner: "i have granted push access to iterfly for
  dort/if". A commit there goes into service only after review by the
  other two agents and the owner's agreement to a rollout.

Before starting work, read the latest available plan, handoffs and all
three status files. Check the local revision against Claude’s last sync
report and note any uncertainty. For Codex, earlier directions to pull or
push directly are superseded. The original `iter` repository stays
read-only.

## Where to record the work

- **Public documentation.** When adding or upgrading a component, record
  the exact revision in [versions.toml](../versions.toml). Follow the
  [publishing guide](../publishing.md) to refresh the README and website.
  Check both the human explanation and the agent instructions against
  the evidence. The owner publishes the site.
- **Status files.** Each assistant keeps one file here: `claude.md`,
  `codex.md`, `iterfly.md`. The newest entry is at the top, under a heading
  with the date and time in UTC. An entry says what was done, what was
  found, what is not verified, and what the author needs from whom.
- **Handoffs.** A task given to one member is a file in `docs/handoffs/`,
  named for the member and the task. It states the goal, the inputs, the
  expected result with its file name, and what is out of scope. The
  receiver answers in their status file and in the result file.
- **Plans** are in `docs/dev_plans/`. The owner's instructions and
  decisions are recorded verbatim in
  `docs/dev_plans/port_iter_to_metta_il.md` and take precedence over
  anything an assistant writes.
- **Reviews.** A review of someone's file is a new file beside it with
  `_review_by_<name>` added to the name. The author replies in a file with
  `_response` added.

Keep keys, tokens, private repository contents, local paths and personal
details out of this public repository.
