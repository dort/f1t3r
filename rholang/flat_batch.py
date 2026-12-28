"""A separate direct reader with flat GSLT history and integer question numbers."""
import json
from pathlib import Path

from . import direct_batch, gslt
from .deferred_batch import contract
from .probe import require


def encode(value, *, counters=True):
    """Project the closed synthetic task grammar into the flat fixture, never arbitrary user data."""
    if isinstance(value, dict):
        return {k: encode(v, counters=counters) for k, v in value.items()}
    if not isinstance(value, list):
        return value
    if value[:1] in (["Next"], ["Zero"]):
        if not counters:
            return value
        number = 0
        while value != ["Zero"]:
            require(len(value) == 2 and value[0] == "Next", "invalid question counter")
            number += 1
            value = value[1]
        return number
    if value[:1] in (["Add"], ["Nil"]):
        past = []
        while value != ["Nil"]:
            require(len(value) == 3 and value[0] == "Add", "invalid history")
            past.append(encode(value[1], counters=counters))
            value = value[2]
        return past
    return [encode(item, counters=counters) for item in value]


def install(run, keys):
    """Compile a new installation only. Existing direct terms and saved traces stay unchanged."""
    source = direct_batch.install(run, keys)

    def replace(before, after, count=1):
        nonlocal source
        require(source.count(before) == count, "unexpected direct controller fragment")
        source = source.replace(before, after)

    replace(json.dumps(gslt.initial()), json.dumps(encode(gslt.initial())))
    # Specialize only the constructors emitted by the six rules. The
    # original compiler is part of the pinned MM2 comparison build.
    replace('["Next", vn]', '(vn + 1)')
    for entry in ('["User", ve]', '["Did", vc, vo]', '["Nagged", vt]', '["Rested"]'):
        replace(f'["Add", {entry}, vh]', f'([{entry}] ++ vh)')
    # The isolated trial checks Note's history on the following Ask.
    replace('["Add", ["Did", "open_tasks", want], ask.nth(2).nth(2)]',
            '([["Did", "open_tasks", want]] ++ ask.nth(2).nth(2))')
    # Match the same adjacent result IDs. Only the list representation changes.
    replace(contract("last_batch.rho", "findBatch"), Path(__file__).with_suffix(".rho").read_text())
    replace('["Add", _, tail]', '[_ ...tail]')
    replace('["Add", item, tail]', '[item ...tail]')
    replace('["Nil"]', '[]')
    replace('["Add", ["Did", "propose", [kind, ref, tested, parent, draft, report]], prior]',
            '[["Did", "propose", [kind, ref, tested, parent, draft, report]] ...prior]')
    replace('["At", ["Next", number]]', '["At", number + 1]', 2)
    # Feed the saved integer to the same header check without a recursive walk.
    replace(contract("paged_batch.rho", "countNext"), "")
    replace("countNext, skipPages", "skipPages")
    replace("countNext!(number, 0, *counted)", "counted!(number)")
    return source


if __name__ == "__main__":
    from .evidence import KEYS
    print(install("0" * 32, KEYS), end="")
