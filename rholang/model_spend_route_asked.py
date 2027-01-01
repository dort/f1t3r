"""Observe an unclaimed Ask and reconstruct its frozen prompt with both preceding grants."""
from pathlib import Path

from . import (check_replies, last_batch, model_clients, model_clients_worker, model_encoding_worker,
               model_past, model_past_worker as past, model_spend_audit as audit,
               model_spend_route_heard as heard, pending_query)
from .probe import require
from .protocol import check_receipt, run_id


def before_ask(trail, source, step, at):
    """Project a completed Buffer journal back one row only for its own Step."""
    match trail:
        case []:
            return []
        case [[_, event, "query-send"] as saved, [_, _, _, _, ["Hear", _, resumed],
              ["Ask", writer, when]] as rows, result]:
            if event == source:
                if writer == step and when == at and resumed <= at and result == []:
                    return [saved, rows[:-1], []]
            elif writer != step:
                return trail
    return None


class Asked(heard.Heard):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteAsked", '["RouteAsked"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeAsked!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteHeard"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text()
        # A late answer updates evidence for a different attempt. It cannot
        # interrupt Buffer, even if the current journal has fewer than six rows.
        tracking = '      ["Ask", [[_, input, "query-send"], [_, _, _, _, _, ["Ask", ask, _]], []]] => {'
        for old, new in ((tracking, '      ["LateAnswer", _] => out!(prior)\n' + tracking),
                         ("routeHeard, heardBuffer,", "routeHeard, heardBuffer, routeAsked, beforeAsk,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected heard route installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteAsked"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        result = self.route_asked(state, run, height, deploy, preferred)
        if result is None:
            return None
        return "RouteAsked", state, ["Quiet"], [deploy, result]

    def route_asked(self, state, run, height, deploy, preferred):
        facts, store, job, decisions = state[:4]
        match facts, job, state[6]:
            case (["State", ["NoTurn"], _, rows, ["Model", number]],
                  ["ModelJob", ["Question", source, step] as question, "clientA", _, [], _],
                  ["ModelAsk", writer, at, ["Request", event], repair, counter]) \
                    if (writer == step and source == event and source != step and repair == store[1]
                        and counter == ["At", number] and 0 <= at <= height):
                pass
            case _:
                return []
        trail = before_ask(state[7], source, step, at)
        if trail is None:
            return []
        before = ["State", ["Turn", ["Think"]], counter, rows, ["Ready"]]
        copy = [before, store, ["Request", source], *state[3:6], [], trail, *state[8:]]
        history = self.route_heard(copy, run, height, deploy, preferred)
        if not history:
            return history
        current = pending_query.read([facts, store, question, decisions])
        kind, after, effect, details = super().transition(
            copy, "agent", ["Step"], step, run=run, height=at, preferred=preferred)
        _, _, origin, context, *_ = history[3][4][1][1]
        sent = history[3][4][1][2][2]
        if (kind == "Ask" and after[:3] == state[:3] and effect == ["Quiet"] and details == []
                and len(current) == 2 and current[0] == origin and store == context[1] and sent <= at):
            return [[job[2:], *current], *history]
        return []


MODEL = Asked(heard.MODEL.client, heard.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """No live Start or request. Preserve the open question as of the initial read."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteAsked"])
    return recover_prompt(run, batch, heights, reader, view, capacity=capacity)


def recover_prompt(run, batch, heights, reader, view, *, capacity, winner=None, extra_writers=(), min_head=18, max_head=19):
    """Bind the frozen prompt to an open job or a separately checked winning Start."""
    observed = heights[-1][2]
    match view:
        case [[fields, _, ["AwaitAnswer", ["Number", 43], ["Context", store,
              ["Question", str(source), str(step)] as question, rows]]], [_, request, trail],
              [cursor, page], _, [_, _, _, _, [_, [_, ["ModelNote", _, origin,
              ["Context", original, _, _], _, _, _], _, _]]], _]:
            pass
        case _:
            raise ValueError("missing open Ask after Hear")
    assignment, recipe = model_encoding_worker.assignment(fields)
    start = model_clients_worker.check_assignment(*assignment, observed)
    require(assignment[0] == past.A and start == ([] if winner is None else winner), "wrong question claim")
    asked = assignment[1] - model_clients.WINDOW
    expected = ["Context", original, question, [["User", "query-send"], cursor]]
    check_receipt(dict(attempt=view[0], request=request), dict(
        attempt=[fields, origin, ["AwaitAnswer", ["Number", 43], expected]],
        request=["Request", source]))
    writers = [step, start] if start else [step]
    proof = heard.recover_input(run, batch, heights, reader, view[1:], capacity=capacity,
                                extra_writers=[*writers, *extra_writers], min_head=min_head, max_head=max_head)
    second = proof["second"]
    require(second["delivery"][2] <= asked and (not trail or trail[1][-1][2] <= asked),
            "Ask predates the helper or Resume")
    # The preceding prompt already has its own User row. The sealed
    # page includes that row too, followed by the earlier checkpoint.
    full = ["Context", store, question, [rows[0], *page[:-1], *second["context"][3][1:]]]
    prompt = past.wire(full, (", ", ": "), capacity).decode("ascii")
    proof["asked"] = dict(observed=observed, number=43, source=source, step=step, asked=asked,
                          assignment=assignment, recipe=recipe, context=full, prompt=prompt)
    return proof


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
