"""A fixed end to one model role's eligibility for new Starts on the outage copy."""
from dataclasses import dataclass

from . import check_replies, model_clients, model_outage
from .probe import require


@dataclass(frozen=True)
class Retirement:
    """Fixture inputs at installation. No credential or runtime role changes."""

    client: str
    cutoff: int
    controller = model_outage
    start_guard = 'signal == ["StartModel", n, input, ask, store.nth(1)]'

    def __post_init__(self):
        require(self.client in model_clients.CLIENTS, "unknown retiring role")
        require(type(self.cutoff) is int and 0 <= self.cutoff < 2**63, "invalid retirement height")

    def install(self, run, keys, *, preferred):
        source = self.controller.install(run, keys, preferred=preferred)
        # Only the unclaimed ModelJob can issue a Start. Test eligibility
        # under the cell at execution, including when a proposal was carried.
        signal = self.start_guard
        require(source.count(signal) == 1, "unexpected Start guard")
        guard = f'(actor != "{self.client}" or height < {self.cutoff}) and'
        source = source.replace(signal, guard + "\n                " + signal)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        # Compare with the unchanged reference. Only new grants can differ.
        result = self.controller.transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if result[0] == "ModelStarted" and actor == self.client and height >= self.cutoff:
            return "Ignored", state, ["Quiet"], []
        return result


if __name__ == "__main__":
    print(Retirement("clientA", 1017).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
