"""An interrupted reader misses a rollback, a new MM2 comparison and a model turn."""
from copy import deepcopy
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, evidence, flat_batch, model_body, model_clients, model_encoding_worker, model_flat,
               model_past_pair, model_past_repair as repair, model_past_repair_worker as worker,
               model_past_worker as past, model_release_race, model_window, task_package, test_model_past_worker)
from .test_activation_race import RUN, URI
from .test_gslt import emitted
from .test_model_past_pair import PairFixture
from .test_model_release_race import ReleaseFixture, compact_size
from .test_model_return import broken_relay_evidence
from .test_task_package import control, ready
from .test_trial_check import receipt


def issue(model, state, role, command, writer, height):
    past.command_term(RUN, URI, command)
    return model.transition(state, role, test_model_past_worker.linked(command), writer,
                            run=RUN, height=height, preferred=past.A)


def peek(state, command, writer, height, role="runner"):
    kind, same, effect, details = issue(repair.MODEL, state, role, command, writer, height)
    if same != state or effect != ["Quiet"]:
        raise AssertionError("recovery changed the turn")
    return model_flat.pack(dict(run=RUN, kind=kind, effect=effect, details=details, height=height))


class Reads:
    def __init__(self, state, start=3000, stop=None, edit=None):
        self.state, self.start, self.stop, self.edit = state, start, stop, edit
        self.commands, self.receipts = [], []

    def __call__(self, commands):
        (role, signal), = commands
        if role != "runner" or signal[0] not in ("RepairLink", "PastPair", "ModelHistory", "PastPage"):
            raise AssertionError("unexpected recovery command")
        if signal[0] == "PastPage" and signal[1][1] == self.stop:
            raise InterruptedError
        height = self.start + len(self.commands)
        writer = f"reader-{height}"
        reply = peek(self.state, signal, writer, height)
        if self.edit:
            self.edit(signal, reply)
        self.commands.append(signal)
        self.receipts.append(reply)
        return [(reply, writer)]


class RepairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        seed = model_window.repaired(RUN)
        cls.enterClassContext(patch.object(model_window, "repaired", return_value=seed))
        cls.source, initial = repair.fixture(RUN, model_clients.KEYS)
        # Fork at the end of the original eight turns. The two controls
        # use the same writers and heights, with and without checkpoints.
        host = PairFixture(model_past_pair.fixture(RUN, evidence.KEYS))
        assert host.state == initial
        host.run("ModelPastPair")
        full = ReleaseFixture(model_release_race.fixture(RUN, evidence.KEYS))
        full.run("ModelRelease")
        cls.host = host
        cls.before, cls.whole = host.state, full.state
        cls.before_grant = receipt(host.trace, 93)["details"][2]
        cls.before_note = receipt(host.trace, 94)["details"]
        cls.original = past.cold_notes(RUN, Reads(cls.before, 2100), [], capacity=65536, joined=True)
        _, _, _, actors, rows = control()
        cls.lesson = [(actors[row["signer"]], model_flat.pack(row["signal"]), row["deploy"], row["receipt"]["kind"])
                      for row in rows[131:178]]

    def change(self, mode="Augment", late=None, *, extended=None):
        state, full, height = (self.before, self.whole, 2200) if extended is None else (extended, None, 22000)
        count = state[4][0]
        self.steps = {}

        def apply(actor, command, writer, expected, *, same_height=False):
            nonlocal state, full, height
            if not same_height:
                height += 1
            kind, state, effect, details = issue(repair.MODEL, state, actor, command, writer, height)
            self.assertEqual(kind, expected, writer)
            if full is not None:
                tag, full, _, _ = issue(model_release_race.MODEL, full, actor, command, writer, height)
                self.assertEqual(tag, expected, writer)
            self.steps[writer] = state
            return details

        def delayed():
            first = state[5][1][0][1]
            tag, decision, empty, assignment = state[4][2][first]
            _, n, event, step, base, start, *_ = model_flat.pack(decision[2])
            answer = ["AnswerModel", n, event, step, [base, assignment[2]], start,
                      ["Wants", "open_tasks"], model_body.reports(start)[0]]
            before = state
            # Keep the original Ask and Start heights fixed across orders.
            # Those heights are part of the bytes the worker must recover.
            self.assertEqual(empty, [])
            apply("clientB", answer, "wrong-client", "Ignored", same_height=True)
            details = apply(past.A, answer, "delayed", "LateAnswer", same_height=True)
            self.assertEqual(state[:4] + state[5:], before[:4] + before[5:])
            self.assertEqual(state[4], [*before[4][:2], {**before[4][2], first: [tag, decision, details, assignment]},
                                         before[4][3]])
            apply(past.A, answer, "duplicate", "Ignored", same_height=True)

        # The intervening local query and lesson add five questions and
        # two Pause pages. Neither gets an entry in the model archive.
        offset = model_flat.pack(state[0][2][1])[1] - 9
        for actor, signal, writer, expected in self.lesson:
            if signal[0] in ("Event", "Answer"):
                signal = [signal[0], ["Number", signal[1][1] + offset], *signal[2:]]
            apply(actor, signal, writer, expected)
            if writer == late:
                delayed()
        self.assertEqual((len(state[-1]), state[4][0]), (count + 1, count))
        for who in task_package.WORKERS[:2]:
            apply(who, ready(state, who), who + "-ready", "Reported")
        apply("owner", ["Decide", *state[2][2][1:3], mode], "adopt", "Adopted")
        if late == "adopt":
            delayed()
        n = model_flat.pack(state[0][2][1])
        apply("agent", ["Event", n, "adopt", "query-send"], "input", "Hear")
        apply("agent", ["Step"], "question", "Ask")
        args = [n, "input", "question", ["adopt", state[2][-1]]]
        apply(past.A, ["StartModel", *args], "start", "ModelStarted")
        if late == "start":
            delayed()
        answer = ["AnswerModel", *args, "start", ["Wants", "open_tasks"], model_body.reports("start")[1]]
        self.new_note = apply(past.A, answer, "answer", "Note")
        apply("helper", ["Start", model_flat.pack(state[2][1])], "send", "Started")
        if late == "send":
            delayed()
        return state, full

    def interrupt(self, stop=4, joined=True):
        walk = {}
        with self.assertRaises(InterruptedError):
            past.cold_notes(RUN, Reads(self.before, 2050, stop), [], capacity=65536, joined=joined, walk=walk)
        self.assertEqual(len(walk["pages"]), 7 - stop)
        return json.loads(json.dumps(walk))

    def whole_history(self, state, pin):
        kind, same, effect, details = issue(model_release_race.MODEL, state, "runner", ["ModelHistory", pin],
                                            "reference", 3100)
        self.assertEqual(same, state)
        reply = model_flat.pack(dict(run=RUN, kind=kind, effect=effect, details=details))
        proof = model_flat.recover(receipt=reply, run=RUN, read="reference", target=pin)
        return flat_batch.encode(proof, counters=False)

    def test_each_mode_and_every_cut_against_the_complete_history(self):
        for mode in ("Augment", "Replace"):
            state, full = self.change(mode)
            cold = Reads(state)
            result = worker.recover(RUN, cold, [], capacity=65536)
            new, old, earlier = result
            self.assertEqual((old, earlier), self.original)
            self.assertEqual([p["position"] for p in result], [10, 9, 8])
            self.assertEqual([p["number"] for p in result], [29, 22, 20])
            self.assertEqual([len(p["context"][3]) for p in result], [51, 40, 36])
            self.assertEqual([p["spent"] for p in result], [1, 1, 1])
            self.assertEqual(old["value"], ["Ids", ["A", "C"]])
            revised = ["Ids", ["A", "C", "D"]]
            expected = (["Ids", ["A", "D"]], revised) if mode == "Augment" else (revised, [])
            self.assertEqual((new["value"], new["prediction"]), expected)
            for proof in result:
                self.assertEqual(proof, self.whole_history(full, [proof["position"], *proof["key"]]))
                self.assertIsNone(proof["provider"])
            self.assertEqual([len(bytes.fromhex(p["request_body"])) for p in result], [14342, 12457, 11002])
            self.assertEqual(len(cold.commands), 12)
            cold_bytes = sum(map(compact_size, cold.receipts))
            self.assertEqual(cold_bytes, 23719 if mode == "Augment" else 23704)
            for joined in (False, True):
                for stop in range(1, 8):
                    saved, resumed = self.interrupt(stop, joined), Reads(state)
                    self.assertEqual(worker.recover(RUN, resumed, [], capacity=65536, walk=saved), result)
                    self.assertEqual(cold_bytes - sum(map(compact_size, resumed.receipts)), (7 - stop) * 1535)
                    self.assertEqual(resumed.commands[:2], [["RepairLink", []], ["PastPair", [9, *old["key"]]]])
                    self.assertEqual([c[1][1] for c in resumed.commands[2:]], [*range(stop, 0, -1), 10, 9, 8])

    def test_frozen_requests_across_the_repair_after_question_256(self):
        # Fork at batch 100, before the host spends any IDs on its own cold reads.
        turns = test_model_past_worker.WorkerTests().extended_turns(self.host)
        state, grants = next((s, g) for turn, s, _, g, _ in turns if turn == 126)
        walk = {}
        with self.assertRaises(InterruptedError):
            past.cold_notes(RUN, Reads(state, 18000, 63), [], capacity=1_000_000, joined=True, walk=walk)
        self.assertEqual((walk["head"], len(walk["pages"]), compact_size(walk)), (127, 62, 107098))
        for mode in ("Augment", "Replace"):
            after, _ = self.change(mode, extended=state)
            reads = Reads(after, 23000)
            current, old, earlier = worker.recover(RUN, reads, [], capacity=1_000_000,
                                                   walk=json.loads(json.dumps(walk)))
            self.assertEqual((old, earlier), (grants[126], grants[125]))
            self.assertEqual([cmd[1][1] for cmd in reads.commands[2:]], [*range(63, 0, -1), 128, 127, 126])
            self.assertEqual((current["position"], current["number"]), (128, 265))
            cold = Reads(after, 23000)
            self.assertEqual(worker.recover(RUN, cold, [], capacity=1_000_000), (current, old, earlier))
            self.assertEqual((len(cold.commands), len(reads.commands)), (130, 68))
            self.assertEqual(sum(map(compact_size, cold.receipts)) - sum(map(compact_size, reads.receipts)), 95655)
            # Reconstruct from the original winning state, three Pause
            # writes and the undivided preceding prompt, using the old wire grammar.
            grant = peek(self.steps["start"], ["QueryAttempt"], "grant", 22400)["details"][2]
            fields, _, wait = grant
            rows = wait[2][3]
            for position in (128, 127, 126):
                cursor, entries = model_flat.pack(after[-1][position])
                self.assertEqual(rows.pop(), cursor)
                rows.extend(entries)
            self.assertEqual(rows.pop(), model_flat.pack(state[-1][125][0]))
            rows.extend(grants[126]["context"][3][1:])
            request = model_encoding_worker.reconstruct(RUN, test_model_past_worker.linked(wait),
                                                       fields[:3], fields[3])
            self.assertEqual(current["request_body"], request["payload"].hex())
            self.assertEqual(current["context"], wait[2])

    def finish(self, state):
        offer = model_flat.pack(state[2][1])
        for i, (role, command, kind) in enumerate((
            ("owner", ["Unknown", offer, "send"], "Held"),
            ("owner", ["Confirm", "finish-0", [["Accepted", RUN, offer, "send"]]], "Recorded"),
            ("agent", ["Step"], "Ask"),
            ("helper", ["Answer", ["Number", 30], ["Rests"]], "Pause"),
        )):
            actual, state, *_ = issue(repair.MODEL, state, role, command, f"finish-{i}", 2400 + i)
            self.assertEqual(actual, kind)
        return state

    def test_follow_the_repair_after_another_note_moves_the_head(self):
        for mode in ("Augment", "Replace"):
            state, _ = self.change(mode)
            expected = worker.recover(RUN, Reads(state), [], capacity=65536)
            later = self.finish(state)
            n = ["Number", 31]

            def advance_turn(role, command, writer, kind, height):
                nonlocal later
                actual, later, *_ = issue(repair.MODEL, later, role, command, writer, height)
                self.assertEqual(actual, kind)

            advance_turn("agent", ["Event", n, "adopt", "query-send"], "next-0", "Hear", 2410)
            advance_turn("agent", ["Step"], "next-1", "Ask", 2411)
            args = [n, "next-0", "next-1", ["adopt", later[2][-1]]]
            advance_turn(past.A, ["StartModel", *args], "next-2", "ModelStarted", 2412)
            advance_turn(past.A, ["AnswerModel", *args, "next-2", ["Wants", "open_tasks"],
                                  model_body.reports("next-2")[1]], "next-3", "Note", 2413)
            advance_turn("helper", ["Start", model_flat.pack(later[2][1])], "next-send", "Started", 2414)
            history = peek(later, ["ModelHistory", []], "head", 2500)["details"][1]
            pin = [history[2] - 1, *history[3]]
            self.assertEqual(pin, [10, *expected[0]["key"]])
            for wrong in ([], [11, *pin[1:]], [10, "next-1", pin[2]], [10, pin[1], "next-2"]):
                self.assertEqual(peek(later, ["RepairLink", wrong], "read", 2600)["details"][1], [])
            # Lose the replacement during the final three pages. Its successor
            # can find the repair from a fresh head even without a saved key.
            saved = self.interrupt()
            with self.assertRaises(InterruptedError):
                worker.recover(RUN, Reads(state, 2300, 9), [], capacity=65536, walk=saved)
            again = Reads(later)
            self.assertEqual(worker.recover(RUN, again, [], capacity=65536, walk=json.loads(json.dumps(saved)),
                                            target=pin), expected)
            self.assertEqual(again.commands[:2], [["RepairLink", pin], ["PastPair", expected[0]["earlier"]]])
            self.assertEqual([c[1][1] for c in again.commands[2:]], [10, 9, 8])
            # The head may advance after any read. Finish the selected snapshot.
            for cut in range(1, 9):
                batch = Reads(state, 2300)

                def advance(commands):
                    if len(batch.commands) == cut:
                        batch.state, batch.start = later, 2600
                    return batch(commands)

                self.assertEqual(worker.recover(RUN, advance, [], capacity=65536, walk=self.interrupt()), expected)
                self.assertIs(batch.state, later)

    def test_link_matches_two_decisions_and_the_archived_send_after_another_rollback(self):
        for mode in ("Augment", "Replace"):
            state, _ = self.change(mode)
            for name in ("local-134", "local-147", "local-178", "adopt", "start", "answer"):
                self.assertEqual(peek(self.steps[name], ["RepairLink", []], "read", 3000)["details"], ["read", []])
            # Two extra Pauses broke the ordinary one-page-per-outcome relation.
            self.assertEqual(peek(state, ["PastPair", []], "read", 3000)["details"], ["read", []])
            result = worker.recover(RUN, Reads(state), [], capacity=65536)
            state = self.finish(state)
            kind, state, *_ = issue(repair.MODEL, state, "owner", ["Rollback", "adopt"], "finish-4", 2404)
            self.assertEqual(kind, "Restored")
            self.assertEqual(state[1][:2], [5, "finish-4"])
            self.assertEqual(worker.recover(RUN, Reads(state), [], capacity=65536, walk=self.interrupt()), result)
            current = peek(state, ["ModelHistory", []], "head", 3000)["details"][1]
            key = [9, *current[3]]
            prior = peek(state, ["ModelHistory", key], "reader", 3000)["details"][1]
            send = prior[4][2][1]
            confirm = peek(state, ["PastPage", state[-1][8][0]], "page", 3000)["details"][1][1][1][2]
            self.assertEqual(confirm[1][3], send)
            choices = [peek(state, ["Decision", ticket], "decision-" + ticket, 3000)["details"][2]
                       for ticket in ("local-84", "local-169")]
            link = peek(state, ["RepairLink", []], "link", 3000)["details"][1]
            self.assertEqual(link, [3000, 10, current[3:], ["OwnerConfirmed", send, *confirm[2:]], *choices, []])

    def test_old_answer_stays_with_the_released_attempt(self):
        for mode in ("Augment", "Replace"):
            control, _ = self.change(mode)
            expected = worker.recover(RUN, Reads(control), [], capacity=65536)
            for when in ("local-132", "local-134", "local-161", "local-178", "adopt", "start", "send"):
                state, _ = self.change(mode, late=when)
                self.assertEqual(state[:4] + state[5:], control[:4] + control[5:])
                self.assertEqual(state[4][3], ["input", 1, 2, ["question", "start"], []])
                self.assertEqual(state[5][2][3][1][1], 2)
                self.assertEqual(worker.recover(RUN, Reads(state), [], capacity=65536, walk=self.interrupt()), expected)

    def test_authority_missing_slots_and_unrelated_decisions(self):
        state, _ = self.change()
        for role in model_clients.KEYS.keys() - {"runner"}:
            self.assertEqual(peek(state, ["RepairLink", []], "read", 3000, role)["kind"], "Ignored")
        for index, key in ((5, 10), (5, 9), (-2, (self.original[0]["note"], self.original[0]["delivery"][1]))):
            changed = deepcopy(state)
            del changed[index][key]
            self.assertIsNone(issue(repair.MODEL, changed, "runner", ["RepairLink", []], "read", 3000))
            self.assertEqual(peek(changed, ["PastPage", changed[-1][10][0]], "page", 3001)["kind"], "PastPage")
            hold = ["Unknown", model_flat.pack(changed[2][1]), "send"]
            self.assertEqual(issue(repair.MODEL, changed, "owner", hold, "hold", 3002)[0], "Held")
        broken = deepcopy(state)
        broken[5][9][1] = []  # The preceding Note must itself point back to the interrupted pair.
        self.assertEqual(peek(broken, ["RepairLink", []], "read", 3000)["details"][1], [])
        for ticket in ("local-84", "local-169"):
            for index in (None, 0, 1, 2, 3, 4):
                changed = deepcopy(state)
                if index is None:
                    del changed[3][ticket]
                else:
                    changed[3][ticket][index] = "unrelated"
                self.assertEqual(peek(changed, ["RepairLink", []], "read", 3000)["details"][1], [])

    def test_reject_changed_decisions_pages_and_reused_writers(self):
        state, _ = self.change()
        for which, path, value in (
            ("RepairLink", (0,), 2999), ("RepairLink", (1,), 11), ("RepairLink", (6,), [10, "question", "start"]),
            ("RepairLink", (2, 0, 1), "other-start"), ("RepairLink", (2, 1, 1, 5), []),
            ("RepairLink", (2, 1, 1, 4, 7), ["Ids", ["A", "C", "D"]]),
            ("RepairLink", (2, 1, 3, 1, 1), 2), ("RepairLink", (3, 1), "earlier-send"),
            ("RepairLink", (3, 3), "other-owner"), ("RepairLink", (4, 3, 0), True),
            ("RepairLink", (5, 0, 3), "Replace"), ("RepairLink", (5, 3, 1), "local-20"),
            (10, (1, 1, 2, 2), "other-check"), (10, (1, 2, 2, 2), "local-173"),
            (10, (1, 2, 2, 5, 1), "waiting"), (10, (1, 4, 2), 42),
            (9, (1, 1, 2), ["Ids", ["A"]]), (9, (1, 3, 3), "other-pause"),
            (8, (1, 1, 2, 1, 2, 5), "adopt"), (8, (1, 4, 3), "other-root"),
        ):
            def edit(signal, reply):
                if (signal[1][1] if signal[0] == "PastPage" else signal[0]) == which:
                    item = reply["details"][1]
                    for field in path[:-1]:
                        item = item[field]
                    item[path[-1]] = value

            with self.subTest(which=which, path=path), self.assertRaises(ValueError):
                worker.recover(RUN, Reads(state, edit=edit), [], capacity=65536, walk=self.interrupt())
        for key, value in (("head", 11), ("height", 3001)):
            with self.assertRaisesRegex(ValueError, "stale repair lookup"):
                worker.recover(RUN, Reads(state), [], capacity=65536, walk={**self.interrupt(), key: value})
        for target in ([True, "q", "s"], [10, "same", "same"], [10, "q"], [2**63, "q", "s"]):
            batch = Reads(state)
            with self.assertRaisesRegex(ValueError, "invalid repair target"):
                worker.recover(RUN, batch, [], capacity=65536, target=target)
            self.assertFalse(batch.commands)
        with self.assertRaisesRegex(ValueError, "capacity"):
            worker.recover(RUN, Reads(state), [], capacity=14341)
        for stop in (10, 9, 8):
            saved = self.interrupt()
            with self.assertRaises(InterruptedError):
                worker.recover(RUN, Reads(state, stop=stop), [], capacity=65536, walk=saved)
            self.assertEqual(len(saved["pages"]), 7)
            again = Reads(state, start=3100)
            worker.recover(RUN, again, [], capacity=14342, walk=saved)
            self.assertEqual([c[1][1] for c in again.commands[2:]], [10, 9, 8])

    def test_original_nine_roles_and_one_joined_peek(self):
        source = repair.MODEL.install(RUN, model_clients.KEYS, preferred=past.A)
        self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
        self.assertEqual(self.source.count("=> role!("), 9)
        for role, key in model_clients.KEYS.items():
            self.assertEqual(self.source.count(f'"{key}" => role!("{role}")'), 1)
        guard = source.split('["RepairLink", target]] => {')[1].split("new result")[0]
        self.assertIn('if (actor == "runner")', guard)
        for old, new in (
            ("repairLink!(index, journal.nth(0)", "repairLink!(index, journal.nth(1)"),
            ("readRecorded!(index, [position - 1, old, grant], height, *found) |\n                for",
             "readRecorded!(index, [position, old, grant], height, *found) |\n                for"),
            ('[_, _, _, [_, _], [before, ["ModelNote", ["clientA", _, ["clientA", won, _], _], priorBase,',
             '[_, _, _, _, [before, ["ModelNote", ["clientA", _, ["clientA", won, _], _], priorBase,'),
            ("decisions.get(first) ==", "decisions.get(ticket) =="),
            ("[3, restored], [4, repair]", "[3, origin], [4, repair]"),
            ("out!([height, index.nth(0), current, confirmation, decisions.get(first), decisions.get(ticket), target])", "Nil"),
        ):
            self.assertEqual(source.count(old), 1)
            with self.subTest(old=old), self.assertRaises(ValueError):
                check_replies.check(source.replace(old, new))

    def test_emitted_gslt_through_the_two_intervening_pauses(self):
        self.change()
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()

        def reduce(before, actor, signal):
            return next(result for arm in arms if (result := emitted(arm.strip(), actor, before, signal)))

        for step, answer in ((140, 143), (153, 157), (164, 169)):
            facts = model_flat.pack(self.steps[f"local-{step}"][0])
            n = facts[4][1]
            name = "open_tasks" if step == 140 else "propose"
            call = reduce(facts, "helper", ["Answer", n, ["Wants", name]])
            at = answer if step == 140 else answer + 4
            after = model_flat.pack(self.steps[f"local-{at}"][0])
            value = after[3][1][0][2]
            result = reduce(call[1], "helper", ["Result", n, name, value])
            self.assertEqual(result[1], after)
        for step, pause in ((145, 147), (176, 178)):
            facts = model_flat.pack(self.steps[f"local-{step}"][0])
            result = reduce(facts, "helper", ["Answer", facts[4][1], ["Rests"]])
            pages = self.steps[f"local-{pause}"][-1]
            self.assertEqual(result[1][3][1], model_flat.pack(pages[len(pages)][1]))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare the decisions and both grants")
    def test_mm2_checks_the_original_grants_choices_and_three_pages(self):
        cases = []
        for mode in ("Augment", "Replace"):
            state, _ = self.change(mode)
            batch = Reads(state)
            worker.recover(RUN, batch, [], capacity=65536, walk=self.interrupt())
            facts, expected = self.comparison(state, batch.receipts)
            cases.append((facts, expected))
            cases.extend(broken_relay_evidence(facts))
            # Change the new adoption or winning Start everywhere in
            # recovery, leaving the actual question and Note untouched.
            for i in (3, 7):
                changed = next(f[i] for f in facts if f[:2] == ("Slot", "After"))
                cases.append(([tuple("swapped" if x == changed else x for x in fact)
                               if fact[0] != "Original" else fact for fact in facts], None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_past_repair.mm2", cases)
        self.assertEqual(counts, {"Recovered": 2, "withheld": 254})

    def comparison(self, state, replies):
        atoms = {}

        def atom(value):
            if value == []:
                return "Empty"
            return atoms.setdefault(json.dumps(value), f"x{len(atoms)}")

        def original(side, grant, noted):
            fields, base, (_, _, (_, store, (_, _, step), (_, root))) = grant
            ticket, test, writer, mode, _ = store[2]
            return ("Original", side, atom(step), atom(fields[2][1]), atom(base), atom(ticket), atom(test),
                    atom(writer), mode, atom(root), atom(noted[1]), atom(noted[2]))

        def archived(side, entry, decision):
            step, (_, fields, base, context, offer, prediction, _), _, (_, debit) = entry
            ticket, test, owner, mode, _ = context[1][2]
            command, writer, tag, (_, origin), _ = decision
            return [
                ("Slot", side, atom(step), atom(fields[2][1]), atom(base), atom(ticket), atom(test),
                 atom(owner), mode, atom(context[3][-1]), atom(offer[-1]), atom(prediction)),
                (tag, side, atom(command[1]), atom(command[2]), atom(writer), command[3], atom(origin)),
                ("Debit", side, str(debit[1]), str(debit[2]), *map(atom, debit[3])),
            ]

        _, _, (link, new), phase, first, second, _ = replies[0]["details"][1]
        old = replies[1]["details"][1][3][1]
        granted = peek(self.steps["start"], ["QueryAttempt"], "check", 2400)["details"][2]
        before = original("Before", self.before_grant, self.before_note)
        after = original("After", granted, self.new_note)
        facts = [before, after, *archived("Before", old, first), *archived("After", new, second),
                 ("Previous", atom(new[0]), atom(new[1][1][2][1]), *map(atom, link)),
                 ("Recorded", *map(atom, phase[1:]))]
        for pos, name, reply in zip((10, 9, 8), ("Lesson", "Query", "Delivery"), replies[-3:], strict=True):
            for tag, (cursor, rows) in (("Sealed", model_flat.pack(state[-1][pos])), ("Reread", reply["details"][1])):
                facts.append((tag, name, atom(cursor), atom(rows[:-1]), atom(rows[-1])))
        _, ticket, test, _, _, report = replies[-3]["details"][1][1][1][2]
        mode, value, shadow = next(case for case in report if case[0] == second[0][-1])
        _, (_, _, offer, send), hold, owner = replies[-1]["details"][1][1][1][2]
        facts.extend([("Compared", atom(ticket), atom(test), mode, atom(value), atom(shadow)),
                      ("Confirmed", *map(atom, (offer[3], offer[7], send, hold, owner)))])
        return facts, ("Recovered", *before[2:4], *after[2:4], mode)
