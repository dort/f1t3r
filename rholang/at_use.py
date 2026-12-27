"""Check an augmented Open query against a changing synthetic service at use."""
from pathlib import Path
from textwrap import indent

from . import activation_race as race, compare_worker, evidence, gslt, last_open, learn_probe
from . import recover_probe, search, trial_collection
from .probe import require


def install(run, keys, *, recheck=False):
    """Extend only the authenticated entry of the checked collector."""
    source = trial_collection.install(run, keys, checked=True)
    dispatch = 'for (@actor <- role) { route!(actor, signal, *actual.toString(), *reply) }'
    require(source.count(dispatch) == 1, "unexpected TrialCheck dispatch")
    name = "recheck.rho" if recheck else "at_use.rho"
    body = indent(Path(__file__).with_name(name).read_text().replace("RUN_ID", run), " " * 18)
    return source.replace(dispatch, "for (@actor <- role) {\n" + body + "                }")


def exercise(run, expect, inspect, ledger, seed, *, scenario):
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

    recheck = scenario == "Recheck"
    retain = scenario == "LastOpen"
    comparisons = []
    previous_result = None
    recorded = None
    if retain:
        last_open.read(run, expect)  # no prediction yet

    def refuse(actor, signal):
        reply, _ = expect(actor, signal, "Ignored")
        require(reply["state"] == [facts, active, progress] and reply["details"] == [],
                "unmatched Result changed the turn or produced a comparison")

    def check_open(actor, ref, number, expected=None):
        # The third field names this read. Past cannot identify the Result deploy.
        kind = "Ignored" if expected is None else "Checked"
        reply, read = expect(actor, ["CheckOpen", ref, number], kind)
        details = [] if expected is None else [ref, number, read, *expected]
        require(reply == dict(run=run, kind=kind, effect=["Quiet"], details=details),
                "wrong Open observation")
        return details

    def read_after_note(label, number, expected):
        if label == "order":
            # Discard the first observation. Reconstruct it from a fresh peek.
            check_open("agent", ticket, number, expected)
        if label == "delivery":
            check_open("helper", ticket, number)
            check_open("agent", activation[1], number)  # the approval ID
            check_open("agent", ticket, previous_result[1])
        return check_open("agent", ticket, number, expected)

    # Re-observing A changes the order alone. An independent delivery
    # then changes membership. Neither update enters the agent's Past.
    for label, change, answer in (
        ("unchanged", None, ["Ids", ["B", "A"]]),
        ("order", ["A", "Active", "Now"], ["Ids", ["A", "B"]]),
        ("delivery", ["A", "Delivered", "Now"], ["Ids", ["B"]]),
    ):
        verdict = "Equal" if answer == race.OPEN_ANSWER else "Different"
        expected = [race.OPEN_ANSWER, answer, verdict]
        act = None

        def step(actor, signal):
            nonlocal facts, progress, previous_result, act, recorded
            kind, after, effect, details = gslt.reduce(actor, facts, signal)
            if kind == "Note":
                require(signal == ["Result", facts[4][1], "Open", answer], "unexpected service result")
                if recheck and label == "unchanged":
                    check_open("agent", ticket, signal[1])  # still waiting for Result
                if label == "delivery":
                    refuse("agent", signal)
                    refuse("helper", previous_result)
                if retain and label != "unchanged":
                    last_open.read(run, expect)  # this Act displaced the previous record
            reply, deploy = expect(actor, signal, kind)
            if kind == "Act":
                # Only Did ledger entries inform this prediction. The earlier
                # Did Open answer must not become a new ledger observation.
                details = race.OPEN_ANSWER
                act = deploy
            elif kind == "Note":
                if scenario == "AtUse":
                    details = [ticket, signal[1], deploy, *expected]
                progress = []
            require(reply["state"] == [after, active, progress] and reply["effect"] == effect
                    and reply["details"] == details, f"wrong {kind} during {label}")
            facts = after
            if kind == "Act" and change:
                ledger.update(*change)
            elif kind == "Note":
                if label == "delivery":
                    refuse("helper", signal)
                if retain:
                    recorded = [ticket, signal[1], act, deploy, *expected]
                else:
                    comparisons.append(read_after_note(label, signal[1], expected) if recheck else details)
                previous_result = signal
            elif retain and kind == "Hear" and label == "delivery":
                # Recover the second result only after the next input.
                comparisons.append(last_open.read(run, expect, recorded))
            elif retain and kind == "Ask" and label == "unchanged" and recorded:
                comparisons.append(last_open.read(run, expect, recorded))
            elif recheck and kind == "Ask" and label == "delivery" and effect[2][1][:2] == ["Did", "Open"]:
                # Step advances the counter even though the newest entry is still Did Open.
                check_open("agent", ticket, previous_result[1])
            return reply, deploy

        state, outcome = learn_probe.turn(step, ledger, "Open", label)
        require(outcome["invoked"] and outcome["result"] == answer, "Augment lost the service answer")
        view, _ = inspect()
        require(view["state"] == state and progress == [], "turn lost after Pause")

    if retain:
        last_open.read(run, expect, role="helper")
        last_open.read(run, expect, recorded)  # discard this observation
        comparisons.append(last_open.read(run, expect, recorded))
        require(len(comparisons) == 3, "missing retained comparison")

    # A new worker can propose a lesson. Its draft grants no authority.
    require(recover_probe.disposable(view)[:3] == ["Propose", ticket, "Attention"],
            "lost the Open parent after a different answer")
    return comparisons


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recheck", action="store_true", help="compare in a separate read after Note")
    print(install("0" * 32, evidence.KEYS, recheck=parser.parse_args().recheck), end="")
