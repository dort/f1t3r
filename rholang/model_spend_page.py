"""Separate Spend copy. Stop a cold client when the next page sees a different or spent Ask."""
from copy import deepcopy
from pathlib import Path

from . import check_replies, last_batch, model_release_spend as spend, model_release_spend_worker as worker
from .probe import require
from .protocol import check_receipt


class Paged(spend.Spend):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text()
        route = last_batch.reader_route(
            run, "SpendPage", '["SpendPage", pin, page]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "spendPage!(facts, store, job, journal, index, pin, page, height, *result)")
        prior = f'            ["{run}", ["SpendPast"]] =>'
        for old, new in (("spendPast, checkSpend,", "spendPast, spendPage, checkSpend,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected Spend installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        match signal:
            case ["SpendPage", pin, page]:
                if actor != "runner":
                    return "Ignored", state, ["Quiet"], []
            case _:
                return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        facts, store, job = state[:3]
        match facts[4], job:
            case (["Model", number], ["ModelJob", ["Question", event, step], "clientA", _, [], recipe]) \
                    if pin == [number, event, step, [store[1], recipe]]:
                pass
            case _:
                return "SpendPage", state, ["Quiet"], [deploy, []]
        match page:
            case ["RepairPage", _, _] | ["PastPair" | "PastPage", _]:
                result = super().transition(state, actor, page, deploy, run=run, height=height, preferred=preferred)
                if result is None:
                    return None
                value = result[3][1]
            case _:
                value = []
        return "SpendPage", state, ["Quiet"], [deploy, [number, step, *value]]


MODEL = Paged(spend.MODEL.client, spend.MODEL.cutoff)


class EmptyPage(ValueError):
    """An explicit empty reply. It supplies no evidence of who won."""


def guard_pages(before, batch):
    """Bind every page response to the original unclaimed Ask."""
    match before:
        case {"run": run, "receipt": {"details": [_, _, [[_, _, [], recipe], _, ["AwaitAnswer", number,
              ["Context", [_, repair, *_], ["Question", event, step], _]]]]}}:
            pin = [number, event, step, [repair, recipe]]
        case _:
            raise ValueError("missing unclaimed Ask")

    def guarded(commands):
        (actor, page), = commands
        require(actor == "runner", "expected runner")
        if page[0] in ("SpendPast", "ModelHistory", "ReleaseHistory"):
            return batch(commands)
        require(page[0] in ("RepairPage", "PastPair", "PastPage"), "unexpected cold lookup")
        (reply, writer), = batch([(actor, ["SpendPage", deepcopy(pin), deepcopy(page)])])
        match reply:
            case {"height": at, "details": [_, []]} if type(at) is int:
                check_receipt(reply, dict(run=run, kind="SpendPage", height=at, effect=["Quiet"],
                                          details=[writer, []]))
                raise EmptyPage("missing page for the open Ask")
            case {"height": at, "details": [_, [_, _, *value]]} if value:
                check_receipt(reply, dict(run=run, kind="SpendPage", height=at, effect=["Quiet"],
                                          details=[writer, [number, step, *value]]))
            case _:
                raise ValueError("missing page for the open Ask")
        # The original reader still checks height, writer, page contents and linkage.
        return [(dict(reply, kind=page[0], details=[writer, value]), writer)]

    return guarded


def live_start(before, batch, *, capacity, fresh):
    """Keep both original initial checks and guard the remaining reads."""
    before = deepcopy(before)
    route = worker.fresh_start if fresh else worker.live_start
    yield from route(before, guard_pages(before, batch), capacity=capacity)
