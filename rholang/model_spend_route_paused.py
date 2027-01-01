"""Recover both grants and the confirmation from the Pause at Rest, even after rollback."""
from pathlib import Path

from . import (check_replies, last_batch, model_body, model_clients, model_flat, model_past,
               model_past_repair_worker as repair, model_spend_audit as audit,
               model_spend_route_decision as decision, model_spend_route_pair as paired,
               model_spend_route_restart as restart, pending_query, task_send)
from .probe import require
from .protocol import check_receipt, run_id


class Paused(paired.Paired, restart.Restart):
    """Install RoutePair alongside the live RouteNote on the same writer layout."""

    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RoutePaused", '["RoutePaused"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routePaused!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RoutePair", position]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text().replace("RUN_ID", run)
        for old, new in (("routePair, routeFresh,", "routePair, routePaused, replayPaused, routeFresh,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected paired route installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RoutePaused"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        result = self.route_paused(state, run, height, deploy, preferred)
        if result is None:
            return None
        return "RoutePaused", state, ["Quiet"], [deploy, result]

    def route_paused(self, state, run, height, deploy, preferred):
        match model_flat.pack(state[0]), state[2], state[4]:
            case (["State", ["Turn", ["Rest"]], ["At", ["Number", n]], ["Past", [cursor]], ["Ready"]],
                  [], [count, [ask, start], _, [_, 2, 2, key, []] as budget]) if count > 4 and key == [ask, start]:
                pass
            case _:
                return []
        # The page and the pair run in parallel, including when one returns empty.
        page = super().transition(state, "runner", ["PastPage", cursor], deploy,
                                  run=run, height=height, preferred=preferred)
        pair = self.pair(state, run, count, height)
        if page is None or pair is None:
            return None
        loaded = page[3][1]
        match model_flat.pack(loaded), model_flat.pack(pair):
            case ([["Checkpoint", position, total, _], [["Rested"],
                   ["Did", "send.0", ["OwnerConfirmed", accepted, _, _]] as row,
                   ["Did", "open_tasks", result], ["User", "query-send"], ["Checkpoint", prior, size, _] as tail]],
                  [_, [_, _, _, _, [_, [_, ["ModelNote", _, _, ["Context", _, _, past],
                   ["send.0", "fixture", _, _, ["Number", answered], _, note, value] as offer, _, _],
                   ["helper", winner, _], [_, debit]]]], _]):
                if (position == prior + 1 and total == size + 4 and n == position + count + 10
                        and n == answered + 2 and debit == budget and result == value
                        and past == [["User", "query-send"], tail] and accepted == ["Accepted", run, offer, winner]):
                    try:
                        saved = state[8][note, winner]
                    except KeyError:
                        return None
                    if model_flat.pack(saved) == row and replay_paused(state[3], pair[1][4][1][1]):
                        return [loaded, *pair]
        return []


def replay_paused(decisions, record):
    """Use the archived repair even when a different revision is now active."""
    _, _, base, context, offer, prediction, _ = record
    _, store, question, past = context
    number = offer[4]
    before = ["State", ["NoTurn"], ["At", ["Next", number]], ["Past", past], ["Model", number]]
    if pending_query.read([before, store, question, decisions]) != [base, ["AwaitAnswer", number, context]]:
        return False
    result = task_send.transition([before, store, question], "helper",
                                  ["Answer", number, ["Wants", "open_tasks"]], offer[6])
    rows = ["Add", ["Did", "open_tasks", offer[7]], past]
    after = ["State", ["Turn", ["Think"]], before[2], ["Past", rows], ["Ready"]]
    return result == ("Note", [after, store, ["Offered", offer]], ["Quiet"], [store[1], offer[7], prediction])


MODEL = Paused(paired.MODEL.client, paired.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Audit 40 and 41. The local Step writer clears at Pause."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RoutePaused"])
    return recover_pair(run, batch, heights, reader, view, capacity=capacity)


def recover_pair(run, batch, heights, reader, view, *, capacity, extra_writers=(), min_head=18, max_head=18):
    """Check the sealed turn from the initial observation, including any later input writers."""
    at = heights[-1][2]
    match view:
        case [[cursor, rows], _, [_, _, _, saved, [previous, [str(step),
              ["ModelNote", fields, origin, context, ["send.0", "fixture", _, _, _, _, writer, value] as offer,
               prediction, noted], ["helper", sender, sent] as delivery, [body, debit]]]], _]:
            pass
        case _:
            raise ValueError("missing paused route pair")
    first, frozen, latest, phase, writers = decision.released_report(run, reader, at, view[1:], head=18)
    writers.extend(extra_writers)
    require(phase == ["Archived"], "expected archived release")
    second = restart.successor(first, step, fields, debit, saved, writers, "Archived")
    require(type(noted) is int and type(sent) is int and second["started"] <= noted <= sent <= at
            and body in model_body.reports(second["start"]), "wrong archived answer or delivery")
    answer, _ = audit.prior_pair(run, reader, at, 18, 17, latest)
    _, base, (_, _, (_, store, (_, event, _), past)) = frozen
    check_receipt(dict(header=view[2][:3], link=previous, base=origin, context=context, offer=offer, prediction=prediction),
                  dict(header=[at, 18, 18], link=first["key"], base=base,
                       context=["Context", store, ["Question", event, step], past],
                       offer=["send.0", "fixture", event, step, ["Number", 41], store[1], writer, answer[3][-1]],
                       prediction=answer[4]))
    tail = model_past.predecessor(cursor, rows)
    check_receipt(dict(past=past), dict(past=[["User", "query-send"], tail]))
    writers.extend([writer, sender, cursor[3]])
    repair.check_delivery(run, rows[:-1], offer, dict(delivery=delivery, value=value), writers)
    hold, owner = rows[1][2][2:]
    second.update(note=writer, noted=noted, value=value, prediction=prediction, delivery=delivery,
                  delivery_status=["OwnerConfirmed", sender, hold, owner], checkpoint=cursor, destination="Unknown",
                  client_response=dict(status=200, body=model_body.response_bytes(body).hex()))
    return restart.expand_requests(run, batch, heights, capacity, first, second, frozen, fields, latest, writers,
                                   min_head=min_head, max_head=max_head)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
