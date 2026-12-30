"""Compare a private confirmation per send with the release path's Past checks."""
from functools import partial
from pathlib import Path

from . import check_replies, model_allowance, model_fresh_release
from .probe import require


class Recorded(model_fresh_release.FreshRelease):
    @staticmethod
    def initial():
        return [*model_fresh_release.FreshRelease.initial(), {}]

    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text().replace("RUN_ID", run)
        result = 'out!("Recorded", after, store, [], ["Quiet"], [winner, hold, identity])'
        for old, new in (
            ("archive, notes, writeNote,", "archive, notes, confirmations, saveConfirmation, readRecorded, writeNote,"),
            ("  contract confirmStep(", layer + "\n  contract confirmStep("),
            (result, """{ new saved in {
                    saveConfirmation!(offer.nth(6), winner, after.nth(3).nth(1).nth(0), *saved) |
                    for (_ <- saved) { """ + result + """ }
                  } }"""),
            ("readDelivery!(facts, store, job, index, [position, step, start], height, *found)",
             "readRecorded!(index, [position, step, start], height, *found)"),
        ):
            require(source.count(old) == 1, f"unexpected release controller near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        *original, confirmations = state
        read = partial(self.read_prior, confirmations)
        result = self._transition(original, actor, signal, deploy, run, height, preferred, read)
        if result is None:
            return None
        kind, after, effect, details = result
        if kind == "Recorded":
            # Take the new Did from the linked Past. The Note slots and
            # the live cell contain no pointers into this second store.
            row = after[0][3][1][1]
            _, _, (_, (_, _, offer, winner), _, _) = row
            key = (offer[6], winner)
            require(key not in confirmations, "duplicate confirmation writers")
            confirmations = {**confirmations, key: row}
        return kind, [*after, confirmations], effect, details

    @staticmethod
    def read_prior(confirmations, state, run, target, height):
        index, slots = state[4:6]
        try:
            found = model_allowance.lookup(index, slots, target)
            match found:
                case [previous, [step, ["ModelNote", [_, _, [_, start, _], _], _, ["Context", _, _, _],
                      ["send.0", "fixture", _, ask, _, _, note, _] as offer, _, _], ["helper", winner, _], _] as entry]:
                    if target[0] < index[0] and target[2] == start and step == ask:
                        match confirmations[note, winner]:
                            case ["Did", "send.0", ["OwnerConfirmed", accepted, hold, decision]]:
                                if accepted == ["Accepted", run, offer, winner]:
                                    phase = ["OwnerConfirmed", winner, hold, decision]
                                    return [height, target, index[0], previous, entry, phase]
        except KeyError:
            return None  # A missing private address waits without consuming either store.
        return []
