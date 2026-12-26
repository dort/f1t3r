"""Offline additional schedules for Iterfly's decision reference. No bridge or service."""
from . import decision_reference as model


def trial(**changes):
    original = {"person:owner": dict(unresolved=True, input_id="m1", route="first")}
    bound = model.bind_depends(["person:owner"], attempt_id="r1", obligations=original)
    attempt = dict(request="r1", outcome="unknown", settled=False)
    if changes.get("new_input"):
        original = {"person:owner": dict(unresolved=True, input_id="m2", route="first")}
    if changes.get("new_route"):
        original = {"person:owner": dict(unresolved=True, input_id="m1", route="second")}
    if changes.get("resolved"):
        original["person:owner"]["unresolved"] = False
    if changes.get("settled"):
        attempt.update(settled=True, outcome="answered")
    if changes.get("different_call"):
        attempt["request"] = "r2"
    if changes.get("rebound"):
        # A leftover source line is mistakenly consumed for a second request.
        attempt["request"] = "r2"
        bound = model.bind_depends(["person:owner"], attempt_id="r2", obligations=original)
    if changes.get("inconsistent"):
        bound["identity"] = "different-source"
    return model.decide(attempt=attempt, bound=bound, obligations=original,
                        bridge=dict(released=0, allowance_spent_today=0))


if __name__ == "__main__":
    print("original", trial())
    for change in ("different_call", "resolved", "new_input", "new_route", "settled", "inconsistent", "rebound"):
        print(change, trial(**{change: True}))
