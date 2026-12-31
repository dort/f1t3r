"""Lose the successor's client after saving its answer but before publication."""
import base64
from copy import deepcopy
from itertools import product
import json
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, model_body, model_clients, model_flat, model_past_worker as past,
               model_spend_recheck as controller, model_spend_supersede_worker as worker,
               test_model_spend_supersede as original)
from .activation_race import READERS
from .model_repair_race import CAPACITY
from .test_activation_race import RUN, URI
from .test_model_past_repair import issue
from .test_model_return import EXPIRED, PENDING, broken_relay_evidence
from .test_model_spend_page_race import FULL, STOP
from .test_model_spend_return import decode, fresh_recovery


class Reads(original.Reads):
    model = controller.MODEL


def saved(grant):
    term = past.command_term(RUN, URI, grant.successor)
    prepared = encode(dict(signer=grant.before["client"], deploy="note38", term=term)).decode()
    return dict(capacity=CAPACITY, uri=URI, prepared=prepared, records=grant.logs[1], submission={"ready": "note38"})


def evidence(grant, data, reads, proof):
    """Use the actual open Ask, both observations, live request and independent arrival."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def snapshot(view):
        return atom([*view[1:6], view[7]])

    opened = grant.live.views[1][0]
    release = reads.views[0][0]
    _, pin, count, _, record, decision, _, phase = release
    _, (_, frozen, _, _), _, (_, (event, used, _, (old, first), _)) = record
    _, _, (_, _, (_, store, _, _)) = frozen
    kind, step, (_, _, (client, start, _), recipe), (source, spent, cap, _, _) = phase
    last = reads.views[-1]
    current, ask_again, (_, _, (_, won_again, _), _), _ = last[7]
    before, after = proof["first"], proof["second"]
    meta = json.loads(grant.request["payload"])["metadata"]
    row, = data["records"]
    copy, (action, (_, n), account, ask, version, won, _, body) = decode(data["prepared"])
    facts = [
        ("Open", atom(opened[1]), atom(opened[5]), atom(opened[7][1])),
        ("Released", str(count), atom(pin), atom(decision), atom(event), atom(old), atom(first), str(used)),
        ("First", str(before["number"]), atom(before["context"][2][1]), *map(atom, before["key"]),
         atom(proof["target"]), atom(proof["decision"])),
        (kind, atom(source), atom(step), atom(start), str(spent), str(cap), client, atom([store[1], recipe]),
         snapshot(release)),
        ("Recheck", str(last[2]), atom(last[1]), atom(last[5]), current, atom(ask_again), atom(won_again),
         snapshot(last)),
        ("Request", str(model_flat.pack(meta["number"])[1]), atom(grant.request["request_id"]),
         atom(meta["start"]), meta["assignment"][2][0], atom(grant.request["payload"].hex())),
        ("Rebuilt", str(after["number"]), *map(atom, after["key"]), after["client"],
         atom(after["request_body"]), after["status"]),
        ("Handler", str(len(data["records"])), atom(row["request_deploy_id"]),
         atom(base64.b64decode(row["body"]).hex()), str(row["status"]),
         atom(base64.b64decode(row["response_body"]).hex())),
        (action, str(n), atom(account), atom(ask), atom(version), atom(won), copy["signer"],
         atom(model_body.response_bytes(body).hex()), atom(copy["deploy"])),
        ("Publication", atom(data["submission"]["ready"]), "Ready"),
    ]
    yield facts, ("Relay", atom(copy["deploy"]))
    yield from broken_relay_evidence(facts)
    for status in (PENDING, EXPIRED):
        yield [*facts[:-1], ("Publication", atom(copy["deploy"]), status)], None


class RecheckTests(original.SupersedeFixture):
    model = controller.MODEL
    reads = Reads

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.grant = cls().granted(cls.sample)
        cls.data = saved(cls.grant)

    def test_fresh_worker_recovers_exact_successor_and_only_one_note_survives(self):
        cases = []
        for race, mode, style in product(((FULL, True), (FULL, False), (STOP, False)),
                                         ("Augment", "Replace"), (0, 1)):
            with self.subTest(race=race, mode=mode, style=style):
                sample = self.prefix.interrupt(*race, style, mode)
                grant = self.granted(sample, style=1 - style)
                data = saved(grant)
                reads, proof = fresh_recovery(grant.won, data, pages=Reads, recover=worker.saved_return, height=21100)
                self.assertEqual((len(reads.commands), reads.commands[0], reads.commands[-1]),
                                 (16, ["SpendInterrupted"], ["SpendRecheck"]))
                control = Reads(grant.won, 21115)
                control([("runner", ["SpendInterrupted"])])
                self.assertEqual(reads.views[-1], control.views[0][0])
                first, second = proof["first"], proof["second"]
                self.assertEqual((first["provider"], second["provider"]), (None, 200))
                self.assertNotIn("relay", first)
                self.assertEqual(second["request_body"], grant.request["payload"].hex())
                self.assertEqual(second["return_target"], [16, "wake38", "s38"])
                self.assertEqual((second["checked_at"], second["relay"]), (21115, data["prepared"]))
                cases.extend(evidence(grant, data, reads, proof))
                copy, answer = decode(second["relay"])
                self.assertEqual(answer, grant.successor)
                self.apply(grant.won, first["client"], answer, "peer", 21116, "Ignored")
                client = copy["signer"]
                report = ["ReportModel", *answer[1:6], ["NoReply"]]
                for winner, loser in ((copy["deploy"], "other"), ("other", copy["deploy"])):
                    noted = self.apply(grant.won, client, answer, winner, 21117, "Note")
                    self.apply(noted, client, answer, loser, 21118, "Ignored")
                    self.apply(noted, client, report, "lost38", 21119, "Ignored")
                    self.check_rules(sample[0], grant.won, answer, noted)
                    self.assertEqual(noted[2][1][6], winner)
                held = self.apply(grant.won, client, report, "lost38", 21117, "ModelReported")
                late = self.apply(held, client, answer, copy["deploy"], 21118, "LateAnswer")
                self.apply(late, client, answer, "other", 21119, "Ignored")
                self.assertEqual(late[:2], grant.won[:2])
                observed = worker.interrupted(RUN, Reads(late, 21120), [], capacity=CAPACITY)
                self.assertEqual(observed["second"]["late"], [copy["deploy"], 21118, answer[-1]])
                self.assertEqual(tuple(map(len, grant.logs)), (1, 1))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_recheck.mm2", cases)
            self.assertEqual(counts, dict(Relay=12, withheld=828))

    def test_between_each_two_reads_only_the_predecessor_can_arrive_without_stopping_relay(self):
        grant = self.grant
        copy, first = decode(self.sample[1]["prepared"])
        second = grant.successor
        client = grant.before["client"]
        report = ["ReportModel", *second[1:6], ["NoReply"]]
        for cut, (role, command, writer, expected) in product(range(1, 16), (
            (copy["signer"], first, copy["deploy"], "LateAnswer"),
            (client, second, "other", "Note"),
            (client, report, "no-reply", "ModelReported"),
        )):
            reads = Reads(grant.won, 21100)

            def advance(commands):
                if len(reads.commands) == cut:
                    reads.state = self.apply(grant.won, role, command, writer, 21100 + cut, expected)
                return reads(commands)

            with self.subTest(cut=cut, expected=expected):
                if expected == "LateAnswer":
                    result = worker.saved_return(RUN, advance, [], **self.data)
                    self.assertEqual(result["first"]["late"], [])
                    self.assertEqual(reads.views[-1][6], [writer, 21100 + cut, first[-1]])
                    self.assertEqual(result["second"]["relay"], self.data["prepared"])
                else:
                    with self.assertRaisesRegex(ValueError, "missing SpendRecheck"):
                        worker.saved_return(RUN, advance, [], **self.data)
                    self.assertEqual(reads.views[-1], [])
                self.assertEqual((len(reads.commands), reads.commands[-1]), (16, ["SpendRecheck"]))

    def test_exchange_and_publication_must_belong_to_the_exact_second_return(self):
        def recover(**changes):
            reads = Reads(self.grant.won, 21100)
            result = worker.saved_return(RUN, reads, [], **dict(self.data, **changes))
            self.assertEqual(len(reads.commands), 15)
            self.assertFalse({"relay", "command", "checked_at"} & result["second"].keys())
            return result["second"]

        for missing in (dict(records=[]), dict(records=None), dict(prepared=None, submission=None),
                        dict(submission=None)):
            self.assertEqual(recover(**missing)["status"], "Unreported")
        for state in (PENDING, EXPIRED):
            status = dict(deploy="note38", state=state)
            proof = recover(submission=dict(deploy="note38", views=dict.fromkeys(READERS, status)))
            self.assertEqual(proof["submission"], status)
        copy, answer = decode(self.data["prepared"])
        other = [*answer[:-1], model_body.reports("s38")[1]]
        row, = self.data["records"]
        for changes in (
            dict(records=self.grant.logs[0]), dict(records=[row, row]), dict(records=[dict(row, status=402)]),
            dict(records=[dict(row, attempt="38")]), dict(records=[dict(row, body="")]),
            dict(records=[dict(row, response_body="")]), dict(prepared=None),
            dict(submission={"ready": "release37"}), dict(prepared=self.sample[1]["prepared"]),
            dict(prepared=encode(dict(copy, signer=decode(self.sample[1]["prepared"])[0]["signer"])).decode()),
            dict(prepared=encode(dict(copy, term=past.command_term(RUN, URI, other))).decode()),
            dict(prepared=self.data["prepared"] + " "),
        ):
            with self.assertRaises(ValueError):
                recover(**changes)
        for reused in ("release37", "lost", "wake38", "s38", "peek-21100", "peek-21109", "peek-21115"):
            with self.subTest(reused=reused), self.assertRaisesRegex(ValueError, "reused|repeated"):
                recover(prepared=encode(dict(copy, deploy=reused)).decode(), submission={"ready": reused})

    def test_the_final_release_must_match_the_first_and_be_a_distinct_read(self):
        copy, first = decode(self.sample[1]["prepared"])
        late = self.apply(self.grant.won, copy["signer"], first, copy["deploy"], 21069, "LateAnswer")
        proof = worker.saved_return(RUN, Reads(late, 21100), [], **self.data)
        self.assertEqual(proof["first"]["late"], [copy["deploy"], 21069, first[-1]])
        for path, wrong in (
            ((0,), 21100), ((1, 0), 14), ((2,), 16), ((3, 1), "s38"), ((4, 1, 2), "wrong"),
            ((5, 0), "other"), ((5, 2, 6), "other"), ((7, 0), "Reported"), ((7, 1), "wake37"),
            ((7, 2, 2, 0), copy["signer"]), ((7, 2, 2, 2), 21056), ((7, 3, 1), True),
            ((7, 3, 3, 1), "different"), ((6,), ["other", 21099, first[-1]]),
            ((6,), ["other", 21105, self.grant.successor[-1]]), ((6,), ["note38", 21105, first[-1]]),
            ((6,), ["peek-21115", 21105, first[-1]]), ((6,), []),
        ):
            def edit(command, reply):
                if command == ["SpendRecheck"]:
                    node = reply["details"][1]
                    for index in path[:-1]:
                        node = node[index]
                    node[path[-1]] = wrong

            with self.subTest(path=path, wrong=wrong), self.assertRaises(ValueError):
                worker.saved_return(RUN, Reads(late if wrong == [] else self.grant.won, 21100, edit), [], **self.data)

        reads = Reads(self.grant.won, 21100)

        def replay(commands):
            (reply, ref), = reads(commands)
            if commands[0][1] == ["SpendRecheck"]:
                ref = reply["details"][0] = "peek-21101"
            return [(reply, ref)]

        with self.assertRaisesRegex(ValueError, "reused final reader"):
            worker.saved_return(RUN, replay, [], **self.data)

    def test_only_a_live_second_grant_needs_the_private_head_and_no_older_delivery(self):
        def peek(state, role="runner"):
            return issue(self.model, state, role, ["SpendRecheck"], "read", 21100)

        grant = self.grant
        for role in set(model_clients.KEYS) - {"runner"}:
            self.assertEqual(peek(grant.won, role), ("Ignored", grant.won, ["Quiet"], []))
        client = grant.before["client"]
        report = ["ReportModel", *grant.successor[1:6], ["NoReply"]]
        held = self.apply(grant.won, client, report, "held", 21059, "ModelReported")
        noted = self.apply(grant.won, client, grant.successor, "other", 21059, "Note")
        for state in (self.sample[0].state, grant.held, grant.awake, held, noted):
            self.assertEqual(peek(state), ("SpendRecheck", state, ["Quiet"], ["read", []]))
            with self.assertRaises(ValueError):
                worker.saved_return(RUN, Reads(state, 21100), [], **self.data)

        original = peek(grant.won)[3]
        self.assertTrue(original[1])
        # The final comparison only follows the current release. The initial
        # walk still needs the older Note, its sealed grant and confirmation.
        note = grant.won[5][14][2][4][6]
        send = grant.won[5]["sends"][14][1][1]
        for path in ((5, 14), (5, "sends", 14), (8, (note, send))):
            short = deepcopy(grant.won)
            table = short
            for key in path[:-1]:
                table = table[key]
            del table[path[-1]]
            self.assertEqual(peek(short)[3], original)
            self.assertIsNone(issue(self.model, short, "runner", ["SpendInterrupted"], "read", 21100))
        short = deepcopy(grant.won)
        del short[5][15]
        self.assertIsNone(peek(short))
        short[3].clear()
        self.assertIsNone(peek(short))
        for path, wrong in (
            ((3,), {}), ((4, 2), {}), ((4, 3, 0), "another"), ((4, 3, 1), 1),
            ((4, 3, 3, 1), "other"), ((4, 3, 4), [1]), ((5, 15, 2, 1, 1), "other"),
        ):
            changed = deepcopy(grant.won)
            node = changed
            for index in path[:-1]:
                node = node[index]
            node[path[-1]] = wrong
            with self.subTest(path=path):
                self.assertEqual(peek(changed)[3], ["read", []])

    def test_rendered_peek_checks_both_the_adoption_and_the_actual_head(self):
        source = self.model.install(RUN, model_clients.KEYS, preferred="clientA")
        check_replies.check(source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for name, old, new in (
            ("entry", 'actor == "runner"', 'actor == "helper"'),
            ("entry", "journal <<- cell", "journal <- cell"),
            ("entry", "index <<- archive", "index <- archive"),
            ("entry", "index, height, *result", "index, 0, *result"),
            ("entry", '"kind": "SpendRecheck"', '"kind": "SpendInterrupted"'),
            ("spendRecheck", "event, 2, 2", "event, 1, 2"),
            ("spendRecheck", "grant == [step, start]", "true"),
            ("spendRecheck", "old != step", "true"),
            ("spendRecheck", "first != start", "true"),
            ("spendRecheck", "journal.nth(0)", "journal.nth(2)"),
            ("spendRecheck", "[count, old, first]", "[count, step, start]"),
            ("spendRecheck", "origin == base", "true"),
            ("spendRecheck", "out!(release)", "out!(opened)"),
        ):
            offset = source.index('["SpendRecheck"]') if name == "entry" else source.index("contract spendRecheck(")
            changed = source[:offset] + source[offset:].replace(old, new, 1)
            self.assertNotEqual(source, changed)
            with self.subTest(name=name, old=old), self.assertRaisesRegex(ValueError, f"Spend guard in {name}"):
                check_replies.check(changed)
