"""Check two adjacent MM2 answers against one archive peek on a separate Past copy."""
import json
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
        newer = self.ordinary(current, key, height)
        if not newer or newer[0] != position - 2:
            return []
        pin = [position - 1, *current[0]]
        prior = self.read_prior(state[-2], state, run, pin, height)
        if not prior:
            return prior
        older = self.ordinary(prior[3:5], current[0], height)
        if older:
            page, total, n, event, base, store, through, _ = newer
            previous, rows, number, source, origin, original, _, sent = older
            if (page == previous + 1 and total == rows + 4 and n == number + 2 and source != event
                    and base == origin and store == original and sent <= through - model_clients.WINDOW):
                return [height, target, count, current, prior]
        return []

    @staticmethod
    def valid_grant(client, through, started, noted, height, *, sent=None):
        # The four-slot comparison installs only A.
        return client == "clientA"

    def ordinary(self, slot, key, height):
        """Read only the short frozen prefix. Do not expand a checkpoint for this lookup."""
        match model_flat.pack(slot):
            case [[_, _], [step, ["ModelNote", ["clientA", through, [client, start, started], _], base,
                  ["Context", store, ["Question", event, ask],
                   [["User", "query-send"], ["Checkpoint", page, total, _]]],
                  ["send.0", "fixture", source, question, ["Number", n], repair, _, _], [], noted],
                  ["helper", _, sent], [["HTTP", "200", _, writer, _, _], debit]]]:
                if (self.valid_grant(client, through, started, noted, height, sent=sent)
                        and key == [step, start] and step == question == ask and event == source
                        and repair == store[1] and start == writer and debit == [event, 1, 2, key, []]):
                    return page, total, n, event, base, store, through, sent
        return None


MODEL = PastPair("clientA", model_past.MODEL.cutoff)
READS = (*model_past.READS, "PastPair")


def fixture(run, keys):
    patterns = (*model_past.PATTERNS, '["PastPair", target]')
    return model_serial.fixture(run, keys, model_release_race.MODEL, patterns, install=MODEL.install)


def checked_batches(run, seed, batch):
    # Compare every receipt with the table built from the submitted commands,
    # including the two immutable slots and the private confirmation.
    script = model_serial.Script(run, [*seed, {}, {}], batch, MODEL, READS)

    def verified(commands):
        (slot, signal), = commands
        actor = model_serial.A if slot == "runner" and signal[0] not in READS else slot
        (reply, writer), = batch(commands)
        script.verify(actor, signal, reply, writer)
        return [(reply, writer)]

    return verified, script.heights


def exercise(run, seed, batch):
    verified, _ = checked_batches(run, seed, batch)
    result, _, _ = model_past.turns(run, seed, verified)
    separate = model_past_worker.cold_notes(run, verified, result["heights"], capacity=65536)
    joined = model_past_worker.cold_notes(run, verified, result["heights"], capacity=65536, joined=True)
    require(separate == joined and [proof["position"] for proof in joined] == [9, 8],
            "different recovered Notes")
    return dict(result, grants=[proof["key"] for proof in joined],
                request_bytes=[len(bytes.fromhex(proof["request_body"])) for proof in joined])


def resume(run, seed, batch):
    """Stop at head eight. Recover that pair by key after the next turn, twice."""
    verified, heights = checked_batches(run, seed, batch)
    walk = {}

    class PageStop(Exception):
        pass

    def interrupt(commands):
        if commands[0][1][0] == "PastPage" and len(walk["pages"]) == 3:
            raise PageStop  # no submission for the next page
        return verified(commands)

    def turns(commands):
        replies = verified(commands)
        reply = replies[0][0]
        if reply["kind"] == "ReleaseHistory" and reply["details"][1][:1] == ["TooFar"]:
            require(not walk, "repeated interruption")
            try:
                model_past_worker.cold_notes(run, interrupt, [], capacity=65536, joined=True, walk=walk)
            except PageStop:
                require(walk["head"] == walk["target"][0] == 8, "unexpected head at interruption")
            else:
                raise ValueError("expected an incomplete walk")
        return replies

    result, _, _ = model_past.turns(run, seed, turns)
    require(len(walk.get("pages", [])) == 3, "missing saved pages")
    pin = walk["target"]
    restored = json.loads(json.dumps(walk))
    resumed = model_past_worker.cold_notes(run, verified, [], capacity=65536, target=pin,
                                           joined=True, walk=restored)
    cold = model_past_worker.cold_notes(run, verified, [], capacity=65536, target=pin, joined=True)
    require(resumed == cold and restored["head"] == 9 and len(restored["pages"]) == 6,
            "different Notes after resumption")
    return dict(result, heights=heights, position=pin[0], retained=len(walk["pages"]),
                grants=[proof["key"] for proof in resumed],
                request_bytes=[len(bytes.fromhex(proof["request_body"])) for proof in resumed])
