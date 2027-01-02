"""First read at head 32 without a receipt, client journal or delivery log."""
import base64
from collections import Counter
from contextlib import closing
from copy import deepcopy
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.gslt.check_route_actions import check_actions
from . import (helpers, model_body, model_flat, model_release_spend_worker as spend,
               model_spend_route as routed, model_spend_route_result69 as result, query_start_worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_buffer_journal import bind, read
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_input69 import input_rows
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause68 import evidence as pause_evidence
from .test_model_spend_route_result53 import outcome_rows
from .test_model_spend_route_result67 import DESTINATIONS as EARLIER_LOGS, OUTCOMES as EARLIER_OUTCOMES
from .test_model_spend_route_send67 import requests
from .test_model_spend_route_start69 import Reads as Original, Start69Fixture, evidence as grant_evidence
from .test_query_start import CHECKOUT

OUTCOMES = (*EARLIER_OUTCOMES, "outcome69")
DESTINATIONS = [*EARLIER_LOGS, "DestinationResult69"]


class Reads(Original):
    model = result.MODEL


def evidence(commands, buffered, ref, handlers, answer, label, view, proof, logs, arrival, *,
             atom=None, displaced=False):
    """Keep the actual submissions and handler evidence outside the runner read."""
    atom = atom or atoms()
    prior = view[:-4]
    rows, verdict = pause_evidence(commands, buffered, "local68", 22070, prior, proof, logs,
                                   atom=atom, destination=DESTINATIONS[-1], displaced=displaced)
    if displaced:
        writer = "Unknown"
    else:
        writer, _ = input_rows(rows, atom, buffered, view[-1], ref, [])
    previous, old = commands[2], prior[0][1][3]
    key = [previous.step, previous.grant[0]]
    rows.append(("Key67", *key, atom(key), atom([old[3], old[0]]), atom(proof["outcome67"]["key"])))
    # A historical read has no live grant or dispatch authority.
    pending = sum("pending_input" in proof[key] for key in (*KEYS, *OUTCOMES))
    inputs = sum(key in proof for key in ("heard", "asked"))
    live = str(inputs) if "grant" not in proof else ("Mixed" if inputs else "Grant")
    item = proof["outcome69"]
    actions = {"command", "relay", "offer"} & item.keys()
    # This is the replacement's own observation. Even a second
    # complete set of submitted facts must agree with its writers.
    writer_at = item["report"][:2] if "report" in item else [item["note"], item["at"]]
    rows.append(("OutcomeOnly69", str(item["observed"]), str(pending), live, str(len(actions)),
                 item["status"], atom(writer_at), atom(item.get("late", [])), atom(item.get("delivery", []))))
    route = outcome_rows(rows, atom, ref, handlers, answer, label, view, item, arrival,
                         number=69, reported_at=22148, answered_at=22148, started_at=22148)
    return rows, (*verdict, writer, "Outcome", label, route, ref.step, ref.grant[0])


class Result69Fixture(Start69Fixture):
    model = result.MODEL
    pages = Reads
    recovery = staticmethod(result.recover)
    observed, later_at = 22148, 22170

    def delivery69(self, helper):
        offer = model_flat.pack(helper[2][1])
        held = self.apply(helper, "owner", ["Unknown", offer, "send69"], "held69", 22170, "Held")
        queued = self.apply(held, "agent", ["Buffer", "held69", "query-send"], "input71", 22170, "Buffered")
        confirm = ["Confirm", "held69", [["Accepted", RUN, offer, "send69"]]]
        done = self.apply(held, "owner", confirm, "owner69", 22170, "Recorded")
        recorded = self.apply(queued, "owner", confirm, "owner69", 22170, "Recorded")
        return held, queued, done, recorded

    def samples69(self):
        # Keep both paths at 69 and each surviving journal on the
        # direct path. Repeat the last turn with either client.
        for earlier, pause in self.pauses68():
            for client in (A, B):
                asked = self.after_pause68(pause, client)[1]
                yield pause, client, int(earlier == B), asked, self.outcomes69(asked, client, int(earlier == B))

    def wide_outcomes69(self):
        for width, inputs, buffered, asked, won, ref in self.wide_grants69():
            start_id, report, late, note, helper = (str(n).zfill(width) for n in range(40, 45))
            claim = [*start(asked)[1:], start_id]
            for response in model_body.reports(start_id):
                answer = ["AnswerModel", *claim, ["Wants", "open_tasks"], response]
                held = self.apply(won, B, ["ReportModel", *claim, ["NoReply"]], report, 22148, "ModelReported")
                delayed = self.apply(held, B, answer, late, 22148, "LateAnswer")
                offered = self.apply(won, B, answer, note, 22148, "Note")
                send = ["Start", model_flat.pack(offered[2][1])]
                claimed = self.apply(offered, "helper", send, helper, 22148, "Started")
                yield width, inputs, buffered, ref, (held, delayed, offered, claimed)


class Result69Tests(Result69Fixture):
    def test_capacity_after_wide_grants_reports_notes_and_helper_claims(self):
        counts = Counter()
        for width, inputs, buffered, ref, states in self.wide_outcomes69():
            for state in states:
                self.check_request_capacity(state, ref, "outcome69")
                counts[width, inputs, buffered] += 1
        paths = product((140, 142), product(product((False, True), repeat=2), (False, True)), (False, True))
        self.assertEqual(counts, dict.fromkeys(paths, 64))

    def test_paging_from_a_report(self):
        self.check_gaps(0)

    def test_paging_from_a_late_answer(self):
        self.check_gaps(1)

    def test_paging_from_a_note(self):
        self.check_gaps(2)

    def test_paging_from_a_helper_claim(self):
        self.check_gaps(3)

    def check_gaps(self, phase):
        # Exercise all surviving journal layouts with both encodings
        # and both winners at 69. A new Buffer erases all the trails.
        earlier = {}
        for _, pause in self.pauses68():
            earlier.setdefault((bool(pause[2]), pause[7][0][1]), pause)
        self.assertEqual(len(earlier), 13)
        schedules = replays = 0
        for pause, client, encoding in product(earlier.values(), (A, B), (0, 1)):
            asked = self.after_pause68(pause, client)[1]
            states = self.outcomes69(asked, client, encoding)[2]
            if phase == 1:
                answer = self.paths["Buffer", B, 1].answer
                changes = [self.apply(states[1], B, answer, "late40", 22170, "LateAnswer")]
            elif phase == 3:
                changes = self.delivery69(states[3])
            else:
                changes = [states[phase + 1]]
            count, runs = self.replay_gaps(states[phase], changes, heads=(32,))
            schedules += count
            replays += runs
        self.assertEqual((schedules, replays), (52 * 21 * (4 if phase == 3 else 1), 52 * 21))

    def test_first_note_survives_reused_reply_storage_and_four_consecutive_writes(self):
        # The runner loses its reply buffer before the helper starts.
        # The next Buffer erases the live journal while paging continues.
        for pause, client, encoding in product(self.examples68()[1:], (A, B), (0, 1)):
            asked = self.after_pause68(pause, client)[1]
            _, _, (_, _, offered, helper) = self.outcomes69(asked, client, encoding)
            held, queued, _, recorded = self.delivery69(helper)
            original, expected = self.walk(offered)
            self.assertEqual(expected["outcome69"]["status"], "Offered")
            for gap in (1, 2, 3, 18):
                reads = Reads(offered, self.observed)
                changes = dict(enumerate((helper, held, queued, recorded), gap))

                def batch(commands):
                    index = len(reads.commands)
                    if index == 1:
                        reads.views[0].clear()
                    if index in changes:
                        reads.state, reads.height = changes[index], self.later_at
                    return reads(commands)

                proof = self.recovery(RUN, batch, [], capacity=CAPACITY)
                self.assertIs(reads.state, recorded)
                self.assertEqual(reads.commands, original.commands)
                self.assertEqual(proof["outcome69"], expected["outcome69"])
                for name in (*KEYS, *OUTCOMES):
                    self.assertEqual(proof[name]["request_body"], expected[name]["request_body"])

    def test_rendered_replay_and_public_result_against_the_actual_grant(self):
        tracker, select, pattern, guard, arguments, branch = self.result_terms(69)

        def snapshot(state):
            facts, store, job, decisions, index, _, marker, journal, *_ = state
            return model_flat.pack([facts, store, job, [decisions, journal, marker], index, 22148])

        checked = caught = 0
        for pause, client, encoding, _, (won, _, phases) in self.samples69():
            prior = self.view(won, ["RouteStart69"], 22148)
            for state in phases:
                facts, store, _, journal, index, height = snapshot(state)
                view = self.view(state, ["RouteChange"], height)
                env = dict(view=view, facts=facts, store=store, journal=journal, index=index, height=height)
                choice = tracker.evaluate(select, env)
                self.assertTrue(bind(pattern, [choice, view], env))
                env.update(choice=choice, result=prior)
                self.assertTrue(read(guard, env))
                self.assertEqual([read(arg, env) for arg in arguments], snapshot(won))
                self.assertEqual(index, snapshot(state)[4])
                expected = self.view(state, ["RouteResult69"], height)
                self.assertEqual(expected, [*prior[:41], *self.view(state, ["RouteObservation"], height)[5:]])
                self.assertEqual(tracker.evaluate(branch, env), expected)
                self.assertEqual(tracker.evaluate(branch, dict(env, result=prior[:-1])), [])
                wrong = deepcopy(prior)
                wrong[0][1][2] = 32
                self.assertEqual(tracker.evaluate(branch, dict(env, result=wrong)), [])
                self.assertEqual(tracker.evaluate(branch, dict(env, choice=[*choice[:2], []])), [])
                if state[2][0] == "Reported" and view[1][1][-1]:
                    changed = deepcopy(view)
                    changed[1][1][-1][2] = model_body.reports("s67")[encoding]
                    self.assertEqual(tracker.evaluate(select, dict(env, view=changed)), [])
                if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                    changed = deepcopy(state)
                    changed[7][2][1] = "send45"
                    self.assertEqual(self.view(changed, ["RouteObservation"], height)[5:], expected[41:])
                    self.assertEqual(self.view(changed, ["RouteResult69"], height), [])
                    caught += 1
                checked += 1
        self.assertEqual((checked, caught), (1536, 64))

    def test_guard_the_peek_and_private_replay(self):
        self.check_result_guards(69, 32, 41)

    def test_runner_only_in_the_observed_phase_and_no_second_start(self):
        for pause in self.examples68()[1:]:
            heard, asked, *_ = self.after_pause68(pause, B)
            won, _, phases = self.outcomes69(asked, B)
            for state in (pause, heard, asked, won, *self.delivery69(phases[-1])):
                self.assertEqual(self.view(state, ["RouteResult69"], 22170), [])
            for state in phases:
                before = deepcopy(state)
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteResult69"], "read", 22148),
                                     ("Ignored", state, ["Quiet"], []))
                self.assertEqual(self.view(state, ["RouteResult69"], 22147), [])
                self.assertEqual(self.view(state, ["RouteStart69"], 22148), [])
                for who in (A, B):
                    self.apply(state, who, tagged(start(asked), routed.ROUTES[who]), "again", 22149, "Ignored")
                reads, _ = self.walk(state)
                self.assertEqual({cmd[0] for cmd in reads.commands}, {
                    "RouteResult69", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(state, before)

    def test_timeouts_capacity_and_stable_head(self):
        for pause in self.examples68()[1:]:
            asked = self.after_pause68(pause, B)[1]
            won, ref, phases = self.outcomes69(asked, B)
            self.check_timeouts(phases[-1])
            for state in phases:
                self.check_request_capacity(state, ref, "outcome69")
                self.check_heads(state, state, head=31)
                # Serve the actual pre-report archive at a later height.
                # Its immutable page still agrees, but its head is only 31.
                trace = []
                with self.assertRaisesRegex(ValueError, "regressed sealed history"):
                    self.walk(state, later=won, trace=trace)
                self.assertEqual(len(trace), 3)
                self.assertEqual(trace[-1][0], [("runner", ["RouteHistory", 19])])

    def reject_first(self, state, view):
        """A bad first observation cannot be repaired by a later page."""
        def substitute(command, reply):
            self.assertEqual(command, ["RouteResult69"])
            reply["details"][1] = view

        reads = Reads(state, self.observed, substitute)
        with self.assertRaises(ValueError):
            result.recover(RUN, reads, [], capacity=CAPACITY)
        self.assertEqual(reads.commands, [["RouteResult69"]])

    def test_head_32_checkpoint_28_and_predecessor_before_paging(self):
        for pause, client in product(self.examples68()[1:], (A, B)):
            asked = self.after_pause68(pause, client)[1]
            for state in self.outcomes69(asked, client)[2]:
                reads, proof = self.walk(state)
                view = reads.views[0]
                phase, _, head, _ = view[-4:]
                self.assertEqual(proof["outcome69"]["previous"], ["ask67", "s67"])
                self.assertEqual(proof["outcome67"]["checkpoint"], view[0][0][0])
                self.assertEqual(view[0][0][0], ["Checkpoint", 28, 122, "pause68"])
                if phase == "Held":
                    _, _, position, link, _ = head[3]
                    self.assertEqual((position, link), (32, ["ask67", "s67"]))
                    # 69 = position + page + 9 holds at three pairs.
                    for wrong, page in ((30, 30), (31, 29)):
                        altered = deepcopy(view)
                        record = altered[-2][3]
                        record[2] = wrong
                        record[4][1][1][2][2][3][1][1] = page
                        self.assertEqual(spend.first_report(RUN, "read", self.observed, wrong, link, record[4]),
                                         [wrong, "ask69", "s69"])
                        self.reject_first(state, altered)
                        record[2] = 32
                        self.reject_first(state, altered)
                    previous, cursor = (3, 3), (3, 4, 1, 1, 2, 2, 3, 1)
                else:
                    previous, cursor = (2, 0), (2, 1, 1, 3, 3, 1)
                for path, value in ((previous, ["ask65", "s65"]), (cursor + (3,), "pause66"),
                                    (cursor + (1,), 27)):
                    altered = deepcopy(view)
                    replace(altered[-2], path, value)
                    self.reject_first(state, altered)

    def test_private_grant_cannot_stand_in_for_the_live_phase(self):
        for pause, client in product(self.examples68()[1:], (A, B)):
            asked = self.after_pause68(pause, client)[1]
            won, _, phases = self.outcomes69(asked, client)
            grant = self.view(won, ["RouteStart69"], self.observed)
            saved, claim, trail = grant[-1]
            for state in phases:
                outcome = self.view(state, ["RouteResult69"], self.observed)
                self.assertEqual(grant[:-1], outcome[:-4])
                self.assertEqual((saved, trail), (outcome[-3], outcome[-1]))
                self.reject_first(state, grant)
                self.reject_first(state, [*grant[:-1], "Unreported", saved, claim, trail])
                self.reject_first(state, [*outcome[:-2], claim, trail])

    def test_missing_records_and_bad_live_job_or_debit(self):
        extra = [(8, (f"note{n}", f"send{n}")) for n in (59, 61, 63, 65, 67)]
        for n in range(27, 33):
            extra.extend([(5, n), (5, "routes", n), (5, "sends", n - 1), (9, n - 4)])
        for pause in self.examples68()[1:]:
            asked = self.after_pause68(pause, B)[1]
            _, _, phases = self.outcomes69(asked, B)
            self.check_missing_records(["RouteResult69"], *phases, extra=extra)
            for state in phases:
                for path, value in (
                    ((0, 2), ["At", ["Zero"]]), ((4, 0), 31), ((4, 0), 33), ((4, 1, 0), "ask67"),
                    ((4, 2, "s69"), ["Released"]), ((4, 2, "Send"), ["helper", "send67", 22048]),
                    ((4, 2, "Route", 4, 2), "East1"), ((4, 3, 1), 2), ((4, 3, 3, 1), "s67"),
                    ((5, 32, 1, 0), "ask51"), ((5, "routes", 32, 6), 22126), ((6,), asked[6]),
                    ((7, 1, 3, 1), "pause60"), ((7, 1, 4, 2), 22123), ((7, 1, 5, 1), "ask65"),
                    *(((5, "sends", p, 1), []) for p in range(20, 32)),
                ):
                    changed = deepcopy(state)
                    replace(changed, path, value)
                    with self.subTest(path=path, phase=state[2][0], buffered=bool(pause[2])):
                        self.assertNotEqual(changed, state)
                        self.assertEqual(self.view(changed, ["RouteResult69"], 22148), [])

    def test_spliced_outcomes_overlaps_and_reused_writers_before_paging(self):
        _, _, pause = self.examples68()
        asked = self.after_pause68(pause, B)[1]
        held, late, offered, helper = self.outcomes69(asked, B)[2]
        for state, path, value in (
            (held, (-3, 1, 1), 67), (held, (-2, 3, 2), 31), (held, (-2, 3, 4, 3, 1, 1), True),
            (held, (-2, 1), "other"), (late, (-2, 4, 0), "resume69"), (late, (-2, 4, 1), 22147),
            (late, (-2, 4, 1), 22149), (late, (-2, 4, 2), model_body.reports("s67")[0]),
            (offered, (-3, 4, 2), "East1"), (offered, (-2, 0), 22147), (offered, (-2, 1), 31),
            (offered, (-2, 2, 1, 3, 1, 3, 1), "s67"), (offered, (-2, 4, 1, 6), "other"),
            (offered, (-2, 4), []), (helper, (-4,), "Offered"),
            (helper, (-2, 4), ["Held", "send69", "hold"]), (helper, (-2, 4, 1), "send67"),
            (helper, (-2, 2, 1, 2, 2), 22147), (held, (-1,), []), (held, (-1, 1, 4, 1), "report69"),
            (late, (-1, 1, 4, 1), "late69"), (offered, (-1, 1, 4, 1), "note69"),
            (helper, (-1, 1, 4, 1), "send69"), (helper, (-1, 1, 5, 2), 22124),
            (helper, (0, 1, 0), 22147), (held, (1, 1, 2), 28), (late, (2, 2, 3, 1), "pause66"),
            (offered, (3,), []), (helper, (40, 0, 1, 2), 23), (held, (40, 2, 2), []),
            *((helper, (i, 1, 2), 32) for i in range(4, 40) if i % 4 < 2),
            *((held, (i,), []) for i in range(7, 40, 4)),
            *((helper, (-1, 1, 4, 1), name) for name in ("local68", "s67", "send47", "peek-22148")),
        ):
            with self.subTest(path=path, value=value):
                changed = self.view(state, ["RouteResult69"], self.observed)
                before = changed
                for index in path:
                    before = before[index]
                self.assertNotEqual((type(before), before), (type(value), value))
                replace(changed, path, value)
                self.reject_first(state, changed)

    def test_later_pages_also_check_the_four_outcome_writers(self):
        asked = self.after_pause68(self.examples68()[2], B)[1]
        phases = self.outcomes69(asked, B)[2]
        for state, writer in product(phases, ("s40", *(f"peek-{at}" for at in range(22149, 22170)))):
            def edit(command, reply):
                if command != ["RouteResult69"]:
                    return
                phase, _, head, _ = reply["details"][1][-4:]
                if phase == "Held":
                    if head[4]:
                        head[4][0] = writer
                    else:
                        head[1] = head[3][4][1][2] = writer
                elif phase == "Helper":
                    head[4][1] = head[2][1][2][1] = writer
                else:
                    head[4][1][6] = head[2][1][1][4][6] = writer

            reads = Reads(state, self.observed, edit)
            with self.subTest(phase=state[2][0], writer=writer):
                with self.assertRaises(ValueError):
                    self.recovery(RUN, reads, [], capacity=CAPACITY)
                self.assertGreater(len(reads.commands), 1)

    def test_buffer71_can_erase_twelve_trails_before_the_first_delivery_read(self):
        # This private projection can check the bytes. It cannot recover
        # displaced inputs or turn an empty replay into evidence of Event.
        def project(state):
            return model_flat.pack(self.model.route_receipt(
                state, RUN, 22170, "peek", A, winner=self.model.replay_start69, archive=True))

        intact = displaced = caught = 0
        for client, pause in self.pauses68():
            asked = self.after_pause68(pause, client)[1]
            helper = self.outcomes69(asked, client)[2][-1]
            before = self.view(helper, ["RouteResult69"], 22170)
            for state in self.delivery69(helper):
                self.assertEqual(self.view(state, ["RouteResult69"], 22170), [])
                short = self.view(state, ["RouteSend"], 22170)
                full = project(state)
                self.assertEqual(full[-3:], short[-3:])
                saved, head, (trail, pending, _) = full[-3:]
                self.assertEqual((saved, head[:4]), (before[-3], before[-2][:4]))
                if pending:
                    self.assertEqual(pending, ["held69", "input71", "query-send"])
                    self.assertEqual(trail, ["Unknown"])
                    for group in [full[i:i+4] for i in range(0, 40, 4)] + [full[40]]:
                        self.assertEqual(group[2][1:], [["Unknown"], ["Unknown"]])
                        self.assertEqual(group[3], ["Unknown"])
                    displaced += 1
                else:
                    self.assertEqual(full[:41], before[:41])
                    self.assertEqual(trail, before[-1])
                    intact += 1
                    if state[7] and state[7][2] and state[7][2][1] == "send47":
                        changed = deepcopy(state)
                        changed[7][2][1] = "send45"
                        self.assertEqual(self.view(changed, ["RouteSend"], 22170), short)
                        self.assertEqual(project(changed), [])
                        caught += 1
        self.assertEqual((intact, displaced, caught), (384, 384, 16))

    def test_buffer71_erases_the_writer_of_resume69(self):
        _, _, pause = self.examples68()
        for client in (A, B):
            histories = []
            for writer in ("resume69", "alternate69"):
                heard = self.apply(pause, "agent", ["Resume", pause[2][1]], writer, 22122, "Hear")
                asked = self.apply(heard, "agent", ["Step"], "ask69", 22122, "Ask")
                helper = self.outcomes69(asked, client)[2][-1]
                self.assertEqual(self.walk(helper)[1]["outcome69"]["buffer"][1][4][1], writer)
                histories.append(self.delivery69(helper))
            for index, (left, right) in enumerate(zip(*histories, strict=True)):
                if index in (0, 2):
                    self.assertNotEqual(left[7], right[7])
                    self.assertEqual(left[:7] + left[8:], right[:7] + right[8:])
                else:
                    self.assertEqual(left, right)

    def compare_outcome(self, pause, commands, logs, client, encoding, seen=None):
        script = commands
        for _ in EARLIER_OUTCOMES:
            script = script[0]
        asked = self.after_pause68(pause, client)[1]
        _, ref, (held, late, offered, helper) = self.outcomes69(asked, client, encoding)
        prior = self.view(pause, ["RoutePause68"], 22148)
        route = routed.ROUTES[client]
        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        answer = model_body.reports("s69")[encoding]
        other = model_body.reports("s69")[1 - encoding]
        empty, full = zip(*logs, strict=True)

        def observe(state, label):
            reads, proof = self.walk(state)
            self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteResult69"], 22))
            self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 32, [20, "ask45", "s45"]])
            view = reads.views[0]
            phase, (saved, head, seal), trail = self.view(state, ["RouteResult"], 22148)
            self.assertEqual(view, [*prior, phase, ref.grant, head, trail])
            self.assertEqual(saved, ref.grant)
            self.assertEqual(seal, [prior[0][0], [22148, 31, 32, *prior[0][1][3:]]])
            rests = {"prior_rest", "rest", *(f"rest{n}" for n in range(52, 69, 2))}
            self.assertEqual(set(proof), {*KEYS, *OUTCOMES, *rests})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            originals = (*requests(commands[0], commands[2]), ref)
            for key, original in zip(OUTCOMES, originals, strict=True):
                item = proof[key]
                self.assertEqual(item["request_body"], original.request["payload"].hex())
                self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                self.assertTrue({"pending_input", "command", "relay", "offer"}.isdisjoint(item))
            item = proof["outcome69"]
            self.assertEqual((item["context"], item["buffer"], item["model_route"]), (ref.full, trail, route))
            self.assertEqual((item["head"], item["position"], item["number"], item["cap"]), (32, 32, 69, 2))
            if phase == "Held":
                self.assertEqual((item["status"], item["report"]), ("Held", ["report69", 22148, ["NoReply"]]))
                self.assertEqual(item["late"], ["late69", 22148, answer] if label == "Late" else [])
                self.assertTrue({"value", "delivery", "client_response"}.isdisjoint(item))
            else:
                self.assertEqual((item["status"], item["value"]), (label, ["Ids", ["A", "C", "D"]]))
                self.assertEqual(item["client_response"]["body"], model_body.response_bytes(answer).hex())
                self.assertEqual(item["delivery"], ["helper", "send69", 22148] if label == "Started" else [])
            return view, proof

        def compare(label, state, view, proof, row):
            reference = commands, bool(pause[2]), ref, handlers, answer, label, view, proof

            def make(cuts):
                return evidence(*reference, cuts, row)

            complete = make(full)
            rows, action = complete
            self.assertEqual((len(action), action[10][0], len(action[10])), (24, "History66", 52))
            self.assertNotIn("PendingAtRest68", {r[0] for r in rows})
            layout = tuple(r[0] for r in rows), client
            challenge = seen is not None and layout not in seen
            if challenge:
                seen.add(layout)
                cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                               recover=result.recover, height=22148)
                self.assertEqual((cold.views[0], rebuilt), (view, proof))
            cuts = self.destination_logs(make, complete, full, empty, DESTINATIONS, challenge=challenge)
            for i, (facts, action) in enumerate(cuts):
                yield facts, action, challenge and i == 0
            swap = {"East1": "West1", "West1": "East1"}
            yield [tuple(swap.get(x, x) for x in r) if r[0].endswith("69") else r for r in rows], None, False
            if row:
                older = dict(row, body=commands[5]["body"])
                yield evidence(*reference, full, older)[0], None, False
                wrong = dict(row, response_body=base64.b64encode(model_body.response_bytes(other)).decode())
                yield evidence(*reference, full, wrong)[0], None, False
                for dest in handlers:
                    yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler69", dest) else r for r in rows], None, False

        with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
            view, proof = observe(held, "NoArrivalYet")
            yield from compare("NoArrivalYet", held, view, proof, None)
            path = Path(root) / route
            body = model_body.response_bytes(answer)
            self.assertEqual(helpers.finish_exchange(handlers[route], path, wire, body), (200, body))
            row, = helpers.read(path)
            self.assertTrue(query_start_worker.matches_bytes([row], ref.request, body, status=200))
            self.assertEqual(self.walk(held)[1], proof)
            yield from compare("Arrived", held, view, proof, row)
            for label, state in (("Late", late), ("Offered", offered), ("Started", helper)):
                yield from compare(label, state, *observe(state, label), row)

    def test_one_outcome_with_a_stale_observation_of_the_same_request(self):
        # All four outcomes have the same POST, arrival, previous key,
        # observation height and destination logs. Share an atom table
        # across observations so different values stay different.
        cases = []
        for helper, commands, logs in self.submissions67():
            for done, client in product(self.delivery67(helper)[2:], (A, B)):
                pause = self.finish67(done)[1]
                asked = self.after_pause68(pause, client)[1]
                _, ref, phases = self.outcomes69(asked, client)
                answer = model_body.reports("s69")[0]
                target = ["Accepted", RUN, model_flat.pack(phases[-1][2][1]), "send69"]
                handlers, row, *_ = self.logs49(routed.ROUTES[client], ref, answer, target)
                atom = atoms()
                snapshots = []
                for label, state in zip(("Arrived", "Late", "Offered", "Started"), phases, strict=True):
                    reads, proof = self.walk(state)
                    snapshots.append(evidence(commands, bool(pause[2]), ref, handlers, answer, label,
                                              reads.views[0], proof, logs, row, atom=atom))
                for a, b in ((0, 1), (1, 0), (2, 3), (3, 2), (0, 2), (2, 0)):
                    rows, verdict = snapshots[a]
                    other, _ = snapshots[b]
                    mixed = rows + [r for r in other if r not in rows and r[0] != "OutcomeOnly69"]
                    cases.append((mixed, verdict))
                    cases.append(([r for r in mixed if r[0] != "OutcomeOnly69"], None))
        self.check_sample(cases, dict(Delivered=192, withheld=192))

    def test_private_start_cannot_supply_a_second_action_at_the_same_height(self):
        helper, commands, logs = next(self.submissions67())
        cases = []
        for done, client in product(self.delivery67(helper)[2:], (A, B)):
            pause = self.finish67(done)[1]
            asked = self.after_pause68(pause, client)[1]
            won, ref, states = self.outcomes69(asked, client)
            answer = model_body.reports("s69")[0]
            target = ["Accepted", RUN, model_flat.pack(states[-1][2][1]), "send69"]
            handlers, row, *_ = self.logs49(routed.ROUTES[client], ref, answer, target)
            prior = Reads(won, self.observed)
            grant = Start69Fixture.recovery(RUN, prior, [], capacity=CAPACITY)
            atom = atoms()
            before = grant_evidence(commands, bool(pause[2]), ref, prior.views[0], grant, logs, handlers, row, atom=atom)
            for state, label in zip(states, ("Arrived", "Late", "Offered", "Started"), strict=True):
                reads, proof = self.walk(state)
                self.assertEqual(prior.views[0][:-1], reads.views[0][:-4])
                self.assertEqual(grant["grant"]["request_body"], proof["outcome69"]["request_body"])
                after = evidence(commands, bool(pause[2]), ref, handlers, answer, label,
                                 reads.views[0], proof, logs, row, atom=atom)
                # Both readings explain the POST. Only the two earlier
                # worker counts distinguish a live grant from a replay.
                for (rows, action), (other, _), required in (
                    (before, after, "Claim69"), (after, before, "Head69"),
                ):
                    stale = [r for r in other if r not in rows and r[0] not in ("OutcomeOnly65", "OutcomeOnly67")]
                    for mixed in (rows + stale, stale + rows):
                        cases.append((mixed, action))
                        cases.append(([r for r in mixed if r[0] != required], None))
        self.check_sample(cases, dict(Delivered=64, withheld=64))

    def test_sixteen_requests_cannot_identify_the_outcome_writer(self):
        cases = []
        for previous, commands, full in self.submissions67():
            pause = self.finish67(self.delivery67(previous)[-1])[1]
            for client, encoding in product((A, B), (0, 1)):
                self.compare_writers(cases, pause, commands, full, client, encoding)
        self.check_sample(cases, dict(Delivered=128, NoArrival=128, withheld=3136))

    def compare_writers(self, cases, pause, commands, full, client, encoding):
        asked = self.after_pause68(pause, client)[1]
        won, ref, (held, late, noted, helper) = self.outcomes69(asked, client, encoding)
        answer = model_body.reports("s69")[encoding]
        claim = [*start(asked)[1:], "s69"]
        report = ["ReportModel", *claim, ["NoReply"]]
        returned = ["AnswerModel", *claim, ["Wants", "open_tasks"], answer]
        send = ["Start", model_flat.pack(noted[2][1])]
        target = ["Accepted", RUN, send[1], "send69"]
        handlers, row, *_ = self.logs49(routed.ROUTES[client], ref, answer, target)
        for label, state, other, key in (
            ("Arrived", held, self.apply(won, client, report, "different", 22148, "ModelReported"), "report"),
            ("Late", late, self.apply(held, client, returned, "different", 22148, "LateAnswer"), "late"),
            ("Offered", noted, self.apply(won, client, returned, "different", 22148, "Note"), "note"),
            ("Started", helper, self.apply(noted, "helper", send, "different", 22148, "Started"), "delivery"),
        ):
            reads, proof = self.walk(state)
            changed, rebuilt = self.walk(other)
            for name in (*KEYS, *OUTCOMES):
                self.assertEqual(proof[name]["request_body"], rebuilt[name]["request_body"])
            self.assertNotEqual(proof["outcome69"][key], rebuilt["outcome69"][key])
            reference = commands, True, ref, handlers, answer, label
            view = reads.views[0]
            for last in ([], full[-1]):
                cuts = (*full[:-1], last)
                atom = atoms()
                rows, verdict = evidence(*reference, view, proof, cuts, row, atom=atom)
                altered, _ = evidence(*reference, changed.views[0], rebuilt, cuts, row, atom=atom)
                cases.append((rows, verdict))
                cases.append((altered, None))
                # The submitted command still names the original writer.
                # Mix in every matching row except the worker's own account.
                # A stale report, late answer, Note or helper would otherwise
                # complete the proof of the wrong writer's observation.
                stale = [r for r in rows if r not in altered and r[0] != "OutcomeOnly69"]
                cases.append((altered + stale, None))
                # Relabel both the runner view and the worker's proof as the private grant.
                cases.append(([
                    (*r[:5], "Unreported", *r[6:]) if r[0] == "Head69" else
                    (*r[:2], "Unreported", *r[3:]) if r[0] == "Rebuilt69" else r for r in rows], None))
                for alias in ("DestinationAt68", "DestinationAfter68", "DestinationAfter69", "DestinationStart69"):
                    cases.append(([(alias, *r[1:]) if r[0] == DESTINATIONS[-1] else r for r in rows], None))
                if label == "Offered":
                    missing = deepcopy(view)
                    missing[-2][4] = []
                    cases.append((evidence(*reference, missing, proof, cuts, row)[0], None))
                for name in ("session", "attempt", "path", "request_deploy_id", "has_authorization"):
                    wrong = dict(row, **{name: "different"})
                    cases.append((evidence(*reference, view, proof, cuts, wrong)[0], None))

    def test_delayed_outcome_cannot_restore_a_private_job_grant_or_command(self):
        helper, commands, logs = next(self.submissions67())
        cases = []
        for done, client in product(self.delivery67(helper)[2:], (A, B)):
            pause = self.finish67(done)[1]
            asked = self.after_pause68(pause, client)[1]
            won, ref, phases = self.outcomes69(asked, client, 1)
            grant = self.view(won, ["RouteStart69"], 22155)[-1]
            answer = model_body.reports("s69")[1]
            handlers = {route: helpers.provider_handler(CHECKOUT) for route in routed.ROUTES.values()}
            # Model the empty handlers before the response is available.
            for label, state in zip(("NoArrivalYet", "Late", "Offered", "Started"), phases, strict=True):
                row = None
                if label != "NoArrivalYet":
                    target = ["Accepted", RUN, model_flat.pack(phases[-1][2][1]), "send69"]
                    handlers, row, *_ = self.logs49(routed.ROUTES[client], ref, answer, target)
                reads, proof = self.walk(state, at=22155)
                item = proof["outcome69"]
                self.assertEqual((item["observed"], item["started"]), (22155, 22127))

                def compare(worker):
                    return evidence(commands, bool(pause[2]), ref, handlers, answer, label,
                                    reads.views[0], worker, logs, row)

                cases.append(compare(proof))
                for field, value in (("grant", grant), ("asked", {}), ("heard", {})):
                    cases.append((compare({**proof, field: value})[0], None))
                for key in ("outcome65", "outcome67", "outcome69"):
                    changed = {**proof, key: dict(proof[key], pending_input=[])}
                    cases.append((compare(changed)[0], None))
                for field in ("command", "relay", "offer"):
                    changed = dict(proof, outcome69={**item, field: ref.command})
                    cases.append((compare(changed)[0], None))
        self.check_sample(cases, dict(Delivered=16, withheld=144))

    def test_ten_logs_and_both_handlers(self):
        # Distribute the 1,024 masks across two paths, two clients
        # and five outcomes. Both cuts of send67 occur in each group.
        helper, commands, full = next(self.submissions67())
        cases, covered = [], Counter()
        labels = ("NoArrivalYet", "Arrived", "Late", "Offered", "Started")
        logs = [([], log) for log in full]
        for path, (done, client) in enumerate(product(self.delivery67(helper)[2:], (A, B))):
            pause = self.finish67(done)[1]
            for rows, verdict, _ in self.compare_outcome(pause, commands, logs, client, int(client == B)):
                if verdict is None:
                    cases.append((rows, None))
                    continue
                mask = sum(1 << i for i, value in enumerate(verdict[:10]) if value == "Delivered")
                if (mask >> 1) % 20 == 5 * path + labels.index(verdict[-4]):
                    covered[mask] += 1
                    cases.append((rows, verdict))
                if not mask:
                    for name in (*DESTINATIONS, "Key67", "Head69", "OutcomeOnly65", "OutcomeOnly67", "OutcomeOnly69"):
                        cases.append(([r for r in rows if r[0] != name], None))
        self.assertEqual(covered, dict.fromkeys(range(1024), 1))
        self.check_sample(cases, dict(Delivered=512, NoArrival=512, withheld=20 * 15 + 4 * 21))

    def test_two_read_heights_for_one_outcome(self):
        # Head, rebuilt request and the worker's outcome agree on
        # every writer. Only the observation height differs.
        helper, commands, logs = next(self.submissions67())
        cases = []
        for done, client in product(self.delivery67(helper)[2:], (A, B)):
            pause = self.finish67(done)[1]
            asked = self.after_pause68(pause, client)[1]
            _, ref, phases = self.outcomes69(asked, client)
            answer = model_body.reports("s69")[0]
            target = ["Accepted", RUN, model_flat.pack(phases[-1][2][1]), "send69"]
            handlers, row, *_ = self.logs49(routed.ROUTES[client], ref, answer, target)
            for label, state in zip(("Arrived", "Late", "Offered", "Started"), phases, strict=True):
                atom = atoms()

                def observe(at):
                    reads, proof = self.walk(state, at=at)
                    return evidence(commands, bool(pause[2]), ref, handlers, answer, label,
                                    reads.views[0], proof, logs, row, atom=atom)

                rows, action = observe(22148)
                later, same = observe(22149)
                self.assertEqual(action, same)
                names = ("Head69", "Rebuilt69", "OutcomeOnly69")
                fresh = {r[0]: r for r in later if r[0] in names}
                for r in rows:
                    if r[0] in names:
                        self.assertEqual(fresh[r[0]], (r[0], "22149", *r[2:]))
                cases.extend(((rows, action), (later, action)))
                for bits in product((False, True), repeat=3):
                    if any(bits):
                        replace_rows = {name for name, flag in zip(names, bits, strict=True) if flag}
                        cases.append(([fresh[r[0]] if r[0] in replace_rows else r for r in rows], None))
        self.check_sample(cases, dict(Delivered=32, withheld=112))

    def journal_examples(self, first, second):
        # Keep one history per last surviving Buffer and encoding.
        # After each turn a new Buffer contributes just one more
        # layout. Never reuse an observation across two recoveries.
        layouts = {}
        for history in self.prior_examples():
            for pause, commands, logs in self.histories55(first, history):
                layouts.setdefault((pause[7][0][1], history[-1]), (pause, commands, logs))
        self.assertEqual(len(layouts), 12)
        stages = (self.histories57, self.histories59, self.histories61, self.histories63,
                  self.histories65, self.histories67, self.histories69)
        for index, advance in enumerate(stages):
            following = {}
            for (_, encoding), previous in layouts.items():
                client = (second, first)[index % 2]
                for pause, commands, logs in advance(*previous, client, encoding):
                    following.setdefault((pause[7][0][1], encoding), (pause, commands, logs))
            layouts = following
            self.assertEqual(len(layouts), 2 * (7 + index))
        for (_, encoding), history in layouts.items():
            yield *history, encoding

    def test_each_journal_east_then_east(self):
        self.check_journals(A, A)

    def test_each_journal_west_then_west(self):
        self.check_journals(B, B)

    def test_each_journal_east_then_west(self):
        self.check_journals(A, B)

    def test_each_journal_west_then_east(self):
        self.check_journals(B, A)

    def check_journals(self, first, second):
        seen, counts = set(), Counter()
        edits = 0

        def cases():
            nonlocal edits
            for pause, commands, logs, encoding in self.journal_examples(first, second):
                for client in (A, B):
                    for rows, action, challenge in self.compare_outcome(pause, commands, logs, client, encoding, seen):
                        if challenge:
                            edits += sum(map(len, rows))
                        counts[action[0] if action else "withheld"] += 1
                        yield rows, action

        # Stream the full comparison through the offline checker in
        # bounded batches. The smaller samples also run under MORK.
        check_actions(cases())
        self.assertEqual(len(seen), 13 * 2 * 5)
        complete = 13 * 2 * 2 * 5 * 1024
        self.assertEqual(counts, dict(Delivered=complete // 2, NoArrival=complete // 2,
                                      withheld=edits + 55 * len(seen) + 52 * 21))
