"""The private confirmation index on the serial F8 copy. No outside dispatch."""
from copy import deepcopy
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, evidence, model_clients, model_counted, model_flat, model_fresh_release_worker as worker,
               model_recorded, model_release_race, model_window)
from .test_activation_race import RUN, URI
from .test_model_fresh_release import HeadScenario
from .test_model_release_race import RecordedFixture, history_read
from .test_model_return import broken_relay_evidence
from .test_trial_check import receipt, row


# Batch of Recorded for each answered position. Position 1 is a report.
WRITES = {2: 16, 3: 27, 4: 38, 5: 49, 6: 60, 7: 71, 8: 84, 9: 97}
READS = {75: [6, 5, 4, 3, 2], 88: [7, 6, 5, 4, 3], 100: [2]}


def observations(trace, batch):
    page = receipt(trace, batch)["details"][1]
    if page[0] in ("Via", "TooFar"):
        for item in page[1] if page[0] == "Via" else page[3]:
            yield item[0][0], item[7], item[-1]
        if page[0] == "TooFar":
            return
        page = page[2]
    phase = page[7]
    yield page[1][0] + 1, phase[4], phase[-1]


def facts(trace, position, offer, status):
    """Compare a recovered confirmation with the original command receipts."""
    def fields(value):
        _, _, event, step, (_, number), repair, note, (_, ids) = value
        return event, step, number, repair, note, *ids

    batch = WRITES[position]
    start, (_, n), event, step, (base, _), client, _ = receipt(trace, batch - 5)["details"]
    repair, (_, ids), _, grant, holder = receipt(trace, batch - 3)["details"]
    _, sent, send = receipt(trace, batch - 2)["state"][2]
    wrote = receipt(trace, batch)
    _, _, (_, (_, _, accepted, writer), hold, decision) = wrote["state"][0][3][1][0]
    rows = [
        ("Grant", event, step, n, base, start, client),
        ("Note", repair, grant, holder, row(trace, batch - 3)["deploy"], *ids),
        ("Started", *fields(sent), send),
        ("Held", *receipt(trace, batch - 1)["details"]),
        ("Recorded", *wrote["details"]),
        ("Statement", *fields(accepted), writer, hold, decision),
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
            for position, offer, status in observations(self.host.trace, batch):
                premises = facts(self.host.trace, position, offer, status)
                at = WRITES[position]
                cases.append((premises, ("Confirmed", *(f"d{i}" for i in range(at - 3, at + 1)))))
                cases.extend(broken_relay_evidence(premises))
                # Replace the Note, send, hold and confirmation writers one by one.
                following = WRITES[position + 1]
                for field, other in zip((5, 8, 9, 10), range(following - 3, following + 1), strict=True):
                    found = list(premises[-1])
                    found[field] = f"d{other}"
                    cases.append(([*premises[:-1], tuple(found)], None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_recorded.mm2", cases)
        self.assertEqual(counts, dict(Confirmed=11, withheld=11 * (52 + 4)))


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
