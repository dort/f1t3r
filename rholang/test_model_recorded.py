"""The private confirmation index on the serial F8 copy. No outside dispatch."""
from copy import deepcopy
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, evidence, model_clients, model_counted, model_flat, model_fresh_release_worker as worker,
               model_recorded, model_release_race, model_window)
from .test_activation_race import RUN, URI
from .test_model_fresh_release import HeadScenario
from .test_model_release_race import RecordedFixture, check_path, compact_size, history_read, levels
from .test_model_return import broken_relay_evidence
from .test_model_routes import Queue
from .test_query_start import fresh
from .test_trial_check import receipt, row


# Batch of Recorded for each answered position. Position 1 is a report.
WRITES = {2: 16, 3: 27, 4: 38, 5: 49, 6: 60, 7: 71, 8: 84, 9: 97}
READS = {75: [6, 5, 4, 3, 2], 88: [7, 6, 5, 4, 3], 100: [2]}


def observations(trace, batch):
    page = receipt(trace, batch)["details"][1]
    if page[0] in ("Via", "TooFar"):
        for item in page[1] if page[0] == "Via" else page[3]:
            yield item[0][0], item[2], item[7], item[-1]
        if page[0] == "TooFar":
            return
        page = page[2]
    phase = page[7]
    yield page[1][0] + 1, phase[2], phase[4], phase[-1]


def facts(trace, position, assignment, offer, status):
    """Compare a recovered confirmation with the original command receipts."""
    def fields(value):
        _, _, event, step, (_, number), repair, note, (_, ids) = value
        return event, step, number, repair, note, *ids

    batch = WRITES[position]
    granted = receipt(trace, batch - 5)
    start, (_, n), event, step, (base, recipe), client, at = granted["details"]
    priority, through = granted["state"][2][2:4]
    preferred, until, claim, encoding = assignment
    repair, (_, ids), _, grant, holder = receipt(trace, batch - 3)["details"]
    _, sent, send = receipt(trace, batch - 2)["state"][2]
    wrote = receipt(trace, batch)
    _, _, (_, (_, _, accepted, writer), hold, decision) = wrote["state"][0][3][1][0]
    rows = [
        ("Grant", event, step, n, base, start, client, at, recipe, priority, through),
        ("Note", repair, grant, holder, row(trace, batch - 3)["deploy"], *ids),
        ("Started", *fields(sent), send),
        ("Held", *receipt(trace, batch - 1)["details"]),
        ("Recorded", *wrote["details"]),
        ("Statement", *fields(accepted), writer, hold, decision),
        ("Claim", preferred, until, *claim, encoding),
        ("Found", *fields(offer), *status[1:]),
    ]
    names = {item["raw"]["deploy"]: f"d{item['batch']}" for item in trace}
    return [tuple(names.get(x, str(x)) for x in fact) for fact in rows]


class RecordedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture = model_release_race.fixture(RUN, evidence.KEYS, recorded=True)
        cls.enterClassContext(patch.object(model_window, "repaired", return_value=fixture[1][:6]))
        cls.states = {}

        class Snapshots(RecordedFixture):
            def reply(self, request, deploy):
                result = super().reply(request, deploy)
                cls.states[self.batch] = self.state
                return result

        cls.host = Snapshots(fixture)
        cls.result = cls.host.run("ModelRecorded")

    def key(self, write):
        return self.host.deploy_id(write - 3), self.host.deploy_id(write - 2)

    def issue(self, state, actor, command):
        return self.host.model.transition(state, actor, command, "probe", run=RUN, height=2000, preferred="clientA")

    def test_only_recorded_adds_one_exact_row(self):
        rows = {}
        for batch, state in self.states.items():
            if batch in WRITES.values():
                rows[self.key(batch)] = receipt(self.host.trace, batch)["state"][0][3][1][0]
            self.assertEqual(model_flat.pack(state[8]), rows)
        _, offer, send, hold = self.states[15][2]
        confirm = ["Confirm", hold, [["Accepted", RUN, offer, send]]]
        for actor, state, cmd in (("helper", 15, confirm), ("owner", 16, confirm),
                                  ("owner", 15, ["Confirm", "other", confirm[2]])):
            kind, after, *_ = self.issue(self.states[state], actor, cmd)
            self.assertEqual((kind, after), ("Ignored", self.states[state]))
        # The current head cannot be a predecessor, even after confirmation.
        target = [2, *self.states[15][4][1]]
        for batch in (14, 15, 16):
            state = self.states[batch]
            self.assertEqual(self.host.model.read_prior(state[8], state[:6], RUN, target, 2000), [])

    def test_every_confirmation_peek_is_needed_but_never_takes_the_stores(self):
        for batch, positions in READS.items():
            self.assertEqual([p for p, *_ in observations(self.host.trace, batch)], positions)
            state = self.states[batch]
            command = (["ReleaseHistory", "Continue", 8, self.result["cursor"]] if batch == 100 else
                       ["ReleaseHistory", "Before", [state[4][0], *state[4][1]]])
            head = state[4][0]
            for position in range(2, head + 1):
                key = self.key(WRITES[position])
                changed = deepcopy(state)
                del changed[8][key]
                answer = self.issue(changed, "runner", command)
                if position not in positions:
                    self.assertTrue(answer[3][1])
                    continue
                self.assertIsNone(answer)
                self.assertEqual(self.issue(changed, "runner", ["ModelHistory", []])[1], changed)
                # Change the private copy alone, leaving Past and the offer intact.
                changed[8][key] = deepcopy(state[8][key])
                changed[8][key][2][1][3] = self.key(WRITES[head])[1]
                self.assertEqual(self.issue(changed, "runner", command)[3][1], [])
                # A genuine confirmation with the same A and C belongs to a different send.
                changed[8][key] = state[8][self.key(WRITES[head])]
                self.assertEqual(self.issue(changed, "runner", command)[3][1], [])

    def test_exchange_of_just_the_decision_fails_at_the_worker_and_replay(self):
        # Outside the writer invariant, a damaged private row with the
        # right offer and send can answer. The next frozen Past disagrees.
        state = self.states[75]
        saved = deepcopy(state[8])
        first, second = (saved[self.key(WRITES[p])][2] for p in (6, 5))
        first[-1], second[-1] = second[-1], first[-1]
        command = ["ReleaseHistory", "Before", [7, *state[4][1]]]
        trace = deepcopy(self.host.trace)
        _, _, _, details = self.host.model.transition(
            [*state[:8], saved], "runner", command, self.host.deploy_id(75),
            run=RUN, height=receipt(trace, 75)["height"], preferred="clientA")
        changed = model_flat.pack(details)
        self.assertEqual([r[-1][-1] for r in changed[1][1][:2]], [self.host.deploy_id(i) for i in (49, 60)])
        for view in row(trace, 75)["views"].values():
            view["receipts"][0]["details"] = changed
        with self.assertRaises(ValueError):
            worker.linked_pair(RUN, URI, history_read(trace, 74), history_read(trace, 75))
        with self.assertRaises(ValueError):
            self.host.replay(self.result, trace)

    def changed_pages(self, change):
        trace = deepcopy(self.host.trace)
        for batch in (75, 88):
            for view in row(trace, batch)["views"].values():
                reply, = view["receipts"]
                if change == "height":
                    page = reply["details"][1]
                    path = page[1] if batch == 75 else page[3]
                    slot = next(item for item in path if item[0][0] == 5)
                    slot[2][2][2] += 1
                else:
                    # Replace the key, claim, body, debit and link from 6
                    # together at position 5. Past contains none of them.
                    start = self.host.deploy_id(44)
                    raw = json.dumps(reply)
                    self.assertEqual(raw.count(start), 5)
                    view["receipts"][0] = json.loads(raw.replace(start, self.host.deploy_id(change)))
        return trace

    def test_what_block_entries_can_check_after_a_consistent_substitution(self):
        # Pause 40 is from the helper. QueryAttempt 12 has the same
        # signer as Start 44, so checking the role alone cannot catch it.
        for change in (40, 12, "height"):
            with self.subTest(change=change):
                self.check_substitution(change)

    def check_substitution(self, change):
        trace = self.changed_pages(change)
        for first, last, pages in ((74, 75, []), (87, 100, [88])):
            original = receipt(self.host.trace, first + 1)
            changed = receipt(trace, first + 1)
            self.assertEqual((compact_size(changed), levels(changed)), (compact_size(original), levels(original)))
            reply, _, newer = worker.linked_pair(RUN, URI, history_read(trace, first), history_read(trace, last),
                                                  [history_read(trace, i) for i in pages])
            page = receipt(self.host.trace, last)["details"][1]
            self.assertEqual(reply["details"][1], page[2] if last == 75 else page)
            if change == "height":
                # The execution height is absent from the signed term.
                check_path(trace, first, newer)
            else:
                self.assertIn(self.host.deploy_id(change), newer["writers"])
                with self.assertRaisesRegex(ValueError, "signed term"):
                    check_path(trace, first, newer)
        with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
            self.host.replay(self.result, trace)

    def test_rendered_write_and_peek_are_restricted(self):
        source = self.host.model.install(RUN, model_clients.KEYS, preferred="clientA")
        for old, new in (("saveConfirmation!(offer.nth(6)", "saveConfirmation!(offer.nth(5)"),
                         ("winner, after.nth(3).nth(1).nth(0)", "winner, after.nth(3).nth(1).nth(1)"),
                         ("target.nth(0) < index.nth(0)", "target.nth(0) > index.nth(0)"),
                         ("@row <<- @[*confirmations", "@row <- @[*confirmations"),
                         ("entry.nth(1).nth(1).nth(4) and writer == winner", "entry.nth(1).nth(1).nth(4)"),
                         ("readRecorded!(index, [position, step, start]", "readRecorded!(index, [position, start, step]")):
            self.assertEqual(source.count(old), 1)
            with self.subTest(old=old), self.assertRaises(ValueError):
                check_replies.check(source.replace(old, new))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to check confirmation writers")
    def test_mm2_matches_every_recovered_statement_to_the_original_commands(self):
        cases = []
        for batch in READS:
            for position, assignment, offer, status in observations(self.host.trace, batch):
                premises = facts(self.host.trace, position, assignment, offer, status)
                at = WRITES[position]
                cases.append((premises, ("Confirmed", *(f"d{i}" for i in range(at - 3, at + 1)))))
                cases.extend(broken_relay_evidence(premises))
                # Replace the Note, send, hold and confirmation writers one by one.
                following = WRITES[position + 1]
                for field, other in zip((5, 8, 9, 10), range(following - 3, following + 1), strict=True):
                    found = list(premises[-1])
                    found[field] = f"d{other}"
                    cases.append(([*premises[:-1], tuple(found)], None))
        for change in (40, 12, "height"):
            changed = self.changed_pages(change)
            for batch in (75, 88):
                original = next(item for item in observations(self.host.trace, batch) if item[0] == 5)
                altered = next(item for item in observations(changed, batch) if item[0] == 5)
                before, after = facts(self.host.trace, *original), facts(changed, *altered)
                self.assertEqual([a[0] for a, b in zip(before, after, strict=True) if a != b], ["Claim"])
                cases.append((after, None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_recorded.mm2", cases)
        self.assertEqual(counts, dict(Confirmed=11, withheld=11 * (63 + 4) + 6))


class RecordedHistory(HeadScenario, unittest.TestCase):
    @staticmethod
    def indexed(state):
        # Compare each transition with the suffix controller. Derive
        # the expected private rows independently from its linked Past.
        rows = {}
        past = state[0][3][1]
        while past[0] == "Add":
            _, row, past = past
            match row:
                case ["Did", "send.0", ["OwnerConfirmed", ["Accepted", _, offer, send], _, _]]:
                    rows[offer[6], send] = row
        return [*state, rows]

    def issue(self, state, actor, command, writer, height):
        original = super().issue(state, actor, command, writer, height)
        kind, after, effect, details = original
        copy = model_recorded.Recorded(self.controller.client, self.controller.cutoff)
        result = copy.transition(self.indexed(state), actor, model_counted.convert(command, expand=True),
                                 writer, run=self.run_id, height=height, preferred=model_window.A)
        self.assertEqual(result, (kind, self.indexed(after), effect, details))
        return original

    def test_model_terms_from_the_head_across_a_refusal_or_a_held_report(self):
        # Keep independent block views at submission, even when the
        # return receipt is lost. The released pair ends at position 5.
        submit = Queue.submit

        def observe(queue, state, actor, command, writer, term, height, fault):
            # A late answer on the released Start can also arrive after slot 5.
            if not (command[0] == "StartModel" and state[4][0] >= 5 or
                    command[0] in ("AnswerModel", "ReportModel") and command[5] in blocks):
                return submit(queue, state, actor, command, writer, term, height, fault)
            after, block = submit(queue, state, actor, command, writer, term, height,
                                  "block-only" if fault == "lost" else fault)
            blocks[writer] = deepcopy(block)
            for view in blocks[writer]["views"].values():
                view.pop("receipts", None)
            return after, None if fault == "lost" else block

        for history in (dict(extra=6, refusal_at=7), dict(extra=5, exchange=(200, True)),
                        dict(extra=2, refusal_at=7, exchange=(402, False)),
                        dict(extra=2, refusal_at=7, exchange=(200, True))):
            blocks = {}
            with patch.object(Queue, "submit", observe):
                _, data, _, explicit, _ = self.discover(**history)
            baseline = worker.recover(**data)
            checked = fresh(dict(data, path_inclusions=blocks), worker.__name__)
            submitted = list(blocks)
            pairs = list(zip(submitted[::2], submitted[1::2], strict=True))
            self.assertEqual(len(pairs), history["extra"] + 1)
            self.assertEqual(checked.pop("path_writers"), [ref for pair in reversed(pairs) for ref in pair])
            self.assertEqual(checked, baseline)
            with self.assertRaisesRegex(ValueError, "without a pinned head"):
                worker.recover(**explicit, path_inclusions=blocks)
            for writer in blocks:
                incomplete = blocks.copy()
                del incomplete[writer]
                with self.subTest(writer=writer), self.assertRaisesRegex(ValueError, "expected exactly"):
                    worker.recover(**data, path_inclusions=incomplete)
            for field in ("signer", "term_sha256"):
                changed = deepcopy(blocks)
                for view in changed["later-note"]["views"].values():
                    view[field] = "other"
                with self.assertRaisesRegex(ValueError, "signed term"):
                    worker.recover(**data, path_inclusions=changed)
            self.assertEqual(worker.recover(**data), baseline)

    def test_rollback_refusal_and_held_pages_keep_the_destination_independent(self):
        for history in (dict(extra=6, refusal_at=7), dict(extra=5, exchange=(200, True))):
            copies = []
            for lost in (False, True):
                state, data, command, explicit, _ = self.discover(lost=lost, **history)
                self.assertEqual(command[:2], ["ReleaseHistory", "Continue"])
                proof = worker.recover(**data)
                proof.pop("held", None)
                self.assertEqual(proof, worker.recover(**explicit))
                self.assertEqual(proof["successor"]["destination"], "Unknown" if lost else "During")
                self.assertEqual(proof["proposal"], [])
                copies.append(state)
            self.assertEqual(copies[0], copies[1])
