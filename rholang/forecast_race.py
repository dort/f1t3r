"""Unsigned RowPlan schedules. Only a verified plan and the journal supply the next group."""
from . import row_bounds, row_forecast, row_quote, row_race, row_strategy
from .probe import require
from .protocol import check_receipt


def exercise(run, batch, strategy, *, bounds=False, resume=False, quote=False, coverage=False):
    require(not coverage or quote, "coverage interruption requires the Quote installation")
    require(not quote or (bounds and resume), "quotes require the interrupted OnePass schedule")
    reader, model = ("RowBounds", row_bounds) if bounds else ("RowForecast", row_forecast)
    state = [], []
    journal, replies = {}, {}
    retirements = []

    def submit(role, commands, kind):
        nonlocal state
        results = batch([(role, command) for command in commands])
        for command, (receipt, writer) in zip(commands, results, strict=True):
            state, expected = model.transition(state, role, command, writer, run=run, strategy=strategy)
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
            issue("helper", [reader, ticket], "Ignored")
        submit("runner", [["CheckRow", ticket, key] for key in "ab"], "Checked")
        return ticket

    def retire(ticket, seal=None):
        _, owner = issue("owner", ["RetireTest", ticket], "Retired")
        # Every ticket in these schedules passed ab. Only the bounds
        # copy should keep the interrupted attempt in its window.
        if bounds or seal:
            retirements.append((ticket, seal, owner))

    def forecast(ticket):
        receipt, read = issue("runner", [reader, ticket], reader)
        result = model.observe(receipt, read, run=run, ticket=ticket)
        actual = [(ref, seal[-1] if seal else None, owner) for ref, seal, owner, *_ in receipt["details"][3]]
        require(actual == retirements[-2:][::-1] and not result["commands"], "wrong history or authority")
        return result

    def plan(ticket, program):
        receipt, read = issue("runner", ["RowPlan", ticket], "RowPlan")
        return row_strategy.checkpoint(receipt, read, run=run, ticket=ticket, program=program,
                                       strategy=strategy, journal=journal, replies=replies)

    def price(ticket):
        (receipt, read), = batch([("runner", ["RowQuote", ticket])])
        estimate = row_quote.observe(receipt, read, run=run, strategy=strategy,
                                     live=state[0], one_pass=True)
        require(not estimate["commands"], "quote issued work")
        return estimate

    active, now, correct = row_race.ACTIVE, row_race.NOW, row_race.CORRECT
    lessons = []
    estimates = {}
    for program, chosen, successor in ((active, "c", now), (active + now, "d", correct), (correct, None, None)):
        ticket = begin(program, check_roles=not lessons)
        groups = []
        if chosen == "d":
            # Stop with a failure at d and c still open. Discard this
            # worker's advice. The coordinator retains every verdict.
            issue("runner", ["CheckRow", ticket, "d"], "Checked")
            require(plan(ticket, program)["commands"] == [["CheckRow", ticket, "c"]], "lost gap")
            if resume:
                groups.append("d")
                if quote:
                    # Price the next five submissions. This read neither
                    # supplies the new plan nor settles any missing reply.
                    estimates["quote"] = price(ticket)
            else:
                retire(ticket)
                ticket = begin(program)

        # Only a new draft with just ab gets a forecast. On resumption
        # give a fresh worker one new RowPlan on the original ticket.
        before = None if groups else forecast(ticket)
        if coverage and program == correct:
            # Leave six gaps. Discard the plan just as on the abd ticket.
            # The same installed read now prices paths of different lengths.
            require(plan(ticket, program)["commands"], "missing work after ab")
            estimates["coverage_quote"] = price(ticket)
        current = plan(ticket, program)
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
        retire(ticket, seal)

    # The next open ticket must see d and coverage. Do no checks beyond ab.
    ticket = begin(active)
    after = forecast(ticket)
    retire(ticket)
    return dict(lessons=lessons, after=after, **estimates)
