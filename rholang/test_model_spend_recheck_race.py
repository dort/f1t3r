"""Offline four-reader transcripts for the two outcomes after SpendRecheck."""
from copy import deepcopy
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import skipUnless
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (activation_race, activation_replay, helpers, model_body, model_encoding_worker,
               model_past_worker, model_repair_race, model_spend_recheck_race as script,
               model_spend_supersede_worker as worker, model_window, task_tool)
from .test_activation_race import RUN, URI
from .test_gslt import emitted
from .test_model_past_worker import linked
from .test_model_repair_race import CheckpointTests
from .test_model_return import broken_relay_evidence
from .test_model_spend_page_race import PageHost
from .test_query_start import CHECKOUT
from .test_trial_check import receipt, row

NOTE, HOLD = "ModelSpendRecheck", "ModelSpendRecheckHeld"


class Host(PageHost):
    script = script


def evidence(host):
    """Read the two writers and terminal evidence from commands and receipts alone."""
    symbols = {}

    def atom(term):
        return symbols.setdefault(encode(term), f"x{len(symbols)}")

    def reply(batch):
        return receipt(host.trace, batch)

    def snapshot(view):
        # The last lookup advances the head to 16 and changes the phase.
        # Keep the same release, assignment and debit including both IDs.
        return [view[1], *view[3:6], *view[7][1:4]]

    def current(view):
        return atom([snapshot(view), view[6]])

    def started(batch):
        start, (_, number), event, step, *_ = reply(batch)["details"]
        return reply(batch)["kind"], str(number), atom(event), atom(step), atom(start)

    def reported(batch):
        ref, _, _, won, asked, (reason,) = reply(batch)["details"]
        return reply(batch)["kind"], atom(ref), atom(asked), atom(won), reason

    owner, _, (_, (_, n), event, old, _, first, lost, _) = reply(8)["details"]
    resume, *cause = host.commands[9, 1]
    initial = reply(29)["details"][1][0]
    _, (_, ask, grant), position, _, _, decision, late, phase = initial
    _, used, limit, (question, winner), _ = phase[3]
    delayed = reply(30)["details"]
    narrow = reply(45)["details"][1]
    full = reply(46)["details"][1][0]
    settled = reply(47)
    command = host.commands[47 if settled["kind"] == "Note" else 48, 1]
    action, (_, number), _, writer, _, claim, _, body = command
    final = reply(51)["details"][1][0]
    kind, _, _, _, *outcome = final[7]
    facts = [
        started(5), reported(7),
        (reply(8)["kind"], str(n), atom(event), atom(old), atom(first), atom(lost), atom(owner)),
        (resume, *map(atom, cause), atom(row(host.trace, 9)["deploy"])),
        started(27),
        ("Initial", str(position), atom(ask), atom(grant), atom(decision[0]), atom(question), atom(winner),
         str(used), str(limit), atom(snapshot(initial)), "Empty" if late == [] else "Filled"),
        (reply(30)["kind"], atom(delayed[2][3]), atom(delayed)),
        (reply(45)["kind"], atom(snapshot(narrow)), atom(narrow[6]), current(narrow)),
        ("Repeated", reply(46)["kind"], current(full)),
        (action, str(number), atom(writer), atom(claim), atom(body), atom(command)),
        (reply(49)["kind"], atom(host.commands[49, 1])),
        ("Closed", reply(50)["kind"], "Empty" if reply(50)["details"][1] == [] else "Open"),
    ]
    if kind == "Noted":
        offer, _, _, response, delivery, _ = outcome
        facts.extend([
            (settled["kind"], atom(row(host.trace, 47)["deploy"]), atom(settled["details"][3]),
             atom(settled["state"][2][1])),
            (kind, str(final[2]), current(final), atom(offer[6]), atom(offer), atom(response),
             "Unclaimed" if delivery == [] else "Claimed"),
        ])
        return facts, ("Noted", atom(offer[6]))
    report, _, (sender, _, response) = outcome
    late_writer, _, late_body = reply(48)["details"]
    facts.extend([
        reported(47),
        ("LateSuccessor", reply(48)["kind"], atom(late_writer), atom(late_body)),
        (kind, str(final[2]), current(final), atom(report), atom(sender), atom(response)),
    ])
    return facts, ("Held", atom(report))


class RecheckRaceTests(CheckpointTests):
    @classmethod
    def setUpClass(cls):
        cls.enterClassContext(patch.object(model_window, "repaired", return_value=model_window.repaired(RUN)))
        cls.runs = {}
        for name in (NOTE, HOLD):
            host = Host(name)
            cls().assert_checkpoint(host)
            cls.runs[name] = host, host.run(name)

    def test_same_installation_and_two_endings_after_the_identical_reads(self):
        self.assertEqual(set(script.SLOTS), set(activation_race.RECHECK_MODELS))
        noted, held = (self.runs[name][0] for name in (NOTE, HOLD))
        self.assertEqual(noted.source, held.source)
        self.assertEqual(noted.trace[:46], held.trace[:46])
        self.assertEqual(noted.actors, {"owner": "owner", "agent": "agent", "runner": "runner", "helper": "clientA"})
        self.assertEqual(noted.source.count("=> role!("), 9)
        for name, (host, result) in self.runs.items():
            self.assertEqual(host.replay(result, host.trace), result)
            self.assertEqual((result["observations"], result["reads"]), (51, 16))
            self.assertEqual(result["starts"], [row(host.trace, b)["deploy"] for b in (5, 27)])
            self.assertEqual(result["owner"], row(host.trace, 8)["deploy"])
            self.assertEqual(result["writer"], row(host.trace, 47)["deploy"])
            self.assertEqual(result["outcome"], "Noted" if name == NOTE else "Reported")
            starts = [b for b in range(2, 52) if receipt(host.trace, b)["kind"] == "ModelStarted"]
            self.assertEqual(starts, [5, 27])
            for b in range(13, 27):
                self.assertEqual(host.commands[b, 1][2], host.commands[b + 18, 1])
            self.assertEqual(receipt(host.trace, 29)["details"][1][0][6], [])
            narrow = receipt(host.trace, 45)["details"][1]
            self.assertEqual(narrow[6], receipt(host.trace, 30)["details"])
            self.assertEqual(narrow[1:], receipt(host.trace, 46)["details"][1][0][1:])
            self.assertEqual(receipt(host.trace, 50)["details"][1], [])
            self.assertEqual(host.commands[49, 1], host.commands[47 if name == NOTE else 48, 1])
            self.assertEqual(receipt(host.trace, 49)["kind"], "Ignored")

    def test_reported_heights_costs_and_archived_writers(self):
        runs = {}
        for name, carried, totals, pages, recovery, saved in (
            (NOTE, (), (23343232, 173972), (4672485, 41527), (6408566, 58769), (705825, 6539)),
            (HOLD, ((29, 1),), (23300824, 175675), (4674909, 41525), (6411820, 58773), (705993, 6539)),
        ):
            rows, result, host = self.reported_host(name, fixture=Host, report="model_spend_recheck",
                                                    carried=carried)
            runs[name] = host, result
            self.assertEqual([r[0] for r in rows], list(range(1, 52)))
            self.assertTrue(all(a[3] < b[3] for a, b in zip(rows, rows[1:])))

            def cost(batches):
                return tuple(sum(rows[b - 1][i] for b in batches) for i in (4, 5))

            # 30 writes the late answer. 46 repeats the read for comparison.
            self.assertEqual(cost(range(1, 52)), totals)
            self.assertEqual(cost(range(31, 45)), pages)
            self.assertEqual(cost([29, *range(31, 46)]), recovery)
            self.assertEqual(tuple(rows[45][i] - rows[44][i] for i in (4, 5)), saved)
            trace = host.trace
            narrow = receipt(trace, 45)["details"][1]
            self.assertEqual(narrow[6], receipt(trace, 30)["details"])
            self.assertEqual(narrow[1:], receipt(trace, 46)["details"][1][0][1:])
            self.assertEqual(receipt(trace, 50)["details"][1], [])
            phase = receipt(trace, 51)["details"][1][0][7]
            writer = row(trace, 47)["deploy"]
            self.assertEqual(result["writer"], writer)
            if name == NOTE:
                self.assertEqual((phase[0], phase[4][6], phase[8]), ("Noted", writer, []))
            else:
                self.assertEqual((phase[0], phase[4], phase[6][0]),
                                 ("Reported", writer, row(trace, 48)["deploy"]))
            # Give all readers the same wrong writer, using the real ID
            # of the Ignored duplicate. Receipt size and depth still fit.
            altered = deepcopy(trace)
            duplicate = row(trace, 49)["deploy"]
            self.assertEqual(len(duplicate), len(writer))
            for view in row(altered, 51)["views"].values():
                phase = view["receipts"][0]["details"][1][0][7]
                if name == NOTE:
                    phase[4][6] = duplicate
                else:
                    phase[4] = duplicate
            with self.assertRaises(ValueError):
                host.replay(result, altered)
        self.check_reductions(runs)
        if os.getenv("MORK_BIN"):
            self.check_mm2(runs)

    def test_emitted_answer_and_result_apply_only_in_the_note_order(self):
        self.check_reductions(self.runs)

    def check_reductions(self, runs):
        noted, held = (runs[name][0] for name in (NOTE, HOLD))
        self.assertEqual(noted.source, held.source)
        arms = noted.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()

        def reduce(facts, signal):
            match, = (r for arm in arms if (r := emitted(arm.strip(), "helper", facts, signal)))
            return match

        for host, batch in ((noted, 47), (held, 48)):
            before, store, _ = receipt(host.trace, 27)["state"]
            old = host.commands[30, 1]
            self.assertEqual(reduce(before, ["Answer", old[1], old[6]])[0], "Ignored")
            answer = host.commands[batch, 1]
            step = reduce(before, ["Answer", answer[1], answer[6]])
            self.assertEqual(step[0], "Act")
            value = task_tool.select(store[2][4][3], store[4])
            result = reduce(step[1], ["Result", answer[1], "open_tasks", value])
            self.assertEqual(result[0], "Note")
            self.assertEqual(receipt(host.trace, 30)["state"][0], before)
            for b in (47, 48, 49):
                self.assertEqual(receipt(host.trace, b)["effect"], ["Quiet"])
                self.assertEqual(receipt(host.trace, b)["state"][0], result[1] if host is noted else before)

    def test_actual_runner_transcript_can_recheck_the_saved_answer(self):
        host, result = self.runs[NOTE]
        # Expand Pause writes independently and supply a separate fake handler log.
        reader, at, opened = receipt(host.trace, 28)["details"]
        context, _ = script.Script(RUN, host.state, None).warm(RUN, reader, at, opened)
        fields, _, (tag, number, _) = opened
        request = model_encoding_worker.reconstruct(RUN, linked([tag, number, context]), fields[:3], fields[3])
        self.assertEqual(len(request["payload"]), result["request_bytes"][1])
        command = host.commands[47, 1]
        writer = row(host.trace, 47)["deploy"]
        term = model_past_worker.command_term(RUN, URI, command)
        prepared = encode(dict(signer="clientA", deploy=writer, term=term)).decode()
        handler = helpers.provider_handler(CHECKOUT)
        with TemporaryDirectory() as tmp:
            log = Path(tmp) / "synthetic"
            helpers.exchange_bytes(handler, log, **request, response_body=model_body.response_bytes(command[-1]))
            records = helpers.read(log)
        self.assertEqual(handler.served, 1)
        for rows, ready in (([], True), (records, False), (records, True)):
            batches = iter([29, *range(31, 46)])

            def batch(commands):
                b = next(batches)
                self.assertEqual(commands, [("runner", host.commands[b, 1])])
                return [(receipt(host.trace, b), row(host.trace, b)["deploy"])]

            heights = []
            proof = worker.saved_return(RUN, batch, heights, capacity=model_repair_race.CAPACITY,
                                        uri=URI, prepared=prepared, records=rows,
                                        submission={"ready": writer} if ready else None)
            allowed = bool(rows and ready)
            self.assertEqual(next(batches, None), None if allowed else 45)
            self.assertEqual(proof["second"].get("relay"), prepared if allowed else None)
            self.assertEqual(proof["second"]["request_body"], request["payload"].hex())
            self.assertEqual(proof["first"]["late"], [])

    @skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to run the MM2 comparison")
    def test_mm2_binds_the_late_answer_and_the_settled_writer(self):
        self.check_mm2(self.runs)

    def check_mm2(self, runs):
        cases = []
        for host, _ in runs.values():
            facts, decision = evidence(host)
            cases.append((facts, decision))
            cases.extend(broken_relay_evidence(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_recheck_race.mm2", cases)
        self.assertEqual(counts, dict(Noted=1, Held=1, withheld=len(cases) - 2))

    def test_agreeing_readers_cannot_swap_the_grant_late_slot_or_outcome(self):
        for name, (host, result) in self.runs.items():
            for b in (29, 45, 46, 50, 51):
                trace = deepcopy(host.trace)
                for view in row(trace, b)["views"].values():
                    details = view["receipts"][0]["details"]
                    if b == 29:
                        details[1][0][7][3][3][1] = row(trace, 5)["deploy"]
                    elif b == 45:
                        details[1][6] = []
                    elif b == 46:
                        details[1][0][5][0] = row(trace, 7)["deploy"]
                    elif b == 50:
                        details[1] = receipt(trace, 45)["details"][1]
                    else:
                        other = self.runs[HOLD if name == NOTE else NOTE][0]
                        details[1][0][7] = receipt(other.trace, 51)["details"][1][0][7]
                with self.subTest(name=name, batch=b), self.assertRaises(ValueError):
                    host.replay(result, trace)

    def test_missing_verdict_only_certifies_the_completed_prefix(self):
        for b in (45, 47, 51):
            host = Host(HOLD)

            def submit(requests):
                return host.submit(requests, pending_queue=1 if host.batch + 1 == b else None)

            with self.assertRaisesRegex(ValueError, "DEPLOY_STATE_PENDING"):
                activation_race.exercise(RUN, host.keys, HOLD, submit)
            with TemporaryDirectory() as tmp:
                host.save(Path(tmp), host.trace, scenario=HOLD, refused="pending")
                report = activation_replay.diagnose(Path(tmp))
            self.assertEqual(report["last_complete_batch"], b - 1)
            self.assertTrue({"writer", "outcome", "request_bytes"}.isdisjoint(report))
