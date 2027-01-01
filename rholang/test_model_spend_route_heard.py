"""Compare a cold read after Hear with two keyed lookups and the actual intake writers."""
from copy import deepcopy
import os
from pathlib import Path
from types import SimpleNamespace

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import check_replies, model_body, model_flat, model_spend_route_heard as heard
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_gslt import emitted
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_note import NoteFixture
from .test_model_spend_route_pair import replace
from .test_model_spend_route_paused import Reads as Original


class Reads(Original):
    model = heard.MODEL


def evidence(path, other, turn, reference, view, proof):
    """Only the comparison sees Inspect, the submitted commands and both keyed reads."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def live(state, job):
        _, (_, (phase,)), (_, (_, number)), (_, ((kind, text), cursor)), (ready,) = state
        return phase, str(number), kind, text, atom(cursor), ready, *job

    def writers(tag, trail):
        return tag, *(row[1] for row in trail[1]), atom(trail)

    inspect, pair, (cursor, rows) = reference
    (state, job, trail), (saved, page), first, history, _ = view
    current = proof["heard"]
    _, hold, owner = turn.recorded
    facts = [
        ("Position", str(pair[1][0]), str(pair[1][1]), atom(pair)),
        ("PastPage", atom(cursor), atom(rows)),
        ("Pause", turn.pause, *map(atom, turn.page)),
        ("Joint", str(history[0]), atom(view[2:]), atom(saved), atom(page), saved[3], *page[1][2][2:]),
        ("Recorded", hold, owner),
        ("Inspect", *live(inspect[0], inspect[2])),
        ("Peek", *live(state, job), atom(trail) if trail else "Empty"),
        ("Heard", str(current["observed"]), str(current["number"]), current["source"],
         atom(current["checkpoint"]), atom(current["buffer"]) if current["buffer"] else "Empty"),
        ("Checkpoint", atom(proof["second"]["checkpoint"]), cursor[3]),
        ("Confirmed", *proof["second"]["delivery_status"][2:]),
    ]
    match turn.command:
        case ["Event", [_, n], _, text]:
            facts.append(("Event", turn.writer, str(n), text))
        case ["Resume", saved_input]:
            facts.extend([("Buffered", *turn.saved), ("Resume", turn.writer, *saved_input),
                          writers("Written", [turn.saved, turn.rows, []])])
            if trail:
                facts.append(writers("Writers", trail))
    for grant, route, key in ((path, first, "first"), (other, history[3], "second")):
        for tag, details in (("Won", grant.receipt["details"]), ("Route", route)):
            winner, (_, n), event, step, (_, _, target), client, _ = details
            item = (tag, str(n), event, step, winner, client, target)
            facts.append((*item, atom(grant.request["payload"].hex())) if tag == "Won" else item)
        result = proof[key]
        facts.append(("Rebuilt", str(result["observed"]), str(result["number"]), str(result["position"]),
                      result["status"], result["event"], *result["key"], result["client"], result["model_route"],
                      str(result["spent"]), str(result["cap"]), atom(result["request_body"]), result["destination"]))
    return facts, (turn.command[0], turn.source, turn.writer, turn.pause,
                   path.receipt["details"][0], other.receipt["details"][0])


class IntakeFixture(NoteFixture):
    model = heard.MODEL
    pages = Reads

    def intake(self, started, mode, *, local="local42", resume="resume43"):
        offer = model_flat.pack(started[2][1])
        state = self.apply(started, "owner", ["Unknown", offer, "send41"], "hold41", 21123, "Held")
        rows = []

        def write(role, command, writer, at, expected):
            nonlocal state
            kind, state, effect, details = issue(self.model, state, role, command, writer, at)
            self.assertEqual(kind, expected)
            if kind != "Ask":
                self.assertEqual(effect, ["Quiet"])
            rows.append([kind, writer, at])
            return model_flat.pack(details)

        buffered = mode == "Resume"
        saved = write("agent", ["Buffer", "hold41", "query-send"], "input43", 21124, "Buffered") if buffered else []
        confirm = ["Confirm", "hold41", [["Accepted", RUN, offer, "send41"]]]
        recorded = write("owner", confirm, "confirm41", 21125, "Recorded")
        write("agent", ["Step"], local, 21126, "Ask")
        page = write("helper", ["Answer", ["Number", 42], ["Rests"]], "pause42", 21127, "Pause")
        if mode != "Event":
            state = self.apply(state, "owner", ["Rollback", state[1][1]], "rollback", 21128,
                               "Ignored" if buffered else "Restored")
        event = ["Event", ["Number", 43], state[1][1], "query-send"]
        if buffered:
            self.apply(state, "agent", event, "competing", 21128, "Ignored")
        command, writer = (["Resume", saved], resume) if buffered else (event, "event43")
        before = state
        self.assertEqual(write("agent", command, writer, 21129, "Hear"), [])
        self.apply(state, "agent", command, "repeat", 21130, "Ignored")
        self.assertEqual(state[4], started[4])
        return SimpleNamespace(before=before, state=state, recorded=recorded, page=page, pause="pause42",
                               command=command, writer=writer, source=saved[1] if buffered else writer,
                               saved=saved, rows=rows)

    def peek(self, state, role="runner", at=21130, kind="RouteHeard"):
        return issue(self.model, state, role, [kind], "peek", at)

    def reference(self, turn):
        kind, same, effect, details = self.peek(turn.state, kind="Inspect")
        self.assertEqual((kind, same, effect, details), ("Observed", turn.state, ["Quiet"], ["peek"]))
        cursor = model_flat.pack(same[0])[3][1][-1]
        pair, page = (issue(self.model, turn.state, "runner", command, writer, 21130)[3][1]
                      for command, writer in ((["RoutePair", 18], "pair"), (["PastPage", cursor], "page")))
        return model_flat.pack([same[:3], pair, page])


class HeardTests(IntakeFixture):
    def test_cold_start_matches_keyed_reads_and_the_actual_input(self):
        cases = []
        for (_, client, style), path in self.paths.items():
            for who in (A, B):
                late = None if who == client else (21034 if style else 21102)
                _, other, _, _, started = self.note41(path, client, who, 1 - style, late)
                for mode in ("Event", "Rollback", "Resume"):
                    turn = self.intake(started, mode)
                    reference = self.reference(turn)
                    reads, proof = fresh_recovery(turn.state, dict(capacity=CAPACITY), pages=Reads,
                                                  recover=heard.recover, height=21130)
                    self.assertEqual((len(reads.commands), reads.commands[0]), (17, ["RouteHeard"]))
                    header, page, *pair = reads.views[0]
                    self.assertEqual([page, pair], [reference[2], reference[1]])
                    self.assertEqual(page, turn.page)
                    self.assertEqual(header[:2], [reference[0][0], reference[0][2]])
                    trail = [turn.saved, turn.rows, []] if turn.saved else []
                    self.assertEqual(proof["heard"], dict(observed=21130, number=43, source=turn.source,
                                                         checkpoint=page[0], buffer=trail))
                    self.assertEqual(proof["first"]["late"], ["late40", late, path.answer[-1]] if late else [])
                    for key, grant in (("first", path), ("second", other)):
                        item = proof[key]
                        self.assertEqual((item["context"], item["request_body"]), (grant.warm, grant.request["payload"].hex()))
                        self.assertEqual((item["provider"], item["destination"]), (None, "Unknown"))
                        self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                    facts, expected = evidence(path, other, turn, reference, reads.views[0], proof)
                    cases.append((facts, expected))
                    cases.extend(broken_relay_evidence(facts))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_heard.mm2", cases)
            self.assertEqual(counts, dict(Event=32, Resume=16, withheld=5824))

    def test_the_first_read_survives_a_late_answer_ask_and_start_in_each_gap(self):
        for (_, client, style), path in self.paths.items():
            if style:
                continue
            _, _, _, _, started = self.note41(path, client, client, 1)
            for mode in ("Event", "Resume"):
                turn = self.intake(started, mode)
                expected = heard.recover(RUN, Reads(turn.state, 21130), [], capacity=CAPACITY)
                self.assertEqual(expected["first"]["late"], [])
                for gap in range(1, 17):
                    reads, heights = Reads(turn.state, 21130), []

                    def advance(commands):
                        if len(reads.commands) == gap:
                            at = heights[-1][2]
                            late = self.apply(turn.state, client, path.answer, "late40", at + 1, "LateAnswer")
                            current = self.peek(late, at=at + 2)[3][1]
                            self.assertEqual(model_flat.pack(current[4][0][6]), ["late40", at + 1, path.answer[-1]])
                            asked = self.apply(late, "agent", ["Step"], "ask43", at + 3, "Ask")
                            self.assertEqual(asked[2][1], ["Question", turn.source, "ask43"])
                            self.assertEqual(self.peek(asked, at=at + 4)[3], ["peek", []])
                            command = tagged(start(asked), path.route)
                            reads.state = self.apply(asked, client, command, "s43", at + 9, "ModelStarted")
                            self.assertEqual(reads.state[4][3], [turn.source, 1, 2, ["ask43", "s43"], []])
                            self.apply(reads.state, client, command, "again", at + 10, "Ignored")
                            reads.height += 10
                        return reads(commands)

                    with self.subTest(client=client, mode=mode, gap=gap):
                        self.assertEqual(heard.recover(RUN, advance, heights, capacity=CAPACITY), expected)
                        self.assertEqual(heights[gap][2], heights[gap - 1][2] + 11)
                        self.assertEqual(self.peek(reads.state, at=21160)[3], ["peek", []])

    def test_note_or_report_43_can_advance_only_the_later_reads(self):
        self.check_outcomes((1, 2, 16), late=False)

    def test_late_40_and_the_peers_outcome_for_43_in_every_gap(self):
        self.check_outcomes(range(1, 17), late=True)

    def check_outcomes(self, gaps, *, late):
        for (_, client, style), path in self.paths.items():
            who = (B if client == A else A) if late else client
            _, other, _, _, started = self.note41(path, client, who, 1 - style)
            for mode in ("Event", "Resume"):
                turn = self.intake(started, mode)
                expected = heard.recover(RUN, Reads(turn.state, 21130), [], capacity=CAPACITY)
                self.assertEqual(expected["first"]["late"], [])
                for gap in gaps:
                    at = 21130 + gap
                    state = turn.state
                    if late:
                        state = self.apply(state, client, path.answer, "late40", at, "LateAnswer")
                    opened = self.apply(state, "agent", ["Step"], "ask43", at + 1, "Ask")
                    command = tagged(start(opened), other.route)
                    won = self.apply(opened, who, command, "s43", at + 7, "ModelStarted")
                    fields = [*command[1:4], command[4][:2], "s43"]
                    note = ["AnswerModel", *fields, ["Wants", "open_tasks"], model_body.reports("s43")[style]]
                    report = ["ReportModel", *fields, ["NoReply"]]
                    for signal, kind in ((note, "Note"), (report, "ModelReported")):
                        later = self.apply(won, who, signal, "outcome43", at + 8, kind)
                        self.assertEqual(later[4][0], 19)
                        reads = Reads(turn.state, 21130)

                        def advance(commands):
                            if len(reads.commands) == gap:
                                reads.state = later
                                reads.height += 10
                            return reads(commands)

                        with self.subTest(mode=mode, kind=kind, gap=gap, client=client, who=who):
                            self.assertEqual(heard.recover(RUN, advance, [], capacity=CAPACITY), expected)
                            self.assertEqual(reads.views[0][3][:3], [21130, 18, 18])
                            self.assertEqual([r[2] for r in reads.views[1]], [19, 19] if gap == 1 else [18, 18])
                            self.assertEqual(self.peek(later, at=21160)[3], ["peek", []])

    def test_both_counts_must_agree_and_the_next_archive_read_cannot_regress(self):
        _, _, _, _, started = self.note41(self.paths["Buffer", B, 1], B, A, 0)
        turn = self.intake(started, "Resume")
        for first, older, earlier in ((19, 18, 18), (18, 19, 18), (18, 18, 19),
                                      (18, 17, 17), (18, 20, 20), (18, 19, 19)):
            def edit(command, reply):
                view = reply["details"][1]
                if command == ["RouteHeard"]:
                    view[3][2] = view[4][0][2] = view[4][1][2] = first
                if command[0] == "SpendPrior":
                    view[0][2], view[1][2] = older, earlier

            reads = Reads(turn.state, 21130, edit)
            with self.subTest(counts=(first, older, earlier)), self.assertRaises(ValueError):
                heard.recover(RUN, reads, [], capacity=CAPACITY)
            if earlier == older == 19:
                self.assertEqual(reads.commands[-1][0], "RepairPage")

    def test_the_buffer_path_retains_local_writers_only_for_its_own_input(self):
        _, _, _, _, started = self.note41(self.paths["Buffer", A, 0], A, B, 1)
        for mode in ("Event", "Resume"):
            one = self.intake(started, mode)
            two = self.intake(started, mode, local="another", resume="second")
            self.assertEqual(self.reference(one), self.reference(two))
            a, b = (self.peek(turn.state)[3][1] for turn in (one, two))
            self.assertEqual(a[1:], b[1:])
            if mode == "Event":
                self.assertEqual(one.state[7][0][1], "input40")
                self.assertEqual(a, b)
                self.assertEqual(a[0][2], [])
            else:
                self.assertNotEqual(a, b)
                for view, local, resume in ((a, "local42", "resume43"), (b, "another", "second")):
                    trail = view[0][2][1]
                    self.assertEqual((trail[2][1], trail[4][1]), (local, resume))
            for turn in (one, two):
                self.assertEqual(self.peek(turn.before)[3], ["peek", []])
                for kind in ("RouteNote", "RoutePaused"):
                    self.assertEqual(self.peek(turn.state, kind=kind)[3], ["peek", []])
                for role in ("agent", "helper", "owner", A, B):
                    self.assertEqual(self.peek(turn.state, role), ("Ignored", turn.state, ["Quiet"], []))
        restored = self.intake(started, "Rollback")
        asked = self.apply(restored.state, "agent", ["Step"], "ask43", 21131, "Ask")
        self.assertEqual(asked[2], ["Question", "event43", "ask43"])
        self.assertEqual(self.peek(asked, at=21132)[3], ["peek", []])

    def test_missing_private_evidence_suspends_but_mismatches_answer_empty(self):
        _, _, _, _, started = self.note41(self.paths["Event", B, 0], B, A, 1)
        state = self.intake(started, "Resume").state
        for index, table, key in ((9, None, 15), (8, None, ("note41", "send41")), (5, "routes", 17),
                                  (5, "routes", 18), (5, None, 17), (5, None, 18), (5, "sends", 17)):
            changed = deepcopy(state)
            target = changed[index]
            del (target[table] if table else target)[key]
            self.assertIsNone(self.peek(changed))
            changed[7][1][1][1] = "wrong"
            self.assertIsNone(self.peek(changed))
            changed[2][1] = "event40"
            self.assertEqual(self.peek(changed)[3], ["peek", []])
        for indices, wrong in (
            ((0, 1, 1), ["Rest"]), ((0, 3, 1, 1, 1), "other"), ((0, 3, 1, 2, 1, 3), "older"),
            ((2, 1), "other"), ((4, 3, 1), 1), ((5, "routes", 18, 4, 2), "West1"),
            ((7, 0, 0), "wrong"), ((7, 0, 1), "wrong"), ((7, 1, 0, 1), "wrong"),
            ((7, 1, 1, 1), "other"), ((7, 1, 3, 1), "other"), ((7, 1, 4, 0), "Ask"),
            ((7, 1, 0, 2), 21121), ((7, 1, 1, 2), 21123), ((7, 1, 2, 2), 21124),
            ((7, 1, 3, 2), 21125), ((7, 1, 4, 2), 21126), ((7, 1, 4, 2), 21131),
        ):
            changed = [deepcopy(item) for item in state]
            replace(changed, indices, wrong)
            with self.subTest(indices=indices):
                self.assertEqual(self.peek(changed)[3], ["peek", []])
        heights = []

        def timeout(commands):
            self.assertEqual(commands, [("runner", ["RouteHeard"])])
            raise TimeoutError

        with self.assertRaises(TimeoutError):
            heard.recover(RUN, timeout, heights, capacity=CAPACITY)
        self.assertEqual(heights, [])

    def test_worker_binds_the_input_and_buffer_to_the_entire_walk(self):
        _, _, _, _, started = self.note41(self.paths["Event", B, 0], B, A, 1)
        turn = self.intake(started, "Resume")
        for indices, wrong in (
            ((0, 0, 1, 1), ["Rest"]), ((0, 0, 2, 1, 1), 44), ((0, 0, 3, 1, 0, 1), "other"),
            ((0, 0, 3, 1, 1, 3), "other"), ((0, 1, 1), "other"), ((0, 2, 0, 0), "wrong"),
            ((0, 2, 1, 0, 1), "other"), ((0, 2, 1, 1, 1), "other"), ((0, 2, 1, 2, 1), "s40"),
            ((0, 2, 1, 2, 2), True), ((0, 2, 1, 3, 1), "other"), ((0, 2, 1, 4, 1), "peek-21131"),
            ((0, 2, 1, 4, 2), 21131), ((0, 2, 1, 4, 2), 21124), ((1, 0, 3), "other"),
            ((2, 4, 2), "East1"), ((3, 0), 21129), ((3, 3, 4, 2), "West1"), ((4, 0, 2), 17),
        ):
            def edit(command, reply):
                if command == ["RouteHeard"]:
                    replace(reply["details"][1], indices, wrong)

            with self.subTest(indices=indices), self.assertRaises(ValueError):
                heard.recover(RUN, Reads(turn.state, 21130, edit), [], capacity=CAPACITY)
        event = self.intake(started, "Event")
        for source in ("", "event40", "ask40", "send41", "pause42", "peek-21130"):
            changed = deepcopy(event.state)
            changed[2][1] = source
            with self.subTest(source=source), self.assertRaises(ValueError):
                heard.recover(RUN, Reads(changed, 21130), [], capacity=CAPACITY)
        with self.assertRaisesRegex(ValueError, "capacity"):
            heard.recover(RUN, Reads(turn.state, 21130), [], capacity=1)

    def test_only_independent_writes_distinguish_consistent_changes(self):
        cases = []
        for (_, client, style), path in self.paths.items():
            _, other, _, _, started = self.note41(path, client, client, 1 - style)
            for mode, changes in (("Event", ("source",)), ("Resume", ("source", "ask", "resume", "time", "lost"))):
                turn = self.intake(started, mode)
                reference = self.reference(turn)
                for change in changes:
                    state = [deepcopy(item) for item in turn.state]
                    if change == "source":
                        state[2][1] = "another"
                        if mode == "Resume":
                            state[7][0][1] = state[7][1][0][1] = "another"
                    elif change == "lost":
                        state[7] = []
                    elif change == "time":
                        state[7][1][2][2] = 21125
                    else:
                        state[7][1][2 if change == "ask" else 4][1] = "another"
                    with self.subTest(change=change):
                        reads = Reads(state, 21130)
                        proof = heard.recover(RUN, reads, [], capacity=CAPACITY)
                        facts, _ = evidence(path, other, turn, reference, reads.views[0], proof)
                        cases.append((facts, None))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_heard.mm2", cases)
            self.assertEqual(counts, dict(withheld=48))

    def test_emitted_hear_and_the_joint_reader(self):
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        _, _, _, _, started = self.note41(self.paths["Buffer", B, 1], B, A, 0)
        for mode in ("Event", "Resume", "Rollback"):
            turn = self.intake(started, mode)
            prior = model_flat.pack(turn.before[0])
            matches = [step for arm in arms if (step := emitted(arm.strip(), "agent", prior, ["Event", "query-send"]))]
            self.assertEqual(matches, [["Hear", model_flat.pack(turn.state[0]), ["Quiet"], []]])
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, old, new in (
            ('["RouteHeard"]]', 'actor == "runner"', 'actor == "agent"'),
            ('["RouteHeard"]]', '@journal <<- cell', '@journal <- cell'),
            ('["RouteHeard"]]', '@index <<- archive', '@index <- archive'),
            ('["RouteHeard"]]', 'index, height, *result', 'index, 0, *result'),
            ("contract routeHeard(", '["Think"]', '["Rest"]'),
            ("contract routeHeard(", '["Request", source]', '["Question", source]'),
            ("contract routeHeard(", 'source != previous', 'true'),
            ("contract routeHeard(", '["Past", [cursor]]', '["Past", []]'),
            ("contract routeHeard(", 'rewrite!("agent"', 'rewrite!("owner"'),
            ("contract routeHeard(", 'before, store, []', 'facts, store, job'),
            ("contract routeHeard(", '["Hear", facts', '["Hear", before'),
            ("contract routeHeard(", 'journal.nth(1)', 'journal.nth(2)'),
            ("contract routeHeard(", '[[facts, job, trail]]', '[[facts, job, []]]'),
            ("contract heardBuffer(", 'old != source', 'true'),
            ("contract heardBuffer(", 'prior != pause', 'true'),
            ("contract heardBuffer(", 'ref == hold', 'true'),
            ("contract heardBuffer(", 'input == source', 'true'),
            ("contract heardBuffer(", 'writer == source', 'true'),
            ("contract heardBuffer(", 'decision == owner', 'true'),
            ("contract heardBuffer(", 'sealed == pause', 'true'),
            ("contract heardBuffer(", 'not (a < sent)', 'true'),
            ("contract heardBuffer(", 'not (b < a)', 'true'),
            ("contract heardBuffer(", 'not (c < b)', 'true'),
            ("contract heardBuffer(", 'not (d < c)', 'true'),
            ("contract heardBuffer(", 'not (e < d)', 'true'),
            ("contract heardBuffer(", 'not (e > height)', 'true'),
        ):
            offset = self.source.index(anchor)
            changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
            self.assertNotEqual(changed, self.source)
            with self.subTest(anchor=anchor, old=old), self.assertRaises(ValueError):
                check_replies.check(changed)
