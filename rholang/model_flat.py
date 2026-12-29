"""Flat Past on the MM2 model copies. Preserve the frozen wire encodings."""
import json
import sys

from . import check_replies, flat_batch, model_clients, model_counted, model_debits_worker
from .model_preference import Preference
from .probe import require

# Tested reader capacity, independent of the shard. Leave room for a
# nested 256-step question number in an old delivery and the outer
# receipt. A different reader can accept a longer history.
MAX_START_ROWS = 512


def specialize(source):
    """Compile the same history operations as FlatBatch with the tagged counter."""
    def replace(old, new):
        nonlocal source
        require(source.count(old) == 1, f"unexpected linked model history near {old}")
        source = source.replace(old, new)

    replace('["Past", ["Nil"]]', '["Past", []]')
    for entry in ('["User", ve]', '["Did", vc, vo]', '["Nagged", vt]', '["Rested"]'):
        replace(f'["Add", {entry}, vh]', f'([{entry}] ++ vh)')
    # Compare exactly the same prefix in the isolated trial and at delivery.
    for value, tail in (("want", "ask.nth(2).nth(2)"), ("value", "past")):
        replace(f'["Add", ["Did", "open_tasks", {value}], {tail}]',
                f'([["Did", "open_tasks", {value}]] ++ {tail})')
    replace('["Add", ["User", "query-send"], _]', '[["User", "query-send"] ...prior]')
    require('"Add"' not in source and '"Nil"' not in source, "unconverted model history")
    check_replies.check(source)
    return source


class Flat(Preference):
    def install(self, run, keys, *, preferred):
        return specialize(super().install(run, keys, preferred=preferred))


def pack(value):
    """Project the original table's terms for comparison with the rendered controller."""
    return model_counted.convert(flat_batch.encode(value, counters=False))


def restore(value):
    """Recover the linked history only in the closed fixture's history fields."""
    if isinstance(value, dict):
        return {key: restore(item) for key, item in value.items()}
    if not isinstance(value, list):
        return value
    match value:
        case ["Past", rows] | ["Context", _, _, rows]:
            pass
        case ["AskModel", _, rows] if isinstance(rows, list) and rows[:1] != ["Context"]:
            pass
        case ["Add" | "Nil", *_]:
            raise ValueError("unexpected linked history")
        case _:
            return [restore(item) for item in value]
    require(isinstance(rows, list), "invalid Past")
    past = ["Nil"]
    for row in reversed(rows):
        require(isinstance(row, list) and row and row[0] in ("User", "Did", "Rested", "Nagged"),
                "invalid history entry")
        past = ["Add", restore(row), past]
    return [*map(restore, value[:-1]), past]


def original(payload):
    return dict(payload, receipt=restore(payload["receipt"]))


def live_start(before):
    match before["receipt"]:
        case {"details": [_, _, [_, _, ["AwaitAnswer", _, ["Context", _, _, list() as rows]]]]}:
            require(len(rows) <= MAX_START_ROWS, "cannot audit this much history after Start")
    session = model_counted.live_start(original(before))
    # Restoring the old wire grammar can exhaust the local Python reader
    # even though the flat Rholang receipt was small enough to read.
    try:
        command = next(session)
    except RecursionError as exc:
        raise ValueError("cannot expand the frozen request history") from exc
    own, won, after = yield command
    yield session.send((own, restore(won), original(after)))


def answer(**payload):
    return model_counted.answer(**original(payload))


def report(**payload):
    return model_counted.report(**original(payload))


def recover(**payload):
    """Reconstruct before verifying the assignments, program and exact request bytes."""
    try:
        if "latest" in payload:
            return model_debits_worker.audit(**dict(payload, latest=original(payload["latest"]),
                                                    earlier=original(payload["earlier"])), lapse=True)
        if "target" in payload:
            return model_debits_worker.history(**original(payload))
        return model_counted.recover(**original(payload))
    except RecursionError as exc:
        raise ValueError("cannot expand the archived history") from exc


if __name__ == "__main__":
    if sys.argv[1:] == ["--render"]:
        print(Flat("clientA", 1019).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
    else:
        print(json.dumps(recover(**json.load(sys.stdin))))
