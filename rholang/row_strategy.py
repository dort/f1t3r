"""Offline comparison of two investigation strategies on separate RowCells copies."""
import argparse
import json

from . import gslt, learn, mm2, ordered_rows, recover, recover_probe, row_cells, row_race, row_worker, task_probe
from .probe import require
from .protocol import check_receipt


def transition(state, role, signal, deploy, *, run, strategy):
    """RowPlan returns the snapshot that supplied its advice. All writes are unchanged."""
    require(strategy in row_cells.STRATEGIES, "unknown strategy")
    match signal:
        case ["RowPlan", ref]:
            reply = dict(run=run, kind="Ignored", effect=["Quiet"], details=[])
            if role == "runner" and state and ref == state[0]:
                book, seal = state[3:]
                prefix = ordered_rows.lesson(book, deploy)
                keys = []
                if not seal and prefix[0] == "Resume":
                    keys = [prefix[1]]
                    if strategy == "BothWaiting" and keys == ["c"] and "d" not in book:
                        keys.append("d")
                reply.update(kind="RowPlan", details=[deploy, strategy, state, keys])
            return state, reply
    return row_cells.transition(state, role, signal, deploy, run=run)


def checkpoint(receipt, read, *, run, ticket, program, strategy, journal, replies, capacity=2):
    """Check a fresh settled read against this copy's complete, independent journal.

    One runner, one submission per key and at most one seal. The coordinator
    keeps the journal and verified replies. The new reader gets neither.
    """
    require(type(capacity) is int and capacity in (1, 2), "unexpected capacity")
    require(isinstance(journal, dict) and isinstance(replies, dict), "missing submission records")
    scope = row_cells.scope(run)
    step = task_probe.isolated(row_worker, receipt=receipt, read=read, scope=scope,
                               evaluation=ticket, strategy=strategy)
    _, _, state, _ = receipt["details"]
    _, _, draft, book, seal = state
    require(draft == program and learn.legal(program, "Open"), "different draft")
    require(replies.keys() <= journal.keys(), "unrelated verdict")
    writers = {}
    closer = None
    for deploy, signal in journal.items():
        require(isinstance(deploy, str) and deploy and deploy not in (ticket, read), "bad submission ID")
        match signal:
            case ["CheckRow", ref, key] if ref == ticket and key in row_cells.ORDER and key not in writers:
                writers[key] = deploy
            case ["SealRows", ref] if ref == ticket and closer is None:
                closer = deploy
            case _:
                raise ValueError("unrelated or repeated submission")

    require(book.keys() <= writers.keys(), "unrecorded row")
    for key, writer in writers.items():
        if key not in book:
            require(writer not in replies, "missing settled row")
            continue
        entry = [writer, ordered_rows.verdict(program, key)]
        require(book[key] == entry, "different writer or evaluation")
        if writer in replies:
            check_receipt(replies[writer], dict(run=run, kind="Checked", effect=["Quiet"], details=[ticket, key, entry]))
    if seal or closer:
        require(closer and book.keys() == writers.keys() and step[0] != "Suggest", "unexpected seal submission")
        before = [*state[:4], []]
        after, expected = row_cells.transition(before, "runner", journal[closer], closer, run=run)
        require(expected["kind"] == "Sealed" and (not seal or after == state), "different seal")
        if closer in replies:
            require(seal, "missing settled seal")
            check_receipt(replies[closer], expected)

    # This comparison waits for the whole group, even when the prefix
    # already determines the lesson. Never treat a gap as a retry permit.
    missing = [deploy for deploy in journal if deploy not in replies]
    commands = []
    if not missing:
        if step[0] == "Suggest":
            commands = [["CheckRow", ticket, k] for k in step[2][:capacity]]
        elif step[0] == "SealRows":
            commands = [step]
    return dict(step=step, missing=missing, commands=commands)


def exercise(program, strategy, *, reverse=False, capacity=2, run="0" * 32):
    """Start ab on each copy. Count only the work after that common prefix."""
    ticket = f"{1:0128x}"
    state, begun = row_cells.transition([], "agent", ["Begin", "genesis", "Open", program], ticket, run=run)
    require(begun["kind"] == "Begun", "failed to start")
    journal, replies = {}, {}
    for i, key in enumerate("ab", 2):
        writer = f"{i:0128x}"
        journal[writer] = ["CheckRow", ticket, key]
        state, replies[writer] = row_cells.transition(state, "runner", journal[writer], writer, run=run)
        require(replies[writer]["details"][2][1] == ["Agreed"], "need an agreeing prefix")

    stops, groups = [], []
    evaluations = 0

    def observe():
        read = f"{100 + len(stops):0128x}"
        _, receipt = transition(state, "runner", ["RowPlan", ticket], read, run=run, strategy=strategy)
        result = checkpoint(receipt, read, run=run, ticket=ticket, program=program, strategy=strategy,
                            journal=journal, replies=replies, capacity=capacity)
        stops.append(dict(rows=sorted(state[3].keys() - {"a", "b"}), evaluations=evaluations,
                          missing=[journal[d][-1] if journal[d][0] == "CheckRow" else "SealRows"
                                   for d in result["missing"]], step=result["step"][0],
                          bytes=len(json.dumps(receipt, separators=(",", ":")).encode())))
        return result

    plan = observe()
    while plan["step"][0] == "Suggest":
        group = []
        for signal in plan["commands"]:
            writer = f"{len(journal) + 2:0128x}"
            journal[writer] = signal
            finish = row_cells.prepare_check(state, "runner", signal, writer, run=run)
            require(finish is not None, "repeated or invalid private evaluation")
            evaluations += 1
            group.append((writer, finish))
        require(group and evaluations <= len(row_cells.ORDER) - 2, "stalled or repeated work")
        groups.append("".join(journal[d][2] for d, _ in group))
        for writer, finish in (reversed(group) if reverse else group):
            state, replies[writer] = finish(state)
            plan = observe()
            require(not plan["missing"] or not plan["commands"], "issued work during a stop")

    require(plan["commands"] == [["SealRows", ticket]], "no seal request")
    closer = f"{len(journal) + 2:0128x}"
    journal[closer], = plan["commands"]
    state, replies[closer] = row_cells.transition(state, "runner", journal[closer], closer, run=run)
    final = observe()
    require(not final["commands"] and not final["missing"], "unfinished seal")
    serial = learn.example(program, "Open")
    successor = None
    if serial[0] == "Passed":
        require(final["step"] == ["Covered", ticket, closer], "wrong coverage")
        outcome = "Covered"
    else:
        require(final["step"] == ["Teach", ticket, closer, state[3][serial[1]][0], serial], "wrong lesson")
        # Only the example recovered from the sealed read enters the learner.
        _, outcome, status, due, want, _ = final["step"][-1]
        learned = ["Learning", {outcome: [status, due, want]}]
        view = dict(kind="Observed", effect=["Quiet"], state=[gslt.initial(), [], learned],
                    details=["read", "Open", recover.SEED])
        proposal = recover_probe.disposable(view)
        require(proposal[:3] == ["Propose", "genesis", "Open"], "expected the next Open draft")
        successor = proposal[-1]
    return dict(strategy=strategy, groups=groups, stops=stops, outcome=outcome, successor=successor)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render", choices=row_cells.STRATEGIES)
    args = parser.parse_args()
    if args.render:
        from .evidence import KEYS
        print(row_cells.install("0" * 32, KEYS, "RowCells", strategy=args.render), end="")
    else:
        copy = 0
        for draft in (row_race.ACTIVE, row_race.ACTIVE + row_race.NOW):
            for name, reverse, capacity in (("FirstGap", False, 1), ("BothWaiting", False, 1),
                                            ("BothWaiting", False, 2), ("BothWaiting", True, 2)):
                copy += 1
                run = f"{copy:032x}"
                print(json.dumps(dict(run=run, program=mm2.source(draft), capacity=capacity,
                                      **exercise(draft, name, reverse=reverse, capacity=capacity, run=run))))
