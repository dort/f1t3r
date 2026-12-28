"""Unsigned two-queue comparison. The host retains the submission journal and reader views."""
from . import gslt, learn, mm2, recover, recover_probe, row_cells, row_worker, slot_admission, task_probe
from .probe import require
from .protocol import check_receipt

ACTIVE = [["Open", [["Status", "Active"]]]]
NOW = [["Open", [["Due", "Now"]]]]
CORRECT = ACTIVE + [["Open", [["Status", "Waiting"]]]]


def exercise(run, batch, *, split_c=False):
    """Check the entire reply before proceeding. A pair writes distinct keys in either order."""
    state, claim = [], None

    def group(*jobs):
        nonlocal state, claim
        results = batch([(role, signal) for role, signal, _ in jobs])
        for (role, signal, expected), (receipt, deploy) in zip(jobs, results, strict=True):
            if split_c:
                (state, claim), wanted = slot_admission.transition((state, claim), role, signal, deploy, run=run)
            else:
                state, wanted = row_cells.transition(state, role, signal, deploy, run=run)
            require(wanted["kind"] == expected, "unexpected row schedule")
            check_receipt(receipt, wanted)
        return results

    def issue(role, command, kind):
        result, = group((role, command, kind))
        return result

    def check(keys):
        group(*(("runner", ["CheckRow", ticket, key], "Checked") for key in keys))

    def read():
        receipt, deploy = issue("runner", ["RowSnapshot"], "RowSnapshot")
        return task_probe.isolated(row_worker, receipt=receipt, read=deploy, scope=row_cells.scope(run),
                                   evaluation=ticket)

    def inspect_slot(expected):
        receipt, deploy = issue("runner", ["SlotSnapshot"], "SlotSnapshot")
        observation = slot_admission.observe(receipt, deploy, run=run, ticket=ticket, program=program)
        require(observation["slot"] == expected and not observation["commands"], "wrong slot evidence")
        return observation["prefix"]

    def split_waiting():
        # The coordinator has every verdict. The replacement receives none
        # of them, even when the earlier receipt is still in the journal.
        admit = ("runner", ["AdmitRow", ticket, "c"], "Admitted")
        d = ("runner", ["CheckRow", ticket, "d"], "Checked")
        if program == ACTIVE:
            issue("runner", ["CheckRow", ticket, "c"], "Ignored")
            issue(*d)
            require(inspect_slot(["Free"]) == ["Gap", "c"], "wrong free slot")
        if program == ACTIVE + NOW:
            group(admit, d)
        else:
            issue(*admit)
        issue("runner", ["SealRows", ticket], "Gap")
        require(inspect_slot(["Admitted", claim]) == ["Gap", "c"], "lost admission")
        finish = ("runner", ["FinishRow", ticket, "c", claim], "Checked")
        if program == CORRECT:
            group(finish, d)
            check("ef")
            check("gh")
        else:
            issue("runner", ["FinishRow", ticket, "c", ticket], "Ignored")
            issue(*finish)
        issue("runner", finish[1], "Ignored")
        completed = ["Completed", claim, state[3]["c"][0]]
        require(inspect_slot(completed) == ["Ready"], "wrong prefix after completion")
        return completed

    lessons = []
    old = None
    for program, chosen, successor in ((ACTIVE, "c", NOW), (ACTIVE + NOW, "d", CORRECT), (CORRECT, None, None)):
        _, ticket = issue("agent", ["Begin", "genesis", "Open", program], "Begun")
        if program == ACTIVE:
            issue("helper", ["AdmitRow" if split_c else "CheckRow", ticket, "c"], "Ignored")
        elif program == ACTIVE + NOW:
            issue("runner", ["CheckRow", old, "d"], "Ignored")
        check("ab")
        if split_c:
            completed = split_waiting()
            seal = ["SealRows", ticket]
        elif program == ACTIVE + NOW:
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

        if not split_c:
            seal = read()
            require(seal == ["SealRows", ticket], "unexpected work after prefix")
        _, sealed = issue("runner", seal, "Sealed")
        if program == ACTIVE:
            issue("runner", seal, "Ignored")
        action = inspect_slot(completed) if split_c else read()
        lessons.append(checked_lesson(state, action, sealed, chosen, successor))
        if chosen is None:
            break
        issue("owner", ["RetireTest", ticket], "Retired")
        old = ticket
    return lessons


def checked_lesson(state, action, sealed, chosen, successor):
    """Check the recovered selection before offering its one example to a fresh learner."""
    ticket, _, program, _, _ = state
    serial = learn.example(program, "Open")
    if chosen is None:
        require(action == ["Covered", ticket, sealed] and serial[0] == "Passed"
                and set(state[3]) == set(row_cells.ORDER), "incomplete coverage")
        return dict(ticket=ticket, seal=sealed, outcome="Covered")

    witness = state[3][chosen][0]
    require(action == ["Teach", ticket, sealed, witness, serial] and serial[1] == chosen,
            "different lesson or writer")
    _, key, status, due, want, _ = action[-1]
    learned = ["Learning", {key: [status, due, want]}]
    view = dict(kind="Observed", effect=["Quiet"], state=[gslt.initial(), [], learned],
                details=["read", "Open", recover.SEED])
    draft = recover_probe.disposable(view)
    require(draft == ["Propose", "genesis", "Open", mm2.source(successor)], "different successor")
    return dict(ticket=ticket, seal=sealed, outcome=chosen, witness=witness, successor=draft[-1])
