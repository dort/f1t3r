"""Planned retirement on the versioned MM2 refusal copy. No forced revocation."""
from pathlib import Path

from . import check_replies, model_claim_worker, model_clients, model_refusal
from .model_retirement import Retirement
from .probe import require


class Handover(Retirement):
    controller = model_refusal
    initial = staticmethod(model_refusal.initial)
    start_guard = 'signal == ["StartModel", n, input, ask, [store.nth(1), recipe]]'

    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text()
        layer = layer.replace("RETIRING", self.client).replace("CUTOFF", str(self.cutoff))
        for old, new in (
            ("reportModel, readAttempt,", "reportModel, confirmModel, readAttempt,"),
            ("  contract readAttempt(", layer + "\n  contract readAttempt("),
            ("readAttempt!(facts, store, job, decisions, *result)",
             "confirmModel!(actor, facts, store, job, decisions, height, *result)"),
        ):
            require(source.count(old) == 1, f"unexpected refusal controller near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        result = super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        match result:
            case "QueryAttempt", _, effect, [_, _, [[_, _, claim, _] as fields, base, wait]]:
                retiring = claim[:1] == [self.client] or (not claim and actor == self.client)
                if retiring and height >= self.cutoff:
                    marker = ["Retired", self.client, self.cutoff]
                    details = [deploy, height, [[*fields, marker], base, wait]]
                    return "QueryAttempt", state, effect, details
        return result

    def unreported(self, receipt, run, read, client):
        """Audit a retired claim. Never give this projection to the live sender."""
        match receipt:
            case {"details": [ref, height, [[priority, through, [holder, _, at] as claim, recipe,
                                            ["Retired", role, boundary]], base, wait]]}:
                require(role == holder == self.client and type(boundary) is int and boundary == self.cutoff
                        and type(at) is int and type(height) is int and at < boundary <= height,
                        "inconsistent retirement")
                original = [[priority, through, claim, recipe], base, wait]
                proof = model_claim_worker.recover(dict(receipt, details=[ref, height, original]), run, read, client)
                return dict(proof, retirement=boundary, status="Unreported")
        raise ValueError("missing retired claim")


if __name__ == "__main__":
    print(Handover("clientA", 1019).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
