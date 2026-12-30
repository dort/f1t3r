"""A replacement can retain verified PastPage observations, never a new grant."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from . import evidence, model_past_pair as pair, model_past_worker as worker, model_window
from .test_activation_race import RUN, URI
from .test_model_past_pair import PairFixture, observe


class ResumeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = pair.fixture(RUN, evidence.KEYS)
        cls.enterClassContext(patch.object(model_window, "repaired", return_value=cls.fixture[1][:6]))
        cls.host = PairFixture(cls.fixture)
        cls.host.run("ModelPastPair")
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
                with self.subTest(i=i, path=path), self.assertRaises(ValueError):
                    self.read(saved, pin=self.pin)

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
