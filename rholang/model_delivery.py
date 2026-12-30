"""A separate flat ModelClaim copy. Check the private Note before taking either store."""
from pathlib import Path

from . import check_replies, model_allowance, model_claim, model_clients, model_transcript
from .probe import require


class Delivery(model_claim.Claims):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text()
        boundary = layer.index('            ["RUN_ID", ["Start", offer]]')
        check, route = layer[:boundary], layer[boundary:].replace("RUN_ID", run)
        first = source.index("  // Only the latest entry can pass")
        last = source.index("  // Entry peeked cell and archive", first)
        generic = f'            ["{run}", signal] => {{'
        for old, new in (
            ("saveModel, startDelivery,", "saveModel, checkDelivery,"),
            (source[first:last], check),
            (generic, route + generic),
            ('''                    ["helper", ["Start", _]] =>
                      startDelivery!(signal, *actual.toString(), facts, store, job, height, *result)
''', ""),
        ):
            require(source.count(old) == 1, f"unexpected delivery route near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal == ["Inspect"]:
            # The cell alone suffices, even in the missing-slot control.
            kind, _, effect, details = model_clients.transition(
                state[:4], actor, signal, deploy, run=run, height=height, preferred=preferred)
            return kind, state, effect, details
        if len(signal) == 2 and signal[0] == "Start":
            return delivery(state, state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)


def delivery(peek, current, actor, signal, deploy, *, run, height, preferred):
    """Offline interleaving. None means the private lookup never answered.

    Supply the two-store snapshot at the peek and the state available at
    the later consuming join. No public command accepts either snapshot.
    """
    _, store, job, _, index, slots = peek
    ignored = "Ignored", current, ["Quiet"], []
    if actor != "helper" or job[:1] != ["Offered"] or signal != ["Start", job[1]]:
        return ignored
    saved = []
    if store[3]:
        if len(store[3]) != 5 or store[3][3] != "Extend":
            return ignored
        if index[0] and index[0] not in slots:
            return None
        found = model_allowance.lookup(index, slots, [])
        match found:
            case [_, [step, ["ModelNote", [_, _, [_, start, _], _], _, _, [_, _, source, *_], _, _], [],
                      [["HTTP", "200", _, writer, _, _], [event, _, _, grant, _] as budget]]]:
                if not (index[1] == grant == [step, start] and writer == start
                        and event == source and budget == index[3]):
                    return ignored
            case _:
                return ignored
        saved = found[1][:3]
    # Use the original offer, Past and assignment checks without writing.
    kind, checked, effect, details = model_transcript.transition(
        [*peek[:4], saved], actor, signal, deploy, run=run, height=height, preferred=preferred)
    if kind != "Started" or current[:5] != peek[:5]:
        return ignored
    if saved:
        count, head, deliveries, debit = index
        index = [count, head, {**deliveries, saved[0]: checked[4][2]}, debit]
    return kind, [*checked[:4], index, current[5]], effect, details


if __name__ == "__main__":
    print(Delivery("clientA", 1019).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
