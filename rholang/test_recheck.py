"""Offline schedules for comparing Open after the Result deploy has settled."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import activation_race as race, activation_replay, at_use, evidence, gslt, learn_worker, trial_collection
from .test_activation_race import RUN, URI
from .test_at_use import UseFixture
from .test_trial_check import CheckedFixture, receipt, row


class RecheckFixture(CheckedFixture):
    def reply(self, request, deploy):
        if self.batch == 1:
            assert request["term"] == at_use.install(RUN, evidence.KEYS, recheck=True)
            return dict(run=RUN, kind="Installed", uri=URI, version=1)
        (run, signal), _ = json.JSONDecoder().raw_decode(request["term"].split("entry!(", 1)[1])
        if signal[0] != "CheckOpen":
            return super().reply(request, deploy)

        assert run == RUN and request["term"] == gslt.Call(signal).term(RUN, URI)
        _, ticket, number = signal
        facts, active, progress = self.state
        history = facts[3][1]
        refused = dict(run=RUN, kind="Ignored", effect=["Quiet"], details=[])
        if (request["role"] != "agent" or len(active) != 1 or progress or
                facts[1] != ["Turn", ["Think"]] or facts[4] != ["Ready"] or
                facts[2] != ["At", ["Next", number]] or history[0] != "Add" or
                history[1][:2] != ["Did", "Open"]):
            return refused
        parent, goal, program, mode = active[0]
        if (parent, goal, mode) != (ticket, "Open", "Augment"):
            return refused
        # Independently scan all of Past. Did Open cannot supply a ledger row.
        predicted = learn_worker.predict(history, program, goal)
        answer = history[1][2]
        verdict = "Equal" if predicted == answer else "Different"
        return dict(refused, kind="Checked", details=[ticket, number, deploy, predicted, answer, verdict])


class RecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = RecheckFixture()
        cls.result = cls.fixture.run("Recheck")
        cls.trace = cls.fixture.trace

    def test_only_check_open_peeks_and_all_other_commands_take_the_original_route(self):
        original = trial_collection.install(RUN, evidence.KEYS, checked=True)
        term = at_use.install(RUN, evidence.KEYS, recheck=True)
        before, after = original.split("for (@actor <- role) { route!(actor, signal, *actual.toString(), *reply) }")
        self.assertTrue(term.startswith(before) and term.endswith(after))
        body = term[len(before):-len(after)]
        self.assertEqual(body.count("cell"), 1)
        self.assertIn("<<- cell", body)
        self.assertNotRegex(body, r"\b(book|govern|admit|publish|rewrite|RUN_ID)\b")
        self.assertIn('["CheckOpen", requested, number]', body)
        self.assertIn("requested == ticket and number == prior", body)
        self.assertIn('selectRows!(program, "Open", earlier, {}, [], *calculated)', body)
        self.assertEqual(body.count("route!("), 1)
        self.assertIn("_ => route!(actor, signal, *actual.toString(), *reply)", body)
        with self.assertRaisesRegex(ValueError, "signed term"):
            self.fixture.replay(dict(self.result, scenario="AtUse"), self.trace)

    def test_repeated_peek_changes_only_the_read_id(self):
        trace = self.trace
        self.assertEqual(self.fixture.replay(self.result, trace), self.result)
        self.assertEqual(self.result["observations"], 63)
        self.assertEqual(self.result["offers"], {"AskModel": 12, "RunTool": 6})
        self.assertEqual(self.result["grants"], dict(Started=0, Authorized=1, Adopted=1, Kept=0))
        ticket = row(trace, 20)["deploy"]
        for index, (act, note, check, ask, ids, verdict) in enumerate((
            (33, 35, 36, 37, ["B", "A"], "Equal"),
            (42, 43, 45, 46, ["A", "B"], "Different"),
            (51, 54, 59, 60, ["B"], "Different"),
        )):
            answer = ["Ids", ids]
            number = receipt(trace, act)["effect"][1]
            result = receipt(trace, note)
            self.assertEqual((result["kind"], result["details"]), ("Note", []))
            details = [ticket, number, row(trace, check)["deploy"], race.OPEN_ANSWER, answer, verdict]
            self.assertEqual(receipt(trace, check)["details"], details)
            self.assertEqual(self.result["comparisons"][index], details)
            self.assertNotEqual(details[2], row(trace, note)["deploy"])
            self.assertEqual(receipt(trace, ask)["effect"][2], result["state"][0][3][1])
            self.assertEqual(receipt(trace, ask)["effect"][2][1], ["Did", "Open", answer])
        again = deepcopy(receipt(trace, 44))
        again["details"][2] = row(trace, 45)["deploy"]
        self.assertEqual(again, receipt(trace, 45))
        for batch in (34, 56, 57, 58, 61):
            self.assertEqual(receipt(trace, batch), dict(run=RUN, kind="Ignored", effect=["Quiet"], details=[]))
        self.assertEqual(receipt(trace, 63)["state"][1], [[ticket, "Open", race.OPEN, "Augment"]])

    def test_intervening_hear_covers_the_answer_without_changing_the_counter(self):
        fixture = RecheckFixture()
        fixture.batch = 36
        fixture.state = receipt(self.trace, 35)["state"]
        ticket, number = receipt(self.trace, 36)["details"][:2]
        read = dict(role="agent", term=gslt.Call(["CheckOpen", ticket, number]).term(RUN, URI))
        self.assertEqual(fixture.reply(read, "first")["kind"], "Checked")
        event = dict(role="agent", term=gslt.Call(["Event", "another"]).term(RUN, URI))
        self.assertEqual(fixture.reply(event, "event")["kind"], "Hear")
        self.assertEqual(fixture.state[0][2], ["At", ["Next", number]])
        self.assertEqual(fixture.reply(read, "late")["kind"], "Ignored")
        self.assertEqual(fixture.state[0][3][1][2][1], ["Did", "Open", race.OPEN_ANSWER])

    def test_same_live_turns_as_inline_but_the_read_cannot_identify_the_result_writer(self):
        inline = UseFixture()
        inline.run("AtUse")

        def live(trace):
            for entry in trace[30:]:
                reply = receipt(trace, entry["batch"])
                if "state" in reply:  # CheckOpen never returns the cell
                    term = entry["raw"]["views"]["observer"]["term_sha256"]
                    yield entry["role"], term, reply["kind"], reply["state"], reply["effect"]

        self.assertEqual(list(live(self.trace)), list(live(inline.trace)))
        before = receipt(self.trace, 51)["state"]
        number = before[0][4][1]
        result = ["Result", number, "Open", ["Ids", ["B"]]]
        for writer in ("first", "second"):
            kind, state, _, _ = evidence.transition(before, "helper", result, writer)
            self.assertEqual(kind, "Note")
            self.assertEqual(state, receipt(self.trace, 54)["state"])

    def test_stopped_read_leaves_the_note_and_the_next_prompt_intact(self):
        for check, ask in ((36, 37), (44, 46), (45, 46), (59, 60)):
            fixture = RecheckFixture()

            def submit(requests):
                return fixture.submit(requests, pending_queue=1 if fixture.batch + 1 == check else None)

            with self.subTest(check=check), self.assertRaisesRegex(ValueError, "PENDING"):
                race.exercise(RUN, evidence.KEYS, "Recheck", submit)
            with TemporaryDirectory() as tmp:
                fixture.save(Path(tmp), fixture.trace, scenario="Recheck", refused="pending")
                stopped = activation_replay.diagnose(Path(tmp))
            self.assertEqual(stopped["last_complete_batch"], check - 1)
            self.assertNotIn("receipt_kind", stopped["queues"][0])
            # Independent continuation from the settled prefix. The diagnostic sends nothing.
            kind, _, effect, _ = evidence.transition(fixture.state, "agent", ["Step"], "next")
            self.assertEqual(kind, "Ask")
            self.assertEqual(effect, receipt(self.trace, ask)["effect"])

    def test_finalized_read_without_a_receipt_does_not_erase_or_repeat_the_result(self):
        fixture = RecheckFixture()

        def submit(requests):
            results = fixture.submit(requests)
            if fixture.batch == 44:
                for view in results[0]["views"].values():
                    view["receipts"] = []
            return results

        with self.assertRaisesRegex(ValueError, "exactly one receipt"):
            race.exercise(RUN, evidence.KEYS, "Recheck", submit)
        self.assertEqual(fixture.batch, 44)
        self.assertEqual(fixture.state, receipt(self.trace, 43)["state"])
        with TemporaryDirectory() as tmp:
            fixture.save(Path(tmp), fixture.trace, scenario="Recheck", refused="no receipt")
            with self.assertRaisesRegex(ValueError, "exactly one receipt"):
                activation_replay.diagnose(Path(tmp))
        # Separate branch from the same settled Note. No second Result.
        fixture.batch += 1
        ticket, number = receipt(self.trace, 44)["details"][:2]
        term = gslt.Call(["CheckOpen", ticket, number]).term(RUN, URI)
        fresh = fixture.reply(dict(role="agent", term=term), row(self.trace, 45)["deploy"])
        self.assertEqual(fresh, receipt(self.trace, 45))
        self.assertEqual(fixture.state, receipt(self.trace, 43)["state"])

    def test_agreeing_readers_cannot_substitute_result_or_read_evidence(self):
        for batch, key, value in (
            (34, "kind", "Checked"), (35, "details", receipt(self.trace, 36)["details"]),
            (36, 0, row(self.trace, 27)["deploy"]), (36, 2, row(self.trace, 35)["deploy"]),
            (44, 5, "Equal"), (45, 2, row(self.trace, 44)["deploy"]),
            (58, "details", receipt(self.trace, 45)["details"]), (59, 1, receipt(self.trace, 45)["details"][1]),
            (59, 3, ["Ids", ["B"]]), (59, 4, race.OPEN_ANSWER), (61, "kind", "Checked"),
        ):
            altered = deepcopy(self.trace)
            for view in row(altered, batch)["views"].values():
                reply = view["receipts"][0]
                target = reply["details"] if isinstance(key, int) else reply
                target[key] = value
            with self.subTest(batch=batch, key=key), self.assertRaises(ValueError):
                self.fixture.replay(self.result, altered)
