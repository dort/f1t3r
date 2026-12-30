"""Offline replay of the unsigned ModelRelease and ModelRecorded scenarios."""
from copy import deepcopy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (activation_race, activation_replay, evidence, model_allowance, model_counted,
               model_delayed_answer_worker, model_delivery_status, model_flat, model_fresh_release_worker as worker,
               model_recorded, model_release_race as adapter, model_serial, model_window)
from .probe import require
from .test_activation_race import RUN, URI
from .test_model_buffered_race import BufferedFixture
from .test_model_return import broken_relay_evidence
from .test_trial_check import receipt, row


class ReleaseFixture(BufferedFixture):
    model = adapter.MODEL
    reads = adapter.READS


class RecordedFixture(ReleaseFixture):
    model = model_recorded.Recorded(adapter.A, adapter.MODEL.cutoff)

    def __init__(self, fixture, first=1100):
        super().__init__(fixture, first)
        self.state = [*self.state, {}]


def compact_size(value):
    return len(json.dumps(value, separators=(",", ":")).encode())


def levels(value):
    if isinstance(value, dict):
        value = list(value.values())
    return 1 + max(map(levels, value), default=0) if isinstance(value, list) else 0


def history_read(trace, batch):
    """The serial script adds an outer height to the ordinary four-reader reply."""
    result = deepcopy(row(trace, batch))
    for view in result["views"].values():
        reply, = view["receipts"]
        match reply["details"][1]:
            case ["Via", _, [at, *_]] | ["TooFar", at, _, _] | [int(at), *_]:
                outer = reply.pop("height", None)
                require(type(at) is int and type(outer) is int and outer == at, "different history heights")
            case _:
                raise ValueError("missing history height")
    return dict(read=result["deploy"], result=result)


def check_path(trace, first, newer):
    """The four-slot script assigns client A alone to the runner's test key."""
    starts = {74: [66, 55, 44, 33, 22], 87: [79, 66, 55, 44, 33, 22]}[first]
    expected = [row(trace, i)["deploy"] for start in starts for i in (start, start + 2)]
    # Look up the IDs from the pages, even if one actually names a
    # different command. Check their order independently afterwards.
    index = {item["raw"]["deploy"]: item["raw"] for item in trace}
    blocks = {}
    commands = []
    for writer, client, signal in newer["path_terms"]:
        require(client == adapter.A and writer in index, "missing original model submission")
        blocks[writer] = deepcopy(index[writer])
        for view in blocks[writer]["views"].values():
            view.pop("receipts", None)
        commands.append((writer, model_serial.SLOTS[client], signal))
    writers = model_delayed_answer_worker.check_terms(RUN, URI, blocks, commands)
    require(writers == expected, "wrong order of historical submissions")


def release_facts(trace, pair):
    """Compare one archived pair with independently recorded command receipts."""
    def grant(batch):
        start, (_, n), event, step, (repair, _), client, at = receipt(trace, batch)["details"]
        return "Grant", n, event, step, start, repair, client, at

    def decision(tag, value):
        owner, at, (command, (_, n), *target) = value
        require(command == "SupersedeModel", "missing owner command")
        return tag, n, *target, owner, at

    report, lost, client, start, step, status = receipt(trace, 7)["details"]
    wake = ["ResumeModel", *receipt(trace, 8)["state"][2][1:]]
    activation_race.check_inclusion(row(trace, 9), evidence.KEYS["agent"], model_counted.command_term(RUN, URI, wake))
    note = receipt(trace, 13)
    repair, (_, ids), _, winner, holder = note["details"]
    facts = [
        grant(5), ("Report", step, start, client, report, lost, *status),
        decision("SupersedeModel", receipt(trace, 8)["details"]), (*wake, row(trace, 9)["deploy"]),
        grant(11), ("Note", repair, winner, holder, row(trace, 13)["deploy"], note["height"], *ids),
    ]
    for batch in (14, 15, 16):
        delivery = receipt(trace, batch)
        facts.append((delivery["kind"], *delivery["details"]))
    _, target, _, _, entry, owner, _, phase = pair
    original, (_, (fields, _, _), writer, at), _, (body, first) = entry
    tag, step, (_, _, claim, _), second, offer, _, noted, _, _, confirmation = phase
    _, _, event, ask, (_, number), base, answer, (_, value) = offer
    facts.extend([
        ("Target", *target), ("Gap", original, *fields[2], writer, at, *body),
        decision("Decision", owner), (tag, step, *claim, answer, noted, *confirmation[1:]),
        ("Offer", event, ask, number, base, answer, *value),
    ])
    for event, spent, limit, key, _ in (first, second):
        facts.append(("Reservation", event, spent, limit, *key))
    # Map the synthetic deploy IDs to short symbols, preserving equality.
    names = {record["raw"]["deploy"]: f"d{record['batch']}" for record in trace}
    return [tuple(names.get(x, str(x)) for x in fact) for fact in facts]


class ReleaseRaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = adapter.fixture(RUN, evidence.KEYS)
        cls.enterClassContext(patch.object(model_window, "repaired", return_value=cls.fixture[1][:6]))
        cls.host = ReleaseFixture(cls.fixture)
        cls.result = cls.host.run("ModelRelease")

    def test_four_writers_with_only_the_three_history_peeks(self):
        source, seed = self.fixture
        self.assertEqual(source.count("=> role!("), 4)
        for actor, slot in (("agent", "agent"), ("owner", "owner"), ("helper", "helper"), ("clientA", "runner")):
            self.assertEqual(source.count(f'"{evidence.KEYS[slot]}" => role!("{actor}")'), 1)
        entry = source.split("  contract entry(")[1]
        self.assertEqual(entry.count('if (actor == "clientA")'), 3)
        for pattern in ('["ModelHistory", target]', '["ReleaseHistory", "Before", anchor]',
                        '["ReleaseHistory", "Continue", minimum, cursor]'):
            arm = entry.split(pattern + "] =>", 1)[1].split("<<-", 1)[0]
            self.assertIn('if (actor == "clientA")', arm)
        self.assertEqual(seed[4:], [[0, [], {}, []], {}, [], []])
        cell = next(line for line in source.splitlines() if line.startswith("  cell!("))
        fields = json.loads("[" + cell.removeprefix("  cell!(").removesuffix(") |") + "]")
        self.assertEqual(fields, model_flat.pack([*seed[:3], [seed[3], [], []]]))

    def test_recorded_changes_only_the_installation_and_recovers_both_requests(self):
        fixture = adapter.fixture(RUN, evidence.KEYS, recorded=True)
        self.assertNotEqual(fixture[0], self.fixture[0])
        self.assertEqual(fixture[1], self.fixture[1])
        host = RecordedFixture(fixture)
        result = host.run("ModelRecorded")
        self.assertEqual(host.replay(result, host.trace), result)
        self.assertEqual(result, dict(self.result, scenario="ModelRecorded"))
        self.assertEqual(host.trace[1:], self.host.trace[1:])
        self.assertEqual(self.check_reconstruction(host.trace), self.check_reconstruction(self.host.trace))
        for script, trace in ((result, self.host.trace), (self.result, host.trace)):
            with self.assertRaisesRegex(ValueError, "signed term"):
                host.replay(script, trace)

    def test_seven_lookups_then_a_page_across_a_new_note(self):
        for first in (100, 950, 1100):
            host = ReleaseFixture(self.fixture, first)
            result = host.run("ModelRelease")
            self.assertEqual(host.replay(result, host.trace), result)
            self.assertEqual(result["observations"], 100)
            writer = host.deploy_id
            self.assertEqual(result["targets"], [[1, writer(3), writer(5)], [2, writer(9), writer(11)]])
            self.assertEqual(result["owner"], writer(8))
            self.assertEqual(result["cursor"], [3, writer(20), writer(22)])
            self.assertEqual([i for i, (_, kind, _) in enumerate(result["heights"], 2) if kind == "ReleaseHistory"],
                             [75, 88, 100])

            def details(batch):
                return receipt(host.trace, batch)["details"][1]

            tag, path, pair = details(75)
            self.assertEqual((tag, pair[2], [r[0][0] for r in path]), ("Via", 7, [6, 5, 4, 3]))
            self.assertEqual(pair[5][2][5:7], [writer(5), writer(7)])
            tag, _, count, rows = details(88)
            self.assertEqual((tag, count, [r[0][0] for r in rows]), ("TooFar", 8, [7, 6, 5, 4, 3]))
            self.assertEqual(receipt(host.trace, 94)["kind"], "Note")
            self.assertEqual(details(100)[1:], [pair[1], 9, *pair[3:]])
            self.check_reconstruction(host.trace)

    def check_reconstruction(self, trace):
        # No submission journal, initial targets or provider rows go into the reader.
        def request(start):
            def observation(batch):
                reply = receipt(trace, batch).copy()
                del reply["height"]
                return dict(receipt=reply, read=row(trace, batch)["deploy"], run=RUN, client=adapter.A, records=[])

            session = model_flat.live_start(observation(start - 1))
            command = next(session)
            won = observation(start)
            activation_race.check_inclusion(row(trace, start), evidence.KEYS["runner"],
                                            model_counted.command_term(RUN, URI, command))
            result = session.send((won["read"], won["receipt"], observation(start + 1)))
            session.close()
            return result["payload"].hex()

        expected = request(5), request(11)
        for first, last, pages in ((74, 75, []), (87, 100, [history_read(trace, 88)])):
            latest = history_read(trace, last)
            reply, target, newer = worker.linked_pair(RUN, URI, history_read(trace, first), latest, pages)
            check_path(trace, first, newer)
            old, decision, late, phase = worker.released(reply, RUN, latest["read"], target, paired=newer["earlier"])
            height, _, _, _, entry, *_ = reply["details"][1]
            _, _, (_, _, context) = entry[1][1]
            worker.check_confirmation(RUN, newer, phase[4], phase[8], phase[9], context[3])
            _, current, proposal = worker.successor(RUN, latest["read"], old, decision, phase, height)
            self.assertEqual((old["request_body"], current["request_body"]), expected)
            self.assertEqual((old["status"], decision, late), ("NoReply", receipt(trace, 8)["details"], []))
            self.assertEqual(current["status"], ["OwnerConfirmed", *receipt(trace, 16)["details"]])
            self.assertEqual((current["destination"], proposal), ("Unknown", []))
        return tuple(len(bytes.fromhex(payload)) for payload in expected)

    def test_reported_heights_receipts_and_charges(self):
        report = Path(__file__).resolve().parents[1] / "docs/handoffs/claude_shard_runs_of_model_release.md"
        table = report.read_text().split("## Every command")[1].split("## Limits")[0]
        rows = []
        for line in table.splitlines():
            fields = [item.strip() for item in line.strip("|").split("|")]
            if len(fields) == 7 and fields[0].isdigit():
                batch, role, kind, *numbers = fields
                rows.append((int(batch), role, kind, *(int(n.replace(",", "")) for n in numbers)))
        self.assertEqual([r[0] for r in rows], list(range(1, 101)))
        pages = {}

        class TableInputs:
            def height(self):
                return rows[self.batch - 1][3]

            def deploy_id(self, number):
                # One synthetic fit to the compact sizes. No actual IDs are in the report.
                longer = {3, 4, 6, 7, 8, 10, 11, 13, 15, 16, 20, 21, 23, 26, 31, 32, 34, 35, 36, 38, 41, 45,
                          46, 47, 52, 54, 57, 59, 60, 63, 66, 67, 75, 76, 79, 81, 83, 84, 89, 91, 92, 95, 96, 100}
                return str(number).zfill(142 if number in longer else 140)

        class Reported(TableInputs, ReleaseFixture):
            def reply(self, request, deploy):
                if self.batch not in (75, 88, 100):
                    return super().reply(request, deploy)
                # Count the reference lookups and the subset checking a delivery suffix.
                with (patch.object(model_allowance, "lookup", wraps=model_allowance.lookup) as lookup,
                      patch.object(model_delivery_status, "snapshot", wraps=model_delivery_status.snapshot) as check):
                    reply = super().reply(request, deploy)
                positions = [call.args[2][0] for call in lookup.call_args_list]
                checked = [call.args[2][0] for call in check.call_args_list]
                slots = self.state[5]
                frozen = [model_flat.pack(slots[i][2][3][3]) for i in checked]
                pages[self.batch] = (positions, checked, sum(map(compact_size, frozen)))
                return reply

        host = Reported(self.fixture)
        result = host.run("ModelRelease")
        self.assertEqual(host.replay(result, host.trace), result)
        self.assertEqual(self.check_reconstruction(host.trace), (2739, 2750))
        for (batch, slot, kind, at, _, size, depth), entry in zip(rows, host.trace, strict=True):
            reply = receipt(host.trace, batch)
            self.assertEqual((entry["batch"], entry["role"], entry["queue"]), (batch, slot, 1))
            self.assertEqual((reply["kind"], compact_size(reply), levels(reply)), (kind, size, depth))
            if batch > 1:
                self.assertEqual(reply["height"], at)

        # Turns 2–8 follow the same eleven commands. The pins and pages are separate.
        costs = {r[0]: r[4] for r in rows}
        starts = (19, 30, 41, 52, 63, 76, 89)
        turns = [sum(costs[i + j] for j in range(11)) for i in starts]
        self.assertEqual(turns, [4599944, 5197366, 5794186, 6391764, 6988092, 7585490, 8182632])
        self.assertEqual([costs[i] for i in (74, 75, 87, 88, 100)], [296941, 3698715, 313137, 3985888, 1154153])
        self.assertEqual(sum(costs.values()), 60853518)
        self.assertEqual(pages, {
            75: ([7, 6, 5, 4, 3, 2, 1], [6, 5, 4, 3, 2], 15944),
            88: ([8, 7, 6, 5, 4, 3], [7, 6, 5, 4, 3], 21365),
            100: ([3, 2, 1], [2], 1022),
        })
        past = [receipt(host.trace, i + 1)["state"][0][3][1] for i in starts]
        self.assertEqual([len(p) for p in past], list(range(16, 41, 4)))
        self.assertEqual([compact_size(p) for p in past], [2105, 3187, 4273, 5357, 6443, 7523, 8609])

        # Price the original writes and recovery together. Only the
        # control has measured charges. The copy adds private rows.
        writes = [batch for batch, _, kind, *_ in rows if kind == "Recorded"]
        self.assertEqual(sum(costs[i] for i in writes), 4419880)
        self.assertEqual(sum(costs[i] for i in [*writes, 74, 75, 87, 88, 100]), 13868714)

        class Indexed(TableInputs, RecordedFixture):
            pass

        indexed = Indexed(adapter.fixture(RUN, evidence.KEYS, recorded=True))
        indexed.run("ModelRecorded")
        self.assertEqual(indexed.trace[1:], host.trace[1:])
        self.assertEqual(self.check_reconstruction(indexed.trace), (2739, 2750))
        saved = model_flat.pack(indexed.state[8])
        sizes = {p: compact_size(saved[indexed.deploy_id(i - 3), indexed.deploy_id(i - 2)])
                 for p, i in enumerate(writes, 2)}
        self.assertEqual(sum(sizes.values()), 8087)
        self.assertEqual([sum(sizes[p] for p in positions) for _, positions, _ in pages.values()],
                         [5056, 5053, 1010])

        # An equal-width substitution in both reads preserves the entire public size table.
        changed = deepcopy(host.trace)
        for batch in (75, 100):
            for view in row(changed, batch)["views"].values():
                page = view["receipts"][0]["details"][1]
                pair = page[2] if page[0] == "Via" else page
                pair[5][0] = host.deploy_id(10)
            self.assertEqual(compact_size(receipt(changed, batch)), rows[batch - 1][5])
        with self.assertRaises(ValueError):
            host.replay(result, changed)

    def test_repeating_the_turn_reaches_the_reader_limit_before_another_start(self):
        # Continue from batch 100 in memory only. Avoid keeping four copies of every growing reply.
        host = ReleaseFixture(self.fixture)
        host.state, host.batch = deepcopy(self.host.state), self.host.batch

        def submit(commands):
            (role, signal), = commands
            host.batch += 1
            writer = host.deploy_id(host.batch)
            request = dict(role=role, term=model_counted.command_term(RUN, URI, signal))
            return [(host.reply(request, writer), writer)]

        script = model_serial.Script(RUN, host.state, submit, adapter.MODEL, adapter.READS)
        issue = script.issue
        for turn in range(9, 126):
            n = model_flat.pack(script.state[0][2][1])
            _, event = issue("agent", ["Event", n, script.repair, "query-send"], "Hear")
            prompt, step = issue("agent", ["Step"], "Ask")
            self.assertEqual(n, ["Number", 2 * turn + 6])
            self.assertEqual(len(prompt["state"][0][3][1]), 4 * turn + 8)
            if turn == 125:
                before = script.state[4]
                with self.assertRaisesRegex(ValueError, "cannot check the winning counter"):
                    script.claim()
                self.assertEqual(script.heights[-1][1], "QueryAttempt")
                self.assertEqual((script.state[4], script.state[2][4]), (before, []))
                break
            _, _, confirm = script.hold(turn + 1, event, step)
            issue("owner", confirm, "Recorded")
            prompt, _ = issue("agent", ["Step"], "Ask")
            issue("helper", ["Answer", prompt["effect"][1], ["Rests"]], "Pause")

    def test_wrong_outer_height_or_missing_boundary_cannot_support_the_pair(self):
        trace = deepcopy(self.host.trace)
        for batch in (74, 75, 87, 88, 100):
            for view in row(trace, batch)["views"].values():
                view["receipts"][0]["height"] += 1
            with self.subTest(batch=batch), self.assertRaisesRegex(ValueError, "different history heights"):
                history_read(trace, batch)
        with self.assertRaises(ValueError):
            worker.linked_pair(RUN, URI, history_read(self.host.trace, 87), history_read(self.host.trace, 100))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare both archived pairs")
    def test_mm2_matches_each_pair_to_the_original_release(self):
        trace = self.host.trace
        cases = []
        for pair in (receipt(trace, 75)["details"][1][2], receipt(trace, 100)["details"][1]):
            facts = release_facts(trace, pair)
            cases.append((facts, ("Matched", "d5", "d8", "d11", "d13", "d16")))
            cases.extend(broken_relay_evidence(facts))
            changed = deepcopy(pair)
            changed[5][0] = row(trace, 10)["deploy"]
            cases.append((release_facts(trace, changed), None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_release_race.mm2", cases)
        self.assertEqual(counts, {"Matched": 2, "withheld": 220})

    def test_matching_readers_cannot_substitute_the_owner_cursor_or_pair(self):
        for batch, path in ((8, (0,)), (75, (1, 2, 5, 0)), (88, (1, 2)), (88, (1, 3, -1, 0, 2)),
                            (100, (1, 2)), (100, (1, 7, 2, 2, 1))):
            trace = deepcopy(self.host.trace)
            for view in row(trace, batch)["views"].values():
                item = view["receipts"][0]["details"]
                for key in path[:-1]:
                    item = item[key]
                item[path[-1]] = 8 if path == (1, 2) and batch == 100 else "other"
            with self.subTest(batch=batch, path=path), self.assertRaises(ValueError):
                self.host.replay(self.result, trace)

    def test_pending_owner_or_read_stops_the_script_and_replay(self):
        for batch in (8, 75, 88, 100):
            host = ReleaseFixture(self.fixture)

            def submit(commands):
                return host.submit(commands, pending_queue=1 if host.batch + 1 == batch else None)

            with self.subTest(batch=batch), self.assertRaisesRegex(ValueError, "DEPLOY_STATE_PENDING"):
                activation_race.exercise(RUN, evidence.KEYS, "ModelRelease", submit)
            self.assertEqual(host.batch, batch)
            with TemporaryDirectory() as tmp:
                host.save(Path(tmp), host.trace, scenario="ModelRelease", refused="pending")
                report = activation_replay.diagnose(Path(tmp))
                self.assertEqual((report["status"], report["last_complete_batch"]), ("incomplete", batch - 1))
                self.assertNotIn("targets", report)
