"""Lose 37 after acceptance, supersede it and recover both attempts after rollback."""
import base64
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, helpers, model_body, model_clients, model_encoding_worker, model_flat,
               model_repair_race, model_spend_audit as audit, model_spend_page as page, model_spend_page_race as race,
               model_spend_supersede as controller, model_spend_supersede_worker as worker,
               model_window, test_model_spend_return as returns)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_gslt import emitted
from .test_model_past_repair import issue
from .test_model_past_worker import linked
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_page import Pages
from .test_model_spend_page_race import FULL, STOP
from .test_query_start import CHECKOUT


class Reads(Pages):
    model = controller.MODEL


def observation(state, client, writer, height):
    kind, same, effect, details = issue(controller.MODEL, state, client, ["QueryAttempt"], writer, height)
    assert same == state and kind == "QueryAttempt"
    reply = model_flat.pack(dict(run=RUN, kind=kind, effect=effect, details=details))
    return dict(run=RUN, client=client, read=writer, records=[], receipt=reply)


def evidence(logs, live, reads, proof, restored):
    """Use the two distinct handler records, live release, archived copies and rollback."""
    symbols = {}

    def atom(term):
        return symbols.setdefault(encode(term), f"x{len(symbols)}")

    def arrival(tag, rows):
        row, = rows
        return (tag, str(len(rows)), atom(row["request_deploy_id"]), atom(base64.b64decode(row["body"]).hex()),
                str(row["status"]), atom(base64.b64decode(row["response_body"]).hex()))

    live_release, live_pair = live.views[1]
    release, pair = reads.views[1]
    _, target, count, previous, report, decision, (writer, _, body), _ = release
    step, (_, (_, _, (_, (_, n), (_, store, _, _))), lost, _), _, (_, debit) = report
    _, _, _, link, (ask, record, _, (response, spent)) = reads.views[0]
    first, second = proof["first"], proof["second"]
    facts = [
        ("Open", atom(live_release[1]), atom(live_release[5]), atom(live_release[7][1]),
         atom(live_pair[1]), atom(live_pair[5])),
        ("Previous", atom(pair[1]), atom(pair[5]), atom(pair[7][3][3])),
        ("Released", str(n), atom(target), atom(previous), atom(decision), atom(step), atom(lost),
         atom(debit[3]), atom(store[1]), atom(store[3]), atom(writer), atom(model_body.response_bytes(body).hex())),
        ("Successor", str(count), atom([count - 1, *link]), atom(ask), atom(record[4][5]), atom(record[4][6]),
         str(spent[1]), atom(spent[3]), atom(model_body.response_bytes(response).hex())),
        ("Restored", str(restored[1][0]), atom(restored[1][2])),
        ("First", str(first["number"]), atom(first["key"][0]), atom(first["key"]), atom(first["report"][0]),
         atom(first["late"][0]), atom(first["request_body"]), atom(proof["repair"])),
        ("Second", str(second["number"]), atom(second["key"][0]), atom(second["key"]), atom(second["note"]),
         atom(second["request_body"]), atom(second["client_response"]["body"]), atom(proof["decision"])),
        arrival("Original", logs[0]), arrival("Following", logs[1]),
    ]
    yield facts, ("Recovered", atom(writer), atom(record[4][6]))
    yield from broken_relay_evidence(facts)


class SupersedeFixture(unittest.TestCase):
    model = controller.MODEL
    reads = Reads

    @classmethod
    def setUpClass(cls):
        cls.enterClassContext(patch.object(model_window, "repaired", return_value=model_window.repaired(RUN)))
        cls.enterClassContext(patch.object(race, "MODEL", cls.model))
        cls.prefix = returns.ReturnTests()
        cls.sample = cls.prefix.interrupt()

    def apply(self, state, role, command, writer, at, expected):
        kind, after, effect, details = issue(self.model, state, role, command, writer, at)
        self.assertEqual(kind, expected, writer)
        if expected == "Ignored":
            self.assertEqual((after, effect, details), (state, ["Quiet"], []))
        elif expected == "LateAnswer":
            self.assertEqual((effect, details), (["Quiet"], [writer, at, command[-1]]))
        return after

    def granted(self, sample, cut=None, style=0, *, accept=True):
        host, data = sample
        copy, answer = returns.decode(data["prepared"])
        client, writer = copy["signer"], copy["deploy"]
        peer = B if client == A else A
        _, n, event, step, version, first, *_ = answer
        report = ["ReportModel", *answer[1:6], ["NoReply"]]
        held = self.apply(host.state, client, report, "lost", 21021, "ModelReported")
        owner = ["SupersedeModel", n, event, step, version[0], first, "lost", "owner"]
        wake = ["ResumeModel", event, step, first, "lost", "release37"]

        def delayed(state, point, at):
            if point != cut:
                return state
            self.apply(state, peer, answer, "peer", at, "Ignored")
            late = self.apply(state, client, answer, writer, at, "LateAnswer")
            self.assertEqual((late[:2], late[3], late[5:]), (state[:2], state[3], state[5:]))
            self.assertEqual((late[4][:2], late[4][3]), (state[4][:2], state[4][3]))
            self.apply(late, client, answer, "duplicate", at + 1, "Ignored")
            return late

        # A change or a stale release during the hold cannot enable another spend.
        self.apply(held, "owner", ["Rollback", version[0]], "early", 21022, "Ignored")
        self.apply(held, "owner", [*owner[:5], held[5][13][0][1], *owner[6:]], "stale", 21023, "Ignored")
        self.apply(held, "agent", wake, "early-wake", 21024, "Ignored")
        released = self.apply(delayed(held, 0, 21025), "owner", owner, "release37", 21027, "Superseded")
        awake = self.apply(delayed(released, 1, 21028), "agent", wake, "wake38", 21030, "Ask")
        awake = delayed(awake, 2, 21031)
        self.assertEqual(awake[4][3], [event, 1, 2, [step, first], []])
        before = observation(awake, peer, "before", 21035)
        live = self.reads(awake, 21036)
        with closing(worker.live_start(before, live, capacity=CAPACITY)) as session:
            command = next(session)
            self.assertEqual(command, start(awake))
            self.assertEqual(len(live.commands), 16)
            self.assertEqual(live.commands[:2], [["ModelHistory", []], ["SpendPrior", [15, step, first]]])
            self.assertTrue(all(c[:2] == ["SpendPage", command[1:]] for c in live.commands[2:]))
            kind, won, effect, details = issue(self.model, awake, peer, command, "s38", 21055)
            self.assertEqual(kind, "ModelStarted")
            self.assertEqual(won[4][3], [event, 2, 2, ["wake38", "s38"], []])
            verdict = model_flat.pack(dict(run=RUN, kind=kind, state=won[:3], effect=effect, details=details))
            won = delayed(won, 3, 21056)
            after = observation(won, peer, "confirm", 21058)
            request = session.send(("s38", verdict, after))
            ref, at, opened = after["receipt"]["details"]
            fields, _, (tag, number, _) = opened
            full, _ = model_repair_race.Script(RUN, won, None).warm(RUN, ref, at, opened)
            expected = model_encoding_worker.reconstruct(RUN, linked([tag, number, full]), fields[:3], fields[3])
            self.assertEqual(request, expected)
            grant = SimpleNamespace(held=held, awake=awake, before=before, live=live, won=won, request=request,
                                    delayed=delayed, logs=(data["records"], []), successor=None)
            handler = helpers.provider_handler(CHECKOUT)
            if not accept:
                self.assertEqual(handler.served, 0)
                return grant
            with TemporaryDirectory() as directory:
                log = Path(directory) / "second"
                body = model_body.response_bytes(model_body.reports("s38")[style])
                grant.successor = session.send(helpers.exchange_bytes(handler, log, **request, response_body=body))
                grant.logs = data["records"], helpers.read(log)
            self.assertEqual((handler.served, *map(len, grant.logs)), (1, 1, 1))
            return grant

    def path(self, sample, cut=None, style=0):
        grant = self.granted(sample, cut, style)
        host, data = sample
        copy, answer = returns.decode(data["prepared"])
        client, version, peer = copy["signer"], answer[4], grant.before["client"]
        won, successor, delayed = grant.won, grant.successor, grant.delayed
        noted = self.apply(won, peer, successor, "note38", 21059, "Note")
        self.apply(noted, peer, successor, "duplicate38", 21060, "Ignored")
        self.check_rules(host, won, successor, noted)
        paused = self.prefix.pause(delayed(noted, 4, 21061), 21100)
        restored = self.apply(delayed(paused, 5, 21110), "owner", ["Rollback", version[0]], "restored", 21200,
                              "Restored")
        final = delayed(restored, 6, 21201)
        self.apply(final, client, start(grant.awake), "old-start", 21204, "Ignored")
        self.apply(final, peer, successor, "old-note", 21205, "Ignored")
        return grant.held, grant.awake, grant.before, grant.live, grant.logs, final

    def check_rules(self, host, won, successor, noted):
        arms = host.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()

        def reduce(before, signal):
            match, = (result for arm in arms if (result := emitted(arm.strip(), "helper", before, signal)))
            return match[1]

        value = ["Ids", ["A", "D"] if won[1][2][3] == "Augment" else ["A", "C", "D"]]
        call = reduce(model_flat.pack(won[0]), ["Answer", successor[1], successor[6]])
        expected = reduce(call, ["Result", successor[1], "open_tasks", value])
        self.assertEqual(model_flat.pack(noted[0]), expected)
        self.assertEqual(noted[0][3][1], ["Add", ["Did", "open_tasks", value], host.state[0][3][1]])


class SupersedeTests(SupersedeFixture):
    def test_original_answer_across_release_successor_and_rollback(self):
        cases = []
        for race_order, mode, style in product(((FULL, True), (FULL, False), (STOP, False)),
                                               ("Augment", "Replace"), (0, 1)):
            sample = self.prefix.interrupt(*race_order, style, mode)
            copy, answer = returns.decode(sample[1]["prepared"])
            for cut in range(7):
                with self.subTest(order=race_order, mode=mode, style=style, cut=cut):
                    _, _, _, live, logs, final = self.path(sample, cut, 1 - style)
                    reads = Reads(final, 21300)
                    result = worker.recover(RUN, reads, [], capacity=CAPACITY)
                    first, second = result["first"], result["second"]
                    self.assertEqual(len(reads.commands), 16)
                    self.assertEqual(reads.commands[:2], live.commands[:2])
                    self.assertEqual(result["target"], [15, *first["key"]])
                    self.assertEqual(result["decision"], live.views[1][0][5])
                    self.assertEqual((first["late"][0], first["late"][2]), (copy["deploy"], answer[-1]))
                    self.assertEqual((first["client"], second["client"]), (copy["signer"], B if copy["signer"] == A else A))
                    self.assertEqual((second["key"], second["note"]), (["wake38", "s38"], "note38"))
                    self.assertEqual(result["repair"], answer[4][0])
                    self.assertNotEqual(final[1][1], result["repair"])
                    self.assertEqual(second["context"][3], first["context"][3])
                    self.assertEqual(second["value"], model_flat.pack(final[-1][14])[1][2][-1])
                    for proof, (row,) in zip((first, second), logs, strict=True):
                        self.assertIsNone(proof["provider"])
                        self.assertTrue({"command", "relay", "offer"}.isdisjoint(proof))
                        self.assertEqual(proof["request_body"], base64.b64decode(row["body"]).hex())
                    self.assertEqual(second["client_response"]["body"], base64.b64decode(logs[1][0]["response_body"]).hex())
                    cases.extend(evidence(logs, live, reads, result, final))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_supersede.mm2", cases)
            self.assertEqual(counts, dict(Recovered=84, withheld=5208))

    def test_restart_and_a_changed_decision_during_the_hold_cannot_grant_the_peer(self):
        host, data = self.sample
        copy, answer = returns.decode(data["prepared"])
        report = ["ReportModel", *answer[1:6], ["NoReply"]]
        held = self.apply(host.state, copy["signer"], report, "lost", 21021, "ModelReported")
        ticket, check, _, mode, _ = held[1][2]
        other = "Augment" if mode == "Replace" else "Replace"
        self.apply(held, "owner", ["Decide", ticket, check, other], "switch", 21022, "Ignored")
        self.apply(held, "owner", ["Rollback", held[1][1]], "early", 21023, "Ignored")
        for role in (A, B):
            self.apply(held, role, ["StartModel", *answer[1:5]], "repeat", 21024, "Ignored")
        found = audit.recover(RUN, Reads(held, 21025), [], capacity=CAPACITY)
        self.assertEqual(found["status"], "Held")
        self.assertEqual(found["request_body"], base64.b64decode(data["records"][0]["body"]).hex())
        self.assertEqual((found["spent"], found["late"], found["provider"]), (1, [], None))
        self.assertTrue({"command", "relay", "offer"}.isdisjoint(found))
        with self.assertRaises(ValueError):
            worker.recover(RUN, Reads(held, 21100), [], capacity=CAPACITY)

    def test_rival_wins_at_each_read_or_after_the_walk(self):
        _, awake, before, live, *_ = self.path(self.sample)
        client = before["client"]
        rival = A if client == B else B
        command = start(awake)
        for cut in range(len(live.commands) + 1):
            reads = Reads(awake, 21036)

            def advance(commands):
                if len(reads.commands) == cut:
                    reads.state = self.apply(awake, rival, command, "rival", 21036 + cut, "ModelStarted")
                return reads(commands)

            with self.subTest(cut=cut), closing(worker.live_start(before, advance, capacity=CAPACITY)) as session:
                if cut < 2:
                    with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                        next(session)
                    self.assertEqual(len(reads.commands), 2)
                elif cut < len(live.commands):
                    with self.assertRaises(page.EmptyPage):
                        next(session)
                    self.assertEqual(len(reads.commands), cut + 1)
                else:
                    self.assertEqual(next(session), command)
                    claimed = self.apply(awake, rival, command, "rival", 21052, "ModelStarted")
                    kind, same, effect, details = issue(controller.MODEL, claimed, client, command, "loser", 21053)
                    self.assertEqual((kind, same), ("Ignored", claimed))
                    verdict = model_flat.pack(dict(run=RUN, kind=kind, state=same[:3], effect=effect, details=details))
                    with self.assertRaises(ValueError):
                        session.send(("loser", verdict, observation(claimed, client, "check", 21054)))

    def test_late_answer_during_recovery_is_observed_on_the_joint_read(self):
        *_, rolled = self.path(self.sample)
        copy, answer = returns.decode(self.sample[1]["prepared"])
        original = worker.recover(RUN, Reads(rolled, 21300), [], capacity=CAPACITY)
        self.assertEqual(original["first"]["late"], [])
        for cut in range(1, 16):
            reads = Reads(rolled, 21300)
            late = self.apply(rolled, copy["signer"], answer, copy["deploy"], 21300 + cut, "LateAnswer")

            def advance(commands):
                if len(reads.commands) == cut:
                    reads.state = late
                return reads(commands)

            with self.subTest(cut=cut):
                result = worker.recover(RUN, advance, [], capacity=CAPACITY)
                self.assertIs(reads.state, late)
                self.assertEqual(result["observed"], 21301)
                fresh = worker.recover(RUN, Reads(late, 21400), [], capacity=CAPACITY)
                self.assertEqual(fresh["first"]["late"], [copy["deploy"], 21300 + cut, answer[-1]])
                self.assertEqual(result, dict(fresh, observed=21301) if cut == 1 else original)

    def test_wrong_links_or_writers_never_reconstruct_either_attempt(self):
        _, awake, before, live, _, final = self.path(self.sample, 6)
        pin = live.commands[1][1]
        prior = live.views[1][1]
        for path, wrong in (
            ((0, 0), 1), ((0, 1), prior[1]), ((0, 2), 14), ((0, 3, 1), pin[2]),
            ((0, 4, 1, 2), "changed"), ((0, 4, 3, 1, 1), True), ((0, 5), prior[5]),
            ((0, 5, 2, 5), prior[1][2]), ((0, 5, 2, 6), "wrong-report"),
            ((1, 0), 2), ((1, 2), 17), ((1, 1), pin), ((1, 7, 3, 3, 1), pin[2]),
            ((1, 7, 9, 3), "owner38"), ((1, 7, 4, 7), ["Ids", []]),
        ):
            def change(command, reply):
                if command[0] == "SpendPrior":
                    term = reply["details"][1]
                    for index in path[:-1]:
                        term = term[index]
                    term[path[-1]] = wrong

            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    next(worker.live_start(before, Reads(awake, 21036, change), capacity=CAPACITY))
                with self.assertRaises(ValueError):
                    worker.recover(RUN, Reads(final, 21300, change), [], capacity=CAPACITY)

        for index, path, wrong in (
            (0, (2,), 15), (0, (3, 0), "wake38"), (0, (4, 1, 3, 1, 1), "restored"),
            (0, (4, 1, 4, 6), "lost"), (0, (4, 1, 5), ["other"]), (0, (4, 2, 2), 21301),
            (0, (4, 3, 0, 3), pin[2]), (0, (4, 3, 1, 1), 1),
            (1, (0, 6, 0), "note38"), (1, (0, 6, 1), 21020), (1, (0, 6, 2, 3), "s38"),
            (1, (0, 7), ["Released"]), (2, (1, 1, 2, 3), "wrong-owner"),
        ):
            def corrupt(command, reply):
                if reply["height"] == 21300 + index:
                    term = reply["details"][1]
                    for field in path[:-1]:
                        term = term[field]
                    term[path[-1]] = wrong

            with self.subTest(index=index, path=path), self.assertRaises(ValueError):
                worker.recover(RUN, Reads(final, 21300, corrupt), [], capacity=CAPACITY)
        with self.assertRaisesRegex(ValueError, "capacity"):
            worker.recover(RUN, Reads(final, 21300), [], capacity=64)

    def test_only_the_runner_can_follow_a_released_report(self):
        held, awake, before, live, _, final = self.path(self.sample, 6)
        command = live.commands[1]
        _, (pos, step, first) = command

        def peek(state, signal=command, role="runner"):
            return issue(controller.MODEL, state, role, signal, "read", 21300)

        self.assertEqual(peek(held), ("SpendPrior", held, ["Quiet"], ["read", []]))
        for role in set(model_clients.KEYS) - {"runner"}:
            self.assertEqual(peek(final, role=role), ("Ignored", final, ["Quiet"], []))
        for key in ([pos - 1, step, first], [pos, "wake38", first], [pos, step, "s38"], [16, "wake38", "s38"]):
            self.assertEqual(peek(final, ["SpendPrior", key])[3], ["read", []])
        previous = final[5][14]
        note, send = previous[2][4][6], final[5]["sends"][14][1][1]
        for path in ((5, 15), (5, 14), (5, 13), (5, "sends", 15), (5, "sends", 14),
                     (5, "sends", 13), (8, (note, send))):
            missing = deepcopy(final)
            store = missing
            for key in path[:-1]:
                store = store[key]
            del store[path[-1]]
            self.assertIsNone(peek(missing))
        damaged = deepcopy(final)
        damaged[4][2][first] = damaged[4][2][live.views[1][1][1][2]]
        self.assertEqual(peek(damaged)[3], ["read", []])
        # The measured installation still sees the open Ask. Its reply
        # identifies that Ask but carries no historical page.
        old = Pages(awake, 21036)
        if "index.nth(0) - page, job" in self.sample[0].source:
            with self.assertRaisesRegex(ValueError, "missing page for the open Ask"):
                next(page.live_start(before, old, capacity=CAPACITY, fresh=False))
            self.assertEqual(len(old.commands), 3)
            self.assertEqual(old.views[-1], [["Number", 38], "wake38"])
        self.assertEqual(peek(final, ["ReleaseHistory", command[1], [16, "wake38", "s38"]])[3], ["read", []])

    def test_spend_prior_checks_the_rendered_route_and_both_lookups(self):
        source = controller.MODEL.install(RUN, model_clients.KEYS, preferred=A)
        check_replies.check(source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for name, old, new in (
            ("entry", 'actor == "runner"', 'actor == "owner"'),
            ("entry", "journal <<- cell", "journal <- cell"),
            ("entry", "index, target, height", "index, [], height"),
            ("entry", '"kind": "SpendPrior"', '"kind": "ModelHistory"'),
            ("spendPrior", "index, target", "index, []"),
            ("spendPrior", "lost < called", "called < lost"),
            ("spendPrior", "position - 1", "position - 2"),
            ("spendPrior", "step, start, called", "start, step, called"),
            ("spendPrior", "start, called,", "start, height,"),
            ("spendPrior", "old == (position - 2)", "true"),
            ("spendPrior", "key == [step, start]", "true"),
            ("spendPrior", "[release, pair]", "[pair, release]"),
        ):
            offset = source.index('["SpendPrior", target]') if name == "entry" else source.index("contract spendPrior(")
            changed = source[:offset] + source[offset:].replace(old, new, 1)
            self.assertNotEqual(changed, source)
            with self.subTest(old=old), self.assertRaisesRegex(ValueError, f"Spend guard in {name}"):
                check_replies.check(changed)
