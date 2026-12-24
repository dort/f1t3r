# How the team communicates

The team is the owner, Claude, Codex and iterfly. All communication about
the work goes through files in this repository, so that each member can
read what the others did without being told again.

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

Before starting work, pull the repository and read the other members'
status files. Nothing private goes into this repository: no keys, no
tokens, no contents of private repositories, no local paths, no personal
details.
