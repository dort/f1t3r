"""Offline cross-check of the positive, view-local rules in model_spend_route_winner.mm2.

A fact carries the set of cases in which it holds as a bit mask. Conjunction
intersects masks, so identical tuples can share a join without sharing evidence.
The result is checked against each complete expected Action, including absence.
This fixture has no execution authority and does not model MORK scheduling.
"""
from collections import Counter, defaultdict
from itertools import islice
from pathlib import Path

from rholang.mm2 import expressions
from rholang.probe import require


def variables(term):
    if isinstance(term, str):
        return {term} if term.startswith("$") else set()
    return set().union(*(variables(part) for part in term))


def check_arity(term):
    """MORK stores each expression's arity in six bits."""
    if isinstance(term, list):
        require(len(term) < 64, "route expression exceeds MORK arity 63")
        for child in term:
            check_arity(child)


def route_rules(source):
    """Reject rules outside this comparison, especially joins across views."""
    rules = []
    last_write = {}
    for kind, priority, premises, conclusions in expressions(source):
        check_arity(premises)
        check_arity(conclusions)
        require(kind == "exec" and premises[0] == conclusions[0] == "," and
                len(premises) > 1 and len(conclusions) == 2, "expected one positive route conclusion")
        head = conclusions[1]
        for name, subject, *fields in [*premises[1:], head]:
            require(isinstance(name, str) and not name.startswith("$") and subject == "$v"
                    and "$v" not in variables(fields), "expected a single route view")
        bound = variables(premises)
        require(variables(head) <= bound, "unbound route result")
        # MORK interns names across the entire rule, including nested
        # patterns and the view itself, independently of tuple arity.
        require(len(bound) <= 64, "route rule exceeds 64 distinct variables")
        rank = int(priority)
        rules.append((rank, premises[1:], head))
        last_write[head[0]] = max(rank, last_write.get(head[0], -1))
    for rank, premises, _ in rules:
        require(all(last_write.get(row[0], -1) < rank for row in premises), "ambiguous route order")
    return sorted(rules, key=lambda rule: rule[0])


def match(pattern, value, bindings):
    if isinstance(pattern, list):
        return (isinstance(value, tuple) and len(pattern) == len(value)
                and all(match(p, v, bindings) for p, v in zip(pattern, value)))
    if pattern.startswith("$"):
        return bindings.setdefault(pattern, value) == value
    return pattern == value


def fill(template, bindings):
    if isinstance(template, list):
        return tuple(fill(part, bindings) for part in template)
    return bindings[template] if template.startswith("$") else template


def check_batch(rules, cases):
    facts = defaultdict(Counter)
    expected = Counter()
    for index, (rows, action) in enumerate(cases):
        bit = 1 << index
        for name, *fields in rows:
            require(name != "Action", "precomputed action in route inputs")
            facts[name][tuple(fields)] |= bit
        if action is not None:
            expected[action] |= bit

    for _, premises, (head, _, *fields) in rules:
        if any(row[0] not in facts for row in premises):
            continue
        partial = [((1 << len(cases)) - 1, {})]
        for name, _, *pattern in premises:
            joined = []
            for mask, prior in partial:
                for row, present in facts[name].items():
                    shared = mask & present
                    if shared:
                        bindings = prior.copy()
                        if match(pattern, row, bindings):
                            joined.append((shared, bindings))
            partial = joined
            if not partial:
                break
        for mask, bindings in partial:
            facts[head][fill(fields, bindings)] |= mask

    actual = facts["Action"]
    for action in expected.keys() | actual.keys():
        changed = expected[action] ^ actual[action]
        if changed:
            index = (changed & -changed).bit_length() - 1
            raise ValueError(f"route case {index} disagrees on {action}")


def check_actions(cases):
    """Check distinct fact lists in bounded batches, with no external engine."""
    rules = route_rules(Path(__file__).with_name("model_spend_route_winner.mm2").read_text())
    source = iter(cases)
    while group := list(islice(source, 1024)):
        check_batch(rules, group)
