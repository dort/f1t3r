"""Separate guarded Spend copy. A released report can anchor a read of the previous pair."""
from functools import partial
from pathlib import Path

from . import check_replies, last_batch, model_fresh_release, model_spend_page
from .probe import require


class Supersede(model_spend_page.Paged):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "SpendPrior", '["SpendPrior", target]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "spendPrior!(facts, store, job, journal, index, target, height, *result)")
        prior = f'            ["{run}", ["SpendPast"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text()
        for old, new in (("spendPage, checkSpend,", "spendPage, spendPrior, checkSpend,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected guarded Spend installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if len(signal) != 2 or signal[0] != "SpendPrior":
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.prior(state, run, signal[1], height)
        if view is None:
            return None
        return "SpendPrior", state, ["Quiet"], [deploy, view]

    def prior(self, state, run, target, height):
        # Use the same archive and sealed sends for both lookups. A missing
        # private value suspends the peek without consuming either store.
        release = model_fresh_release.snapshot([*state[:6], state[7]], run, target, height, state[6])
        return self.with_prior(state, run, release, height)

    def with_prior(self, state, run, release, height):
        """Follow an already checked release without reading its report again."""
        if not release:
            return release
        match release:
            case [_, [pos, _, _], _, [step, start],
                  [_, ["ModelReport", [[_, _, [_, _, called], _], _, _], _, lost], _, _], _, _, _] \
                    if pos > 3 and called <= lost:
                pair = model_fresh_release.prior_delivery(
                    [*state[:6], state[7]], run, pos - 1, step, start, called, height, state[6], [],
                    partial(self.read_prior, state[8]))
                match pair:
                    case None:
                        return None
                    case [_, [old, _, _], _, _, _, _, _, ["Archived", _, _, [_, 2, 2, key, []], *_]] \
                            if old == pos - 2 and key == [step, start]:
                        return [release, pair]
        return []


MODEL = Supersede(model_spend_page.MODEL.client, model_spend_page.MODEL.cutoff)
