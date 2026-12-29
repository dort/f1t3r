"""Check a planned retirement at confirmation and preserve an unreported grant."""
from pathlib import Path

from . import check_replies, model_clients, model_resolution
from .model_retirement import Retirement
from .probe import require


class RetiringHolder(Retirement):
    controller = model_resolution

    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text()
        layer = layer.replace("RETIRING", self.client).replace("CUTOFF", str(self.cutoff))
        for old, new in (
            ("resolution, govern,", "resolution, confirmModel, resolveStep, govern,"),
            ("  contract govern(", layer + "\n  contract resolveStep("),
            ("queryAttempt!(facts, store, job, decisions, *result)",
             "confirmModel!(facts, store, job, decisions, height, *result)"),
        ):
            require(source.count(old) == 1, "unexpected resolution installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        facts, store, job, decisions, saved = state
        closed = job[:1] == ["RetiredClosed"]
        original, decision, late = job[1:] if closed else (job, [], [])
        # Only the public confirmation projects the original from a closure.
        if signal == ["QueryAttempt"]:
            before = [facts, store, original, decisions, saved]
            kind, _, effect, details = super().transition(
                before, actor, signal, deploy, run=run, height=height, preferred=preferred)
            match details:
                case [_, _, [[_, _, [holder, _, _]] as assignment, base, wait]]:
                    if holder == self.client and height >= self.cutoff:
                        marker = ["Retired", self.cutoff, decision, late]
                        details = [deploy, height, [[*assignment, marker], base, wait]]
            return kind, state, effect, details

        result = super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        match original, facts[4]:
            case ["ModelJob", question, _, _, [holder, start, _]], ["Model", n]:
                if holder != self.client or height < self.cutoff:
                    return result
            case _:
                return result
        refs = [n, *question[1:], store[1], start]
        if not closed:
            if actor == "owner" and signal == ["SupersedeModel", *refs, ["Retired", holder], "owner"]:
                decision = [deploy, height, signal]
                after = [facts, store, ["RetiredClosed", original, decision, []], decisions, saved]
                return "Superseded", after, ["Quiet"], decision
            return result
        if (actor == holder and not late and height >= decision[1]
                and signal == ["AnswerModel", *refs, ["Wants", "open_tasks"]]):
            evidence = [deploy, height, actor, signal]
            after = [facts, store, [*job[:3], evidence], decisions, saved]
            return "LateAnswer", after, ["Quiet"], evidence
        if result[0] in ("Observed", "Decision", "ModelTranscript", "ModelResolution", "Recalled"):
            return result
        return "Ignored", state, ["Quiet"], []


if __name__ == "__main__":
    print(RetiringHolder("clientA", 1017).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
