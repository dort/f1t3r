"""Close a retired grant under one receive, with or without a prior NoReply."""
from pathlib import Path

from . import check_replies, model_clients
from .model_retired import RetiringHolder
from .probe import require


class CloseRetired(RetiringHolder):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text()
        layer = layer.replace("RETIRING", self.client).replace("CUTOFF", str(self.cutoff))
        for old, new in (
            ("resolveStep, govern,", "resolveStep, retireStep, govern,"),
            ("  contract govern(", layer + "\n  contract retireStep("),
            # The closed branch also accepts the longer decision with
            # its observation. The original and report stay immutable.
            ("\n        [_, closed, _], []],", "\n        [_, closed, _ ...fields], []],"),
        ):
            require(source.count(old) == 1, f"unexpected retirement controller near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        result = super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "owner" or height < self.cutoff or signal[:1] != ["CloseRetired"]:
            return result
        facts, store, job, decisions, saved = state
        original, report = job, []
        if job[:1] == ["ModelReport"]:
            _, original, report = job
            if report[2] != ["NoReply"] or height < report[1]:
                return result
        match original, facts[4]:
            case ["ModelJob", ["Question", event, step], _, _, [client, start, at]], ["Model", n]:
                if (client == self.client and at < self.cutoff
                        and signal == ["CloseRetired", n, event, step, store[1], start, client]):
                    decision = [deploy, height, signal, report]
                    after = [facts, store, ["RetiredClosed", original, decision, []], decisions, saved]
                    return "Superseded", after, ["Quiet"], decision
        return result


if __name__ == "__main__":
    print(CloseRetired("clientA", 1017).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
