"""Retire Open while Attention is under review, then adopt identical Open clauses under a new ID."""
from . import learn, learn_probe, learn_worker, mm2
from .probe import require


def exercise(issue, choice, check_program=None):
    require(choice in ("Replace", "Augment"), "the parent must be adopted")
    ledger = learn_probe.Ledger()
    issue("owner", None)
    state, _ = learn_probe.turn(issue, ledger, ["A", "Active", "Now"], "seed")
    lessons, ignored = [], []

    def check_obsolete(label, actor, signal, snapshot):
        reply, _ = issue(actor, signal)
        require(reply["kind"] == "Ignored" and reply["state"] == snapshot
                and reply["effect"] == ["Quiet"] and not reply["details"], label)
        ignored.append(label)

    def inspect(snapshot):
        view, read = issue("agent", ["Inspect"])
        require(view["details"][0] == read and view["state"] == snapshot, "wrong recovery snapshot")
        return learn_worker.plan(view)

    def review(snapshot, goal):
        pending, drafts = learn_probe.propose(issue, snapshot[1], goal, check_program)
        require(pending[:2] == snapshot[:2], "review changed the parent")
        lessons.append(dict(goal=goal, drafts=drafts, copies=learn_probe.trials(pending, ledger)))
        return pending

    def adopt(pending):
        ticket, goal, _ = pending[2]
        receipt, _ = issue("owner", ["Decide", ticket, choice])
        require(receipt["kind"] == "Adopted", "fresh decision did not apply")
        result, answer = learn_probe.turn(issue, ledger, goal, ticket)
        require(answer["result"] == ["Ids", ["A"]] and answer["invoked"] == (choice == "Augment"),
                "adopted query was not exercised")
        lessons[-1]["outcome"] = answer["result"]
        return result

    original = review(state, "Open")
    first_parent = original[2][0]
    state = adopt(original)
    child = review(state, "Attention")
    ticket, target, delta = child[2]
    stale = ["Propose", first_parent, target, delta]
    old_decision = ["Decide", ticket, choice]
    lessons[-1]["cancelled"] = True
    # Lose the proposer between comparison and approval. The owner withdraws the parent.
    retired, _ = issue("owner", ["Retire", first_parent])
    state = retired["state"]
    require(retired["kind"] == "Retired" and state == [child[0], [], []], "review survived retirement")
    check_obsolete("old decision after retirement", "owner", old_decision, state)
    check_obsolete("retired parent", "agent", stale, state)
    require(inspect(state)[:3] == ["Propose", "genesis", "Open"], "worker skipped the first lesson")

    replacement = review(state, "Open")
    second_parent = replacement[2][0]
    require(first_parent != second_parent and original[2][2] == replacement[2][2], "need identical re-adoption")
    check_obsolete("undecided parent", "agent", ["Propose", second_parent, target, delta], replacement)
    state = adopt(replacement)
    check_obsolete("same clauses under another ID", "agent", stale, state)
    require(inspect(state)[:3] == ["Propose", second_parent, target], "worker used the retired ID")
    current = review(state, target)
    require(current[2][2] == delta and current[2][0] != ticket, "need equivalent fresh child")
    check_obsolete("old decision against fresh review", "owner", old_decision, current)
    state = adopt(current)
    require([entry[0] for entry in state[1]] == [second_parent, current[2][0]], "wrong final lineage")
    return dict(choice=choice, lessons=lessons, ignored=ignored, parents=[first_parent, second_parent],
                installed=mm2.source(learn.program(state[1])))


if __name__ == "__main__":
    learn_probe.main(protocol="parent")
