"""Check one explicit buffered reply against two runner reads and two offline logs."""
import json
import sys

from . import (model_buffered_turn as turn, model_clients, model_delayed_answer_worker,
               model_delivery_status as status)
from .probe import require
from .protocol import check_receipt


def window(when, stop, back):
    if when <= stop:
        return "Before"
    return "During" if when < back else "After"


def recover(run, uri, buffer, original, reply, provider, destination, outage):
    """Follow the new delivery Start, including a later hold or confirmation.

    The host supplies the complete provider log since the stop, the destination
    log for both sends, and the time of each acceptance on the host clock.
    The result gives no authority to dispatch or retry.
    """
    proof, _, _ = check_pair(run, uri, buffer, original, reply, provider, destination, outage)
    return proof


def check_pair(run, uri, buffer, original, reply, provider, destination, outage, *, next_writers=None):
    """Reserve the next input's writers and retain the checked prompt for the longer comparison."""
    match original, reply:
        case ({"result": before, "read": first, "target": source, "inclusions": prior},
              {"result": after, "read": second, "target": target, "inclusions": later}):
            require(source and first != second, "need distinct reads and the original position")
            require(isinstance(later, dict), "missing reply submissions")
        case _:
            raise ValueError("missing runner evidence")
    match provider, destination:
        case [[called, record]], [[initial, old], *more] if type(called) is type(initial) is int:
            require(0 <= initial < called, "inconsistent service times")
        case _:
            raise ValueError("need the original send and exactly one new exchange")

    receipt = status.observation(after, run, uri, second, target, "DeliveryStatus")
    match receipt:
        case {"details": [_, [_, _, _, previous, [step,
              ["ModelNote", [_, through, [client, start, _], recipe], base, context, offer, _, _],
              ["helper", send, sent], [body, [_, spent, _, _, _]]], _]]}:
            pass
        case _:
            raise ValueError("no delivery Start for the new reply")
    result = status.check_status(receipt, run, uri, second, target, None, None, records=[record])
    phase = result["phase"]
    if phase[0] != "Started":
        require(target, "pin the interrupted reply by position, Step and model Start")
    confirmation = phase[1:] if phase[0] == "OwnerConfirmed" else None
    opening, view = turn.verify(before, run, uri, first, source, buffer, prior, [old], True,
                               confirmation=confirmation, other_writers=[second, *later, *(next_writers or ())],
                               after_pause=next_writers is not None)
    delivery, steps = opening["delivery"], opening["steps"]
    require(opening["saved"][2] == "query-send" and len(steps) == 6, "missing buffered model Ask")
    _, _, hold, owner = delivery["phase"]
    _, ask, height = steps[-1]
    _, _, old_base, old_context, _, _, _ = view[4][1]
    expected_past = [["User", "query-send"], ["Rested"], ["Did", "send.0", ["OwnerConfirmed", old, hold, owner]],
                     ["Did", "open_tasks", delivery["value"]], *old_context[3]]

    require(previous == delivery["key"] and result["position"] == delivery["position"] + 1
            and spent == 1 and step == ask and through == height + model_clients.WINDOW
            and result["number"] == delivery["number"] + 2, "unrelated model question")
    # A matching provider log checks the new prompt against itself.
    # The earlier read independently fixes the repair and the entire tail.
    check_receipt({"base": base, "context": context},
                  {"base": old_base, "context": ["Context", old_context[1], ["Question", buffer, ask], expected_past]})
    note = result["note"]
    refs = [offer[4], buffer, ask, [result["repair"], recipe]]
    sends, accepted = status.delivery_terms(run, offer, phase)
    commands = [(start, client, ["StartModel", *refs]),
                (note, client, ["AnswerModel", *refs, start, ["Wants", "open_tasks"], body]), *sends]
    following = opening["result"]
    if following:
        require(following[-1] >= sent, "following Ask before delivery Start")
        commands.append((following[-2], "agent", ["Step"]))
    checked = model_delayed_answer_worker.check_terms(run, uri, later, commands)
    require(len(set(checked)) == len(checked), "reused writer")
    ordered = [row[1] for row in steps] + checked
    windows = turn.timing(outage, {**prior, **later}, ordered)
    seen = outage["observations"]
    stop, back = outage["stopped"], outage["restored"]
    require(initial < stop and seen[start][2] <= called <= seen[note][1], "exchange outside the live claim")
    received = "Unknown"
    if more:
        match more:
            case [[at, row]] if type(at) is int and at >= seen[send][2]:
                check_receipt({"rows": [row]}, {"rows": accepted})
                if confirmation:
                    require(at <= seen[phase[3]][1], "destination evidence after Confirm submission")
                received = window(at, stop, back)
            case _:
                raise ValueError("need one acceptance after the send verdict")
    proof = dict(buffer=buffer, targets=[source, [result["position"], *result["key"]]], phase=phase,
                 following=following, writers=ordered, client=client, value=result["value"], timing=windows,
                 provider=window(called, stop, back), destination=received)
    return proof, receipt, opening.get("pause")


if __name__ == "__main__":
    print(json.dumps(recover(**json.load(sys.stdin))))
