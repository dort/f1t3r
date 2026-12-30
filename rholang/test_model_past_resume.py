"""A replacement can retain verified PastPage observations, never a new grant."""
from copy import deepcopy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (activation_race, activation_replay, evidence, model_past, model_past_pair as pair,
               model_past_worker as worker, model_window)
from .test_activation_race import RUN, URI
from .test_model_past import PAUSES
from .test_model_past_pair import PairFixture, observe
from .test_model_release_race import compact_size
from .test_model_return import broken_relay_evidence
from .test_trial_check import receipt, row


class ResumeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = pair.fixture(RUN, evidence.KEYS)
        cls.enterClassContext(patch.object(model_window, "repaired", return_value=cls.fixture[1][:6]))
        cls.host = PairFixture(cls.fixture)
        cls.result = cls.host.run("ModelPastResume")
        cls.pin = [8, *cls.host.earlier[4][1]]

    def read(self, walk, *, joined=True, stop=None, pin=None, start=200, edit=None, capacity=65536):
        state = self.host.earlier if stop else self.host.state
        self.signals = []

        def peek(commands):
            (role, signal), = commands
            self.assertEqual(role, "runner")
            worker.command_term(RUN, URI, signal)
            if signal[0] == "PastPage" and signal[1][1] == stop:
                raise InterruptedError
            self.signals.append(signal)
            reply, writer = observe(state, signal, start + len(self.signals))
            if edit:
                edit(reply)
            return [(reply, writer)]

        return worker.cold_notes(RUN, peek, [], capacity=capacity, target=pin, joined=joined, walk=walk)

    def interrupted(self, stop=3, *, joined=True):
        walk = {}
        with self.assertRaises(InterruptedError):
            self.read(walk, stop=stop, start=100, joined=joined)
        self.assertEqual(walk["target"], self.pin)
        self.assertEqual(len(walk["pages"]), 6 - stop)
        return json.loads(json.dumps(walk))

    def test_every_cut_before_and_after_the_last_page(self):
        expected = self.read(None, pin=self.pin)
        for first in (False, True):
            for last in (False, True):
                for stop in range(6, 0, -1):
                    saved = self.interrupted(stop, joined=first)
                    self.assertEqual(self.read(saved, joined=last, pin=self.pin), expected)
                    self.assertEqual([pin[1] for kind, pin in self.signals if kind == "PastPage"],
                                     list(range(stop, 0, -1)))
                    # A stop after page one but before completing either proof.
                    self.assertEqual(self.read(saved, joined=last, pin=self.pin, start=300), expected)
                    self.assertEqual(len(self.signals), 2 - int(last))

    def test_no_skips_duplicates_or_relabelled_pages(self):
        original = self.interrupted()
        for i in range(3):
            for action in ("skip", "repeat", "swap"):
                saved = deepcopy(original)
                pages = saved["pages"]
                if action == "skip":
                    del pages[i]
                elif action == "repeat":
                    pages.insert(i, pages[i])
                else:
                    pages[i], pages[i - 1] = pages[i - 1], pages[i]
                if action == "skip" and i == 2:
                    # Losing the tail is just an earlier stop. Read that page again.
                    self.read(saved, pin=self.pin)
                    self.assertEqual(self.signals[1][1][1], 4)
                else:
                    with self.subTest(action=action, i=i), self.assertRaises(ValueError):
                        self.read(saved, pin=self.pin)
                    self.assertEqual(len(self.signals), 1)
            for path, value in (
                ((0,), "new-reader"), ((1, "run"), "0" * 32), ((1, "kind"), "ModelHistory"),
                ((1, "effect"), ["Start"]), ((1, "details", 0), "new-reader"),
                ((1, "details", 1, 0, 1), True), ((1, "details", 1, 0, 2), 0),
                ((1, "details", 1, 0, 3), "new-pause"), ((1, "details", 1, 1, -1, 1), 1),
                ((1, "details", 1, 1, -1, 3), "new-predecessor"),
                ((1, "details", 1, 1, 1, 2, 1, 2, 5), "other-repair"),
            ):
                saved = deepcopy(original)
                node = saved["pages"][i]
                for field in path[:-1]:
                    node = node[field]
                node[path[-1]] = value
                # Exercise the cursor and reader checks independently of
                # accidental damage to a single saved receipt.
                page = saved["pages"][i]
                page[2] = model_past.page_checksum(*page[:2])
                with self.subTest(i=i, path=path), self.assertRaises(ValueError):
                    self.read(saved, pin=self.pin)

    def test_damage_behind_an_unchanged_cursor_or_a_matching_internal_link(self):
        original = self.interrupted()
        for change in ("owner", "link", "checksum"):
            saved = deepcopy(original)
            pages = saved["pages"]
            if change == "owner":
                pages[2][1]["details"][1][1][1][2][-1] = "other-owner"
            elif change == "link":
                # Both ends of the link agree. Neither frozen Note names
                # this older Pause directly.
                pages[1][1]["details"][1][1][-1][3] = pages[2][1]["details"][1][0][3] = "other-pause"
            else:
                pages[2][2] = pages[1][2]
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "damaged saved Past read"):
                self.read(saved, pin=self.pin)
            self.assertEqual(len(self.signals), 1)

    def test_wrong_archive_or_reader_cannot_finish_an_interrupted_walk(self):
        original = self.interrupted()
        for path, value in (
            (("target", 0), 9), (("target", 1), "unrelated-Step"), (("target", 2), "unrelated-Start"),
            (("run",), "0" * 32), (("slots", 0, 0, 1), "other-grant"), (("slots", 1, 1, 0), "other-Step"),
            (("height",), 2300), (("head",), 10), (("head",), True), (("pages", 0), []),
        ):
            saved = deepcopy(original)
            node = saved
            for field in path[:-1]:
                node = node[field]
            node[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.read(saved, pin=self.pin)
            self.assertEqual(len(self.signals), 1)
        with self.assertRaises(ValueError):
            self.read(deepcopy(original))  # looking up the new head instead of the old position
        for writer in (original["lookups"][0], original["pages"][0][0], self.pin[-1], "peek-202"):
            saved = deepcopy(original)
            saved["pages"][1][0] = saved["pages"][1][1]["details"][0] = writer
            saved["pages"][1][2] = model_past.page_checksum(writer, saved["pages"][1][1])
            with self.subTest(writer=writer), self.assertRaises(ValueError):
                self.read(saved, pin=self.pin)
        with self.assertRaisesRegex(ValueError, "exceeds reader capacity"):
            self.read(deepcopy(original), pin=self.pin, capacity=1000)

    def test_lost_or_wrong_first_new_reply_cannot_extend_the_prefix(self):
        for failure in ("absent", "other", "broken"):
            saved = self.interrupted()
            before = deepcopy(saved["pages"])

            def damage(reply):
                if reply["kind"] == "PastPage":
                    if failure == "absent":
                        reply["details"][1] = []
                    elif failure == "other":
                        reply["details"][1][0][-1] = "other-pause"
                    else:
                        reply["details"][1][1][-1][1] = 1

            with self.subTest(failure=failure), self.assertRaises(ValueError):
                self.read(saved, pin=self.pin, edit=damage)
            self.assertEqual(saved["pages"], before)
            self.assertEqual(len(self.signals), 2)
            self.assertEqual(self.read(saved, pin=self.pin, start=300), self.read(None, pin=self.pin))

    def test_switching_routes_cannot_drop_a_disagreeing_private_confirmation(self):
        def change(reply):
            if reply["kind"] == "PastPair":
                reply["details"][1][4][5][-1] = "different-owner"

        for stop in (6, 3):
            saved = {}
            with self.assertRaises(InterruptedError):
                self.read(saved, stop=stop, start=100, edit=change)
            for joined in (True, False):
                with self.subTest(stop=stop, joined=joined), self.assertRaises(ValueError):
                    self.read(deepcopy(saved), pin=self.pin, joined=joined)

    def test_replay_both_sides_of_a_new_turn_against_the_empty_replacement(self):
        trace = self.host.trace
        self.assertEqual(self.host.replay(self.result, trace), self.result)
        self.assertEqual(self.result["observations"], 115)
        self.assertEqual(self.result["position"], 8)
        self.assertEqual(self.result["retained"], 3)
        self.assertEqual(self.result["request_bytes"], [11002, 9563])
        self.assertEqual(self.result["grants"], [[self.host.deploy_id(i) for i in pair]
                                                 for pair in ((77, 79), (64, 66))])
        self.assertEqual(self.result["heights"], [[row(trace, i)["deploy"], receipt(trace, i)["kind"],
                                                   receipt(trace, i)["height"]] for i in range(2, 116)])
        for i, target, head, positions, total in (
            (89, [], 8, [6, 5, 4], 12205),
            (105, self.pin, 9, [3, 2, 1], 13329),
            (109, self.pin, 9, [6, 5, 4, 3, 2, 1], 18325),
        ):
            lookup, *pages = [receipt(trace, j) for j in range(i, i + len(positions) + 1)]
            self.assertEqual(lookup["details"][1][1:3], [target, head])
            self.assertEqual(sum(map(compact_size, [lookup, *pages])), total)
            for position, page in zip(positions, pages, strict=True):
                self.assertEqual(page["details"][1], receipt(trace, PAUSES[position - 1])["details"])
        self.assertEqual([receipt(trace, i)["kind"] for i in (93, 98, 103)], ["Hear", "Note", "Pause"])
        # An altered owner writer shared by all four readers on both paths
        # still disagrees with the original Pause in the command replay.
        changed = deepcopy(trace)
        for i in (92, 112):
            for view in row(changed, i)["views"].values():
                view["receipts"][0]["details"][1][1][1][2][-1] = "other-owner"
        with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
            self.host.replay(self.result, changed)

    def test_pending_page_is_not_the_scripted_interruption(self):
        for pending in (92, 106):
            host = PairFixture(self.fixture)

            def submit(commands):
                return host.submit(commands, pending_queue=1 if host.batch == pending - 1 else None)

            with self.assertRaisesRegex(ValueError, "DEPLOY_STATE_PENDING"):
                activation_race.exercise(RUN, evidence.KEYS, "ModelPastResume", submit)
            self.assertEqual(host.batch, pending)
            with TemporaryDirectory() as tmp:
                host.save(Path(tmp), host.trace, scenario="ModelPastResume", refused="pending")
                stopped = activation_replay.diagnose(Path(tmp))
                self.assertEqual(stopped["last_complete_batch"], pending - 1)
                self.assertNotIn("grants", stopped)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare both walks with the six Pause writes")
    def test_mm2_needs_all_six_pages_including_the_link_at_the_interruption(self):
        cases = []
        for first in (100, 810, 1100):
            host = self.host if first == 1100 else PairFixture(self.fixture, first)
            if host is not self.host:
                host.run("ModelPastResume")
            facts, expected = comparison(host.trace)
            cases.append((facts, expected))
            cases.extend(broken_relay_evidence(facts))
            # Alter the rows the same way in both reads but leave the
            # independent write intact, on either side of the stop.
            for name, _, rows, _ in (fact for fact in facts if fact[0] == "Sealed"):
                cases.append(([tuple("changed" if x == rows else x for x in fact)
                               if fact[0] != name else fact for fact in facts], None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_past_resume.mm2", cases)
        self.assertEqual(counts, {"Recovered": 3, "withheld": 3 * 110})


def comparison(trace):
    """Intern whole terms, keeping the next checkpoint separate for the MM2 join."""
    atoms = {}

    def atom(value):
        return atoms.setdefault(json.dumps(value), f"x{len(atoms)}")

    start, _, _, step, *_ = receipt(trace, 79)["details"]
    root = receipt(trace, 80)["details"][2][2][2][3][-1]
    facts = [("Grant", *map(atom, (receipt(trace, 79)["run"], step, start, root)))]
    for kind, batch in (("Stopped", 89), ("Resumed", 105), ("Cold", 109)):
        reply = receipt(trace, batch)
        _, target, head, newer, prior = reply["details"][1]
        ask, note, _, _ = newer[1]
        pin = target or [head, ask, note[1][2][1]]
        facts.append((kind, *map(atom, (reply["run"], *pin, note[3][3][-1], [newer, prior[3:]]))))

    def page(cursor, rows):
        previous = rows[-1]
        return atom(cursor), atom(rows), atom(previous) if previous[0] == "Checkpoint" else "Seed"

    for i, batch in enumerate((90, 91, 92, 106, 107, 108)):
        facts.append(("Sealed", *page(*receipt(trace, PAUSES[5 - i])["details"])))
        facts.append(("Page", "Saved" if i < 3 else "Fresh", *page(*receipt(trace, batch)["details"][1])))
        facts.append(("Reread", *page(*receipt(trace, 110 + i)["details"][1])))
    return facts, ("Recovered", atom(step), atom(start), atom(receipt(trace, 106)["details"][1][0]))
