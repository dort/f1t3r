"""Check the live work range with MM2 and compare it with the original Forecast suffixes."""
import argparse
from collections import Counter
from itertools import product
from pathlib import Path

from rholang import learn, row_cells, row_remaining, row_strategy, row_worker
from rholang.probe import require
from rholang.search import candidates
from .check_row_cost import REPORT, measure
from .check_row_evidence import RUN, compare_actions
from .check_row_seal import snapshot


def project(live, run, strategy):
    same, reply = row_remaining.transition(live, "runner", ["RowRemaining", live[0]], "estimate",
                                           run=run, strategy=strategy)
    require(same == live and reply["effect"] == ["Quiet"], "read changed the evaluation")
    if reply["kind"] == "Ignored":
        return None
    result = row_remaining.observe(reply, "estimate", run=run, strategy=strategy, live=live)
    require(not result["commands"], "estimate issued work")
    return (*result["checks"], *result["batches"])


def cases(drafts):
    for program in drafts:
        initial, _ = row_cells.transition([], "agent", ["Begin", "genesis", "Open", program], "draft", run=RUN)
        for mask in product((False, True), repeat=8):
            live, rows = snapshot(initial, mask)
            for name in row_cells.STRATEGIES:
                facts = [*rows, ("Strategy", "draft", name), ("Unsealed", "draft")]
                bounds = project(live, RUN, name)
                if bounds is None:
                    yield facts, None
                    continue
                yield facts, ("Remaining", "draft", *map(str, bounds))
                # Omit each input separately. Even a result behind the first
                # failure needs its writer. Another open ticket cannot help.
                for i in range(len(facts)):
                    yield facts[:i] + facts[i + 1:], None
                yield [*facts[:-1], ("Unsealed", "other")], None
                sealed, reply = row_cells.transition(live, "runner", ["SealRows", "draft"], "seal", run=RUN)
                if reply["kind"] == "Sealed":
                    require(project(sealed, RUN, name) is None, "sealed book received an estimate")
                    yield [*facts[:-1], ("Sealed", "draft", *sealed[-1])], None


def resume(live, strategy, reverse=False):
    """All submissions accounted for. Only RowPlan supplies work, never the estimate."""
    checks = batches = pairs = 0
    while batches < 15:
        read = f"plan-{batches}"
        _, plan = row_strategy.transition(live, "runner", ["RowPlan", "draft"], read, run=RUN, strategy=strategy)
        step = row_worker.resume(plan, read, row_cells.scope(RUN), "draft", strategy)
        batches += 1
        if step[0] in ("Teach", "Covered"):
            serial = learn.example(live[2], "Open")
            if serial[0] == "Witness":
                require(step == ["Teach", "draft", "seal", live[3][serial[1]][0], serial], "wrong lesson")
            else:
                require(step == ["Covered", "draft", "seal"], "missing coverage")
            return checks, batches, pairs
        if step[0] == "Suggest":
            pairs += int(len(step[2]) == 2)
            for key in reversed(step[2]) if reverse else step[2]:
                live, receipt = row_cells.transition(live, "runner", ["CheckRow", "draft", key], "new-" + key, run=RUN)
                require(receipt["kind"] == "Checked", "repeated check")
                checks += 1
        else:
            live, receipt = row_cells.transition(live, "runner", step, "seal", run=RUN)
            require(receipt["kind"] == "Sealed", "premature seal")
        batches += 1
    raise ValueError("no recovered lesson within fifteen batches")


def interruptions():
    """Try every subset of c through h on the seven drafts that passed ab."""
    counts = {name: Counter() for name in row_cells.STRATEGIES}
    for program in candidates("Open"):
        if learn.example(program, "Open")[1] in ("a", "b"):
            continue
        initial, _ = row_cells.transition([], "agent", ["Begin", "genesis", "Open", program], "draft", run=RUN)
        for mask in product((False, True), repeat=6):
            live, _ = snapshot(initial, (True, True, *mask))
            for name, totals in counts.items():
                low, high, first, last = project(live, RUN, name)
                checks, batches, pairs = resume(live, name)
                if name == "BothWaiting" and not any(mask[:2]):
                    require(resume(live, name, True) == (checks, batches, pairs), "order changed recovery")
                require(low <= checks <= high and first <= batches <= last, "recovery outside live bounds")
                # One wait per batch, then a sensitivity case where each
                # pair takes a second wait. Neither case prices retries.
                totals.update(books=1, checks=checks, batches=batches, pairs=pairs,
                              within_five=int(batches <= 5), guaranteed_five=int(last <= 5),
                              split_within_five=int(batches + pairs <= 5))
    return counts


def suffixes(text, strategy):
    """Each unsealed plan starts a possible resumption. The estimate cannot see subsequent rows."""
    _, intervals, _ = measure(text, strategy)
    for interval in intervals:
        for index, (batch, _, reply, _) in enumerate(interval):
            if reply["kind"] != "RowPlan" or reply["details"][2][-1]:
                continue
            live = reply["details"][2]
            low, high, first, last = project(live, reply["run"], strategy)
            rest = interval[index:]
            counts = Counter(item["kind"] for _, _, item, _ in rest)
            batches = len({b for b, *_ in rest})
            require(low <= counts["Checked"] <= high and first <= batches <= last, "suffix outside live bounds")
            require(counts["Sealed"] == 1 and rest[-1][2]["details"][2][0] == live[0], "different recovery")
            yield batch, (low, high), (first, last), counts["Checked"], batches, sum(r[-1] for r in rest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mork", type=Path, required=True)
    print(dict(compare_actions(parser.parse_args().mork, "row_remaining.mm2", cases(candidates("Open")))))
    print(interruptions())
    for strategy in row_cells.STRATEGIES:
        for row in suffixes(REPORT.read_text(), strategy):
            print(strategy, *row)
