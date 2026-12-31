"""One archived NoReply and its route, even for the first release on a Spend copy."""
from pathlib import Path

from . import (check_replies, last_batch, model_clients, model_clients_worker, model_encoding_worker,
               model_fresh_release, model_fresh_release_worker, model_past, model_past_worker,
               model_spend_audit as audit, model_spend_route as routed, model_spend_route_pair as paired)
from .probe import require
from .protocol import check_receipt, run_id


class Released(paired.Paired):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteRelease", '["RouteRelease", position]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeRelease!(facts, store, job, journal, index, position, height, *result)")
        prior = f'            ["{run}", ["RoutePair", position]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text()
        for old, new in (("routePair, checkSpend,", "routePair, routeRelease, checkSpend,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected paired route installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if len(signal) != 2 or signal[0] != "RouteRelease":
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = archived(state, run, signal[1], height)
        if view is None:
            return None
        return "RouteRelease", state, ["Quiet"], [deploy, view]


def archived(state, run, position, height):
    """The head cannot yet be Archived. Never peek outside the allocated prefix."""
    if type(position) is not int or not 0 < position < state[4][0]:
        return []
    try:
        saved = state[5]["routes"][position]
    except KeyError:
        return None
    match saved:
        case [start, number, event, step, [repair, recipe, route], client, at]:
            target = [position, step, start]
        case _:
            return []
    release = model_fresh_release.snapshot([*state[:6], state[7]], run, target, height, state[6])
    match release:
        case None:
            return None
        case [_, _, count, _, [_, ["ModelReport", [[_, _, claim, encoding] as fields, _,
              ["AwaitAnswer", n, ["Context", [_, version, _, _, _], ["Question", source, _], _]]],
              report, lost], [], [["NoReply"], debit]], decision, late, ["Archived"]]:
            if (client in model_clients.CLIENTS and route == routed.ROUTES[client] and
                    claim == [client, start, at] and encoding == recipe and event == source and
                    number == n and repair == version and at <= lost):
                return [height, position, count, saved, ["NoReply", fields, report, lost, debit],
                        decision, late, ["Archived"]]
    return []


MODEL = Released(paired.MODEL.client, paired.MODEL.cutoff)


def recover(run, batch, heights, *, position):
    """Check a single runner receipt. The result identifies intent, never a request to execute."""
    run_id(run)
    require(type(position) is int and 0 < position < 2**63, "invalid route position")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteRelease", position])
    return checked_release(reader, view, position, heights[-1][2])


def checked_release(reader, view, position, observed):
    """Check the same projection in a positional receipt or a linked history read."""
    match view:
        case [_, _, count, [start, ["Number", n], event, step, [repair, _, _], _, _] as saved,
              ["NoReply", fields, report, lost, debit], [owner, closed, _] as decision, late, ["Archived"]]:
            pass
        case _:
            raise ValueError("missing archived release")
    require(type(count) is int and position < count < 2**63, "release is not displaced")
    model_past_worker.number(n)
    require(type(lost) is int and type(closed) is int and lost <= closed <= observed, "invalid release height")
    assignment, recipe = model_encoding_worker.assignment(fields)
    require(assignment[0] == model_past_worker.A and start and
            model_clients_worker.check_assignment(*assignment, lost) == start, "invalid released claim")
    client, _, at = assignment[2]
    route = routed.ROUTES[client]
    key = [step, start]
    command = ["SupersedeModel", ["Number", n], event, step, repair, start, report, "owner"]
    check_receipt(dict(header=view[:2], saved=saved, debit=debit, decision=decision), dict(
        header=[observed, position], saved=[start, ["Number", n], event, step, [repair, recipe, route], client, at],
        debit=[event, 1, 2, key, []], decision=[owner, closed, command]))
    writers = [reader, event, step, repair, start, report, owner]
    if late != []:
        sender, _ = model_fresh_release_worker.late_copy(late, start, lost, observed)
        writers.append(sender)
    require(all(isinstance(w, str) and w for w in writers) and len(set(writers)) == len(writers),
            "missing or repeated writer")
    return dict(observed=observed, position=position, count=count, key=key, number=n, event=event,
                repair=repair, recipe=recipe, client=client, model_route=route, started=at,
                report=[report, lost], decision=decision, late=late, provider=None)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
