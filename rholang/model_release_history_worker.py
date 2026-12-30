"""Audit a closed partial response and the later Note. No publication or wake."""
import json
import sys

from experiments.gslt.task_changes import encode
from . import (model_body, model_capture, model_counted, model_delayed_answer_worker as prior,
               model_reopen_worker, pending_query_worker, query_start_worker)
from .probe import require


def unpack(receipt, run, read, target):
    """Project the shared store, Past and first refusal onto the two historical validators."""
    match receipt:
        case {"details": [ref, [height, query, count, [ask, start] as key,
              [_, ["ModelNote", _, base, ["Context", store, ["Question", event, _], past], _, _, _],
               _, [_, [_, 3, 3, _, summary]]] as note,
              [previous, assignment, n, report, lost, decision, late], prefix]]}:
            require(ref == read and receipt == dict(run=run, kind="ReleaseHistory", effect=["Quiet"],
                                                    details=receipt["details"]), "wrong release read")
        case _:
            raise ValueError("no linked successor")
    require(encode(target) == encode(query) and type(count) is int, "wrong target or count")
    match target:
        case []:
            position = count
        case [int(position), str(), str()] if type(position) is int:
            pass
        case _:
            raise ValueError("wrong position")
    require(3 <= position <= count, "missing predecessor")

    def projection(at, link, entry):
        details = [read, [height, at, count, link, entry]]
        view = dict(receipt, kind="ModelHistory", details=details)
        return dict(receipt=view, read=read, run=run, target=at)

    context = ["Context", store, ["Question", event, ask], past]
    record = ["ModelReport", [assignment, base, ["AwaitAnswer", n, context]], report, lost]
    evidence = [["NoReply"], [event, 2, 3, key, summary], ["Superseded", decision, late]]
    closed = projection([position - 1, ask, start], previous, [ask, record, [], evidence])
    return closed, projection(target, key, note), prefix


def recover(receipt, run, read, target, earlier=None, retiring=None, cutoff=None, preferred=None,
            records=None, uri=None, inclusions=None):
    closed, successor, prefix = unpack(receipt, run, read, target)
    if earlier is None:
        require(records is None and uri is None and inclusions is None, "history link required before audit")
        # A lookup hint only. Verify both links before attributing either answer.
        return prior.follow(closed, limit=3)
    require(records is None or isinstance(records, list) and len(records) == 3, "wrong exchange count")
    result = prior.recover(closed, earlier, retiring, cutoff, preferred, limit=3,
                           records=records[:2] if records else None)
    require(result["status"] == "Superseded", "missing release")
    proof = model_reopen_worker.check_successor(result, closed, earlier, successor, records, joined=True)
    first, second, third = proof["first"], proof["second"], proof["successor"]
    ask, start = second["key"]
    match prefix:
        case [writer, at, client, ["BeginBody", *refs, part]]:
            want = [["Number", second["number"]], second["event"], ask, [second["repair"], second["recipe"]], start]
            require(client == second["client"] and type(at) is int and second["started"] <= at <= second["at"]
                    and encode(refs) == encode(want), "unrelated upload")
        case _:
            raise ValueError("missing prefix")
    wait = ["AwaitAnswer", want[0], second["context"]]
    pending_query_worker.package(second["base"], model_counted.convert(wait, expand=True), run, read,
                                 earlier["read"], *first["key"], first["writer"], start, second["writer"],
                                 proof["decision"][0], *proof["late"][:1], *third["key"], third["note"],
                                 *third["delivery"][1:2], writer)
    bodies = [body for body in model_body.reports(start) if body[:-1] == part]
    require(bodies and (not proof["late"] or proof["late"][3][-1] in bodies), "different response prefix")
    if records:
        expected = dict(run=run, request_id=ask, attempt=second["number"] + 1,
                        payload=bytes.fromhex(second["request_body"]))
        require(any(query_start_worker.matches_bytes(records[1:2], expected, model_body.response_bytes(body),
                                                      status=200) for body in bodies), "wrong logged prefix")
    if uri is not None or inclusions is not None:
        commands = [(writer, client, prefix[3])]
        if proof["late"]:
            last, _, _, answer = proof["late"]
            _, end = model_capture.pieces(answer, writer)
            commands.append((last, client, end))
        if third["delivery"]:
            offer = successor["receipt"]["details"][1][4][1][4]
            commands.append((third["delivery"][1], "helper", ["Start", offer]))
        proof["checked_inclusions"] = prior.check_terms(run, uri, inclusions, commands)
    return dict(proof, prefix=prefix)


if __name__ == "__main__":
    print(json.dumps(recover(**json.load(sys.stdin))))
