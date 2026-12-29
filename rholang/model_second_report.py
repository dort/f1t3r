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
    if signal[:1] != ["ReportSuccessor"]:
        return model_successor.transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
    require(type(height) is int and height >= 0 and preferred in ("Either", *model_clients.CLIENTS),
            "invalid fixture")
    facts, _, job, _, _, pair = state
    match job, facts[4], pair:
        case (["ModelSuccessor", ["ModelJob", _, _, _, claim], bound], ["Model", _],
              [_, _, _, [client, winner, at, command], []]):
            if (actor == client and claim == [client, winner, at] and bound == command
                    and height >= at and deploy not in (winner, *command[5:])
                    and signal == ["ReportSuccessor", command, winner, ["NoReply"]]):
                report = [deploy, height, actor, signal]
                return "SuccessorReported", [*state[:5], [*pair[:4], report]], ["Quiet"], report
    return "Ignored", state, ["Quiet"], []


if __name__ == "__main__":
    print(install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
