"""Recover the first fresh debit while its outcome is still unknown. No dispatch."""
import json
from pathlib import Path
import sys

from . import (check_replies, last_batch, model_buffered_reply as buffered,
               model_body, model_claim, model_clients, model_delivery_status as status,
               model_fresh_reply as fresh, model_outage, query_start_worker)
from .probe import require


class FreshClaim(fresh.FreshReply):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text().replace("RUN_ID", run)
        reader = last_batch.reader_route(
            run, "ModelClaim", '["ModelClaim", step, start, buffer, pause]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "readFresh!(facts, store, job, journal, index, step, start, buffer, pause, height, *result)")
        route = f'            ["{run}", ["ModelClaim", target]] =>'
        for old, new in (
            ("readClaim, linkClaim,", "readClaim, readFresh, linkClaim,"),
            ("  contract entry(", layer + "\n  contract entry("),
            (route, reader + route),
        ):
            require(source.count(old) == 1, f"unexpected fresh claim route near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        match signal:
            case ["ModelClaim", step, start, buffer, pause]:
                if actor != "runner":
                    return "Ignored", state, ["Quiet"], []
                view = snapshot(state, run, step, start, buffer, pause, height)
                return "ModelClaim", state, ["Quiet"], [deploy, view]
        return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)


def snapshot(state, run, step, start, buffer, pause, height):
    """Filter the ordinary claim by its predecessor in the linked GSLT history."""
    *original, trail = state
    match trail, state[2], state[4]:
        case ([[_, source, "query-send"], [_, _, _, _, _, ["Ask", previous, _]],
               ["Ask", send, hold, owner, _, _, ["Pause", rest, _]]],
              ["ModelJob", ["Question", event, ask], _, _, [_, winner, _], _],
              [_, [old, _], _, debit]):
            if ((source, rest, previous, ask, winner) != (buffer, pause, old, step, start)
                    or debit != [event, 1, 2, [step, start], []]):
                return []
        case _:
            return []
    view = model_claim.snapshot(original, step, height)
    if not view:
        return []
    _, number, context = view[-1][-1]
    match context[3]:
        case ["Add", ["User", "query-send"], ["Add", ["Rested"],
              ["Add", ["Did", "send.0", ["OwnerConfirmed", ["Accepted", session,
               ["send.0", "fixture", source, question, n, _, _, _], sent], held, decision]], _]]]:
            if (session, source, question, sent, held, decision) == (run, buffer, old, send, hold, owner) \
                    and number == ["Next", ["Next", n]]:
                return view
    return []


def recover(run, uri, buffer, original, reply, latest, provider, destination, outage):
    """An independent fake-provider row can establish acceptance. Its absence proves nothing."""
    proof, _, _ = check_live(run, uri, buffer, original, reply, latest, provider, destination, outage,
                             allow_discovery=True)
    return proof


def check_live(run, uri, buffer, original, reply, latest, provider, destination, outage, *,
               reserved=(), allow_discovery=False):
    """Also return the checked request IDs and allowed response spellings for a separate copy check."""
    match latest, provider, destination, outage:
        case ({"read": read, "target": list() as target,
               "result": result, "inclusions": dict() as later},
              [exchange, *extra], [first, [taken, accepted] as second],
              {"stopped": stop, "restored": back, "observations": dict() as seen}):
            if target or not allow_discovery:
                require(len(target) == 2 and all(isinstance(x, str) and x for x in target)
                        and target[0] != target[1], "missing fresh Step or Start")
        case _:
            raise ValueError("need a claim lookup, earlier exchange and both destination rows")
    require(set(reserved).isdisjoint([read, *later]), "reused fresh writer")
    prior, earlier, pause = fresh.check_prefix(
        run, uri, buffer, original, reply, exchange, first, second, outage, read, [*later, *reserved])
    # Bind the lookup before taking either ID from the result. A relay
    # still requires the separate, fully pinned observation.
    lookup = [*target, buffer, pause[1]]
    receipt = status.observation(result, run, uri, read, lookup[0], "ModelClaim", *lookup[1:])
    match receipt:
        case {"details": [_, ["Unreported", _, count, previous, [_, 1, 2, [str(step), str(start)], []],
                              [fields, origin, ["AwaitAnswer", _, context]]]]}:
            key = [step, start]
            current = model_claim.recover(receipt, run, read, step)
            require(target in ([], key) and current["key"] == key and current["spent"] == 1
                    and [count, *previous] == prior["targets"][1], "unrelated fresh claim")
        case _:
            raise ValueError("missing live claim")
    commands, refs = fresh.check_question(prior, earlier, pause, accepted, current, step, fields, origin, context)
    writers, timing = fresh.check_writers(run, uri, original, reply, prior, later, commands, outage)
    observed, reports = check_exchange(run, current, extra, taken, seen, stop, back)
    proof = dict(prior=prior, pause=pause, event=current["event"], key=key, writers=writers,
                 client=current["client"], timing=timing, status=current["status"], spent=current["spent"],
                 **observed)
    return proof, refs, reports


def check_exchange(run, current, extra, taken, seen, stop, back, *, answer=None, refused=False):
    """Check handler evidence separately from what the client could publish."""
    step, start = current["key"]
    reports = [] if refused else model_body.reports(start)
    observed = dict(provider="Unknown", provider_status=None)
    if extra:
        match extra:
            case [[at, dict() as row]] if type(at) is int and taken < at and seen[start][2] <= at:
                expected = dict(run=run, request_id=step, attempt=current["number"] + 1,
                                payload=bytes.fromhex(current["request_body"]))
                # A reset can lose a 402 before any report, or leave
                # NoReply. Such a row cannot back a saved or late 200.
                if refused or (answer is None and row.get("status") == 402):
                    require(query_start_worker.matches_bytes(
                        [row], expected, bytes.fromhex(model_outage.REFUSED[2]), status=402),
                        "unrelated credit refusal")
                    reports = []
                else:
                    reports = [report for report in reports if query_start_worker.matches_bytes(
                        [row], expected, model_body.response_bytes(report), status=200)]
                    require(len(reports) == 1, "unrelated fresh exchange")
                require(answer is None or at <= seen[answer][1], "exchange after the recorded outcome")
                observed.update(provider=buffered.window(at, stop, back), provider_status=row["status"])
            case _:
                raise ValueError("need at most one fresh exchange after Start")
    return observed, reports


if __name__ == "__main__":
    if sys.argv[1:] == ["--render"]:
        print(FreshClaim("clientA", 1019).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
    else:
        print(json.dumps(recover(**json.load(sys.stdin))))
