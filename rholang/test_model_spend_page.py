"""Interrupt the two cold Spend walks at every lookup. No dispatch."""
from contextlib import closing
from copy import deepcopy
from functools import partial
from itertools import product
import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, model_clients, model_flat, model_past_worker, model_release_spend_worker as worker,
               model_repair_race as race, model_spend_page as guarded, model_spend_race as spend, model_window)
from .test_activation_race import RUN, URI
from .test_model_past_repair import issue
from .test_model_release_race import compact_size, levels
from .test_model_release_spend import A, B, start
from .test_model_release_spend_worker import ColdFixture, Reads
from .test_model_return import broken_relay_evidence
from .test_model_spend_race import Host, RACE, RELEASE, TAIL
from .test_trial_check import receipt


class Pages(Reads):
    model = guarded.MODEL


def evidence(before, reads, original, won, warm, cold):
    """Each comparison gets the actual command, its response and the independent historical lookup."""
    symbols = {}

    def atom(term):
        return symbols.setdefault(encode(term), f"x{len(symbols)}")

    def fields(number, event, step, version):
        return str(number[1]), event, step, atom(version[0]), version[1]

    def request(tag, built):
        meta = json.loads(built["payload"])["metadata"]
        return tag, built["request_id"], meta["start"], meta["assignment"][2][0], atom(built["payload"].hex())

    (_, _, _, recipe), _, (_, number, (_, store, (_, event, step), _)) = before["receipt"]["details"][2]
    writer, n, source, ask, version, client, _ = won["details"]
    for command, view, earlier, history in zip(reads.commands[-13:], reads.views[-13:],
                                               original.commands[-13:], original.views[-13:], strict=True):
        _, requested, page = command
        observed, reader_step, *value = view
        match value:
            case [_, int(), target, [cursor, _], _]:
                returned = ["RepairPage", cursor, target]
            case [_, list() as target, int(), _, _]:
                returned = ["PastPair", target]
            case [cursor, _]:
                returned = ["PastPage", cursor]
            case _:
                raise ValueError("missing historical page")
        facts = [
            ("Open", *fields(number, event, step, [store[1], recipe])),
            ("Requested", *fields(*requested), atom(page)),
            ("Returned", str(observed[1]), reader_step, atom(returned), atom(value)),
            ("History", atom(earlier), atom(history)),
            (won["kind"], *fields(n, source, ask, version), client, writer),
            request("Granted", warm), request("Rebuilt", cold),
        ]
        yield facts, ("Compared", step, writer, atom(page))
        yield from broken_relay_evidence(facts)


class SpendPageTests(ColdFixture):
    def test_both_walks_finish_before_the_two_starts(self):
        # Claude's 09:58 report gives both settled Start heights. The other
        # heights and all writer IDs are synthetic, including the Release run.
        class LongHost(Host):
            def deploy_id(self, number):
                return str(number).zfill(140 if number == 21 or number % 2 == 0 else 142)

        routes = SimpleNamespace(fresh_start=partial(guarded.live_start, fresh=True),
                                 live_start=partial(guarded.live_start, fresh=False))
        self.enterContext(patch.object(model_window, "repaired", return_value=model_window.repaired(RUN)))
        for scenario, reverse in ((RELEASE, False), (RACE, False), (RACE, True)):
            heights = {(b, q): 21342 + 8 * b for b in range(2, 40) for q in (1, 2)}
            heights[35, 2 - reverse] += 4
            original = LongHost(scenario, heights=heights, reverse=reverse)
            expected = original.run(scenario)
            # Swap only the test harness. Keep the public replay names on their measured installations.
            with patch.multiple(spend, MODEL=guarded.MODEL, READS=(*spend.READS, "SpendPage"), worker=routes):
                host = LongHost(scenario, heights=heights, reverse=reverse)
                result = host.run(scenario)
                self.assertEqual(host.replay(result, host.trace), result)
            self.assertEqual(host.state, original.state)
            self.assertEqual(dict(result, heights=expected["heights"]), expected)
            for begin, end in ([(11, 25)] if scenario == RELEASE else [(6, 19), (21, 34)]):
                older = [receipt(original.trace, b) for b in range(begin, end + 1)]
                newer = [receipt(host.trace, b) for b in range(begin, end + 1)]
                self.assertEqual([r["kind"] for r in newer[-13:]], ["SpendPage"] * 13)
                self.assertEqual(sum(map(compact_size, newer)) - sum(map(compact_size, older)), 2074)
                self.assertEqual(max(map(levels, newer)), 17)
            if scenario == RACE:
                for probe in (5, 20):
                    self.assertEqual(receipt(host.trace, probe)["details"][2][0][2], [])
                    self.assertEqual(compact_size(receipt(host.trace, probe + 1)), 9894)
                for queue in (1, 2):
                    verdict = receipt(host.trace, 35, queue)
                    self.assertEqual(verdict["height"], heights[35, queue])
                    self.assertEqual(verdict["state"][2][4], [result["winner"], result["start"], 21622])

    def test_same_pages_and_winning_bytes_in_both_modes(self):
        cases = []
        for mode, one, two, three, last in product(self.prefix, (A, B), (A, B), (A, B), (A, B)):
            pages, _, _, awake, _, fresh = self.fresh(mode, one, two, three, last)
            for state, client in ((awake, last), (fresh, one)):
                before = self.observe(state, client, "input", 3210)
                reads, original = Pages(state, 3211), Reads(state, 3211)
                route = worker.fresh_start if state is fresh else worker.live_start
                with closing(guarded.live_start(before, reads, capacity=race.CAPACITY, fresh=state is fresh)) as live, \
                        closing(route(before, original, capacity=race.CAPACITY)) as old:
                    command = start(state)
                    self.assertEqual(next(live), command)
                    self.assertEqual(next(old), command)
                    self.assertEqual(reads.commands[:-13], [["SpendPast"]] if state is fresh else
                                     [["ModelHistory", []], ["ReleaseHistory", [13, "q34", "s34"]]])
                    self.assertEqual([c[0] for c in original.commands[-13:]], TAIL)
                    for i in range(-13, 0):
                        self.assertEqual(reads.commands[i], ["SpendPage", command[1:], original.commands[i]])
                        self.assertEqual(reads.views[i], [command[1], command[3], *original.views[i]])
                    prior = {i: pages[i] for i in state[-1]}
                    won, verdict, warm = self.warm_grant(state, client, 3240, prior)
                    self.assertEqual(won[4][3][3], [command[3], verdict[0]])
                    cold = live.send(verdict)
                    self.assertEqual(cold, warm)
                    self.assertEqual(old.send(verdict), warm)
                    cases.extend(evidence(before, reads, original, verdict[1], warm, cold))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_page.mm2", cases)
            self.assertEqual(counts, dict(Compared=64 * 13, withheld=64 * 13 * 39))

    def test_existing_claim_blocks_both_clients_before_any_history(self):
        _, _, _, awake, _, fresh = self.fresh()
        for state, client, winner in product((awake, fresh), (A, B), (A, B)):
            won = self.apply(state, winner, start(state), "winner", 3210, "ModelStarted")
            before = self.observe(won, client, "input", 3211)
            self.assertEqual(before["receipt"]["details"][2][0][2], [winner, "winner", 3210])
            old = worker.fresh_start if state is fresh else worker.live_start
            reads = Pages(won, 3212)
            for live in (old(before, reads, capacity=race.CAPACITY),
                         guarded.live_start(before, reads, capacity=race.CAPACITY, fresh=state is fresh)):
                with self.assertRaises(ValueError):
                    next(live)
            self.assertEqual(reads.commands, [])

    def test_each_wait_probe_can_see_a_claim(self):
        *_, state = self.fresh()
        through = state[2][3]
        # Let the clients see independent observations. The scripted race host
        # itself rejects a state change outside its own submission journal.
        for claim_at in (through - 1, through, through + 1):
            won = self.apply(state, A, start(state), "winner", claim_at, "ModelStarted")
            probes = []

            def read(role):
                if role != B:
                    return self.observe(state, role, role + "-read", through - 3)
                at = through - 1 + len(probes)
                probes.append(at)
                return self.observe(won if at >= claim_at else state, B, f"read-{at}", at)

            def client(before):
                self.assertEqual(before["client"], A)
                yield start(state)

            with self.assertRaisesRegex(ValueError, "question changed"):
                model_window.compete(through, read, self.fail, self.fail, open_client=client)
            self.assertEqual(probes, list(range(through - 1, claim_at + 1)))

    def test_rival_wins_at_each_boundary(self):
        _, _, _, awake, _, fresh = self.fresh()
        for state, (client, rival) in product((awake, fresh), ((A, B), (B, A))):
            first = 1 if state is fresh else 2
            before = self.observe(state, client, "input", 3210)
            for cut in range(first + 14):
                won = self.apply(state, rival, start(state), "winner", 3211 + cut, "ModelStarted")
                reads = Pages(state, 3211)

                def advance(commands):
                    if len(reads.commands) == cut:
                        reads.state = won
                    return reads(commands)

                live = guarded.live_start(before, advance, capacity=race.CAPACITY, fresh=state is fresh)
                if cut < first + 13:
                    with self.assertRaises(ValueError):
                        next(live)
                    self.assertEqual(len(reads.commands), max(first, cut + 1))
                    if cut >= first:
                        self.assertEqual((reads.commands[-1][0], reads.views[-1]), ("SpendPage", []))
                else:
                    command = next(live)
                    kind, same, effect, details = issue(guarded.MODEL, won, client, command, "loser", 3240)
                    self.assertEqual((kind, same, effect, details), ("Ignored", won, ["Quiet"], []))
                    receipt = model_flat.pack(dict(run=RUN, kind=kind, state=same[:3], effect=effect, details=details))
                    with self.assertRaises(ValueError):
                        live.send(("loser", receipt, self.observe(won, client, "after", 3241)))
                self.assertEqual(won[4][3][3], [start(state)[3], "winner"])

    def test_only_the_runner_can_read_an_open_page_and_stale_reads_never_wait(self):
        *_, state = self.fresh()
        before = self.observe(state, B, "input", 3210)
        reads = Pages(state, 3211)
        with closing(guarded.live_start(before, reads, capacity=race.CAPACITY, fresh=True)) as live:
            command = next(live)
        won = self.apply(state, A, command, "winner", 3240, "ModelStarted")
        lost = ["ReportModel", *command[1:], "winner", ["NoReply"]]
        held = self.apply(won, A, lost, "lost", 3241, "ModelReported")

        def peek(snapshot, signal, role="runner"):
            return issue(guarded.MODEL, snapshot, role, signal, "peek", 3250)

        for signal in reads.commands[1:]:
            _, pin, page = signal
            for role in model_clients.KEYS.keys() - {"runner"}:
                self.assertEqual(peek(state, signal, role), ("Ignored", state, ["Quiet"], []))
            for current in (won, held):
                self.assertEqual(peek(current, signal), ("SpendPage", current, ["Quiet"], ["peek", []]))
                self.assertTrue(peek(current, page)[3][1])  # Historical lookup remains available.
            for i, value in enumerate((["Number", 35], "old", "other", ["wrong", pin[3][1]])):
                changed = deepcopy(signal)
                changed[1][i] = value
                self.assertEqual(peek(state, changed)[3], ["peek", []])
            # Damage just the private address the selected lookup needs.
            # Matching reads wait. The spent case must return before that wait.
            store, key = (5, page[1][0]) if page[0] == "PastPair" else (-1, page[1][1])
            for current in (state, won):
                missing = deepcopy(current)
                del missing[store][key]
                self.assertIsNone(peek(missing, page))
                if current is state:
                    self.assertIsNone(peek(missing, signal))
                else:
                    self.assertEqual(peek(missing, signal)[3], ["peek", []])

    def test_page_and_question_cannot_be_relabelled(self):
        *_, state = self.fresh()
        before = self.observe(state, A, "input", 3210)
        for index, tag in enumerate(TAIL, 1):
            for field in range(3):
                def replace(command, reply):
                    if reply["height"] == 3211 + index:
                        self.assertEqual(command[2][0], tag)
                        view = reply["details"][1]
                        # Number, Step, or the cursor/target in the historical value.
                        index_in_view = {"RepairPage": 4, "PastPair": 3, "PastPage": 2}
                        view[field if field < 2 else index_in_view[tag]] = []

                reads = Pages(deepcopy(state), 3211, replace)
                with self.assertRaises(ValueError):
                    next(guarded.live_start(before, reads, capacity=race.CAPACITY, fresh=True))
                self.assertEqual(len(reads.commands), index + 1)

        pin = start(state)[1:]
        for bad in (["PastPage", ["Checkpoint", True, 2, "p"]], ["PastPair", [1, "q", ""]],
                    ["RepairPage", [], []], ["Step"], ["SpendPage", pin, ["PastPair", []]]):
            with self.assertRaises(ValueError):
                model_past_worker.command_term(RUN, URI, ["SpendPage", pin, bad])

    def test_rendered_guard_precedes_every_private_lookup(self):
        source = guarded.MODEL.install(RUN, model_clients.KEYS, preferred=A)
        self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
        for name, old, new in (
            ("entry", 'actor == "runner"', 'actor == "clientB"'),
            ("entry", "<<- cell & @index <<- archive", "<- cell & @index <<- archive"),
            ("entry", "index, pin, page, height", "index, page, pin, height"),
            ("spendPage", "facts.nth(4)", "facts.nth(2)"),
            ("spendPage", "_, [], recipe", "_, _, recipe"),
            ("spendPage", "input, step, [store", "step, input, [store"),
            ("spendPage", "store.nth(1)", "store.nth(0)"),
            ("spendPage", "cursor, target,", "target, cursor,"),
            ("spendPage", "index, target, height", "index, [], height"),
            ("spendPage", "cursor, *loaded", "pin, *loaded"),
            ("spendPage", "[number, step] ++ value", "[number, input] ++ value"),
        ):
            at = source.index('["SpendPage", pin, page]]') if name == "entry" else source.index("contract spendPage(")
            begin = source.index(old, at)
            changed = source[:begin] + new + source[begin + len(old):]
            with self.subTest(old=old), self.assertRaises(ValueError):
                check_replies.check(changed)
