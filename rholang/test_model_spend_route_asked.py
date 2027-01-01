"""Compare the first observation of Ask 43 with the Step, Pause writes and two grants."""
from copy import deepcopy
import json
import os
from pathlib import Path
from types import SimpleNamespace

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import check_replies, model_body, model_flat, model_spend_route_asked as asked
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_gslt import emitted
from .test_model_past_repair import issue
from .test_model_past_worker import linked
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_heard import IntakeFixture, Reads as Original
from .test_model_spend_route_pair import replace


class Reads(Original):
    model = asked.MODEL


def evidence(path, other, turn, reference, view, proof):
    """The independent oracle expands the Step's rows from the original Pause writes."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def trail(value):
        return atom(value) if value else "Empty"

    attempt, (before, request, journal), (cursor, page), _, history, _ = view
    fields, _, (_, (_, n), (_, store, (_, source, step), rows)) = attempt
    seen, current = proof["heard"], proof["asked"]
    at = str(reference.at)
    facts = [
        ("Step", at, str(reference.number), turn.source, reference.step, str(reference.height),
         atom(reference.fields), atom(reference.store), atom(reference.cursor)),
        ("Query", at, atom(reference.query)),
        ("Joint", str(history[0]), atom(attempt), str(n), source, step, atom(fields), atom(store), atom(rows[1])),
        ("Open", str(current["observed"]), str(current["number"]), current["source"], current["step"],
         str(current["asked"]), atom([*current["assignment"], current["recipe"]]),
         atom(current["context"][1]), atom(seen["checkpoint"])),
        ("Intake", request[1], atom(before[3][1][1]), trail(journal)),
        ("Seen", seen["source"], atom(seen["checkpoint"]), trail(seen["buffer"])),
        ("Pair", str(reference.pair[1][0]), str(reference.pair[1][1]), atom(reference.pair)),
        ("Pause", *map(atom, turn.page)),
        ("Archive", str(history[0]), str(history[1]), atom(view[3:]), atom(cursor), atom(page)),
        ("Unpaged", turn.source, reference.step, atom(reference.full), atom(reference.prompt)),
        ("Expanded", current["source"], current["step"], atom(current["context"]), atom(current["prompt"])),
    ]
    if turn.saved:
        facts.append(("Resume", turn.command[1][1], turn.writer, atom([turn.saved, turn.rows, []])))
        if journal:
            facts.append(("Buffered", journal[0][1], journal[1][4][1], step, trail(journal)))
    else:
        facts.append(("Event", turn.writer, str(turn.command[1][1]), turn.command[3]))
    for grant, key in ((path, "first"), (other, "second")):
        winner, (_, number), *_ = grant.receipt["details"]
        result = proof[key]
        facts.append(("Won", str(number), winner, atom(grant.request["payload"].hex())))
        facts.append(("Rebuilt", str(result["observed"]), str(result["number"]), result["status"], result["key"][1],
                      atom(result["request_body"]), str(result["spent"]), str(result["cap"]), result["destination"]))
    return facts, (turn.command[0], turn.source, reference.step,
                   path.receipt["details"][0], other.receipt["details"][0])


class AskedFixture(IntakeFixture):
    model = asked.MODEL
    pages = Reads

    def opened43(self, turn, step="ask43", height=21131):
        opened = self.apply(turn.state, "agent", ["Step"], step, height, "Ask")
        self.assertEqual(opened[4], turn.state[4])
        self.apply(opened, "agent", ["Step"], "loser", height, "Ignored")
        return opened

    def read(self, state, at=21132, role="runner"):
        return self.peek(state, role, at, "RouteAsked")

    def written(self, opened, step="ask43", height=21131, at=21132):
        facts, store, job = model_flat.pack(opened[:3])
        _, question, *fields = job
        self.assertEqual(question[2], step)
        rows = facts[3][1]
        cursor = rows[1]
        full = ["Context", store, question, deepcopy(rows)]
        while full[3][-1][0] == "Checkpoint":
            saved, chunk = model_flat.pack(opened[-1][full[3][-1][1]])
            self.assertEqual(saved, full[3][-1])
            full[3][-1:] = chunk
        query = model_flat.pack(self.peek(opened, at=at, kind="QueryAttempt")[3][2])
        pair = issue(self.model, opened, "runner", ["RoutePair", 18], "pair43", at)[3][1]
        return SimpleNamespace(number=facts[4][1][1], step=step, height=height, at=at, store=store, fields=fields,
                               cursor=cursor, full=full, prompt=json.dumps(linked(full)), query=query,
                               pair=model_flat.pack(pair))


class AskedTests(AskedFixture):
    def test_cold_process_matches_the_step_and_all_original_pause_writes(self):
        cases = []
        for (_, client, style), path in self.paths.items():
            for who in (A, B):
                late = None if who == client else (21034 if style else 21102)
                _, other, _, _, started = self.note41(path, client, who, 1 - style, late)
                for mode in ("Event", "Resume"):
                    turn = self.intake(started, mode)
                    opened = self.opened43(turn)
                    ref = self.written(opened)
                    reads, proof = fresh_recovery(opened, dict(capacity=CAPACITY), pages=Reads,
                                                  recover=asked.recover, height=ref.at)
                    self.assertEqual((len(reads.commands), reads.commands[0]), (17, ["RouteAsked"]))
                    attempt, header, page, *pair = reads.views[0]
                    self.assertEqual((attempt, page, pair), (ref.query, turn.page, ref.pair))
                    self.assertEqual(header[:2], model_flat.pack([turn.state[0], turn.state[2]]))
                    self.assertEqual(header[2], [turn.saved, turn.rows, []] if turn.saved else [])
                    self.assertEqual(proof["first"]["late"], ["late40", late, path.answer[-1]] if late else [])
                    for key, grant in (("first", path), ("second", other)):
                        self.assertEqual(proof[key]["request_body"], grant.request["payload"].hex())
                    current = proof["asked"]
                    self.assertEqual(current, dict(observed=ref.at, number=43, source=turn.source, step=ref.step,
                                                  asked=ref.height, assignment=ref.fields[:3], recipe=ref.fields[3],
                                                  context=ref.full, prompt=ref.prompt))
                    self.assertEqual(len(ref.full[3]), 71)
                    self.assertEqual(ref.full[3][:5], [["User", "query-send"], *turn.page[1][:-1]])
                    self.assertEqual(ref.full[3][5:], other.warm[3][1:])
                    self.compare_fresh(opened, reads.views[0], proof)
                    facts, expected = evidence(path, other, turn, ref, reads.views[0], proof)
                    cases.append((facts, expected))
                    cases.extend(broken_relay_evidence(facts))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_asked.mm2", cases)
            self.assertEqual(counts, dict(Event=16, Resume=16, withheld=2992))

    def compare_fresh(self, state, view, proof):
        attempt, _, page, _, history, (release, prior) = view
        _, (step, (_, fields, _, _, offer, prediction, noted), delivery, (body, debit)) = history[4]
        phase = ["Archived", step, fields, debit, offer, prediction, noted, body, delivery,
                 proof["second"]["delivery_status"]]
        fresh = model_flat.pack(self.peek(state, at=21132, kind="RouteFresh")[3][1])
        self.assertEqual(fresh, [attempt, page, [*release[:-1], phase], prior])
        self.assertEqual(fresh[:3], model_flat.pack(self.peek(state, at=21132, kind="SpendPast")[3][1]))
        self.assertEqual((release[1][0], prior[1][0]), (17, 15))

    def test_a_late_answer_and_new_grant_in_each_gap_cannot_change_the_observation(self):
        for (_, client, style), path in self.paths.items():
            who = B if client == A else A
            _, other, _, _, started = self.note41(path, client, who, 1 - style)
            for mode in ("Event", "Resume"):
                turn = self.intake(started, mode)
                opened = self.opened43(turn)
                expected = asked.recover(RUN, Reads(opened, 21132), [], capacity=CAPACITY)
                self.assertEqual(expected["first"]["late"], [])
                command = tagged(start(opened), other.route)
                fields = [*command[1:4], command[4][:2], "s43"]
                note = ["AnswerModel", *fields, ["Wants", "open_tasks"], model_body.reports("s43")[style]]
                report = ["ReportModel", *fields, ["NoReply"]]
                for gap in range(1, 17):
                    at = 21132 + gap
                    late = self.apply(opened, client, path.answer, "late40", at, "LateAnswer")
                    self.assertEqual(self.read(late, at)[3][1][5][0][6][:2], ["late40", at])
                    won = self.apply(late, who, command, "s43", at + 5, "ModelStarted")
                    self.assertEqual(won[4][3], [turn.source, 1, 2, ["ask43", "s43"], []])
                    self.assertEqual(self.read(won, at + 5)[3], ["peek", []])
                    self.apply(won, who, command, "repeat43", at + 6, "Ignored")
                    for signal, kind in ((note, "Note"), (report, "ModelReported")):
                        later = self.apply(won, who, signal, "outcome43", at + 7, kind)
                        self.assertEqual(self.read(later, at + 8)[3], ["peek", []])
                        reads = Reads(opened, 21132)

                        def advance(commands):
                            if len(reads.commands) == gap:
                                reads.state = later
                                reads.height += 8
                            return reads(commands)

                        with self.subTest(mode=mode, client=client, gap=gap, kind=kind):
                            self.assertEqual(asked.recover(RUN, advance, [], capacity=CAPACITY), expected)
                            self.assertEqual([r[2] for r in reads.views[1]], [19, 19] if gap == 1 else [18, 18])

    def test_only_the_winning_step_and_actual_buffer_path_support_the_comparison(self):
        cases = []
        for (_, client, style), path in self.paths.items():
            _, other, _, _, started = self.note41(path, client, client, 1 - style)
            for mode in ("Event", "Resume"):
                turn = self.intake(started, mode)
                opened = self.opened43(turn)
                ref = self.written(opened)
                # Two possible histories of the same input, each with a coherent witness.
                variants = [self.opened43(turn, step="another43"), self.opened43(turn, height=21130)]
                if mode == "Resume":
                    changed = self.intake(started, mode, local="different42", resume="another")
                    variants.extend([self.opened43(changed), [*opened[:7], [], *opened[8:]]])
                for state in variants:
                    reads = Reads(state, ref.at)
                    proof = asked.recover(RUN, reads, [], capacity=CAPACITY)
                    current = proof["asked"]
                    self.assertEqual(current["prompt"] == ref.prompt, current["step"] == ref.step)
                    facts, _ = evidence(path, other, turn, ref, reads.views[0], proof)
                    cases.append((facts, None))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_asked.mm2", cases)
            self.assertEqual(counts, dict(withheld=48))

    def test_only_an_open_model_job_can_answer(self):
        for (_, client, style), path in self.paths.items():
            for who in (A, B):
                _, _, _, _, started = self.note41(path, client, who, 1 - style)
                turn = self.intake(started, "Rollback")
                restored = self.opened43(turn)
                self.assertEqual(restored[2], ["Question", turn.source, "ask43"])
                for kind in ("RouteAsked", "RouteFresh", "SpendPast", "QueryAttempt"):
                    self.assertEqual(self.peek(restored, at=21132, kind=kind)[3][-1], [])
                with self.assertRaisesRegex(ValueError, "missing RouteAsked"):
                    asked.recover(RUN, Reads(restored, 21132), [], capacity=CAPACITY)
        for mode in ("Event", "Resume"):
            turn = self.intake(started, mode)
            self.assertEqual(self.read(turn.state)[3], ["peek", []])
            opened = self.opened43(turn)
            self.assertEqual(self.read(opened, 21130)[3], ["peek", []])
            self.assertEqual(self.peek(opened, at=21132)[3], ["peek", []])
            self.assertEqual(self.read(opened)[1:3], (opened, ["Quiet"]))
            for role in ("agent", "helper", "owner", A, B):
                self.assertEqual(self.read(opened, role=role), ("Ignored", opened, ["Quiet"], []))

    def test_first_check_rejects_mismatched_step_job_or_buffer(self):
        _, _, _, _, started = self.note41(self.paths["Buffer", B, 0], B, A, 1)
        for mode in ("Event", "Resume"):
            opened = self.opened43(self.intake(started, mode))
            for indices, wrong in (
                ((0, 3, 1, 1, 1), "different"), ((0, 4, 1), ["Zero"]),
                ((1, 4), []), ((2, 1, 1), "event40"), ((2, 1, 2), "ask40"), ((2, 2), B),
                ((2, 3), 21136), ((2, 4), [A, "s43", 21132]), ((2, 5), "Spaced1"),
                ((3,), {}), ((4, 3, 1), 1), ((5, "routes", 18, 4, 2), "West1"),
                ((6, 1), "other"), ((6, 2), 21130), ((6, 3, 1), "event40"),
                ((6, 4), "other"), ((6, 5), ["At", ["Zero"]]), ((7, 1, 5, 0), "Hear"),
                ((7, 1, 5, 1), "other" if mode == "Resume" else "ask43"),
                ((7, 1, 5, 2), 21130) if mode == "Resume" else ((7, 1, 3, 1), "pause42"),
            ):
                changed = [deepcopy(item) for item in opened]
                replace(changed, indices, wrong)
                with self.subTest(mode=mode, indices=indices):
                    self.assertEqual(self.read(changed)[3], ["peek", []])
            # Move Ask and its complete assignment together, before Resume
            # or even before the prior delivery. A consistent window alone is insufficient.
            early = deepcopy(opened)
            at = 21128 if mode == "Resume" else 21121
            early[6][2], early[2][3] = at, at + 4
            if mode == "Resume":
                early[7][1][-1][2] = at
            self.assertEqual(self.read(early)[3], ["peek", []])

    def test_missing_private_row_suspends_only_an_eligible_lookup(self):
        _, _, _, _, started = self.note41(self.paths["Event", A, 0], A, B, 1)
        opened = self.opened43(self.intake(started, "Resume"))
        for index, table, key in ((9, None, 15), (8, None, ("note41", "send41")), (5, "routes", 17),
                                  (5, "routes", 18), (5, None, 17), (5, None, 18), (5, "sends", 17)):
            changed = deepcopy(opened)
            target = changed[index]
            del (target[table] if table else target)[key]
            self.assertIsNone(self.read(changed))
            # The projected history and the private Step are parallel.
            changed[2][5] = "Spaced1"
            self.assertIsNone(self.read(changed))
            changed[2][4] = [A, "s43", 21132]
            self.assertEqual(self.read(changed)[3], ["peek", []])
        heights = []

        def timeout(commands):
            self.assertEqual(commands, [("runner", ["RouteAsked"])])
            raise TimeoutError

        with self.assertRaises(TimeoutError):
            asked.recover(RUN, timeout, heights, capacity=CAPACITY)
        self.assertEqual(heights, [])

    def test_worker_binds_attempt_prompt_and_writers_to_both_grants(self):
        _, _, _, _, started = self.note41(self.paths["Event", A, 0], A, B, 1)
        opened = self.opened43(self.intake(started, "Resume"))
        for indices, wrong in (
            ((0, 0, 0), "Either"), ((0, 0, 1), True), ((0, 0, 1), 21137), ((0, 0, 1), 21132),
            ((0, 0, 2), [A, "s43", 21132]), ((0, 0, 3), "Spaced1"), ((0, 1), "other"),
            ((0, 2, 1, 1), 44), ((0, 2, 2, 1, 4), []), ((0, 2, 2, 2, 1), "other"),
            ((0, 2, 2, 3, 0, 1), "different"), ((0, 2, 2, 3, 1, 3), "other"),
            ((1, 1, 1), "other"), ((1, 2, 1, 4, 2), 21132),
            ((2, 1, 2, 2), ["Ids", ["A", "D"]]), ((3, 4, 2), "West1"),
            ((4, 2), 19), ((4, 3, 4, 2), "East1"), ((5, 0, 2), 17),
            *(((0, 2, 2, 2, 2), writer) for writer in ("", "input43", "ask40", "s41", "local42",
                                                       "pause42", "resume43", "peek-21132", "peek-21148")),
        ):
            def edit(command, reply):
                if command == ["RouteAsked"]:
                    replace(reply["details"][1], indices, wrong)

            with self.subTest(indices=indices, wrong=wrong), self.assertRaises(ValueError):
                asked.recover(RUN, Reads(opened, 21132, edit), [], capacity=CAPACITY)
        for limit in (0, True, 1):
            with self.assertRaisesRegex(ValueError, "capacity"):
                asked.recover(RUN, Reads(opened, 21132), [], capacity=limit)

    def test_emitted_step_and_reader_guards(self):
        _, _, _, _, started = self.note41(self.paths["Buffer", B, 1], B, A, 0)
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        for mode in ("Event", "Resume", "Rollback"):
            turn = self.intake(started, mode)
            before = model_flat.pack(turn.state[0])
            after = model_flat.pack(self.opened43(turn)[0])
            matches = [row for arm in arms if (row := emitted(arm.strip(), "agent", before, ["Step"]))]
            self.assertEqual(matches, [["Ask", after, ["AskModel", ["Number", 43], before[3][1]], []]])
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, old, new in (
            ('["RouteAsked"]]', 'actor == "runner"', 'actor == "agent"'),
            ('["RouteAsked"]]', '@journal <<- cell', '@journal <- cell'),
            ('["RouteAsked"]]', '@index <<- archive', '@index <- archive'),
            ('["RouteAsked"]]', 'index, height, *result', 'index, 0, *result'),
            ("contract entry(", 'trackFollowing!(decisions.nth(1), kind', 'trackFollowing!(decisions.nth(1), "Ask"'),
            ("contract trackFollowing(", '["LateAnswer", _] => out!(prior)', ''),
            ("contract trackFollowing(", '["LateAnswer", _] => out!(prior)', '["LateAnswer", _] => out!([])'),
            ("contract routeAsked(", '"clientA", _, [], _', '"clientA", _, _, _'),
            ("contract routeAsked(", 'writer == step', 'true'),
            ("contract routeAsked(", 'source == event', 'true'),
            ("contract routeAsked(", 'repair == store.nth(1)', 'true'),
            ("contract routeAsked(", 'counter == ["At", number]', 'true'),
            ("contract routeAsked(", 'not (at > height)', 'true'),
            ("contract routeAsked(", '["Think"]', '["Rest"]'),
            ("contract routeAsked(", 'journal.nth(1)', 'journal.nth(2)'),
            ("contract routeAsked(", 'job, journal.nth(0)', 'job, journal.nth(1)'),
            ("contract routeAsked(", 'modelStep!("agent"', 'modelStep!("helper"'),
            ("contract routeAsked(", 'at, *replay', 'height, *replay'),
            ("contract routeAsked(", 'journal.nth(0), trail, []', 'journal.nth(0), [], []'),
            ("contract routeAsked(", 'after == facts', 'true'),
            ("contract routeAsked(", 'waiting == job', 'true'),
            ("contract routeAsked(", 'base == origin', 'true'),
            ("contract routeAsked(", 'store == original', 'true'),
            ("contract routeAsked(", 'not (sent > at)', 'true'),
            ("contract routeAsked(", '[attempt] ++ history', '[attempt]'),
            ("contract beforeAsk(", 'input == source', 'true'),
            ("contract beforeAsk(", 'writer == step', 'true'),
            ("contract beforeAsk(", 'when == at', 'true'),
            ("contract beforeAsk(", 'not (heard > at)', 'true'),
            ("contract beforeAsk(", 'writer != step', 'true'),
        ):
            offset = self.source.index(anchor)
            changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
            self.assertNotEqual(changed, self.source)
            with self.subTest(anchor=anchor, old=old), self.assertRaises(ValueError):
                check_replies.check(changed)

    def test_late_40_preserves_each_incomplete_buffer_prefix(self):
        # The original trackFollowing fell through to trackBuffer on LateAnswer.
        # Its unmatched-kind arm discards any unfinished journal. Check that the
        # rendered copy returns the prior value before that fallback can run.
        tracking = self.source.split("contract trackFollowing(")[1].split("contract ", 1)[0]
        self.assertIn('match [kind, prior] {\n      ["LateAnswer", _] => out!(prior)', tracking)
        cases = []
        for (_, client, style), path in self.paths.items():
            for who in (A, B):
                _, other, _, _, started = self.note41(path, client, who, 1 - style)
                turn = self.intake(started, "Resume")
                offer = model_flat.pack(started[2][1])
                held = self.apply(started, "owner", ["Unknown", offer, "send41"], "hold41", 21123, "Held")
                actions = [
                    ("agent", ["Buffer", "hold41", "query-send"]),
                    ("owner", ["Confirm", "hold41", [["Accepted", RUN, offer, "send41"]]]),
                    ("agent", ["Step"]),
                    ("helper", ["Answer", ["Number", 42], ["Rests"]]),
                    ("agent", turn.command),
                    ("agent", ["Step"]),
                ]
                rows = [*turn.rows, ["Ask", "ask43", 21131]]
                for gap in range(7):
                    state = held
                    late_at = 21123 if not gap else rows[gap - 1][2]
                    for i in range(7):
                        if i == gap:
                            previous = state
                            state = self.apply(state, client, path.answer, "late40", late_at, "LateAnswer")
                            self.assertEqual((state[:4], state[5:]), (previous[:4], previous[5:]))
                        if i < len(actions):
                            role, command = actions[i]
                            kind, writer, at = rows[i]
                            state = self.apply(state, role, command, writer, at, kind)
                    self.assertEqual(state[7], [turn.saved, rows, []])
                    ref = self.written(state)
                    reads = Reads(state, ref.at)
                    proof = asked.recover(RUN, reads, [], capacity=CAPACITY)
                    self.assertEqual(proof["first"]["late"], ["late40", late_at, path.answer[-1]])
                    self.assertEqual(proof["heard"]["buffer"], [turn.saved, turn.rows, []])
                    self.assertEqual(proof["asked"]["prompt"], ref.prompt)
                    cases.append(evidence(path, other, turn, ref, reads.views[0], proof))
                    if 0 < gap < len(actions):
                        # Control with the earlier empty journal. Neither the
                        # unchanged prompt nor the two grants detect its loss.
                        old = Reads([*state[:7], [], *state[8:]], ref.at)
                        missing = asked.recover(RUN, old, [], capacity=CAPACITY)
                        self.assertEqual(missing, dict(proof, heard=dict(proof["heard"], buffer=[])))
                        facts, _ = evidence(path, other, turn, ref, old.views[0], missing)
                        cases.append((facts, None))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_asked.mm2", cases)
            self.assertEqual(counts, dict(Resume=112, withheld=80))
