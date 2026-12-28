"""Unsigned RowPlan schedules. Only a verified plan and the journal supply the next group."""
from . import row_forecast, row_race, row_strategy
from .probe import require
from .protocol import check_receipt


def exercise(run, batch, strategy):
    state = [], []
    journal, replies = {}, {}

    def submit(role, commands, kind):
        nonlocal state
        results = batch([(role, command) for command in commands])
        for command, (receipt, writer) in zip(commands, results, strict=True):
            state, expected = row_forecast.transition(state, role, command, writer, run=run, strategy=strategy)
            require(expected["kind"] == kind, "unexpected forecast schedule")
            check_receipt(receipt, expected)
            if kind in ("Checked", "Sealed"):
                journal[writer], replies[writer] = command, receipt
        return results

    def issue(role, command, kind):
        result, = submit(role, [command], kind)
        return result

    def begin(program, *, check_roles=False):
        journal.clear()
        replies.clear()
        _, ticket = issue("agent", ["Begin", "genesis", "Open", program], "Begun")
        if check_roles:
            # Replay needs a settled observation from each installed role.
            issue("helper", ["RowForecast", ticket], "Ignored")
        submit("runner", [["CheckRow", ticket, key] for key in "ab"], "Checked")
        return ticket

    def forecast(ticket):
        receipt, read = issue("runner", ["RowForecast", ticket], "RowForecast")
        return row_forecast.observe(receipt, read, run=run, ticket=ticket)

    def plan(ticket, program):
        receipt, read = issue("runner", ["RowPlan", ticket], "RowPlan")
        return row_strategy.checkpoint(receipt, read, run=run, ticket=ticket, program=program,
                                       strategy=strategy, journal=journal, replies=replies)

    active, now, correct = row_race.ACTIVE, row_race.NOW, row_race.CORRECT
    lessons = []
    for program, chosen, successor in ((active, "c", now), (active + now, "d", correct), (correct, None, None)):
        ticket = begin(program, check_roles=not lessons)
        before = forecast(ticket)
        require(before["samples"] == len(lessons) and not before["commands"], "wrong history or authority")
        current = plan(ticket, program)
        groups = []
        while current["step"][0] == "Suggest":
            commands = current["commands"]
            require(commands and len(groups) < 6, "missing verdict or repeated group")
            submit("runner", commands, "Checked")
            groups.append("".join(command[2] for command in commands))
            current = plan(ticket, program)
        require(current["commands"] == [["SealRows", ticket]], "incomplete prefix")
        _, seal = issue("runner", current["commands"][0], "Sealed")
        final = plan(ticket, program)
        require(not final["commands"] and not final["missing"], "unresolved seal")
        lesson = row_race.checked_lesson(state[0], final["step"], seal, chosen, successor)
        lessons.append(dict(lesson, forecast=before, groups=groups))
        issue("owner", ["RetireTest", ticket], "Retired")

        if chosen == "c":
            # Independent control. The owner retires a refuted draft before
            # c is checked. Its d result is real but supplies no lesson.
            stopped = begin(active + now)
            issue("runner", ["CheckRow", stopped, "d"], "Checked")
            gap = plan(stopped, active + now)
            require(gap["commands"] == [["CheckRow", stopped, "c"]], "lost gap")
            issue("owner", ["RetireTest", stopped], "Retired")

    # The next open ticket must see d and coverage. Do no checks beyond ab.
    ticket = begin(active)
    after = forecast(ticket)
    require([sample[0] for sample in state[1]] == [lesson["ticket"] for lesson in reversed(lessons[1:])],
            "wrong retained tickets")
    issue("owner", ["RetireTest", ticket], "Retired")
    return dict(lessons=lessons, after=after)
