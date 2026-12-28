"""Check two lessons drafted by the Rholang controller. No signing or external dispatch."""
from itertools import combinations
import json
from pathlib import Path

from . import activation_race as race, evidence, learn, mm2, recover, recover_probe, trial_collection
from .probe import require

# The vocabulary is fixed at installation. Only the seed and returned
# witnesses supply labels to the search. Order breaks ties between drafts.
FIELDS = [[name, value] for index, name in ((1, "Status"), (2, "Due"))
          for value in sorted({row[index] for row in learn.CASES})]


def field_options(goal):
    """Compile only the seed constraint. Either disjunct can cover a positive seed."""
    _, status, due, label = recover.SEED
    require(label == "Yes", "pruning requires a positive seed")
    # Keep the installed order. Never assume a value for a derived predicate.
    required = [test for test in FIELDS if test in (["Status", status], ["Due", due])]
    parent = [["Open", "Yes"]] if goal == "Attention" else []
    return {"required": required + parent, "either": FIELDS + parent}


def candidates(goal, *, pruned=False):
    """Enumerate the installed search order for the bounded one- and two-test fragment."""
    fields = FIELDS + ([["Open", "Yes"]] if goal == "Attention" else [])
    options = field_options(goal) if pruned else {"required": fields, "either": fields}
    for test in options["required"]:
        yield [[goal, [test]]]
    for left, right in combinations(options["required"], 2):
        yield [[goal, [left, right]]]
    for left, right in combinations(options["either"], 2):
        yield [[goal, [left]], [goal, [right]]]


def contracts(run, *, pruned=False):
    return render(Path(__file__).with_suffix(".rho").read_text(), run, pruned=pruned)


def render(source, run, *, pruned):
    keys = [row[0] for row in learn.CASES if row[0] != recover.SEED[0]]
    seed = [*recover.SEED, recover.SEED[-1]]
    if pruned:
        open_fields = json.dumps(field_options("Open"))
        attention_fields = json.dumps(field_options("Attention"))
    else:
        # Preserve both older installations byte for byte for receipt replay.
        open_fields = json.dumps(FIELDS)
        attention_fields = open_fields + ' ++ [["Open", "Yes"]]'
    return (source.replace("RUN_ID", run).replace("WITNESS_KEYS", json.dumps(keys))
            .replace("SEED_CASE", json.dumps(seed))
            .replace("OPEN_FIELDS", open_fields).replace("ATTENTION_FIELDS", attention_fields)
            .replace("REQUIRED_OPTIONS", 'fields.get("required")' if pruned else "fields")
            .replace("EITHER_OPTIONS", 'fields.get("either")' if pruned else "fields"))


def refused(expect, state, role="agent"):
    reply, _ = expect(role, ["Draft"], "Ignored")
    require(reply["state"] == state and reply["details"] == [], "refused search changed the lesson")


def read_draft(expect, state, parent, goal):
    draft, read = expect("agent", ["Draft"], "Drafted")
    require(draft["state"] == state, "draft changed its snapshot")
    observed, command = draft["details"]
    require(observed == read and command[:3] == ["Propose", parent, goal] and len(command) == 4,
            "unrelated draft")
    return command


def review(expect, before, goal, *, cursor=None):
    """Independently check each read and submit only the returned candidate."""
    facts, active, progress = before
    parent = active[-1][0] if active else "genesis"
    base = learn.program(active)
    witnesses = {}
    draft = cursor.read if cursor else read_draft
    for _ in range(len(learn.CASES)):
        state = [facts, active, progress]
        command = draft(expect, state, parent, goal)
        if goal == "Attention" and len(witnesses) == 1:
            # Retain the first suggestion only for audit. Submit the one
            # reconstructed by a second read from the same witness map.
            previous = command
            command = draft(expect, state, parent, goal)
            require(command == previous, "replacement draft changed")
        # The host learner checks the search order. It supplies no part of the request.
        examples = [recover.SEED] + [[key, *row] for key, row in witnesses.items()]
        program = mm2.compile_program(mm2.synthesize(base, goal, examples))
        delta = command[3]
        require(learn.legal(delta, goal) and base + delta == program, "unexpected MM2 draft")
        report = learn.example(program, goal)
        kind = "Reviewed" if report[0] == "Passed" else "Revise"
        reply, ticket = expect("agent", command, kind)
        if kind == "Reviewed":
            progress = [ticket, goal, delta]
        else:
            _, key, status, due, want, _ = report
            require(key not in witnesses, "no progress on saved examples")
            witnesses[key] = [status, due, want]
            progress = ["Learning", dict(witnesses)]
            if cursor:
                cursor.revised(ticket)
        require(reply["details"] == report and reply["state"] == [facts, active, progress],
                "wrong draft verdict or saved examples")
        if kind == "Reviewed":
            return reply["state"], list(witnesses)
    raise ValueError("no reviewed program within the example bound")


def trials(expect, snapshot, answer, *, linked, checked=False):
    """Check one independent native trial of each mode, in submission order."""
    facts, _, (ticket, goal, _) = snapshot
    slots = {}
    for mode in learn.MODES:
        kind = "Complete" if mode == learn.MODES[-1] else "Stored"
        pair = expect("runner", ["Trial", ticket, mode], kind)
        comparison = None
        if linked and goal == "Attention":
            from .linked import expected
            comparison = expected(snapshot, mode)
        slots[mode] = trial_collection.trial_slot(pair, ticket, mode, facts[2][1], goal, answer,
                                                  comparison=comparison, checked=checked)
    record, read = expect("runner", ["Trials"], "Trials")
    require(record["details"] == [read, [snapshot, slots]], "wrong trial record for learned rule")


def exercise(run, issue, expect, inspect, ledger, state, *, scenario, original_adoptions=False):
    """Run on the same four-role transport as Trials, one submission at a time."""
    from . import carry, linked
    resume_review = scenario == "Review"
    audit = scenario == "Adoptions" or resume_review
    if audit:
        scenario = "Samples"
    expected_pair = linked.expected
    if scenario in ("Delivery", "Revalidate", "Samples"):
        from . import delivery
        expected_pair = delivery.expected
    tracked = scenario in ("Debits", "Delivery", "Revalidate", "Samples")
    suggested = scenario == "NextTrial" or tracked
    carrying = scenario == "Carry" or suggested
    refill = scenario == "Refill" or carrying
    # In Cursor the first interruption can precede any trial. Include
    # the fourth signer so even this prefix can verify the installation.
    refused(expect, state, "runner" if scenario == "Cursor" else "helper")
    lessons = []
    writer = "genesis"
    for goal in learn.TARGETS:
        audit_search = None
        if scenario == "Cursor":
            from .cursor import Audit
            audit_search = Audit(run, writer, goal)
        snapshot, witnesses = review(expect, state, goal, cursor=audit_search)
        refused(expect, snapshot)
        sources = None
        if carrying and goal == "Attention" and scenario != "Revalidate":
            from . import next_trial
            previous = snapshot
            if suggested:
                snapshot, sources = next_trial.interrupt(run, issue, expect, ledger, snapshot,
                                                         tracked=tracked, expected_pair=expected_pair)
            else:
                snapshot, sources = carry.interrupt(run, issue, expect, ledger, snapshot)
        facts, active, pending = snapshot
        answer = ledger.answer(goal)
        grouped = scenario == "Samples" and goal == "Attention"
        if grouped:
            from . import samples
            book, trials_read, read = samples.finish(run, expect, snapshot, answer, sources)
        elif refill:
            from .refill import bounded_trials
            book = bounded_trials(run, expect, snapshot, answer, sources=sources, return_book=True,
                                  suggested=suggested, tracked=tracked, expected_pair=expected_pair)
        else:
            trials(expect, snapshot, answer, linked=scenario in ("Linked", "Pruned", "Cursor"))
        if grouped:
            from . import revalidate
            report = revalidate.recover_report(run, trials_read, read, inspect, ledger, grouped=True)
            require(report[1] == snapshot, "wrong sample snapshot")
        else:
            report = race.comparison(run, ledger, inspect, snapshot)
            if carrying:
                report = [*report, book[2][0]]
        if sources:
            # A count changes the question number and Past, but the old
            # snapshot would still pass every test on the report body.
            require(evidence.matches(previous, report[2]), "invalid old comparison control")
            stale, _ = expect("runner", ["Report", previous, report[2], previous[2][0]], "Ignored")
            require(stale["state"] == snapshot, "accepted an earlier report")
        if resume_review:
            from . import review as recovery
            decide, activate = recovery.authorize(run, expect, book, report, ledger)
        else:
            decide, activate = race.authorize(expect, inspect, snapshot, report)
        if grouped and not resume_review:
            from . import compare_worker
            current = compare_worker.complete_rows(ledger.pages(1))
            require(current == activate[3], "changed ledger after sample approval")
            activate = [*activate[:3], current]
        if scenario == "Revalidate" and goal == "Attention":
            from . import revalidate
            book, sources, activate = revalidate.reopen(run, expect, inspect, ledger, book,
                                                        report, decide, activate)
        adopted, writer = expect("runner", activate, "Adopted")
        practice = [facts, active + [[*pending, "Replace"]], ["Practice", goal]]
        require(adopted["state"] == practice, "adopted a different draft")
        if audit:
            writers = (["Samples", *book[2][3]["Samples"]] if grouped else
                       ["Trials", *(book[1][mode][0] for mode in learn.MODES)])
            record = [pending[0], book[2][0], writers, decide[3], activate[1], writer]
            expected = [] if original_adoptions else ["Recorded", record]
            require(adopted["details"] == expected, "missing or wrong adoption record")
        if resume_review:
            require(recovery.observe(run, expect, [], []) == ["Idle"], "review survived adoption")
        trial_collection.require_empty(expect, "learned trial record survived adoption")
        if sources:
            carry.scripts(expect, [])
        refused(expect, practice)
        state, outcome = race.checked_turn(issue, ledger, goal, goal, practice)
        require(not outcome["invoked"] and outcome["result"] == answer, "wrong learned answer")
        view, _ = inspect()
        require(view["state"] == state and state[2] == [], "lost the learned rule or practice turn")
        lessons.append(dict(goal=goal, witnesses=witnesses, ticket=pending[0],
                            decision=activate[1], answer=answer))
        if audit:
            lessons[-1]["adoption"] = record
        if grouped:
            lessons[-1]["samples"] = book[2][3]["Samples"]
        elif refill:
            lessons[-1]["reused"] = [book[1][mode][0] for mode in ("Keep", "Augment")]
            if book[2][0] != pending[0]:
                lessons[-1]["reset"] = book[2][0]
        if sources:
            lessons[-1]["scripts"] = sources
    refused(expect, state)
    require(recover_probe.disposable(view) == ["Complete", mm2.source(learn.program(state[1]))],
            "worker did not recover the installed program")
    if audit:
        from . import adoptions
        adoptions.audit(run, expect, state, [lesson["adoption"] for lesson in lessons], activate)
    return lessons


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pruned", action="store_true", help="render Linked with seed pruning")
    args = parser.parse_args()
    print(trial_collection.install("0" * 32, evidence.KEYS, search=True,
                                   linked=args.pruned, pruned=args.pruned), end="")
