"""Separate Spend copy. Recheck the released head and live successor after the page walk."""
from pathlib import Path

from . import check_replies, last_batch, model_fresh_release, model_spend_interrupted as interrupted, pending_query
from .probe import require


class Recheck(interrupted.Interrupted):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "SpendRecheck", '["SpendRecheck"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "spendRecheck!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["SpendInterrupted"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text()
        for old, new in (("spendInterrupted, checkSpend,", "spendInterrupted, spendRecheck, checkSpend,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected SpendInterrupted installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["SpendRecheck"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = recheck(state, run, height)
        if view is None:
            return None
        return "SpendRecheck", state, ["Quiet"], [deploy, view]


def recheck(state, run, height):
    facts, store, job, decisions, index = state[:5]
    match job, index:
        case (["ModelJob", ["Question", event, step] as question, _, _, [_, start, _], _],
              [count, [old, first], _, debit]) if (step != old and start != first
                                                   and debit == [event, 2, 2, [step, start], []]):
            pass
        case _:
            return []
    # Both reads have to return, even if the adoption has disappeared.
    opened = pending_query.read([facts, store, question, decisions])
    release = model_fresh_release.snapshot([*state[:6], state[7]], run, [count, old, first], height, state[6])
    if release is None:
        return None
    match opened, release:
        case ([base, _], [_, _, _, _, [_, ["ModelReport", [_, origin, _], _, _], _, _],
                         _, _, ["Ask", _, _, _]]) if base == origin:
            return release
    return []


MODEL = Recheck(interrupted.MODEL.client, interrupted.MODEL.cutoff)
