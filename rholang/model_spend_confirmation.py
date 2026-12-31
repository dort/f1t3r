"""Separate Spend copy. A runner can compare the previous confirmation after a fresh Start."""
from pathlib import Path

from . import (check_replies, last_batch, model_allowance, model_claim, model_flat,
               model_release_spend as spend)
from .probe import require


class Confirmed(spend.Spend):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text().replace("RUN_ID", run)
        route = last_batch.reader_route(
            run, "SpendConfirmation", '["SpendConfirmation"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "spendConfirmation!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["SpendPast"]] =>'
        for old, new in (("spendPast, checkSpend,", "spendPast, spendConfirmation, checkSpend,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected Spend installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["SpendConfirmation"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        try:
            view = confirmation(state, run, height)
        except KeyError:
            return None  # An allocated private address has no value.
        return "SpendConfirmation", state, ["Quiet"], [deploy, view]


def confirmation(state, run, height):
    _, store, job, _, index, slots, _, _, confirmations, _ = state
    match job, index:
        case (["ModelJob", ["Question", event, step], "clientA", _, [_, start, _], _],
              [head, [old, first], _, debit]) if (head > 5 and old != step and first != start
                                                  and debit == [event, 1, 2, [step, start], []]):
            pass
        case _:
            return []
    claim = model_claim.snapshot(state[:6], step, height)
    slot = model_allowance.lookup(index, slots, [])
    match model_flat.pack(claim), model_flat.pack(slot):
        case (["Unreported", _, _, _, _, [_, base, ["AwaitAnswer", ["Number", n],
               ["Context", [4, _, _, _, _], _, [["User", "query-send"], ["Checkpoint", page, _, _]]]]]],
              [_, [ask, ["ModelNote", [_, _, [_, won, _], _], origin, ["Context", original, _, _],
               ["send.0", "fixture", source, ref, ["Number", answered], _, note, _] as offer, _, _],
               ["helper", winner, _], [_, spent]]]):
            if (n == page + head + 10 == answered + 2 and event != source and old == ask == ref
                    and first == won and origin == base and original == model_flat.pack(store)
                    and spent == [source, 2, 2, [old, first], []]):
                match model_flat.pack(confirmations[note, winner]):
                    case ["Did", "send.0", ["OwnerConfirmed", accepted, hold, owner]]:
                        if accepted == ["Accepted", run, offer, winner]:
                            return [claim, slot, ["OwnerConfirmed", winner, hold, owner]]
    return []


MODEL = Confirmed(spend.MODEL.client, spend.MODEL.cutoff)
