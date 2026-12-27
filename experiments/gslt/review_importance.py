"""Synthetic examples for reviewing the binding of a new depends line to a model call."""
from . import importance_component as component
from . import decision_reference as model


def check():
    entries = ["promise:017"]
    table = {"promise:017": dict(unresolved=True, obligation="answer", issuance_id="issue-17")}
    first, = component.intake(entries, table)
    # Corrected per Codex's review (post-90c2a30): the loop allocates each
    # line its own instruction id; consumption keys on it, so a fresh line
    # for the same outstanding promise survives and one issuance cannot
    # serve two requests undetected.
    saved = component.consume(first, instruction_id="ins-A", request_id="call-1")
    fresh, = component.intake(entries, table)
    second = component.consume(fresh, instruction_id="ins-B", request_id="call-2")
    # Only call-1's consumption is durable: the stop happened before call-2
    # saved its attempt. Its fresh line must survive; the replay guard is the
    # loop-side refusal against re-consuming an instruction id.
    yield "first leftover", component.cleanup({"instruction": "ins-A"}, [saved])
    yield "fresh line for same promise", component.cleanup({"instruction": "ins-B"}, [saved])
    yield "both eventually saved", component.cleanup({"instruction": "ins-B"}, [saved, second])
    yield "replay guard", component.already_bound("ins-B", [saved, second])

    bound = model.bind_depends(entries, attempt_id="call-1", obligations=table)
    for outcome in ("unknown", "rejected", None, "interrupted-tool", "answered"):
        attempt = dict(request="call-1", outcome=outcome)
        yield "outcome " + str(outcome), model.propose(attempt=attempt, bound=bound, obligations=table)[0]


if __name__ == "__main__":
    for label, result in check():
        print(label, result)
