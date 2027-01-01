"""One surviving model client at the next input after the released Ask at 38."""
from copy import deepcopy
from pathlib import Path

from . import (check_replies, last_batch, model_clients, model_fresh_release_worker, model_past,
               model_past_worker as past, model_release_spend, model_release_spend_worker as spend,
               model_spend_audit as audit, model_spend_page, model_spend_route as routed,
               model_spend_route_history as history, model_spend_supersede_worker as worker)
from .probe import require
from .protocol import check_receipt, run_id


class Fresh(history.History):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteFresh", '["RouteFresh"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeFresh!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["SpendPast"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text()
        for old, new in (("routeHistory, checkSpend,", "routeHistory, routeFresh, checkSpend,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected route history installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteFresh"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = model_release_spend.fresh_past(state, run, height)
        if view:
            pair = self.with_prior(state, run, view[2], height)
            view = [*view, pair[1]] if pair else pair
        if view is None:
            return None
        return "RouteFresh", state, ["Quiet"], [deploy, view]


MODEL = Fresh(history.MODEL.client, history.MODEL.cutoff)


def expand(run, batch, heights, capacity, opened, latest, prior, page, reader, writers, *,
           head, latest_at, prior_at, grant=None, prior_head=None):
    """Verify Pause 14 and both pairs, then follow the original walk from 37."""
    match opened:
        case [_, _, ["AwaitAnswer", ["Number", 40], ["Context", store, question,
              [["User", "query-send"], cursor]]]] if model_past.cursor_fields(cursor)[0] == 14:
            pass
        case _:
            raise ValueError("expected the fresh question at 40")
    match page:
        case [checkpoint, rows]:
            check_receipt(dict(cursor=checkpoint), dict(cursor=cursor))
        case _:
            raise ValueError("missing Pause after 38")
    answer, confirmed = audit.prior_pair(run, reader, latest_at, head, 17, latest)
    chunk = spend.confirmed_page(run, opened, latest, answer, confirmed, rows, reader, writers, grant=grant)
    earlier, statement = audit.prior_pair(run, reader, prior_at, head if prior_head is None else prior_head, 15, prior)
    # The fixture has made no intervening change to the program or its input rows.
    check_receipt(dict(result=answer[3][-1], prediction=answer[4]),
                  dict(result=earlier[3][-1], prediction=earlier[4]))
    full = worker.expand(run, batch, heights, capacity, latest, prior, earlier, statement, writers)
    return ["Context", store, question, [["User", "query-send"], *chunk, *full[3][1:]]]


def live_start(before, batch, *, capacity, current_route):
    """A new first debit. Both the win and a fresh confirmation must precede the mock request."""
    before = deepcopy(before)

    def rebuild(run, reader, at, opened):
        heights = [[reader, "QueryAttempt", at]]
        ref, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteFresh"])
        observed = heights[-1][2]
        match view:
            case [attempt, page, latest, prior]:
                check_receipt(dict(attempt=attempt), dict(attempt=opened))
            case _:
                raise ValueError("missing both confirmed turns")
        pages = model_spend_page.guard_pages(before, batch)
        full = expand(run, pages, heights, capacity, opened, latest, prior, page, ref, [reader],
                      head=16, latest_at=observed, prior_at=observed)
        return full, heights[-1][2]

    session = past.checked_start(before, rebuild, clients=model_clients.CLIENTS, capacity=capacity)
    yield from routed.on_route(before, session, current_route)


def recover(run, batch, heights, *, capacity):
    """Read the completed head at 17 after the helper Start. No journal, grant or handler log."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    read = model_past.verified_reader(batch, heights)
    reader, view = audit.checked_read(run, read, ["RouteHistory", 17])
    observed = heights[-1][2]
    match view:
        case [_, _, _, saved, slot]:
            check_receipt(dict(header=view[:3]), dict(header=[observed, 17, 17]))
        case _:
            raise ValueError("missing route for the last Note")
    checked = past.checked_slot(run, reader, observed, 17, [], slot, clients=model_clients.CLIENTS)
    return rebuild(run, batch, heights, capacity, reader, saved, checked)


def rebuild(run, batch, heights, capacity, reader, saved, checked):
    """Walk the same frozen pages with or without a verified helper claim at the head."""
    proof, assignment, recipe = checked
    observed = heights[-1][2]
    read = model_past.verified_reader(batch, heights)
    step, start = proof["key"]
    client = proof["client"]
    route = routed.ROUTES[client]
    check_receipt(dict(saved=saved, number=proof["number"]), dict(
        saved=[start, ["Number", 40], proof["event"], step, [proof["repair"], recipe, route],
               client, proof["started"]], number=40))

    # Before ties 16 to this first debit. SpendPrior follows 15 to 14.
    # The first report may acquire a late answer between the two peeks.
    ref, latest = audit.checked_read(run, read, ["ReleaseHistory", "Before", [17, step, start]])
    match latest:
        case [_, _, _, _, _, _, _,
              ["Archived", _, _, _, [_, _, _, _, _, _, _, value], prediction, *_]]:
            check_receipt(dict(result=value, prediction=prediction),
                          dict(result=proof["value"], prediction=proof["prediction"]))
        case _:
            raise ValueError("missing release before 40")
    writers = [reader, ref, start, proof["note"], *proof["delivery"][1:2]]
    frozen = [[*assignment, recipe], proof["base"], ["AwaitAnswer", ["Number", 40], proof["context"]]]
    full = follow(run, batch, heights, capacity, frozen, latest, proof["previous"], writers)
    proof.update(model_route=route, observed=observed, destination="Unknown")
    return past.expanded_note(run, proof, assignment, recipe, full, capacity)


def follow(run, batch, heights, capacity, frozen, latest, previous, writers, *, initial=17, min_head=None, max_head=None):
    """Pin the first count. A caller can allow a new outcome on the later read."""
    if min_head is None:
        min_head = initial
    if max_head is None:
        max_head = initial
    latest_at = heights[-1][2]
    match latest:
        case [_, [15, str(), str(original)] as pin, _, _, _, _, old_late, _]:
            pass
        case _:
            raise ValueError("missing release before 40")
    read = model_past.verified_reader(batch, heights)
    second, pair = audit.checked_read(run, read, ["SpendPrior", pin])
    at = heights[-1][2]
    writers.append(second)
    match pair:
        case [[_, _, head, _, _, _, late, _] as release, prior]:
            # A later outcome can advance the head without changing report 15.
            # Both halves of SpendPrior must carry the same new count. The
            # original pair still has to match the count at the earlier height.
            require(type(head) is int and initial <= min_head <= head <= max_head, "unexpected archive head after 40")
            check_receipt(dict(release=release), dict(
                release=[at, pin, head, *latest[3:6], late, ["Archived"]]))
            if late != old_late:
                require(not old_late and late, "changed late answer")
                sender, _ = model_fresh_release_worker.late_copy(late, original, latest_at, at)
                writers.append(sender)
        case _:
            raise ValueError("missing previous release")
    context = frozen[2][2]
    page_reader, page = audit.checked_read(run, read, ["PastPage", context[3][1]])
    return expand(run, batch, heights, capacity, frozen, latest, prior, page, page_reader, writers,
                  head=initial, latest_at=latest_at, prior_at=at, grant=previous, prior_head=head)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
