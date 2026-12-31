"""A replacement can retain verified PastPage observations, never a new grant."""
from copy import deepcopy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (activation_race, activation_replay, evidence, model_body, model_flat, model_past, model_past_pair as pair,
               model_past_worker as worker, model_window, test_model_release_race as release)
from .test_activation_race import RUN, URI
from .test_gslt import emitted
from .test_model_past import PAUSES, page_comparison
from .test_model_past_pair import PairFixture, observe, reported_walk
from .test_model_past_worker import observation
from .test_model_release_race import WRITES, compact_size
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
        for i, target, head, positions, sizes in (
            (89, [], 8, [6, 5, 4], (7211, 4994)),
            (105, self.pin, 9, [3, 2, 1], (7502, 5827)),
            (109, self.pin, 9, [6, 5, 4, 3, 2, 1], (7502, 10823)),
        ):
            lookup, *pages = [receipt(trace, j) for j in range(i, i + len(positions) + 1)]
            self.assertEqual(lookup["details"][1][1:3], [target, head])
            self.assertEqual((compact_size(lookup), sum(map(compact_size, pages))), sizes)
            for position, page in zip(positions, pages, strict=True):
                self.assertEqual(page["details"][1], receipt(trace, PAUSES[position - 1])["details"])
        # Separate work by the agent from both recovery routes. Even identical
        # page contents can have different costs in bytes for their reader IDs.
        self.assertEqual(sum(compact_size(receipt(trace, i)) for i in range(93, 104)), 18258)
        self.assertEqual(compact_size(receipt(trace, 104)), 6428)
        self.assertEqual(sum(compact_size(receipt(trace, i)) for i in range(110, 113)), 4994)
        for i in (106, 107, 108):
            delta = compact_size(receipt(trace, i + 7)) - compact_size(receipt(trace, i))
            self.assertEqual(delta, len(row(trace, i + 7)["deploy"]) - len(row(trace, i)["deploy"]))
        self.assertEqual([receipt(trace, i)["kind"] for i in (93, 98, 103)], ["Hear", "Note", "Pause"])
        # An altered owner writer shared by all four readers on both paths
        # still disagrees with the original Pause in the command replay.
        changed = deepcopy(trace)
        for i in (92, 112):
            for view in row(changed, i)["views"].values():
                view["receipts"][0]["details"][1][1][1][2][-1] = "other-owner"
        with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
            self.host.replay(self.result, changed)

    def test_reported_saving_separates_the_skipped_pages_from_the_common_reads(self):
        rows, widths = reported_walk("resume")
        self.assertEqual(len(rows), 115)

        def totals(first, last):
            group = rows[first - 1:last]
            return sum(r[4] for r in group), sum(r[5] for r in group)

        self.assertEqual(totals(1, 115), (38327862, 264947))
        self.assertEqual(totals(1, 88), (31031676, 196329))
        initial = totals(89, 92)
        self.assertEqual(initial, (900787, 12231))
        self.assertEqual(totals(93, 103), (3309153, 18262))
        self.assertEqual(totals(104, 104), (773900, 6434))
        resumed, cold = totals(105, 108), totals(109, 115)
        self.assertEqual(resumed, (924384, 13343))
        self.assertEqual(cold, (1387962, 18348))
        skipped = totals(110, 112)
        self.assertEqual(skipped, (463306, 5001))
        # Compare each page with its other read. The first three were
        # read before the stop, so exclude those deltas from the saving.
        for left, right, difference in (
            (90, 110, (-8, 0)), (91, 111, (-10, 0)), (92, 112, (262, 4)),
            (105, 109, (136, 2)), (106, 113, (0, 0)), (107, 114, (0, 0)), (108, 115, (136, 2)),
        ):
            self.assertEqual(tuple(rows[right - 1][i] - rows[left - 1][i] for i in (4, 5)), difference)
            self.assertEqual(widths[right] - widths[left], difference[1])
        saving = tuple(c - r for c, r in zip(cold, resumed))
        self.assertEqual(saving, (skipped[0] + 272, skipped[1] + 4))
        self.assertEqual(tuple(i - s for i, s in zip(initial, saving)), (437209, 7226))

    def test_reported_schedule_keeps_the_original_pair_across_the_eighth_pause(self):
        rows, widths = reported_walk("resume")
        fit = release.ReleaseRaceTests().fit_table
        host, result = fit(rows, self.fixture, "ModelPastResume", PairFixture, widths=widths)
        trace = host.trace
        pin = [8, host.deploy_id(77), host.deploy_id(79)]
        for batch, target, head in ((89, [], 8), (105, pin, 9), (109, pin, 9)):
            self.assertEqual(receipt(trace, batch)["details"][1][1:3], [target, head])

        # The eighth Pause and the release continuation belong to the new
        # turn and earlier search. Neither supplies a page of this pair.
        self.assertEqual(receipt(trace, 103)["details"], host.emitted_page(8, 103))
        before = list(release.observations(trace, 88))
        after = list(release.observations(trace, 104))
        self.assertEqual([p for p, *_ in before], [7, 6, 5, 4, 3])
        self.assertEqual([p for p, *_ in after], [2])
        saved = {}
        proofs = self.recover_both(trace, saved=saved)
        self.assertEqual((saved["target"], saved["head"], compact_size(saved)), (pin, 8, 12816))
        self.assertEqual(result["request_bytes"], [11000, 9567])
        self.check_live_grants(host, proofs)

        # Match both copies of each page to the emitted Pause and to the
        # original confirmation. Page 4 names the first fresh read at 106.
        self.assertEqual(receipt(trace, 92)["details"][1][1][-1], receipt(trace, 106)["details"][1][0])
        cases = []
        reads = (90, 91, 92, 106, 107, 108)
        for first, cold, record in zip(reads, range(110, 116), before + after, strict=True):
            index, _, offer, (status, send, hold, owner) = record
            position = index - 1  # The first archive slot was a missing reply.
            pause = PAUSES[position - 1]
            page = host.emitted_page(position, pause)
            self.assertEqual(receipt(trace, pause)["details"], page)
            self.assertEqual(page[1][1], ["Did", "send.0", [status, ["Accepted", RUN, offer, send], hold, owner]])
            for batch in (first, cold):
                self.assertEqual(receipt(trace, batch)["details"][1], page)
                cases.append(page_comparison(trace, pause, batch))
        if os.getenv("MORK_BIN"):
            mork = Path(os.environ["MORK_BIN"])
            self.assertEqual(compare_actions(mork, "model_past.mm2", cases), {"Recovered": 12})
            self.assertEqual(compare_actions(mork, "model_past_resume.mm2", [comparison(trace)]), {"Recovered": 1})

    def recover_both(self, trace, *, saved=None):
        """Only the runner reads survive. Check the commands, including the first page after the stop."""
        def walk(first, last, saved, pin):
            batches = iter(range(first, last + 1))

            def peek(commands):
                (role, signal), = commands
                self.assertEqual(role, "runner")
                i = next(batches, None)
                if i is None:
                    self.assertEqual(last, 92)
                    page = saved["pages"][-1][1]["details"][1]
                    self.assertEqual(signal, ["PastPage", model_past.predecessor(*page)])
                    raise InterruptedError
                record = row(trace, i)
                term = worker.command_term(RUN, URI, signal)
                reply = activation_race.agreed(record, evidence.KEYS[role], term, RUN)
                return [(reply, record["deploy"])]

            proofs = worker.cold_notes(RUN, peek, [], capacity=65536, target=pin, joined=True, walk=saved)
            self.assertEqual(list(batches), [])
            return proofs

        if saved is None:
            saved = {}
        with self.assertRaises(InterruptedError):
            walk(89, 92, saved, [])
        pin = saved["target"]
        resumed = walk(105, 108, json.loads(json.dumps(saved)), pin)
        self.assertEqual(resumed, walk(109, 115, None, pin))
        return resumed

    def test_both_recovered_requests_match_the_emitted_steps_and_live_grants(self):
        self.check_live_grants(self.host, self.recover_both(self.host.trace))

    def check_live_grants(self, host, proofs):
        trace = host.trace
        arms = host.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].splitlines()
        ask, = (arm.strip() for arm in arms if '["Step"]' in arm)
        pages = {i: receipt(trace, pause)["details"] for i, pause in enumerate(PAUSES[:6], 1)}
        for proof, position, step in zip(proofs, (8, 7), (77, 64), strict=True):
            heard = receipt(trace, step - 1)["state"][0]
            kind, facts, effect, details = emitted(ask, "agent", heard, ["Step"])
            self.assertEqual((kind, facts, details), ("Ask", receipt(trace, step)["state"][0], []))
            self.assertEqual(effect, ["AskModel", ["Number", proof["number"]], heard[3][1]])
            # A separate ModelHistory before the stop saw the same entry.
            run, pin, slot = original_slot(trace, position)
            history = receipt(trace, WRITES[position] + 3)
            self.assertEqual((run, pin), (history["run"], [position, *proof["key"]]))
            self.assertEqual(history["details"][1], [history["height"], [], position, *slot])
            # Recreate the request from the live worker before Note, using
            # only original Pause writes to expand the linked history.
            before, won, after = (model_past.expand(observation(trace, step + i), pages) for i in (1, 2, 3))
            live = model_flat.live_start(before)
            self.assertEqual(next(live)[3], proof["key"][0])
            request = live.send((won["read"], won["receipt"], after))
            live.close()
            self.assertEqual(proof["position"], position)
            self.assertEqual(proof["key"], [row(trace, step)["deploy"], won["read"]])
            self.assertEqual(proof["key"][0], request["request_id"])
            self.assertEqual(proof["request_body"], request["payload"].hex())
            self.assertEqual(proof["client_response"]["body"],
                             model_body.response_bytes(model_body.reports(won["read"])[0]).hex())

    def test_agreeing_reads_can_change_the_request_or_response_at_the_same_pin(self):
        original = self.recover_both(self.host.trace)
        cases = [comparison(self.host.trace)]
        for index in (0, 1):
            for fault in ("start", "through", "response", "note", "helper"):
                changed = deepcopy(self.host.trace)
                for batch in (89, 105, 109):
                    for view in row(changed, batch)["views"].values():
                        newer, prior = view["receipts"][0]["details"][1][3:]
                        _, note, helper, report = (newer[1], prior[4])[index]
                        if fault == "start":
                            note[1][2][2] += 1
                        elif fault == "through":
                            note[1][1] += 1
                        elif fault == "response":
                            report[0] = model_body.reports(note[1][2][1])[1]
                        elif fault == "note":
                            note[-1] += 1
                        else:
                            helper[2] += 1
                with self.subTest(index=index, fault=fault):
                    recovered = self.recover_both(changed)
                    self.assertEqual(recovered[1 - index], original[1 - index])
                    old, new = original[index], recovered[index]
                    self.assertEqual(new["key"], old["key"])
                    self.assertNotEqual(new, old)
                    self.assertEqual(len(new["request_body"]), len(old["request_body"]))
                    self.assertEqual(new["request_body"] != old["request_body"], fault in ("start", "through"))
                    self.assertEqual(new["client_response"] != old["client_response"], fault == "response")
                    cases.append((comparison(changed)[0], None))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_past_resume.mm2", cases)
            self.assertEqual(counts, {"Recovered": 1, "withheld": 10})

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
        self.assertEqual(counts, {"Recovered": 3, "withheld": 3 * 173})

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to check the two pinned lookups")
    def test_mm2_checks_the_moving_head_and_both_original_grants(self):
        cases = [comparison(self.host.trace)]
        for fault in ("stale", "unpinned", "prior", "decision", "grant"):
            changed = deepcopy(self.host.trace)
            for batch in (89, 105, 109):
                for view in row(changed, batch)["views"].values():
                    lookup = view["receipts"][0]["details"][1]
                    newer, prior = lookup[3:]
                    if fault == "stale" and batch != 89:
                        lookup[2] = prior[2] = 8
                    elif fault == "unpinned" and batch == 109:
                        lookup[1] = []
                    elif fault == "prior" and batch == 109:
                        prior[1][0] = 6
                    elif fault == "decision":
                        prior[5][-1] = "other-owner"
                    elif fault == "grant":
                        # All three snapshots agree, including the link, prior
                        # pin, claim, response and debit. Start 66 still differs.
                        entry = prior[4]
                        newer[0][1] = prior[1][2] = entry[1][1][2][1] = "other-Start"
                        entry[3][0][3] = entry[3][1][3][1] = "other-Start"
            with self.subTest(fault=fault), self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                self.host.replay(self.result, changed)
            cases.append((comparison(changed)[0], None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_past_resume.mm2", cases)
        self.assertEqual(counts, {"Recovered": 1, "withheld": 5})


def original_slot(trace, position):
    """Rebuild either ordinary slot from the writes, without any history lookup."""
    step_batch = WRITES[position] - 7
    previous = WRITES[position - 1] - 7
    link = [row(trace, i)["deploy"] for i in (previous, previous + 2)]
    event, step, start, send = (row(trace, step_batch + i)["deploy"] for i in (-1, 0, 2, 5))
    ask, grant, confirmed, note, helper = (receipt(trace, step_batch + i) for i in (0, 2, 3, 4, 5))
    facts, store, (_, question, priority, through, _, recipe) = ask["state"]
    number = facts[4][1]
    fields = [priority, through, [worker.A, start, grant["height"]], recipe]
    context = ["Context", store, question, facts[3][1]]
    base = confirmed["details"][2][1]
    offer = note["state"][2][1]

    # This script submits the spaced response. Check the exact term in
    # the four simulated block views before using that spelling as evidence.
    body = model_body.reports(start)[0]
    target = [store[1], recipe]
    answer = ["AnswerModel", number, event, step, target, start, ["Wants", "open_tasks"], body]
    for offset, role, signal in (
        (0, "agent", ["Step"]), (2, "runner", ["StartModel", number, event, step, target]),
        (4, "runner", answer), (5, "helper", ["Start", offer]),
    ):
        activation_race.check_inclusion(row(trace, step_batch + offset), evidence.KEYS[role],
                                        worker.command_term(ask["run"], URI, signal))
    record = ["ModelNote", fields, base, context, offer, note["details"][2], note["height"]]
    delivery = ["helper", send, helper["height"]]
    debit = [event, 1, 2, [step, start], []]
    return ask["run"], [position, step, start], [link, [step, record, delivery, [body, debit]]]


def comparison(trace):
    """Intern whole terms, keeping the next checkpoint separate for the MM2 join."""
    atoms = {}

    def atom(value):
        return atoms.setdefault(json.dumps(value), f"x{len(atoms)}")

    def count(value):
        return str(value) if type(value) is int else "Invalid"

    # Build the expected pins from the two settled Starts, independently
    # of all three PastPair replies. Only the stop may select the head.
    grant, prior_grant, recorded = (receipt(trace, i) for i in (79, 66, 71))
    start, _, _, step, *_ = grant["details"]
    won, _, _, old, *_ = prior_grant["details"]
    root = receipt(trace, 80)["details"][2][2][2][3][-1]
    facts = [
        ("Grant", *map(atom, (grant["run"], step, start, root, [8, step, start]))),
        ("Prior", *map(atom, (prior_grant["run"], [7, old, won], [old, won]))),
        ("Written", "Current", *map(atom, original_slot(trace, 8))),
        ("Written", "Prior", *map(atom, original_slot(trace, 7))),
        ("Recorded", atom(recorded["run"]), atom(["OwnerConfirmed", *recorded["details"]])),
    ]
    for kind, batch in (("Stopped", 89), ("Resumed", 105), ("Cold", 109)):
        reply = receipt(trace, batch)
        at, target, head, (link, current), prior = reply["details"][1]
        ask, note, _, _ = current
        when, previous, observed, before, entry, statement = prior
        facts.extend([
            ("Executed", kind, atom(reply["height"])),
            ("Lookup", kind, atom(reply["run"]), "Latest" if target == [] else atom(target),
             atom(at), count(head), atom(ask), atom(note[1][2][1]), atom(note[3][3][-1]),
             atom(link), atom([link, current])),
            ("ReadBack", kind, atom(when), count(observed), atom(previous),
             atom([entry[0], entry[1][1][2][1]]), atom(statement), atom([before, entry])),
        ])

    def page(cursor, rows):
        previous = rows[-1]
        return atom(cursor), atom(rows), atom(previous) if previous[0] == "Checkpoint" else "Seed"

    for i, batch in enumerate((90, 91, 92, 106, 107, 108)):
        facts.append(("Sealed", *page(*receipt(trace, PAUSES[5 - i])["details"])))
        facts.append(("Page", "Saved" if i < 3 else "Fresh", *page(*receipt(trace, batch)["details"][1])))
        facts.append(("Reread", *page(*receipt(trace, 110 + i)["details"][1])))
    return facts, ("Recovered", atom(step), atom(start), atom(receipt(trace, 106)["details"][1][0]))
