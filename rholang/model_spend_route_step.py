"""Bind a local Step to the exact routed answer while the delivery is still in Past."""
from pathlib import Path

from . import (check_replies, gslt, last_batch, model_clients, model_past, model_spend_audit as audit,
               model_spend_route_answer as answer, model_spend_route_helper as helper)
from .probe import require
from .protocol import run_id


class RouteStep(helper.RouteHelper):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteStep", '["RouteStep"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeStep!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteHelper"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text()
        for old, new in (("routeAnswer, routeHelper,", "routeAnswer, routeHelper, routeStep,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteHelper installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteStep"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_step(state, run, height, deploy, preferred)
        if view is None:
            return None
        return "RouteStep", state, ["Quiet"], [deploy, view]

    def route_step(self, state, run, height, deploy, preferred):
        facts, _, job = state[:3]
        match facts:
            case ["State", ["NoTurn"], _, ["Past", rows], ["Model", number]]:
                before = ["State", ["Turn", ["Think"]], ["At", number], ["Past", rows], ["Ready"]]
            case _:
                return []
        match job, state[6], state[7]:
            case [], [[hold, a], [owner, b], [step, c]], _:
                events = [["Held", hold, a], ["Recorded", owner, b], ["Ask", step, c]]
            case ["Buffered", saved, []], [], [ref, events, []] if saved == ref:
                pass
            case _:
                return []
        match events:
            case [[kind, writer, first], ["Recorded", decision, confirmed], ["Ask", _, asked]]:
                pass
            case _:
                return []
        result = gslt.reduce("agent", before, ["Step"])
        view = self.route_helper([before, *state[1:]], run, height, deploy, preferred)
        if not view:
            return view
        match view:
            case [_, [_, _, [_, [_, _, ["helper", _, sent], _]], _, ["OwnerConfirmed", _, hold, owner]], _]:
                if (result == ["Ask", facts, ["AskModel", number, rows], []]
                        and ((kind == "Held" and job == [] and writer == hold)
                             or (kind == "Buffered" and job == ["Buffered", [hold, writer, "query-send"], []]))
                        and decision == owner and sent <= first <= confirmed <= asked <= height):
                    return [*view, [number, job, events]]
        return []


MODEL = RouteStep(helper.MODEL.client, helper.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Only the first observation can supply the local Ask writer, even if Pause wins next."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    read = model_past.verified_reader(batch, heights)
    reader, view = audit.checked_read(run, read, ["RouteStep"])
    at = heights[-1][2]
    match view:
        case [_, [_, _, [_, [_, _, ["helper", _, sent], _]], _, ["OwnerConfirmed", _, hold, owner]], _,
              [["Number", 46], job, [[kind, str(writer), a], ["Recorded", decision, b], ["Ask", str(step), c]]]]:
            require(all(type(h) is int for h in (sent, a, b, c)) and sent <= a <= b <= c <= at
                    and owner == decision, "inconsistent local Step chronology")
        case _:
            raise ValueError("missing local Step after confirmation")
    queued = None
    if kind == "Buffered" and job == ["Buffered", [hold, writer, "query-send"], []]:
        queued = writer
    else:
        require(kind == "Held" and job == [] and writer == hold, "inconsistent local Step input")
    proof = answer.rebuild_answer(run, batch, heights, capacity, reader, view[:3], helper=True,
                                  local_step=step, queued=queued)
    return dict(proof, local=dict(number=46, observed=at, job=job, events=view[3][2]))


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
