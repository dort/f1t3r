"""The first Note for 45, its offer at observation time and the independent exchange."""
import base64
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import check_replies, helpers, model_body, model_flat, model_spend_route as routed
from . import model_spend_route_answer as answer
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_next import NextFixture, Reads as Original
from .test_model_spend_route_pair import replace
from .test_query_start import CHECKOUT


class Reads(Original):
    model = answer.MODEL


def evidence(win, page, ref, writes, reads, proof, handlers, arrival, *, later=None):
    """The runner has no access to the actual writes or either handler's log."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def reservation(kind, grant):
        start_id, (_, n), event, step, (version, recipe, route), who, when = grant
        return kind, str(n), event, step, start_id, who, route, str(when), atom([version, recipe])

    grant, head, (observed, (at, pos, count, old, slot)) = reads.views[0]
    previous, (_, (_, fields, base, context, send, forecast, noted), helper, result) = slot
    current, item = proof["current"], proof["next"]
    expected = [[19, old[3], old[0]], previous, fields, base, context[1], old[2], len(win.ref.full[3]),
                send, forecast, noted, helper, result, current["delivery_status"]]
    _, before, target = reads.commands[1]
    index = reads.commands.index(["ReleaseHistory", "Continue", 21, target]) if later else 1
    via, (row,), prior = reads.views[index]
    height, position, (link, (_, record, delivery, (body, debit))), adopted, job = head
    _, (priority, through, claim, recipe), _, context45, offer, prediction, when = record
    _, store, (_, event, step), (_, cursor) = context45
    (phase, live), decision, (_, value, predicted, writer, client) = writes
    route = ref.command[4][2]
    facts = [
        ("Pause44", atom(page), atom(page[0])),
        ("Won43", atom([win.grant[3], win.grant[0]]), atom(win.grant), atom(win.request["payload"].hex())),
        ("Sealed", str(at), str(pos), str(count), atom([old[3], old[0]]), atom(old), atom(observed)),
        (current["status"], str(current["observed"]), str(current["number"]), atom(current["key"]),
         atom(current["checkpoint"]), atom(current["request_body"])),
        (before, *map(str, target)),
        (via, str(row[0][0]), atom(row[0][1:]), atom(row), str(prior[1][0]), str(prior[2])),
        ("ExpectedRow", atom(expected)),
        ("Ask", str(ref.number), ref.full[2][1], ref.step, atom(ref.cursor), atom(ref.full),
         atom([ref.store[1], ref.fields[3]]), str(ref.fields[1])),
        reservation("ModelStarted", ref.grant), reservation("Reserved", grant),
        ("Frozen", event, step, atom(cursor), atom([store[1], recipe]), priority, str(through), *map(str, claim)),
        ("Head", str(height), str(position), atom(link), debit[0], *debit[3], str(debit[1]), str(debit[2]),
         atom(delivery) if delivery else "Empty"),
        ("Prepared", route, ref.request["request_id"], atom(ref.request["payload"].hex())),
        ("Rebuilt", str(item["observed"]), str(item["number"]), atom(item["previous"]), item["event"],
         *item["key"], item["client"], item["model_route"], atom(item["context"]), atom(item["request_body"]),
         str(item["spent"]), str(item["cap"]), "Unknown" if item["provider"] is None else "Known"),
        ("Arrival", route, arrival["request_deploy_id"], atom(base64.b64decode(arrival["body"]).hex()),
         str(arrival["status"]), atom(base64.b64decode(arrival["response_body"]).hex())),
        ("Note", client, writer, "note45", "21173", atom(value), atom(predicted)),
        (record[0], offer[6], str(when), atom(offer[7]), atom(prediction), atom(model_body.response_bytes(body).hex()),
         atom(offer), atom(adopted)),
        ("Live", phase, atom(live), atom(decision)), ("Job", job[0], atom(job[1])),
        ("Observed", str(item["observed"]), item["status"], item["note"], str(item["at"]), atom(item["value"]),
         atom(item["prediction"]), str(item["client_response"]["status"]), atom(item["client_response"]["body"]),
         atom(item["delivery"]) if item["delivery"] else "Empty", item["destination"]),
    ]
    if later:
        pause, written = later
        _, command, minimum, pin = reads.commands[index]
        grant47, state, (loaded, (_, pos, count, saved, archived)) = reads.views[index - 1]
        link, (question, note, _, result) = archived
        facts.extend([
            ("EmptyBefore" if reads.views[1] == [] else "Unexpected",),
            (command, str(minimum), *map(str, pin)),
            ("AtOffer", *item["key"], atom(grant), atom(head[2])),
            ("Pause46", atom(pause)),
            ("Sealed45", str(pos), str(count), atom(saved), atom([link, [question, note, [], result]]), atom(loaded)),
        ])
        if reads.views[2] == []:
            live47, response = written
            _, position, (previous, (_, record, _, (packed, _))), _, job = state
            facts.extend([
                ("EmptyNext",),
                ("Answer47", ref.step, ref.grant[0], "note47", "21188", atom(live47), atom(response)),
                ("Offered47", str(position), *previous, record[4][6], str(record[6]), atom(job), atom(packed)),
            ])
        else:
            start_id, _, _, ask, _, who, _ = grant47
            _, author, lost, (_, _, position, previous, (_, _, _, (outcome, _))), _ = state
            facts.extend([
                ("ModelReported", written[0], str(written[1]), *written[2:5], *written[5]),
                ("Held47", str(position), *previous, author, str(lost), who, start_id, ask, *outcome),
            ])
    facts.extend(("Handler", name, str(handler.served)) for name, handler in handlers.items())
    return facts, ("Offered", route, ref.step, writer, "note45")


class AnswerFixture(NextFixture):
    model = answer.MODEL
    pages = Reads

    def note45(self, asked, won, who, style=0):
        command = ["AnswerModel", *start(asked)[1:], "s45", ["Wants", "open_tasks"], model_body.reports("s45")[style]]
        kind, state, effect, details = issue(self.model, won, who, command, "note45", 21173)
        self.assertEqual((kind, effect), ("Note", ["Quiet"]))
        self.check_rules(SimpleNamespace(source=self.source, state=won), won, command, state)
        return state, model_flat.pack([state[2], won[3][won[1][2][0]], details])

    def advance47(self, offered, at, *, late=None, delay=0):
        send = model_flat.pack(offered[2][1])
        claimed = self.apply(offered, "helper", ["Start", send], "send45", at, "Started")
        held = self.apply(claimed, "owner", ["Unknown", send, "send45"], "held45", at + 1, "Held")
        confirm = ["Confirm", "held45", [["Accepted", RUN, send, "send45"]]]
        done = self.apply(held, "owner", confirm, "owner45", at + 2, "Recorded")
        return self.follow46(done, at, late=late, delay=delay)

    def follow46(self, done, at, *, late=None, delay=0):
        if late:
            done = self.apply(done, B, late, "late40", at + 3, "LateAnswer")
        local = self.apply(done, "agent", ["Step"], "local46", at + 4, "Ask")
        rest = ["Answer", ["Number", 46], ["Rests"]]
        kind, paused, effect, details = issue(self.model, local, "helper", rest, "pause46", at + 5)
        self.assertEqual((kind, effect), ("Pause", ["Quiet"]))
        self.pause46 = model_flat.pack(details)
        event = ["Event", ["Number", 47], paused[1][1], "query-send"]
        heard = self.apply(paused, "agent", event, "event47", at + 7, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask47", at + 8, "Ask")
        won = self.apply(asked, A, tagged(start(asked), routed.ROUTES[A]), "s47", at + 12, "ModelStarted")
        report = ["ReportModel", *start(asked)[1:], "s47", ["NoReply"]]
        return paused, won, self.apply(won, A, report, "reported47", at + 13 + delay, "ModelReported")

    def answer47(self, started, at, encoding):
        command = ["AnswerModel", *start(started)[1:], "s47", ["Wants", "open_tasks"], model_body.reports("s47")[encoding]]
        answered = self.apply(started, A, command, "note47", at, "Note")
        return answered, (model_flat.pack(answered[2]), command[-1])


class AnswerTests(AnswerFixture):
    def peek_answer(self, state, at=21174, role="runner"):
        return issue(self.model, state, role, ["RouteAnswer"], "reader", at)

    def test_recover_the_exact_response_and_check_both_handler_logs(self):
        cases, controls = [], []
        for (_, client, style), path in self.paths.items():
            _, other, _, _, sent = self.note41(path, client, B if client == A else A, 1 - style)
            for mode, first, who in product(("Event", "Resume"), (A, B), (A, B)):
                turn = self.intake(sent, mode)
                _, win, *outcomes = self.outcomes(self.opened43(turn), first, style)
                state, page = self.finish(win, *outcomes)
                _, asked, won, _ = self.advance45(state, who)
                ref = self.original(asked, won, who)
                route = routed.ROUTES[who]
                alternatives = []
                for encoding, report in enumerate(model_body.reports("s45")):
                    handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
                    body = model_body.response_bytes(report)
                    with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
                        log = Path(root) / route
                        self.assertEqual(helpers.finish_exchange(handlers[route], log, wire, body), (200, body))
                        arrival, = helpers.read(log)
                    noted, writes = self.note45(asked, won, who, encoding)
                    reads, proof = fresh_recovery(noted, dict(capacity=CAPACITY), pages=Reads,
                                                  recover=answer.recover, height=21174)
                    self.assertEqual(len(reads.commands), 20)
                    self.assertEqual(reads.commands[:2], [
                        ["RouteAnswer"], ["ReleaseHistory", "Before", [20, "ask45", "s45"]]])
                    self.assertEqual(reads.views[0][0], ref.grant)
                    self.assertEqual(reads.views[0][2][0], page)
                    self.assertEqual(reads.views[1][1][0][6], 71)
                    item = proof["next"]
                    self.assertEqual((item["observed"], item["status"], item["client_response"]),
                                     (21174, "Offered", dict(status=200, body=body.hex())))
                    self.assertEqual((item["model_route"], item["client"], item["delivery"], item["provider"],
                                      item["destination"]), (route, who, [], None, "Unknown"))
                    self.assertEqual((item["context"], len(item["context"][3])), (ref.full, 75))
                    self.assertEqual((item["value"], item["prediction"]), (["Ids", ["A", "C", "D"]], []))
                    for name, old in (("first", path), ("second", other), ("current", win), ("next", ref)):
                        self.assertEqual(proof[name]["request_body"], old.request["payload"].hex())
                        self.assertTrue({"command", "relay", "offer"}.isdisjoint(proof[name]))
                    cases.append(evidence(win, page, ref, writes, reads, proof, handlers, arrival))
                    alternatives.append((writes, reads, proof, handlers, arrival))
                    _, started, reported = self.advance47(noted, 21175)
                    moved, later = self.interrupted(noted, reported)
                    self.assertEqual(later["next"], item)
                    cases.append(evidence(win, page, ref, writes, moved, later, handlers, arrival,
                                          later=(self.pause46, self.reports["47"])))
                    answered, written47 = self.answer47(started, 21188, encoding)
                    moved, later = self.interrupted(noted, answered)
                    self.assertEqual(later["next"], item)
                    cases.append(evidence(win, page, ref, writes, moved, later, handlers, arrival,
                                          later=(self.pause46, written47)))
                # Both encodings produce exactly the same tool result and live job.
                # The comparison must catch a valid answer from the other exchange.
                self.assertEqual(alternatives[0][0], alternatives[1][0])
                for i in (0, 1):
                    writes, reads, proof, *_ = alternatives[i]
                    handlers, arrival = alternatives[1 - i][3:]
                    facts, _ = evidence(win, page, ref, writes, reads, proof, handlers, arrival)
                    controls.append((facts, None))
        swap = {"East1": "West1", "West1": "East1"}
        for facts, _ in cases:
            controls.extend(broken_relay_evidence(facts))
            controls.append(([tuple(swap.get(x, x) for x in fact) for fact in facts], None))
        self.assertEqual((len(cases), len(controls)), (384, 63744))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_answer.mm2", cases + controls)
            self.assertEqual(counts, dict(Offered=384, withheld=len(controls)))

    def test_helper_wins_in_every_gap_without_replacing_the_first_observation(self):
        for who, encoding in product((A, B), (0, 1)):
            _, asked, won, _ = self.example(who)
            noted, _ = self.note45(asked, won, who, encoding)
            send = model_flat.pack(noted[2][1])
            claimed = self.apply(noted, "helper", ["Start", send], "send45", 21175, "Started")
            self.apply(claimed, "helper", ["Start", send], "repeat", 21176, "Ignored")
            duplicate = ["AnswerModel", *start(asked)[1:], "s45", ["Wants", "open_tasks"],
                         model_body.reports("s45")[1 - encoding]]
            self.apply(noted, who, duplicate, "other-note", 21175, "Ignored")
            self.apply(noted, who, ["ReportModel", *start(asked)[1:], "s45", ["NoReply"]],
                       "report45", 21175, "Ignored")
            baseline = Reads(noted, 21174)
            expected = answer.recover(RUN, baseline, [], capacity=CAPACITY)
            for gap in range(1, len(baseline.commands)):
                reads = Reads(noted, 21174)

                def batch(commands):
                    if len(reads.commands) == gap:
                        reads.state = claimed
                    return reads(commands)

                with self.subTest(who=who, encoding=encoding, gap=gap):
                    self.assertEqual(answer.recover(RUN, batch, [], capacity=CAPACITY), expected)
                    self.assertEqual(reads.commands, baseline.commands)
            self.assertEqual(self.peek_answer(claimed, 21176)[3], ["reader", []])
            with self.assertRaisesRegex(ValueError, "missing RouteAnswer evidence"):
                answer.recover(RUN, Reads(claimed, 21176), [], capacity=CAPACITY)

    def interrupted(self, offered, after, gap=1, edit=None):
        reads = Reads(offered, 21174, edit)

        def batch(commands):
            if len(reads.commands) == gap:
                reads.state, reads.height = after, 21188
            return reads(commands)

        return reads, answer.recover(RUN, batch, [], capacity=CAPACITY)

    def test_offer_survives_pause_and_one_later_outcome_in_every_gap(self):
        for who, encoding in product((A, B), (0, 1)):
            _, asked, won, _ = self.example(who)
            offered, _ = self.note45(asked, won, who, encoding)
            original = answer.recover(RUN, Reads(offered, 21174), [], capacity=CAPACITY)
            for gap, late in product(range(1, 20), (None, self.paths["Buffer", B, 1].answer)):
                at = 21174 + gap
                paused, started, reported = self.advance47(offered, at, late=late)
                answered, _ = self.answer47(started, at + 13, encoding)
                for stage, state in (("Pause", paused), ("ModelStarted", started),
                                     ("ModelReported", reported), ("Note", answered)):
                    with self.subTest(who=who, encoding=encoding, gap=gap, late=bool(late), stage=stage):
                        reads, proof = self.interrupted(offered, state, gap)
                        self.assertEqual(proof["next"], original["next"])
                        self.assertEqual(proof["current"], original["current"])
                        for name in ("first", "second"):
                            self.assertEqual(proof[name]["request_body"], original[name]["request_body"])
                        # The second read normally observes the old late slot.
                        # After displacement that observation comes from Continue.
                        expected = ["late40", at + 3, late[-1]] if gap == 1 and late else []
                        self.assertEqual(proof["first"]["late"], expected)
                        if gap == 1 and stage == "Note":
                            self.assertEqual(reads.views[1:3], [[], []])
                            self.assertEqual(reads.commands[2:5], [
                                ["RouteNext"], ["RouteAnswer"], ["ReleaseHistory", "Continue", 21, [20, "ask45", "s45"]]])
                            self.assertEqual(len(reads.commands), 23)
                        elif gap == 1 and stage == "ModelReported":
                            self.assertEqual(reads.views[1], [])
                            self.assertEqual(reads.commands[2:4], [
                                ["RouteNext"], ["ReleaseHistory", "Continue", 21, [20, "ask45", "s45"]]])
                            self.assertEqual(len(reads.commands), 22)
                        else:
                            self.assertEqual(len(reads.commands), 20)

    def test_displacement_requires_the_same_answer_and_a_timely_outcome(self):
        _, asked, won, _ = self.example()
        offered, writes = self.note45(asked, won, B)
        alternate, other = self.note45(asked, won, B, 1)
        self.assertEqual(writes, other)
        # A changed valid response and a report one block after the empty
        # verdict are both valid on their own. Neither explains this change.
        for changed in (self.advance47(alternate, 21175)[2], self.advance47(offered, 21175, delay=2)[2]):
            with self.assertRaises(ValueError):
                self.interrupted(offered, changed)
        paused, started, reported = self.advance47(offered, 21175)

        def empty_before(command, reply):
            if command[:2] == ["ReleaseHistory", "Before"]:
                reply["details"][1] = []

        for state in (paused, started):
            with self.assertRaises(ValueError):
                self.interrupted(offered, state, edit=empty_before)
        delayed, _ = self.answer47(started, 21190, 0)
        with self.assertRaisesRegex(ValueError, "Note after empty Before"):
            self.interrupted(offered, delayed)
        changed, _ = self.answer47(self.advance47(alternate, 21175)[1], 21188, 0)
        with self.assertRaises(ValueError):
            self.interrupted(offered, changed)
        answered, _ = self.answer47(started, 21188, 0)
        for keys, wrong in (((0, 4, 2), "West1"), ((1, 1), 20), ((1, 2, 0, 1), "s43"),
                            ((1, 4, 1, 6), "note45"), ((2, 1, 2), 20)):
            def change_later(command, reply):
                if command == ["RouteAnswer"] and reply["details"][1][1][1] == 21:
                    replace(reply["details"][1], keys, wrong)

            with self.subTest(keys=keys), self.assertRaises(ValueError):
                self.interrupted(offered, answered, edit=change_later)
        for prefix in (["RouteNext"], ["ReleaseHistory", "Continue"]):
            def timeout(command, reply):
                if command[:len(prefix)] == prefix:
                    raise TimeoutError

            with self.assertRaises(TimeoutError):
                self.interrupted(offered, reported, edit=timeout)
            with self.assertRaises(TimeoutError):
                self.interrupted(offered, answered, edit=timeout)
        for kind, changes in (
            ("RouteNext", (
                ((0, 4, 2), "West1"), ((1, 1), "held45"), ((1, 3, 2), 20), ((1, 3, 3, 1), "s43"),
                ((2, 0, 0, 3), "other"), ((2, 0, 1, 1, 2, 1, 3), "send43"), ((2, 0, 1, 1, 2, 2), "note45"),
                ((2, 0, 1, 4, 3), "other"), ((2, 1, 2), 20), ((2, 1, 3, 5), A),
                ((2, 1, 4, 1, 2, 2), 21173), ((2, 1, 4, 1, 2, 2), 21184))),
            ("ReleaseHistory", (((1, 0, 6), 2), ((2, 2), 20))),
            ("RoutePair", (((1, 2), 20), ((2, 0, 2), 20))),
            ("SpendPrior", (((0, 2), 20), ((1, 2), 20))),
        ):
            for keys, wrong in changes:
                def edit(command, reply):
                    if command[0] == kind and reply["details"][1]:
                        replace(reply["details"][1], keys, wrong)

                with self.subTest(kind=kind, keys=keys, wrong=wrong), self.assertRaises(ValueError):
                    self.interrupted(offered, reported, edit=edit)

        for count in (20, 22):
            def change_both(command, reply):
                if command[0] == "SpendPrior":
                    for release in reply["details"][1]:
                        release[2] = count

            with self.assertRaises(ValueError):
                self.interrupted(offered, reported, edit=change_both)

    def test_only_the_offered_job_at_the_joint_peek_qualifies(self):
        received, asked, won, held = self.example()
        noted, _ = self.note45(asked, won, B)
        late = self.late(asked, held, B, 21175)
        for state in (received, asked, won, held, late):
            self.assertEqual(self.peek_answer(state, 21176)[3], ["reader", []])
        for role in ("agent", "helper", "owner", A, B):
            self.assertEqual(self.peek_answer(noted, role=role), ("Ignored", noted, ["Quiet"], []))
        self.assertEqual(self.peek_answer(noted, 21172)[3], ["reader", []])

        def read(state, command):
            return issue(self.model, state, "runner", command, "peek", 21174)[3][1]

        original = deepcopy(noted)
        grant, head = read(noted, ["RouteOffer"])
        when, count, slot = head[:3]
        self.assertEqual(read(noted, ["RouteHistory", 20]), [when, count, count, grant, slot])
        prior = read(noted, ["RouteSealed", 19])
        self.assertEqual(self.peek_answer(noted),
                         ("RouteAnswer", original, ["Quiet"], ["reader", [grant, head, prior]]))
        self.assertEqual(noted, original)

        for keys, wrong in (
            ((2, 1, 6), "other"), ((4, 2, "Route", 4, 2), "East1"), ((4, 3, 1), 2), ((5, 20, 1, 1), "s41"),
            ((5, 20, 2, 1, 1), 21151), ((5, 20, 2, 5), ["other"]), ((5, 20, 3, 0, 4), "00"),
            ((5, "routes", 19, 0), "s41"), ((9, 16, 0, 3), "other"), ((8, ("outcome43", "send43"), 2, 3), "other"),
        ):
            changed = [deepcopy(field) for field in noted]
            replace(changed, keys, wrong)
            with self.subTest(keys=keys):
                self.assertEqual(self.peek_answer(changed)[3], ["reader", []])
        # Even matching facts, job and Note with the fallback result are
        # insufficient. Replay the adopted tool on this exact input.
        changed = [deepcopy(field) for field in noted]
        changed[0][3][1][1][2] = changed[2][1][7] = changed[5][20][2][4][7] = ["Ids", ["A", "D"]]
        self.assertTrue(read(changed, ["RouteOffer"]))
        self.assertEqual(self.peek_answer(changed)[3], ["reader", []])
        # A failed tool replay still waits for the parallel sealed read.
        del changed[5]["sends"][19]
        self.assertIsNone(self.peek_answer(changed))
        for keys in ((5, "routes", 20), (5, 20), (5, "routes", 19), (5, 19), (5, "sends", 19),
                     (8, ("outcome43", "send43")), (9, 16)):
            missing = deepcopy(noted)
            parent = missing
            for key in keys[:-1]:
                parent = parent[key]
            del parent[keys[-1]]
            self.assertIsNone(self.peek_answer(missing))

    def test_recovery_checks_the_note_and_offer_before_expanding_the_prompt(self):
        _, asked, won, _ = self.example()
        noted, _ = self.note45(asked, won, B)
        for kind, changes in (
            ("RouteAnswer", (
                ((0, 4, 2), "East1"), ((0, 6), 21172), ((1, 0), 21173), ((1, 1), 19), ((1, 2, 0, 1), "s41"),
                ((1, 2, 1, 1, 1, 1), 21151), ((1, 2, 1, 1, 3, 3, 1, 3), "other"), ((1, 2, 1, 1, 5), ["other"]),
                ((1, 2, 1, 1, 6), 21175), ((1, 2, 1, 2), ["helper", "send45", 21174]),
                ((1, 2, 1, 3, 0, 4), "00"), ((1, 2, 1, 3, 1, 1), True), ((1, 3, 1), "other"),
                ((1, 4, 0), "Started"), ((1, 4, 1, 6), "other"), ((1, 4, 1, 7), ["Ids", ["A", "D"]]),
                ((2, 0, 0, 3), "note45"), ((2, 1, 2), 19), ((2, 1, 3, 4, 2), "East1"))),
            ("ReleaseHistory", (
                ((0,), "TooFar"), ((1,), []), ((1, 0, 0, 0), 18), ((1, 0, 6), 2), ((1, 0, 10, 1), "send45"),
                ((1, 0, 11, 0, 4), "00"), ((1, 0, 12, 3), "other"), ((2, 2), 19))),
        ):
            for keys, wrong in changes:
                def edit(command, reply):
                    if command[0] == kind:
                        replace(reply["details"][1], keys, wrong)

                with self.subTest(kind=kind, keys=keys), self.assertRaises(ValueError):
                    answer.recover(RUN, Reads(noted, 21174, edit), [], capacity=CAPACITY)
        with self.assertRaisesRegex(ValueError, "capacity"):
            answer.recover(RUN, Reads(noted, 21174), [], capacity=24553)
        for stop in range(20):
            reads = Reads(noted, 21174)

            def interrupt(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                answer.recover(RUN, interrupt, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)

    def test_rendered_answer_guard_keeps_both_private_reads_and_the_response(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteAnswer"]]', (('actor == "runner"', 'actor == "owner"'), ('@journal <<-', '@journal <-'),
                                  ('@index <<-', '@index <-'), ('height, *result', '0, *result'))),
            ("contract routeAnswer(", (
                ("routeOffer!", "routeHold!"), ('"ModelNote"', '"ModelReport"'), ('body ==', 'body !='),
                *[(form[4], "00") for form in model_body.reports("s45")],
                ("journal.nth(0)", "[]"), ("view.nth(1).nth(2)", "view.nth(1).nth(3)"),
                ("count - 1", "count"), ("valid and", "true and"), ("cursor == checkpoint", "true"),
                ("link == [ask, first]", "true"), ("source != input", "true"), ("old + 2", "old + 1"),
                ("base == original", "true"), ("store == previous", "true"), ("through - 4", "through"),
                ("view ++ [sealed]", "[sealed] ++ view"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)
