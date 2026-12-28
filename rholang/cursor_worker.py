"""Recover the next search command from one verified observation. No signer or host journal."""
import json
import sys

if not __package__:
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rholang import learn, mm2, recover, search
from rholang.probe import require


def resume(receipt, read, run):
    match receipt:
        case {"run": observed, "effect": ["Quiet"], "kind": kind, "details": [identity, writer, *rest],
              "state": [["State", ["Turn", ["Rest"]], ["At", _], ["Past", _], ["Ready"]], active, progress]}:
            require(observed == run and read == identity and isinstance(read, str) and read and read != "genesis"
                    and isinstance(writer, str) and writer and writer != read, "wrong search observation")
        case _:
            raise ValueError("missing search observation")
    match active:
        case []:
            parent, goal, base = "genesis", "Open", []
        case [[str() as parent, "Open", base, "Augment" | "Replace"]]:
            require(parent and parent not in (writer, read, "genesis") and learn.legal(base, "Open")
                    and learn.example(base, "Open")[0] == "Passed", "wrong search parent")
            goal = "Attention"
        case _:
            raise ValueError("no current lesson")
    match progress:
        case []:
            seen = {}
        case ["Learning", dict() as seen] if seen:
            labels = {key: [status, due, first if goal == "Open" else second]
                      for key, status, due, first, second in learn.CASES[1:]}
            require(all(key in labels and labels[key] == row for key, row in seen.items()), "invalid witness")
        case _:
            raise ValueError("search unavailable")
    require(writer != "genesis" or (kind == "Searching" and not active and not seen),
            "unexpected initial writer")
    if kind == "Searching" and not rest:
        return ["Advance", writer]
    if kind == "Inconclusive" and not rest:
        return ["Stop"]
    require(kind == "Drafted" and len(rest) == 1 and isinstance(rest[0], list)
            and len(rest[0]) == 4 and rest[0][:3] == ["Propose", parent, goal], "wrong proposal")
    delta = rest[0][3]
    require(learn.legal(delta, goal), "invalid draft")
    fields = search.field_options(goal)["required" if len(delta) == 1 else "either"]
    tests = [test for _, body in delta for test in body]
    require(len(tests) <= 2 and tests == [field for field in fields if field in tests], "wrong draft vocabulary")
    require(all(((goal, "Yes") in mm2.derive(base + delta, s, d)) == (want == "Yes")
                for s, d, want in [recover.SEED[1:], *seen.values()]), "draft contradicts examples")
    return rest[0]


if __name__ == "__main__":
    print(json.dumps(resume(**json.load(sys.stdin))))
