"""Recover the input and any open question after a sealed single-debit turn."""
from pathlib import Path

from . import (check_replies, gslt, last_batch, model_clients, model_clients_worker, model_encoding_worker,
               model_past, model_past_worker as past, model_spend_audit as audit, model_spend_route_asked as asked,
               model_spend_route_change as change, model_spend_route_rest as rest,
               model_spend_route_sealed as sealed, pending_query, task_tool)
from .probe import require
from .protocol import check_receipt, run_id


class RouteInput(change.RouteChange):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteInput", '["RouteInput"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeInput!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteChange"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text()
        for old, new in (("routeRest, routeChange,", "routeRest, routeChange, routeInput,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteChange installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteInput"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_input(state, run, height, deploy, preferred)
        if view is None:
            return None
        return "RouteInput", state, ["Quiet"], [deploy, view]

    def route_input(self, state, run, height, deploy, preferred):
        facts, store, job, decisions, _, _, steps, journal = state[:8]
        match facts, job, steps:
            case _, ["Request", source], []:
                heard, trail, attempt, limit = facts, journal, [], height
            case (["State", ["NoTurn"], _, rows, ["Model", number]],
                  ["ModelJob", ["Question", source, step] as question, "clientA", _, [], _],
                  ["ModelAsk", writer, at, ["Request", event], repair, counter]) \
                    if (writer == step and source == event and source != step and repair == store[1]
                        and counter == ["At", number] and 0 <= at <= height):
                trail = asked.before_ask(journal, source, step, at)
                current = pending_query.read([facts, store, question, decisions])
                if trail is None or len(current) != 2:
                    return []
                heard = ["State", ["Turn", ["Think"]], counter, rows, ["Ready"]]
                copy = [heard, store, ["Request", source], *state[3:6], [], trail, *state[8:]]
                kind, after, effect, details = super().transition(
                    copy, "agent", ["Step"], step, run=run, height=at, preferred=preferred)
                if (kind, after[:3], effect, details) != ("Ask", state[:3], ["Quiet"], []):
                    return []
                attempt, limit = [job[2:], *current], at
            case _:
                return []
        match heard:
            case ["State", ["Turn", ["Think"]], counter,
                  ["Past", ["Add", ["User", "query-send"], ["Add", _, ["Nil"]] as tail]], ["Ready"]]:
                before = ["State", ["Turn", ["Rest"]], counter, ["Past", tail], ["Ready"]]
            case _:
                return []
        match trail:
            case []:
                pending, prior, evidence = [], [], []
            case [[_, old, _], [_, _, _, _, _, ["Ask", _, _]], _] if old != source:
                pending, prior, evidence = [], trail, []
            case [[_, event, "query-send"] as saved, [_, _, _, ["Pause", _, when], ["Hear", _, resumed]], []] \
                    if event == source and when <= resumed <= limit:
                pending, prior, evidence = ["Buffered", saved, []], [saved, trail[1][:4], []], journal
            case _:
                return []
        copy = [before, store, pending, *state[3:6], [], prior, *state[8:]]
        view = self.route_rest(copy, run, height, deploy, preferred)
        if not view:
            return view
        seal, _ = view
        _, (_, _, _, (_, _, previous, *_), (_, (_, note, (_, _, sent), _))) = seal
        if (gslt.reduce("agent", before, ["Event", "query-send"]) != ["Hear", heard, ["Quiet"], []]
                or source == previous or sent > limit or (attempt and attempt[1] != note[2])):
            return []
        result = [facts, ["Request", source], evidence, attempt, seal]
        original = note[3][1]
        if store == original:
            return result
        # A queued job excludes Rollback. The restored fallback cannot
        # open a routed Ask, but can still receive an ordinary Event.
        if not attempt and not evidence:
            restored = task_tool.transition([before, original, []], "owner", ["Rollback", original[1]], store[1])
            if restored == ("Restored", [before, store, []], ["Quiet"], [original[1]]):
                return [*result, ["Restored", store]]
        return []


MODEL = RouteInput(change.MODEL.client, change.MODEL.cutoff)


def check_opening(at, attempt, source, item, writers):
    """An unclaimed Step freezes a prompt but grants no call."""
    match attempt:
        case [fields, _, ["AwaitAnswer", _, ["Context", _, ["Question", _, str(step)], _]]]:
            pass
        case _:
            raise ValueError("missing open question")
    assignment, recipe = model_encoding_worker.assignment(fields)
    start = model_clients_worker.check_assignment(*assignment, at)
    require(assignment[0] == past.A and start == [], "expected an open Ask")
    when = assignment[1] - model_clients.WINDOW
    require(item["delivery"][2] <= when, "Ask predates helper Start")
    context = ["Context", item["context"][1], ["Question", source, step],
               [["User", "query-send"], item["checkpoint"]]]
    number = item["number"] + 2
    check_receipt(dict(attempt=attempt),
                  dict(attempt=[fields, item["base"], ["AwaitAnswer", ["Number", number], context]]))
    writers.append(step)
    return dict(observed=at, number=number, source=source, step=step, asked=when, assignment=assignment, recipe=recipe)


def check_trail(trail, source, item, opening, writers, *, prior=None):
    limit = opening["asked"] if opening else item["observed"]
    if prior is not None:
        # The prior journal was already checked against this seal and
        # its writers registered. Only the Resume and Ask can be new.
        _, pending, events = prior
        require(bool(pending) == bool(trail), "input does not match the preceding job")
        require(not events or events[-1][2] <= limit, "input predates the recorded Pause")
    if trail == []:
        writers.append(source)
        return
    match trail:
        case [[_, _, "query-send"] as saved, [a, b, c, ["Pause", _, pause] as d, ["Hear", resumed, when], *end], []]:
            pass
        case _:
            raise ValueError("invalid input journal")
    journal = [["Number", item["number"] + 1], ["Buffered", saved, []], [a, b, c, d]]
    if prior is None:
        require(rest.check_rest(item, journal, writers) == source, "input differs from Buffer")
    else:
        check_receipt(dict(journal=journal, source=source), dict(journal=prior, source=saved[1]))
    require(type(when) is int and pause <= when <= limit, "invalid Resume height")
    check_receipt(dict(end=end), dict(end=[["Ask", opening["step"], limit]] if opening else []))
    writers.append(resumed)


def reject_routed_change(*args, **kwargs):
    raise ValueError("the restored tool cannot explain a new routed outcome")


def checked_input(at, facts, source, trail, attempt, extra, item, writers, *, prior=None):
    """Check the input immediately following the sealed Note and local Pause."""
    number = item["number"] + 2
    rows = [["User", "query-send"], item["checkpoint"]]
    if attempt == []:
        opening = None
        expected = ["State", ["Turn", ["Think"]], ["At", ["Number", number]], ["Past", rows], ["Ready"]]
    else:
        opening = check_opening(at, attempt, source, item, writers)
        expected = ["State", ["NoTurn"], ["At", ["Number", number + 1]], ["Past", rows], ["Model", ["Number", number]]]
    check_receipt(dict(facts=facts), dict(facts=expected))
    check_trail(trail, source, item, opening, writers, prior=prior)
    heard = dict(observed=at, number=number, source=source, checkpoint=item["checkpoint"], buffer=trail)
    if extra:
        match extra:
            case [["Restored", [_, str(writer), _, _, _] as store]] if not opening and not trail:
                revision, _, _, fallback, tasks = item["context"][1]
                require(fallback != [], "missing rollback target")
                check_receipt(dict(store=store), dict(store=[revision + 1, writer, fallback, [], tasks]))
                writers.append(writer)
                heard["restored"] = store
            case _:
                raise ValueError("unexpected change of tool at input")
    return heard, opening


def expand_opening(proof, heard, opening, attempt, chunk, last, capacity):
    proof["heard"] = heard
    if opening:
        # The sealed page already contains the User row of the preceding turn.
        full = [*attempt[2][2][:3], [["User", "query-send"], *chunk, *last["context"][3][1:]]]
        prompt = past.wire(full, (", ", ": "), capacity).decode("ascii")
        proof["asked"] = dict(opening, context=full, prompt=prompt)


def recover(run, batch, heights, *, capacity):
    """Retain the first input through later outcomes without promoting it to a grant."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteInput"])
    at = heights[-1][2]
    match view:
        case [facts, ["Request", str(source)], trail, attempt, seal, *extra]:
            pass
        case _:
            raise ValueError("missing input after Pause 46")
    item, fields, chunk, writers = sealed.checked_seal(run, reader, at, seal, position=20, max_head=20)
    writers.extend([item["event"], item["key"][0]])
    heard, opening = checked_input(at, facts, source, trail, attempt, extra, item, writers)
    check = reject_routed_change if "restored" in heard else change.checked_change
    proof = rest.follow(run, batch, heights, capacity, item, fields, seal, writers, check,
                        earliest_ask=None if opening else at, pinned_event=source, opening=opening)
    expand_opening(proof, heard, opening, attempt, chunk, proof["next"], capacity)
    return proof


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
