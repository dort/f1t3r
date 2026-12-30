"""Read the closed upload and its MM2 successor after the history head moves."""
from pathlib import Path

from . import (check_replies, last_batch, model_allowance, model_clients, model_delayed_answer,
               model_suffix)
from .probe import require


class ReleaseHistory(model_suffix.WithUnit):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text()
        route = last_batch.reader_route(run, "ReleaseHistory", '["ReleaseHistory", target]',
                                        "@index <<- archive", "releaseHistory!(index, target, height, *result)")
        history = f'            ["{run}", ["ModelHistory", target]] =>'
        for old, new in (
            ("readProgress, readDebit,", "readProgress, releaseHistory, readDebit,"),
            ("  contract entry(", layer + "\n  contract entry("),
            (history, route + history),
        ):
            require(source.count(old) == 1, f"unexpected history route near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        match signal:
            case ["ReleaseHistory", target]:
                if actor != "runner":
                    return "Ignored", state, ["Quiet"], []
                view = joined(*state[4:], target, height)
                return "ReleaseHistory", state, ["Quiet"], [deploy, view]
        return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)


def joined(index, slots, target, height):
    """Look back one position from the named Note, even on an older input."""
    count, _, evidence, _ = index
    match model_allowance.lookup(index, slots, target):
        case [[ask, start] as key, [step, ["ModelNote", [_, _, [_, winner, _], _], base,
              ["Context", store, ["Question", event, question], past], offer, _, _],
              _, [_, [input_id, 3, 3, grant, prior]]] as note]:
            position = target[0] if target else count
            if (position <= 2 or step != question or event != input_id or grant != [step, winner]
                    or ("Prefix", start) not in evidence):
                return []
        case _:
            return []
    found = model_allowance.lookup(index, slots, [position - 1, *key])
    if not found:
        return []
    previous, entry = found
    match model_delayed_answer.project(entry, evidence):
        case [old, ["ModelReport", [assignment, origin, ["AwaitAnswer", n, context]], report, lost],
              [], [["NoReply"], debit, ["Superseded", decision, late]]]:
            if (old == ask and origin == base and debit == [event, 2, 3, key, prior]
                    and offer[4] == ["Next", n] and context == ["Context", store, ["Question", event, ask], past]):
                return [height, target, count, key, note, [previous, assignment, n, report, lost, decision, late],
                        evidence["Prefix", start]]
    return []


if __name__ == "__main__":
    print(ReleaseHistory("clientA", 1019).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
