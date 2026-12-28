"""Which activation installed each rule after the original worker and its receipts disappear?"""
from copy import deepcopy
from itertools import permutations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import activation_race as race, activation_replay, adoptions, delivery, evidence, gslt, learn
from . import learn_probe, refill, samples
from .test_activation_race import RUN, URI
from .test_samples import SamplesFixture
from .test_trial_check import receipt, row


class AdoptionsFixture(SamplesFixture):
    def __init__(self):
        super().__init__()
        self.records = {}

    def reply(self, request, deploy):
        if self.batch == 1:
            assert request["term"] == adoptions.installation(RUN, evidence.KEYS)
            return dict(run=RUN, kind="Installed", uri=URI, version=1)
        (_, signal), _ = json.JSONDecoder().raw_decode(request["term"].split("entry!(", 1)[1])
        if signal[0] == "Adoptions":
            assert request["term"] == gslt.Call(signal).term(RUN, URI)
            reply = dict(run=RUN, kind="Ignored", effect=["Quiet"], details=[])
            if request["role"] == "agent" and signal == ["Adoptions"]:
                rules = self.state[1]
                writers = [self.records[rule[0]] for rule in rules]
                return dict(reply, kind="Adoptions", details=deepcopy([deploy, rules, writers]))
            return reply
        _, active, progress = self.state
        before = self.record()
        result = super().reply(request, deploy)
        if result["kind"] == "Adopted":
            snapshot, slots, (epoch, _, _, debits) = before
            ticket = snapshot[2][0]
            writers = [slots[m][0] for m in learn.MODES]
            if len(set(writers)) == 1:
                grant, spent = debits["Samples"]
                assert spent == writers[0]
                trials = ["Samples", grant, spent]
            else:
                assert len(set(writers)) == 3
                trials = ["Trials", *writers]
            self.records[ticket] = [ticket, epoch, trials, progress[2], progress[4][0], deploy]
        if result["kind"] == "Retired":
            del self.records[active[-1][0]]
        return result


class AdoptionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = AdoptionsFixture()
        cls.result = cls.fixture.run("Adoptions")
        cls.trace = cls.fixture.trace

    def read(self, batch):
        return adoptions.recover(receipt(self.trace, batch), row(self.trace, batch)["deploy"], RUN)

    def ids(self, *batches):
        return [row(self.trace, n)["deploy"] for n in batches]

    def open_record(self):
        return [*self.ids(26, 26), ["Trials", *self.ids(30, 32, 39)], *self.ids(43, 44, 46)]

    def authorized(self, *, attention=True):
        f = AdoptionsFixture()
        book, f.batch = (116, 120) if attention else (41, 44)
        f.state = deepcopy(receipt(self.trace, f.batch)["state"])
        f.snapshot, f.slots, allowance = deepcopy(receipt(self.trace, book)["details"][1])
        f.epoch, f.writer, units, f.debits = allowance
        self.assertEqual(units, [])
        if attention:
            f.archive = deepcopy(receipt(self.trace, 106)["details"][1])
            parent = self.open_record()
            f.records[parent[0]] = parent
        return f, ["Activate", f.state[2][4][0], evidence.BUILD, race.ROWS]

    def test_same_two_lessons_then_recover_all_writers_and_retire_only_attention(self):
        self.assertEqual(self.fixture.replay(self.result, self.trace), self.result)
        self.assertEqual(self.result["observations"], 140)
        control = SamplesFixture()
        earlier = control.run("Samples")
        self.assertEqual(self.trace[1:132], control.trace[1:])
        for key in ("grants", "offers"):
            self.assertEqual(self.result[key], earlier[key])

        active, records = self.read(133)
        self.assertEqual(active, receipt(self.trace, 131)["state"][1])
        self.assertEqual(records, [
            self.open_record(),
            [*self.ids(107, 107), ["Samples", *self.ids(111, 114)], *self.ids(119, 120, 122)],
        ])
        self.assertEqual((active, records), self.read(137))
        self.assertEqual(self.read(140), (active[:1], records[:1]))
        self.assertEqual(receipt(self.trace, 138)["state"][0], receipt(self.trace, 131)["state"][0])
        self.assertEqual(receipt(self.trace, 128)["details"], ["Ids", ["A"]])
        self.assertEqual(receipt(self.trace, 123)["details"][1], [])
        self.assertEqual(receipt(self.trace, 124)["details"][1], [])

    def test_same_clauses_after_retirement_require_new_trials_and_new_writers(self):
        # Begin after the adapter retired Attention. Keep the simulated controller only.
        f = deepcopy(self.fixture)
        f.trace.clear()
        f.journal.clear()
        ledger = learn_probe.Ledger()
        for entry in race.ROWS:
            ledger.update(*entry)
        count = iter(range(100))

        def issue(role, signal):
            deploy = f"new.{next(count)}"
            return f.command(role, signal, deploy), deploy

        def expect(role, signal, kind):
            reply, deploy = issue(role, signal)
            self.assertEqual(reply["kind"], kind)
            return reply, deploy

        def inspect():
            return expect("agent", ["Inspect"], "Observed")

        previous, records = self.read(133)
        parent, old = previous
        reviewed, ticket = expect("agent", ["Propose", parent[0], "Attention", old[2]], "Reviewed")
        snapshot = reviewed["state"]
        book = refill.bounded_trials(RUN, expect, snapshot, ledger.answer("Attention"), suggested=True,
                                     tracked=True, expected_pair=delivery.expected, return_book=True)
        report = [*race.comparison(RUN, ledger, inspect, snapshot), ticket]
        decide, activate = race.authorize(expect, inspect, snapshot, report)
        expect("runner", ["Activate", records[1][4], evidence.BUILD, race.ROWS], "Ignored")
        adopted, writer = expect("runner", activate, "Adopted")
        _, answer = race.checked_turn(issue, ledger, "Attention", "again", adopted["state"])
        self.assertEqual((answer["result"], answer["invoked"]), (["Ids", ["A"]], False))
        view, read = expect("agent", ["Adoptions"], "Adoptions")
        active, current = adoptions.recover(view, read, RUN)
        self.assertEqual(active, [parent, [ticket, *old[1:]]])
        trials = ["Trials", *(book[1][m][0] for m in learn.MODES)]
        self.assertEqual(current, [records[0], [ticket, ticket, trials, decide[3], activate[1], writer]])
        self.assertNotEqual(ticket, old[0])
        self.assertEqual(f.executed[-3:], [(ticket, mode) for mode in learn.MODES])

    def test_same_inspect_two_winners_and_a_read_between_competing_commands(self):
        states = []
        winners = set()
        for order in permutations(("first", "second", "read")):
            f, activation = self.authorized()
            winner = None
            for deploy in order:
                if deploy == "read":
                    view = f.command("agent", ["Adoptions"], deploy)
                    rules, records = adoptions.recover(view, deploy, RUN)
                    self.assertEqual(rules, f.state[1])
                    self.assertEqual(len(records), 2 if winner else 1)
                    if winner:
                        self.assertEqual(records[1][-1], winner)
                else:
                    result = f.command("runner", activation, deploy)
                    self.assertEqual(result["kind"], "Ignored" if winner else "Adopted")
                    winner = winner or deploy
            states.append(f.command("agent", ["Inspect"], "same.read"))
            view = f.command("agent", ["Adoptions"], "new")
            records = adoptions.recover(view, "new", RUN)[1]
            self.assertEqual(records[1][-1], winner)
            winners.add(winner)
        self.assertTrue(all(state == states[0] for state in states))
        self.assertEqual(winners, {"first", "second"})

    def test_hear_keep_or_stale_before_activation_cannot_attach_an_approval(self):
        for role, signal, kind in (("agent", ["Event", "interrupt"], "Hear"),
                                   ("owner", ["Decide", row(self.trace, 107)["deploy"], "Keep"], "Kept"),
                                   ("runner", ["Activate", row(self.trace, 120)["deploy"], evidence.BUILD,
                                               race.ROWS[::-1]], "Stale")):
            for order in permutations(("activate", "interrupt", "read")):
                f, activation = self.authorized()
                accepted = False
                for deploy in order:
                    if deploy == "activate":
                        accepted = f.command("runner", activation, deploy)["kind"] == "Adopted"
                        self.assertEqual(accepted, order.index("activate") < order.index("interrupt"))
                    elif deploy == "interrupt":
                        result = f.command(role, signal, deploy)
                        self.assertEqual(result["kind"], "Ignored" if accepted and kind != "Hear" else kind)
                    view = f.command("agent", ["Adoptions"], "after." + deploy)
                    active, records = adoptions.recover(view, "after." + deploy, RUN)
                    self.assertEqual(active, f.state[1])
                    self.assertEqual(len(records), 1 + int(accepted))
                    if accepted:
                        self.assertEqual(records[-1][-1], "activate")

    def test_same_ticket_reset_records_only_the_new_epoch_and_approval(self):
        f, old = self.authorized()
        ticket = f.epoch
        body = f.state[2][3]
        for role, signal, deploy, kind in (
            ("runner", [*old[:3], race.ROWS[::-1]], "reset", "Stale"),
            ("owner", ["Fund", ticket, "reset", ["Unit", "Unit"]], "two", "Funded"),
            ("owner", ["FundSamples", ticket, "two"], "three", "Funded"),
            ("runner", ["Samples", ticket, "three"], "spent", "Complete"),
            ("runner", ["Report", f.snapshot, body, "reset"], "proof", "Compared"),
            ("owner", ["Decide", ticket, "Augment", "proof", body[2]], "decision", "Authorized"),
            ("runner", old, "late", "Ignored"),
            ("runner", ["Activate", "decision", evidence.BUILD, race.ROWS], "winner", "Adopted"),
        ):
            self.assertEqual(f.command(role, signal, deploy)["kind"], kind)
        view = f.command("agent", ["Adoptions"], "read")
        rules, records = adoptions.recover(view, "read", RUN)
        self.assertEqual(rules[1][-1], "Augment")
        self.assertEqual(records[1], [ticket, "reset", ["Samples", "three", "spent"], "proof", "decision", "winner"])
        self.assertEqual(records[:1], self.read(140)[1])

    def test_individual_slot_wins_even_if_a_later_debit_named_a_different_writer(self):
        f, activation = self.authorized(attention=False)
        # The private Debits control permits an earlier copy to win after a second admission.
        f.debits["Keep"] = "later"
        winner = f.slots["Keep"][0]
        self.assertEqual(f.command("runner", activation, "won")["kind"], "Adopted")
        read = f.command("agent", ["Adoptions"], "new")
        active, records = adoptions.recover(read, "new", RUN)
        self.assertEqual(records[0][2][1], winner)
        self.assertEqual(f.command("owner", ["Retire", active[0][0]], "retire")["kind"], "Retired")
        self.assertEqual(adoptions.recover(f.command("agent", ["Adoptions"], "empty"), "empty", RUN), ([], []))

    def test_read_checks_shape_and_ids_replay_also_checks_plausible_substitutions(self):
        original = receipt(self.trace, 133)
        read = original["details"][0]
        f, _ = self.authorized()
        before = deepcopy((f.state, f.records, f.record(), f.archive))
        for actor in ("owner", "helper", "runner", "agent"):
            signal = ["Adoptions", "extra"] if actor == "agent" else ["Adoptions"]
            self.assertEqual(f.command(actor, signal, actor),
                             dict(run=RUN, kind="Ignored", effect=["Quiet"], details=[]))
            self.assertEqual((f.state, f.records, f.record(), f.archive), before)
        for other in (None, dict(original, run="old"), dict(original, effect=["RunTool"]),
                      receipt(self.trace, 134), receipt(self.trace, 137)):
            with self.assertRaises(ValueError):
                adoptions.recover(other, read, RUN)
        for path, value in (([1, 0, 1], "Attention"), ([1, 1, 3], "Keep"), ([2, 1, 0], "another"),
                            ([2, 1, 1], read), ([2, 0, 2], ["Samples", "a", "b"]),
                            ([2, 1, 2], ["Trials", "a", "a", "b"]), ([2, 0, 4], "")):
            broken = deepcopy(original)
            item = broken["details"]
            for key in path[:-1]:
                item = item[key]
            item[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                adoptions.recover(broken, read, RUN)
        for batch, index in ((133, 2), (133, 4), (137, 5), (140, 3)):
            trace = deepcopy(self.trace)
            for view in row(trace, batch)["views"].values():
                record = view["receipts"][0]["details"][2][-1]
                record[index] = ["Samples", "grant", "other"] if index == 2 else "other"
            adoptions.recover(receipt(trace, batch), row(trace, batch)["deploy"], RUN)
            with self.assertRaisesRegex(ValueError, "wrong adoption history"):
                self.fixture.replay(self.result, trace)

    def test_missing_activation_stops_without_a_winner(self):
        f = AdoptionsFixture()

        def submit(requests):
            return f.submit(requests, pending_queue=1 if f.batch == 121 else None)

        with self.assertRaisesRegex(ValueError, "PENDING"):
            race.exercise(RUN, evidence.KEYS, "Adoptions", submit)
        for status in ("DEPLOY_STATE_PENDING", "DEPLOY_STATE_EXPIRED"):
            for view in row(f.trace, 122)["views"].values():
                view["state"] = status
            with TemporaryDirectory() as tmp:
                f.save(Path(tmp), f.trace, scenario="Adoptions", refused=status)
                stop = activation_replay.diagnose(Path(tmp))
            self.assertEqual(stop["checked_deploys"], 121)
            self.assertEqual(stop["prefix_receipts"]["Adopted"], 1)

    def test_rendering_keeps_the_gate_and_reads_both_lists_in_one_peek(self):
        term = adoptions.installation(RUN, evidence.KEYS)
        old = samples.installation(RUN, evidence.KEYS)
        self.assertEqual(term.split("contract entry(")[1], old.split("contract entry(")[1])
        for start, end in (("contract govern(", "new book,"), ("contract publish(", "contract route(")):
            self.assertEqual(term.split(start)[1].split(end)[0], old.split(start)[1].split(end)[0])
        self.assertEqual(term.count(" <- cell)"), 1)
        self.assertEqual(term.count(" <<- cell)"), 2)
        self.assertIn('["agent", ["Adoptions"]] => for (_, @rules, _, @records <<- cell)', term)
        self.assertIn("for (@facts, @active, @progress, _ <<- cell)", term)
        self.assertEqual(term.count("restore!("), 1)
        self.assertIn("restore!(after, chosen, waiting, prior, kind, progress, identity, removed)", term)
        self.assertIn("prior ++ [[ticket, epoch, writers, report, approval, identity]]", term)
        self.assertIn("else { ready!(details, removed) }", term)
        self.assertNotRegex(term.split("contract restore(")[1].split("contract inspectBook(")[0],
                            r"\b(?:book|archive|govern|admit|publish|collect)!")
