"""Compare the same MM2 turns and recovery paths with one live send or all sends."""
from copy import deepcopy
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, evidence, model_body, model_clients, model_delivery, model_flat, model_past, model_sends,
               model_window, test_model_past, test_model_release_race as release)
from .test_activation_race import RUN
from .test_model_past import PAUSES, PastFixture
from .test_model_release_race import READS, WRITES, compact_size
from .test_model_return import broken_relay_evidence
from .test_trial_check import receipt, row


class Snapshots(PastFixture):
    def __init__(self, fixture, model):
        super().__init__(fixture)
        self.model = model
        self.states = {}

    def reply(self, request, deploy):
        result = super().reply(request, deploy)
        self.states[self.batch] = self.state
        return result


class SendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        original = model_past.fixture(RUN, evidence.KEYS)
        cls.enterClassContext(patch.object(model_window, "repaired", return_value=original[1][:6]))
        cls.past = Snapshots(original, model_past.MODEL)
        cls.control = cls.past.run("ModelPast")
        cls.host = Snapshots(model_sends.fixture(RUN, evidence.KEYS), model_sends.MODEL)
        cls.result = cls.host.run("ModelSends")

    def issue(self, state, command, actor="runner"):
        return model_sends.MODEL.transition(state, actor, command, "probe", run=RUN, height=2100, preferred="clientA")

    def test_same_107_commands_receipts_and_cold_request_after_installation(self):
        self.assertNotEqual(self.host.source, self.past.source)
        self.assertEqual(self.result, dict(self.control, scenario="ModelSends"))
        self.assertEqual((self.result["observations"], self.result["request_bytes"]), (108, 12457))
        self.assertEqual(self.host.trace[1:], self.past.trace[1:])
        self.assertEqual(self.host.journal, self.past.journal)
        self.assertEqual(self.host.replay(self.result, self.host.trace), self.result)
        with self.assertRaisesRegex(ValueError, "signed term"):
            self.host.replay(self.result, self.past.trace)

    def test_every_past_send_by_position_before_and_after_the_next_note(self):
        for batch, state in self.host.states.items():
            previous = self.past.states[batch]
            count, head, live, debit = state[4]
            self.assertEqual([count, head, debit], [previous[4][i] for i in (0, 1, 3)])
            self.assertEqual(state[:4] + state[6:], previous[:4] + previous[6:])
            self.assertEqual(set(state[5].get("sends", {})), set(range(1, count)))
            self.assertLessEqual(len(live), 2)
            if not count:
                continue
            for pos in range(1, count + 1):
                key = previous[5][pos][0]
                expected = previous[4][2].get(key[0], [])
                actual = [head, live["Send"]] if pos == count else state[5]["sends"][pos]
                self.assertEqual(actual, [key, expected], (batch, pos))
                kind, same, effect, details = self.issue(state, ["ModelHistory", [pos, *key]])
                self.assertEqual((kind, same, effect), ("ModelHistory", state, ["Quiet"]))
                self.assertEqual(details[1][4][2], expected)
        self.assertEqual(self.host.state[5]["sends"][1][1], [])
        self.assertEqual(len(self.past.state[4][2]), 9)

    def test_a_stale_offer_cannot_replace_the_winner_or_an_archived_claim(self):
        for batch in WRITES.values():
            offered, granted = self.host.states[batch - 3], self.host.states[batch - 2]
            command = ["Start", offered[2][1]]
            self.assertEqual(self.issue(offered, command, "owner")[:2], ("Ignored", offered))
            for later in (granted, self.host.state):
                self.assertEqual(self.issue(later, command, "helper")[:2], ("Ignored", later))
                # Both helpers can finish the read. Only one takes these two stores.
                peek = model_delivery.delivery(offered[:6], later[:6], "helper", command, "other",
                                               run=RUN, height=2100, preferred="clientA")
                self.assertEqual(peek[:2], ("Ignored", later[:6]))

    def test_delayed_head_read_does_not_learn_a_later_grant(self):
        # A joint peek took the index but hasn't read the immutable Note.
        # Let the send, confirmation and all subsequent appends finish.
        slots = self.host.state[5]
        for batch in WRITES.values():
            for i in (batch - 3, batch - 2):
                snapshot = self.host.states[i]
                delayed = [*snapshot[:5], slots, *snapshot[6:]]
                before = self.issue(snapshot, ["ModelHistory", []])[-1]
                self.assertEqual(self.issue(delayed, ["ModelHistory", []])[-1], before)
                self.assertEqual(bool(before[1][4][2]), i == batch - 2)

    def test_a_different_plausible_send_height_needs_the_original_receipt(self):
        state = deepcopy(self.host.states[75])
        state[5]["sends"][6][1][2] += 1
        _, _, _, page = self.issue(state, ["ReleaseHistory", "Before", [7, *state[4][1]]])
        # The altered time still fits between Note and the next grant.
        self.assertEqual(page[1][1][0][10], state[5]["sends"][6][1])
        trace = deepcopy(self.host.trace)
        for view in row(trace, 75)["views"].values():
            view["receipts"][0]["details"][1][1][0][10][2] += 1
        with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
            self.host.replay(self.result, trace)

    def test_late_answer_stays_with_the_original_release(self):
        state = self.host.state
        first = self.host.deploy_id(5)
        tag, decision, late, assignment = state[4][2][first]
        self.assertEqual((tag, late), ("Superseded", []))
        _, n, event, ask, repair, start, *_ = decision[2]
        command = ["AnswerModel", n, event, ask, [repair, assignment[2]], start, ["Wants", "open_tasks"],
                   model_body.reports(start)[0]]
        kind, after, effect, details = self.issue(state, command, "clientA")
        self.assertEqual((kind, effect), ("LateAnswer", ["Quiet"]))
        self.assertEqual(after[4][2][first], [tag, decision, details, assignment])
        self.assertEqual(after[4][2]["Send"], state[4][2]["Send"])
        self.assertEqual(after[:4] + after[5:], state[:4] + state[5:])
        self.assertEqual(self.issue(after, command, "clientA")[:2], ("Ignored", after))

    def test_missing_send_blocks_only_reads_of_that_position(self):
        for batch, needed in ((75, range(1, 7)), (88, range(3, 8)), (100, range(1, 4))):
            state = self.host.states[batch]
            count, head = state[4][:2]
            query = (["ReleaseHistory", "Continue", 8, self.result["cursor"]] if batch == 100 else
                     ["ReleaseHistory", "Before", [count, *head]])
            for pos in range(1, count):
                changed = deepcopy(state)
                key, send = changed[5]["sends"].pop(pos)
                self.assertIsNone(self.issue(changed, ["ModelHistory", [pos, *key]]))
                self.assertEqual(self.issue(changed, ["ModelHistory", [pos, key[0], "other"]])[-1][1], [])
                self.assertTrue(self.issue(changed, ["ModelHistory", []])[-1][1])
                event = ["Event", state[0][2][1], state[1][1], "query-send"]
                self.assertEqual(self.issue(changed, event, "agent")[0], "Hear")
                if pos not in needed:
                    self.assertEqual(self.issue(changed, query)[-1], self.issue(state, query)[-1])
                    continue
                self.assertIsNone(self.issue(changed, query), (batch, pos))
                for wrong in (head, [key[0], head[1]], [head[0], key[1]]):
                    changed[5]["sends"][pos] = [wrong, send]
                    self.assertEqual(self.issue(changed, query)[-1][1], [], (batch, pos))

    def test_losing_the_whole_archive_cannot_turn_a_grant_into_an_empty_result(self):
        state = deepcopy(self.host.state)
        del state[5]["sends"]
        for pos in range(1, state[4][0]):
            target = [pos, *state[5][pos][0]]
            self.assertIsNone(self.issue(state, ["ModelHistory", target]))
        head = self.issue(state, ["ModelHistory", []])
        self.assertEqual(head[-1][1][4][2], state[4][2]["Send"])
        self.assertIsNone(self.issue(state, ["ReleaseHistory", "Continue", 8, self.result["cursor"]]))
        del state[4][2]["Send"]
        with self.assertRaisesRegex(ValueError, "missing live send field"):
            self.issue(state, ["ModelHistory", []])

    def test_rendered_slot_ownership_and_snapshot_checks(self):
        source = model_sends.MODEL.install(RUN, model_clients.KEYS, preferred="clientA")
        self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
        for old, new in (("prior!(index.nth(0))", "prior!(index.nth(0) + 1)"),
                         ('set("Send", [])', 'set("Send", index.nth(1))'),
                         ('set("Send", ["helper"', 'set(step, ["helper"'),
                         ("@[*sends, position]!([index.nth(1)", "@[*sends, position]!([key"),
                         ("@saved <<- @[*sends", "@saved <- @[*sends"),
                         ("if (position < index.nth(0))", "if (position > index.nth(0))"),
                         ("if (target == key)", "if (target != key)"),
                         ("peekNote!([position], key, index,", "peekNote!([position], key, index.nth(2),")):
            self.assertEqual(source.count(old), 1, old)
            with self.subTest(old=old), self.assertRaises(ValueError):
                check_replies.check(source.replace(old, new))

    def test_two_reported_schedules_keep_pause_and_recovery_separate(self):
        # Reuse the observed heights and writer widths, never the baseline
        # prices for either unmeasured command. Extra heights are synthetic.
        rows, widths, searches = release.ReleaseRaceTests().paired_rows()
        for side, table in enumerate(rows):
            class Scheduled(Snapshots):
                def height(self):
                    return (table[self.batch - 1][3] if self.batch <= 100
                            else table[-1][3] + 8 * (self.batch - 100))

                def deploy_id(self, number):
                    return str(number).zfill(widths[side][number]) if number <= 100 else super().deploy_id(number)

            hosts = []
            for controller, scenario in ((model_past, "ModelPast"), (model_sends, "ModelSends")):
                host = Scheduled(controller.fixture(RUN, evidence.KEYS), controller.MODEL)
                result = host.run(scenario)
                hosts.append(host)
                self.assertEqual(result["request_bytes"], (12471, 12455)[side])
            past, sends = hosts
            self.assertEqual(sends.trace[1:], past.trace[1:])
            trace = sends.trace
            self.assertEqual([receipt(trace, i)["kind"] for i in range(1, 101)], [r[2] for r in table])
            self.assertEqual([receipt(trace, i)["kind"] for i in range(101, 109)],
                             ["ModelHistory", *(["PastPage"] * 7)])
            prices = {r[0]: r[4] for r in table}
            self.assertEqual(tuple(i for i in prices if receipt(trace, i)["kind"] == "Pause"), PAUSES)
            self.assertEqual(sum(prices[i] for i in PAUSES), (4261963, 4260504)[side])
            other = prices.keys() - {1, *PAUSES, *searches}
            self.assertEqual((len(other), sum(prices[i] for i in other)), (86, (46935559, 46678064)[side]))
            sizes = [sum(compact_size(receipt(trace, i)) for i in group)
                     for group in (range(1, 101), PAUSES, (101,), range(102, 109))]
            self.assertEqual(sizes, ([220954, 17427, 3367, 12501], [220790, 17413, 3359, 12487])[side])

            # Sample the live archive after each of the eleven commands.
            # It is private state, outside the public receipt counts above.
            def turn_totals(host):
                return [sum(compact_size(model_flat.pack(host.states[i][4])) for i in range(end - 10, end + 1))
                        for end in PAUSES[1:]]

            old, new = map(turn_totals, hosts)
            self.assertEqual((old[0], old[-1]), ((23653, 43771), (23701, 43673))[side])
            self.assertEqual((min(new), max(new)), ((20469, 20501), (20473, 20519))[side])
            self.assertEqual(sum(map(compact_size, sends.state[5]["sends"].values())), (3458, 3448)[side])

    def paired_rows(self):
        report = Path(__file__).resolve().parents[1] / "docs/handoffs/claude_shard_runs_of_model_sends.md"
        table = report.read_text().split("## Every batch", 1)[1].split("\n## ", 1)[0]
        sends, past = [], []
        for line in table.splitlines():
            fields = [item.strip().replace(",", "") for item in line.strip("|").split("|")]
            if not fields[0].isdigit():
                continue
            batch, role, kind, *numbers = fields
            height, cost, old_height, old_cost, delta, size, old_size, depth = map(int, numbers)
            self.assertEqual(cost - old_cost, delta, batch)
            sends.append((int(batch), role, kind, height, cost, size, depth))
            past.append((int(batch), role, kind, old_height, old_cost, old_size, depth))
        self.assertEqual([r[0] for r in sends], list(range(1, 109)))
        return sends, past

    def test_paired_prices_separate_the_eight_writes_three_search_pages_and_cold_walk(self):
        sends, past = self.paired_rows()
        notes = [r[0] for r in sends if r[2] == "Note"]
        self.assertEqual(notes, [13, 24, 35, 46, 57, 68, 81, 94])
        groups = ([1], notes, [75, 88, 100], [74, 87], PAUSES)
        other = set(range(1, 101)).difference(*groups)
        self.assertEqual(len(other), 78)

        def prices(group):
            return tuple(sum(rows[i - 1][4] for i in group) for rows in (sends, past))

        self.assertEqual([prices(g) for g in (*groups, other, [101], range(102, 109))],
                         [(841501, 838029), (4266816, 4098198), (4309678, 4767623), (432687, 442057),
                          (2550052, 2552101), (21858293, 22099279), (216524, 226368), (1071612, 1072711)])
        self.assertEqual(prices(range(1, 101)), (34259027, 34797287))
        self.assertEqual(prices(range(1, 109)), (35547163, 36096366))
        turns = [prices(range(end - 10, end + 1)) for end in PAUSES[1:]]
        self.assertEqual([a - b for a, b in turns], [37370, 12523, -2679, -20150, -34818, -53479, -70114])
        self.assertEqual(max(a for a, _ in turns) - min(a for a, _ in turns), 3557)

    def test_paired_heights_and_cold_request_without_any_sealed_sends(self):
        class SendsFixture(PastFixture):
            model = model_sends.MODEL

        check = test_model_past.PastTests()
        sends, past = self.paired_rows()
        for rows, scenario, model, fixture, size in (
            (sends, "ModelSends", model_sends, SendsFixture, 12465),
            (past, "ModelPast", model_past, PastFixture, 12469),
        ):
            host, result = release.ReleaseRaceTests().fit_table(rows, model.fixture(RUN, evidence.KEYS),
                                                               scenario, fixture)
            proof, pages = check.restart(host.trace[100:])
            self.assertEqual((result["request_bytes"], len(bytes.fromhex(proof["request_body"]))), (size, size))
            self.assertEqual(proof["key"], [host.deploy_id(i) for i in (90, 92)])
            self.assertEqual(list(pages), list(range(7, 0, -1)))
            if os.getenv("MORK_BIN"):
                check.check_mm2(host)
            if model is model_sends:
                self.check_missing_sends(host, proof, pages)

    def check_missing_sends(self, host, proof, pages):
        # Lose every displaced grant after batch 100. The request at the
        # head needs the live grant and seven Past pages. Older ModelHistory
        # lookups still wait, including the immediately preceding question.
        state = deepcopy(host.state)
        del state[5]["sends"]
        previous = [8, *state[5][8][0]]
        self.assertIsNone(self.issue(state, ["ModelHistory", previous]))
        batches = iter(range(101, 109))

        def read(commands):
            (role, signal), = commands
            i = next(batches)
            writer = host.deploy_id(i)
            expected = receipt(host.trace, i)
            at = expected["height"]
            kind, same, effect, details = model_sends.MODEL.transition(
                state, role, signal, writer, run=RUN, height=at, preferred="clientA")
            self.assertEqual(same, state)
            actual = model_flat.pack(dict(run=RUN, kind=kind, effect=effect, details=details, height=at))
            self.assertEqual(actual, expected)
            return [(actual, writer)]

        self.assertEqual(model_past.cold_read(RUN, read, []), (proof, pages))
        self.assertIsNone(next(batches, None))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the independent send comparison")
    def test_mm2_compares_both_reads_with_the_original_send_and_confirmation(self):
        cases = []
        trace = self.host.trace
        names = {item["raw"]["deploy"]: f"d{item['batch']}" for item in trace}
        for batch, positions in READS.items():
            page = receipt(trace, batch)["details"][1]
            path = page[1] if batch == 75 else page[3] if batch == 88 else []
            claims = {item[0][0]: item[10] for item in path}
            if batch != 88:
                claims[2] = (page[2] if batch == 75 else page)[7][8]
            self.assertEqual(list(claims), positions)
            for pos, assignment, offer, status in release.observations(trace, batch):
                at = WRITES[pos]
                start, _, _, step, *_ = receipt(trace, at - 5)["details"]
                note = row(trace, at - 3)["deploy"]
                sent = receipt(trace, at - 2)
                send, = sent["details"]
                _, _, (_, (_, _, accepted, writer), hold, decision) = receipt(trace, at)["state"][0][3][1][0]
                target = [pos, offer[3], assignment[2][1]]
                history = self.issue(self.host.states[batch], ["ModelHistory", target])[-1][1]
                ask, record, claim, _ = history[4]
                facts = [
                    ("Grant", str(pos), step, start, note, receipt(trace, at - 3)["details"][3]),
                    ("Started", sent["state"][2][1][6], send, str(sent["height"])),
                    ("Statement", accepted[3], accepted[6], writer, hold, decision),
                    ("History", str(history[1][0]), ask, record[1][2][1], record[4][6], *claim[:2], str(claim[2])),
                    ("Page", str(pos), offer[3], assignment[2][1], offer[6], *claims[pos][:2],
                     str(claims[pos][2]), *status[1:]),
                ]
                facts = [tuple(names.get(x, x) for x in fact) for fact in facts]
                cases.append((facts, ("Archived", names[step], names[start], names[send], names[decision])))
                cases.extend(broken_relay_evidence(facts))
                # A change to both reads can agree with the owner statement:
                # the GSLT Did contains the writer, but no execution height.
                altered = [list(fact) for fact in facts]
                altered[-1][7] = altered[-2][7] = str(sent["height"] + 1)
                cases.append((altered, None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_sends.mm2", cases)
        self.assertEqual(counts, {"Archived": 11, "withheld": 11 * 36})
