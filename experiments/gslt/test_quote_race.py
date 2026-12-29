"""Keep the optional quote and the five submissions it prices on their own journal positions."""
from copy import deepcopy
from itertools import permutations
import os
from pathlib import Path
from unittest import TestCase, skipUnless

from rholang import activation_race, evidence, learn, row_cells, row_quote
from rholang.search import candidates
from rholang.test_activation_race import RUN
from rholang.test_forecast_race import ForecastFixture
from .check_one_pass import (after_stop, continuation, prices, quote_evidence, quote_position, recoveries,
                             resume_cut, resume_prices)
from .check_row_cost import cases, observations
from .check_row_evidence import compare_actions


class QuoteAuditTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {name: observations("Quote" + name)[1] for name in row_cells.STRATEGIES}

    def test_six_charges_after_the_stop_but_only_five_in_the_prediction(self):
        for name, rows in self.rows.items():
            self.assertIsNone(after_stop(rows)["phlo"])
            self.assertEqual(after_stop(rows)["receipt_bytes"], 6303 if name == "FirstGap" else 6315)
            # Six single submissions. Change the price of the estimate
            # without changing any of the five charges under comparison.
            for fee in (0, 1601, 1000000):
                priced = [(b, w, r, fee if b == 16 else b * 100 + 1) for b, w, r, _ in rows]
                ticket = recoveries(priced)[1]
                self.assertEqual((quote_position(ticket), resume_cut(ticket)), (5, 6))
                comparison = resume_prices(ticket, 6)
                self.assertEqual([b for b, *_ in comparison], [17, 18, 19, 20, 21])
                self.assertEqual(sum(r[2] for r in comparison), 575442)
                self.assertEqual(sum(r[3] for r in comparison), 9505)
                report = after_stop(priced)
                self.assertEqual((report["phlo"], report["peak"]), (9505 + fee, max(2101, fee)))
                self.assertEqual(report["commands"], dict(RowQuote=1, RowPlan=3, Checked=1, Sealed=1))
                left = {b: rest for b, _, _, _, rest in prices(priced)}
                self.assertEqual((left[15], left[17]), (9505 + fee, 9505 - 1701))
            with self.assertRaisesRegex(ValueError, "wrong stopped plan"):
                resume_prices(ticket, 5)
            with self.assertRaisesRegex(ValueError, "wrong quote batch"):
                resume_cut(ticket[:5] + [ticket[5]] + ticket[5:])
            with self.assertRaisesRegex(ValueError, "fresh read"):
                resume_cut(ticket[:6] + ticket[7:])
            with self.assertRaisesRegex(ValueError, "incomplete charges"):
                after_stop([r if r[0] != 16 else (*r[:3], None) for r in priced])

    def test_check_the_quote_before_extracting_mm2_facts(self):
        for rows in self.rows.values():
            for field in ("ticket", "strategy", "read", "price", "batches", "witness"):
                ticket = deepcopy(recoveries(rows)[1])
                details = ticket[5][2]["details"]
                if field == "ticket":
                    details[2][0] = ticket[1][1]
                elif field == "strategy":
                    details[1] = "other"
                elif field == "read":
                    details[0] = ticket[4][1]
                elif field == "price":
                    details[4][1] += 1
                elif field == "batches":
                    details[3][2] -= 1
                else:
                    details[2][3]["d"][1] = []
                with self.subTest(field=field), self.assertRaises(ValueError):
                    continuation(ticket)

    def test_quote_can_be_checked_even_when_the_fresh_read_never_returns(self):
        for name, rows in self.rows.items():
            scenario = "Quote" + name
            host = ForecastFixture(scenario, reverse=True)

            def submit(requests):
                return host.submit(requests, pending_queue=1 if host.batch == 16 else None)

            with self.assertRaisesRegex(ValueError, "PENDING"):
                activation_race.exercise(RUN, evidence.KEYS, scenario, submit)
            self.assertEqual(host.batch, 17)
            self.assertEqual(set(host.state[0][3]), set("abd"))
            prefix = []
            for row in host.trace:
                if 12 <= row["batch"] <= 16:
                    raw = row["raw"]
                    receipt, = raw["views"]["observer"]["receipts"]
                    prefix.append((row["batch"], raw["deploy"], receipt, None))
            expected = quote_evidence(prefix, name)
            self.assertEqual(expected, quote_evidence(recoveries(rows)[1][:6], name))
            self.assertEqual(expected[0][1], ("Quoted", "w0", "w4", "w5", "w1", "w2", "w3"))
            self.assertEqual(expected[1][1], ("Remaining", "w0", "1", "1", "5", "5"))
            for i in range(len(prefix)):
                with self.assertRaisesRegex(ValueError, "through the quote"):
                    quote_evidence(prefix[:i] + prefix[i + 1:], name)
            with self.assertRaisesRegex(ValueError, "through the quote"):
                quote_evidence(recoveries(rows)[1], name)

    def test_matching_reads_still_need_the_original_witness_and_the_correct_price(self):
        for name, rows in self.rows.items():
            prefix = recoveries(rows)[1][:6]
            for field in ("price", "bounds", "witness", "draft", "advice", "quote writer"):
                changed = deepcopy(prefix)
                plan, quote = (r[2]["details"] for r in changed[-2:])
                if field == "price":
                    quote[4][0] += 1
                elif field == "bounds":
                    quote[3][1] += 1
                elif field == "witness":
                    for details in (plan, quote):
                        details[2][3]["d"][1][3] = "Now"
                elif field == "draft":
                    for details in (plan, quote):
                        details[2][2] = details[2][2][:1]
                elif field == "advice":
                    plan[-1] = ["c", "d"]
                else:
                    quote[2][3]["a"][0] = prefix[2][1]
                with self.subTest(name=name, field=field), self.assertRaises(ValueError):
                    quote_evidence(changed, name)

    def test_the_same_quote_evidence_precedes_two_different_serial_lessons(self):
        for name, rows in self.rows.items():
            reference = quote_evidence(recoveries(rows)[1][:6], name)
            options = dict(run=RUN, strategy=name, one_pass=True)
            lessons = []
            for draft in candidates("Open"):
                state, begun = row_cells.transition([], "agent", ["Begin", "genesis", "Open", draft],
                                                    "ticket", run=RUN)
                prefix = [(12, "ticket", begun, None)]
                for batch, writer, command in (
                    (13, "a", ["CheckRow", "ticket", "a"]), (13, "b", ["CheckRow", "ticket", "b"]),
                    (14, "d", ["CheckRow", "ticket", "d"]), (15, "stop", ["RowPlan", "ticket"]),
                    (16, "quote", ["RowQuote", "ticket"]),
                ):
                    state, reply = row_quote.transition(state, "runner", command, writer, **options)
                    prefix.append((batch, writer, reply, None))
                # Only drafts that passed ab and failed d fit the quoted interruption.
                if reply["kind"] != "RowQuote" or state[3]["d"][1] == ["Agreed"]:
                    continue
                self.assertEqual(reply["details"][-1], [575442, 575442])
                self.assertEqual(quote_evidence(prefix, name), reference)
                lessons.append(learn.example(draft, "Open")[1])
            self.assertCountEqual(lessons, ["c", "c", "c", "d"])

    @skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the quote prefix")
    def test_quote_and_stop_agreeing_on_the_wrong_writers_preserve_the_work_count(self):
        mork = Path(os.environ["MORK_BIN"])
        for name, rows in self.rows.items():
            prefix = recoveries(rows)[1][:6]
            audit, work = quote_evidence(prefix, name)
            books, counts = [audit], [work]
            for tests, (facts, _) in ((books, audit), (counts, work)):
                tests.extend((facts[:i] + facts[i + 1:], None) for i in range(len(facts)))
            original = [r[1] for r in prefix[1:4]]
            for order in permutations(original):
                if list(order) == original:
                    continue
                changed = deepcopy(prefix)
                for _, _, reply, _ in changed[-2:]:
                    for key, writer in zip("abd", order, strict=True):
                        reply["details"][2][3][key][0] = writer
                (facts, _), same = quote_evidence(changed, name)
                self.assertEqual(same, work)
                books.append((facts, None))
            self.assertEqual(compare_actions(mork, "row_cost.mm2", books), dict(Quoted=1, withheld=27))
            self.assertEqual(compare_actions(mork, "row_remaining.mm2", counts), dict(Remaining=1, withheld=14))

    @skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the quote audit")
    def test_neither_a_price_nor_two_matching_plans_can_supply_a_missing_reply(self):
        for rows in self.rows.values():
            ticket = recoveries(rows)[1]
            facts, decision = continuation(ticket)
            mark, *rest = facts
            self.assertEqual(mark, ("QuotedInterruption", "w0", "11", "5", "6", "w4", "w5", "w6"))
            requests = [(facts, decision)]
            for index in (3, 4):
                for position in range(len(ticket) + 1):
                    if str(position) != mark[index]:
                        moved = (*mark[:index], str(position), *mark[index + 1:])
                        requests.append(([moved, *rest], None))
            for item in rest:
                if item[0] in ("Posted", "Verified"):
                    requests.append(([f for f in facts if f != item], None))
            bare = ("Verified", "w0", "RowQuote", "w5")
            requests.append(([bare, *(f for f in facts if f[:3] != bare[:3])], None))
            # Calling the extra read a direct restart cannot close the gap.
            requests.append(([("Interruption", "w0", "11", "6", "w4", "w6"), *rest], None))
            for key in "abd":
                changed = deepcopy(ticket)
                # Use c's real writer. The amount, plan IDs, replies and
                # final book still match. Only the quoted writer changes.
                changed[5][2]["details"][2][3][key][0] = ticket[7][1]
                requests.append((continuation(changed)[0], None))
                requests.append((next(cases([changed]))[0], None))
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "row_cost.mm2", requests)
            self.assertEqual(counts, dict(Continued=1, withheld=52))
