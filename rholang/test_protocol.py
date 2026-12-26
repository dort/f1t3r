import unittest
from dataclasses import replace

from .check_rules import check
from .protocol import SOURCE, Event, State, check_receipt, install

RUN = "1a" * 16
HEAR = Event("Hear", "ping")
ANSWER = Event("Answer", "pong")
RESULT = Event("Result", "SUCCESS", slot="send.0")


class ProtocolTests(unittest.TestCase):
    def test_commands_address_only_the_given_run(self):
        term = install(RUN)
        self.assertIn('contract @"f1t3r.demo.' + RUN + '"', term)
        self.assertNotIn("RUN_ID", term)
        self.assertIn('@"f1t3r.demo.' + RUN + '"!(*signer, "Hear", "input.1", '
                      '"chat.1", 1, 1, "model", "ping", *reply)', HEAR.term(RUN))
        for run in (RUN + '"', RUN + '\n', RUN[:-1], RUN.upper(), None):
            with self.subTest(run=run), self.assertRaises(ValueError):
                HEAR.term(run)
            with self.assertRaises(ValueError):
                install(run)

    def test_input_is_data(self):
        for field in ("event", "route", "slot", "body", "op"):
            for text in ('"', 'x\n', 'x\\', '', 'x' * 129, 7):
                with self.subTest(field=field, text=text), self.assertRaises(ValueError):
                    replace(HEAR, **{field: text})
        for value in (True, False, 1.0, 0, -1, 2**63, "1"):
            for field in ("attempt", "version"):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    replace(HEAR, **{field: value})

    def test_result_requires_an_outstanding_send(self):
        state = State()
        trace = [RESULT, ANSWER, HEAR, HEAR, RESULT, ANSWER, ANSWER,
                 replace(RESULT, slot="send.1"), replace(RESULT, attempt=2),
                 replace(RESULT, event="other"), replace(RESULT, route="other"),
                 replace(RESULT, version=2), replace(RESULT, body="failed"),
                 RESULT, RESULT, ANSWER, HEAR]
        outcomes = []
        for event in trace:
            state, kind = state.advance(event)
            if kind != "Ignored":
                outcomes.append((event, kind))
        self.assertEqual(outcomes, [(HEAR, "Ask"), (ANSWER, "Run"), (RESULT, "Noted")])
        self.assertEqual(state, State("done", "input.1", "chat.1", "ping", "pong"))

    def test_unknown_never_repeats_the_request(self):
        waiting, _ = State().advance(HEAR)
        held, kind = waiting.advance(Event("Unknown"))
        self.assertEqual((held.phase, kind), ("held", "Held"))
        for command in (HEAR, Event("Unknown"), Event("Inspect"), RESULT,
                        replace(ANSWER, route="different"), replace(ANSWER, attempt=2)):
            self.assertEqual(held.advance(command), (held, "Ignored"))
        self.assertEqual(held.advance(ANSWER), waiting.advance(ANSWER))

    def test_receipt_must_match_exactly(self):
        expected = State().receipt(RUN, "Installed")
        check_receipt(dict(expected), expected)
        for actual in (None, {}, dict(expected, version=True), dict(expected, extra="x"),
                       dict(expected, run="wrong"), dict(expected, kind="Ask")):
            with self.assertRaises(ValueError):
                check_receipt(actual, expected)

    def test_decision_table(self):
        source = SOURCE.read_text()
        self.assertEqual(check(source), (37, 63, 2331, 6))
        mutations = [
            ('1, 1, "send.0"', '1, 1, _'),
            ('"Result", 1, 1', '"Result", 1, _'),
            ('"Answer", 1, 1', '"Answer", _, 1'),
            ('"held", "Answer"', '"idle", "Answer"'),
            ('"Run", "sending"', '"Run", "waiting"'),
            ('"Noted", "done"', '"Noted", "idle"'),
            ('"Held", "held"', '"Ask", "held"'),
            ('"Ask", "waiting", event, route', '"Ask", "waiting", route, event'),
        ]
        for original, changed in mutations:
            with self.subTest(change=changed), self.assertRaisesRegex(AssertionError, "witness"):
                check(source.replace(original, changed))
        with self.assertRaises(ValueError):
            check(source.replace('change!("Ask"', 'skip!("Ask"'))


if __name__ == "__main__":
    unittest.main()
