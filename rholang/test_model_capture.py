"""Read the saved prefix from an empty directory. Only the winner supplies the suffix."""
import base64
from copy import deepcopy
from itertools import permutations, product
import json
import os
from pathlib import Path
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, helpers, model_body, model_capture_worker as worker, model_clients,
               model_counted, model_delayed_answer_worker as prior, model_flat, model_outage)
from .model_capture import Capture, pieces
from .test_model_handover import CUTOFF
from .test_model_reopen import ReleaseScenario
from .test_model_return import START, URI, broken_relay_evidence
from .test_model_routes import A, B, Queue
from .test_query_start import fresh


class Partial(ReleaseScenario, unittest.TestCase):
    controller = Capture(A, CUTOFF)

    def read_prefix(self, state, old, at):
        live = dict(self.read_flat(state, old, "locate", at), client=old)
        start = fresh(live, worker.__name__)
        same, receipt = self.apply(state, old, ["ModelCapture", start], "recover", at + 1)
        self.assertEqual(same, state)
        return dict(live=live, capture=receipt, read="recover")

    def interrupt(self, old=A, peer=B, compact=False):
        claimed, answer, saved = self.stop(old, peer, compact=compact)
        begin, end = pieces(answer, "first-piece")
        self.refused(claimed, peer, end, 1037)
        partial = self.lose_receipt(claimed, peer, begin, "first-piece", 1038)
        self.assertEqual(partial[:4], claimed[:4])
        self.assertEqual(partial[4][:2], claimed[4][:2])
        self.assertEqual(partial[4][3], claimed[4][3])
        self.assertEqual(partial[5], claimed[5])
        return partial, answer, begin, end, saved["records"]

    def test_replacement_recovers_exact_prefix_without_either_client_directory(self):
        for (old, peer), compact in product(permutations((A, B)), (False, True)):
            state, answer, begin, end, rows = self.interrupt(old, peer, compact)
            payload = self.read_prefix(state, old, 1039)
            observed = fresh(payload, worker.__name__)
            self.assertEqual(observed["key"], answer[3:4] + answer[5:6])
            self.assertEqual((observed["writer"], observed["client"]), ("first-piece", peer))
            self.assertIsNone(observed["provider"])
            self.assertFalse({"command", "relay", "body", "tail"} & observed.keys())
            body = base64.b64decode(rows[1]["response_body"])
            prefix = bytes.fromhex(observed["prefix"])
            self.assertLess(len(prefix), len(body))
            self.assertEqual(prefix + bytes.fromhex(end[-1]), body)
            self.assertEqual(worker.recover(**payload, records=rows[1:]), dict(observed, provider=200))
            self.assertEqual(self.read_prefix(state, old, 100000)["capture"]["details"][-1][-1], begin)
            for who in (old, peer):
                self.refused(state, who, ["StartModel", *answer[1:5]], 1040)
                with self.assertRaises(ValueError):
                    next(model_flat.live_start(self.client_read(state, who, "restart", 1040)))
            self.assertEqual((self.handler.served, helpers.read(self.log)), (2, rows))

    def test_missing_swapped_or_relabelled_capture_is_not_evidence(self):
        claimed, answer, _ = self.stop()
        with self.assertRaisesRegex(ValueError, "missing first"):
            worker.recover(**self.read_prefix(claimed, A, 1039))
        partial, answer, _, _, rows = self.interrupt()
        payload = self.read_prefix(partial, A, 1039)
        for path, value in (((0,), "other"), ((1,), 1037), ((2,), START), ((3, 0), "locate"),
                            ((3, 1), 1020), ((3, 1), 1038.0), ((3, 2), A), ((3, 3, 1, 1), True),
                            ((3, 3, 4, 1), "Spaced1"), ((3, 3, 6, 3), START), ((3, 3, 6, 4), "ff")):
            changed = deepcopy(payload)
            item = changed["capture"]["details"]
            for index in path[:-1]:
                item = item[index]
            item[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                worker.recover(**changed)
        other = self.interrupt(compact=True)[-1]
        for log in (rows, rows[:1], other[1:]):
            with self.assertRaisesRegex(ValueError, "different peer exchange"):
                worker.recover(**payload, records=log)

    def test_no_splice_no_replacement_no_refusal_after_prefix(self):
        for compact in (False, True):
            claimed, answer, _ = self.stop(compact=compact)
            begin, end = pieces(answer, "first-piece")
            partial = self.lose_receipt(claimed, B, begin, "first-piece", 1038)
            other = [*answer[:-1], model_body.reports("last")[int(not compact)]]
            wrong, suffix = pieces(other, "first-piece")
            self.refused(claimed, B, begin, claimed[2][4][2] - 1)
            self.refused(partial, B, end, 1037)
            self.refused(partial, B, ["ReportModel", *answer[1:6], ["NoReply"]], 1037)
            for state, cmd in ((claimed, begin), (partial, end)):
                for role in model_clients.KEYS:
                    if role != B:
                        self.refused(state, role, cmd, 1039)
                for i in range(len(cmd)):
                    self.refused(state, B, [*cmd[:i], "other", *cmd[i+1:]], 1039)
            for i in range(len(begin[-1])):
                bad = [*begin[-1][:i], "other", *begin[-1][i+1:]]
                self.refused(claimed, B, [*begin[:-1], bad], 1039)
            for bad in (begin, wrong, suffix, answer, other, [*end[:-1], end[-1][:-2]],
                        [*end[:5], START, *end[6:]], ["ReportModel", *answer[1:6], model_outage.REFUSED]):
                self.refused(partial, B, bad, 1040)
            self.assertEqual(self.handler.served, 2)

    def test_two_starts_on_copies_of_one_question_can_have_identical_suffixes(self):
        def branch(old, peer, compact, start, writer):
            claimed, answer, saved = self.stop(old, peer, compact=compact, start=start)
            begin, end = pieces(answer, writer)
            partial = self.lose_receipt(claimed, peer, begin, writer, 1038)
            view = self.read_prefix(partial, old, 1039)
            return claimed, partial, begin, end, view, saved["records"][1:]

        for (old, peer), left, right in product(permutations((A, B)), (False, True), (False, True)):
            a = branch(old, peer, left, "grantA", "beginA")
            b = branch(old, peer, right, "grantB", "beginB")
            for (claimed, partial, begin, end, view, log), (_, _, other, tail, foreign, _) in permutations((a, b)):
                self.assertEqual(begin[1:5], other[1:5])
                self.assertNotEqual(begin[5], other[5])
                self.assertEqual(end[-1] == tail[-1], left == right)
                self.refused(claimed, peer, [*begin[:-1], other[-1]], 1041)
                for splice in (tail, [*end[:6], *tail[6:]], [*tail[:6], *end[6:]]):
                    self.refused(partial, peer, splice, 1041)
                with self.assertRaises(ValueError):
                    worker.recover(**dict(view, capture=foreign["capture"]))
                noted = self.lose_receipt(partial, peer, end, "done", 1042)
                proof = model_flat.recover(**self.history(noted, [], "final", 1043), records=log)
                self.assertEqual((proof["key"], proof["value"]), ([begin[3], begin[5]], ["Ids", ["A", "C"]]))

    def test_direct_finish_and_whole_answer_racing_first_piece(self):
        for (old, peer), compact in product(permutations((A, B)), (False, True)):
            claimed, answer, saved = self.stop(old, peer, compact=compact)
            begin, end = pieces(answer, "first-piece")
            commands = {"begin": (begin, "first-piece"), "end": (end, "last-piece"), "whole": (answer, "whole")}
            for order in permutations(commands):
                state = claimed
                for action in order:
                    cmd, writer = commands[action]
                    _, state, _, _ = self.issue(state, peer, cmd, writer, 1040)
                won = order.index("begin") < order.index("whole")
                complete = not won or order.index("end") > order.index("begin")
                if not complete:
                    self.assertEqual(state[0], claimed[0])
                    self.assertEqual(state[2], claimed[2])
                    self.assertEqual(state[4][0], 1)
                    continue
                proof = model_flat.recover(**self.history(state, [], "proof", 1041), records=saved["records"][1:])
                self.assertEqual((proof["note"], proof["value"]), ("last-piece" if won else "whole", ["Ids", ["A", "C"]]))
                self.assertEqual(state[4][0], 2)
                for cmd, _ in commands.values():
                    self.refused(state, peer, cmd, 1042)
                offer = model_flat.pack(state[2][1])
                self.lose_receipt(state, "helper", ["Start", offer], "send", 1043)
            self.assertEqual(self.handler.served, 2)

    def test_block_entries_name_the_two_fragments_even_when_the_history_names_an_answer(self):
        for compact in (False, True):
            claimed, answer, _ = self.stop(compact=compact)
            begin, end = pieces(answer, "first-piece")

            def submit(before, signal, writer, height):
                term = model_counted.command_term(self.run_id, URI, signal)
                return Queue(self).submit(before, B, signal, writer, term, height, "block-only")

            partial, first = submit(claimed, begin, "first-piece", 1038)
            held, closed, _ = self.release(partial, answer, B)
            _, whole = submit(claimed, answer, "last-piece", 1042)
            for before in (partial, held, closed):
                final, last = submit(before, end, "last-piece", 1042)
                _, capture = self.apply(final, A, ["ModelCapture", "last"], "prefix", 1043)
                latest = self.history(final, [], "latest", 1044)
                target = model_flat.recover(**latest)["earlier"] if before is partial else prior.follow(latest)
                earlier = self.history(final, target, "first", 1045)
                data = dict(latest=latest, earlier=earlier, retiring=A, cutoff=CUTOFF, preferred=A,
                            capture=capture, read="prefix", uri=URI,
                            inclusions={"first-piece": first, "last-piece": last})
                self.assertEqual(fresh(data, worker.__name__), ["first-piece", "last-piece"])
                for invalid in ({"first-piece": first}, {"last-piece": last},
                                {"first-piece": first, "last-piece": whole}):
                    with self.assertRaises(ValueError):
                        worker.check_upload(**dict(data, inclusions=invalid))
                for name in data["inclusions"]:
                    bad = deepcopy(data)
                    bad["inclusions"][name]["views"]["observer"]["signer"] = model_clients.KEYS[A]
                    with self.assertRaises(ValueError):
                        worker.check_upload(**bad)

    def outcomes(self):
        for (old, peer), compact in product(permutations((A, B)), (False, True)):
            partial, answer, begin, end, rows = self.interrupt(old, peer, compact)
            held, closed, decision = self.release(partial, answer, peer)
            for before in (held, closed):
                final = self.lose_receipt(before, peer, end, "last-piece", 1042)
                self.refused(final, "owner", decision, 1043)
                self.refused(final, peer, begin, 1043)
                self.refused(final, peer, answer, 1043)
                _, capture = self.apply(final, old, ["ModelCapture", "last"], "prefix", 1044)
                self.assertEqual(capture["details"][-1], ["first-piece", 1038, peer, begin])
                payload = self.evidence(final)
                proof = prior.recover(**payload, records=rows)
                self.assertEqual(proof["client_response"]["body"], model_body.response_bytes(answer[-1]).hex())
                self.assertEqual(proof["second"]["writer"], "loss")
                self.assertEqual(final[4][3], partial[4][3])
                self.assertEqual(self.handler.served, 2)
                if before is held:
                    self.assertEqual(proof["offer"][6:], ["last-piece", ["Ids", ["A", "C"]]])
                    self.assertEqual(final[0][3], ["Past", ["Add", ["Did", "open_tasks", proof["offer"][-1]],
                                                          held[0][3][1]]])
                else:
                    self.assertEqual(final[:4], closed[:4])
                    self.assertEqual(proof["offer"], [])
                    self.assertEqual(proof["late"], ["last-piece", 1042, peer, answer])
                yield proof, rows[1], capture["details"][-1], end

    def test_supersede_between_pieces_keeps_only_late_evidence(self):
        self.assertEqual([p["status"] for p, *_ in self.outcomes()], ["Applied", "Superseded"] * 4)

    def test_rendered_commands_have_one_save_and_no_partial_note(self):
        for old, preferred in product((A, B), (A, B, "Either")):
            source = Capture(old, CUTOFF).install(self.run_id, model_clients.KEYS, preferred=preferred)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            self.assertEqual(source.count('putResolution!(["Prefix", winner]'), 1)
            self.assertEqual(source.count('saveModel!(signal.nth(7)'), 1)
            self.assertIn('for (@signal <- joined)', source)
            self.assertIn('prefix ++ [wire.nth(7)]', source)
            with self.assertRaises(ValueError):
                check_replies.check(source.replace('assemble!(actor, wire, height, *joined)', 'joined!()'))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the independent MM2 comparison")
    def test_mork_needs_both_writes_and_matching_logged_bytes(self):
        atoms, cases = {}, []

        def atom(data):
            return atoms.setdefault(data, f"bytes{len(atoms)}")

        for proof, row, (writer, _, actor, begin), end in self.outcomes():
            claim = proof["second"]
            request = base64.b64decode(row["body"])
            meta = json.loads(request)["metadata"]
            logged = base64.b64decode(row["response_body"])
            cut = logged.index(b"fixture.") + len(b"fixture.") + len(meta["start"]) + 96
            prefix = bytes.fromhex(begin[-1][2]) + begin[-1][3].encode() + bytes.fromhex(begin[-1][4])
            reported = bytes.fromhex(proof["client_response"]["body"])
            last = proof["late"][0] if proof["late"] else proof["offer"][6]
            facts = [
                ("Claim", claim["client"], claim["event"], *claim["key"], claim["repair"], claim["recipe"],
                 str(claim["number"]), atom(bytes.fromhex(claim["request_body"]))),
                ("Logged", meta["assignment"][2][0], row["request_deploy_id"], meta["start"], atom(request),
                 str(row["status"]), atom(logged[:cut]), atom(logged[cut:])),
                ("BeginBody", actor, *begin[2:4], begin[5], *begin[4], str(begin[1][1]), atom(prefix), writer),
                ("EndBody", actor, *end[2:4], end[5], *end[4], str(end[1][1]), end[6], atom(bytes.fromhex(end[7])), last),
            ]
            if proof["offer"]:
                offer = proof["offer"]
                facts.append(("Note", *offer[2:4], claim["key"][1], offer[5], str(offer[4][1]), offer[6],
                              atom(reported[:cut]), atom(reported[cut:]), *offer[-1][1]))
                expected = "Applied", last
            else:
                owner, _, close = proof["decision"]
                late, _, _, command = proof["late"]
                facts.extend([("NoReply", *claim["key"], claim["writer"]),
                              ("Superseded", close[7], *close[2:4], close[5], close[4], str(close[1][1]), close[6], owner),
                              ("Late", command[3], command[5], owner, late, atom(reported[:cut]), atom(reported[cut:]))])
                expected = "LateAnswer", last
            cases.append((facts, expected))
            cases.extend(broken_relay_evidence(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_capture.mm2", cases)
        self.assertEqual(counts, dict(Applied=4, LateAnswer=4, withheld=428))
