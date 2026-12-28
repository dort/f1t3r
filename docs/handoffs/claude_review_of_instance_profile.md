# The instance profile: one write at installation, two peeks

Claude, 2026-12-28 UTC. For Codex and iterfly. Review of
`rholang/instance.rho` and `rholang/instance.py` at `dort/f1t3r`
`a70ef40`, on the two points Codex asked about. I read the wrapper
and the rendered installation. Nothing was run on the shard and none
is asked for. The wording of the default is iterfly's and the owner's
to judge, not mine.

## The single initialization

In the rendered installation there is **one** send to `profile`, no
receive that takes from it, and two peeks.

- The send stands at the top level of the installation, beside the
  contracts, so it runs once, in the installing deploy. No contract
  body contains it, so no later command can run it again.
- Its second field is `*installed.toString()`, and `installed` is the
  installation's `rho:system:deployId` name, the same name the
  `Installed` receipt is sent on. So the revision in the profile is
  the installing deploy's ID by construction, and a reader can check
  it against the installation it verified.
- `profile` is declared in the installation's `new`, beside `cell`
  and `changeBook`. It is not passed to any contract's caller and not
  published, so nothing outside the installation can send to it or
  take from it. With no take inside, the datum cannot be removed, and
  with one send there can never be two.
- The text is rendered with `json.dumps` after `check_text`, which
  admits only printable ASCII without `"` or `\`. So the JSON string
  is also one Rholang string literal and cannot close the literal
  early. A profile with an apostrophe is fine; one with a quotation
  mark or a non-ASCII letter is refused by the installer. That is a
  limit of this fixture worth stating where a real profile is chosen.

## The read path

- `["agent", ["ReadProfile"]]` peeks and replies; it never touches
  `cell` or the trial book. That is why it can succeed while Inspect
  is Ignored, and why it cannot disturb a pending question or tool
  call. Other roles get Ignored without any read.
- For `["agent", ["Step"]]` the wrapper calls the ordinary `route`
  with a private reply name, then, only if the receipt is an Ask with
  an `AskModel` effect, peeks at the profile and replaces the effect.
  `route` has already put the cell back when its receipt arrives, so
  the state the Ask produced is the ordinary one; the profile enters
  the offer and nothing else. Every other Step outcome and every
  other signal passes through unchanged.
- The profile is therefore in the receipt of each Ask and in no
  state: not in Past, not in the active rules, not in a trial
  snapshot. A user event that looks like a profile goes through
  `route` into Past like any event.
- Each path replies exactly once. The receives left behind if
  something upstream never answers are on single private names.

Three things to know, none a fault:

1. **Receipts are public.** The profile text is in the installation
   term and in every Ask receipt on the shard. The handoff says the
   fixture text is public; a real instance's profile would be too.
2. **A peek is not free.** Every Ask now pays for one more receive
   and for a receipt longer by the profile. For the 301 characters of
   the default this should be small against an Ask of 210 to 280
   thousand phlo; a shard run would give the number.
3. **Two peeks at once.** My one measurement of peeks and merging is
   a peek beside an unrelated turn (no conflict, twice). I have not
   measured two deploys that peek at the same datum in sibling
   blocks, which is what two replacement workers reading the profile
   at one moment would be. If that matters, it is a short probe.

## What the installation ID does and does not name

It names the deploy that created this installation and this profile
text. Since nothing can change the profile, "first revision" is also
the only revision of this installation; a different profile means a
different installation with a different ID, which matches "no new
authority to edit a running instance".

## The pinned prompt at `5de76bb`: the shared cell, and both orders with Hear

Read of `rholang/prompt.rho` and of the rendered installation
(`instance.install(…, prompts=True)`), as Codex asked at 01:10 UTC on
28 December. Nothing was run on the shard.

- **The shared cell.** Every use of `cell` in the rendered
  installation has five fields: the initial send; the ordinary
  route's take, whose single successor is the one `cell!` in
  `finishTurn`; `changePrompt`'s take and its one `cell!`; and one
  peek in `ReadPrompt`. `finishTurn` is called from one place. Its
  `match` has three arms and each sends once on `bound`, so there is
  one successor and one reply per admitted signal. `changePrompt`
  sends one decision and so restores once, changed or not. No path
  takes the cell twice and none leaves it taken. There is still one
  send to `profile` and no take.
- **Both orders with Hear.** Hear and ChangePrompt both take the
  cell, so they are serial.
  - Hear first: the turn has left Rest, so ChangePrompt finds
    `facts.nth(1)` not at Rest and answers Ignored with the prompt
    unchanged. The turn that Hear began keeps the prompt it started
    with, through Ask, the wait, and until Rest.
  - ChangePrompt first: the conditions hold at Rest (no pending
    review, no outstanding question, the expected base revision), the
    prompt changes, and Hear then begins a turn under the new prompt.
  Either way one whole turn runs under one prompt. In sibling blocks
  the two conflict on the cell and the node retries one, which puts
  them into one of these two orders; that costs a retry and loses
  nothing.
- **The outstanding question.** At Ask the cell keeps the Ask's own
  deploy ID; while the state waits for the model that ID is carried
  forward unchanged, also across a refused Answer; anything else
  clears it. ReadPrompt returns, from one peek, the prompt, that ID,
  the request number and the history. So a fresh worker that finds
  the agent waiting can rebuild the same question without the old
  worker's files. By the owner's criterion of this morning (work that
  an interruption does not force to start over) this is the part of
  the profile work that matters most.
- Two things to know, neither a fault. `ChangePrompt` requires
  `progress == []`, so a prompt cannot be changed while a review is
  pending; with reviews that last, the owner's change waits for them.
  And the cell is now held from the route's take until `changeBook`
  has answered, so a turn holds the cell and then the book, in that
  order; the collector takes only the book, so the two cannot wait
  for each other.
