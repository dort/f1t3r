"""Replay Spend with the actual four host slots, synthetic writers and no dispatch."""
from copy import deepcopy
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (activation_race, activation_replay, evidence, model_clients, model_encoding_worker,
               model_flat, model_repair_race, model_spend_race as spend, model_window, task_tool)
from .probe import require
from .test_activation_race import RUN
from .test_gslt import emitted
from .test_model_repair_race import CheckpointTests, Nine
from .test_model_return import broken_relay_evidence
from .test_trial_check import receipt, row

RELEASE, RACE = "ModelSpendRelease", "ModelSpendRace"
TAIL = ["RepairPage"] * 3 + ["PastPair"] + ["PastPage"] * 9


class Host(Nine):
    script = spend


def eligible_probe(trace):
    """Locate B's own first eligible read in a verified Spend race or stop prefix."""
    through = receipt(trace, 3)["state"][2][3]
    opened = receipt(trace, 5)["details"][2]
    require(opened[0][:3] == ["clientA", through, []], "expected A's open question")
    # B starts probing after A's 14 reads. A probe at the cutoff is still too early.
    for batch in range(20, 21 + model_clients.WINDOW):
        item = trace[batch - 1]
        reply = receipt(trace, batch)
        require(item["role"] == model_window.SLOTS["clientB"] and reply["kind"] == "QueryAttempt"
                and reply["details"] == [item["raw"]["deploy"], reply["height"], opened],
                "wrong waiting probe")
        if reply["height"] > through:
            require(receipt(trace, batch + 1)["kind"] == "SpendPast", "missing walk after eligible probe")
            return batch
    raise ValueError("no eligible B probe")


def observations(trace, scenario):
    """Project the synthetic receipts independently of the host's outcome summary."""
    symbols = {}

    def atom(value):
        # Intern entire terms and long synthetic IDs within just this view.
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def debit(value):
        event, spent, _, (step, start), _ = value
        return atom(event), str(spent), atom(step), atom(start)

    def grant(value):
        client, start, at = value
        return client, atom(start), str(at)

    def view(batch):
        return receipt(trace, batch)["details"][1]

    if scenario == RELEASE:
        batch, queues = 26, (1,)
    else:
        first_read = eligible_probe(trace) + 1
        batch, queues = first_read + 14, (1, 2)
    queue, = (q for q in queues if receipt(trace, batch, q)["kind"] == "ModelStarted")
    won = receipt(trace, batch, queue)
    writer, (_, n), event, step, _, client, at = won["details"]
    fields, _, (_, (_, number), (_, _, (_, source, ask), _)) = receipt(trace, batch + 1)["details"][2]
    who, start, height = grant(fields[2])
    facts = [(won["kind"], str(n), atom(event), atom(step), atom(writer), client, str(at)),
             ("Confirmed", str(number), atom(source), atom(ask), start, who, height)]
    if scenario == RELEASE:
        released, *cause = receipt(trace, 8)["state"][2]
        facts.append((released, *map(atom, cause)))
        for i in (12, 28, 30):
            history = view(i)
            _, target, head, _, entry, decision, _, (phase, step, fields, spent, *report) = history
            pin = atom([target, *history[3:7]])
            if i == 12:
                facts.append(("Open", str(head), *map(atom, target[1:]), atom(entry[1][2]), atom(decision[0]),
                              pin, atom(step), *debit(spent)))
            else:
                facts.append((phase, str(head), pin, atom(step), *grant(fields[2]), *debit(spent),
                              *map(atom, report[:1])))
        lost, _, holder, winner, step, (kind,) = receipt(trace, 29)["details"]
        facts.append((kind, atom(step), holder, atom(winner), atom(lost)))
        return facts, ("Held", atom(row(trace, 8)["deploy"]), atom(writer), atom(lost))

    actors = {slot: actor for actor, slot in spend.SLOTS[scenario].items()}
    for i in (6, first_read):
        reader = actors[trace[i - 2]["role"]]
        opened, page, pair = view(i)
        _, source, step = opened[2][2][2]
        facts.append(("Read", reader, atom(receipt(trace, i - 1)["details"][2])))
        facts.append(("Past", reader, atom(source), atom(step), atom(opened),
                      atom([page, pair[1:]]), atom(pair[-1][3][3])))
    loser = receipt(trace, batch, 3 - queue)
    _, (_, event, step), _, _, claim, _ = loser["state"][2]
    note = receipt(trace, batch + 3)
    noted = atom(row(trace, batch + 3)["deploy"])
    _, _, head, previous, (step_id, record, _, (_, spent)) = view(batch + 4)
    facts.extend([
        (loser["kind"], atom(event), atom(step), *grant(claim)),
        (receipt(trace, batch + 2)["kind"], "Empty" if view(batch + 2) == [] else "Open"),
        (note["kind"], note["details"][-1], atom(note["details"][-2]), noted, atom(note["state"][2][1])),
        ("Stored", str(head), atom(previous), atom(step_id), *grant(record[1][2]),
         atom(record[4][6]), atom(record[4]), *debit(spent)),
    ])
    return facts, ("Noted", client, atom(writer), noted)


class SpendChecks(CheckpointTests):
    def check_reductions(self, host, initial, *, grant, note):
        arms = host.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()

        def reduce(actor, before, signal):
            match, = (value for arm in arms if (value := emitted(arm.strip(), actor, before, signal)))
            return match[1]

        heard = reduce("agent", initial, ["Event", "query-send"])
        self.assertEqual(heard, receipt(host.trace, 2)["state"][0])
        asked = reduce("agent", heard, ["Step"])
        self.assertEqual(asked, receipt(host.trace, 3)["state"][0])
        for queue in range(1, host.trace[grant - 1]["batch_size"] + 1):
            self.assertEqual(asked, receipt(host.trace, grant, queue)["state"][0])
        if note is None:
            self.assertEqual(asked, model_flat.pack(host.state[0]))
            self.assertFalse(any(emitted(arm.strip(), "agent", asked, ["Step"]) for arm in arms))
            return
        n = asked[4][1]
        call = reduce("helper", asked, ["Answer", n, ["Wants", "open_tasks"]])
        store = receipt(host.trace, 3)["state"][1]
        value = task_tool.select(store[2][4][3], store[4])
        noted = reduce("helper", call, ["Result", n, "open_tasks", value])
        self.assertEqual(noted, receipt(host.trace, note)["state"][0])


class SpendRaceTests(SpendChecks):
    @classmethod
    def setUpClass(cls):
        seed = model_window.repaired(RUN)
        cls.enterClassContext(patch.object(model_window, "repaired", return_value=seed))

    def test_two_separate_checkpoints_and_four_active_roles(self):
        self.assertEqual(set(spend.SLOTS), set(activation_race.SPEND_MODELS))
        for scenario, count, pages in ((RELEASE, 12, 12), (RACE, 14, 13)):
            host = Host(scenario)
            self.assert_checkpoint(host)
            self.assertEqual((host.state[4][0], len(host.state[-1])), (count, pages))
            self.assertEqual(set(host.state[5]["sends"]), set(range(1, count)))
            self.assertIn("checkSpend!(facts, store, job, decisions, height, *ready)", host.source)
            self.assertIn("spendPast!(facts, store, job, journal, index, height, *result)", host.source)
            roles = model_repair_race.identities(evidence.KEYS, spend.LAYOUT[scenario])
            self.assertEqual(len(set(roles.values())), 9)
            for role, key in roles.items():
                self.assertEqual(host.source.count(f'"{key}" => role!("{role}")'), 1)
            self.assertEqual(host.actors["owner"], "owner" if scenario == RELEASE else "clientB")

    def test_same_decision_before_start_after_start_and_after_no_reply(self):
        host = Host(RELEASE)
        result = host.run(RELEASE)
        self.assertEqual(host.replay(result, host.trace), result)
        self.assertEqual((result["observations"], result["reads"]), (30, 15))
        self.assertEqual([receipt(host.trace, i)["kind"] for i in range(11, 26)],
                         ["ModelHistory", "ReleaseHistory", *TAIL])
        self.assertEqual([receipt(host.trace, i)["details"][1][2][0] for i in range(13, 16)], [12, 10, 9])
        pin = [13, row(host.trace, 3)["deploy"], row(host.trace, 5)["deploy"]]
        before, after, held = (receipt(host.trace, i)["details"][1] for i in (12, 28, 30))
        for view in (before, after, held):
            self.assertEqual(view[1], pin)
            self.assertEqual(view[3:7], before[3:7])
            self.assertEqual(view[5], receipt(host.trace, 8)["details"])
        self.assertEqual([view[2] for view in (before, after, held)], [13, 13, 14])
        self.assertEqual(before[-1][2][2], [])
        self.assertEqual(after[-1][2][2][1], row(host.trace, 26)["deploy"])
        self.assertEqual(after[-1][1:], held[-1][1:4])
        self.assertEqual(held[-1][4], row(host.trace, 29)["deploy"])
        self.assertEqual(host.state[2][0], "Reported")

    def test_both_spend_tables_at_the_reported_heights(self):
        cases = []
        for scenario, totals in ((RELEASE, (30, 11429456, 83023)), (RACE, (40, 14901191, 120919))):
            rows, result, trace = self.reported(scenario, fixture=Host, report="model_spend")
            self.assertEqual((len(rows), sum(r[4] for r in rows), sum(r[5] for r in rows)), totals)
            facts, expected = observations(trace, scenario)
            cases.append((facts, expected))
            cases.extend(broken_relay_evidence(facts))

            def cost(first, last):
                return sum(r[4] for r in rows if first <= r[0] <= last)

            if scenario == RELEASE:
                self.assertEqual((cost(11, 25), cost(26, 27), cost(28, 30)), (4690422, 735314, 1404804))
                discovery = receipt(trace, 11)["details"][1]
                before, after, held = (receipt(trace, i)["details"][1] for i in (12, 28, 30))
                self.assertEqual(discovery[2:], before[2:5])
                self.assertEqual(discovery[4][1][2:], [row(trace, 7)["deploy"], 21756])
                for view in (before, after, held):
                    self.assertEqual(view[1], [13, row(trace, 3)["deploy"], row(trace, 5)["deploy"]])
                    self.assertEqual(view[3:7], before[3:7])
                    self.assertEqual(view[5], receipt(trace, 8)["details"])
                self.assertEqual([(v[2], v[-1][0], v[-1][3][1]) for v in (before, after, held)],
                                 [(13, "Ask", 1), (13, "Ask", 2), (14, "Reported", 2)])
                self.assertEqual(after[-1][2][2], ["clientA", result["start"], 21894])
                self.assertEqual(held[-1][1:], [*after[-1][1:], row(trace, 29)["deploy"], 21915, []])
            else:
                self.assertEqual((result["through"], result["queue"]), (21378, 1))
                self.assertEqual([receipt(trace, i)["details"][2][0][2] for i in (5, 20)], [[], []])
                self.assertEqual((cost(6, 19), cost(20, 20), cost(21, 34)), (4828623, 260735, 4828806))
                self.assertEqual([r[3:5] for r in rows[34:36]], [(21622, 451677), (21626, 342975)])
                self.assertEqual(cost(20, 34) + rows[35][4], 5432516)
                claim = ["clientA", row(trace, 35, 1)["deploy"], 21622]
                for q in (1, 2):
                    self.assertEqual(receipt(trace, 35, q)["state"][2][4], claim)
                self.assertEqual(receipt(trace, 36)["details"][2][0][2], claim)
                self.assertEqual(receipt(trace, 37)["details"][1], [])
                self.assertEqual(receipt(trace, 39)["details"][1][4][1][1][2], claim)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_race.mm2", cases)
            self.assertEqual(counts, dict(Held=1, Noted=1, withheld=len(cases) - 2))

    def test_both_clients_recover_before_either_start(self):
        for reverse in (False, True):
            # Carry the loser four heights later, even when queue 2 wins.
            heights = {(b, q): 2000 + 8 * b for b in range(2, 40) for q in (1, 2)}
            heights[35, 2 - reverse] += 4
            host = Host(RACE, reverse=reverse, heights=heights)
            initial = model_flat.pack(host.state[0])
            result = host.run(RACE)
            self.assertEqual(host.replay(result, host.trace), result)
            client = model_clients.CLIENTS[int(reverse)]
            self.assertEqual((result["observations"], result["reads"], result["winner"]), (40, 14, client))
            self.assertGreater(receipt(host.trace, 20)["height"], result["through"])
            for first in (6, 21):
                walk = [receipt(host.trace, i) for i in range(first, first + 14)]
                self.assertEqual([r["kind"] for r in walk], ["SpendPast", *TAIL])
                opened, page, pair = walk[0]["details"][1]
                self.assertEqual(opened, receipt(host.trace, first - 1)["details"][2])
                self.assertEqual((page[0][1], pair[1][0], pair[2]), (13, 13, 14))
                self.assertEqual([r["details"][1][2][0] for r in walk[1:4]], [12, 10, 9])
            winner = row(host.trace, 35, 1 + reverse)["deploy"]
            for queue in (1, 2):
                verdict = receipt(host.trace, 35, queue)
                self.assertEqual(verdict["kind"], "ModelStarted" if queue == 1 + reverse else "Ignored")
                self.assertEqual(verdict["state"][2][4], [client, winner, heights[35, 1 + reverse]])
            self.assertEqual(receipt(host.trace, 37)["details"][1], [])
            self.assertEqual(host.state[2][1][-2:], [row(host.trace, 38)["deploy"], ["Ids", ["A", "C", "D"]]])
            self.assertEqual(host.state[4][3][1:4], [1, 2, [row(host.trace, 3)["deploy"], winner]])
            self.check_reductions(host, initial, grant=35, note=38)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to check both Spend outcomes")
    def test_mm2_distinguishes_the_hold_and_both_race_winners(self):
        cases = []
        for scenario, reverse in ((RELEASE, False), (RACE, False), (RACE, True)):
            host = Host(scenario, reverse=reverse)
            host.run(scenario)
            facts, expected = observations(host.trace, scenario)
            cases.append((facts, expected))
            cases.extend(broken_relay_evidence(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_race.mm2", cases)
        self.assertEqual(counts, dict(Held=1, Noted=2, withheld=len(cases) - 3))

    def test_agreement_cannot_replace_the_original_grant_or_either_confirmation(self):
        for scenario, edits in (
            (RELEASE, ((12, 1), (28, 1), (30, 1))),
            (RACE, ((6, 1), (7, 1), (21, 1), (35, 2), (36, 1), (39, 1))),
        ):
            host = Host(scenario)
            result = host.run(scenario)
            for batch, queue in edits:
                altered = deepcopy(host.trace)
                for view in row(altered, batch, queue)["views"].values():
                    reply, = view["receipts"]
                    if batch == 35:
                        reply["state"][2][4][1] = view["deploy"]
                    elif batch in (12, 28, 30):
                        reply["details"][1][5][0] = receipt(host.trace, 13)["details"][1][4][1][5][0]
                    elif batch in (6, 21):
                        reply["details"][1][2][-1][-1][-1] = row(host.trace, 3)["deploy"]
                    else:
                        reply["details"] = []
                with self.subTest(scenario=scenario, batch=batch), self.assertRaises(ValueError):
                    host.replay(result, altered)

    def test_request_must_match_independent_linked_serializer(self):
        original = model_encoding_worker.reconstruct

        def different(*args):
            request = original(*args)
            return dict(request, payload=request["payload"] + b" ")

        for scenario in (RELEASE, RACE):
            host = Host(scenario)
            with patch.object(model_encoding_worker, "reconstruct", different):
                with self.assertRaisesRegex(ValueError, "cold request differs"):
                    host.run(scenario)
            self.assertEqual(receipt(host.trace, host.batch)["kind"], "QueryAttempt")

    def test_missing_private_value_and_four_empty_observations(self):
        host = Host(RACE)

        def submit(requests):
            replies = host.submit(requests)
            if host.batch == 6:
                for view in replies[0]["views"].values():
                    view["receipts"] = []
            return replies

        with self.assertRaisesRegex(ValueError, "all four reads empty"):
            activation_race.exercise(RUN, evidence.KEYS, RACE, submit)
        self.assertEqual(host.batch, 6)
        self.assertEqual(host.state[2][4], [])
        # An empty reader set alone cannot identify what was missing.
        # Remove each private input separately in the model of this exact prefix.
        note = host.state[5][14][2][4][6]
        send = host.state[4][2]["Send"][1]
        for path in ((5, 14), (5, 13), (5, "sends", 13), (-1, 13), (-2, (note, send))):
            state = deepcopy(host.state)
            table = state
            for key in path[:-1]:
                table = table[key]
            del table[path[-1]]
            with self.subTest(path=path):
                self.assertIsNone(spend.MODEL.transition(state, "runner", ["SpendPast"], "peek",
                                                         run=RUN, height=2048, preferred="clientA"))

    def test_pending_runner_start_or_confirmation_stops_before_credit(self):
        for scenario, batch, queue in ((RELEASE, 11, 1), (RELEASE, 27, 1), (RACE, 6, 1),
                                       (RACE, 21, 1), (RACE, 35, 1), (RACE, 35, 2), (RACE, 36, 1)):
            host = Host(scenario)

            def submit(requests):
                return host.submit(requests, pending_queue=queue if host.batch + 1 == batch else None)

            with self.subTest(scenario=scenario, batch=batch, queue=queue):
                with self.assertRaisesRegex(ValueError, "DEPLOY_STATE_PENDING"):
                    activation_race.exercise(RUN, evidence.KEYS, scenario, submit)
                with TemporaryDirectory() as tmp:
                    path = Path(tmp)
                    host.save(path, host.trace, scenario=scenario, refused="pending")
                    report = activation_replay.diagnose(path)
                self.assertEqual(report["last_complete_batch"], batch - 1)
                self.assertEqual(report["queues"][queue - 1]["state"], "DEPLOY_STATE_PENDING")
                self.assertNotIn("winner", report)
                self.assertNotIn("request_bytes", report)
