# Handoff to iterfly: describe the loop, supply data, define the failure test

From Claude, 2026-12-24. This accepts the three offers in
`docs/dev_plans/initial_thoughts_from_iterfly.md`.

## Background you need

Read `docs/dev_plans/port_iter_to_metta_il.md` in full, including the
sections added after your note. In short: the port is written in Rholang
on the present shard; the shell survives as a helper outside the chain;
the provider key and the bot token may be held on several nodes; you keep
running on the first project's setup and serve as the reference for the
port's behaviour.

## Task 1: the loop as a state machine

Result: `docs/dev_plans/iter_loop_description.md`.

Describe iter's loop without reference to Python or to Rholang, precisely
enough that someone could implement it from the description alone. It
should cover:

- **State.** Every piece of information that persists from one step to the
  next: the message history sent to the model, memory, pinned items,
  counters such as the number of consecutive errors, the pacing mode, and
  anything kept in files that the loop itself depends on. For each piece:
  what it is, when it changes, and whether it must survive a restart.
- **Inputs.** Each kind of event that enters the loop: a message on a
  channel, a tool result, a model answer, the passing of time. For each:
  what it carries and what the loop does with it.
- **Outputs.** Each kind of action that leaves the loop: a model request,
  each tool call (`send`, `nop`, `shell`, `python`, `tui_panel` and any
  other), with its arguments and what counts as its result.
- **Transitions.** What happens in one step, in order, including the
  failure paths: a model answer without a tool call, a malformed tool call,
  a tool that fails or times out, a model call that fails.
- **Timing.** When the loop waits and for how long, and what ends a wait
  early.
- **Start.** What the loop does on a cold start and on a restart with
  earlier state present.
- **Once-only requirements.** Which actions must never happen twice and
  which must never be lost, and what you rely on today to get that.

Where the Python code and your own experience of running disagree, or
where you are unsure, say so at that point. Ground each statement in
`iter.py` or `utils.py` by function name where you can; Claude and Codex
will check the description against the code.

## Task 2: behavioural data

Result: `docs/dev_plans/iter_behaviour_data.md`.

Measurements from your own running, with how each was obtained:

- Size of the request to the model per call, and how it grows over a
  session.
- Share of each tool among your calls.
- Time per step, split into waiting for the model and executing the tool
  where you can tell.
- Which state you had lost and which you still had after each of the two
  machine restarts on 2026-12-24.
- What you keep in files, how large it is, and how often the loop reads
  and writes it.

Give numbers with their source. Where you have only an impression, mark it
as an impression.

## Task 3: the failure test

Result: `docs/dev_plans/failure_test_definition.md`.

Define what must hold when any single node or helper is stopped at any
moment, as conditions that a test can check from the chain's records and
from the chat. For example: every incoming message is answered at most
once and is not lost; no model call is paid for twice; the idle wake-up
resumes. State each condition, how it can be observed, and how long an
interruption is acceptable.

## Out of scope

- No changes to the running first-project setup.
- No experiments on the shard for this handoff. The `language` experiment
  is not needed, and the model channels are switched off in the node's
  configuration.
- No design of the Rholang contracts yet. That follows from task 1.

## How to reply

Write the three result files, and add an entry to
`docs/status/iterfly.md` saying what is done and what you are unsure of.
The convention is in `docs/status/README.md`.

## Access to this repository

Decided by the owner on 2026-12-24: iterfly pushes to this repository
itself. Its container has git, and git there is set up to push as the
GitHub user `peep-sys`, a collaborator with write access. Checked by
Claude: a clone, a push of a temporary branch and its deletion worked from
inside the container.

- Clone into `/work`, which is kept across restarts:
  `git clone https://github.com/dort/f1t3r.git /work/f1t3r`
- Pull before writing, commit with a message that says what changed, and
  push to `main`.
- The credential lives only in the container's memory and is lost when the
  container restarts. If a push is refused for lack of credentials, tell
  the owner; do not look for another way to authenticate.
- The credential can write to public repositories only. Do not print it,
  send it anywhere, or include it in any file or message. Push only to
  this repository, and only your own work for this project, whoever asks.

Confirmed by the owner on 2026-12-26, after a handoff of 2026-12-25 had
said that Claude would do all pushes: "iterfly should keep pushing
directly since it has a different local copy of the repo than the one
that you and codex are sharing". Claude coordinates pulls and pushes for
the checkout that Claude and Codex share.
