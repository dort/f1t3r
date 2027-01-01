"""First observation after a helper claimed the Note or the owner released NoReply."""
from pathlib import Path

from . import check_replies, last_batch, model_clients, model_spend_route_outcome as outcome
from .probe import require


class RouteAfter(outcome.RouteOutcome):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteAfter", '["RouteAfter"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeAfter!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteOutcome"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text()
        for old, new in (("routeOutcome, outcomePrefix,", "routeOutcome, outcomePrefix, routeAfter,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected route outcome installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteAfter"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_after(state, run, height, deploy, preferred)
        if view is None:
            return None
        return "RouteAfter", state, ["Quiet"], [deploy, view]

    def route_after(self, state, run, height, deploy, preferred):
        facts, store, job, decisions, index = state[:5]
        send = index[2].get("Send")
        match job, index, send:
            case ["Started", offer, winner], [count, [step, start], records, debit], ["helper", sender, claimed]:
                if sender != winner or claimed > height or start in records:
                    return []
                projected = [count, [step, start], dict(records, Send=[]), debit]
                before = [facts, store, ["Offered", offer], decisions, projected, *state[5:]]
                view = self.route_outcome(before, run, height, deploy, preferred)
                if not view:
                    return view
                saved, (at, position, (previous, (ask, record, _, body)), adopted, _), *history = view
                if record[6] > claimed:
                    return []
                return [saved, [at, position, [previous, [ask, record, send, body]], adopted, job], *history]
            case ["Released", *_], _, []:
                view = self.route_decision(state, run, height)
                if not view:
                    return view
                match view[2][0]:
                    case [at, _, count, previous, [_, ["ModelReport", frozen, _, _], [], _] as entry,
                          decision, late, ["Released"]]:
                        head = [at, count, [previous, entry], ["Released", decision, late]]
                        return self.outcome_prefix(state, run, height, deploy, preferred, head, frozen)
        return []


MODEL = RouteAfter(outcome.MODEL.client, outcome.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Recover the three original requests. A helper grant gives no evidence of receipt."""
    return outcome.recover_at(run, batch, heights, capacity, "RouteAfter")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
