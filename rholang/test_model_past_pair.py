"""Recover one pair from verified reads alone. Audit against the original writes separately."""
from copy import deepcopy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (activation_race, activation_replay, check_replies, evidence, model_clients, model_counted,
               model_flat, model_past, model_past_pair as pair, model_past_worker as worker, model_window,
               test_model_release_race as release)
from .probe import require
from .test_activation_race import RUN, URI
from .test_gslt import emitted
from .test_model_past import PAUSES, PastFixture, page_comparison
from .test_model_release_race import WRITES, compact_size, levels, observations
from .test_model_return import broken_relay_evidence
from .test_trial_check import receipt, row


class PairFixture(PastFixture):
    model = pair.MODEL
    reads = pair.READS

    def reply(self, request, deploy):
        result = super().reply(request, deploy)
        if self.batch == 86:
            self.earlier = self.state
        return result

    def emitted_page(self, position, pause):
        """Run the emitted Pause arm on the preceding Ask, before sealPast replaces its rows."""
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].splitlines()
        pause_arm, = (arm.strip() for arm in arms if '["Rests"]' in arm)
        ask = receipt(self.trace, pause - 1)
        signal = ["Answer", ask["effect"][1], ["Rests"]]
        kind, after, effect, details = emitted(pause_arm, "helper", ask["state"][0], signal)
        require((kind, effect, details) == ("Pause", ["Quiet"], []), "unexpected Pause reduction")
        cursor = ["Checkpoint", position, 11 + 4 * position, self.deploy_id(pause)]
        require(len(after[3][1]) == (15 if position == 1 else 5), "unexpected Pause length")
        return [cursor, after[3][1]]


def reported_walk(name):
    report = Path(__file__).resolve().parents[1] / f"docs/handoffs/claude_shard_runs_of_model_past_{name}.md"
    table = report.read_text().split("## Every batch", 1)[1].split("\n## ", 1)[0]
    rows, widths = [], {}
    for line in table.splitlines():
        fields = [item.strip().replace(",", "") for item in line.strip("|").split("|")]
        if not fields[0].isdigit():
            continue
        batch, role, kind, height, cost, size, depth, prefix = fields
        require(int(batch) == len(rows) + 1, "missing or repeated batch")
        rows.append((int(batch), role, kind, *map(int, (height, cost, size, depth))))
        widths[int(batch)] = release.deploy_width(prefix)
    return rows, widths


def observe(state, signal, batch=200, role="runner"):
    writer = f"peek-{batch}"
    height = 2000 + batch
    kind, after, effect, details = pair.MODEL.transition(
        state, role, signal, writer, run=RUN, height=height, preferred=worker.A)
    if after != state:
        raise AssertionError("read changed the controller")
    return model_flat.pack(dict(run=RUN, kind=kind, height=height, effect=effect, details=details)), writer


def restart(trace, *, capacity=65536, joined=True):
    """Withhold every command and receipt before the selected cold walk."""
    batches = iter(range(110, 118) if joined else range(101, 110))

    def peek(commands):
        i = next(batches)
        return [(receipt(trace, i), row(trace, i)["deploy"])]

    return worker.cold_notes(RUN, peek, [], capacity=capacity, joined=joined)


class PairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = pair.fixture(RUN, evidence.KEYS)
        cls.enterClassContext(patch.object(model_window, "repaired", return_value=cls.fixture[1][:6]))
        cls.host = PairFixture(cls.fixture)
        cls.result = cls.host.run("ModelPastPair")

    def test_two_cold_walks_from_the_same_eight_turns(self):
        trace = self.host.trace
        self.assertEqual(self.result["observations"], 117)
        self.assertEqual(self.host.replay(self.result, trace), self.result)
        self.assertEqual(self.result["request_bytes"], [12457, 11002])
        self.assertEqual(self.result["grants"], [[self.host.deploy_id(i) for i in grant]
                                                 for grant in ((90, 92), (77, 79))])
        self.assertEqual(restart(trace[100:109], joined=False), restart(trace[109:]))
        self.assertEqual([sum(compact_size(receipt(trace, i)) for i in group)
                          for group in (range(101, 110), range(110, 118))], [19506, 19700])
        self.assertEqual([levels(receipt(trace, i)) for i in (101, 102, 110)], [13, 13, 14])
        for joined in (False, True):
            with self.assertRaisesRegex(ValueError, "exceeds reader capacity"):
                restart(trace, capacity=12456, joined=joined)
            self.assertEqual(restart(trace, capacity=12457, joined=joined), restart(trace))

    def test_same_prefix_as_model_past_but_only_the_join_needs_a_private_confirmation(self):
        control = PastFixture(model_past.fixture(RUN, evidence.KEYS))
        control.run("ModelPast")
        self.assertNotEqual(control.source, self.host.source)
        self.assertEqual(control.trace[1:101], self.host.trace[1:101])
        self.assertEqual(control.state, self.host.state)
        expected = restart(self.host.trace)

        def recover(state, joined):
            batches = iter(range(110, 118) if joined else range(101, 110))

            def read(commands):
                (role, signal), = commands
                return [observe(state, signal, next(batches), role)]

            result = worker.cold_notes(RUN, read, [], capacity=65536, joined=joined)
            self.assertEqual(list(batches), [])
            return result

        state = deepcopy(self.host.state)
        key = (self.host.deploy_id(81), self.host.deploy_id(82))
        state[-2] = {key: state[-2][key]}
        self.assertEqual(recover(state, True), expected)
        state[-2].clear()
        self.assertEqual(recover(state, False), expected)
        self.assertIsNone(pair.MODEL.transition(state, "runner", ["PastPair", []], "read",
                                              run=RUN, height=2200, preferred=worker.A))

    def test_same_joined_receipt_size_can_give_different_cold_walk_totals(self):
        # Two synthetic schedules fit the reported 7,214 bytes at batch 110.
        # Vary only the writers of an earlier lookup and an earlier page read.
        walks = []
        for narrow in ((89, 95), (89, 95, 101, 103)):
            class Scheduled(PairFixture):
                def deploy_id(self, number):
                    return str(number).zfill(140) if number in narrow else super().deploy_id(number)

            host = Scheduled(self.fixture, first=15000)
            host.run("ModelPastPair")
            trace = host.trace
            self.assertEqual((compact_size(receipt(trace, 110)), levels(receipt(trace, 110))), (7214, 14))
            self.assertEqual(restart(trace, joined=False), restart(trace))
            walks.append(trace)
        self.assertEqual(walks[0][109:], walks[1][109:])
        self.assertEqual(sum(compact_size(receipt(walks[0], i)) for i in range(110, 118)), 19710)
        self.assertEqual([sum(compact_size(receipt(trace, i)) for i in range(101, 110))
                          for trace in walks], [19517, 19513])

    def test_reported_prices_and_bytes_separate_the_lookups_and_the_initial_lesson(self):
        rows, widths = reported_walk("pair")
        self.assertEqual(len(rows), 117)

        def totals(first, last):
            group = rows[first - 1:last]
            return sum(r[4] for r in group), sum(r[5] for r in group)

        self.assertEqual(totals(1, 117), (38212041, 260250))
        self.assertEqual(totals(1, 100), (35117301, 221049))
        self.assertEqual(totals(101, 102), (461000, 7017))
        self.assertEqual(totals(110, 110), (448327, 7214))
        self.assertEqual(totals(103, 108), (926131, 9986))
        self.assertEqual(totals(111, 116), (926268, 9988))
        for batch in (109, 117):
            self.assertEqual(rows[batch - 1][4:], (166507, 2498, 11))
        self.assertEqual(totals(101, 109), (1553638, 19501))
        self.assertEqual(totals(110, 117), (1541102, 19700))
        for first, second in zip(rows[102:109], rows[110:], strict=True):
            delta = tuple(b - a for a, b in zip(first[4:], second[4:], strict=True))
            self.assertEqual(delta, (137, 2, 0) if first[0] == 104 else (0, 0, 0))
            self.assertEqual(delta[1], widths[second[0]] - widths[first[0]])

    def test_reported_schedule_recovers_both_grants_and_the_emitted_pause_rows(self):
        rows, widths = reported_walk("pair")
        fit = release.ReleaseRaceTests().fit_table
        host, result = fit(rows, self.fixture, "ModelPastPair", PairFixture, widths=widths)
        trace = host.trace
        self.assertEqual(result["request_bytes"], [12463, 11000])
        self.assertEqual(restart(trace[100:109], joined=False), restart(trace[109:]))
        current, prior, joined = (receipt(trace, i)["details"][1] for i in (101, 102, 110))
        self.assertEqual(joined[1:4], [*current[1:3], current[3:]])
        self.assertEqual(joined[4][1:-1], prior[1:])
        self.assertEqual(joined[4][-1], ["OwnerConfirmed", *receipt(trace, 84)["details"]])
        self.assertEqual(compact_size(joined[4][-1]), 451)

        cases = []
        for position, pause in enumerate(PAUSES[:-1], 1):
            page = host.emitted_page(position, pause)
            self.assertEqual(receipt(trace, pause)["details"], page)
            for batch in (110 - position, 118 - position):
                self.assertEqual(receipt(trace, batch)["details"][1], page)
                cases.append(page_comparison(trace, pause, batch))
        if os.getenv("MORK_BIN"):
            mork = Path(os.environ["MORK_BIN"])
            self.assertEqual(compare_actions(mork, "model_past.mm2", cases), {"Recovered": 14})
            grant = comparison(trace, 9, receipt(trace, 110))
            self.assertEqual(compare_actions(mork, "model_past_pair.mm2", [grant]), {"Recovered": 1})

    def test_only_the_most_recent_page_has_a_second_owner_record_in_the_join(self):
        original = restart(self.host.trace)
        cases = []
        for position, pause in enumerate(PAUSES[:-1], 1):
            # All four readers on both routes see the same changed owner.
            # The independent Recorded and Pause receipts remain intact.
            changed = deepcopy(self.host.trace)
            for batch in (110 - position, 118 - position):
                for view in row(changed, batch)["views"].values():
                    statement = view["receipts"][0]["details"][1][1][1][2]
                    self.assertEqual(statement[-1], self.host.deploy_id(pause - 2))
                    statement[-1] = "9" * len(statement[-1])
                cases.append(page_comparison(self.host.trace, pause, batch))
                facts, _ = page_comparison(changed, pause, batch)
                cases.append((facts, None))
            separate = restart(changed, joined=False)
            self.assertNotEqual(separate[0]["request_body"], original[0]["request_body"])
            if position == 7:
                self.assertEqual(separate[1], original[1])
                with self.assertRaisesRegex(ValueError, "different recorded confirmation"):
                    restart(changed)
            else:
                self.assertNotEqual(separate[1]["request_body"], original[1]["request_body"])
                self.assertEqual(restart(changed), separate)
            with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                self.host.replay(self.result, changed)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_past.mm2", cases)
            self.assertEqual(counts, {"Recovered": 14, "withheld": 14})

    def test_two_extra_reads_from_the_older_key_cover_the_other_six_confirmations(self):
        # These reads are outside the measured run. Start with just the
        # joined walk. The earlier release search is an independent oracle.
        trace = self.host.trace
        newer, older = restart(trace[109:])

        def continuation(minimum, pin, batch):
            signal = ["ReleaseHistory", "Continue", minimum, pin]
            model_counted.command_term(RUN, URI, signal)
            reply, _ = observe(self.host.state, signal, batch)
            return reply["details"][1]

        first = continuation(newer["position"], [older["position"], *older["key"]], 118)
        tag, _, count, path = first
        self.assertEqual((tag, count, [entry[0][0] for entry in path]), ("TooFar", 9, [7, 6, 5, 4, 3]))
        self.assertEqual(path[0][0], [7, *older["previous"]])
        self.assertEqual(path, receipt(trace, 88)["details"][1][3])
        last = continuation(count, path[-1][0], 119)
        self.assertEqual(last[1:], receipt(trace, 100)["details"][1][1:])
        self.assertEqual(last[7][0], "Archived")
        self.assertEqual(path[-1][1], [last[7][1], last[7][2][2][1]])
        for position, _, offer, (status, send, hold, owner) in (*observations(trace, 88), *observations(trace, 100)):
            statement = ["Did", "send.0", [status, ["Accepted", RUN, offer, send], hold, owner]]
            for batch in (111 - position, 119 - position):
                self.assertEqual(receipt(trace, batch)["details"][1][1][1], statement)

    def test_same_pair_as_the_head_advances(self):
        old, new = self.host.earlier, self.host.state
        key = [8, *old[4][1]]
        self.assertEqual((old[4][0], new[4][0]), (8, 9))

        def recover(first, later, target, joined):
            seen = []

            def peek(commands):
                (role, signal), = commands
                self.assertEqual(role, "runner")
                self.assertIn(signal[0], pair.READS)
                worker.command_term(RUN, URI, signal)
                seen.append(signal)
                return [observe(first if len(seen) == 1 else later, signal, len(seen))]

            result = worker.cold_notes(RUN, peek, [], capacity=65536, target=target, joined=joined)
            if not joined:
                self.assertEqual(seen[1], ["ModelHistory", [7, *old[5][7][0]]])
            return result

        control = recover(old, old, [], False)
        for joined in (False, True):
            self.assertEqual(recover(old, new, [], joined), control)
            self.assertEqual(recover(new, new, key, joined), control)
        with self.assertRaisesRegex(ValueError, "backwards"):
            recover(new, old, key, False)

    def test_only_the_read_route_and_indexed_peeks(self):
        source = pair.MODEL.install(RUN, model_clients.KEYS, preferred=worker.A)
        guard = self.host.source.split('["PastPair", target]] => {')[1].split("new result")[0]
        self.assertIn('if (actor == "clientA")', guard)
        self.assertIn("for (@index <<- archive)", guard)
        self.assertNotIn("cell", guard)
        for before, after in (
            ("position > 3 and not (position > index.nth(0))", "position > 2"),
            ("[position - 1, old, grant]", "[position, old, grant]"),
            ("debit == [event, 1, 2, key, []]", "debit != []"),
            ("pastPair!(index, target, height, *result)", "Nil"),
            ("out!([height, target, index.nth(0), current, prior])", "Nil"),
        ):
            self.assertEqual(source.count(before), 1)
            with self.subTest(before=before), self.assertRaises(ValueError):
                check_replies.check(source.replace(before, after))

    def test_bad_key_and_missing_slot_never_publish_a_pair_or_take_the_cell(self):
        state = self.host.state
        signal = ["PastPair", []]
        for role in ("helper", "owner", "agent"):
            self.assertEqual(observe(state, signal, role=role)[0]["kind"], "Ignored")
        for target in ([3, *state[5][3][0]], [8, *state[4][1]], [10, *state[4][1]], [9, "other", "writer"]):
            self.assertEqual(observe(state, ["PastPair", target])[0]["details"][1], [])
        for index, key in ((5, 8), (5, 9), (-2, (self.host.deploy_id(81), self.host.deploy_id(82)))):
            bad = [*state]
            bad[index] = bad[index].copy()
            del bad[index][key]
            self.assertIsNone(pair.MODEL.transition(bad, "runner", signal, "read", run=RUN,
                                                   height=2100, preferred=worker.A))
            self.assertEqual(observe(bad, ["PastPage", state[-1][8][0]])[0]["kind"], "PastPage")
            event = ["Event", state[0][2][1], state[1][1], "query-send"]
            self.assertEqual(pair.MODEL.transition(bad, "agent", event, "event", run=RUN,
                                                  height=2101, preferred=worker.A)[0], "Hear")

    def test_flat_reader_checks_links_debits_heights_and_the_original_lesson(self):
        # Entries 0 and 1 are the newer and the preceding slot. The script
        # deliberately gives them identical repair versions and tool results.
        for joined in (False, True):
            for i in (0, 1):
                for path, value in (
                    ((1, 1, 0), "Either"), ((1, 1, 2, 0), "clientB"), ((1, 1, 2, 1), "wrong"),
                    ((1, 1, 2, 2), True), ((1, 1, 3), "Spaced1"), ((1, 2), "other"),
                    ((1, 3, 1, 2, 2), "wrong"), ((1, 3, 3, 1, 3), "other"), ((1, 4, 4, 1), 258),
                    ((1, 4, 7, 1, 1), "D"), ((1, 6), 1), ((2, 2), 1), ((3, 0, 3), "other"),
                    ((3, 1, 0), "other"), ((3, 1, 1), True), ((3, 1, 2), 3), ((3, 1, 3, 1), "other"),
                ):
                    trace = deepcopy(self.host.trace[109:] if joined else self.host.trace[100:109])
                    view = receipt(trace, 110 if joined else 101 + i)["details"][1]
                    item = (view[3][1] if i == 0 else view[4][4]) if joined else view[4]
                    for field in path[:-1]:
                        item = item[field]
                    item[path[-1]] = value
                    with self.subTest(joined=joined, slot=i, path=path), self.assertRaises(ValueError):
                        restart(trace, joined=joined)
            for path in ((-10, 2, 1), (-9, 2, 5, 1), (-2, 2, 2)):
                trace = deepcopy(self.host.trace[109:] if joined else self.host.trace[100:109])
                item = receipt(trace, 117 if joined else 109)["details"][1][1]
                for field in path[:-1]:
                    item = item[field]
                item[path[-1]] = "different"
                with self.subTest(joined=joined, lesson=path), self.assertRaises(ValueError):
                    restart(trace, joined=joined)

    def test_the_step_before_the_pair_and_the_repair_on_every_older_page(self):
        for joined in (False, True):
            start = 110 if joined else 101
            trace = deepcopy(self.host.trace[start - 1:])
            prior = receipt(trace, 110)["details"][1][4] if joined else receipt(trace, 102)["details"][1]
            prior[3][0] = "unrelated-Step"
            with self.assertRaisesRegex(ValueError, "previous Step"):
                restart(trace, joined=joined)
            trace = deepcopy(self.host.trace[start - 1:])
            receipt(trace, 112 if joined else 104)["details"][1][1][1][2][1][2][3] = "other-Step"
            with self.assertRaisesRegex(ValueError, "previous Step"):
                restart(trace, joined=joined)
            for batch in range(111 if joined else 103, 118 if joined else 110):
                for field, replacement in ((4, ["Number", 260]), (5, "different-repair"),
                                           (6, self.host.deploy_id(92)), (7, ["Ids", ["A", "D"]])):
                    trace = deepcopy(self.host.trace[start - 1:])
                    rows = receipt(trace, batch)["details"][1][1]
                    rows[1][2][1][2][field] = replacement
                    with self.subTest(batch=batch, field=field), self.assertRaises(ValueError):
                        restart(trace, joined=joined)

    def test_the_confirmation_cannot_supply_the_missing_model_start(self):
        trace = deepcopy(self.host.trace[109:])
        prior = receipt(trace, 110)["details"][1][4]
        prior[4][1][4][6] = "other-Note"
        with self.assertRaises(ValueError):
            restart(trace)
        trace = deepcopy(self.host.trace[109:])
        receipt(trace, 110)["details"][1][4][5][-1] = "other-owner"
        with self.assertRaises(ValueError):
            restart(trace)
        trace = deepcopy(self.host.trace[109:])
        receipt(trace, 110)["details"][1][3][0][1] = "other-Start"
        with self.assertRaises(ValueError):
            restart(trace)

    def test_consistent_substitution_needs_the_independent_writes(self):
        trace = deepcopy(self.host.trace)
        for view in row(trace, 110)["views"].values():
            newer, prior = view["receipts"][0]["details"][1][3:]
            entry = prior[4]
            newer[0][1] = prior[1][2] = entry[1][1][2][1] = entry[3][0][3] = entry[3][1][3][1] = "other-Start"
        original, changed = (restart(source)[1] for source in (self.host.trace, trace))
        self.assertNotEqual(changed["request_body"], original["request_body"])
        self.assertEqual(changed["value"], original["value"])
        with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
            self.host.replay(self.result, trace)

    def test_pending_joined_read_stops_before_the_second_page_walk(self):
        host = PairFixture(self.fixture)

        def submit(commands):
            return host.submit(commands, pending_queue=1 if host.batch == 109 else None)

        with self.assertRaisesRegex(ValueError, "DEPLOY_STATE_PENDING"):
            activation_race.exercise(RUN, evidence.KEYS, "ModelPastPair", submit)
        self.assertEqual(host.batch, 110)
        with TemporaryDirectory() as tmp:
            host.save(Path(tmp), host.trace, scenario="ModelPastPair", refused="pending")
            stopped = activation_replay.diagnose(Path(tmp))
            self.assertEqual(stopped["last_complete_batch"], 109)
            self.assertNotIn("grants", stopped)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare both Notes with their grants")
    def test_mm2_checks_both_grants_and_the_prior_confirmation(self):
        cases = []
        for first in (100, 810, 1100):
            host = self.host if first == 1100 else PairFixture(self.fixture, first)
            if host is not self.host:
                host.run("ModelPastPair")
            for position in range(4, 10):
                key = host.state[5][position][0]
                reply, _ = observe(host.state, ["PastPair", [position, *key]])
                facts, expected = comparison(host.trace, position, reply)
                cases.append((facts, expected))
                cases.extend(broken_relay_evidence(facts))
                # Change the link, slot, and debit together. The earlier
                # submission is independent and still names the real Start.
                original = expected[2]
                changed = [tuple("other" if x == original else x for x in fact)
                           if fact[0] != "Original" else fact for fact in facts]
                cases.append((changed, None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_past_pair.mm2", cases)
        self.assertEqual(counts, {"Recovered": 18, "withheld": 18 * 69})


def comparison(trace, position, observation):
    """Intern compound terms so equality covers every field, including the MM2 manifests."""
    atoms = {}

    def atom(value):
        return atoms.setdefault(json.dumps(value), f"x{len(atoms)}")

    def original(side, batch):
        started = receipt(trace, batch - 5)
        start, _, event, step, _, _, _ = started["details"]
        fields = started["state"][2][2:]
        _, base, wait = receipt(trace, batch - 4)["details"][2]
        offer = receipt(trace, batch - 3)["state"][2][1]
        return ("Original", side, *map(atom, (event, step, start, fields, [base, wait[2]], offer)))

    def slot(side, entry):
        step, (_, fields, base, context, offer, _, _), _, (_, debit) = entry
        event, spent, cap, key, _ = debit
        return [
            ("Slot", side, *map(atom, (context[2][1], step, fields[2][1], fields, [base, context], offer))),
            ("Debit", side, atom(event), str(spent), str(cap), *map(atom, key)),
        ]

    _, _, _, (link, current), prior = observation["details"][1]
    earlier, later = WRITES[position - 1], WRITES[position]
    older, newer = original("Prior", earlier), original("Current", later)
    cursor, page = receipt(trace, earlier + 2)["details"]
    _, _, (_, (_, _, offer, send), hold, owner) = page[1]
    facts = [
        older, newer, *slot("Prior", prior[4]), *slot("Current", current),
        ("Previous", *map(atom, (current[0], current[1][1][2][1], *link))),
        ("Recorded", *map(atom, receipt(trace, earlier)["details"])),
        ("ReadBack", *map(atom, prior[5][1:])),
        ("FrozenAt", atom(current[0]), atom(current[1][3][3][-1])),
        ("Page", *map(atom, (cursor, offer, send, hold, owner))),
    ]
    return facts, ("Recovered", *older[3:5], *newer[3:5])
