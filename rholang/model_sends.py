"""Run the unchanged ModelPast script with one live helper grant per installation."""
from pathlib import Path

from . import check_replies, model_past, model_release_race, model_serial
from .probe import require


class Sends(model_past.Past):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text()
        first = source.index("  contract writeNote(")
        lookup = source.index("  // Look up only positions", first)
        reader = source.index("  contract peekNote(", lookup)
        end = source.index("  // A joined peek binds", reader)
        for old, new in (
            ("archive, notes, confirmations,", "archive, notes, sends, confirmations,"),
            (source[first:lookup], layer + "\n"),
            (source[reader:end], ""),
            ("peekNote!([position], key, index.nth(2), *out)", "peekNote!([position], key, index, *out)"),
            ('index.nth(2).set(step, ["helper", identity, height])',
             'index.nth(2).set("Send", ["helper", identity, height])'),
        ):
            require(source.count(old) == 1, f"unexpected Past copy near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        """Use the same live transitions. Split the slots on append, never on a read."""
        count, head, claims, _ = state[4]
        require(not count or "Send" in claims, "missing live send field")
        try:
            result = super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        except KeyError:
            if actor == "runner" and signal[:1] == ["ModelHistory"]:
                return None  # Missing private Note or send. Neither store was taken.
            raise
        if result is None:
            return None
        kind, after, effect, details = result
        size, key, updated, debit = after[4]
        slots = after[5]
        if size != count:
            require(size == count + 1 and key != head, "nonconsecutive send archive")
            sends = slots.get("sends", {})
            if count:
                require(count not in sends, "duplicate saved send")
                sends = {**sends, count: [head, claims["Send"]]}
            slots = {**slots, "sends": sends}
            updated = {**updated, "Send": []}
        elif kind == "Started" and state[1][3]:
            # The inherited helper check binds the Step to this head.
            updated = updated.copy()
            updated["Send"] = updated.pop(head[0])
        else:
            return result
        index = [size, key, updated, debit]
        return kind, [*after[:4], index, slots, *after[6:]], effect, details


MODEL = Sends(model_release_race.A, model_past.MODEL.cutoff)
exercise = model_past.exercise


def fixture(run, keys):
    return model_serial.fixture(run, keys, model_release_race.MODEL, model_past.PATTERNS, install=MODEL.install)
