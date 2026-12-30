"""Check two adjacent MM2 answers against one archive peek on a separate Past copy."""
from pathlib import Path

from . import (check_replies, last_batch, model_allowance, model_clients, model_flat, model_past,
               model_past_worker, model_release_race, model_serial)
from .probe import require


class PastPair(model_past.Past):
    def install(self, run, keys, *, preferred):
        require(preferred == "clientA" and self.client == preferred, "expected the serial Past fixture")
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text().replace("WINDOW", str(model_clients.WINDOW))
        route = last_batch.reader_route(run, "PastPair", '["PastPair", target]', "@index <<- archive",
                                        "pastPair!(index, target, height, *result)")
        history = f'            ["{run}", ["ModelHistory", target]] =>'
        for old, new in (
            ("sealPast, readPage,", "sealPast, readPage, pastPair,"),
            ("  contract entry(", layer + "\n  contract entry("),
            (history, route + history),
        ):
            require(source.count(old) == 1, f"unexpected Past controller near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if len(signal) != 2 or signal[0] != "PastPair":
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.snapshot(state, run, signal[1], height)
        if view is None:
            return None
        return "PastPair", state, ["Quiet"], [deploy, view]

    def snapshot(self, state, run, target, height):
        index, slots = state[4:6]
        count, head = index[:2]
        match target:
            case []:
                position, key = count, head
            case [int(position), str(step), str(start)] if type(position) is int:
                key = [step, start]
            case _:
                return []
        if not 3 < position <= count:
            return []
        try:
            current = model_allowance.lookup(index, slots, target)
        except KeyError:
            return None
        newer = ordinary(current, key)
        if not newer or newer[0] != position - 2:
            return []
        pin = [position - 1, *current[0]]
        prior = self.read_prior(state[-2], state, run, pin, height)
        if not prior:
            return prior
        older = ordinary(prior[3:5], current[0])
        if older:
            page, total, n, event, base, store, through, _ = newer
            previous, rows, number, source, origin, original, _, sent = older
            if (page == previous + 1 and total == rows + 4 and n == number + 2 and source != event
                    and base == origin and store == original and sent <= through - model_clients.WINDOW):
                return [height, target, count, current, prior]
        return []


def ordinary(slot, key):
    """Read only the short frozen prefix. Do not expand a checkpoint for this lookup."""
    match model_flat.pack(slot):
        case [[_, _], [step, ["ModelNote", ["clientA", through, ["clientA", start, _], _], base,
              ["Context", store, ["Question", event, ask],
               [["User", "query-send"], ["Checkpoint", page, total, _]]],
              ["send.0", "fixture", source, question, ["Number", n], repair, _, _], [], _],
              ["helper", _, sent], [["HTTP", "200", _, writer, _, _], debit]]]:
            if (key == [step, start] and step == question == ask and event == source and
                    repair == store[1] and start == writer and debit == [event, 1, 2, key, []]):
                return page, total, n, event, base, store, through, sent
    return None


MODEL = PastPair("clientA", model_past.MODEL.cutoff)
READS = (*model_past.READS, "PastPair")


def fixture(run, keys):
    patterns = (*model_past.PATTERNS, '["PastPair", target]')
    return model_serial.fixture(run, keys, model_release_race.MODEL, patterns, install=MODEL.install)


def exercise(run, seed, batch):
    # Compare every receipt with the table built from the submitted commands,
    # including the two immutable slots and the private confirmation.
    script = model_serial.Script(run, [*seed, {}, {}], batch, MODEL, READS)

    def verified(commands):
        (slot, signal), = commands
        actor = model_serial.A if slot == "runner" and signal[0] not in READS else slot
        (reply, writer), = batch(commands)
        script.verify(actor, signal, reply, writer)
        return [(reply, writer)]

    result, _, _ = model_past.turns(run, seed, verified)
    separate = model_past_worker.cold_notes(run, verified, result["heights"], capacity=65536)
    joined = model_past_worker.cold_notes(run, verified, result["heights"], capacity=65536, joined=True)
    require(separate == joined and [proof["position"] for proof in joined] == [9, 8],
            "different recovered Notes")
    return dict(result, grants=[proof["key"] for proof in joined],
                request_bytes=[len(bytes.fromhex(proof["request_body"])) for proof in joined])
