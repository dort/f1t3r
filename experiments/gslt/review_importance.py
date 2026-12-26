"""Synthetic examples for reviewing the binding of a new depends line to a model call."""
from . import importance_component as component
from . import decision_reference as model


def check():
    entries = ["promise:017"]
    table = {"promise:017": dict(unresolved=True, obligation="answer", issuance_id="issue-17")}
    first, = component.intake(entries, table)
    saved = component.consume(first, request_id="call-1")
    # New model call, same still-open promise, a newly written line.
    fresh, = component.intake(entries, table)
    second = component.consume(fresh, request_id="call-2")
    yield "first leftover", component.cleanup(saved, [saved])
    yield "fresh line for same promise", component.cleanup(second, [saved])
    yield "two requests accepted for same issuance", (saved["request_id"], second["request_id"])

    bound = model.bind_depends(entries, attempt_id="call-1", obligations=table)
    for outcome in ("unknown", "rejected", None, "interrupted-tool", "answered"):
        attempt = dict(request="call-1", outcome=outcome)
        yield "outcome " + str(outcome), model.propose(attempt=attempt, bound=bound, obligations=table)[0]


if __name__ == "__main__":
    for label, result in check():
        print(label, result)
