"""Compare qualifying retirements with MM2, then hold out the next Open draft."""
import argparse
from collections import Counter
from itertools import permutations, product
from pathlib import Path

from rholang import learn, learn_probe, row_cells, row_forecast, row_strategy
from rholang.probe import require
from rholang.test_search import candidates
from .check_row_evidence import RUN, compare_actions
from .check_row_seal import snapshot


def step(state, signal, writer, role="runner", strategy="BothWaiting"):
    return row_forecast.transition(state, role, signal, writer, run=RUN, strategy=strategy)


def cases(drafts):
    for draft in drafts:
        initial, _ = row_cells.transition([], "agent", ["Begin", "genesis", "Open", draft], "draft", run=RUN)
        for mask in product((False, True), repeat=len(row_cells.ORDER)):
            state, rows = snapshot(initial, mask)
            retired = ("Retired", "draft", "owner")
            for commit in (False, True):
                live = state
                if commit:
                    live, reply = row_cells.transition(state, "runner", ["SealRows", "draft"], "seal", run=RUN)
                    if reply["kind"] == "Gap":
                        continue
                (empty, past), result = step((live, []), ["RetireTest", "draft"], "owner", "owner")
                require(result["kind"] == "Retired" and not empty, "retirement failed")
                if not commit:
                    require(not past, "learned from an unsealed retirement")
                    yield [*rows, retired], None
                    continue
                selected = ("Sealed", "draft", *live[-1])
                facts = [*rows, retired, selected]
                if not past:
                    require(live[-1][0] == "Teach" and live[-1][1] in ("a", "b"), "lost an eligible sample")
                    yield facts, None
                    continue
                (ticket, seal, owner), = past
                key = seal[1] if seal[0] == "Teach" else "Covered"
                costs = [str(n) for _, *totals in row_forecast.scores(past) for n in totals]
                yield facts, ("Sample", ticket, key, seal[-1], owner, *costs)
                yield [*rows, selected], None
                yield [*rows, selected, ("Retired", "other", "owner")], None
                yield [f for f in facts if f != ("Agreed", "a")], None
                if key != "Covered":
                    yield [f for f in facts if f[:2] != ("Result", key)], None
                wrong = "d" if key == "c" else "c"
                yield [*rows, retired, ("Sealed", "draft", "Teach", wrong, "seal")], None


def training_copy(draft, ticket, past, report):
    """Replay one completed schedule on the history-bearing copy, including its seal."""
    strategy = report["strategy"]
    state, _ = step(([], past), ["Begin", "genesis", "Open", draft], ticket, "agent", strategy)
    for group in ["ab", *report["groups"]]:
        for key in group:
            state, result = step(state, ["CheckRow", ticket, key], ticket + key, strategy=strategy)
            require(result["kind"] == "Checked", "missing training row")
    state, result = step(state, ["SealRows", ticket], ticket + "-seal", strategy=strategy)
    require(result["kind"] == "Sealed", "missing training decision")
    (_, samples), _ = step(state, ["RetireTest", ticket], ticket + "-retire", "owner", strategy)
    return samples


def observed(report):
    """Only count completion after the final reader saw the seal with all replies accounted for."""
    last = report["stops"][-1]
    require(last["step"] in ("Teach", "Covered") and not last["missing"], "incomplete schedule")
    groups = len(report["groups"])
    return last["evaluations"], groups, int(groups == 1)


def hold_out(drafts):
    """Compare two completed examples with a distinct unseen third, in every order."""
    eligible = [d for d in drafts if learn.example(d, "Open")[1] not in ("a", "b")]
    reports = {name: [row_strategy.exercise(d, name) for d in eligible] for name in row_cells.STRATEGIES}
    counts = {name: Counter() for name in reports}
    for first, second, third in permutations(range(len(eligible)), 3):
        expected = []
        for name, trials in reports.items():
            totals = [a + b for a, b in zip(observed(trials[first]), observed(trials[second]), strict=True)]
            expected.append([name, *totals])
        for name, trials in reports.items():
            past = training_copy(eligible[first], "one", [], trials[first])
            past = training_copy(eligible[second], "two", past, trials[second])
            state, _ = step(([], past), ["Begin", "genesis", "Open", eligible[third]], "new", "agent", name)
            _, reply = step(state, ["RowForecast", "new"], "read", strategy=name)
            forecast = row_forecast.observe(reply, "read", run=RUN, ticket="new")
            require(forecast == dict(samples=2, totals=expected, commands=[]), "different forecast or authority")
            # The forecast has no access to the third draft's outcome.
            _, checks, groups, fits = next(row for row in forecast["totals"] if row[0] == name)
            actual_checks, actual_groups, completed = observed(trials[third])
            counts[name].update(triples=1, one_group=completed, two_prior_fits=int(fits == 2),
                                missed_after_two=int(fits == 2 and not completed),
                                checks_error_twice=abs(checks - 2 * actual_checks),
                                groups_error_twice=abs(groups - 2 * actual_groups))
    return {name: dict(count) for name, count in counts.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mork", type=Path, required=True)
    args = parser.parse_args()
    drafts = list(candidates("Open"))
    for program in drafts:
        learn_probe.check_mork(args.mork, program)
    print(dict(compare_actions(args.mork, "row_forecast.mm2", cases(drafts))))
    print(hold_out(drafts))
