"""Read the original NoReply and its disposition. No client files or dispatch."""
import json
import sys

from experiments.gslt.task_changes import encode
from . import (model_body, model_clients, model_counted, model_flat, model_outage,
               pending_query_worker, query_start_worker)
from .probe import require


def split(latest):
    """Project one verified history entry onto the ordinary report and optional Note."""
    receipt = latest["receipt"]
    match receipt:
        case {"details": [read, [observed, target, count, previous,
                                 [step, record, delivery, [body, debit, *extra]]]]}:
            require(len(extra) <= 1, "multiple resolutions")
        case _:
            raise ValueError("missing history")
    outcome = extra[0] if extra else ["Held"]

    def project(value, sent, response):
        view = [observed, target, count, previous, [step, value, sent, [response, debit]]]
        return dict(latest, receipt=dict(receipt, details=[read, view]))

    match outcome, record:
        case (["Applied", writer, at, ["NoReply"]],
              ["ModelNote", assignment, base, context, offer, _, noted]):
            answer = model_flat.recover(**project(record, delivery, body))
            wait = ["AwaitAnswer", offer[4], context]
            original = ["ModelReport", [assignment, base, wait], writer, at]
            return project(original, [], ["NoReply"]), ["Applied", offer, noted, answer]
        case (["Superseded", _, _], ["ModelReport", _, _, _]) if delivery == []:
            return project(record, [], body), outcome
        case (["Held"], ["ModelReport", _, _, _]) if not extra:
            return latest, outcome
    raise ValueError("inconsistent resolution")


def follow(latest):
    """A historical pointer alone gives no authority to repeat or resolve a claim."""
    report, _ = split(latest)
    second = model_flat.recover(**report)
    require(second["status"] == "NoReply" and second["spent"] == 2, "wrong peer report")
    return second["earlier"]


def recover(latest, earlier, retiring, cutoff, preferred, records=None):
    require(preferred in ("Either", *model_clients.CLIENTS), "unknown installation preference")
    require(records is None or isinstance(records, list) and len(records) in (1, 2), "wrong exchange count")
    require("records" not in latest and "records" not in earlier, "supply evidence separately")
    report, outcome = split(latest)
    first, second = model_flat.recover(retiring=retiring, cutoff=cutoff, latest=report,
                                       earlier=dict(earlier, records=records[:1] if records else None))
    require(first["priority"] == preferred and second["status"] == "NoReply", "wrong handover or report")
    step, start = second["key"]
    refs = [["Number", second["number"]], second["event"], step, second["repair"], start]
    observed = latest["receipt"]["details"][1][0]
    lost = second["at"]
    writers = [earlier["read"], *first["key"], first["writer"], start, second["writer"]]
    result = dict(status=outcome[0], first=first, second=second, decision=[], late=[], offer=[], delivery=[],
                  client_response=None)
    match outcome:
        case ["Applied", offer, noted, answer]:
            require(lost <= noted, "Note before report")
            writers.extend([answer["note"], *answer["delivery"][1:2]])
            result.update(offer=offer, delivery=answer["delivery"], client_response=answer["client_response"])
        case ["Superseded", [owner, closed, decision] as closure, late]:
            require(type(closed) is int and lost <= closed <= observed
                    and encode(decision) == encode(["SupersedeModel", *refs, second["writer"], "owner"]),
                    "wrong owner closure")
            writers.append(owner)
            result.update(decision=closure, late=late)
            match late:
                case []:
                    pass
                case [writer, arrived, actor, ["AnswerModel", _, _, _, _, _, _, body] as signal]:
                    refs[3] = [second["repair"], second["recipe"]]
                    require(type(arrived) is int and closed <= arrived <= observed and actor == second["client"]
                            and encode(signal) == encode(["AnswerModel", *refs, ["Wants", "open_tasks"], body])
                            and body in model_body.reports(start), "wrong late answer")
                    writers.append(writer)
                    result.update(client_response=dict(status=200, body=model_body.response_bytes(body).hex()))
                case _:
                    raise ValueError("malformed late evidence")
        case ["Held"]:
            pass
        case _:
            raise ValueError("invalid disposition")

    wait = ["AwaitAnswer", ["Number", second["number"]], second["context"]]
    pending_query_worker.package(second["base"], model_counted.convert(wait, expand=True),
                                 latest["run"], latest["read"], *writers)
    # A client's command can survive without independent evidence. If the
    # log survives too, compare the exact response, including JSON spacing.
    if records and len(records) == 2:
        expected = dict(run=latest["run"], request_id=step, attempt=second["number"] + 1,
                        payload=bytes.fromhex(second["request_body"]))
        response = result["client_response"]
        possibilities = [(200, bytes.fromhex(response["body"]))] if response else [
            (402, bytes.fromhex(model_outage.REFUSED[2])),
            *((200, model_body.response_bytes(body)) for body in model_body.reports(start))]
        matches = [code for code, data in possibilities
                   if query_start_worker.matches_bytes(records[1:], expected, data, status=code)]
        require(len(matches) == 1, "different peer exchange")
        second["provider"] = matches[0]
    return result


if __name__ == "__main__":
    payload = json.load(sys.stdin)
    print(json.dumps((recover if "earlier" in payload else follow)(**payload)))
