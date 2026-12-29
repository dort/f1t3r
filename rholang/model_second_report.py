"""F8 copy. The scripted successor can report an interruption instead of writing a Note."""
from pathlib import Path

from . import check_replies, model_clients, model_successor
from .model_successor import initial
from .probe import require


def install(run, keys, *, preferred):
    source = model_successor.install(run, keys, preferred=preferred)
    arm = Path(__file__).with_suffix(".rho").read_text()
    answer = '        [[attempt, decision, late, [client, winner, at, command], []],'
    route = '                    [_, ["AnswerSuccessor", _, _, _]] =>'
    require(source.count(answer) == source.count(route) == 1, "unexpected successor controller")
    source = source.replace(answer, arm + "\n" + answer).replace(route, '''                    [_, ["ReportSuccessor", _, _, _]] =>
                      linkStep!(actor, signal, *actual.toString(), facts, store, job, decisions, height, *result)
''' + route)
    check_replies.check(source)
    return source


def transition(state, actor, signal, deploy, *, run, height, preferred):
    require(type(height) is int and height >= 0 and preferred in ("Either", *model_clients.CLIENTS),
            "invalid fixture")
    facts, _, job, _, _, pair = state
    match job, facts[4], pair:
        case (["ModelSuccessor", ["ModelJob", _, _, _, claim], bound], ["Model", _],
              [_, _, _, [client, winner, at, command], result]) if (
                  actor == client and claim == [client, winner, at] and bound == command):
            missing = ["ReportSuccessor", command, winner, ["NoReply"]]
            record = [deploy, height, actor, signal]
            if not result and height >= at and deploy not in (winner, *command[5:]) and signal == missing:
                return "SuccessorReported", [*state[:5], [*pair[:4], record]], ["Quiet"], record
            if (len(result) == 4 and result[2:] == [client, missing]
                    and height >= result[1] and deploy != result[0]
                    and signal == ["AnswerSuccessor", command, winner, ["Wants", "open_tasks"]]):
                after = [*state[:5], [*pair[:4], [*result, record]]]
                return "LateSuccessor", after, ["Quiet"], [result[0], *record]
    return model_successor.transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)


if __name__ == "__main__":
    print(install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
