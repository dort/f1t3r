"""One planned cutoff, one Start, two possible states at owner execution."""
from copy import deepcopy
from itertools import permutations
import unittest

from . import (check_replies, gslt, helpers, model_clients, model_outage, model_outage_worker,
               model_retired_worker as worker, model_transcript_worker as live)
from .model_close import CloseRetired
from .test_model_resolution import ResolutionScenario
from .test_model_return import NOTE, START
from .test_model_routes import A, B
from .test_query_start import fresh


class Closures(ResolutionScenario, unittest.TestCase):
    def test_a_known_refusal_is_recoverable_but_does_not_unblock_the_peer(self):
        for holder, peer in permutations((A, B)):
            # Confirm at 1017. Lose the verdict for the report at 1018,
            # either at the cutoff or a height before it.
            for controller in (model_outage, CloseRetired(holder, 1018), CloseRetired(holder, 1019)):
                self.controller = controller
                session, claimed, start, report = self.exchange(holder, 402, False)
                state = self.record(session, claimed, report)
                rows = helpers.read(self.log)
                view = self.evidence(state, peer, [])
                proof = fresh(view, model_outage_worker.__name__)
                self.assertEqual((proof["status"], proof["report"], proof["provider"], proof["command"]),
                                 ("Refused", ["report", 1018, model_outage.REFUSED], None, []))
                self.assertEqual(model_outage_worker.recover(**dict(view, records=rows)), dict(proof, provider=402))
                self.assertEqual(state[:2], claimed[:2])
                self.assertEqual(state[0][4], ["Model", start[1]])
                refs = [*start[1:], START]
                for actor, command in (
                    (peer, start), ("agent", ["Step"]), ("agent", ["Event", state[0][2][1], state[1][1], "query-send"]),
                    (holder, ["AnswerModel", *refs, ["Wants", "open_tasks"]]),
                    ("owner", ["SupersedeModel", *refs, "report", "owner"]),
                    ("owner", ["SupersedeModel", *refs, ["Retired", holder], "owner"]),
                    ("owner", ["CloseRetired", *refs, holder]),
                ):
                    self.refused(state, actor, command, 1021)
                with self.assertRaises(ValueError):
                    next(live.live_start(self.attempt(state, peer, "later", 1022)))
                self.assertEqual((self.handler.served, helpers.read(self.log)), (1, rows))

    def test_closure_before_a_report_keeps_no_late_report_slot(self):
        for holder, peer in permutations((A, B)):
            granted, actions = self.claim(holder)
            kind, closed, *_ = self.issue(granted, *actions["close"], "close", 1017)
            self.assertEqual(kind, "Superseded")
            for observation in (["NoReply"], model_outage.REFUSED):
                self.refused(closed, holder, [*actions["report"][1][:-1], observation], 1018)
            payload = dict(self.evidence(closed, peer, []), client=holder, cutoff=1017, by_start=True)
            proof = worker.recover(**payload)
            self.assertEqual((proof["report"], proof["decision"][3], proof["late"]), ([], [], []))

    def claim(self, holder, *, retiring=None):
        self.controller = CloseRetired(retiring or holder, 1017)
        refs = [self.asked[0][4][1], *self.asked[2][1][1:], self.asked[1][1]]
        grant = ["StartModel", *refs]
        kind, state, *_ = self.issue(self.asked, holder, grant, START, 1016)
        self.assertEqual(kind, "ModelStarted")
        return state, {
            "close": ("owner", ["CloseRetired", *refs, START, holder]),
            "report": (holder, ["ReportModel", *refs, START, ["NoReply"]]),
            NOTE: (holder, ["AnswerModel", *refs, START, ["Wants", "open_tasks"]]),
        }

    def test_exactly_the_orders_where_close_precedes_answer_keep_memory_unchanged(self):
        for holder, peer in permutations((A, B)):
            granted, actions = self.claim(holder)
            for order in permutations(actions):
                with self.subTest(holder=holder, order=order):
                    state = granted
                    observed = []
                    closed = order.index("close") < order.index(NOTE)
                    for writer in order:
                        before = deepcopy(state)
                        kind, state, effect, details = self.issue(state, *actions[writer], writer, 1017)
                        self.assertEqual(effect, ["Quiet"])
                        if writer == "report" and order[0] == writer:
                            self.assertEqual(kind, "ModelReported")
                            observed = ["report", 1017, ["NoReply"]]
                        elif writer == "close" and closed:
                            self.assertEqual(kind, "Superseded")
                            self.assertEqual(details, ["close", 1017, actions["close"][1], observed])
                        elif writer == NOTE:
                            self.assertEqual(kind, "LateAnswer" if closed else "Note")
                        else:
                            self.assertEqual((kind, state), ("Ignored", before))
                    for actor, cmd in actions.values():
                        self.refused(state, actor, cmd, 1018)
                    self.refused(state, peer, ["StartModel", *actions["close"][1][1:5]], 1018)
                    if not closed:
                        self.assertEqual(state[4][1][4][6:], [NOTE, ["Ids", ["A", "C"]]])
                        self.assertEqual(state[4][3], observed)
                        continue
                    self.assertEqual((state[:2], state[3:]), (granted[:2], granted[3:]))
                    payload = dict(self.evidence(state, peer, []), client=holder, cutoff=1017, by_start=True)
                    proof = fresh(payload, worker.__name__)
                    self.assertEqual(proof["decision"], ["close", 1017, actions["close"][1], observed])
                    self.assertEqual(proof["report"], observed)
                    self.assertEqual(proof["status"], "NoReply" if observed else "Unreported")
                    self.assertEqual(proof["late"], [NOTE, 1017, holder, actions[NOTE][1]])
                    self.assertEqual((proof["command"], proof["provider"]), ([], None))
                    with self.assertRaisesRegex(ValueError, "retired holder"):
                        next(live.live_start(self.attempt(state, holder, "peek", 1019)))

    def test_owner_names_the_whole_retired_grant_and_cannot_close_a_known_refusal(self):
        for holder, peer in permutations((A, B)):
            granted, actions = self.claim(holder)
            close, report = actions["close"][1], actions["report"][1]
            self.refused(self.asked, "owner", close, 1017)
            _, held, *_ = self.issue(granted, holder, report, "report", 1018)
            self.refused(held, "owner", close, 1017)
            for state in granted, held:
                self.refused(state, "owner", close, 1016)
                for role in model_clients.KEYS.keys() - {"owner"}:
                    self.refused(state, role, close, 1019)
                for i in range(1, len(close)):
                    self.refused(state, "owner", [*close[:i], "other", *close[i + 1:]], 1019)
                self.refused(state, "owner", [*close[:-1], peer], 1019)
            kind, refused, *_ = self.issue(granted, holder, [*report[:-1], model_outage.REFUSED], "402", 1017)
            self.assertEqual(kind, "ModelReported")
            self.refused(refused, "owner", close, 1019)
            other, _ = self.claim(holder, retiring=peer)
            self.refused(other, "owner", close, 1019)

    def test_either_owner_command_can_close_after_no_reply_but_only_once(self):
        for holder, peer in permutations((A, B)):
            self.controller = CloseRetired(holder, 1019)
            held, answer, exact, rows = self.delayed(holder)
            close = ["CloseRetired", *exact[1:6], holder]
            for first, second in permutations((close, exact)):
                kind, closed, *_ = self.issue(held, "owner", first, "close", 1019)
                self.assertEqual(kind, "Superseded")
                self.refused(closed, "owner", second, 1020)
                self.refused(closed, peer, answer, 1020)
                if first == exact:
                    continue
                payload = dict(self.evidence(closed, peer, rows), client=holder, cutoff=1019, by_start=True)
                proof = worker.recover(**payload)
                self.assertEqual((proof["provider"], proof["late"]), (200, []))
                for bad in (["close", 1018, ["NoReply"]], ["report", 1020, ["NoReply"]],
                            ["report", 1015, ["NoReply"]], ["report", 1018, model_outage.REFUSED]):
                    changed = deepcopy(payload)
                    changed["receipt"]["details"][2][0][3][2][3] = bad
                    with self.assertRaises(ValueError):
                        worker.recover(**changed)
                with self.assertRaises(ValueError):
                    worker.recover(**dict(payload, by_start=False))

    def test_rendered_closure_replies_on_both_paths(self):
        for holder in (A, B):
            source = CloseRetired(holder, 1017).install(self.run_id, model_clients.KEYS, preferred=A)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            for rule in gslt.RULES:
                self.assertIn(gslt.compile_rule(rule), source)
            for send in ('target!(original, [writer, lost, ["NoReply"]], lost)', 'target!(job, [], 1017)'):
                with self.assertRaisesRegex(ValueError, "silent arm"):
                    check_replies.check(source.replace(send, "Nil", 1))
