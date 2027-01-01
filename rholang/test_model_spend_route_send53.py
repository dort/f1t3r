"""First runner read during delivery of 53, before or after Buffer 55."""
import base64
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from . import check_replies, model_body, model_flat, model_spend_route as routed, model_spend_route_send53 as send
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_buffer_journal import Trackers
from .test_gslt import emitted
from .test_model_past_repair import issue
from .test_model_release_race import levels
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_result53 import Reads as Original, Result53Fixture, evidence as outcome_evidence


class Reads(Original):
    model = send.MODEL


def evidence(prefix, resumed, exchange51, ref, handlers, answer, arrival, target, confirmed, queued,
             view, proof, log49, log51, log53, *, atom=None, at_step=False):
    """The original commands and three destination logs stay outside the worker."""
    atom = atom or atoms()
    *prior, saved, head, (trail, pending, events) = view
    status = "OwnerConfirmed" if confirmed else "Held"
    snapshot = [*prior, "Helper", saved, head, trail]
    rows, (_, second, first, *writers) = outcome_evidence(
        prefix, resumed, exchange51, ref, handlers, answer, status, snapshot, proof, log49, log51, arrival,
        atom=atom, displaced=queued)
    phase = [status, "send53", "held53", *(["owner53"] if confirmed else [])]
    expected = [["Buffered", "input55", 21370]] if queued else [["Held", "held53", 21370]]
    if confirmed:
        expected.append(["Recorded", "owner53", 21370])
    job = ["held53", "input55", "query-send"] if queued else []
    if queued:
        _, first_ref, *_, second_ref, _ = prefix[0]
        rows.append(("Buffer55", first_ref.full[2][1], second_ref.full[2][1], ref.full[2][1], atom(job)))
    _, note, delivery, _ = head[2][1]
    item = proof["outcome53"]
    rows.extend([
        ("HelperStart53", atom(target[2]), atom(["helper", "send53", 21348]), atom([target])),
        ("Decision53", atom([target]), status, atom(phase), atom(job), atom(expected)),
        ("Receipt53", atom(note[4]), atom(delivery), atom(head[4]), atom(pending), atom(events)),
        ("Recovered53", atom(item["delivery_status"]), atom(item["pending_input"]), atom(item["delivery_events"])),
        ("DestinationAt54" if at_step else "DestinationSend53", atom([target]), atom(log53)),
    ])
    return rows, ("Delivered" if log53 else "NoArrival", second, first, status, *writers)


class Send53Fixture(Result53Fixture):
    model = send.MODEL
    pages = Reads

    def walk(self, state, *, at=21370, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21400
            return reads(commands)

        return reads, send.recover(RUN, batch, [], capacity=capacity)

    def helper53(self, pause, client, encoding=0):
        asked = self.after_pause52(pause, client)[1]
        won, ref = self.reference_grant(asked, client, 21326, number=53, height=21321)
        answer = model_body.reports("s53")[encoding]
        returned = ["AnswerModel", *start(asked)[1:], "s53", ["Wants", "open_tasks"], answer]
        noted = self.apply(won, client, returned, "note53", 21347, "Note")
        offer = model_flat.pack(noted[2][1])
        helper = self.apply(noted, "helper", ["Start", offer], "send53", 21348, "Started")
        return helper, ref, answer, ["Accepted", RUN, offer, "send53"]

    def finish53(self, state, writer="local54"):
        local = self.apply(state, "agent", ["Step"], writer, 21400, "Ask")
        pause = ["Answer", ["Number", 54], ["Rests"]]
        return local, self.apply(local, "helper", pause, "pause54", 21400, "Pause")


class Send53Tests(Send53Fixture):
    def test_east_delivery_and_three_independent_logs(self):
        self.compare_histories(A)

    def test_west_delivery_and_three_independent_logs(self):
        self.compare_histories(B)

    def compare_histories(self, client):
        cases, controls = [], []
        for history in self.histories51():
            for args in self.histories53(*history):
                self.compare_delivery(*args, client, 1 - history[-1], cases, controls)
        self.assertEqual(len(cases), 12_288)
        seen = set()
        for rows, verdict in cases:
            signature = tuple(row[0] for row in rows), verdict[3]
            if signature not in seen:
                controls.extend(broken_relay_evidence(rows))
                seen.add(signature)
            controls.append(([(*r[:2], "2", r[3]) if r[:2] == ("Handler53", verdict[-2]) else r for r in rows], None))
        self.assertEqual((len(seen), len(controls)), (12, 30_918))
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for part in range(20):
                group = cases[part::20] + controls[part::20]
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", group))
            self.assertEqual(counts, dict(Delivered=6144, NoArrival=6144, withheld=len(controls)))

    def compare_delivery(self, resumed, pause, prefix, logs49, exchange51, logs51, client, encoding, cases, controls):
        script, prior, _, _, buffered51, _, _, _, previous, _ = prefix[0]
        helper, ref, answer, target = self.helper53(pause, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        original = self.view(helper, ["RouteResult53"], 21370)
        for (confirmed, queued), state in zip(product((False, True), repeat=2), self.delivery53(helper), strict=True):
            reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                          recover=send.recover, height=21370)
            self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteSend53"], 22))
            self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 24, [20, "ask45", "s45"]])
            view = reads.views[0]
            saved, head, seal, journal = self.view(state, ["RouteReceipt"], 21370)
            self.assertEqual(view[9:], [saved, head, journal])
            self.assertEqual(seal, [view[0][0], [21370, 23, 24, *view[0][1][3:]]])
            self.assertEqual((saved, head[:4]), (original[10], original[11][:4]))
            self.assertEqual(set(proof), {*KEYS, "prior_rest", "rest", "rest52", "outcome", "outcome51", "outcome53"})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            for key, request in (("outcome", prior), ("outcome51", previous), ("outcome53", ref)):
                self.assertEqual(proof[key]["request_body"], request.request["payload"].hex())
                self.assertEqual(proof[key]["destination"], "Unknown")
            item = proof["outcome53"]
            self.assertEqual(item["context"], ref.full)
            self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
            self.assertEqual((item["model_route"], item["position"], item["spent"], item["cap"]), (route, 24, 1, 2))
            self.assertIsNone(item["provider"])
            self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
            self.assertEqual(item["status"], "OwnerConfirmed" if confirmed else "Held")
            self.assertEqual(item["pending_input"], ["held53", "input55", "query-send"] if queued else [])
            self.assertEqual((item["delivery_status"], item["delivery_events"]), (head[4], journal[2]))
            if queued:
                for key in ("result", "outcome", "outcome51", "outcome53"):
                    self.assertEqual(proof[key]["buffer"], ["Unknown"])
                for key, n in (("prior_rest", 48), ("rest", 50), ("rest52", 52)):
                    self.assertEqual(proof[key], dict(observed=21370, number=n, pause=f"pause{n}", job=["Unknown"],
                                                      events=["Unknown"], step=None, confirmed=None))
            else:
                self.assertEqual(view[:9], original[:9])
                self.assertEqual(item["buffer"], original[12])
            args = prefix, resumed, exchange51, ref, handlers, answer, row, target, confirmed, queued
            for logs in product(logs49, logs51, (empty, delivered)):
                cases.append(evidence(*args, view, proof, *logs))
            old, middle = logs49[1], logs51[1]
            for logs in ((old * 2, middle, delivered), (old, middle * 2, delivered), (old, middle, delivered * 2),
                         (middle, old, delivered), (old, delivered, middle), (delivered, middle, old)):
                controls.append((evidence(*args, view, proof, *logs)[0], None))
            other = model_body.response_bytes(model_body.reports("s53")[1 - encoding])
            changed = dict(row, response_body=base64.b64encode(other).decode())
            controls.append((evidence(*args[:6], changed, *args[7:], view, proof, old, middle, delivered)[0], None))
            if queued:
                invented = [*original[:9], saved, head, [original[12], *journal[1:]]]
                controls.append((evidence(*args, invented, proof, old, middle, delivered)[0], None))
            else:
                altered = deepcopy(state)
                altered[7][1][4][1] = "other"
                alt, rebuilt = self.walk(altered)
                self.assertEqual(rebuilt["outcome53"]["request_body"], item["request_body"])
                if resumed or buffered51 or script.job or script.trail:
                    self.assertNotEqual(alt.views[0], view)
                    controls.append((evidence(*args, alt.views[0], rebuilt, old, middle, delivered)[0], None))
                else:
                    # Four Events can leave the unrelated Resume 43 in
                    # the cell. The four sealed turns cannot attest it.
                    self.assertEqual(state[7][1][4][1], "resume43")
                    self.assertEqual(alt.views[0], view)
                    self.assertEqual(rebuilt, proof)

    def test_delivery_survives_changes_in_all_21_gaps(self):
        # The last preceding read can be at 21390. Each later write is at 21400.
        for client, pause in self.pauses():
            helper, _, _, target = self.helper53(pause, client)
            held, pending, done, confirmed = self.delivery53(helper)
            buffer = self.apply(held, "agent", ["Buffer", "held53", "query-send"], "input55", 21400, "Buffered")
            confirm = ["Confirm", "held53", [target]]
            direct, later, updated = (self.apply(state, "owner", confirm, "owner53", 21400, "Recorded")
                                      for state in (held, buffer, pending))
            for initial, changes in ((held, [buffer, direct, later, *self.finish53(later)]),
                                     (pending, [updated, *self.finish53(updated)]),
                                     (done, self.finish53(done)), (confirmed, self.finish53(confirmed))):
                reads, expected = self.walk(initial)
                for final, gap in product(changes, range(1, 22)):
                    with self.subTest(initial=initial[2][:1], final=final[2][:1], gap=gap):
                        moved, proof = self.walk(initial, later=final, gap=gap)
                        self.assertEqual(moved.commands, reads.commands)
                        self.assertEqual(moved.views[0], reads.views[0])
                        for key in ("outcome53", "outcome51", "outcome", "result", "prior_rest", "rest", "rest52"):
                            self.assertEqual(proof[key], expected[key])
                        for key in KEYS:
                            self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_runner_only_during_delivery_and_no_repeat_start(self):
        caught = 0
        for client, pause in self.pauses():
            asked = self.after_pause52(pause, client)[1]
            won, _, phases = self.outcomes53(asked, client)
            helper = phases[-1]
            held, queued, done, recorded = self.delivery53(helper)
            for state in (pause, asked, won, *phases, *self.finish53(done), *self.finish53(recorded)):
                self.assertEqual(self.view(state, ["RouteSend53"], 21400), [])
            for state in (held, queued, done, recorded):
                before = deepcopy(state)
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteSend53"], "read", 21370),
                                     ("Ignored", state, ["Quiet"], []))
                for actor in (A, B):
                    self.apply(state, actor, tagged(start(asked), routed.ROUTES[actor]), "again", 21371, "Ignored")
                self.apply(state, "helper", ["Start", model_flat.pack(helper[2][1])], "repeat", 21371, "Ignored")
                self.assertEqual(self.view(state, ["RouteSend53"], 21369), [])
                self.assertTrue(self.view(state, ["RouteSend53"], 21370))
                self.assertEqual(state, before)
                if state[7] and state[7][2] and state[7][2][1] == "send47":
                    wrong = deepcopy(state)
                    wrong[7][2][1] = "send45"
                    short = self.view(state, ["RouteSend"], 21370)
                    self.assertTrue(short)
                    self.assertEqual(self.view(wrong, ["RouteSend"], 21370), short)
                    self.assertEqual(self.view(wrong, ["RouteSend53"], 21370), [])
                    caught += 1
        self.assertEqual(caught, 4)

    def test_missing_records_wait_and_inconsistent_delivery_refuses(self):
        _, pause = self.examples()
        helper = self.helper53(pause, B)[0]
        held, queued, done, recorded = self.delivery53(helper)
        paths = [(5, p) for p in range(20, 25)] + [(5, "routes", p) for p in range(20, 25)]
        paths += [(5, "sends", p) for p in range(20, 24)] + [(9, p) for p in range(17, 21)]
        paths += [(8, (f"note{n}", f"send{n}")) for n in (45, 47, 49, 51)]
        for state in (held, queued, done, recorded):
            missing = paths + ([(8, ("note53", "send53"))] if state in (done, recorded) else [])
            for path in missing:
                changed = deepcopy(state)
                data = changed
                for key in path[:-1]:
                    data = data[key]
                del data[path[-1]]
                with self.subTest(path=path):
                    self.assertIsNone(issue(self.model, changed, "runner", ["RouteSend53"], "read", 21370))
            for path, value in (
                ((0, 2), ["At", ["Zero"]]), ((4, 0), 23), ((4, 0), 25), ((4, 1, 0), "ask51"),
                ((4, 2, "s53"), ["Released"]), ((4, 2, "Send"), ["helper", "send51", 21279]),
                ((4, 2, "Route", 4, 2), "East1"), ((4, 3, 1), 2), ((4, 3, 3, 1), "s51"),
                ((5, 24, 1, 0), "ask49"), ((5, "routes", 24, 6), 21325),
                *(((5, "sends", p, 1), []) for p in range(20, 24)),
            ):
                changed = deepcopy(state)
                replace(changed, path, value)
                with self.subTest(path=path):
                    self.assertEqual(self.view(changed, ["RouteSend53"], 21370), [])
        for state, path, value in (
            (held, (6, 0, 0), "other"), (held, (6, 0, 1), 21347), (held, (7, 1, 4, 2), 21322),
            (queued, (7, 1, 0, 1), "other"), (queued, (7, 1, 0, 2), 21347), (queued, (7, 2), ["Ask"]),
            (done, (6,), held[6]), (done, (6, 1, 1), 21369), (done, (7, 1, 5, 1), "ask51"),
            (recorded, (7, 1, 1, 1), "other"), (recorded, (7, 1, 1, 2), 21369), (recorded, (7,), queued[7]),
            *((s, (8, ("note53", "send53")), s[8]["note51", "send51"]) for s in (done, recorded)),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path):
                self.assertEqual(self.view(changed, ["RouteSend53"], 21370), [])

    def test_worker_refuses_a_mixed_head_invented_trails_and_reused_writers(self):
        _, pause = self.examples()
        helper = self.helper53(pause, B)[0]
        held, queued, done, recorded = self.delivery53(helper)
        for state, path, value in (
            (held, (9, 4, 2), "East1"), (held, (10, 4, 1), "other"), (held, (10, 4, 2), "other"),
            (held, (10, 4), ["Started", "send53"]), (held, (10, 1), 23), (held, (10, 0), 21369),
            (held, (11, 0), []), (held, (11, 0, 1, 4, 1), "held53"), (held, (11, 2, 0, 2), 21347),
            (held, (11, 2, 0, 2), True), (done, (11, 0, 1, 4, 1), "owner53"), (done, (10, 4, 3), "other"),
            (done, (0, 1, 2), 24), (done, (1, 1, 2), 22), (done, (2, 2, 2, 1), "owner53"),
            (done, (11, 2, 1, 2), 21369), (done, (11, 2, 1, 2), 21371), (done, (11, 2, 1, 1), "other"),
            (queued, (11, 0), []), (queued, (11, 0), held[7]), (queued, (11, 1), []),
            (queued, (11, 1, 1), "other"), (queued, (11, 2, 0, 1), "other"), (queued, (11, 1, 0), "other"),
            (queued, (2, 0), ["Number", 48]), (queued, (6, 0), ["Number", 52]),
            (queued, (8, 2, 0), ["Number", 50]), (recorded, (10, 2, 1, 2, 2), 21346),
            (recorded, (11, 2, 1, 2), 21369), (recorded, (11, 2, 0, 2), 21371), (recorded, (11, 2, 1, 2), False),
            *((recorded, p, []) for p in ((2, 1), (2, 2), (3,), (6, 1), (6, 2), (7,),
                                         (8, 2, 1), (8, 2, 2), (8, 3), (11, 0))),
        ):
            def edit(command, reply):
                if command == ["RouteSend53"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

        for writer in ("send47", "pause50", "note51", "ask53", "note53", "peek-21371", "peek-21391"):
            def collide(command, reply):
                if command == ["RouteSend53"]:
                    _, pending, events = reply["details"][1][-1]
                    pending[1] = events[0][1] = writer

            with self.subTest(writer=writer), self.assertRaises(ValueError):
                self.walk(recorded, edit=collide)

    def test_history_bounds_timeouts_and_eighth_request_capacity(self):
        _, pause = self.examples()
        helper, ref, *_ = self.helper53(pause, B)
        states = self.delivery53(helper)
        for stop in range(22):
            reads = Reads(states[-1], 21370)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                send.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)
        size = len(ref.request["payload"])
        for state in states:
            for limit in (True, size - 1):
                with self.assertRaises(ValueError):
                    self.walk(state, capacity=limit)
            depths = []
            _, proof = self.walk(state, capacity=size, edit=lambda _, reply: depths.append(levels(reply)))
            self.assertEqual(depths[0], 17)
            self.assertEqual(proof["outcome53"]["request_body"], ref.request["payload"].hex())
            for name, path in (
                ("RouteHistory", (2,)), ("ReleaseHistory", (2, 2)), ("RoutePair", (1, 2)),
                ("RoutePair", (2, 0, 2)), ("RoutePair", (2, 1, 2)), ("SpendPrior", (0, 2)), ("SpendPrior", (1, 2)),
            ):
                for count in (23, 25):
                    def edit(command, reply):
                        if command[0] == name:
                            replace(reply["details"][1], path, count)

                    with self.subTest(command=name, path=path, count=count), self.assertRaises(ValueError):
                        self.walk(state, edit=edit)

    def test_guard_the_peek_private_replay_and_three_displaced_journals(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteSend53"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                  ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routeSend53(", (
                ("index.nth(0) == 24", "index.nth(0) > 1"), ("routeHelper!(", "routeAnswer!("),
                ("ref == queued", "true"), ("winner == sender", "true"), ("writer == owner", "true"),
                ("at > height", "false"), ("at < sent", "false"), ("at > limit", "false"),
                ("count == index.nth(0)", "true"), ("debit == index.nth(3)", "true"),
                ("index.nth(1) == debit.nth(3)", "true"), ("routeStart53!(", "routeReservation!("),
                ("position, previous, index", "count, previous, index"),
                ('set("Send", slot.nth(1).nth(2))', 'set("Send", [])'),
                ("slot.nth(1).nth(2)), debit", "slot.nth(1).nth(2)), []"),
                ("grant == saved", "true"), ("attempt == [[priority", "attempt != [[priority"),
                ("position, position", "position, count"), ("result.slice(0, 9)", "result"),
                ('local.nth(0), ["Unknown"]', "local.nth(0), []"), ('rest.nth(0), ["Unknown"]', "rest.nth(0), []"),
                ('prior.nth(0), ["Unknown"]', "prior.nth(0), []"), ('["Unknown"], queued', "trail, queued"),
                ("saved, view.nth(1)", "saved, result.nth(9)"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_buffer55_erases_the_resume_writer_but_keeps_the_new_input(self):
        # Start from two reachable histories differing only in the
        # deploy that resumed the exact same job at 53.
        _, pause = self.examples()
        for client in (A, B):
            histories = []
            for writer in ("resume53", "alternate53"):
                heard = self.apply(pause, "agent", ["Resume", pause[2][1]], writer, 21321, "Hear")
                ask = self.apply(heard, "agent", ["Step"], "ask53", 21321, "Ask")
                helper = self.outcomes53(ask, client)[2][-1]
                histories.append(self.delivery53(helper))
            for i, (left, right) in enumerate(zip(*histories, strict=True)):
                a, b = self.walk(left)[1]["outcome53"], self.walk(right)[1]["outcome53"]
                self.assertEqual(a["request_body"], b["request_body"])
                if i in (0, 2):
                    self.assertNotEqual(left[7], right[7])
                    self.assertEqual([item["buffer"][1][4][1] for item in (a, b)], ["resume53", "alternate53"])
                else:
                    self.assertEqual(left, right)
                    self.assertEqual(a, b)
                    self.assertEqual(a["pending_input"], ["held53", "input55", "query-send"])
                    self.assertEqual(a["buffer"], ["Unknown"])

    def test_only_original_commands_expose_a_displaced_writer_in_the_new_job(self):
        # Substituting the erased Step writer throughout the pending
        # input is internally consistent. No new deploy runs here.
        cases = []
        _, (resumed, pause, prefix, logs49, exchange51, logs51) = self.histories53(*next(self.histories51()))
        for client in (A, B):
            helper, ref, answer, target = self.helper53(pause, client)
            handlers, row, _, log53 = self.logs49(routed.ROUTES[client], ref, answer, target)
            held, queued, done, recorded = self.delivery53(helper)
            for confirmed, earlier, state in ((False, held, queued), (True, done, recorded)):
                args = prefix, resumed, exchange51, ref, handlers, answer, row, target, confirmed, True
                before, previous = self.walk(earlier)
                reads, proof = self.walk(state)
                self.assertEqual(previous["rest52"]["step"], "local52")
                self.assertIsNone(proof["rest52"]["step"])
                view = reads.views[0]
                logs = logs49[1], logs51[1], log53
                cases.append(evidence(*args, view, proof, *logs))
                for writer in ("local52", "resume53"):
                    other = deepcopy(state)
                    other[2][1][1] = other[7][0][1] = other[7][1][0][1] = writer
                    changed, rebuilt = self.walk(other)
                    self.assertEqual(rebuilt["outcome53"]["pending_input"][1], writer)
                    for key in (*KEYS, "outcome", "outcome51", "outcome53"):
                        self.assertEqual(proof[key]["request_body"], rebuilt[key]["request_body"])
                    cases.append((evidence(*args, changed.views[0], rebuilt, *logs)[0], None))

                # Splice the genuine older journals into both the receipt
                # and proof, leaving the new Buffer and its events intact.
                old = before.views[0]
                mixed = [*old[:9], *view[9:11], [old[11][0], *view[11][1:]]]
                invented = dict(previous, outcome53=dict(proof["outcome53"], buffer=old[11][0]))

                def splice(command, reply):
                    if command == ["RouteSend53"]:
                        reply["details"][1] = mixed

                with self.assertRaises(ValueError):
                    self.walk(state, edit=splice)
                cases.append((evidence(*args, mixed, invented, *logs)[0], None))
        self.assertEqual(len(cases), 16)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=4, withheld=12))

    def test_first_read_at_step54_needs_the_oldest_seal(self):
        caught = erased = 0
        tracker = Trackers(self.source)
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        for client, pause in self.pauses():
            helper = self.helper53(pause, client)[0]
            for state in self.delivery53(helper)[2:]:
                view = self.view(state, ["RouteSend53"], 21400)
                source, job, events = view[11]
                pauses = []
                for writer in ("local54", "alternate54"):
                    local, paused = self.finish53(state, writer)
                    pauses.append(paused)
                    self.assertEqual(self.view(local, ["RouteSend53"], 21400), [])
                    self.assertEqual(self.view(local, ["RouteAsk52"], 21400), [])
                    short = self.view(local, ["RouteLocal"], 21400)
                    self.assertEqual(short[:2], view[9:11])
                    number, buffered, path = short[3]
                    self.assertEqual(number, ["Number", 54])
                    self.assertEqual(buffered, ["Buffered", job, []] if job else [])
                    self.assertEqual(path, [*events, ["Ask", writer, 21400]])
                    self.assertEqual(short[4], source)

                    # Undo this Step privately. A seventh field marks
                    # a previous Pause and must survive the replay.
                    facts, marker, trail = local[0], local[6], local[7]
                    before = ["State", ["Turn", ["Think"]], ["At", facts[4][1]], facts[3], ["Ready"]]
                    if job:
                        trail = [trail[0], trail[1][:2], []]
                    else:
                        marker = marker[:2]
                        if trail and len(trail[2]) == 6:
                            trail = [trail[0], trail[1], []]
                    copy = [before, *local[1:6], marker, trail, *local[8:]]
                    flat = model_flat.pack(before)
                    rule, = (r for arm in arms if (r := emitted(arm.strip(), "agent", flat, ["Step"])))
                    self.assertEqual(rule, ["Ask", model_flat.pack(facts), ["AskModel", number, flat[3][1]], []])
                    updated = tracker.run("trackFollowing", model_flat.pack(trail), "Ask", writer, 21400, [], rule[1])
                    self.assertEqual(updated, model_flat.pack(local[7]))
                    self.assertEqual(copy, state)
                    self.assertEqual(self.view(copy, ["RouteSend53"], 21400), view)
                    if trail and trail[2] and trail[2][1] == "send47":
                        wrong = deepcopy(local)
                        wrong[7][2][1] = "send45"
                        self.assertEqual(self.view(wrong, ["RouteLocal"], 21400), short)
                        changed = [*copy[:7], wrong[7], *copy[8:]]
                        self.assertEqual(self.view(changed, ["RouteSend53"], 21400), [])
                        caught += 1
                self.assertEqual(pauses[0] == pauses[1], not job and not pause[2])
                erased += pauses[0] == pauses[1]
        self.assertEqual((caught, erased), (4, 16))
