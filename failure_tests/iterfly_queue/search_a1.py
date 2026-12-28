"""Ask 1: pruned search under other parents, field orders and witness-map orders."""
import random
from itertools import combinations, product, permutations
from rholang import learn, mm2, recover, search, learn_worker, gslt
from rholang import activation_race as race
CASES = learn.CASES
SEED = recover.SEED

def rho_search(base, goal, seen, options):
    """Independent emulation of choose/tryRight in search.rho; rows follow WITNESS_KEYS."""
    keys = [r[0] for r in CASES if r[0] != SEED[0]]
    rows = [SEED[1:]] + [seen[k] for k in keys if k in seen]
    def ok(delta):
        return all((((goal, "Yes") in mm2.derive(base + delta, s, d)) == (w == "Yes")) for s, d, w in rows)
    tried = 0
    for shape, opts in (("One", options["required"]), ("Both", options["required"]), ("Either", options["either"])):
        for i, left in enumerate(opts):
            for right in ([left] if shape == "One" else opts[i+1:]):
                delta = {"One": [[goal, [left]]], "Both": [[goal, [left, right]]],
                         "Either": [[goal, [left]], [goal, [right]]]}[shape]
                tried += 1
                if ok(delta):
                    return delta, tried
    return [], tried

def opts(goal, pruned, fields=None):
    fields = fields or search.FIELDS
    extra = [["Open", "Yes"]] if goal == "Attention" else []
    if not pruned:
        return {"required": fields + extra, "either": fields + extra}
    req = [t for t in fields if t in (["Status", SEED[1]], ["Due", SEED[2]])]
    return {"required": req + extra, "either": fields + extra}

assert opts("Open", True) == search.field_options("Open") and opts("Attention", True) == search.field_options("Attention")

# all legal Open parents (1-2 clauses, 1-2 tests), including ones the oracle would refuse
F = search.FIELDS
bodies = [[t] for t in F] + [list(p) for p in combinations(F, 2)]
parents = [[["Open", b]] for b in bodies] + [[["Open", a], ["Open", b]] for a in bodies for b in bodies]
assert all(learn.legal(p, "Open") for p in parents)
def vec(p): return tuple(("Open", "Yes") in mm2.derive(p, r[1], r[2]) for r in CASES)
distinct = {}
for p in parents: distinct.setdefault(vec(p), p)
print("legal Open parents", len(parents), "distinct behaviours", len(distinct))
# clause order of a parent never changes Open
print("reversed parent changes Open derivation:", sum(vec(p) != vec(p[::-1]) for p in parents))

rest = CASES[1:]
diff = exhaust = either_fail_seed = total = 0
for goal, bases in (("Open", [[]]), ("Attention", list(distinct.values()))):
    for base in bases:
        for labels in product((None, "Yes", "No"), repeat=7):
            seen = {k: [s, d, l] for (k, s, d, *_), l in zip(rest, labels) if l}
            a, _ = rho_search(base, goal, seen, opts(goal, False))
            b, _ = rho_search(base, goal, seen, opts(goal, True))
            total += 1
            diff += a != b
            exhaust += a == []
            if len(a) == 2 and any((goal, "Yes") not in mm2.derive(base + [c], SEED[1], SEED[2]) for c in a):
                either_fail_seed += 1
print(f"maps {total}: pruned!=linked {diff}; exhausted (both) {exhaust}; first solution has a disjunct failing the seed {either_fail_seed}")

# reversed installed parent and Augment/Replace, installed labels, 128 subsets
d2 = 0
for mask in range(128):
    seen = {r[0]: [r[1], r[2], r[4]] for i, r in enumerate(rest) if mask >> i & 1}
    res = {str(rho_search(b, "Attention", seen, opts("Attention", p))[0]) for b in (race.OPEN, race.OPEN[::-1]) for p in (0, 1)}
    d2 += len(res) != 1
print("installed labels: reversed Open parent or pruning changes Attention draft in", d2, "of 128 maps")

# permuted vocabulary order: pruning still equals unpruned under the same order
random.seed(1); d3 = 0; n = 0
for _ in range(40):
    fields = F[:]; random.shuffle(fields)
    for _ in range(60):
        labels = [random.choice((None, "Yes", "No")) for _ in rest]
        seen = {k: [s, d, l] for (k, s, d, *_), l in zip(rest, labels) if l}
        for goal, base in (("Open", []), ("Attention", race.OPEN)):
            n += 1
            d3 += rho_search(base, goal, seen, opts(goal, False, fields))[0] != rho_search(base, goal, seen, opts(goal, True, fields))[0]
print("shuffled field order: pruned!=unpruned in", d3, "of", n)
# but the field order itself changes the first solution (same order must be installed on every worker)
chg = 0
for labels in product((None, "Yes", "No"), repeat=7):
    seen = {k: [s, d, l] for (k, s, d, *_), l in zip(rest, labels) if l}
    chg += rho_search([], "Open", seen, opts("Open", True))[0] != rho_search([], "Open", seen, opts("Open", True, F[::-1]))[0]
print("Open: reversed vocabulary order changes first solution in", chg, "of 2187 label maps")

# witness-map insertion order: host learner, fresh worker, shard emulation
d4 = n = 0
facts = gslt.initial()
for idx, goal in enumerate(learn.TARGETS):
    base = race.OPEN if idx else []
    active = [["t", "Open", race.OPEN, "Replace"]] if idx else []
    for mask in range(128):
        items = [(r[0], [r[1], r[2], r[3 + idx]]) for i, r in enumerate(rest) if mask >> i & 1]
        outs = set()
        for _ in range(6):
            random.shuffle(items)
            seen = dict(items)
            ex = [SEED] + [[k, *v] for k, v in seen.items()]
            host = mm2.compile_program(mm2.synthesize(base, goal, ex))
            obs = dict(kind="Observed", effect=["Quiet"], state=[facts, active, ["Learning", seen] if seen else []],
                       details=["d", goal, SEED])
            plan = learn_worker.plan(obs)
            outs.add(str((host, mm2.compile_program(plan[3]), base + rho_search(base, goal, seen, opts(goal, True))[0])))
            a, b, c = host, mm2.compile_program(plan[3]), base + rho_search(base, goal, seen, opts(goal, True))[0]
            d4 += not (a == b == c)
        n += 1
        d4 += len(outs) != 1
print("witness-map order / worker kind changes draft in", d4, "of", n, "installed-label maps")

# arbitrary labels: general host learner against bounded shard search
m = ex_draft = 0; first = None
for goal, base in (("Open", []), ("Attention", race.OPEN)):
    for labels in product((None, "Yes", "No"), repeat=7):
        seen = {k: [s, d, l] for (k, s, d, *_), l in zip(rest, labels) if l}
        shard = rho_search(base, goal, seen, opts(goal, True))[0]
        try:
            host = mm2.compile_program(mm2.synthesize(base, goal, [SEED] + [[k, *v] for k, v in seen.items()]))[len(base):]
        except ValueError:
            host = []
        if shard == [] and host:
            ex_draft += 1
            first = first or (goal, seen, host, learn.legal(host, goal))
        elif shard != host:
            m += 1
print("arbitrary labels: shard exhausted but host learner drafts", ex_draft, "; other disagreements", m)
print("example:", first)
