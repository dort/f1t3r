"""Isolated MM2 grant transfer. Render only, with two additional fixture signers."""
from pathlib import Path
import re

from . import debits, evidence, trial_collection
from .probe import require


KEYS = dict(evidence.KEYS, A="04" + "5" * 128, B="04" + "6" * 128)


def installation(run, keys):
    """Specialize Debits without changing any existing signed installation."""
    require(set(keys) == set(KEYS) and len(set(keys.values())) == len(KEYS)
            and all(re.fullmatch(r"04[a-f0-9]{128}", key) for key in keys.values()),
            "need six distinct test public keys")
    term = debits.installation(run, {role: keys[role] for role in evidence.KEYS})
    before, start, rest = term.partition("    // Spend on admission.")
    _, end, after = rest.partition("    // Only Hear can save a script pair.")
    require(start and end, "unexpected Debits collector")
    term = before + Path(__file__).with_suffix(".rho").read_text() + "\n" + end + after

    # Send the two dedicated roles directly to the book. They never
    # enter the live agent, even for a Draft or a well-formed Report.
    route, start, rest = term.partition("    contract route(")
    header, body, rest = rest.partition("        new response in {")
    response, end, other = rest.partition("      } else {")
    require(start and body and end and "inspectBook!(" in response, "unexpected Debits route")
    term = (route + "    contract bookReply(@actor, @signal, @identity, reply) = {\n"
            + body + response + "    } |\n\n" + start + header
            + "        bookReply!(actor, signal, identity, *reply)\n" + end + other)
    for count, old, new in (
        (1, '=> role!("runner")', '=> role!("runner")' + "".join(
            f'\n                "{keys[role]}" => role!("{role}")' for role in ("A", "B"))),
        (1, "for (@actor <- role) { request!(actor, signal, *actual.toString(), *reply) }",
         'for (@actor <- role) {\n'
         '                    if (actor == "A" or actor == "B") {\n'
         '                      bookReply!(actor, signal, *actual.toString(), *reply)\n'
         '                    } else { request!(actor, signal, *actual.toString(), *reply) }\n                  }'),
        (1, "fund, archive,", "fund, assign, assignmentRead, bookReply, archive,"),
        (1, "Only a runner reaches this check.", "Only the holder can start a trial."),
        (1, "latest debits by mode", "admissions, [holder, assignment]"),
        (2, "[identity, identity, [], {}]", "[identity, identity, [], {}, [[], identity]]"),
        (1, "[epoch, writer, [], debits]", "[epoch, writer, [], debits, mandate]"),
        (1, "[epoch, identity, units, debits]", "[epoch, identity, units, debits, mandate]"),
        (1, "[epoch, _, _, _]", "[epoch, _, _, _, _]"),
        (1, "current.nth(2).nth(0) == epoch)",
         "current.nth(2).nth(0) == epoch and\n                  current.nth(2).nth(3).get(mode) == identity)"),
        (1, 'signal.nth(0) == "Fund"', 'signal.nth(0) == "Fund" or signal.nth(0) == "Assign" or '
         'signal.nth(0) == "Assignment"'),
        (1, '["runner", ["Trial", ticket, mode, base]] => collect!(ticket, mode, base, identity, *out)',
         '["owner", ["Assign", ticket, previous, target]] => assign!(ticket, previous, target, identity, *out)\n'
         '        [who, ["Assignment", ticket]] => assignmentRead!(who, ticket, identity, *out)\n'
         '        [who, ["Trial", ticket, mode, base, assignment]] =>\n'
         '          collect!(who, ticket, mode, base, assignment, identity, *out)'),
    ):
        require(term.count(old) == count, "unexpected Debits term")
        term = term.replace(old, new)
    return term


def resume(receipt, read, run, ticket, actor):
    """A fresh process checks the Debits evidence. Bind its advice to the assignment read."""
    require(receipt["run"] == run and receipt["kind"] == "Assignment" and receipt["effect"] == ["Quiet"]
            and receipt["details"][0] == read and actor in ("A", "B"), "unrelated assignment read")
    _, (snapshot, slots, allowance) = receipt["details"]
    epoch, writer, units, debits, mandate = allowance
    require(isinstance(mandate, list) and len(mandate) == 2, "missing assignment")
    holder, assignment = mandate
    require(holder == actor and ticket == snapshot[2][0] and isinstance(assignment, str) and assignment
            and isinstance(debits, dict) and assignment not in (read, epoch, ticket, writer, *debits.values()),
            "wrong assignment")
    book = [snapshot, slots, [epoch, writer, units, debits]]
    response = dict(receipt, kind="Trials", details=[read, book])
    action = trial_collection.resume(response, read, run, ticket, funded=True, tracked=True)
    return [*action, assignment] if action[0] == "Trial" else action


if __name__ == "__main__":
    print(installation("0" * 32, KEYS), end="")
