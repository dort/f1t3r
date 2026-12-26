"""A single-subject, positive MM2 fragment. No host calls, recursive exec or new variables."""
from itertools import combinations
import re

ATOM = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,47}")
VAR = re.compile(r"\$[a-z][A-Za-z0-9_]{0,31}")


def expressions(text):
    """Parse a stream of S-expressions using MM2's semicolon comments."""
    stack = [[]]
    for token in re.findall(r"[()]|[^()\s]+", re.sub(r";[^\n]*", "", text)):
        if token == "(":
            stack.append([])
        elif token == ")":
            if len(stack) == 1:
                raise ValueError("unmatched close")
            form = stack.pop()
            stack[-1].append(form)
        else:
            stack[-1].append(token)
    if len(stack) != 1:
        raise ValueError("unclosed expression")
    return stack[0]


def atom(value):
    if not isinstance(value, str) or not ATOM.fullmatch(value):
        raise ValueError("expected a flat symbol")
    return value


def compile_program(text):
    """Erase the common subject after checking every occurrence, including the head.

    Each instruction is [derived predicate, [[predicate, value], ...]].
    All derived facts have value Yes. Position gives the one-shot priority.
    """
    rules = []
    for form in expressions(text):
        if not isinstance(form, list) or len(form) != 4 or form[:2] != ["exec", str(len(rules))]:
            raise ValueError("expected consecutive exec priorities from zero")
        _, _, patterns, templates = form
        if not (isinstance(patterns, list) and patterns[:1] == [","] and len(patterns) in (2, 3)
                and isinstance(templates, list) and templates[:1] == [","] and len(templates) == 2):
            raise ValueError("expected one or two patterns and one template")
        terms = [*patterns[1:], templates[1]]
        if any(not isinstance(t, list) or len(t) != 3 for t in terms):
            raise ValueError("expected binary facts")
        subject = terms[0][1]
        if (not isinstance(subject, str) or not VAR.fullmatch(subject)
                or any(t[1] != subject for t in terms)):
            raise ValueError("every fact must share one bound subject variable")
        if templates[1][2] != "Yes":
            raise ValueError("derived facts must assert Yes")
        rules.append([atom(templates[1][0]), [[atom(p), atom(v)] for p, _, v in terms[:-1]]])
    if not 1 <= len(rules) <= 10:
        raise ValueError("expected one through ten exec forms")
    return rules


def source(program):
    lines = []
    for index, (head, body) in enumerate(program):
        tests = " ".join(f"({atom(p)} $p {atom(v)})" for p, v in body)
        lines.append(f"(exec {index} (, {tests}) (, ({atom(head)} $p Yes)))")
    return "\n".join(lines) + "\n"


def derive(program, status, due):
    """The space for a single subject. No other subject can participate in this join."""
    facts = {("Status", status), ("Due", due)}
    for head, patterns in program:
        if all((name, value) in facts for name, value in patterns):
            facts.add((head, "Yes"))
    return facts


def synthesize(base, target, examples):
    """Enumerate the smallest consistent one- or two-clause extension.

    The learner sees a seed and the witnesses returned so far, never the checker.
    """
    observed = [derive(base, status, due) for _, status, due, _ in examples]
    fields = sorted(set().union(*observed), key=lambda f: (f[0] != "Status", f))
    bodies = [subset for size in (1, 2) for subset in combinations(fields, size)
              if len({name for name, _ in subset}) == size]
    candidates = sorted((program for count in (1, 2) for program in combinations(bodies, count)),
                        key=lambda program: sum(map(len, program)))
    for program in candidates:
        if all(any(set(b) <= row for b in program) == (example[-1] == "Yes")
               for example, row in zip(examples, observed)):
            extension = [[target, [list(test) for test in clause]] for clause in program]
            return source(base + extension)
    raise ValueError("no consistent expression in the allowed fragment")
