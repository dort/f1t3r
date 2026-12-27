"""Synthetic MM2 turns and replay after losing the original Open receipts."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import activation_race as race, activation_replay, evidence, gslt, last_open
from . import learn_probe, learn_worker, search, trial_collection
from .test_activation_race import RUN, URI
from .test_recheck import RecheckFixture
from .test_trial_check import CheckedFixture, receipt, row


class LastOpenFixture(CheckedFixture):
    """Model the observation independently using the accepted turn's inputs and successor."""

    def __init__(self):
        super().__init__()
        self.pending = self.recorded = None

    def reply(self, request, deploy):
        if self.batch == 1:
            assert request["term"] == last_open.install(RUN, evidence.KEYS)
            return dict(run=RUN, kind="Installed", uri=URI, version=1)
        if request["term"] == gslt.Call(["LastOpen"]).term(RUN, URI):
            reply = dict(run=RUN, kind="Ignored", effect=["Quiet"], details=[])
            if request["role"] == "agent" and self.recorded:
                ticket, number, act, writer, prediction, answer = self.recorded
                comparison = "Equal" if prediction == answer else "Different"
                return dict(reply, kind="Checked",
                            details=[ticket, number, act, writer, deploy, prediction, answer, comparison])
            return reply

        facts, active, _ = self.state
        reply = super().reply(request, deploy)
        if reply["kind"] == "Retired" and not self.state[1]:
            self.pending = self.recorded = None
        elif reply["kind"] == "Act" and reply["effect"][2] == "Open":
            # Find Open by name independently of its position in the rendered match.
            for ticket, goal, program, mode in active:
                if goal == "Open" and mode == "Augment":
                    prediction = learn_worker.predict(facts[3][1], program, goal)
                    self.pending = ticket, facts[4][1], deploy, prediction
                    self.recorded = None
        elif reply["kind"] == "Note" and self.pending:
            ticket, number, act, prediction = self.pending
            assert facts[4] == ["Tool", number, "Open"]
            assert any(rule[:2] == [ticket, "Open"] for rule in active)
            answer = self.state[0][3][1][1][2]
            self.recorded = ticket, number, act, deploy, prediction, answer
            self.pending = None
        return reply

    def command(self, role, signal, deploy):
        return self.reply(dict(role=role, term=gslt.Call(signal).term(RUN, URI)), deploy)


class LastOpenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = LastOpenFixture()
        cls.result = cls.fixture.run("LastOpen")
        cls.trace = cls.fixture.trace

    def test_only_the_live_route_writes_the_extra_field_and_the_read_only_peeks(self):
        term = last_open.install(RUN, evidence.KEYS)
        base = trial_collection.install(RUN, evidence.KEYS, checked=True)
        self.assertEqual(term.count(" <- cell)"), 1)
        self.assertEqual(term.count(" <<- cell)"), 1)
        self.assertEqual(term.count("restore!("), 1)
        self.assertIn("restore!(after, chosen, waiting, saved, kind, signal, identity, effect, details)", term)
        self.assertIn("@progress, @saved <- cell", term)
        self.assertIn("request!(actor, signal, *actual.toString(), *reply)", term)
        self.assertNotIn("RUN_ID", term)
        self.assertEqual(base.split("book!([])")[1].split("contract route")[0],
                         term.split("book!([])")[1].split("contract route")[0])
        restore, rest = term.split("contract restore(")[1].split("contract request(")
        self.assertIn('["Pending", ticket, number, identity, ["Ids", ids]]', restore)
        self.assertEqual(restore.count('[[ticket, "Open", _, "Augment"] ...rest]'), 2)
        self.assertIn("ticket == ref and number == prior", restore)
        self.assertIn('["Recorded", ticket, number, act, identity, prediction, answer]', restore)
        self.assertNotIn(" <- ", restore)
        self.assertNotIn("prediction == answer", restore)
        read = rest.split("contract entry(")[0]
        self.assertIn('["agent", ["Recorded",', read)
        self.assertIn("prediction == answer", read)
        self.assertIn("else { route!(actor, signal, identity, *reply) }", read)
        self.assertNotRegex(read, r"cell!|book|restore!|publish!|govern!")
        self.assertNotIn("selectRows!", restore + read)
        with self.assertRaisesRegex(ValueError, "signed term"):
            self.fixture.replay(dict(self.result, scenario="Recheck"), self.trace)

    def test_read_after_step_next_hear_and_rest_identifies_both_writers(self):
        trace = self.trace
        self.assertEqual(self.fixture.replay(self.result, trace), self.result)
        self.assertEqual(self.result["observations"], 62)
        self.assertEqual(self.result["grants"], dict(Started=0, Authorized=1, Adopted=1, Kept=0))
        self.assertEqual(self.result["offers"], {"AskModel": 12, "RunTool": 6})
        ticket = row(trace, 20)["deploy"]
        for index, (act, note, read, ids, verdict) in enumerate((
            (34, 35, 37, ["B", "A"], "Equal"),
            (42, 44, 49, ["A", "B"], "Different"),
            (51, 55, 62, ["B"], "Different"),
        )):
            number = receipt(trace, act)["effect"][1]
            expected = [ticket, number, *(row(trace, i)["deploy"] for i in (act, note, read)),
                        race.OPEN_ANSWER, ["Ids", ids], verdict]
            self.assertEqual(receipt(trace, read)["details"], expected)
            self.assertEqual(self.result["comparisons"][index], expected)
        for batch in (31, 43, 54, 60):
            self.assertEqual(receipt(trace, batch), dict(run=RUN, kind="Ignored", effect=["Quiet"], details=[]))
        copied = deepcopy(receipt(trace, 61))
        copied["details"][4] = row(trace, 62)["deploy"]
        self.assertEqual(copied, receipt(trace, 62))

    def test_same_live_history_prompts_and_effects_as_recheck(self):
        earlier = RecheckFixture()
        earlier.run("Recheck")

        def live(trace):
            for entry in trace[30:]:
                reply = receipt(trace, entry["batch"])
                if "state" in reply:
                    if reply["kind"] == "Observed":
                        # The extra reads change each later Inspect's own ID.
                        self.assertEqual(reply["details"][0], entry["raw"]["deploy"])
                        reply = dict(reply, details=reply["details"][1:])
                    yield entry["role"], entry["raw"]["views"]["observer"]["term_sha256"], reply

        self.assertEqual(list(live(self.trace)), list(live(earlier.trace)))

    def test_replacement_needs_only_one_verified_observation(self):
        first, second = (row(self.trace, b)["deploy"] for b in (61, 62))
        one, two = (receipt(self.trace, b) for b in (61, 62))
        record = last_open.recover(two, second, RUN)
        self.assertEqual(record, last_open.recover(one, first, RUN))
        self.assertEqual(record[2:4], [row(self.trace, b)["deploy"] for b in (51, 55)])
        self.assertIsNone(last_open.recover(receipt(self.trace, 54), row(self.trace, 54)["deploy"], RUN))
        for invalid in (dict(two, run="another"), one, receipt(self.trace, 55), dict(two, details=[])):
            with self.assertRaises(ValueError):
                last_open.recover(invalid, second, RUN)
        for index, value in ((2, record[3]), (3, second), (7, "Equal")):
            invalid = deepcopy(two)
            invalid["details"][index] = value
            with self.assertRaises(ValueError):
                last_open.recover(invalid, second, RUN)

    def test_hear_before_step_and_an_unrelated_ledger_update_preserve_the_original_pair(self):
        fixture = LastOpenFixture()
        fixture.batch = 33
        fixture.state = receipt(self.trace, 33)["state"]
        number = fixture.state[0][4][1]
        fixture.command("helper", ["Answer", number, ["Wants", "Open"]], "act")
        value = ["Ids", ["B"]]
        fixture.command("helper", ["Result", number, "Open", value], "winner")
        duplicate = fixture.command("helper", ["Result", number, "Open", race.OPEN_ANSWER], "late")
        self.assertEqual(duplicate["kind"], "Ignored")
        heard = fixture.command("agent", ["Event", "new"], "hear")
        self.assertEqual(heard["kind"], "Hear")
        ask = fixture.command("agent", ["Step"], "ask")
        self.assertEqual(ask["effect"][2][2][1], ["Did", "Open", value])
        later = ask["effect"][1]
        fixture.command("helper", ["Answer", later, ["Wants", "ledger"]], "update")
        changed = ["Row", "A", "Delivered", "Now"]
        update = fixture.command("helper", ["Result", later, "ledger", changed], "done")
        self.assertEqual(update["kind"], "Note")
        history = fixture.state[0][3][1]
        self.assertEqual(learn_worker.predict(history, race.OPEN, "Open"), value)
        read = fixture.command("agent", ["LastOpen"], "peek")
        self.assertEqual(read["details"], [row(self.trace, 20)["deploy"], number, "act", "winner", "peek",
                                           race.OPEN_ANSWER, value, "Different"])
        # The next Act uses the new ledger, even with the same tool answer.
        next_number = fixture.command("agent", ["Step"], "again")["effect"][1]
        fixture.command("helper", ["Answer", next_number, ["Wants", "Open"]], "next")
        self.assertEqual(fixture.command("agent", ["LastOpen"], "early")["kind"], "Ignored")
        fixture.command("helper", ["Result", next_number, "Open", value], "new.writer")
        read = fixture.command("agent", ["LastOpen"], "fresh")
        self.assertEqual(read["details"][1:], [next_number, "next", "new.writer", "fresh", value, value, "Equal"])

    def test_wrong_role_and_retirement_cannot_return_or_recreate_evidence(self):
        fixture = deepcopy(self.fixture)
        ticket = row(self.trace, 20)["deploy"]
        for role in ("owner", "helper", "runner"):
            self.assertEqual(fixture.command(role, ["LastOpen"], "other")["details"], [])
        self.assertEqual(fixture.command("agent", ["Retire", ticket], "wrong")["kind"], "Ignored")
        self.assertEqual(fixture.command("agent", ["LastOpen"], "peek")["kind"], "Checked")
        self.assertEqual(fixture.command("owner", ["Retire", ticket], "retire")["kind"], "Retired")
        self.assertEqual(fixture.command("agent", ["LastOpen"], "old")["kind"], "Ignored")
        reviewed = fixture.command("agent", ["Propose", "genesis", "Open", race.OPEN], "again")
        self.assertEqual(reviewed["kind"], "Reviewed")
        self.assertEqual(fixture.command("agent", ["LastOpen"], "new")["kind"], "Ignored")

    def test_attention_keeps_open_first_and_cannot_displace_its_comparison(self):
        for mode in ("Augment", "Replace"):
            with self.subTest(mode=mode):
                self.check_child(mode)

    def check_child(self, mode):
        # Branch at Open adoption, before the service changes in the ordinary schedule.
        fixture = LastOpenFixture()
        fixture.batch = 29
        fixture.state = receipt(self.trace, 29)["state"]
        parent, = fixture.state[1]
        ledger = learn_probe.Ledger()
        for values in race.ROWS:
            ledger.update(*values)
        issued = {}

        def issue(role, signal):
            deploy = f"branch.{len(issued)}"
            issued[deploy] = role, signal
            return fixture.command(role, signal, deploy), deploy

        def expect(role, signal, kind):
            reply, deploy = issue(role, signal)
            self.assertEqual(reply["kind"], kind)
            return reply, deploy

        def inspect():
            return expect("agent", ["Inspect"], "Observed")

        def read():
            return last_open.recover(*issue("agent", ["LastOpen"]), RUN)

        state, _ = learn_probe.turn(issue, ledger, "Open", "first")
        saved = read()
        self.assertEqual(saved[0], parent[0])
        review, _ = learn_probe.propose(issue, state[1], "Attention")
        child = review[2]
        search.trials(expect, review, ledger.answer("Attention"), linked=False, checked=True)
        report = race.comparison(RUN, ledger, inspect, review)
        _, activate = race.authorize(expect, inspect, review, report, mode=mode)
        adopted, _ = expect("runner", activate, "Adopted")
        self.assertEqual(adopted["state"][1], [parent, [*child, mode]])

        _, use = learn_probe.turn(issue, ledger, "Attention", "child")
        self.assertEqual((use["invoked"], use["result"]), (mode == "Augment", ["Ids", ["A"]]))
        expect("owner", ["Retire", parent[0]], "Ignored")
        self.assertEqual(read(), saved)
        _, use = learn_probe.turn(issue, ledger, "Open", "second")
        self.assertTrue(use["invoked"])
        latest = read()
        self.assertEqual(latest[0], parent[0])
        self.assertNotEqual(latest[1], saved[1])
        self.assertEqual(issued[latest[2]], ("helper", ["Answer", latest[1], ["Wants", "Open"]]))
        self.assertEqual(issued[latest[3]], ("helper", ["Result", latest[1], "Open", race.OPEN_ANSWER]))
        self.assertEqual(latest[4:], [race.OPEN_ANSWER, race.OPEN_ANSWER, "Equal"])

        retired, _ = expect("owner", ["Retire", child[0]], "Retired")
        self.assertEqual(retired["state"][1], [parent])
        self.assertEqual(read(), latest)
        expect("owner", ["Retire", parent[0]], "Retired")
        self.assertIsNone(read())

    def test_pending_result_or_read_stops_without_a_new_attempt(self):
        for batch in (35, 37, 44, 49, 55, 61, 62):
            fixture = LastOpenFixture()

            def submit(requests):
                return fixture.submit(requests, pending_queue=1 if fixture.batch + 1 == batch else None)

            with self.subTest(batch=batch), self.assertRaisesRegex(ValueError, "PENDING"):
                race.exercise(RUN, evidence.KEYS, "LastOpen", submit)
            with TemporaryDirectory() as tmp:
                fixture.save(Path(tmp), fixture.trace, scenario="LastOpen", refused="pending")
                stopped = activation_replay.diagnose(Path(tmp))
            self.assertEqual(stopped["last_complete_batch"], batch - 1)
            self.assertNotIn("receipt_kind", stopped["queues"][0])
            # Separate branch from the settled prefix. Only a read is repeated.
            fresh = fixture.command("agent", ["LastOpen"], "fresh")
            if batch in (35, 44, 55):
                self.assertEqual(fresh["kind"], "Ignored")
                self.assertEqual(fixture.state[0][4][0], "Tool")
            else:
                expected = deepcopy(receipt(self.trace, batch))
                expected["details"][4] = "fresh"
                self.assertEqual(fresh, expected)

    def test_even_four_agreeing_readers_cannot_relabel_the_saved_pair(self):
        trace = self.trace
        for batch, field, value in (
            (37, 0, row(trace, 27)["deploy"]), (37, 1, receipt(trace, 49)["details"][1]),
            (37, 2, row(trace, 35)["deploy"]), (49, 3, row(trace, 35)["deploy"]),
            (49, 5, ["Ids", ["A", "B"]]), (49, 6, race.OPEN_ANSWER), (49, 7, "Equal"),
            (62, 3, row(trace, 56)["deploy"]), (62, 4, row(trace, 61)["deploy"]),
            (43, None, receipt(trace, 37)), (54, None, receipt(trace, 49)), (60, None, receipt(trace, 61)),
        ):
            altered = deepcopy(trace)
            for view in row(altered, batch)["views"].values():
                if field is None:
                    view["receipts"] = [value]
                else:
                    view["receipts"][0]["details"][field] = value
            with self.subTest(batch=batch, field=field), self.assertRaises(ValueError):
                self.fixture.replay(self.result, altered)
