"""Separate Spend copy. Find both spent attempts while the successor is unresolved."""
from pathlib import Path

from . import check_replies, last_batch, model_allowance, model_spend_supersede as supersede, pending_query
from .probe import require


class Interrupted(supersede.Supersede):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "SpendInterrupted", '["SpendInterrupted"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "spendInterrupted!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["SpendPrior", target]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text()
        for old, new in (("spendPrior, checkSpend,", "spendPrior, spendInterrupted, checkSpend,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected SpendPrior installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["SpendInterrupted"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.interrupted(state, run, height)
        if view is None:
            return None
        return "SpendInterrupted", state, ["Quiet"], [deploy, view]

    def interrupted(self, state, run, height):
        facts, store, job, decisions, index, slots = state[:6]
        count, key, _, debit = index
        match job:
            case ["ModelJob", ["Question", event, step] as question, _, _, [_, start, _], _] \
                    if len(key) == 2 and debit == [event, 2, 2, [step, start], []]:
                opened = pending_query.read([facts, store, question, decisions])
                if len(opened) != 2:
                    return []
                target, base = [count, *key], opened[0]
            case ["Reported", event, step, start, _, _, ["NoReply"], _, _] \
                    if key == [step, start] and debit == [event, 2, 2, key, []]:
                try:
                    head = model_allowance.lookup(index, slots, [])
                except KeyError:
                    return None
                match head:
                    case [[old, first], [_, ["ModelReport", [_, base, _], _, _], [], [["NoReply"], _]]]:
                        target = [count - 1, old, first]
                    case _:
                        return []
            case _:
                return []
        pair = self.prior(state, run, target, height)
        match pair:
            case None:
                return None
            case [[_, _, _, _, [_, ["ModelReport", [_, origin, _], _, _], _, _], _, _, _], _] if origin == base:
                return pair
        return []


MODEL = Interrupted(supersede.MODEL.client, supersede.MODEL.cutoff)
