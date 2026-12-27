"""Check an augmented Open query against a changing synthetic service at use."""
from pathlib import Path
from textwrap import indent

from . import activation_race as race, compare_worker, evidence, gslt, learn_probe
from . import recover_probe, search, trial_collection
from .probe import require


def install(run, keys):
    """Extend only the authenticated entry of the checked collector."""
    source = trial_collection.install(run, keys, checked=True)
    dispatch = 'for (@actor <- role) { route!(actor, signal, *actual.toString(), *reply) }'
    require(source.count(dispatch) == 1, "unexpected TrialCheck dispatch")
    body = indent(Path(__file__).with_suffix(".rho").read_text(), " " * 18)
    return source.replace(dispatch, "for (@actor <- role) {\n" + body + "                }")


def exercise(run, issue, expect, inspect, ledger, seed):
    """Use the usual review gates. Change only the service between Act and Result."""
    reviewed, ticket = expect("agent", ["Propose", "genesis", "Open", race.OPEN], "Reviewed")
    pending = [ticket, "Open", race.OPEN]
    snapshot = [seed[0], [], pending]
    require(reviewed["state"] == snapshot, "wrong Open proposal")
    search.trials(expect, snapshot, race.OPEN_ANSWER, linked=False, checked=True)
    report = race.comparison(run, ledger, inspect, snapshot)
    _, activation = race.authorize(expect, inspect, snapshot, report, mode="Augment")
    current = compare_worker.complete_rows(ledger.pages(1))
    require(current == activation[3], "service already changed before Augment")
    adopted, _ = expect("runner", [*activation[:3], current], "Adopted")
    active = [[*pending, "Augment"]]
    facts, progress = seed[0], ["Practice", "Open"]
    require(adopted["state"] == [facts, active, progress], "wrong augmented rule")
    trial_collection.require_empty(expect, "trial record survived Augment")

    comparisons = []
    previous_result = None

    def refuse(actor, signal):
        reply, _ = expect(actor, signal, "Ignored")
        require(reply["state"] == [facts, active, progress] and reply["details"] == [],
                "unmatched Result changed the turn or produced a comparison")

    # Re-observing A changes the order alone. An independent delivery
    # then changes membership. Neither update enters the agent's Past.
    for label, change, answer in (
        ("unchanged", None, ["Ids", ["B", "A"]]),
        ("order", ["A", "Active", "Now"], ["Ids", ["A", "B"]]),
        ("delivery", ["A", "Delivered", "Now"], ["Ids", ["B"]]),
    ):
        def step(actor, signal):
            nonlocal facts, progress, previous_result
            kind, after, effect, details = gslt.reduce(actor, facts, signal)
            if kind == "Note" and label == "delivery":
                refuse("agent", signal)
                refuse("helper", previous_result)
            reply, deploy = expect(actor, signal, kind)
            if kind == "Act":
                # Only Did ledger entries inform this prediction. The earlier
                # Did Open answer must not become a new ledger observation.
                details = race.OPEN_ANSWER
            if kind == "Note":
                number = facts[4][1]
                require(signal == ["Result", number, "Open", answer], "unexpected service result")
                verdict = "Equal" if answer == race.OPEN_ANSWER else "Different"
                details = [ticket, number, deploy, race.OPEN_ANSWER, answer, verdict]
                progress = []
            require(reply["state"] == [after, active, progress] and reply["effect"] == effect
                    and reply["details"] == details, f"wrong {kind} during {label}")
            facts = after
            if kind == "Act" and change:
                ledger.update(*change)
            if kind == "Note":
                previous_result = signal
                comparisons.append(details)
                if label == "delivery":
                    refuse("helper", signal)
            return reply, deploy

        state, outcome = learn_probe.turn(step, ledger, "Open", label)
        require(outcome["invoked"] and outcome["result"] == answer, "Augment lost the service answer")
        view, _ = inspect()
        require(view["state"] == state and progress == [], "turn lost after Pause")

    # A new worker can propose a lesson. Its draft grants no authority.
    require(recover_probe.disposable(view)[:3] == ["Propose", ticket, "Attention"],
            "lost the Open parent after a different answer")
    return comparisons


if __name__ == "__main__":
    print(install("0" * 32, evidence.KEYS), end="")
