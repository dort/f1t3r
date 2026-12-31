"""Separate Spend copy. Recover a Note or NoReply with neither verdict nor saved key."""
from pathlib import Path

from . import check_replies, last_batch, model_allowance, model_spend_recheck as recheck
from .probe import require


class Outcome(recheck.Recheck):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "SpendOutcome", '["SpendOutcome"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "spendOutcome!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["SpendRecheck"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text()
        for old, new in (("spendRecheck, checkSpend,", "spendRecheck, spendOutcome, checkSpend,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected SpendRecheck installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["SpendOutcome"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.outcome(state, run, height)
        if view is None:
            return None
        return "SpendOutcome", state, ["Quiet"], [deploy, view]

    def outcome(self, state, run, height):
        index, slots = state[4:6]
        match index:
            case [count, [step, start], _, [_, 2, 2, grant, []]] if count > 4 and grant == [step, start]:
                pass
            case _:
                return []
        try:
            head = model_allowance.lookup(index, slots, [])
        except KeyError:
            return None
        match head:
            case [[old, first], [_, _, _, [_, debit]]] if old != step and first != start and debit == index[3]:
                pair = self.prior(state, run, [count - 1, old, first], height)
                match pair:
                    case None:
                        return None
                    case [[_, _, _, _, _, _, _, ["Noted" | "Reported", ask, [_, _, [_, winner, _], _],
                           spent, *_]], _] if grant == [ask, winner] and spent == debit:
                        return pair
        return []


MODEL = Outcome(recheck.MODEL.client, recheck.MODEL.cutoff)
