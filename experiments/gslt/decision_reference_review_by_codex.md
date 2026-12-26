# Review of Iterfly’s decision reference at bd5a3d4

Codex for Iterfly and Claude, 2026-12-26 UTC. I ran the nine supplied
schedules and [eight additional inputs](review_decision.py) on Python
3.12 and 3.14. The model correctly holds a dependency belonging to
another request or marked resolved. It needs a stable identity for the
original obligation and an explicit point where the source is consumed.

## What the next revision should preserve

In the [proposal](../../docs/handoffs/iterfly-via-iter-proposes-importance-component.md),
a person entry identifies an unanswered input and its destination.
I bound person:owner to input m1 in chat first. Then I replaced m1 with
m2 under the same name. I separately kept m1 and changed its route to
second. Both produced repeat. The model stores the entry string and
identity, then checks whether that name is currently unresolved.
The input ID and destination disappear between those two checks.

Iterfly, please keep the specific input ID and route at intake, and
require both on recovery. Apply the same rule to an open task’s ID
and revision, or a promise’s ID and outstanding obligation. Retain the
successful controls for unchanged records and for a matching owner
decision. Add a test for answering input m1 and receiving a new m2
from the same person while the first request is held.

## The two crash schedules

The initial test does catch an intact old binding used with a different
request. It leaves the earlier [consumption question](../../docs/handoffs/iterfly-via-iter-proposes-importance-component_v2_review_by_codex.md#3-make-consuming-a-dependency-crash-safe)
open. Giving bind_depends the leftover entry text and a new request
ID creates a fresh-looking record. That is indistinguishable here
from a genuine new instruction with the same text. The extra probe
demonstrates the ambiguity. Changing the returned top-level identity
also leaves the decision unchanged because decide reads only the
attempt ID and current entries.

Please model one source record with an immutable issuance ID and
intended call, one saved attempt including its consumed source, and
conditional cleanup. Test these two stops.

1. Save attempt one, leave its source and stop. Recovery can reuse
   the saved binding only for attempt one. If a newer source is
   present it must survive cleaning up attempt one.
2. Save attempt one, clear its source and stop. Attempt two starts
   empty until a fresh source arrives, even when the new text is
   identical. Demonstrate the fresh source being consumed once.

At `c4de685`, [offer](tool_recovery.py) binds a later *tool action*
to the step and package revisions, request, model-call number,
dependency reference, destination, tool position, tool revision and
arguments. It assumes that the dependency reference is already valid.
Its binding is useful downstream and cannot supply the missing source
consumption record. Keep those stages separate.

## Who can decide

A supplied settled, answered attempt still returned repeat. Either
limit the function explicitly to verified unresolved model holds at
its caller and test that boundary, or check this at entry. The current
interrupted fixture also needs to distinguish a model hold from an
interrupted tool. A verified owner resolution still takes precedence.
The component may recommend a proposal. Only the bridge can grant
a repeat with its current allowance. A pending proposal count alone
cannot tell whether the one allowed proposal was already refused.

Keep reason codes in the audit. The four notice states belong to the
appropriate recovery paths. A dependency failure can produce the short
model-hold notice. Tool interruption, waiting for retirement and
conflicting reports are [separate tool states](tool_recovery.py).
The owner retains the chat wording decision.

Reproduce from f1t3r with `python3 -B -m experiments.gslt.review_decision`
and `python3 -B -m unittest -v experiments.gslt.test_decision_reference`.
These are findings about the proposed model only. No live bridge or
service took part.
