"""Offline replay of the unsigned ModelRelease and ModelRecorded scenarios."""
from collections import Counter
from copy import deepcopy
import json
import os
from pathlib import Path
import re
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


def deploy_width(prefix):
    """The short DER length excludes two header bytes. Include both in the hex width."""
    require(re.fullmatch(r"`304[345]02[0-9a-f]{10}`", prefix), "unexpected deploy prefix")
    return 2 * (2 + bytes.fromhex(prefix[1:-1])[1])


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


def confirmation_facts(trace, position, assignment, offer, status):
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
        return tuple(bytes.fromhex(payload) for payload in expected)

    def infer_widths(self, rows, trace, *, known=()):
        """Fit one synthetic width per writer for reports without deploy prefixes."""
        widths = dict(known)
        # Each receipt must introduce at most one ID of unknown width.
        # Start with 140 digits, then fit 138, 140 or 142 at its first
        # appearance. Later occurrences must reuse that width. IDs
        # absent from all receipts retain the synthetic default.
        for (batch, _, _, _, _, size, _), item in zip(rows, trace, strict=True):
            self.assertEqual(item["batch"], batch)
            raw = json.dumps(receipt(trace, batch, item["queue"]), separators=(",", ":"))
            ids = Counter(int(value) for value in re.findall(r'"([0-9]{140})"', raw))
            gap = size - len(raw.encode()) - sum((widths[i] - 140) * count
                                                 for i, count in ids.items() if i in widths)
            new = ids.keys() - widths.keys()
            if new:
                number, = new
                self.assertIn(gap, (-2 * ids[number], 0, 2 * ids[number]), batch)
                widths[number] = 140 + gap // ids[number]
            else:
                self.assertEqual(gap, 0, batch)
        # Writer IDs count submissions, including both queues of a race.
        return {i: widths.get(i, 140) for i in range(1, len(rows) + 1)}

    def fit_table(self, rows, fixture, scenario, controller, *, widths=None, known=()):
        """Check public receipt shapes at the supplied heights. IDs here are synthetic."""
        count = {"ModelPast": 108, "ModelSends": 108, "ModelPastPair": 117, "ModelPastResume": 115,
                 "ModelRestart": 42, "ModelRestartHeld": 42, "ModelRestartNote": 48}.get(scenario, 100)
        self.assertEqual([r[0] for r in rows], list(range(1, count + 1)))
        heights = [r[3] for r in rows]
        self.assertTrue(all(a < b for a, b in zip(heights, heights[1:])))

        class Reported(controller):
            def height(self):
                return heights[self.batch - 1]

            def deploy_id(self, number):
                return str(number).zfill(140 if widths is None else widths[number])

        if widths is None:
            probe = Reported(fixture)
            probe.run(scenario)
            widths = self.infer_widths(rows, probe.trace, known=known)

        host = Reported(fixture)
        result = host.run(scenario)
        self.assertEqual(host.replay(result, host.trace), result)
        for (batch, slot, kind, at, _, size, depth), entry in zip(rows, host.trace, strict=True):
            reply = receipt(host.trace, batch)
            self.assertEqual((entry["batch"], entry["role"], entry["queue"]), (batch, slot, 1))
            self.assertEqual((reply["kind"], compact_size(reply)), (kind, size), batch)
            self.assertEqual(levels(reply), depth, batch)
            if batch == 1:
                self.assertNotIn("height", reply)
            else:
                self.assertEqual(reply["height"], at)
        return host, result

    def test_reported_heights_receipts_and_charges(self):
        report = Path(__file__).resolve().parents[1] / "docs/handoffs/claude_shard_runs_of_model_release.md"
        table = report.read_text().split("## Every command")[1].split("## Limits")[0]
        rows = []
        for line in table.splitlines():
            fields = [item.strip() for item in line.strip("|").split("|")]
            if len(fields) == 7 and fields[0].isdigit():
                batch, role, kind, *numbers = fields
                rows.append((int(batch), role, kind, *(int(n.replace(",", "")) for n in numbers)))
        pages = {}

        class Counted(ReleaseFixture):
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

        host, result = self.fit_table(rows, self.fixture, "ModelRelease", Counted)
        requests = self.check_reconstruction(host.trace)
        self.assertEqual(tuple(map(len, requests)), (2739, 2750))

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

        # Only the control ran in the morning. Replay the indexed
        # copy at these same heights to compare the extra private rows.
        writes = [batch for batch, _, kind, *_ in rows if kind == "Recorded"]
        self.assertEqual(sum(costs[i] for i in writes), 4419880)
        self.assertEqual(sum(costs[i] for i in [*writes, 74, 75, 87, 88, 100]), 13868714)

        class Indexed(RecordedFixture):
            def height(self):
                return rows[self.batch - 1][3]

            def deploy_id(self, number):
                return host.deploy_id(number)

        indexed = Indexed(adapter.fixture(RUN, evidence.KEYS, recorded=True))
        indexed.run("ModelRecorded")
        self.assertEqual(indexed.trace[1:], host.trace[1:])
        self.assertEqual(self.check_reconstruction(indexed.trace), requests)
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

    def check_shifted_heights(self, original, shifted):
        # The block supplies the height. The same submissions can produce
        # different grants even with identical writers and receipt sizes.
        self.assertEqual(original.journal, shifted.journal)
        for left, right in zip(original.trace, shifted.trace, strict=True):
            self.assertEqual(left["raw"]["views"]["observer"]["term_sha256"],
                             right["raw"]["views"]["observer"]["term_sha256"], left["batch"])
        if not os.getenv("MORK_BIN"):
            return

        # Match both paths to their own command receipts, then exchange
        # just the command evidence between the two schedules.
        pairs, confirmations = [], []
        for trace, other in ((original.trace, shifted.trace), (shifted.trace, original.trace)):
            for pair in (receipt(trace, 75)["details"][1][2], receipt(trace, 100)["details"][1]):
                pairs.append((release_facts(trace, pair), ("Matched", "d5", "d8", "d11", "d13", "d16")))
                pairs.append((release_facts(other, pair), None))
            for batch in READS:
                for item in observations(trace, batch):
                    at = WRITES[item[0]]
                    expected = ("Confirmed", *(f"d{i}" for i in range(at - 3, at + 1)))
                    confirmations.append((confirmation_facts(trace, *item), expected))
                    confirmations.append((confirmation_facts(other, *item), None))
        mork = Path(os.environ["MORK_BIN"])
        self.assertEqual(compare_actions(mork, "model_release_race.mm2", pairs), dict(Matched=4, withheld=4))
        self.assertEqual(compare_actions(mork, "model_recorded.mm2", confirmations), dict(Confirmed=22, withheld=22))

    def paired_rows(self):
        """Join the two full tables by batch, keeping each run's columns together."""
        report = Path(__file__).resolve().parents[1] / "docs/handoffs/claude_shard_runs_of_model_recorded.md"
        text = report.read_text()

        def table(title):
            for line in text.split(title, 1)[1].split("\n##", 1)[0].splitlines():
                if line.startswith("| "):
                    fields = [x.strip().replace(",", "") for x in line.strip("|").split("|")]
                    if fields[0].isdigit():
                        yield fields

        searches = {}
        for batch, kind, left, right, delta, _, sizes, depths in table("### The searches"):
            self.assertEqual(int(left) - int(right), int(delta))
            searches[int(batch)] = (kind, (int(left), int(right)), tuple(map(int, sizes.split("/"))),
                                    tuple(map(int, depths.split("/"))))
        self.assertEqual(list(searches), [74, 75, 87, 88, 100])
        rows = ([], [])
        widths = ({}, {})
        executions = table("## Execution height and depth for every batch of both runs")
        for charges, execution in zip(table("## Every batch"), executions, strict=True):
            batch, role, kind, left, right, delta, a, b = charges
            number, h1, d1, id1, h2, d2, id2 = execution
            self.assertEqual(batch, number)
            i = int(batch)
            self.assertEqual(int(left) - int(right), int(delta), i)
            for side, (cost, length, height, level, prefix) in enumerate(
                    ((left, a, h1, d1, id1), (right, b, h2, d2, id2))):
                price, size, at, depth = map(int, (cost, length, height, level))
                widths[side][i] = deploy_width(prefix)
                if i in searches:
                    name, prices, sizes, depths = searches[i]
                    self.assertEqual((kind, price, size, depth), (name, prices[side], sizes[side], depths[side]))
                rows[side].append((i, role, kind, at, price, size, depth))

        self.assertEqual(sum(widths[0][i] != widths[1][i] for i in widths[0]), 42)
        self.assertEqual(sum(a[5] != b[5] for a, b in zip(*rows, strict=True)), 95)
        return rows, widths, searches

    def test_paired_search_savings_and_cost_of_eight_confirmations(self):
        rows, widths, searches = self.paired_rows()
        writes = list(WRITES.values())
        releases = (74, 75), (87, 88, 100)
        request_sizes = (2743, 2746), (2745, 2754)
        totals = []
        turns = []
        for side, (scenario, controller) in enumerate((("ModelRecorded", RecordedFixture),
                                                       ("ModelRelease", ReleaseFixture))):
            fixture = adapter.fixture(RUN, evidence.KEYS, recorded=scenario == "ModelRecorded")
            self.assertEqual((rows[side][0][3], rows[side][-1][3]), ((7447, 8211), (8267, 9025))[side])
            self.assertEqual(Counter(r[6] for r in rows[side]), {2: 1, 12: 77, 13: 18, 14: 2, 16: 1, 17: 1})
            host, _ = self.fit_table(rows[side], fixture, scenario, controller, widths=widths[side])
            requests = self.check_reconstruction(host.trace)
            self.assertEqual(tuple(map(len, requests)), request_sizes[side])
            # Moving all heights changes the assignment in both wire
            # requests while preserving every published size and depth.
            moved = [(i, slot, kind, at - 4000, *rest) for i, slot, kind, at, *rest in rows[side]]
            shifted, _ = self.fit_table(moved, fixture, scenario, controller, widths=widths[side])
            for before, after in zip(requests, self.check_reconstruction(shifted.trace), strict=True):
                self.assertEqual(len(before), len(after))
                self.assertNotEqual(before, after)
            self.check_shifted_heights(host, shifted)

            # Keep the controller and heights. The other run's writer
            # widths alone should reproduce its entire size column.
            peer = 1 - side
            resized = [(*r[:5], other[5], r[6]) for r, other in zip(rows[side], rows[peer], strict=True)]
            swapped, _ = self.fit_table(resized, fixture, scenario, controller, widths=widths[peer])
            self.assertEqual(tuple(map(len, self.check_reconstruction(swapped.trace))), request_sizes[peer])

            self.assertEqual([i for i, _, kind, *_ in rows[side] if kind == "Recorded"], writes)
            costs = {r[0]: r[4] for r in rows[side]}
            other = costs.keys() - {1, *writes, *searches}
            self.assertEqual(len(other), 86)
            totals.append([sum(costs[i] for i in group) for group in ((1,), writes, *releases, other, costs)])
            turns.append([sum(costs[i] for i in range(start, start + 11)) for start in (19, 30, 41, 52, 63, 76, 89)])
        self.assertEqual(totals, [[826825, 4693315, 3069512, 4188094, 46504207, 59281953],
                                  [804175, 4446931, 3992016, 5439898, 46491637, 61174657]])
        self.assertEqual([rows[0][i - 1][4] - rows[1][i - 1][4] for i in writes],
                         [19899, 23581, 26764, 29553, 32106, 35424, 38176, 40881])
        self.assertEqual(turns, [[4662586, 5263129, 5863951, 6464457, 7065224, 7665248, 8264798],
                                 [4639691, 5235654, 5831863, 6428992, 7026497, 7622093, 8218517]])

    def test_repeat_ranges_preserve_turn_order_and_bound_the_other_commands(self):
        # The repeat report at 7def159 supplies ranges, not a third batch table.
        (indexed, first), _, searches = self.paired_rows()
        gaps = {a[0]: a[4] - b[4] for a, b in zip(indexed, first, strict=True)}
        repeat = 61180891
        drift = repeat - sum(r[4] for r in first)
        self.assertEqual((drift, drift - 6433, repeat - sum(r[4] for r in indexed)), (6234, -199, 1898938))

        # Sum the limits for the commands actually in a turn. This interval
        # needs no independence assumption and need not be attained.
        limits = dict(Hear=(-201, 396), Ask=(-913, 534), QueryAttempt=(-273, 166),
                      ModelStarted=(-743, 392), Note=(-1160, 836), Started=(-1028, 494),
                      Held=(-551, 543), Recorded=(-572, 569), Pause=(-205, 369))
        turns = []
        for start in (19, 30, 41, 52, 63, 76, 89):
            turn = first[start - 1:start + 10]
            bounds = [sum(limits[r[2]][side] for r in turn) for side in (0, 1)]
            self.assertEqual(bounds, [-6832, 4999])
            gap = sum(gaps[r[0]] for r in turn)
            self.assertGreater(gap, bounds[1])
            turns.append((gap, round(100 * gap / sum(r[4] for r in turn), 3)))
        self.assertEqual(turns, [(22895, 0.493), (27475, 0.525), (32088, 0.55), (35465, 0.552),
                                 (38727, 0.551), (43155, 0.566), (46281, 0.563)])

        # Remove installation, both pins, all three pages and eight writes
        # from both comparisons. The two endpoints for Recorded each occur
        # at least once. Only the price change at page 100 is unspecified.
        other = gaps.keys() - {1, *searches, *WRITES.values()}
        residual = sum(gaps[i] for i in other)
        self.assertEqual((len(other), residual, residual + gaps[1]), (86, 12570, 35220))
        rest = drift - 6433 - (-149 + 83) - (-1387 + 1090)
        low, high = limits["Recorded"]
        lower = rest - 1090 - (low + 7 * high)
        upper = rest + 1387 - (7 * low + high)
        self.assertEqual((lower, upper), (-4337, 4986))
        self.assertEqual((residual - upper, residual - lower), (7584, 16907))

    def test_five_digit_heights_and_writer_widths_change_different_evidence(self):
        (_, first), (_, widths), _ = self.paired_rows()
        original, _ = self.fit_table(first, self.fixture, "ModelRelease", ReleaseFixture, widths=widths)
        requests = self.check_reconstruction(original.trace)

        def control(heights, shortened):
            class Synthetic(ReleaseFixture):
                def height(self):
                    return heights[self.batch - 1]

                def deploy_id(self, number):
                    return str(number).zfill(140 if number in shortened else widths[number])

            host = Synthetic(self.fixture)
            result = host.run("ModelRelease")
            self.assertEqual(host.replay(result, host.trace), result)
            sizes = [compact_size(receipt(host.trace, i)) for i in range(1, 101)]
            changed = [r[0] for r, size in zip(first, sizes, strict=True) if r[5] != size]
            return host, changed

        # Interpolate between the reported endpoints. The 98 intervening
        # heights are synthetic. Run, URI and writer identities stay fixed.
        heights = [9500 + (10272 - 9500) * i // 99 for i in range(100)]
        moved, changed = control(heights, ())
        self.assertEqual(changed, list(range(66, 101)))
        self.check_shifted_heights(original, moved)
        for old, new in zip(requests, self.check_reconstruction(moved.trace), strict=True):
            self.assertNotEqual(old, new)

        def term(host, i):
            return row(host.trace, i)["views"]["observer"]["term_sha256"]

        # Two different schedules reproduce the *count* of size changes.
        # Only commands referring to the substituted writers change terms.
        for schedule, writer, batches in ((heights, 14, [5, 7, 8, 9, 15, 16]),
                                          ([r[3] for r in first], 15, [5, 7, 8, 9, 16])):
            self.assertEqual((widths[3], widths[writer]), (142, 142))
            altered, changed = control(schedule, (3, writer))
            self.assertEqual(len(changed), 91)
            self.assertEqual(tuple(map(len, self.check_reconstruction(altered.trace))), (2743, 2754))
            self.assertEqual([i for i in range(1, 101) if term(original, i) != term(altered, i)], batches)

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
