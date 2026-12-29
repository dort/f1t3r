"""Keep the optional quote and the five submissions it prices on their own journal positions."""
from copy import deepcopy
import os
from pathlib import Path
from unittest import TestCase, skipUnless

from rholang import row_cells
from .check_one_pass import (after_stop, continuation, prices, quote_position, recoveries,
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
