"""Unsigned two-queue comparison. The host retains the submission journal and reader views."""
from . import gslt, learn, mm2, recover, recover_probe, row_cells, row_worker, task_probe
from .probe import require
from .protocol import check_receipt

ACTIVE = [["Open", [["Status", "Active"]]]]
NOW = [["Open", [["Due", "Now"]]]]
CORRECT = ACTIVE + [["Open", [["Status", "Waiting"]]]]


def exercise(run, batch):
    """Check the entire reply before proceeding. A pair writes distinct keys in either order."""
    state = []

    def accept(role, signal, result, expected):
        nonlocal state
        receipt, deploy = result
        after, wanted = row_cells.transition(state, role, signal, deploy, run=run)
        require(wanted["kind"] == expected, "unexpected row schedule")
        check_receipt(receipt, wanted)
        state = after
        return receipt, deploy

    def issue(role, command, kind):
        result, = batch([(role, command)])
        return accept(role, command, result, kind)

    def check(keys):
        commands = [("runner", ["CheckRow", ticket, key]) for key in keys]
        results = batch(commands)
        for (role, signal), result in zip(commands, results, strict=True):
            accept(role, signal, result, "Checked")

    def read():
        receipt, deploy = issue("runner", ["RowSnapshot"], "RowSnapshot")
        return task_probe.isolated(row_worker, receipt=receipt, read=deploy, scope=row_cells.scope(run),
                                   evaluation=ticket)

    lessons = []
    old = None
    for program, chosen, successor in ((ACTIVE, "c", NOW), (ACTIVE + NOW, "d", CORRECT), (CORRECT, None, None)):
        _, ticket = issue("agent", ["Begin", "genesis", "Open", program], "Begun")
        if program == ACTIVE:
            issue("helper", ["CheckRow", ticket, "c"], "Ignored")
        elif program == ACTIVE + NOW:
            issue("runner", ["CheckRow", old, "d"], "Ignored")
        check("ab")
        if program == ACTIVE + NOW:
            check("d")
            issue("runner", ["SealRows", ticket], "Gap")
            # After a stop give the replacement just the verified view.
            command = read()
            require(command == ["CheckRow", ticket, "c"], "replacement did not recover the gap")
            issue("runner", command, "Checked")
        else:
            check("cd")
            if program == CORRECT:
                check("ef")
                check("gh")
            else:
                issue("runner", ["CheckRow", ticket, "d"], "Ignored")

        seal = read()
        require(seal == ["SealRows", ticket], "unexpected work after prefix")
        _, sealed = issue("runner", seal, "Sealed")
        if program == ACTIVE:
            issue("runner", seal, "Ignored")
        action = read()
        serial = learn.example(program, "Open")
        if chosen is None:
            require(action == ["Covered", ticket, sealed] and serial[0] == "Passed"
                    and set(state[3]) == set(row_cells.ORDER), "incomplete coverage")
            lessons.append(dict(ticket=ticket, seal=sealed, outcome="Covered"))
            break

        witness = state[3][chosen][0]
        require(action == ["Teach", ticket, sealed, witness, serial] and serial[1] == chosen,
                "different lesson or writer")
        _, key, status, due, want, _ = action[-1]
        learned = ["Learning", {key: [status, due, want]}]
        view = dict(kind="Observed", effect=["Quiet"], state=[gslt.initial(), [], learned],
                    details=["read", "Open", recover.SEED])
        draft = recover_probe.disposable(view)
        require(draft == ["Propose", "genesis", "Open", mm2.source(successor)], "different successor")
        lessons.append(dict(ticket=ticket, seal=sealed, outcome=chosen, witness=witness, successor=draft[-1]))
        issue("owner", ["RetireTest", ticket], "Retired")
        old = ticket
    return lessons
