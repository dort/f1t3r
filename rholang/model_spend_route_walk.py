"""Discover released routes from the archive head without either client's files."""
import json
from pathlib import Path

from . import (check_replies, last_batch, model_allowance, model_clients, model_outage, model_past,
               model_spend_audit as audit, model_spend_route_release as released)
from .probe import require
from .protocol import check_receipt, run_id


class Walk(released.Released):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteWalk", '["RouteWalk", target]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeWalk!(facts, store, job, journal, index, target, height, *result)")
        prior = f'            ["{run}", ["RouteRelease", position]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text().replace("REFUSAL", json.dumps(model_outage.REFUSED))
        for old, new in (("routeRelease, checkSpend,", "routeRelease, routeWalk, checkSpend,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected released route installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if len(signal) != 2 or signal[0] != "RouteWalk":
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = link(state, run, signal[1], height)
        if view is None:
            return None
        return "RouteWalk", state, ["Quiet"], [deploy, view]


MODEL = Walk(released.MODEL.client, released.MODEL.cutoff)


def link(state, run, target, height):
    """One bounded lookup. A missing private slot suspends the entire observation."""
    index, slots = state[4:6]
    count, head = index[:2]
    if target == [] and count == 0 and head == []:
        return [height, 0, [], [], ["Empty"]]
    try:
        entry = model_allowance.lookup(index, slots, target)
    except KeyError:
        return None
    if not entry:
        return []
    pin = target or [count, *head]
    position, step, start = pin
    match entry:
        case [previous, [ask, ["ModelNote", [_, _, [_, grant, _], _], _, _, _, _, noted],
                         _, [["HTTP", "200", _, winner, _, _], [_, _, 2, key, _]]]] \
                if ask == step and grant == start == winner and key == [step, start] and noted <= height:
            outcome = ["Note", noted]
        case [previous, [ask, ["ModelReport", [[_, _, [_, grant, _], _], _, _], report, lost],
                         [], [body, [_, used, 2, key, _]]]] \
                if ask == step and grant == start and key == [step, start] and used in (1, 2) and lost <= height:
            if body == ["NoReply"]:
                release = released.archived(state, run, position, height)
                if release is None:
                    return None
                outcome = ["NoReply", report, lost, used, release]
            elif body == model_outage.REFUSED:
                outcome = ["Refused", report, lost]
            else:
                return []
        case _:
            return []
    return [height, count, pin, previous, outcome]


def discover(run, batch, heights, *, limit):
    """Follow the original prefix. Each release proof includes late bytes as of its own peek.

    release=None means this reply supplied no proof. Even a released report
    has no proof while it is the head. Never infer the owner's decision from None.
    """
    run_id(run)
    require(type(limit) is int and 0 < limit < 2**63, "invalid outcome limit")
    read = model_past.verified_reader(batch, heights)
    target, count, latest = [], 0, None
    seen, reports = set(), []
    while True:
        reader, row = audit.checked_read(run, read, ["RouteWalk", target])
        observed = heights[-1][2]
        match row:
            case [_, 0, [], [], ["Empty"]] if not target:
                check_receipt(dict(row=row), dict(row=[observed, 0, [], [], ["Empty"]]))
                return dict(head=0, reports=[])
            case [_, size, [position, step, start] as pin, previous, outcome]:
                require(type(size) is int and count <= size < 2**63 and type(position) is int
                        and 0 < position <= size, "invalid archive bounds")
                check_receipt(dict(at=row[0], pin=pin), dict(at=observed, pin=target or [size, step, start]))
            case _:
                raise ValueError("missing route link")
        if not target:
            require(size <= limit, "archive exceeds walk limit")
            head = size
        count = size
        writers = [reader, step, start]
        match outcome:
            case ["Note", at]:
                pass
            case ["Refused", report, at]:
                writers.append(report)
            case ["NoReply", report, at, used, view]:
                writers.append(report)
                require(type(used) is int and used in (1, 2), "invalid report debit")
                proof = None
                if view != []:
                    proof = released.checked_release(reader, view, position, observed)
                    require(used == 1 and proof["key"] == pin[1:] and proof["count"] == count and
                            proof["report"] == [report, at], "release disagrees with report")
                    writers.append(proof["decision"][0])
                    if proof["late"]:
                        writers.append(proof["late"][0])
                reports.append(dict(observed=observed, pin=pin, report=[report, at], used=used, release=proof))
            case _:
                raise ValueError("invalid route outcome")
        require(type(at) is int and 0 <= at <= observed and (latest is None or at <= latest),
                "outcomes out of order")
        latest = at
        for writer in writers:
            require(isinstance(writer, str) and writer and writer not in seen, "missing or repeated writer")
            seen.add(writer)
        if position == 1:
            require(previous == [], "link before first outcome")
            return dict(head=head, reports=reports)
        require(isinstance(previous, list) and len(previous) == 2 and
                all(isinstance(w, str) and w and w not in seen for w in previous) and previous[0] != previous[1],
                "broken previous link")
        target = [position - 1, *previous]


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
