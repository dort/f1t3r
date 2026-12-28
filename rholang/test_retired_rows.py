"""A single retired book can explain a prior decision without opening a live lesson."""
from copy import deepcopy
from itertools import permutations
from unittest import TestCase

from . import evidence, learn, retired_rows, row_cells, row_race, row_worker
from .test_activation_race import RUN
from .test_row_cells import command, start
from .test_search import candidates


def step(state, signal, deploy, role="runner"):
    return retired_rows.transition(state, role, signal, deploy, run=RUN)


def read(state, ticket="draft"):
    unchanged, reply = step(state, ["RetiredRows", ticket], "read")
    assert unchanged == state
    return reply


def ready(program=row_race.ACTIVE + row_race.NOW, keys="abdc"):
    live = start(program)
    for key in keys:
        live, _ = command(live, ["CheckRow", "draft", key], "by-" + key)
    return live, []


RETIRE = ["RetireTest", "draft"]
SEAL = ["SealRows", "draft"]


class RetiredTests(TestCase):
    def test_only_successful_retirement_writes_and_only_the_runner_peeks(self):
        for layout in row_cells.SCENARIOS:
            original = row_cells.install(RUN, evidence.KEYS, layout)
            self.assertNotIn("RetiredRows", original)
            term = row_cells.install(RUN, evidence.KEYS, layout, retain=True)
            self.assertNotRegex(term, r"RETIRE_ROWS|ROW_|_PARTS|RUN_ID|_PK|EXTENSION_|Adopted|Reviewed")
            self.assertEqual(term.count("previous!("), 2)
            self.assertEqual(term.count("previous!([])"), 1)
            # The gather takes previous even on the first retirement.
            # Its initial value must be sent at installation.
            self.assertIn("\n  previous!([]) |\n  cell!([", term)
            self.assertEqual(term.count(" <<- previous"), 1)
            self.assertEqual(term.count(" <- previous"), 1)
            self.assertEqual(term.count(" & "), original.count(" & "))
            self.assertIn('if (ref == ticket) { rememberRows!(identity, progress, parts, *out) }', term)
            self.assertIn('for (@book <- merged; _ <- previous)', term)
            self.assertIn('previous!([identity, [ticket, scope, program, book, seal]])', term)
            self.assertIn('if (ref == ticket) { out!("RetiredRows", [identity, saved]) }', term)
            self.assertEqual(original.split("contract checkOne")[1].split("contract decideRows")[0],
                             term.split("contract checkOne")[1].split("contract decideRows")[0])

    def test_loss_of_seal_and_both_snapshots_only_retirement_read_survives(self):
        for order in permutations(("seal", "retire", "read")):
            state = ready()
            for request in order:
                if request == "read":
                    _, reply = step(state, ["RetiredRows", "draft"], "peek")
                    self.assertEqual(bool(reply["details"][1]), order.index("retire") < order.index("read"))
                elif request == "seal":
                    state, _ = step(state, SEAL, "seal")
                else:
                    state, _ = step(state, RETIRE, "owner", "owner")
            self.assertEqual(step(state, ["RowSnapshot"], "live")[1]["details"], ["live", []])
            reply = read(state)
            recovered = retired_rows.history(reply, "read", RUN, "draft", "owner")
            expected = ["Teach", "d", "seal"] if order.index("seal") < order.index("retire") else []
            self.assertEqual(recovered["seal"], expected)
            self.assertEqual(recovered["book"]["d"], ["by-d", learn.example(recovered["program"], "Open")])
            with self.assertRaises(ValueError):
                row_worker.resume(reply, "read", row_cells.scope(RUN), "draft")

    def test_same_program_cannot_take_an_old_seal_and_new_retirement_displaces_it(self):
        sealed, _ = step(ready(), SEAL, "seal")
        saved, _ = step(sealed, RETIRE, "owner", "owner")
        old = read(saved)
        again, _ = step(saved, ["Begin", "genesis", "Open", sealed[0][2]], "again", "agent")
        self.assertEqual(read(again), old)
        self.assertEqual(read(again, "again")["details"], ["read", []])
        for role, signal in (("owner", RETIRE), ("runner", SEAL), ("runner", ["RetireTest", "again"]),
                             ("agent", ["RetiredRows", "draft"]), ("owner", ["RetiredRows", "draft"]),
                             ("helper", ["RetiredRows", "draft"]), ("runner", ["CheckRow", "draft", "c"])):
            same, reply = step(again, signal, "late", role)
            self.assertEqual((same, reply["kind"]), (again, "Ignored"))
        state, _ = step(again, ["CheckRow", "again", "a"], "new-a")
        final, _ = step(state, ["RetireTest", "again"], "new-owner", "owner")
        self.assertEqual(read(final)["details"], ["read", []])
        with self.assertRaises(ValueError):
            retired_rows.history(read(final), "read", RUN, "draft", "owner")
        record = retired_rows.history(read(final, "again"), "read", RUN, "again", "new-owner")
        self.assertEqual((record["book"], record["seal"]), ({"a": ["new-a", ["Agreed"]]}, []))

    def test_every_full_table_retains_the_serial_lesson_or_coverage(self):
        for program in candidates("Open"):
            state, _ = step(ready(program, "hgfedcba"), SEAL, "seal")
            retired, _ = step(state, RETIRE, "owner", "owner")
            history = retired_rows.history(read(retired), "read", RUN, "draft", "owner")
            serial = learn.example(program, "Open")
            if serial[0] == "Passed":
                self.assertEqual(history["seal"], ["Covered", "seal"])
            else:
                self.assertEqual(history["seal"], ["Teach", serial[1], "seal"])
                self.assertEqual(history["book"][serial[1]], ["by-" + serial[1], serial])

    def test_reject_relabelled_or_inconsistent_history_including_after_the_witness(self):
        state, _ = step(ready(keys="abcdh"), SEAL, "seal")
        saved, _ = step(state, RETIRE, "owner", "owner")
        reply = read(saved)
        for path, value in (
            (("kind",), "RowSnapshot"), (("effect",), ["AskModel"]), (("details", 0), "another"),
            (("details", 1, 0), "other"), (("details", 1, 1, 0), "again"),
            (("details", 1, 1, 1, 4), "different"), (("details", 1, 1, 2), row_race.ACTIVE),
            (("details", 1, 1, 3, "h", 1), ["Witness", "h", "a", "b", "c", "d"]),
            (("details", 1, 1, 3, "d", 0), "owner"), (("details", 1, 1, 4, 1), "c"),
            (("details", 1, 1, 4, 2), "owner"), (("details", 1, 1, 4, 2), "by-d"),
        ):
            altered = deepcopy(reply)
            part = altered
            for key in path[:-1]:
                part = part[key]
            part[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                retired_rows.history(altered, "read", RUN, "draft", "owner")
