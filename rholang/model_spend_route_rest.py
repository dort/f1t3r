"""Rebuild two sealed turns without a saved observation of the local Step."""
from pathlib import Path

from . import (check_replies, gslt, last_batch, model_clients, model_fresh_release_worker,
               model_past, model_spend_audit as audit,
               model_spend_route_answer as answer, model_spend_route_next as following,
               model_spend_route_sealed as sealed, model_spend_route_step as step)
from .probe import require
from .protocol import check_receipt, run_id


class RouteRest(step.RouteStep):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteRest", '["RouteRest"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeRest!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteStep"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text()
        for old, new in (("routeHelper, routeStep,", "routeHelper, routeStep, routeRest,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteStep installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteRest"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_rest(state, run, height, deploy, preferred)
        if view is None:
            return None
        return "RouteRest", state, ["Quiet"], [deploy, view]

    def route_rest(self, state, run, height, deploy, preferred):
        facts, _, job, _, (count, key, _, debit), _, steps, trail = state[:8]
        match facts, steps:
            case (["State", ["Turn", ["Rest"]], counter,
                   ["Past", ["Add", ["Checkpoint", _, _, pause], ["Nil"]]], ["Ready"]], []):
                pass
            case _:
                return []
        view = self.route_sealed(state, run, count, height, deploy, preferred)
        if not view:
            return view
        (_, page), (_, _, _, (start, answered, _, ask, *_), (_, (_, _, (_, _, sent), (_, spent)))) = view
        number = ["Next", answered]
        if counter != ["At", ["Next", number]] or key != [ask, start] or debit != spent:
            return []
        rows = page[2]
        hold, owner = rows[1][2][2:]
        match job, trail:
            case [], []:
                events = []
            case [], [[old, _, _], [_, _, _, ["Pause", prior, _], _, ["Ask", _, _]], _] if old != hold and prior != pause:
                events = []
            case (["Buffered", saved, []], [[ref, event, "query-send"] as original,
                  [["Buffered", writer, a], ["Recorded", decision, b], ["Ask", _, c], ["Pause", author, d]] as events, []]) \
                    if (saved == original and ref == hold and event == writer and owner == decision
                        and author == pause and sent <= a <= b <= c <= d <= height):
                pass
            case _:
                return []
        before = ["State", ["Turn", ["Think"]], ["At", number], ["Past", rows], ["Ready"]]
        result = gslt.reduce("agent", before, ["Step"])
        rested = gslt.reduce("helper", result[1], ["Answer", number, ["Rests"]])
        if (result == ["Ask", ["State", ["NoTurn"], counter, ["Past", rows], ["Model", number]],
                       ["AskModel", number, rows], []]
                and rested == ["Pause", [*facts[:3], ["Past", page], ["Ready"]], ["Quiet"], []]):
            return [view, [number, job, events]]
        return []


MODEL = RouteRest(step.MODEL.client, step.MODEL.cutoff)


def check_rest(item, journal, writers):
    """Register only the two additional writers. Confirmation and Pause are already on the page."""
    require(isinstance(journal, list) and len(journal) == 3, "missing Rest journal")
    check_receipt(dict(number=journal[0]), dict(number=["Number", item["number"] + 1]))
    match journal:
        case [_, [], []]:
            return None
        case [_, ["Buffered", [ref, str(event), "query-send"], []],
              [["Buffered", writer, a], ["Recorded", owner, b], ["Ask", local, c], ["Pause", pause, d]]]:
            require(all(type(t) is int for t in (a, b, c, d))
                    and item["delivery"][2] <= a <= b <= c <= d <= item["observed"], "invalid Buffer chronology")
            check_receipt(dict(confirmed=[ref, owner], writer=writer, pause=pause),
                          dict(confirmed=item["delivery_status"][2:], writer=event, pause=item["checkpoint"][3]))
            writers.extend([event, local])
            return event
    raise ValueError("invalid Rest journal")


def recover(run, batch, heights, *, capacity):
    """A worker arriving at Rest may also recover the current Buffer journal."""
    return reconstruct(run, batch, heights, capacity, rest=True)


def recover_seal(run, batch, heights, *, capacity):
    """On the RouteStep installation the latest page alone identifies no local Step writer."""
    return reconstruct(run, batch, heights, capacity, rest=False)


def check_change(run, read, heights, item, view, writers, bound, **limits):
    """The RouteStep and RouteRest installations can check live outcomes through Step 48."""
    ref, name, changed, offer_bound = answer.later_outcome(run, read, heights, "RouteStep", writers)
    writers.append(ref)
    when = heights[-1][2]
    grant, outcome, repeated = changed
    check_receipt(dict(seal=repeated), dict(seal=[view[0], [when, 20, 21, *view[1][3:]]]))
    answer.check_outcome(run, ref, when, name, grant, outcome, item, writers, offer_bound, bound, **limits)


def reconstruct(run, batch, heights, capacity, *, rest, change=check_change):
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    read = model_past.verified_reader(batch, heights)
    reader, view = audit.checked_read(run, read, ["RouteRest"] if rest else ["RouteSealed", 20])
    at = heights[-1][2]
    if rest:
        require(isinstance(view, list) and len(view) == 2, "missing Rest evidence")
        view, journal = view
    item, fields, _, writers = sealed.checked_seal(run, reader, at, view, position=20, max_head=20 if rest else 21)
    writers.extend([item["event"], item["key"][0]])
    buffered = check_rest(item, journal, writers) if rest else None
    proof = follow(run, batch, heights, capacity, item, fields, view, writers, change,
                   earliest_ask=at if rest else None, pinned_event=buffered)
    if rest:
        proof["rest"] = dict(observed=at, number=46, job=journal[1], events=journal[2])
    return proof


def follow(run, batch, heights, capacity, item, fields, view, writers, change, *, min_head=None, max_head=21, **limits):
    """Rebuild from seal 20 under the constraints established by the first observation."""
    read = model_past.verified_reader(batch, heights)
    at = item["observed"]
    if change is None:
        # RouteResult already checked the outcome in its first reply.
        require(item["head"] == 21 and not limits, "missing first outcome at 21")
    # The preceding page is immutable. Its cursor, including the Pause
    # writer, must be the exact tail of the new page, even after an append.
    cursor = item["context"][3][-1]
    page, rows = audit.last_pause(run, read, cursor)
    ref, history = audit.checked_read(run, read, ["RouteHistory", 19])
    observed = heights[-1][2]
    current, assignment, chunk, earlier = sealed.checked_seal(run, ref, observed, [[cursor, rows], history],
                                                              max_head=max_head)
    # A private seal can describe a shorter prefix than the live
    # outcome already verified by the same first read.
    require(item["head"] <= current["head"] and (min_head is None or min_head <= current["head"]),
            "regressed sealed history")
    following.check_predecessor(current, item, item["base"], item["context"])
    check_receipt(dict(value=item["value"], prediction=item["prediction"]),
                  dict(value=current["value"], prediction=current["prediction"]))
    writers.extend([page, *earlier])

    pin = [20, *item["key"]]
    path = []
    if current["head"] == 20:
        command = ["ReleaseHistory", "Before", pin]
        ref, path = audit.checked_read(run, read, command, allow_empty=True)
        writers.append(ref)
    if path == []:
        # Head 20 alone bounds the next outcome. The first reader
        # separately establishes what was known about the next Ask.
        bound = at if item["head"] == 21 else heights[-1][2]
        lower = at if item["head"] == 20 else None
        if current["head"] == 20:
            lower = observed
        if change is not None:
            change(run, read, heights, item, view, writers, bound, earliest_outcome=lower, **limits)
        # Continue names the same immutable slot at 20. Its minimum
        # follows the last observed count even if another Note arrived.
        command = ["ReleaseHistory", "Continue", max(21, current["head"]), pin]
        ref, path = audit.checked_read(run, read, command)
        writers.append(ref)
    prior = following.checked_via(path, current, history[4])
    require(isinstance(prior, list) and len(prior) == 8, "missing release before the sealed Note")
    head = model_fresh_release_worker.page_count(command, prior[2])
    require(head <= max_head, "unexpected release head")
    proof = sealed.rebuild(run, batch, heights, capacity, current, assignment, writers, ref, prior,
                           head=head, max_head=max_head)
    return following.expand_next(run, proof, item, fields, item["recipe"], item["context"], chunk, capacity)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
