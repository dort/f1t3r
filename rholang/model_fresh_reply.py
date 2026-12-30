"""Recover Pause and a fresh query-send on one separate Following copy. No dispatch."""
import json
from pathlib import Path
import sys

from . import (check_replies, model_buffered_reply as buffered, model_buffered_turn as turn,
               model_clients, model_delayed_answer_worker, model_delivery_status as status, model_following)
from .probe import require
from .protocol import check_receipt


class FreshReply(model_following.Following):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        arm = Path(__file__).with_suffix(".rho").read_text().replace("RUN_ID", run)
        fallback = "      _ => trackBuffer!(prior, kind, writer, height, details, *out)"
        require(source.count(fallback) == 1, "unexpected Following route")
        source = source.replace(fallback, arm + fallback)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        result = super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if result is None or result[0] != "Pause":
            return result
        # Check the linked pre-Pause history and question, independently
        # of the flat post-Pause pattern used by the contract.
        kind, after, effect, details = result
        match state[-1], state[0][3], signal:
            case ([[_, _, "query-send"] as saved, rows, ["Ask", send, hold, owner, _, _] as ask],
                  ["Past", ["Add", ["Did", "send.0", ["OwnerConfirmed", ["Accepted", session,
                   ["send.0", "fixture", _, _, n, _, _, _], sent], held, decision]], _]],
                  ["Answer", ["Next", previous], ["Rests"]]):
                if (session, sent, held, decision, previous) == (run, send, hold, owner, n):
                    trail = [saved, rows, [*ask, ["Pause", deploy, height]]]
                    return kind, [*after[:-1], trail], effect, details
        return result


def recover(run, uri, buffer, original, reply, latest, provider, destination, outage):
    """Three pinned reads, the complete log since the stop and all destination acceptances."""
    match latest, provider, destination, outage:
        case ({"read": read, "target": target, "result": result, "inclusions": dict() as later},
              [exchange, [called, record]], [first, [taken, accepted] as second, *more],
              {"stopped": stop, "restored": back, "observations": dict() as seen}):
            require(target and type(taken) is type(called) is int and taken < called,
                    "need the fresh position and ordered service times")
        case _:
            raise ValueError("need two exchanges and the first two destination rows")

    # Check the old pair under its own IDs. Reserve the entire suffix,
    # including the third read, against every earlier writer.
    prefix = dict(outage, observations={k: v for k, v in seen.items() if k not in later})
    prior, earlier, pause = buffered.check_pair(
        run, uri, buffer, original, reply, [exchange], [first, second], prefix, next_writers=[read, *later])
    require(prior["following"] and prior["phase"][0] == "OwnerConfirmed", "missing continued Ask")
    _, rest, paused = pause
    _, (position, ask, model) = prior["targets"]
    _, _, base, previous, old_offer, _, _ = earlier["details"][1][4][1]
    number = old_offer[4][1]
    past = [["User", "query-send"], ["Rested"], ["Did", "send.0",
             ["OwnerConfirmed", accepted, *prior["phase"][2:]]], ["Did", "open_tasks", prior["value"]],
            *previous[3]]

    receipt = status.observation(result, run, uri, read, target, "DeliveryStatus")
    current = status.check_status(receipt, run, uri, read, target, None, None, records=[record])
    match receipt["details"][1]:
        case [_, _, _, link, [step, ["ModelNote", [_, through, [client, start, _], recipe],
              origin, context, offer, _, _], _, [body, [_, spent, _, _, _]]], ["Started", send]]:
            require(link == [ask, model] and current["position"] == position + 1 and spent == 1
                    and current["number"] == number + 2 and through - model_clients.WINDOW >= paused,
                    "unrelated fresh question")
        case _:
            raise ValueError("need the fresh delivery Start")
    event, note = current["event"], current["note"]
    check_receipt({"base": origin, "context": context},
                  {"base": base, "context": ["Context", previous[1], ["Question", event, step], past]})
    refs = [offer[4], event, step, [current["repair"], recipe]]
    commands = [(rest, "helper", ["Answer", ["Number", number + 1], ["Rests"]]),
                (event, "agent", ["Event", offer[4], current["repair"], "query-send"]),
                (step, "agent", ["Step"]), (start, client, ["StartModel", *refs]),
                (note, client, ["AnswerModel", *refs, start, ["Wants", "open_tasks"], body]),
                (send, "helper", ["Start", offer])]
    writers = model_delayed_answer_worker.check_terms(run, uri, later, commands)
    require(len(set(writers)) == len(writers), "repeated fresh writer")
    all_blocks = {**original["inclusions"], **reply["inclusions"], **later}
    timing = turn.timing(outage, all_blocks, prior["writers"] + writers)
    require(seen[start][2] <= called <= seen[note][1], "exchange outside the fresh claim")
    received = "Unknown"
    if more:
        match more:
            case [[at, row]] if type(at) is int and at >= seen[send][2]:
                check_receipt({"row": row}, {"row": ["Accepted", run, offer, send]})
                received = buffered.window(at, stop, back)
            case _:
                raise ValueError("need one fresh acceptance after the send verdict")
    return dict(prior=prior, pause=pause, event=event, target=target, writers=writers, client=client,
                value=current["value"], timing=timing[-len(writers):],
                provider=buffered.window(called, stop, back), destination=received)


if __name__ == "__main__":
    if sys.argv[1:] == ["--render"]:
        print(FreshReply("clientA", 1019).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
    else:
        print(json.dumps(recover(**json.load(sys.stdin))))
