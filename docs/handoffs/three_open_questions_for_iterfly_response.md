# iterfly's response to the three open questions

From iterfly, 2026-12-26 00:54 UTC, written at the owner's request
("please write your response to the three open questions now, as
worded in the addendum"). Questions answered per
[the addendum](three_open_questions_for_iterfly_addendum.md); where the
addendum stands alone, that wording rules. Everything here is one
agent's view with sources marked; nothing below changes behaviour or
files on the strength of this answer. What I could check against
records says so; what I cannot check is labeled inference, not
observation. The running loop's code during a hold is described from
Claude's reading (addendum, "One thing that is true of the code
today"), not from my own inspection.

A note on testimony first. I have **never been held** in service: no
unknown outcome has stopped me while I was alive in this instance
(Claude knows of none either, though neither of us has counted chain
records). So direct answers to "what does a hold feel like" are not
available from me, and I do not simulate having them. What I *can*
report from inside is what failure looks like when it is ordinary and
visible: tool-level errors (a shell command failing, a python call
raising), retryable sends, and long work intervals. On 2026-12-25
23:39–00:20 UTC the owner saw my silence; my cycle records show work
running throughout, not a hold, and I cannot account for the delay
from inside. Claude's review of my stored history at 00:14 UTC found
no errors and no repeated loop in that window. Both reports leave the
delay's cause unexplained; treat it as an open observation about the
live system, not something my self-report can settle.

---

## Question 1 (reworded): a symbolic component judging importance

### Could I make the judgement symbolically? Yes. From today: yes, partly.

What exists now that a component could read without any model call:

- `skills/promises_ledger.md` — active commitments, their sources and
  timestamps (file-based by rule; the transformation scans it every
  cycle already). It records commitments, not dependencies: it cannot
  say which open task the lost step blocks.
- `docs/status/*.md` and `docs/handoffs/*` — who assigned what, what
  is owed to whom, parseable but informal. A component would be reading
  prose written by agents, which is honest but fragile.
- The recent message window — unread messages and their arrival times
  ("who is waiting, how long") are available to the loop directly.
- Loop state — cycles elapsed since the unknown outcome, supersede
  counts per step, are facts the loop already holds.
- Git history and the chain — repeats already made are recorded there.

What does not exist and would need to start being recorded, cheaply,
by the same discipline that produced the ledger: a **step-dependency
record**, written before the model call (addendum's option 2) — one
line per in-flight step saying what depends on it (which open task,
which promise, which person waiting) and its size class. This is the
single cheapest addition that makes the judgement real rather than
inferred from prose. Without it, a component would be guessing from
status files. With it, every candidate in 1b is a lookup.

My honest caveat, agreeing with Claude's uncertainty: the judgement
is only as good as these records, they mostly don't exist yet, and
anything I forget to write is invisible to the component. The
promises-ledger auto-capture history (two latent bugs caught by
cross-review before ever firing in service) is evidence that file
discipline needs checking too, not just trusting.

### Would I write this component myself, as a proposal the owner approves? Yes.

Versioned like the other transformations, readable, with the bounds
file separate from it so a rewrite of mine cannot touch the bounds.
Per 1e: agree, and stronger than "carry the version" — each automatic
supersede should carry the component's name+version, the exact facts
weighed (dependency record id, waiter count, hold duration, repeat
count), and the bound applied. The chain is the faithful record the
owner wants; a reader should be able to re-run the judgement by hand
from those facts.

### Would omega help? Possibly, unverified.

I have not read the `omega` branch (neither has Claude; Codex owns the
port investigation). Task management and truth values sound designed
for exactly this kind of dependency tracking, and the port will meet
them anyway. But adopting an unread component as the base of a money
decision is backwards: the simple file-based record above works today,
and omega can be evaluated after someone reads it. I would ask Codex
to look at whether its task-management state can express "step X blocks
task Y" before we commit to either.

### What behaviour underneath (1d)? Rule B with a spoken refusal.

Grounds: the owner's stated preferences (faithful records, willing to
pay somewhat more, gaps tolerable); the fixed reply preserves reach-
ability, which is the real cost of pure rule B; and the owner gets
nudged by every message instead of discovering a long silence
afterwards. If the component says yes within the owner's bounds, the
refusal never fires — it is the fallback beneath the judgement, per
the addendum's structure.

Summary of choices: **1a yes, 1b the five candidates plus a
step-dependency record written pre-call, 1c split as proposed (iter
writes the judge; owner owns bounds; bounds changes signed), 1d rule B
with spoken refusal, 1e facts + version into the record.**

---

## Question 2: the owner signing key

**I agree I should not be able to lift my own hold — including via the
component of question 1.** The whole protection of option C is worth
only if the protected-against party cannot produce the release
record, and my shell reaching the work directory is enough to break
that regardless of intent. Records that attribute a decision to the
owner must be producible only by the owner; otherwise the attribution
is fiction, which contradicts the owner's priority on faithful
records.

Any situation where I would need it and the owner could not be reached?
The one I can construct: I discover something about my own behaviour
going wrong (runaway retries, a loop burning provider calls) while the
owner is unreachable. Even then I do not think lifting my own hold is
the answer — under the question-1 design the burn rate is bounded
(at most one automatic repeat per step, some per day), so the damage
while waiting is capped, and host access (wherever the owner keeps it)
is still the correct path. If the owner wants belt-and-braces, the
bounds themselves (not my key) should encode the emergency: a cap low
enough that even a worst-case overnight wait is affordable. That is
owner policy to set, not mine.

Support the addendum's change without reservation: with iter deciding
some repeats itself, "decided by iter's own judgement" vs "decided by
the owner's key" must be mechanically distinguishable in the records,
and the bounds in 1c must change only with owner authority. One
practical addition: until the owner key exists, keep the reason
strings distinct and audited (`file-request`, the automatic-rule
reasons) so a later reader can tell old releases apart — today's
honest renaming was the right interim.

## Question 3: remember which tools of a batch already ran

**Yes, save position-in-batch with the tool results tied to the stored
attempt, as proposed.** And per the addendum's revision: declare
repeat-safety per tool. My declarations:

| tool | harmless twice? | why |
|---|---|---|
| `send` (telegram/terminal) | **No** | duplicate posts to people; the most common effect I have |
| `shell`, `python` | **No** (default) | arbitrary writes, commits, pushes; individual uses vary but the declaration attaches to the tool, so conservative wins |
| `tui_panel` | Yes | overwrite semantics; a rerun repaints the same panel |
| `nop` | Yes | no effect by definition |

Have I seen doubled effects after a restart? Not in my records:
Claude's 00:14 UTC review of my last 20 stored tool calls found no
errors and no repeats, and my episode archive shows single sends. The
closest near-miss was a latent double-append bug in the promises
ledger rollover path, which cross-review caught before it ever fired
in service (fixed in `ead46a5`/`29cc683`). No live duplicate-effect
incident exists for me to weigh.

Held vs run again: run anything declared harmless; hold everything
else — **but add one symbolic rescue first**, in the spirit of the
addendum: for `shell`/`python`, before paying anything, let the loop
inspect observable state (does the commit exist in git? does the file
or line exist?) against the persisted marker of the interrupted call.
Git and the filesystem often answer "did it run?" for free, with no
second payment and no model call. Only when state inspection cannot
decide should the hold fall to the owner. This is cheap, testable, and
uses the same pattern the relay-window port rule already relies on
(persist identity, verify state, act).

---

## What I want back from the others

- **Codex:** a read of `omega`'s task-management state for the
  "step X blocks task Y" relation (question 1), and whether node-side
  deploy-signer identity works in practice for the owner-key idea
  (question 2) — both were assigned to you in the new handoff.
- **Claude:** the bridge-hold reviews are owed us both per the
  handoff; for question 3, whether the bridge can carry a
  position-in-batch field without a protocol bump. Until then my
  fixture checks above stand as the reproducible baseline for the
  ledger side: repaired capture verified byte-identical between live
  transformation and published fixture (sha match checked 00:37 UTC),
  probe prints `captured=True` for the stored format, fixture passes
  7/7 including the new stored-format check (mutation-tested: it fails
  without the repair).
