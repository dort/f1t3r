"""C4/C5 after a repaired Note. Lose the intake receipts before and after Ask."""
from copy import deepcopy
import os
from pathlib import Path
from unittest import skipUnless

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import check_replies, model_clients, model_flat, model_spend_outcome
from .test_activation_race import RUN
from .test_gslt import emitted
from .test_model_past_repair import issue
from .test_model_release_spend import start
from .test_model_return import broken_relay_evidence
from .test_model_spend_outcome import Reads
from .test_model_spend_supersede import SupersedeFixture


def evidence(boundary, target, observed, query=None, decision=None):
    """Project a settled Inspect against a known input and pre-intake checkpoint."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def tail(rows):
        *current, page = rows
        match current:
            case []:
                return "0", "Empty", atom(page)
            case [["User", label]]:
                return "1", label, atom(page)
            case _:
                return str(len(current)), "Other", atom(page)

    before, original, _ = boundary
    (_, turn, (_, (_, counter)), (_, rows), pending), store, job = observed
    mode = turn[1][0] if turn[0] == "Turn" else turn[0]
    facts = [
        ("Target", target, atom(original), str(before[2][1][1]), atom(before[3][1][-1])),
        ("Observed", atom(store), mode, str(counter), pending[0]),
        ("Tail", *tail(rows)),
    ]
    match job:
        case ["Buffered", [_, source, label], []]:
            facts.append(("Buffered", source, label, "Cleared"))
        case ["Request", source]:
            facts.append(("Request", source))
        case ["ModelJob", ["Question", source, step], _, _, [], _]:
            facts.append(("Question", source, step, "Open", atom(job[2:])))
            revision, writer, (ticket, check, owner, mode, _), _, _ = store
            facts.append(("Repair", atom(store), atom(ticket), atom(check), mode, atom(owner),
                          atom(writer), str(revision - 1), str(revision)))
    if pending[0] == "Model":
        n = pending[1][1]
        facts.append(("Pending", str(n), str(n + 1)))
    match query:
        case [assignment, base, ["AwaitAnswer", ["Number", n], ["Context", active, ["Question", source, step], past]]]:
            facts.append(("AwaitAnswer", atom(active), str(n), source, step, atom(assignment), atom(base), *tail(past)))
    match decision:
        case [_, lookup, [["Decide", ticket, check, mode], writer, "Adopted", [previous, base], [revision, active]]]:
            facts.append(("Adopted", atom(lookup), atom(ticket), atom(check), mode, atom(writer),
                          str(previous), atom(base), str(revision), atom(active)))
    return facts


class IntakeTests(SupersedeFixture):
    model = model_spend_outcome.MODEL
    reads = Reads

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.source = cls.model.install(RUN, model_clients.KEYS, preferred="clientA")
        cls.arms = cls.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        test = cls()
        grant = test.granted(cls.sample)
        noted = test.apply(grant.won, grant.before["client"], grant.successor, "note38", 21059, "Note")
        cls.offer = model_flat.pack(noted[2][1])
        sent = test.apply(noted, "helper", ["Start", cls.offer], "send38", 21100, "Started")
        cls.held = test.apply(sent, "owner", ["Unknown", cls.offer, "send38"], "hold38", 21101, "Held")

    def rewrite(self, facts, signal):
        result, = (r for arm in self.arms if (r := emitted(arm.strip(), "agent", facts, signal)))
        return result

    def inspect(self, state, at):
        read = f"read-{at}"
        kind, same, effect, details = issue(self.model, state, "runner", ["Inspect"], read, at)
        self.assertEqual((kind, same, effect, details), ("Observed", state, ["Quiet"], [read]))
        return model_flat.pack(same[:3])

    def query(self, state):
        kind, same, effect, details = issue(self.model, state, "runner", ["QueryAttempt"], "query", 21118)
        self.assertEqual((kind, same, effect), ("QueryAttempt", state, ["Quiet"]))
        ref, height, query = model_flat.pack(details)
        self.assertEqual((ref, height), ("query", 21118))
        return query

    def decision(self, state, ticket):
        command = ["Decision", ticket]
        kind, same, effect, details = issue(self.model, state, "runner", command, "decision", 21120)
        self.assertEqual((kind, same, effect), ("Decision", state, ["Quiet"]))
        self.assertEqual(details[:2], ["decision", ticket])
        return model_flat.pack(details)

    def pause(self, queued):
        state = self.held
        if queued:
            command = ["Buffer", "hold38", "query-send"]
            state = self.apply(state, "agent", command, "buffer", 21102, "Buffered")
            self.apply(state, "agent", command, "copy", 21103, "Ignored")
        confirm = ["Confirm", "hold38", [["Accepted", RUN, self.offer, "send38"]]]
        state = self.apply(state, "owner", confirm, "owner38", 21104, "Recorded")
        state = self.apply(state, "agent", ["Step"], "local39", 21105, "Ask")
        return self.apply(state, "helper", ["Answer", ["Number", 39], ["Rests"]], "pause39", 21106, "Pause")

    def race(self, queued, first, second):
        paused = self.pause(queued)
        boundary = self.inspect(paused, 21107)
        before, store, job = boundary
        saved = ["hold38", "buffer", "query-send"]
        self.assertEqual(job, ["Buffered", saved, []] if queued else [])
        self.assertEqual(before[1], ["Turn", ["Rest"]])
        self.assertEqual(before[3][1], [["Checkpoint", 14, 66, "pause39"]])
        # The same label occurs on the old page. Count only the rows since Pause.
        cursor, = before[3][1]
        kind, same, effect, details = issue(self.model, paused, "runner", ["PastPage", cursor], "page", 21107)
        self.assertEqual((kind, same, effect), ("PastPage", paused, ["Quiet"]))
        read, (page, rows) = model_flat.pack(details)
        self.assertEqual((read, page, rows.count(["User", "query-send"])), ("page", cursor, 1))
        fresh = ["Event", ["Number", 40], store[1], "query-send"]
        resume = ["Resume", saved]
        command, wrong = (resume, fresh) if queued else (fresh, resume)
        source = "buffer" if queued else first
        stale = (["Resume", ["hold38", "copy", "query-send"]] if queued else
                 ["Event", ["Number", 39], store[1], "query-send"])
        self.apply(paused, "agent", stale, "stale", 21108, "Ignored")
        self.apply(paused, "agent", wrong, "competing", 21108, "Ignored")
        self.apply(paused, "runner", command, "peek-only", 21109, "Ignored")
        heard = self.apply(paused, "agent", command, first, 21110, "Hear")
        # Neither intake verdict is an input to the runner.
        duplicate = self.apply(heard, "agent", command, second, 21111, "Ignored")
        current = self.inspect(duplicate, 21112)
        signal = ["Event", "query-send"]
        kind, after, effect, _ = self.rewrite(before, signal)
        self.assertEqual((kind, effect, current), ("Hear", ["Quiet"], [after, store, ["Request", source]]))
        # The bare rule accepts another Event while thinking. The controller must refuse it.
        _, repeated, _, _ = self.rewrite(after, signal)
        self.assertEqual(repeated[3][1].count(["User", "query-send"]), 2)
        self.apply(heard, "agent", fresh, "repeat", 21113, "Ignored")
        asked = self.apply(heard, "agent", ["Step"], "ask40", 21114, "Ask")
        self.apply(asked, "agent", ["Step"], "repeat-step", 21115, "Ignored")
        following = self.inspect(asked, 21116)
        kind, frozen, proposal, _ = self.rewrite(after, ["Step"])
        self.assertEqual((kind, following[:2]), ("Ask", [frozen, store]))
        self.assertEqual(following[2][1], ["Question", source, "ask40"])
        self.assertEqual(following[2][4], [])
        query = self.query(asked)
        self.assertEqual(query[0], following[2][2:])
        self.assertEqual(query[2], ["AwaitAnswer", proposal[1], ["Context", store, following[2][1], proposal[2]]])
        self.assertEqual(proposal[2], [["User", "query-send"], *before[3][1]])
        self.assertEqual(asked[4], paused[4])  # No new model debit.
        # Use the ticket from Inspect. The repair base is absent from Inspect itself.
        revision, writer, (ticket, check, owner, mode, _), _, _ = store
        decision = self.decision(asked, ticket)
        self.assertEqual(owner, writer)
        self.assertEqual(decision[2], [["Decide", ticket, check, mode], writer, "Adopted",
                                       [revision - 1, query[1]], [revision, writer]])

        # QueryAttempt at the cutoff sees A if it started earlier. On a
        # separate copy B can still win before the historical Decision read.
        self.assertEqual(query[0][:3], ["clientA", 21118, []])
        command = start(asked)
        early = self.apply(asked, "clientA", command, "early", 21117, "ModelStarted")
        claimed = self.query(early)
        self.assertEqual(claimed[0][2], ["clientA", "early", 21117])
        self.assertEqual(claimed[1:], query[1:])
        self.apply(asked, "clientB", command, "too-soon", 21118, "Ignored")
        late = self.apply(asked, "clientB", command, "late", 21119, "ModelStarted")
        for state, winner, peer in ((early, "early", "clientB"), (late, "late", "clientA")):
            self.assertEqual(state[4][3], [source, 1, 2, ["ask40", winner], []])
            self.assertEqual(self.decision(state, ticket), decision)
            self.apply(state, peer, command, "other", 21121, "Ignored")
        return boundary, current, following, query, decision, claimed

    def test_only_the_event_or_buffer_writer_identifies_the_input(self):
        for queued in (False, True):
            first = self.race(queued, "left", "right")
            second = self.race(queued, "right", "left")
            if queued:
                self.assertEqual(first, second)
            else:
                self.assertEqual(first[1][:2], second[1][:2])
                self.assertNotEqual(first[1][2], second[1][2])

    def test_rendered_write_and_observation_keep_the_same_job_and_history(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for name, old, new in (
            ("bufferReply", 'ref == hold and store.nth(3) != []', 'true'),
            ("bufferReply", 'saved == job.nth(1)', 'true'),
            ("bufferReply", '["Request", input], "query-send"', '["Request", identity], "query-send"'),
            ("sendStep", 'job == [] and n == facts.nth(2).nth(1)', 'true'),
            ("sendStep", '["Question", input, identity]', '["Question", identity, input]'),
            ("hear", 'out!("Hear", step.nth(1)', 'out!("Hear", facts'),
            ("entry", '"Observed", "state": [facts, active, pending]', '"Observed", "state": [facts, active, []]'),
            ("entry", 'sealed!([after, details])', 'sealed!([facts, details])'),
            ("entry", 'cell!(saved.nth(0), chosen, waiting,', 'cell!(saved.nth(0), chosen, job,'),
            ("entry", 'cell!(saved.nth(0), chosen, waiting,', 'cell!(facts, chosen, waiting,'),
            ("entry", 'confirmModel!(actor, facts, store, job,', 'confirmModel!(actor, facts, store, [],'),
            ("entry", 'found!(decisions.nth(0).get(ticket))', 'found!(decisions.nth(0).get("other"))'),
            ("entry", '[*actual.toString(), ticket, record]', '[*actual.toString(), ticket, []]'),
            ("queryAttempt", 'unpack!(question, [preferred,', 'unpack!(question, ["clientB",'),
            ("queryAttempt", '[preferred, through, claim, recipe]', '[preferred, 0, claim, recipe]'),
            ("queryAttempt", '[preferred, through, claim, recipe]', '[preferred, through, [], recipe]'),
            ("queryAttempt", '[preferred, through, claim, recipe]', '[preferred, through, claim, "Spaced1"]'),
            ("queryAttempt", 'adoption == writer', 'true'),
            ("queryAttempt", 'result!([base, ["AwaitAnswer", n,', 'result!([origin, ["AwaitAnswer", n,'),
            ("queryAttempt", 'out!([start, base, wait])', 'out!([start, [], wait])'),
        ):
            offset = self.source.index("contract " + name + "(")
            changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
            self.assertNotEqual(changed, self.source)
            with self.subTest(name=name, old=old, new=new), self.assertRaisesRegex(ValueError, f"Spend guard in {name}"):
                check_replies.check(changed)

    @skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the MM2 comparison")
    def test_restart_after_hear_and_after_ask(self):
        cases = []
        for queued in (False, True):
            for first, second in (("left", "right"), ("right", "left")):
                boundary, heard, asked, query, decision, claimed = self.race(queued, first, second)
                source = "buffer" if queued else first
                for state, reads, expected in (
                    (boundary, (), ("Queued", source) if queued else None),
                    (heard, (), ("Heard", source)),
                    (asked, (query, decision), ("Asked", source, "ask40")),
                ):
                    facts = evidence(boundary, source, state, *reads)
                    cases.append((facts, expected))
                    if expected:
                        cases.extend(broken_relay_evidence(facts))
                    cases.append((evidence(boundary, second, state, *reads), None))
                # The same prompt alone cannot corroborate an open assignment.
                cases.append((evidence(boundary, source, asked, claimed, decision), None))
                for index, value in ((0, "clientB"), (1, 22000), (3, "Spaced1")):
                    changed = deepcopy(query)
                    self.assertNotEqual(changed[0][index], value)
                    changed[0][index] = value
                    cases.append((evidence(boundary, source, asked, changed, decision), None))
                old_base = [query[0], "stale", query[2]]
                cases.append((evidence(boundary, source, asked, old_base, decision), None))
                cases.append((evidence(boundary, source, asked, query, None), None))
                other = deepcopy(decision)
                other[2][3][1] = "stale"
                cases.append((evidence(boundary, source, asked, query, other), None))
                # C4 and C5, plus the old job beside the new history.
                duplicate, stale, uncleared = (deepcopy(heard) for _ in range(3))
                duplicate[0][3][1].insert(0, ["User", "query-send"])
                stale[0][1] = boundary[0][1]
                uncleared[2] = boundary[2]
                for changed in (duplicate, stale, uncleared):
                    cases.append((evidence(boundary, source, changed), None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_intake.mm2", cases)
        self.assertEqual(counts, dict(Queued=2, Heard=4, Asked=4, withheld=358))
