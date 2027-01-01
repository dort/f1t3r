"""Observe a routed delivery and its exact model answer before the next Step."""
from pathlib import Path

from . import check_replies, last_batch, model_clients, model_spend_route_answer as answer
from .probe import require


class RouteHelper(answer.RouteAnswer):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteHelper", '["RouteHelper"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeHelper!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteAnswer"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text()
        for old, new in (("routeNext, routeAnswer,", "routeNext, routeAnswer, routeHelper,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteAnswer installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteHelper"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_helper(state, run, height, deploy, preferred)
        if view is None:
            return None
        return "RouteHelper", state, ["Quiet"], [deploy, view]

    def route_helper(self, state, run, height, deploy, preferred):
        observed = super().transition(state, "runner", ["DeliveryStatus", []], deploy,
                                      run=run, height=height, preferred=preferred)
        if observed is None:
            return None
        match observed[3][1]:
            case [_, [], count, previous, [_, ["ModelNote", _, _, _, offer, _, noted],
                  ["helper", winner, sent], _] as entry, phase] if type(sent) is int and noted <= sent <= height:
                pass
            case _:
                return []
        facts, store, job, journal, index = state[:5]
        match phase, job:
            case (["Started", _], ["Started", _, _]) | (["Held", _, _], ["Held", _, _, _] | ["Buffered", _, _]):
                before = facts
            case ["OwnerConfirmed", _, hold, _], _:
                try:
                    saved = state[8][offer[6], winner]
                except KeyError:
                    return None
                if job != []:
                    match job:
                        case ["Buffered", [ref, _, "query-send"], []] if ref == hold:
                            pass
                        case _:
                            return []
                match facts:
                    case ["State", turn, counter, ["Past", ["Add", row, tail]], mode] if row == saved:
                        before = ["State", turn, counter, ["Past", tail], mode]
                    case _:
                        return []
            case _:
                return []
        projected = [count, index[1], dict(index[2], Send=[]), index[3]]
        replay = [before, store, ["Offered", offer], journal, projected, *state[5:]]
        checked = self.route_answer(replay, run, height, deploy, preferred)
        if not checked:
            return checked
        grant, (at, position, _, adopted, _), sealed = checked
        return [grant, [at, position, [previous, entry], adopted, phase], sealed]


MODEL = RouteHelper(answer.MODEL.client, answer.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """A confirmation is the owner's statement. Only a separate log can show arrival."""
    return answer.recover_at(run, batch, heights, capacity, "RouteHelper")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
