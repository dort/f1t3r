"""Check the guarded Spend race and the distinct stop between two pages, offline."""
from copy import deepcopy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import activation_race, activation_replay, evidence, model_spend_page_race as guarded, model_window
from .test_activation_race import RUN
from .test_model_repair_race import CheckpointTests, Nine
from .test_model_return import broken_relay_evidence
from .test_model_spend_race import Host, RACE, observations
from .test_trial_check import receipt, row

FULL, STOP = "ModelSpendPageRace", "ModelSpendPageStop"


class PageHost(Nine):
    script = guarded

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.commands = {}

    def reply(self, request, deploy):
        if self.batch > 1:
            (_, signal), _ = json.JSONDecoder().raw_decode(request["term"].split("entry!(", 1)[1])
            self.commands[self.batch, request["queue"]] = signal
        return super().reply(request, deploy)


def stop_evidence(host):
    """Compare B's interrupted lookup with A's earlier delivery, independently of the summary."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def details(batch):
        return receipt(host.trace, batch)["details"]

    def pin(number, event, step, version):
        return str(number[1]), atom(event), atom(step), atom(version)

    (_, _, claim, recipe), _, (_, n, (_, store, (_, event, step), _)) = details(20)[2]
    actors = host.actors
    first, ((_, asked), ask, _, _, target, (cursor, rows), (phase, prior)) = details(22)
    # B has just followed the earlier released pair. Its next archive
    # key and page cursor come from two different parts of this reply.
    _, ((_, seen), earlier, _, _, key, (checkpoint, _), (kind, _)) = details(8)
    writer, number, source, question, version, holder, at = details(23)
    _, requested, (_, page_cursor, page_key) = host.commands[24, 1]
    reader, stopped = details(24)
    (_, _, confirmed, _), _, (_, (_, new), (_, _, (_, origin, opened), _)) = details(25)[2]
    _, _, head, _, (_, note, _, (_, (account, spent, cap, (recorded, start), _))) = details(28)[1]
    client, winner, height = note[1][2]
    facts = [
        ("Probe", actors[host.trace[19]["role"]], *pin(n, event, step, [store[1], recipe]),
         "Open" if claim == [] else "Claimed"),
        (phase, str(asked), atom(ask), str(cursor[1]), str(target[0]), atom(rows[-1]), atom(prior[3]), atom(first)),
        (kind, str(seen), atom(earlier), str(checkpoint[1]), str(key[0]), atom(checkpoint), atom(key[1:])),
        ("Serial", *(atom(item["raw"]["deploy"]) for item in host.trace[21:24])),
        (receipt(host.trace, 23)["kind"], *pin(number, source, question, version), holder, atom(writer), str(at)),
        ("Lookup", *pin(*requested), str(page_cursor[1]), str(page_key[0]), atom(page_cursor), atom(page_key[1:]),
         atom(row(host.trace, 24)["deploy"])),
        (receipt(host.trace, 24)["kind"], atom(reader), "Empty" if stopped == [] else "Returned"),
        ("Confirmed", str(new), atom(origin), atom(opened), confirmed[0], atom(confirmed[1]), str(confirmed[2])),
        ("Stored", str(head), atom(account), str(spent), str(cap), atom(recorded), atom(start),
         client, atom(winner), str(height)),
    ]
    return facts, ("Stopped", "clientB", atom(reader), "clientA", atom(writer))


class PageRaceTests(CheckpointTests):
    @classmethod
    def setUpClass(cls):
        cls.enterClassContext(patch.object(model_window, "repaired", return_value=model_window.repaired(RUN)))
        cls.stop = PageHost(STOP)
        cls.result = cls.stop.run(STOP)

    def test_same_installation_and_both_orders_of_the_two_starts(self):
        self.assertEqual(set(guarded.SLOTS), set(activation_race.PAGE_MODELS))
        cases = []
        for reverse in (False, True):
            heights = {(b, q): 20000 + 8 * b for b in range(2, 40) for q in (1, 2)}
            heights[35, 2 - reverse] += 4
            old = Host(RACE, reverse=reverse, heights=heights)
            baseline = old.run(RACE)
            host = PageHost(FULL, reverse=reverse, heights=heights)
            self.assert_checkpoint(host)
            result = host.run(FULL)
            self.assertEqual(host.source, self.stop.source)
            self.assertNotEqual(host.source, old.source)
            self.assertEqual(host.replay(result, host.trace), result)
            self.assertEqual(dict(result, heights=baseline["heights"], scenario=RACE), baseline)
            self.assertEqual(host.state, old.state)
            self.assertEqual(result["queue"], 1 + reverse)
            for b in (*range(7, 20), *range(22, 35)):
                self.assertEqual(receipt(host.trace, b)["kind"], "SpendPage")
                self.assertEqual(receipt(host.trace, b)["details"][1][2:], receipt(old.trace, b)["details"][1])
            facts, expected = observations(host.trace, RACE)
            cases.append((facts, expected))
            cases.extend(broken_relay_evidence(facts))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_race.mm2", cases)
            self.assertEqual(counts, dict(Noted=2, withheld=120))

    def test_stop_on_the_same_lookup_after_the_other_start(self):
        host, result = self.stop, self.result
        self.assertEqual(host.replay(result, host.trace), result)
        self.assertEqual((result["observations"], result["reads"], result["loser_reads"]), (28, 14, 3))
        self.assertEqual([receipt(host.trace, i)["kind"] for i in range(20, 29)],
                         ["QueryAttempt", "SpendPast", "SpendPage", "ModelStarted", "SpendPage",
                          "QueryAttempt", "SpendPast", "Note", "ModelHistory"])
        self.assertEqual([command for command, signal in host.commands.items() if signal[0] == "StartModel"], [(23, 1)])
        for a, b in ((6, 21), (7, 22), (8, 24)):
            self.assertEqual(host.commands[a, 1], host.commands[b, 1])
        self.assertEqual(receipt(host.trace, 22)["details"][1][4:6], receipt(host.trace, 7)["details"][1][4:6])
        self.assertTrue(receipt(host.trace, 8)["details"][1])
        self.assertEqual(receipt(host.trace, 24)["details"], [row(host.trace, 24)["deploy"], []])
        self.assertEqual(host.state[2][1][-2:], [result["note"], ["Ids", ["A", "C", "D"]]])
        facts, expected = stop_evidence(host)
        if os.getenv("MORK_BIN"):
            cases = [(facts, expected), *broken_relay_evidence(facts)]
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_page_stop.mm2", cases)
            self.assertEqual(counts, dict(Stopped=1, withheld=len(cases) - 1))

    def test_no_stop_credit_for_missing_or_relabelled_replies(self):
        for batch in (22, 23, 24, 25, 28):
            trace = deepcopy(self.stop.trace)
            for view in row(trace, batch)["views"].values():
                reply, = view["receipts"]
                if batch == 22:
                    reply["details"][1] = []
                elif batch == 24:
                    reply["details"][0] = row(trace, 8)["deploy"]
                else:
                    reply["details"] = []
            with self.subTest(batch=batch), self.assertRaises(ValueError):
                self.stop.replay(self.result, trace)
        trace = deepcopy(self.stop.trace)
        for view in row(trace, 24)["views"].values():
            view["receipts"] = []
        with self.assertRaisesRegex(ValueError, "all four reads empty"):
            self.stop.replay(self.result, trace)

    def test_pending_start_stop_or_confirmation_never_earns_a_result(self):
        for batch in (23, 24, 25):
            host = PageHost(STOP)

            def submit(requests):
                return host.submit(requests, pending_queue=1 if host.batch + 1 == batch else None)

            with self.assertRaisesRegex(ValueError, "DEPLOY_STATE_PENDING"):
                activation_race.exercise(RUN, evidence.KEYS, STOP, submit)
            with TemporaryDirectory() as tmp:
                host.save(Path(tmp), host.trace, scenario=STOP, refused="pending")
                report = activation_replay.diagnose(Path(tmp))
            self.assertEqual(report["last_complete_batch"], batch - 1)
            self.assertTrue({"winner", "loser_reads", "request_bytes"}.isdisjoint(report))
