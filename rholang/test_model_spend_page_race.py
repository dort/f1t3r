"""Check the guarded Spend race and the distinct stop between two pages, offline."""
from copy import deepcopy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (activation_race, activation_replay, evidence, helpers, model_body, model_clients, model_flat,
               model_repair_race, model_spend_audit, model_spend_page, model_spend_page_race as guarded,
               model_window, query_start_worker)
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_repair_race import Nine
from .test_model_return import broken_relay_evidence
from .test_model_spend_page import Pages
from .test_model_spend_race import Host, RACE, SpendChecks, eligible_probe, observations
from .test_query_start import CHECKOUT
from .test_trial_check import receipt, row

FULL, STOP = "ModelSpendPageRace", "ModelSpendPageStop"


class PageHost(Nine):
    script = guarded

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.initial = model_flat.pack(self.state[0])
        self.commands = {}

    def reply(self, request, deploy):
        if self.batch > 1:
            (_, signal), _ = json.JSONDecoder().raw_decode(request["term"].split("entry!(", 1)[1])
            self.commands[self.batch, request["queue"]] = signal
        return super().reply(request, deploy)


def delayed_host(scenario, extra, reverse=False):
    """Hold B through the cutoff, then advance far enough to carry either loser."""
    through = 20000 + model_clients.WINDOW
    probe = 20 + extra
    heights = {}
    for batch in range(2, 40 + extra):
        if batch < 20:
            at = 20000
        elif batch < probe:
            at = through + 1 + batch - probe
        else:
            at = through + 1 + 8 * (batch - probe)
        heights[batch, 1] = heights[batch, 2] = at
    if scenario == FULL:
        heights[35 + extra, 2 - reverse] += 4
    return PageHost(scenario, heights=heights, reverse=reverse)


def stop_evidence(host, *, interruption=None):
    """Compare B's interrupted lookup with A's earlier delivery, independently of the summary."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def details(batch):
        return receipt(host.trace, batch)["details"]

    def actor(batch):
        return host.actors[host.trace[batch - 1]["role"]]

    def pin(number, event, step, version):
        return str(number[1]), atom(event), atom(step), atom(version)

    probe = eligible_probe(host.trace)
    grant = probe + 3
    (_, _, claim, recipe), _, (_, n, (_, store, (_, event, step), _)) = details(probe)[2]
    first, ((_, asked), ask, _, _, target, (cursor, rows), (phase, prior)) = details(grant - 1)
    # B has just followed the earlier released pair. Its next archive
    # key and page cursor come from two different parts of this reply.
    _, ((_, seen), earlier, _, _, key, (checkpoint, _), (kind, _)) = details(8)
    writer, number, source, question, version, holder, at = details(grant)
    _, requested, (_, page_cursor, page_key) = host.commands[grant + 1, 1]
    reader, stopped = details(grant + 1)
    confirm, _, ((_, _, confirmed, encoding), _, (_, new, (_, active, (_, origin, opened), _))) = details(grant + 2)
    facts = [
        ("Probe", actor(probe), *pin(n, event, step, [store[1], recipe]),
         "Open" if claim == [] else "Claimed"),
        (phase, str(asked), atom(ask), str(cursor[1]), str(target[0]), atom(rows[-1]), atom(prior[3]), atom(first)),
        (kind, str(seen), atom(earlier), str(checkpoint[1]), str(key[0]), atom(checkpoint), atom(key[1:])),
        ("Serial", *(atom(item["raw"]["deploy"]) for item in host.trace[grant - 2:grant + 2])),
        (receipt(host.trace, grant)["kind"], *pin(number, source, question, version), holder, atom(writer), str(at)),
        ("Lookup", *pin(*requested), str(page_cursor[1]), str(page_key[0]), atom(page_cursor), atom(page_key[1:]),
         atom(row(host.trace, grant + 1)["deploy"])),
        (receipt(host.trace, grant + 1)["kind"], atom(reader), "Empty" if stopped == [] else "Returned"),
        ("Confirmed", actor(grant + 2), atom(confirm), *pin(new, origin, opened, [active[1], encoding]),
         confirmed[0], atom(confirmed[1]), str(confirmed[2])),
    ]
    if interruption is not None:
        request, proof = interruption
        meta = json.loads(request["payload"])["metadata"]
        facts.extend([
            ("Prepared", str(request["attempt"] - 1), atom(request["request_id"]), atom(meta["start"]),
             atom(request["payload"].hex())),
            (proof["status"], str(proof["number"]), str(proof["head"]), str(proof["spent"]), atom(proof["event"]),
             *map(atom, proof["key"]), proof["client"], str(proof["started"]), atom(proof["request_body"]),
             "Unknown" if proof["provider"] is None else "Known"),
        ])
        return facts, ("Unreported", "clientA", atom(writer), atom(reader))

    answer = receipt(host.trace, grant + 4)
    _, _, head, _, (_, note, _, (_, (account, spent, cap, (recorded, start), _))) = details(grant + 5)[1]
    client, winner, height = note[1][2]
    facts.extend([
        (answer["kind"], answer["details"][-1], atom(answer["details"][-2]),
         atom(row(host.trace, grant + 4)["deploy"]), atom(answer["state"][2][1])),
        ("Stored", str(head), atom(account), str(spent), str(cap), atom(recorded), atom(start),
         client, atom(winner), str(height), atom(note[4][6]), atom(note[4])),
    ])
    return facts, ("Stopped", "clientB", atom(reader), "clientA", atom(writer))


class PageRaceTests(SpendChecks):
    @classmethod
    def setUpClass(cls):
        cls.enterClassContext(patch.object(model_window, "repaired", return_value=model_window.repaired(RUN)))
        cls.stop = PageHost(STOP)
        cls.result = cls.stop.run(STOP)

    def test_guarded_tables_at_the_reported_heights(self):
        tables = {}
        for scenario, totals, cutoff, eligible in (
            (STOP, (28, 12198191, 90602), 22418, 22546),
            (FULL, (40, 15922510, 124989), 22675, 22798),
        ):
            rows, result, host = self.reported_host(scenario, fixture=PageHost, report="model_spend_page")
            trace = host.trace
            self.assertEqual((len(rows), sum(r[4] for r in rows), sum(r[5] for r in rows)), totals)
            probe = eligible_probe(trace)
            tables[scenario] = rows, probe
            self.assertEqual((probe, result["through"], receipt(trace, probe)["height"]), (20, cutoff, eligible))
            if scenario == STOP:
                grant, confirm, queue = probe + 3, probe + 5, 1
                self.assertEqual([receipt(trace, b)["height"] for b in range(grant, confirm + 1)],
                                 [22568, 22576, 22583])
                self.assertEqual(host.commands[grant + 1, 1], host.commands[8, 1])
                self.assertEqual(receipt(trace, grant + 1)["details"], [row(trace, grant + 1)["deploy"], []])
                self.assertEqual(result["loser_reads"], 3)
                facts, decision = stop_evidence(host)
                rule, expected = "page_stop", dict(Stopped=1, withheld=75)
            else:
                grant, confirm, queue = probe + 15, probe + 16, 2
                # The trace keeps submission order even though B executed first.
                self.assertEqual([r[2:5] for r in rows if r[0] == grant],
                                 [("Ignored", 22923, 345865), ("ModelStarted", 22917, 454909)])
                self.assertEqual(host.commands[grant, 1], host.commands[grant, 2])
                self.assertEqual(receipt(trace, grant, 1)["state"], receipt(trace, grant, 2)["state"])
                facts, decision = observations(trace, RACE)
                rule, expected = "race", dict(Noted=1, withheld=60)

            won = receipt(trace, grant, queue)
            client, writer = model_clients.CLIENTS[queue - 1], row(trace, grant, queue)["deploy"]
            self.assertEqual((result["queue"], result["winner"], result["start"]), (queue, client, writer))
            claim = [client, writer, won["height"]]
            self.assertEqual(won["state"][2][4], claim)
            self.assertEqual(receipt(trace, confirm)["details"][2][0][2], claim)
            self.assertEqual(receipt(trace, confirm + 1)["details"][1], [])
            self.assertEqual(receipt(trace, confirm + 3)["details"][1][4][1][1][2], claim)
            self.check_reductions(host, host.initial, grant=grant, note=confirm + 2)
            if os.getenv("MORK_BIN"):
                cases = [(facts, decision), *broken_relay_evidence(facts)]
                counts = compare_actions(Path(os.environ["MORK_BIN"]), f"model_spend_{rule}.mm2", cases)
                self.assertEqual(counts, expected)
        baseline, _, trace = self.reported(RACE, fixture=Host, report="model_spend")
        tables[RACE] = baseline, eligible_probe(trace)
        self.check_walk_costs(tables)

    def check_walk_costs(self, tables):
        def costs(scenario):
            rows, probe = tables[scenario]
            # The winner's confirmation and the closed SpendPast come after both walks.
            price = {b: cost for b, _, kind, _, cost, *_ in rows if kind not in ("ModelStarted", "Ignored")}
            starts = {kind: cost for _, _, kind, _, cost, *_ in rows if kind in ("ModelStarted", "Ignored")}
            confirm = next(b for b, _, kind, *_ in rows if b > probe and kind == "QueryAttempt")
            first = sum(price[b] for b in range(6, 20))
            second = sum(price[b] for b in range(probe + 1, confirm) if b in price)
            probes = price[4], price[5], sum(price[b] for b in range(20, probe + 1))
            rest = [price[2], price[3], *probes, starts["ModelStarted"], *(price[confirm + i] for i in range(4))]
            refused = starts.get("Ignored", 0)
            self.assertEqual(price[1] + first + second + refused + sum(rest), sum(r[4] for r in rows))
            return (price[1], first, second, refused), probes, rest

        old, probes, other = costs(RACE)
        self.assertEqual(old, (1507681, 4828623, 4828806, 342975))
        self.assertEqual(probes, (260453, 260710, 260735))
        full, probes, rest = costs(FULL)
        self.assertEqual(full, (1512147, 5319135, 5319509, 345865))
        self.assertEqual(probes, (263797, 263874, 264268))
        self.assertEqual(sum(rest) - sum(other), 32748)
        stop, probes, rest = costs(STOP)
        self.assertEqual(stop, (1518573, 5319664, 1932793, 0))
        self.assertEqual(probes, (264028, 263916, 264310))
        self.assertEqual([x - y for x, y in zip(rest, other, strict=True)],
                         [3106, 3571, 3575, 3206, 3575, 3369, 3386, 3389, 3420, 3458])
        self.assertEqual(sum(rest) - sum(other), 34055)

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
            self.check_reductions(host, host.initial, grant=35, note=38)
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
        self.check_reductions(host, host.initial, grant=23, note=27)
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

    def test_waiting_probes_shift_both_walks_and_either_carried_start(self):
        cases = {FULL: [], STOP: []}
        for extra in range(1, model_clients.WINDOW + 1):
            for scenario, reverse in ((FULL, False), (FULL, True), (STOP, False)):
                host = delayed_host(scenario, extra, reverse)
                result = host.run(scenario)
                trace = host.trace
                self.assertEqual(host.replay(result, trace), result)
                probe = eligible_probe(trace)
                self.assertEqual(probe, 20 + extra)
                self.assertEqual(receipt(trace, probe - 1)["height"], result["through"])
                self.assertEqual(receipt(trace, probe)["height"], result["through"] + 1)
                if scenario == FULL:
                    batch = probe + 15
                    self.assertEqual(result["observations"], 40 + extra)
                    self.assertEqual(result["queue"], 1 + reverse)
                    self.assertEqual(receipt(trace, batch, 2 - reverse)["height"],
                                     receipt(trace, batch, 1 + reverse)["height"] + 4)
                    facts, decision = observations(trace, RACE)
                else:
                    batch = probe + 3
                    self.assertEqual((result["observations"], result["loser_reads"]), (28 + extra, 3))
                    self.assertEqual(host.commands[batch + 1, 1], host.commands[8, 1])
                    self.assertEqual(receipt(trace, batch + 1)["details"], [row(trace, batch + 1)["deploy"], []])
                    facts, decision = stop_evidence(host)
                self.assertEqual(result["start"], row(trace, batch, 1 + reverse)["deploy"])
                self.check_reductions(host, host.initial, grant=batch, note=host.batch - 1)
                cases[scenario].append((facts, decision))
                cases[scenario].extend(broken_relay_evidence(facts))
        if os.getenv("MORK_BIN"):
            for scenario, rule, outcome, count in ((FULL, "race", "Noted", 2 * model_clients.WINDOW),
                                                    (STOP, "page_stop", "Stopped", model_clients.WINDOW)):
                counts = compare_actions(Path(os.environ["MORK_BIN"]), f"model_spend_{rule}.mm2", cases[scenario])
                self.assertEqual(counts, {outcome: count, "withheld": len(cases[scenario]) - count})

    def test_no_skipping_a_changed_or_already_eligible_probe(self):
        host = delayed_host(STOP, model_clients.WINDOW)
        result = host.run(STOP)
        for fault in ("writer", "job", "height"):
            trace = deepcopy(host.trace)
            for view in row(trace, 21)["views"].values():
                reply, = view["receipts"]
                if fault == "writer":
                    reply["details"][0] = row(trace, 20)["deploy"]
                elif fault == "job":
                    reply["details"][2][0][2] = ["clientA", "rival", reply["height"]]
                else:
                    reply["height"] = reply["details"][1] = result["through"] + 1
            with self.subTest(fault=fault), self.assertRaisesRegex(ValueError, "waiting probe|eligible probe"):
                eligible_probe(trace)
            with self.assertRaises(ValueError):
                host.replay(result, trace)

    def lose_reply(self, handler, request, writer):
        body = model_body.response_bytes(model_body.reports(writer)[0])
        with TemporaryDirectory() as tmp:
            log = Path(tmp) / "arrivals"
            with patch.object(handler, "send_response", side_effect=ConnectionResetError), \
                    self.assertRaises(ConnectionResetError):
                helpers.exchange_bytes(handler, log, **request, response_body=body)
            self.assertTrue(query_start_worker.matches_bytes(helpers.read(log), request, body, status=200))

    def test_winner_disappears_on_either_side_of_acceptance_after_b_stops(self):
        cases = []
        for extra in (0, model_clients.WINDOW):
            outcomes = []
            for accepted in (False, True):
                host = delayed_host(STOP, extra)
                handler = helpers.provider_handler(CHECKOUT)
                request = None

                def interrupt(script, through, index, live, won, writer):
                    nonlocal request
                    self.assertEqual(index, 0)
                    request = live.send((writer, won, script.read("clientA")))
                    if accepted:
                        self.lose_reply(handler, request, writer)
                    raise InterruptedError("lost client A")

                with patch.object(guarded.Script, "finish", interrupt), self.assertRaisesRegex(
                        InterruptedError, "lost client A"):
                    host.run(STOP)
                grant = eligible_probe(host.trace) + 3
                self.assertEqual(host.batch, grant + 2)
                self.assertEqual(receipt(host.trace, grant + 1)["details"][1], [])
                self.check_reductions(host, host.initial, grant=grant, note=None)

                # A replacement has neither client journal, the request nor the handler log.
                reads = Pages(host.state, 21000)
                proof = model_spend_audit.recover(RUN, reads, [], capacity=model_repair_race.CAPACITY)
                self.assertEqual((len(reads.commands), proof["head"], proof["spent"]), (18, 14, 1))
                self.assertEqual(proof["key"], [row(host.trace, b)["deploy"] for b in (3, grant)])
                self.assertEqual(proof["target"], [13, *host.state[5][13][0]])
                self.assertEqual([v[2][0] for c, v in zip(reads.commands, reads.views) if c[0] == "RepairPage"],
                                 [12, 10, 9])
                self.assertEqual(proof["request_body"], request["payload"].hex())
                self.assertEqual((proof["client"], proof["status"], proof["provider"]), ("clientA", "Unreported", None))
                self.assertTrue({"command", "note", "report", "client_response"}.isdisjoint(proof))
                self.check_restart(host, grant)
                self.assertEqual(handler.served, int(accepted))
                outcomes.append((host.trace, reads.views, proof))
                facts, expected = stop_evidence(host, interruption=(request, proof))
                cases.append((facts, expected))
                cases.extend(broken_relay_evidence(facts))
            self.assertEqual(*outcomes)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_page_stop.mm2", cases)
            self.assertEqual(counts, dict(Unreported=4, withheld=len(cases) - 4))

    def check_restart(self, host, grant):
        saved = host.commands[grant, 1]
        self.assertEqual(issue(guarded.MODEL, host.state, "agent", ["Step"], "early", 21099),
                         ("Ignored", host.state, ["Quiet"], []))
        for client in model_clients.CLIENTS:
            ref = f"restart-{client}"
            kind, same, effect, details = issue(guarded.MODEL, host.state, client, ["QueryAttempt"], ref, 21100)
            self.assertEqual((kind, same, effect), ("QueryAttempt", host.state, ["Quiet"]))
            reply = model_flat.pack(dict(run=RUN, kind=kind, effect=effect, details=details))
            before = dict(receipt=reply, run=RUN, client=client, read=ref, records=[])
            with self.assertRaisesRegex(ValueError, "missing unclaimed Ask"):
                next(model_spend_page.live_start(before, self.fail, capacity=model_repair_race.CAPACITY, fresh=True))
            self.assertEqual(issue(guarded.MODEL, host.state, client, saved, f"retry-{client}", 21101),
                             ("Ignored", host.state, ["Quiet"], []))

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
