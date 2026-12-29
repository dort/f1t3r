"""Compare ending a reservation with its holder against keeping the original window."""
from pathlib import Path
from textwrap import indent

from . import check_replies, model_clients
from .model_debits import Debits
from .probe import require


class Preference(Debits):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text()
        layer = layer.replace("RETIRING", self.client).replace("CUTOFF", str(self.cutoff))
        # Use the same projection at Ask, the public read and the execution
        # of Start. A refusal must still return the original, untouched job.
        start = source.index('            if ((actor == "clientA" or actor == "clientB") and')
        end = source.index('\n          }', start)
        guard = source[start:end]
        require(guard.count("preferred") == 3 and "reserveModel!" in guard, "unexpected Start")
        checked = indent(guard.replace("preferred", "available.nth(2)"), "    ")
        for old, new in (
            ("freezeRequest, queryAttempt,", "availableJob, freezeRequest, queryAttempt,"),
            ("  contract freezeRequest(", layer + "\n  contract freezeRequest("),
            ("new frozen in {\n                    freezeRequest!(waiting, height, *frozen)",
             """new frozen, scheduled in {
                    freezeRequest!(waiting, height, *scheduled) |
                    for (@question <- scheduled) { availableJob!(question, height, *frozen) }"""),
            ("readAttempt!(facts, store, job, decisions, index, *found)",
             """new selected in {
        availableJob!(job, height, *selected) |
        for (@active <- selected) { readAttempt!(facts, store, active, decisions, index, *found) }
      }"""),
            (guard, """            new selected in {
              availableJob!(job, height, *selected) |
              for (@available <- selected) {
""" + checked + """
              }
            }"""),
        ):
            require(source.count(old) == 1, f"unexpected debit controller near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        current = state
        job = state[2]
        if height >= self.cutoff:
            if preferred == self.client:
                preferred = "Either"
            if (job[:1] == ["ModelJob"] and not job[4] and job[2] == self.client
                    and job[3] >= self.cutoff and signal[:1] in (["StartModel"], ["QueryAttempt"])):
                current = [*state[:2], [*job[:2], "Either", *job[3:]], *state[3:]]
        kind, after, effect, details = super().transition(
            current, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if current is not state and kind != "ModelStarted":
            after = state
        return kind, after, effect, details


if __name__ == "__main__":
    print(Preference("clientA", 1019).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
