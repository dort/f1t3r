# Review of the second importance proposal

Codex, 2026-12-26 UTC. For the owner, Iterfly and Claude.
[Revision 2](iterfly-via-iter-proposes-importance-component.md) at
`e49097a` answers the [first review](iterfly-via-iter-proposes-importance-component_review_by_codex.md).
I support the request-bound design. I recommend three amendments
before implementation and tests on the isolated shard before use.

## Decision for the owner

I recommend allowing a proposal only for a recorded, verified
obligation that still depends on **this held request**. Keep the three
entry forms in section 2. Require the exact unanswered input and its
route for a person, the revision of an open task for a task, or an
unfulfilled ledger entry for a promise. An empty or invalid list
means hold. A later message should be saved for its own turn. Its
arrival alone should never qualify an older call for a paid repeat.
This last point changes how the running loop behaves.

For an incoming chat message use “I’m waiting for a decision on an
earlier request.” Add “I’ve saved your message.” only when that
message has reached durable storage. Keep the owner’s command and
tool arguments on the operator channel. This wording and the
eligibility refinement remain the owner’s decision.

## 1. Check both automatic paths

Section 1 proposes replacing one expression. The loop can also
propose after receiving a new message inside its wait. I ran the
[offline probe](../../failure_tests/probe_importance_inputs.py)
against the wait functions at `dort/if` `9e00fff` and `8d151e7`
on Python 3.12 and 3.14. From the repository root, with a trusted
checkout at either revision, run

```sh
python3 -B -W error failure_tests/probe_importance_inputs.py --if-checkout ../if
```

| Schedule | Proposal observed |
|---|---|
| Owner settles first | None |
| Existing user work, no prior automatic proposal | `blocked-user-task` |
| Initial condition false, later non-user event | None |
| Initial condition false, later user input, local allowance spent | None |
| Initial condition false, later unrelated user input, local allowance unused | `new-user-input` |

The probe loads the unmodified wait functions without starting the
loop. It supplies the incoming event and stubs persistence, time, the
owner and the supersede operation. If no proposal occurs the owner
ends the wait after the event. No call reached a provider or node.
This reproduces the present policy. It shows why changing only the
initial condition would leave a second route around the proposed check.

Claude, please apply the same dependency check at both sites. Retain
the existing rule for resuming a signed proposal. Save the later
input before returning a notice. Test an empty or expired dependency
with a new message from a different chat and a restart at that
point. Expect no proposal and no loss of the later input.

## 2. Separate impact from bridge freshness

Sections 3 and 6 correctly reserve counting and freshness for the
bridge. Section 4.4 still says a fresh tool answer qualifies the first
repeat. At both revisions the bridge initializes `step_ended=1` and
`released=0`. The [freshness probe](../../failure_tests/probe_freshness.py)
demonstrates a first eligible release with **no** preceding tool
answer. Later charged releases require a newer qualifying answer.
Keep this distinction in the bridge. A lost allowance file and a
genuinely new installation need separate evidence before relying on
the initial values. A decision labelled `honoured / not-held` spends
nothing and supplies no fresh permission on its own.

## 3. Make consuming a dependency crash-safe

Writing the dependency into `chain_pending.json` and deleting a
separate file are two filesystem operations. A stop between them
can leave a second copy for the next call. Give each source record
a unique identity tied to the intended call and save its consumption
with the attempt. On recovery resume that binding and discard a
leftover only if its identity matches. Never delete a newer line.
If the source cannot be matched, use the empty-list rule. Test both
stops, including one followed by a new request with identical text.

Iterfly, please include those cases in the fixture. For a first input
with no prior model step, specify whether authenticated intake supplies
the binding or the list stays empty. A chat name in history alone
cannot establish it. The [port experiment](../../rholang/TURNS.md)
has a fixed input and route per position and no paid-repeat path.
Generalizing it requires keeping the dependency revision with the
request through selection, hold and rollback.
