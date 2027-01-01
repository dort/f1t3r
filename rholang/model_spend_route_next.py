"""Audit the first grant after a sealed single-debit turn, before or after NoReply."""
from pathlib import Path

from . import (check_replies, last_batch, model_clients, model_fresh_release_worker as released,
               model_past, model_past_repair_worker as repair, model_past_worker as past,
               model_spend_audit as audit, model_spend_route as routed, model_spend_route_claim as claimed,
               model_spend_route_hold as hold, model_spend_route_restart as restart, model_spend_route_sealed as sealed)
from .probe import require
from .protocol import check_receipt, run_id


class RouteNext(sealed.Sealed):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteNext", '["RouteNext"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeNext!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteSealed", position]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text().replace("WINDOW", str(model_clients.WINDOW))
        for old, new in (("routeAfter, routeSealed,", "routeAfter, routeSealed, routeNext,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected sealed installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteNext"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_next(state, run, height, deploy, preferred)
        if view is None:
            return None
        return "RouteNext", state, ["Quiet"], [deploy, view]

    def route_next(self, state, run, height, deploy, preferred):
        facts, store, _, _, (_, _, records, debit), slots = state[:6]
        saved = records.get("Route")
        match saved, facts[4], facts[3]:
            case ([start, number, event, step, [version, recipe, route], client, called],
                  ["Model", n], ["Past", ["Add", ["User", "query-send"], ["Add", cursor, ["Nil"]]]]):
                if (number != n or version != store[1] or called > height or client not in routed.ROUTES
                        or route != routed.ROUTES[client] or debit != [event, 1, 2, [step, start], []]):
                    return []
            case _:
                return []
        result = super().transition(state, "runner", ["ModelClaim", step], deploy,
                                    run=run, height=height, preferred=preferred)
        if result is None:
            return None
        view = result[3][1]
        match view:
            case ["Unreported", _, position, link, _, frozen]:
                pass
            case ["Held", _, lost, ["Recorded", _, count, link, [_, ["ModelReport", frozen, _, _], _, _]], _]:
                if count <= 1 or not called <= lost <= height:
                    return []
                if count not in slots.get("routes", {}):
                    return None
                if restart.report_route(slots["routes"][count], number, event, step, version, frozen[0]) != saved:
                    return []
                position = count - 1
            case _:
                return []
        match frozen:
            case [["clientA", through, claim, encoding], base, wait]:
                if (claim != [client, start, called] or not 0 <= through - model_clients.WINDOW <= called
                        or (client != "clientA" and called <= through) or encoding != recipe
                        or wait != ["AwaitAnswer", number, ["Context", store, ["Question", event, step], facts[3][1]]]):
                    return []
            case _:
                return []
        prior = self.route_sealed(state, run, position, height, deploy, preferred)
        if not prior:
            return prior
        (checkpoint, _), (_, _, _, (first, _, source, ask, *_), (_, (_, note, _, _))) = prior
        if cursor == checkpoint and link == [ask, first] and event != source and base == note[2]:
            return [saved, view, prior]
        return []


MODEL = RouteNext(sealed.MODEL.client, sealed.MODEL.cutoff)


def checked_hold(run, reader, at, grant, view, writers, *, position=20):
    match view:
        case ["Held", author, lost, ["Recorded", _, _, previous, entry] as record, late]:
            check_receipt(dict(header=record[1:3]), dict(header=[at, position]))
        case _:
            raise ValueError(f"missing first report at {position}")
    item, frozen = hold.routed_report(run, reader, at, previous, entry, grant, position=position)
    check_receipt(dict(report=view[1:3]), dict(report=entry[1][2:]))
    repair.no_reply(item, writers, at, author, lost, late)
    return dict(item, status="Held", head=position), frozen


def via_note(run, read, heights, writers, item, current, slot):
    """The one intervening Note must be the same one checked against Pause 44."""
    ref, view = audit.checked_read(run, read, ["ReleaseHistory", "Held", [20, *item["key"]]])
    writers.append(ref)
    match view:
        case ["Held", _, _, late, path]:
            check_receipt(dict(report=view[1:3]), dict(report=item["report"][:2]))
        case _:
            raise ValueError("missing single Note on the path to 17")
    if late != item["late"]:
        require(not item["late"] and late, "changed late answer for 45")
        sender, _ = released.late_copy(late, item["key"][1], item["observed"], heights[-1][2])
        writers.append(sender)
    return ref, checked_via(path, current, slot)


def checked_via(path, current, slot):
    """Both Before and Held must reach 17 through exactly the Note checked at 19."""
    match path:
        case ["Via", [row], prior]:
            pass
        case _:
            raise ValueError("missing single Note on the path to 17")
    previous, (_, (_, fields, base, context, offer, prediction, noted), delivery, result) = slot
    # The checkpoint is a reference to all previous rows, not itself a user row.
    _, total, _ = model_past.cursor_fields(context[3][-1])
    expected = [[19, *current["key"]], previous, fields, base, context[1], current["event"], total + 1,
                offer, prediction, noted, delivery, result, current["delivery_status"]]
    check_receipt(dict(note=row), dict(note=expected))
    return prior


def check_predecessor(current, item, base, context):
    require(current["delivery"][2] <= item["through"] - model_clients.WINDOW, "Ask predates helper Start")
    check_receipt(dict(link=item["previous"], base=base, context=context), dict(
        link=current["key"], base=current["base"], context=["Context", current["context"][1],
        ["Question", item["event"], item["key"][0]], [["User", "query-send"], current["checkpoint"]]]))


def recover(run, batch, heights, *, capacity):
    """Pin the new observation. Later replies can complete its history but cannot change it."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    read = model_past.verified_reader(batch, heights)
    reader, view = audit.checked_read(run, read, ["RouteNext"])
    at = heights[-1][2]
    match view:
        case [grant, observed, previous]:
            current, assignment, chunk, writers = sealed.checked_seal(run, reader, at, previous)
        case _:
            raise ValueError("missing next grant")
    head = current["head"]
    if head == 19:
        item, frozen = claimed.first_debit(run, reader, at, grant, observed, expected_head=19, number=45, page=16)
    else:
        item, frozen = checked_hold(run, reader, at, grant, observed, writers)
    writers.extend([item["event"], *item["key"]])
    fields, base, (_, _, context) = frozen
    check_predecessor(current, item, base, context)

    if head == 19:
        ref, prior = audit.checked_read(run, read, ["ReleaseHistory", "Before", [19, *current["key"]]],
                                        allow_empty=True)
        writers.append(ref)
        if prior == []:
            # Only a matching first NoReply by the time of the empty
            # verdict explains the change. Never reinterpret a timeout.
            bound = heights[-1][2]
            later, changed = audit.checked_read(run, read, ["RouteNext"])
            writers.append(later)
            when = heights[-1][2]
            match changed:
                case [_, report, _]:
                    held, repeated = checked_hold(run, later, when, grant, report, writers)
                case _:
                    raise ValueError("no evidence of displacement")
            page, history = previous
            check_receipt(dict(view=changed, frozen=repeated, link=held["previous"]), dict(
                view=[grant, report, [page, [when, 19, 20, *history[3:]]]], frozen=frozen, link=current["key"]))
            require(at <= held["report"][1] <= bound, "report outside displacement interval")
            head = 20
    else:
        held = item
    if head == 20:
        ref, prior = via_note(run, read, heights, writers, held, current, previous[1][4])
    proof = sealed.rebuild(run, batch, heights, capacity, current, assignment, writers, ref, prior, head=head)
    return expand_next(run, proof, item, fields[:3], fields[3], context, chunk, capacity)


def expand_next(run, proof, item, assignment, recipe, context, chunk, capacity):
    # The expanded context of 43 already starts with its own User row.
    # Replace it with the four rows committed by Pause, then prepend the new input.
    full = [*context[:3], [context[3][0], *chunk, *proof["current"]["context"][3][1:]]]
    proof["next"] = past.expanded_note(run, item, assignment, recipe, full, capacity)
    return proof


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
