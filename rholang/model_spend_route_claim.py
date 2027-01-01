"""Recover a routed first debit before its outcome. No client receipt or handler evidence."""
from pathlib import Path

from . import (check_replies, last_batch, model_clients, model_clients_worker, model_debits_worker,
               model_encoding_worker, model_fresh_release, model_past, model_past_worker as past,
               model_spend_audit as audit, model_spend_confirmation, model_spend_route as routed,
               model_spend_route_fresh as fresh, pending_query_worker)
from .probe import require
from .protocol import check_receipt, run_id


class Claimed(fresh.Fresh):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteClaim", '["RouteClaim"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeClaim!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteFresh"]] =>'
        # Only the previous turn has a confirmed helper grant.
        confirmation = Path(__file__).with_name("model_spend_confirmation.rho").read_text().replace("RUN_ID", run)
        layer = Path(__file__).with_suffix(".rho").read_text()
        for old, new in (("routeFresh, checkSpend,", "routeFresh, spendConfirmation, routeClaim, checkSpend,"),
                         ("  contract entry(", confirmation + "\n" + layer + "\n  contract entry("),
                         (prior, route + prior)):
            require(source.count(old) == 1, "unexpected fresh route installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteClaim"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_claim(state, run, height)
        if view is None:
            return None
        return "RouteClaim", state, ["Quiet"], [deploy, view]

    def route_claim(self, state, run, height):
        facts, store, job, _, index = state[:5]
        saved = index[2].get("Route")
        match job, facts[4]:
            case (["ModelJob", ["Question", event, step], "clientA", _, [client, start, at], recipe],
                  ["Model", number]) if client in routed.ROUTES and at <= height:
                if saved != [start, number, event, step, [store[1], recipe, routed.ROUTES[client]], client, at]:
                    return []
            case _:
                return []
        try:
            view = model_spend_confirmation.confirmation(state, run, height)
        except KeyError:
            return None
        match view:
            case [["Unreported", _, count, [ask, win], _, _] as claim, [[report_step, report_start], _] as slot, confirmed]:
                pair = self.prior(state, run, [count - 1, report_step, report_start], height)
                if not pair:
                    return pair
                latest = model_fresh_release.archived(pair[0], [height, [count, ask, win], count, *slot, confirmed])
                return [saved, claim, latest, pair[1]] if latest else []
        return []


MODEL = Claimed(fresh.MODEL.client, fresh.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Rebuild the spent request as of the first peek. Later pages confer no authority."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    read = model_past.verified_reader(batch, heights)
    ref, view = audit.checked_read(run, read, ["RouteClaim"])
    observed = heights[-1][2]
    match view:
        case [saved, claim, latest, prior]:
            proof, frozen = first_debit(run, ref, observed, saved, claim, expected_head=16, number=40, page=14)
        case _:
            raise ValueError("missing unreported first debit")
    fields, _, (_, _, (_, _, _, (_, cursor))) = frozen
    reader, page = audit.checked_read(run, read, ["PastPage", cursor])
    full = fresh.expand(run, batch, heights, capacity, frozen, latest, prior, page, reader, [ref, proof["key"][1]],
                        head=proof["head"], latest_at=observed, prior_at=observed, grant=proof["previous"])
    return past.expanded_note(run, proof, fields[:3], proof["recipe"], full, capacity)


def first_debit(run, ref, observed, saved, claim, *, expected_head, number, page):
    """Verify the same live first debit before loading either generation of sealed pages."""
    match claim:
        case ["Unreported", at, head, previous, debit,
              [fields, base, ["AwaitAnswer", ["Number", n], ["Context", store, ["Question", event, step],
               [["User", "query-send"], cursor]]]] as frozen]:
            check_receipt(dict(header=[at, head, n]), dict(header=[observed, expected_head, number]))
        case _:
            raise ValueError("missing unreported first debit")
    assignment, recipe = model_encoding_worker.assignment(fields)
    start = model_clients_worker.check_assignment(*assignment, observed)
    require(start and assignment[0] == past.A, "missing model grant")
    client, _, started = assignment[2]
    files = pending_query_worker.manifest(base, store, event, step, run, ref, start)
    require(store[0] == 4 and model_past.cursor_fields(cursor)[0] == page, "wrong repair or Pause")
    key = [step, start]
    _, spent, cap, _, _ = model_debits_worker.check_debit(
        debit, ref, store[1], limit=2, position=head + 1, key=key, source=event, previous=previous,
        through=assignment[1])
    require(spent == 1, "expected a fresh input")
    route = routed.ROUTES[client]
    check_receipt(dict(saved=saved), dict(saved=[start, ["Number", n], event, step,
                                                [store[1], recipe, route], client, started]))
    proof = dict(status="Unreported", observed=observed, head=head, number=n, event=event, key=key,
                 previous=previous, client=client, started=started, through=assignment[1], recipe=recipe, repair=store[1],
                 spent=spent, cap=cap, model_route=route, provider=None, destination="Unknown", **files)
    return proof, frozen


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
