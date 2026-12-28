"""Compare both RowPlan readers and both strategies with MM2 on every bounded Open draft."""
import argparse
from itertools import product
from pathlib import Path

from rholang import learn_probe, one_pass, row_cells, row_strategy, row_worker
from rholang.probe import require
from rholang.protocol import check_receipt
from rholang.test_search import candidates
from .check_row_evidence import RUN, compare_actions
from .check_row_seal import snapshot


def advice(state, strategy):
    _, reply = row_strategy.transition(state, "runner", ["RowPlan", "draft"], "read", run=RUN, strategy=strategy)
    # MM2 compares the advice. Check the entire book too, including all
    # writers after the first gap or failure, before reducing to an action.
    _, collected = one_pass.transition((state, []), "runner", ["RowPlan", "draft"], "read",
                                       run=RUN, strategy=strategy)
    check_receipt(collected, reply)
    step = row_worker.resume(collected, "read", row_cells.scope(RUN), "draft", strategy)
    match step:
        case ["Suggest", "draft", [key]]:
            return "Single", key
        case ["Suggest", "draft", [left, right]]:
            return "Pair", left, right
        case ["SealRows", "draft"]:
            return ("SealRows",)
        case ["Teach" | "Covered", "draft", *_]:
            return None
    raise ValueError("unknown strategy result")


def cases(drafts):
    for draft in drafts:
        initial, _ = row_cells.transition([], "agent", ["Begin", "genesis", "Open", draft], "draft", run=RUN)
        for mask in product((False, True), repeat=len(row_cells.ORDER)):
            state, rows = snapshot(initial, mask)
            live = [*rows, ("Unsealed", "Yes")]
            yield live, None  # No strategy.
            for name in row_cells.STRATEGIES:
                strategy = ("Strategy", name)
                expected = advice(state, name)
                require(expected is not None, "silent live read")
                yield [*live, strategy], expected
                yield [*rows, strategy], None  # No seal status.
                if expected == ("SealRows",):
                    sealed, _ = row_cells.transition(state, "runner", ["SealRows", "draft"], "seal", run=RUN)
                    require(sealed[-1] and advice(sealed, name) is None, "seal left work outstanding")
                    yield [*rows, strategy, ("Sealed", *sealed[-1])], None
                elif name == "BothWaiting" and expected[1] == "c":
                    # Remove the evidence of whether d is present. Leave c
                    # and the entire agreeing prefix in place.
                    yield [f for f in live if f[1] != "d"] + [strategy], None


def check(mork):
    drafts = list(candidates("Open"))
    for program in drafts:
        learn_probe.check_mork(mork, program)
    counts = compare_actions(mork, "row_strategy.mm2", cases(drafts))
    require(len(drafts) == 36 and counts["Single"] + counts["Pair"] + counts["SealRows"] == 2 * 36 * 256
            and counts["Pair"] > 0 and counts["withheld"] == 3 * 36 * 256 + counts["SealRows"] + 2 * counts["Pair"],
            "incomplete strategy comparison")
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mork", required=True, type=Path)
    print(dict(check(parser.parse_args().mork)))
