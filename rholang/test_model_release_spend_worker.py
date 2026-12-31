"""Recover the second released Ask with neither key, cache nor client journal."""
from copy import deepcopy
from itertools import product
import json
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, model_body, model_clients, model_flat, model_release_refusal,
               model_release_spend as spend, model_release_spend_worker as worker, model_repair_race as race)
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, SpendFixture, start
from .test_model_return import broken_relay_evidence


class Reads:
    """Use Spend's sealed sends and real command alphabet throughout the walk."""
    def __init__(self, state, height=3150, edit=None):
        self.state, self.height, self.edit = state, height, edit
        self.commands, self.views = [], []

    def __call__(self, commands):
        (role, command), = commands
        assert role == "runner"
        at = self.height + len(self.commands)
        ref = f"peek-{at}"
        kind, same, effect, details = issue(spend.MODEL, self.state, role, command, ref, at)
        assert same == self.state and effect == ["Quiet"]
        reply = model_flat.pack(dict(run=RUN, kind=kind, height=at, effect=effect, details=details))
        if self.edit:
            self.edit(command, reply)
        self.commands.append(command)
        self.views.append(reply["details"][1])
        return [(reply, ref)]


def facts(first, resumed, second, pages, before, reads, warm, cold):
    """Intern structured terms by exact value. Each comparison has its own MM2 view."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def checkpoint(record):
        _, (_, _, (_, _, (_, _, _, (_, cursor)))), _, _ = record
        return atom(cursor)

    def written(state):
        count, key, saved, _ = model_flat.pack(state[4])
        _, _, record, body = model_flat.pack(state[5][count])
        owner, closed, command = saved[key[1]][1]
        return ("Written", str(count), atom(key), atom([key[0], record, [], body]),
                owner, atom([closed, command]), checkpoint(record))

    def found(view):
        _, (slot, *key), _, previous, entry, (owner, closed, command), _, _ = view
        return ("Found", str(slot), atom(key), atom(entry), owner,
                atom([closed, command]), checkpoint(entry[1]), atom(previous))

    head, release, page, earlier = reads.views[:4]
    _, _, count, link, entry = head
    _, _, (position, *winner), (cursor, rows), (_, pair) = page
    _, _, (prior, *old), (tail, _), _ = earlier
    _, _, assignment, _, offer, *_ = pair[-1]
    actual, _, note, _ = model_flat.pack(resumed[5][12])
    pause, original = pages[12]
    _, _, (_, _, (_, (_, n), (_, _, (_, _, ask), (_, root)))) = before["receipt"]["details"]

    def request(tag, data):
        metadata = json.loads(data["payload"])["metadata"]
        return tag, data["request_id"], metadata["start"], metadata["assignment"][2][0], atom(data["payload"].hex())

    return [
        written(first), written(second), found(pair), found(release),
        ("Answer", first[6][3][-1], atom(actual), atom(note[1]), atom(note[4])),
        ("Confirmed", str(position), atom(winner), atom(pair[1][1:]), atom(assignment), atom(offer), atom(cursor), atom(rows)),
        ("Pause", atom(pause), atom(original[-1]), atom(original[1][2][1][2]), atom(original)),
        ("Earlier", str(prior), atom(old), atom(tail)),
        ("Head", str(count), atom(entry[3][1][3]), atom(entry), atom(link)),
        ("Woke", second[6][3][-1], release[-1][1], checkpoint(release[4][1])),
        ("Ask", str(n), ask, atom(root)),
        request("Granted", warm), request("Rebuilt", cold),
    ]


class SpendWalkTests(SpendFixture):
    def test_emitted_peeks_and_spend_use_the_same_key(self):
        source = spend.MODEL.install(RUN, model_clients.KEYS, preferred=A)
        for name, old, new in (
            ("entry", "lookupNote!(index, target, *loaded)", "lookupNote!(index, [], *loaded)"),
            ("entry", "index, target, height, journal.nth(2), *result", "index, [], height, journal.nth(2), *result"),
            ("resolvedNote", 'original.nth(1), start, report, "owner"', 'original.nth(1), start, ask, "owner"'),
            ("resolvedNote", "index.nth(0) - position", "0"),
            ("releasePhase", 'facts.nth(4) == ["Model", ["Number", (n + 1)]]', "true"),
            ("readSuccessor", "spent == budget", "true"),
            ("entry", 'height, job, store.nth(1), facts.nth(2)', 'height, waiting, store.nth(1), facts.nth(2)'),
            ("entry", "if (valid) { govern!", "if (true) { govern!"),
            ("checkSpend", "journal.nth(2)", "journal.nth(1)"),
            ("checkSpend", "decision == owner", "true"),
        ):
            offset = source.index(f"contract {name}(")
            with self.subTest(name=name, old=old):
                self.assertIn(old, source[offset:].split("contract ", 2)[1])
                with self.assertRaisesRegex(ValueError, "Spend guard"):
                    check_replies.check(source[:offset] + source[offset:].replace(old, new, 1))

    def path(self, mode="Replace", one=A, two=B, three=A):
        initial, cache = self.prefix[mode]
        pages = cache.copy()
        first = self.wake(initial, one, 31, 2900, pages)
        resumed = self.complete(first, two, 2920, pages)
        held, released, awake = self.release_path(resumed, three, 34, 3100, pages)
        return pages, first, resumed, held, released, awake

    def test_two_peeks_and_the_original_pause_writes(self):
        cases = []
        for mode, one, two, three in product(self.prefix, (A, B), (A, B), (A, B)):
            pages, first, resumed, held, released, awake = self.path(mode, one, two, three)
            with self.assertRaisesRegex(ValueError, "missing pinned release"):
                worker.discover(RUN, Reads(held), [])
            for state, phase in ((released, "Released"), (awake, "Ask")):
                reads = Reads(state)
                view, _ = worker.discover(RUN, reads, [])
                pin = [13, "q34", "s34"]
                self.assertEqual(reads.commands, [["ModelHistory", []], ["ReleaseHistory", pin]])
                for target in (pin, phase):
                    expected = model_release_refusal.read_release(state[:8], RUN, target, 3151)
                    self.assertEqual(view, model_flat.pack(expected))
                self.assertEqual((view[5][0], view[-1][0]), ("release34", phase))

            for client in (A, B):
                before = self.observe(awake, client, "client", 3149)
                reads = Reads(awake)
                live = worker.live_start(before, reads, capacity=race.CAPACITY)
                self.assertEqual(next(live), start(awake))
                self.assertEqual(len(reads.commands), 15)
                self.assertEqual(reads.commands[2], ["RepairPage", pages[12][0], [12, "wake31", "s32"]])
                self.assertEqual([row[2][0] for row in reads.views[2:5]], [12, 10, 9])
                self.assertEqual([row[4][0] for row in reads.views[2:5]], ["Successor", "Delivery", "Lesson"])
                won, verdict, warm = self.warm_grant(awake, client, 3180, pages)
                cold = live.send(verdict)
                live.close()
                self.assertEqual(cold, warm)
                self.assertEqual(won[4][3], ["e34", 2, 2, ["wake34", "s35"], []])
                evidence = facts(first, resumed, awake, pages, before, reads, warm, cold)
                cases.append((evidence, ("Matched", "release31", "release34", "wake34", "s35")))
                cases.extend(broken_relay_evidence(evidence))
                # Exchange two genuine decisions, preserving both reports.
                i, j = [index for index, row in enumerate(evidence) if row[0] == "Found"]
                swapped = evidence.copy()
                for here, other in ((i, j), (j, i)):
                    row = evidence[here]
                    swapped[here] = row[:4] + evidence[other][4:6] + row[6:]
                cases.append((swapped, None))
        self.assertEqual(len(cases), 32 * (1 + 75 + 1))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_walk.mm2", cases)
            self.assertEqual(counts, dict(Matched=32, withheld=len(cases) - 32))

    def test_late_answer_between_peeks_changes_no_grant(self):
        pages, *_, awake = self.path()
        before = self.observe(awake, B, "client", 3149)
        late = ["AnswerModel", ["Number", 34], "e34", "q34", [awake[1][1], "Compact1"], "s34",
                ["Wants", "open_tasks"], model_body.reports("s34")[0]]
        saved = self.apply(awake, A, late, "late34", 3151, "LateAnswer")
        self.assertEqual(saved[:3], awake[:3])
        reads = Reads(awake)

        def advance(commands):
            if len(reads.commands) == 1:
                reads.state = saved
            return reads(commands)

        live = worker.live_start(before, advance, capacity=race.CAPACITY)
        self.assertEqual(next(live), start(awake))
        self.assertEqual(reads.views[1][6], ["late34", 3151, late[-1]])
        _, verdict, warm = self.warm_grant(saved, B, 3180, pages)
        self.assertEqual(live.send(verdict), warm)
        live.close()

    def test_neither_decision_can_stand_in_for_the_other(self):
        for mode, client in product(self.prefix, (A, B)):
            *_, awake = self.path(mode)
            opening = self.observe(awake, client, "client", 3149)
            for grant, other in (("s31", "s34"), ("s34", "s31")):
                for remove in (True, False):
                    changed = deepcopy(awake)
                    saved = changed[4][2]
                    if remove:
                        del saved[grant]
                    else:
                        saved[grant] = saved[other]
                    reads = Reads(changed)
                    with self.subTest(grant=grant, remove=remove), self.assertRaises(ValueError):
                        next(worker.live_start(opening, reads, capacity=race.CAPACITY))
                    self.assertEqual(len(reads.commands), 2 if grant == "s34" else 3)
                    if grant == "s34":
                        # The client might already have finished reading. Spend
                        # must still check the current decision at settlement.
                        live = worker.live_start(opening, Reads(awake), capacity=race.CAPACITY)
                        command = next(live)
                        self.apply(changed, client, command, "lost", 3180, "Ignored")
                        live.close()

    def test_one_winner_at_every_interruption(self):
        for client, rival in ((A, B), (B, A)):
            *_, awake = self.path()
            before = self.observe(awake, client, "reader", 3149)
            for cut in range(16):
                reads = Reads(awake)
                won = self.apply(awake, rival, start(awake), "peer", 3150 + cut, "ModelStarted")

                def advance(commands):
                    if len(reads.commands) == cut:
                        reads.state = won
                    return reads(commands)

                live = worker.live_start(before, advance, capacity=race.CAPACITY)
                if cut < 2:
                    # The pinned observation already names the other winner.
                    with self.assertRaises(ValueError):
                        next(live)
                    self.assertEqual(len(reads.commands), 2)
                    continue
                command = next(live)
                self.assertEqual(len(reads.commands), 15)
                kind, same, effect, details = issue(spend.MODEL, won, client, command, "loser", 3180)
                self.assertEqual((kind, same, effect, details), ("Ignored", won, ["Quiet"], []))
                verdict = model_flat.pack(dict(run=RUN, kind=kind, state=same[:3], effect=effect, details=details))
                after = self.observe(won, client, "after", 3181)
                with self.assertRaises(ValueError):
                    live.send(("loser", verdict, after))
                self.assertEqual(won[4][3], ["e34", 2, 2, ["wake34", "peer"], []])

    def test_cannot_splice_a_different_report_or_an_older_page(self):
        *_, awake = self.path()
        before = self.observe(awake, B, "client", 3149)
        for name, path, value in (
            ("ModelHistory", (2,), 12), ("ModelHistory", (3, 0), "other"),
            ("ModelHistory", (4, 1, 1, 2, 1, 1), 33), ("ModelHistory", (4, 3, 1, 1), True),
            ("ReleaseHistory", (1, 1), "q31"), ("ReleaseHistory", (2,), 14),
            ("ReleaseHistory", (3, 0), "q31"), ("ReleaseHistory", (4, 1, 2), "report"),
            ("ReleaseHistory", (5, 0), "release31"), ("ReleaseHistory", (5, 1), 3110),
            ("ReleaseHistory", (5, 2, 6), "r31"), ("ReleaseHistory", (7, 1), "wake31"),
            ("ReleaseHistory", (7, 3, 1), 2), ("RepairPage", (1,), 12),
            ("RepairPage", (2, 2), "s31"), ("RepairPage", (4, 1, 5, 0), "release34"),
        ):
            def corrupt(command, reply):
                if command[0] == name and (name != "RepairPage" or command[1][1] == 12):
                    item = reply["details"][1]
                    for i in path[:-1]:
                        item = item[i]
                    item[path[-1]] = value

            with self.subTest(name=name, path=path), self.assertRaises(ValueError):
                next(worker.live_start(before, Reads(awake, edit=corrupt), capacity=race.CAPACITY))

        # Reusing the first receipt buffer while filling the next one
        # must not turn a changed grant into an apparent agreement.
        reads = Reads(awake)

        def reuse(commands):
            reply, = reads(commands)
            if len(reads.views) == 2:
                for view in reads.views:
                    view[4][1][1][0][2][0] = B
            return [reply]

        with self.assertRaises(ValueError):
            next(worker.live_start(before, reuse, capacity=race.CAPACITY))
