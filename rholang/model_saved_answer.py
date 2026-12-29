"""One shared context for the runner. Compare a verified saved return, never sign or dispatch."""
import json
from pathlib import Path
import sys
from textwrap import indent

from experiments.gslt.task_changes import encode
from . import (check_replies, model_body, model_clients, model_counted, model_flat,
               model_return_worker, model_unreported, pending_query_worker, query_start_worker)
from .probe import require


class SavedAnswer(model_unreported.Unreported):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        # Specialize only the successful reply, after the full equality test.
        send = 'out!(["Unreported", record, index.nth(0), index.nth(3), entry])'
        require(source.count(send) == 1, "missing unreported claim")
        fragment = Path(__file__).with_suffix(".rho").read_text()
        source = source.replace(send, indent(fragment, " " * 22).strip())
        source = source.replace("Keep both contexts for an independent comparison by the reader.",
                                "Compare both contexts before returning their common fields once.")
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        result = super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        match result:
            case "QueryAttempt", _, effect, [ref, at, ["Unreported", live, count, budget, [previous, entry]]]:
                step, (_, (assignment, _, (_, number, _)), writer, when), _, proof = entry
                first = [previous, step, assignment, number, writer, when, proof]
                return "QueryAttempt", state, effect, [ref, at, ["SharedContext", live, count, budget, first]]
        return result


def unpack(receipt):
    """Reconstitute the earlier read. Only the controller saw both copies of Past."""
    match receipt:
        case {"details": [ref, height, ["SharedContext",
              [_, base, ["AwaitAnswer", _, ["Context", store, ["Question", event, _], past]]] as live,
              count, budget, [previous, step, assignment, number, writer, at, proof]]]}:
            wait = ["AwaitAnswer", number, ["Context", store, ["Question", event, step], past]]
            report = ["ModelReport", [assignment, base, wait], writer, at]
            entry = [previous, [step, report, [], proof]]
            return dict(receipt, details=[ref, height, ["Unreported", live, count, budget, entry]])
    raise ValueError("missing shared context")


def evidence(receipt, run, read, retiring, cutoff, preferred, key, records, *, limit=2):
    """Check the shared debit snapshot and any exact exchanges for this input."""
    require(records is None or isinstance(records, list) and len(records) in (1, 2), "wrong exchange count")
    full = unpack(receipt)
    first, peer = model_unreported.recover(full, run, read, retiring, cutoff, preferred,
                                          records[:1] if records else None, limit=limit)
    require(peer["key"] == key, "different peer claim")
    step, start = key
    # The two accepted JSON spellings are the same action but different
    # bytes. Keep them distinct even if every other field agrees.
    reports = model_body.reports(start)
    if records and len(records) == 2:
        expected = dict(run=run, request_id=step, attempt=peer["number"] + 1,
                        payload=bytes.fromhex(peer["request_body"]))
        reports = [report for report in reports if query_start_worker.matches_bytes(
            records[1:], expected, model_body.response_bytes(report), status=200)]
        require(len(reports) == 1, "different peer exchange")
        peer["provider"] = 200
    return first, peer, reports


def check_writers(receipt, run, read, first, start, *writers):
    """Keep both claims, the first report, tool writers and return IDs distinct."""
    _, base, wait = receipt["details"][2][1]
    original = model_counted.convert(model_flat.restore(wait), expand=True)
    pending_query_worker.package(base, original, run, read, start, *first["key"],
                                 first["writer"], *first["previous"], *writers)


def recover(receipt, run, read, retiring, cutoff, preferred, key, uri,
            records=None, prepared=None, submission=None):
    """Verified runner read and optional independent evidence for this input only.

    As in model_return_worker, the original deploy is represented by its
    canonical fixture text. Ready is a separate observation of that ID
    before first publication. Neither observation is produced here.
    """
    first, peer, reports = evidence(receipt, run, read, retiring, cutoff, preferred, key, records)
    step, start = key
    result = dict(status="Unreported", key=key, provider=peer["provider"])

    if prepared is None:
        require(submission is None, "publication evidence without a copy")
        return result
    require(isinstance(prepared, str), "missing original deploy text")
    match json.loads(prepared):
        case {"deploy": str(writer)}:
            check_writers(receipt, run, read, first, start, writer)
        case _:
            raise ValueError("missing saved writer")
    prefix = ["AnswerModel", ["Number", peer["number"]], peer["event"], step,
              [peer["repair"], peer["recipe"]], start, ["Wants", "open_tasks"]]
    terms = (model_counted.command_term(run, uri, [*prefix, report]) for report in reports)
    require(any(prepared == encode(dict(signer=peer["client"], deploy=writer, term=term)).decode()
                for term in terms), "different saved return")
    if submission == {"ready": writer}:
        if result["provider"] == 200:
            result["relay"] = prepared
    elif submission is not None:
        result["submission"] = model_return_worker.observed_status(submission, writer)
    return result


if __name__ == "__main__":
    if sys.argv[1:] == ["--render"]:
        print(SavedAnswer("clientA", 1019).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
    else:
        print(json.dumps(recover(**json.load(sys.stdin))))
