"""Lose both client journals after Start or NoReply. Keep the measured Spend installation."""
import ast
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
import re

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, model_allowance, model_body, model_claim, model_clients, model_encoding_worker, model_flat,
               model_past_repair_worker as general, model_spend_confirmation as joined,
               model_release_spend as spend, model_repair_race as race, model_spend_audit as audit,
               test_model_past_worker, test_model_release_spend_worker as walks)
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, SpendFixture, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_race import Host, RACE, RELEASE
from .test_trial_check import receipt


def comparison(won, held, request, reads, proof):
    """Compare the original writes with two independent cold observations."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    _, _, (_, (_, event, step), _, _, (client, start_id, _), _), _, (_, _, saved, debit) = model_flat.pack(won[:5])
    n = str(request["attempt"] - 1)
    status, report = ("Held", atom(held[2][4:6])) if held else ("Unreported", "None")
    observed = "None"
    if "report" in proof:
        writer, lost, (kind,) = proof["report"]
        observed = f"({kind} {atom([writer, lost])})"
    outcomes = [
        ("Grant", n, event, step, start_id, client, atom(request["payload"].hex())),
        ("Debit", debit[0], str(debit[1]), str(debit[2]), *debit[3]),
        ("Outcome", step, start_id, status, report),
        ("Observed", str(proof["number"]), str(proof["spent"]), str(proof["head"]), proof["status"], observed),
        ("Recovered", str(proof["number"]), proof["event"], *proof["key"], proof["client"],
         atom(proof["request_body"]), "Unknown" if proof["provider"] is None else "Known"),
    ]
    page = next(view for cmd, view in zip(reads.commands, reads.views)
                if cmd[0] == "RepairPage" and view[2][0] == 12)
    early = page[4][1]
    for slot, pin, decision in ((11, early[1], early[5]), (13, proof["target"], proof["decision"])):
        key = won[5][slot][0]
        outcomes.append(("Written", str(slot), atom(key), atom(saved[key[1]][1])))
        outcomes.append(("Checked", str(pin[0]), atom(pin[1:]), atom(decision)))
    return outcomes, (status, atom(won[5][11][0]), atom(won[5][13][0]), step, start_id, report)


def confirmation_cases(won, reads):
    """Compare the joint reply with the independent Start and the following PastPage."""
    _, (_, event, ask), _, _, (_, start_id, _), _ = won[2]
    claim, (_, (step, record, (_, send, _), _)), (_, sender, held, owner) = reads.views[1]
    kind, _, head, previous, (source, spent, cap, key, _), (_, _, (_, (_, n), _)) = claim
    offer = record[4]
    page, rows = reads.views[3]
    _, _, (_, (_, _, accepted, writer), hold, confirmed) = rows[1]
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    facts = [
        ("FirstGrant", str(n), event, ask, start_id),
        (kind, str(head), atom(previous), source, str(spent), str(cap), *key),
        ("Previous", str(offer[4][1]), atom([step, record[1][2][1]]), atom(offer), send),
        ("Private", sender, held, owner),
        ("Accepted", str(page[1]), atom(accepted), writer, hold, confirmed),
    ]
    yield facts, ("Confirmed", ask, start_id, send, confirmed)
    yield from broken_relay_evidence(facts)


class ConfirmedReads(walks.Reads):
    model = joined.MODEL


def emitted_confirmation(source):
    """Interpret just the three emitted patterns, guards and reply. Supply the two existing lookup tables."""
    source = source.split("contract spendConfirmation(", 1)[1].split("contract entry(", 1)[0]

    def parse(text):
        return ast.parse(" ".join(text.split()), mode="eval").body

    patterns = [parse(s) for s in re.findall(r"match [^{]+\{\s*(\[.*?\]) =>", source, re.S)]
    guards = [parse(s) for s in re.findall(r"if \((.*?)\) \{", source, re.S)]
    answer, = [parse(s) for s in re.findall(r"out!\((\[claim,.*?\])\)", source)]
    if len(patterns) != 3 or len(guards) != 3:
        raise ValueError("unexpected Spend confirmation clauses")

    def evaluate(state, height):
        _, store, job, _, index, slots, _, _, confirmations, _ = state
        names = {"store": model_flat.pack(store)}

        def bind(node, value):
            if isinstance(node, ast.Name):
                if node.id != "_":
                    if node.id in names:
                        raise ValueError("repeated binder")
                    names[node.id] = value
                return True
            if isinstance(node, ast.Constant):
                return node.value == value
            return (isinstance(node, ast.List) and isinstance(value, list) and len(node.elts) == len(value)
                    and all(bind(n, v) for n, v in zip(node.elts, value)))

        def read(node):
            match node:
                case ast.Name(id=name):
                    return names[name]
                case ast.Constant(value=value):
                    return value
                case ast.List(elts=items):
                    return [read(item) for item in items]
                case ast.BoolOp(op=ast.And(), values=terms):
                    return all(map(read, terms))
                case ast.BinOp(left=x, op=ast.Add(), right=y):
                    return read(x) + read(y)
                case ast.Call(func=ast.Attribute(value=x, attr="nth"), args=[i]):
                    return read(x)[read(i)]
                case ast.Compare(left=x, ops=[ast.Eq()], comparators=[y]):
                    return read(x) == read(y)
                case ast.Compare(left=x, ops=[ast.NotEq()], comparators=[y]):
                    return read(x) != read(y)
                case ast.Compare(left=x, ops=[ast.Gt()], comparators=[y]):
                    return read(x) > read(y)
            raise ValueError("unexpected Spend expression")

        def clause(i, value):
            return bind(patterns[i], value) and read(guards[i])

        if not clause(0, model_flat.pack([job, index])):
            return []
        names["claim"] = model_flat.pack(model_claim.snapshot(state[:6], names["step"], height))
        try:
            slot = model_allowance.lookup(index, slots, [])
        except KeyError:
            return None
        names["slot"] = model_flat.pack(slot)
        if not clause(1, [names["claim"], names["slot"]]):
            return []
        address = names["note"], names["winner"]
        if address not in confirmations:
            return None
        return read(answer) if clause(2, model_flat.pack(confirmations[address])) else []

    return evaluate


class SpendAuditTests(SpendFixture):
    def snapshots(self, n, mode="Replace", one=A, two=B, three=A, last=B):
        initial, cache = self.prefix[mode]
        pages = cache.copy()
        first = self.wake(initial, one, 31, 2900, pages)
        earlier = self.complete(first, two, 2920, pages)
        opened = self.wake(earlier, three, 34, 3100, pages)
        if n == 37:
            finished = self.complete(opened, last, 3180, pages)
            opened = self.open(finished, 37, 3200)
        client = last if n == 35 else one
        won, _, request = self.warm_grant(opened, client, 3240, pages)
        report = ["ReportModel", *start(opened)[1:], f"s{n}", ["NoReply"]]
        held = self.apply(won, client, report, f"r{n}", 3242, "ModelReported")
        return opened, won, held, request

    def recover(self, state, *, edit=None):
        reads = walks.Reads(state, 3250, edit)
        proof = audit.recover(RUN, reads, [], capacity=race.CAPACITY)
        return proof, reads

    def test_recover_both_spent_grants_against_the_pause_writes(self):
        cases, confirmations = [], []
        measured = "index.nth(0) - page, job" in spend.MODEL.install(RUN, model_clients.KEYS, preferred=A)
        for n, mode, one, two, three, last in product((35, 37), self.prefix, (A, B), (A, B), (A, B), (A, B)):
            opened, won, held, expected = self.snapshots(n, mode, one, two, three, last)
            for state in (won, held):
                proof, reads = self.recover(state)
                self.assertEqual(reads.commands[0], ["QueryAttempt"])
                self.assertEqual(len(reads.commands), (16 if n == 35 else 18) - int(state is held))
                self.assertEqual(proof["target"], [13, "q34", "s34"])
                self.assertEqual(proof["decision"], model_flat.pack(opened[4][2]["s34"][1]))
                self.assertEqual(proof["key"], state[4][3][3])
                self.assertEqual(proof["request_body"], expected["payload"].hex())
                self.assertIsNone(proof["provider"])
                confirmation = None if n == 35 else "PauseAndRecord" if state is held else "Pause"
                self.assertEqual(proof["confirmation"], confirmation)
                if n == 37 and state is won:
                    joint = ConfirmedReads(won, 3250)
                    checked = audit.recover(RUN, joint, [], capacity=race.CAPACITY, joined=True)
                    self.assertEqual(joint.commands[1], ["SpendConfirmation"])
                    self.assertEqual(len(joint.commands), 17)
                    confirmations.extend(confirmation_cases(won, joint))
                    self.assertEqual(checked, dict(proof, confirmation="PauseAndRecord", observed=3252))
                self.assertEqual(proof.get("report"), [f"r{n}", 3242, ["NoReply"]] if state is held else None)
                self.assertEqual([v[2][0] for c, v in zip(reads.commands, reads.views) if c[0] == "RepairPage"],
                                 [12, 10, 9])
                # The other reader uses a different first peek. Compare it only where it returns evidence.
                lookup = general.released if n == 35 else general.held if state is held else general.unreported
                other = walks.Reads(state, 3250)
                if measured:
                    with self.assertRaisesRegex(ValueError, "missing"):
                        lookup(RUN, other, [], capacity=race.CAPACITY)
                    self.assertEqual(other.views, [[]])
                else:
                    result = lookup(RUN, other, [], capacity=race.CAPACITY)
                    if n == 35:
                        self.assertEqual((result["decision"], result["target"]), (proof["decision"], proof["target"]))
                        result = result["second"]
                    for key in ("key", "client", "number", "request_body", "report", "late"):
                        self.assertEqual(result.get(key), proof.get(key))
                facts, action = comparison(won, held if state is held else None, expected, reads, proof)
                cases.append((facts, action))
                cases.extend(broken_relay_evidence(facts))
                if state is held:
                    empty = [(*fact[:-1], "None") if fact[0] in ("Observed", "Outcome") else fact
                             for fact in facts]
                    cases.append((empty, None))
                swapped = facts.copy()
                for i, j in ((-1, -3), (-3, -1)):
                    swapped[i] = (*facts[i][:-1], facts[j][-1])
                cases.append((swapped, None))
        self.assertEqual(len(cases), 128 * (1 + 48 + 1) + 64)
        self.assertEqual(len(confirmations), 32 * (1 + 28))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_audit.mm2", cases + confirmations)
            self.assertEqual(counts, dict(Unreported=64, Held=64, Confirmed=32, withheld=6336 + 896))

    def test_each_script_with_long_writers_and_a_lost_report_receipt(self):
        class Capture(Host):
            def submit(self, batch):
                result = super().submit(batch)
                if self.batch == confirm:
                    self.granted = deepcopy(self.state)
                return result

        for scenario, reverse, confirm in ((RELEASE, False, 27), (RACE, False, 36), (RACE, True, 36)):
            host = Capture(scenario, reverse=reverse)
            host.first = 20000
            result = host.run(scenario)
            ref, at, opened = receipt(host.trace, confirm)["details"]
            fields, _, (tag, number, _) = opened
            full, _ = race.Script(RUN, host.granted, None).warm(RUN, ref, at, opened)
            request = model_encoding_worker.reconstruct(RUN, test_model_past_worker.linked([tag, number, full]),
                                                         fields[:3], fields[3])
            self.assertEqual(len(request["payload"]), result["request_bytes"])
            if scenario == RELEASE:
                held = host.state
            else:
                report = ["ReportModel", *start(host.granted)[1:], result["start"], ["NoReply"]]
                held = self.apply(host.granted, result["winner"], report, host.deploy_id(51), 20296, "ModelReported")
            for state in (host.granted, held):
                proof = audit.recover(RUN, walks.Reads(state, 20320), [], capacity=race.CAPACITY)
                self.assertEqual(proof["request_body"], request["payload"].hex())
                self.assertEqual(proof["key"][1], result["start"])
                self.assertEqual(proof["status"], "Held" if state is held else "Unreported")
                if scenario == RACE and state is host.granted:
                    checked = audit.recover(RUN, ConfirmedReads(state, 20320), [], capacity=race.CAPACITY, joined=True)
                    self.assertEqual(checked, dict(proof, confirmation="PauseAndRecord", observed=20322))

    def test_report_arrives_at_every_cut_in_the_walk(self):
        for n, total, pin in ((35, 16, 3), (37, 18, 4)):
            opened, won, held, warm = self.snapshots(n)
            with self.assertRaisesRegex(ValueError, "spent grant"):
                self.recover(opened)
            for cut in range(total + 1):
                reads = walks.Reads(won, 3250)

                def advance(commands):
                    if len(reads.commands) == cut:
                        reads.state = held
                    return reads(commands)

                with self.subTest(n=n, cut=cut):
                    if 0 < cut < pin:
                        with self.assertRaises(ValueError):
                            audit.recover(RUN, advance, [], capacity=race.CAPACITY)
                    else:
                        proof = audit.recover(RUN, advance, [], capacity=race.CAPACITY)
                        self.assertEqual(proof["status"], "Held" if cut == 0 else "Unreported")
                        self.assertEqual(proof["request_body"], warm["payload"].hex())
            # Even a delayed copy with the original question cannot use the historical observation.
            for state, client in product((won, held), (A, B)):
                self.apply(state, client, start(opened), "again", 3300, "Ignored")

    def test_pause_and_private_copy_are_distinct_evidence(self):
        _, won, held, warm = self.snapshots(37)
        missing = deepcopy(won)
        del missing[-2]["note35", "send35"]
        proof, _ = self.recover(missing)
        self.assertEqual(proof["request_body"], warm["payload"].hex())
        self.assertEqual(proof["confirmation"], "Pause")
        self.assertIsNone(issue(joined.MODEL, missing, "runner", ["SpendConfirmation"], "wait", 3250))
        # At head 15 readRecorded can check slot 14. An allocated but missing address waits.
        missing = deepcopy(held)
        del missing[-2]["note35", "send35"]
        command = ["ReleaseHistory", "Held", [15, "q37", "s37"]]
        self.assertIsNone(issue(spend.MODEL, missing, "runner", command, "wait", 3250))
        # A new, distinct confirmation writer on the page alone can pass the
        # first walk. Only the private comparison or the original bytes expose it.
        for state in (won, held):
            changed = [*state[:-1], deepcopy(state[-1])]
            changed[-1][13][1][2][1][2][3] = "other-owner"
            if state is won:
                proof, _ = self.recover(changed)
                self.assertNotEqual(proof["request_body"], warm["payload"].hex())
                with self.assertRaises(ValueError):
                    audit.recover(RUN, ConfirmedReads(changed, 3250), [], capacity=race.CAPACITY, joined=True)
            else:
                with self.assertRaises(ValueError):
                    self.recover(changed)
            damaged = [*state[:-1], deepcopy(state[-1])]
            damaged[-1][13][1][2][1][2][3] = "owner32"
            with self.assertRaises(ValueError):
                self.recover(damaged)

    def test_a_late_answer_after_either_hold_is_evidence_only(self):
        for n in (35, 37):
            opened, _, held, warm = self.snapshots(n)
            writer = f"s{n}"
            answer = ["AnswerModel", *start(opened)[1:], writer, ["Wants", "open_tasks"], model_body.reports(writer)[0]]
            latest = self.apply(held, B if n == 35 else A, answer, "late", 3251, "LateAnswer")
            reads = walks.Reads(held, 3250)

            def advance(commands):
                if reads.commands:
                    reads.state = latest
                return reads(commands)

            proof = audit.recover(RUN, advance, [], capacity=race.CAPACITY)
            self.assertLess(proof["attempt_at"], proof["observed"])
            self.assertEqual(proof["late"], ["late", 3251, answer[-1]])
            self.assertEqual(proof["status"], "Held")
            self.assertEqual(proof["request_body"], warm["payload"].hex())
            self.assertIsNone(proof["provider"])

    def test_mismatched_owner_claim_page_or_report_stops_the_walk(self):
        for n in (35, 37):
            _, won, held, _ = self.snapshots(n)
            for state in (won, held):
                for key in ("s31", "s34"):
                    for remove in (False, True):
                        damaged = deepcopy(state)
                        saved = damaged[4][2]
                        if remove:
                            del saved[key]
                        else:
                            saved[key] = saved["s31" if key == "s34" else "s34"]
                        with self.subTest(n=n, state=state[2][0], key=key, remove=remove), self.assertRaises(ValueError):
                            self.recover(damaged)
                with self.assertRaises(ValueError):
                    audit.recover(RUN, walks.Reads(state, 3250), [], capacity=1024)
            for state, signal, path, value in (
                (won, "QueryAttempt", (2, 0, 2, 1), "s31"),
                (won, "QueryAttempt", (2, 2, 2, 3, 1, 1), 11),
                (won, "ModelHistory", (1, 3, 1), "s31"),
                (won, "ReleaseHistory", (1, 5, 2, 6), "r31"),
                (held, "QueryAttempt", (2, 0, 4), "r31"),
                (held, "QueryAttempt", (2, 1, 0, 0), "q31"),
                (held, "QueryAttempt", (2, 3, 1), True),
                (held, "ReleaseHistory", (1, 7, 4) if n == 35 else (1, 4, 7, 9, 2), "different"),
                (held, "RepairPage", (1, 4, 1, 5, 0), "release34"),
            ):
                def change(command, reply):
                    if command[0] == signal and (signal != "RepairPage" or command[1][1] == 12):
                        data = reply["details"]
                        for i in path[:-1]:
                            data = data[i]
                        data[path[-1]] = value

                with self.subTest(n=n, signal=signal, path=path), self.assertRaises(ValueError):
                    self.recover(state, edit=change)

    def test_joint_read_only_for_the_current_first_grant(self):
        opened, won, held, _ = self.snapshots(37)
        _, prior, earlier, _ = self.snapshots(35)

        def peek(state, role="runner"):
            return issue(joined.MODEL, state, role, ["SpendConfirmation"], "reader", 3251)

        for state in (opened, prior, earlier, held):
            self.assertEqual(peek(state), ("SpendConfirmation", state, ["Quiet"], ["reader", []]))
        for role in model_clients.KEYS.keys() - {"runner"}:
            self.assertEqual(peek(won, role), ("Ignored", won, ["Quiet"], []))
        before = deepcopy(won)
        kind, after, effect, (_, (claim, slot, confirmed)) = peek(won)
        self.assertEqual((kind, after, effect), ("SpendConfirmation", before, ["Quiet"]))
        self.assertEqual(claim, issue(spend.MODEL, won, "runner", ["ModelClaim", "q37"], "check", 3251)[3][1])
        self.assertEqual(slot, issue(spend.MODEL, won, "runner", ["ModelHistory", []], "check", 3251)[3][1][3:])
        self.assertEqual(confirmed, ["OwnerConfirmed", "send35", "hold35", "owner35"])
        missing = deepcopy(won)
        del missing[5][14]
        self.assertIsNone(peek(missing))
        for path, value in (
            ((4, 3, 1), 2), ((4, 3, 3, 0), "q34"), ((4, 1, 0), "q31"),
            ((5, 14, 2, 4, 3), "q31"), ((5, 14, 3, 1, 1), 1),
            ((-2, ("note35", "send35"), 2, 1, 3), "send32"),
        ):
            changed = [deepcopy(part) for part in won]
            dst = changed
            for k in path[:-1]:
                dst = dst[k]
            dst[path[-1]] = value
            with self.subTest(path=path):
                self.assertEqual(peek(changed)[3], ["reader", []])

    def test_no_fallback_if_the_grant_or_private_row_changes(self):
        _, won, held, request = self.snapshots(37)
        for path, value in (
            ((), []), ((0, 2), 13), ((0, 4, 1), True), ((0, 5, 0, 2, 0), B),
            ((1, 0, 1), "s31"), ((1, 1, 1, 1, 2, 1), "s32"), ((2,), None),
            ((2, 1), "send32"), ((2, 2), "hold32"), ((2, 3), "other-owner"),
        ):
            def change(command, reply):
                if command == ["SpendConfirmation"]:
                    dst = reply["details"]
                    *parents, last = (1, *path)
                    for k in parents:
                        dst = dst[k]
                    dst[last] = value

            reads = ConfirmedReads(won, 3250, change)
            with self.subTest(path=path), self.assertRaises(ValueError):
                audit.recover(RUN, reads, [], capacity=race.CAPACITY, joined=True)
            self.assertFalse({"ModelClaim", "ModelHistory"} & {c[0] for c in reads.commands})

        for cut in range(18):
            reads = ConfirmedReads(won, 3250)

            def advance(commands):
                if len(reads.commands) == cut:
                    reads.state = held
                return reads(commands)

            with self.subTest(cut=cut):
                if cut in (1, 2):
                    with self.assertRaises(ValueError):
                        audit.recover(RUN, advance, [], capacity=race.CAPACITY, joined=True)
                else:
                    proof = audit.recover(RUN, advance, [], capacity=race.CAPACITY, joined=True)
                    self.assertEqual(proof["status"], "Held" if cut == 0 else "Unreported")
                    self.assertEqual(proof["request_body"], request["payload"].hex())

    def test_emitted_confirmation_against_private_lookups(self):
        evaluate = emitted_confirmation(joined.MODEL.install(RUN, model_clients.KEYS, preferred=A))
        counts = Counter()

        def compare(state):
            actual = evaluate(state, 3251)
            expected = issue(joined.MODEL, state, "runner", ["SpendConfirmation"], "peek", 3251)
            self.assertEqual(actual, None if expected is None else model_flat.pack(expected[3][1]))
            counts["wait" if actual is None else "empty" if not actual else "confirmed"] += 1

        for mode, one, two, three, last in product(self.prefix, (A, B), (A, B), (A, B), (A, B)):
            opened, won, held, _ = self.snapshots(37, mode, one, two, three, last)
            for state in (opened, won, held):
                compare(state)
            for path, value in (
                ((4, 3, 1), 2), ((4, 3, 3, 0), "q34"), ((4, 1, 0), "q31"),
                ((5, 14, 2, 4, 3), "q31"), ((5, 14, 3, 1, 1), 1),
                ((-2, ("note35", "send35"), 2, 1, 3), "send32"), ((4, 2, "Send", 1), "other"),
                ((5, 14, 2, 4, 6), "other"), ((5, 14, 2, 4, 2), "e37"), ((5, 14, 2, 1, 2, 1), "s34"),
                ((5, 14, 2, 2), "wrong"), ((5, 14, 2, 4, 4), ["Zero"]),
            ):
                changed = [deepcopy(part) for part in won]
                leaf = changed
                for k in path[:-1]:
                    leaf = leaf[k]
                leaf[path[-1]] = value
                compare(changed)
            for table, key in ((5, 14), (-2, ("note35", "send35"))):
                missing = deepcopy(won)
                del missing[table][key]
                compare(missing)
        self.assertEqual(counts, dict(confirmed=32, empty=384, wait=128))

    def test_rendered_confirmation_requires_the_same_winner_and_note(self):
        original = spend.MODEL.install(RUN, model_clients.KEYS, preferred=A)
        source = joined.MODEL.install(RUN, model_clients.KEYS, preferred=A)
        self.assertNotIn("SpendConfirmation", original)
        start = source.index("contract spendConfirmation(")
        for old, new in (
            ("journal.nth(0)", "journal.nth(1)"), ("index, step, height", "index, old, height"),
            ("lookupNote!(index, []", "lookupNote!(index, debit"), ("page + count + 10", "page + page + 10"),
            ("answered + 2", "answered + 1"), ("old == ref", "true"),
            ("[old, first], []", "[first, old], []"), ("note, winner", "winner, note"),
            ("accepted ==", "accepted !="), ("winner, hold, owner", "winner, owner, hold"),
            ('actor == "runner"', 'actor == "clientA"'),
        ):
            offset = source.index('["SpendConfirmation"]]') if old.startswith("actor") else start
            self.assertIn(old, source[offset:])
            with self.subTest(old=old), self.assertRaisesRegex(ValueError, "Spend guard"):
                check_replies.check(source[:offset] + source[offset:].replace(old, new, 1))
