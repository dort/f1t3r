"""Ask 3: random histories in the stated domain against an independent statement of the guarantee."""
import random
from itertools import combinations
from rholang import learn, mm2, search, learn_worker, learn_probe, gslt, evidence
F = search.FIELDS
def deltas(goal):
    f = F + ([["Open", "Yes"]] if goal == "Attention" else [])
    bodies = [[t] for t in f] + [[a, b] for a in f for b in f if a != b]
    return [[[goal, b]] for b in bodies] + [[[goal, a], [goal, b]] for a in bodies for b in bodies]
opens = [d for d in deltas("Open") if learn.example(d, "Open")[0] == "Passed"]
progs = [(o, a) for o in opens for a in deltas("Attention") if learn.example(o + a, "Attention")[0] == "Passed"]
print("admitted Open deltas", len(opens), "admitted Open+Attention programs", len(progs))
keep = sum(learn.example(o + a, "Open")[0] == "Passed" for o, a in progs)
print("Attention extension keeps the Open answers on all 8 rows:", keep, "of", len(progs))

def spec(entries, goal):
    """entries oldest first. Newest row per ID; matching IDs once, newest observation first."""
    latest = {}; order = []
    for i, e in enumerate(entries):
        if e[:2] == ["Did", "ledger"] and isinstance(e[2], list) and len(e[2]) == 4 and e[2][0] == "Row":
            latest[e[2][1]] = (i, e[2][2], e[2][3])
    want = lambda s, d: s in ("Active", "Waiting") and (goal == "Open" or d == "Now")
    return ["Ids", [k for k, (i, s, d) in sorted(latest.items(), key=lambda kv: -kv[1][0]) if want(s, d)]]

random.seed(7); bad = n = svc_bad = worker_bad = 0
ST = ("Active", "Waiting", "Delivered", "Superseded")
for trial in range(4000):
    ids = [random.choice(["A", "B", "a", "", "Row", "ledger", "Yes", "Open", "x" * 40, "Nil", "0"]) + str(random.randrange(3 if trial % 2 else 60)) for _ in range(8)]
    entries = []; ledger = learn_probe.Ledger()
    for _ in range(random.randrange(0, 400 if trial % 50 == 0 else 40)):
        r = random.random()
        if r < .6:
            row = ledger.update(random.choice(ids), random.choice(ST), random.choice(("Now", "Later")))
            entries.append(["Did", "ledger", row])
        elif r < .7: entries.append(["User", "hello"])
        elif r < .8: entries.append(["Did", random.choice(["Open", "Attention", "count"]), ["Ids", [random.choice(ids)]]])
        elif r < .87: entries.append(["Did", "other", ["Row", random.choice(ids), "Active", "Now"]])
        elif r < .94: entries.append(["Nagged", "t"])
        else: entries.append(["Rested"])
    h = ["Nil"]
    for e in entries: h = ["Add", e, h]
    facts = gslt.initial(); facts[3] = ["Past", h]
    o, a = random.choice(progs)
    for goal in learn.TARGETS:
        n += 1
        got = learn.query(facts, o + a, goal)
        bad += got != spec(entries, goal) or len(set(got[1])) != len(got[1])
        svc_bad += got != ledger.answer(goal)
        worker_bad += learn_worker.predict(h, o + a, goal) != got
print(f"queries {n}: differ from the stated guarantee {bad}; differ from the service when every update was observed {svc_bad}; fresh worker predicts differently {worker_bad}")

# edge of the domain: a ledger result that is not a Row
facts = gslt.initial()
facts[3] = ["Past", ["Add", ["Did", "ledger", ["Count", "3"]], ["Add", ["Did", "ledger", ["Row", "A", "Active", "Now"]], ["Nil"]]]]
o, a = progs[0]
print("controller query with a non-Row ledger result:", learn.query(facts, o + a, "Open"))
for name, call in (("learn_worker.predict", lambda: learn_worker.predict(facts[3][1], o, "Open")),
                   ("evidence.matches", lambda: evidence.matches([facts, [], ["t", "Open", o]], [0] * 6))):
    try: print(name, "->", call())
    except Exception as e: print(name, "raises", type(e).__name__, e)
facts[3] = ["Past", ["Add", ["Did", "ledger", ["Rows", "A", "Active", "Now"]], ["Nil"]]]
try: print("predict, 4-item non-Row:", learn_worker.predict(facts[3][1], o, "Open"))
except Exception as e: print("predict, 4-item non-Row raises", type(e).__name__, e)
