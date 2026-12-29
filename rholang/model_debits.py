"""Two Starts on one input across planned retirement. Synthetic signers only."""
from . import model_clients, model_counted
from .model_allowance import Allowance
from .model_handover import Handover
from .probe import require


class Debits(Handover):
    controller = Allowance(2)
    initial = staticmethod(controller.initial)
    indexed_read = True

    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        # The archive still contains the winning debit while writeNote
        # holds it. Save that snapshot BEFORE summarize adds this report.
        # Only ModelHistory exposes it. The live read still gets the
        # balance AFTER the report from its joint peek of cell and archive.
        for old, new in (
            ("@[*notes, pair]!([key, index.nth(1), record, body])",
             "@[*notes, pair]!([key, index.nth(1), record, [body, index.nth(3)]])"),
            ("[previous, [ref, record, delivery, body]] => { if (ref == step)",
             "[previous, [ref, record, delivery, [body, _]]] => { if (ref == step)"),
            ("for (@entry <- found) { out!([job, entry, index.nth(0), index.nth(3)]) }",
             """for (@entry <- found) {
            match entry {
              [previous, [step, record, delivery, [body, _]]] =>
                out!([job, [previous, [step, record, delivery, body]], index.nth(0), index.nth(3)])
              _ => out!([])
            }
          }"""),
        ):
            require(source.count(old) == 1, f"unexpected allowance controller near {old}")
            source = source.replace(old, new)
        return model_counted.specialize(source)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        kind, after, effect, details = super().transition(
            state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        count = after[4][0]
        if count != state[4][0]:
            # The allowance table has allocated a new slot. Do not rewrite
            # any older entry or take the updated summary from the outcome.
            *prefix, body = after[5][count]
            after[5][count] = [*prefix, [body, state[4][3]]]
        elif kind == "QueryAttempt" and state[2][:1] == ["Reported"]:
            job, (previous, entry), position, budget = details[2]
            details[2] = [job, [previous, [*entry[:3], entry[3][0]]], position, budget]
        elif kind == "ModelTranscript" and details[1]:
            details[1][-1] = details[1][-1][0]
        return kind, after, effect, details


if __name__ == "__main__":
    print(Debits("clientA", 1019).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
