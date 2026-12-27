"""Bounded search reference and synthetic receipts. No Rholang runtime or shard."""
from copy import deepcopy
from itertools import combinations
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import activation_race as race, activation_replay, evidence, gslt, learn, learn_probe, mm2
from . import recover, search, trial_collection
from .test_activation_race import RUN, URI
from .test_trial_collection import TrialFixture


def candidates(goal):
    fields = search.FIELDS + ([["Open", "Yes"]] if goal == "Attention" else [])
    for test in fields:
        yield [[goal, [test]]]
    for left, right in combinations(fields, 2):
        yield [[goal, [left, right]]]
    for left, right in combinations(fields, 2):
        yield [[goal, [left]], [goal, [right]]]


def bounded(base, goal, witnesses):
    rows = [recover.SEED[1:], *witnesses.values()]
    for delta in candidates(goal):
        program = base + delta
        if all(((goal, "Yes") in mm2.derive(program, status, due)) == (want == "Yes")
               for status, due, want in rows):
            return delta
    return []


class SearchFixture(TrialFixture):
    def reply(self, request, deploy):
        if self.batch == 1:
            assert request["term"] == trial_collection.install(RUN, evidence.KEYS, search=True)
            return dict(run=RUN, kind="Installed", uri=URI, version=1)
        if request["term"] != gslt.Call(["Draft"]).term(RUN, URI):
            return super().reply(request, deploy)
        facts, active, progress = self.state
        reply = dict(run=RUN, state=self.state, effect=["Quiet"], kind="Ignored", details=[])
        if (request["role"] != "agent" or facts[1] != ["Turn", ["Rest"]] or facts[4] != ["Ready"]
                or len(active) >= 2 or (progress and progress[0] != "Learning")):
            return reply
        goal = learn.TARGETS[len(active)]
        parent = active[-1][0] if active else "genesis"
        delta = bounded(learn.program(active), goal, progress[1] if progress else {})
        if not delta:
            return dict(reply, kind="Inconclusive", details=[deploy, []])
        return dict(reply, kind="Drafted", details=[deploy, ["Propose", parent, goal, delta]])


def receipt(row):
    return row["raw"]["views"]["observer"]["receipts"][0]


class SearchTests(unittest.TestCase):
    def test_installation_preserves_the_collector_and_restricts_draft_to_a_peek(self):
        previous = trial_collection.install(RUN, evidence.KEYS)
        term = trial_collection.install(RUN, evidence.KEYS, search=True)
        self.assertTrue(term.startswith(previous.split("    contract entry(")[0]))
        self.assertEqual(term.count("contract entry("), 1)
        self.assertNotRegex(term, r"RUN_ID|AUTHENTICATED_ENTRY|WITNESS_KEYS|SEED_CASE|FIELDS")
        wrapper = search.contracts(RUN)
        self.assertIn("<<- cell", wrapper)
        self.assertNotRegex(wrapper, r"cell!|book!|govern!|admit!|rewrite!|resume!|\s<- cell")
        self.assertIn('else { route!(actor, signal, identity, *reply) }', wrapper)
        self.assertIn("checkRows!(base ++ delta, goal, rows, *checked)", wrapper)
        self.assertNotIn(json.dumps(race.OPEN), wrapper)
        for case in learn.CASES[1:]:
            self.assertNotIn(json.dumps(case), wrapper)

    def test_every_subset_of_counterexamples_matches_the_general_learner(self):
        for index, goal in enumerate(learn.TARGETS):
            base = race.OPEN if index else []
            self.assertEqual(len(list(candidates(goal))), (36, 49)[index])
            for mask in range(1 << (len(learn.CASES) - 1)):
                seen = {row[0]: [row[1], row[2], row[3 + index]]
                        for i, row in enumerate(learn.CASES[1:]) if mask & (1 << i)}
                examples = [recover.SEED] + [[key, *row] for key, row in seen.items()]
                program = mm2.compile_program(mm2.synthesize(base, goal, examples))
                with self.subTest(goal=goal, mask=mask):
                    self.assertEqual(base + bounded(base, goal, seen), program)
        # Two diagonal positives with the other two corners marked No
        # need more than two tests. Exhaustion cannot count as a draft.
        self.assertEqual(bounded([], "Open", {"b": ["Active", "Later", "No"],
                                              "c": ["Waiting", "Now", "No"],
                                              "d": ["Waiting", "Later", "Yes"]}), [])

    def test_search_and_replay(self):
        fixture = SearchFixture()
        result = fixture.run("Search")
        self.assertEqual(result["observations"], 72)
        self.assertEqual(fixture.replay(result, fixture.trace), result)
        self.assertEqual(result["grants"], dict(Started=0, Authorized=2, Adopted=2, Kept=0))
        self.assertEqual(result["offers"], dict(AskModel=10, RunTool=3))
        first, second = result["lessons"]
        self.assertEqual((first["witnesses"], second["witnesses"]), (["c", "b"], ["b", "e", "c"]))
        self.assertEqual((first["answer"], second["answer"]), (race.OPEN_ANSWER, ["Ids", ["A"]]))
        reads = [receipt(row)["details"] for row in fixture.trace if receipt(row)["kind"] == "Drafted"]
        self.assertEqual(len(reads), 8)
        self.assertNotEqual(reads[4][0], reads[5][0])
        self.assertEqual(reads[4][1], reads[5][1])
        for _, command in reads[3:]:
            self.assertEqual(command[1:3], [first["ticket"], "Attention"])
        self.assertEqual(reads[-1][1][3], [["Attention", [["Due", "Now"], ["Open", "Yes"]]]])

    def test_pending_replacement_read_cannot_use_the_previous_suggestion(self):
        fixture = SearchFixture()

        def submit(batch):
            return fixture.submit(batch, pending_queue=1 if fixture.batch == 47 else None)

        with self.assertRaisesRegex(ValueError, "DEPLOY_STATE_PENDING"):
            race.exercise(RUN, evidence.KEYS, "Search", submit)
        self.assertEqual(fixture.batch, 48)
        self.assertEqual(receipt(fixture.trace[-2])["kind"], "Drafted")
        self.assertEqual(fixture.state[2], ["Learning", {"b": ["Active", "Later", "No"]}])
        with TemporaryDirectory() as tmp:
            fixture.save(Path(tmp), fixture.trace, scenario="Search", refused="pending")
            report = activation_replay.diagnose(Path(tmp))
        self.assertEqual(report["status"], "incomplete")
        self.assertEqual(report["last_complete_batch"], 47)
        self.assertEqual(report["prefix_receipts"]["Adopted"], 1)

    def test_replacement_read_must_settle_in_a_new_block_before_submission(self):
        fixture = SearchFixture()

        def submit(batch):
            results = fixture.submit(batch)
            if fixture.batch == 48:
                first = fixture.trace[46]["raw"]["views"]["observer"]["block"]
                for view in results[0]["views"].values():
                    view["block"] = first
            return results

        with self.assertRaisesRegex(ValueError, "earlier batch"):
            race.exercise(RUN, evidence.KEYS, "Search", submit)
        self.assertEqual(fixture.batch, 48)
        self.assertEqual(receipt(fixture.trace[-1])["kind"], "Drafted")

        fixture = SearchFixture()
        result = fixture.run("Search")
        for later in (48, 49):
            trace = deepcopy(fixture.trace)
            for view in trace[later - 1]["raw"]["views"].values():
                view["block"] = trace[46]["raw"]["views"]["observer"]["block"]
            with self.subTest(batch=later), self.assertRaisesRegex(ValueError, "earlier batch"):
                fixture.replay(result, trace)

    def test_an_old_draft_cannot_open_review_under_an_identical_new_parent(self):
        fixture = SearchFixture()
        fixture.run("Search")
        draft = [receipt(row) for row in fixture.trace if receipt(row)["kind"] == "Drafted"][-1]
        command = draft["details"][1]
        facts, active, _ = draft["state"]
        kind, retired, *_ = evidence.transition(draft["state"], "owner", ["Retire", active[0][0]], "retire")
        self.assertEqual((kind, retired), ("Retired", [facts, [], []]))
        replaced = [facts, [["new", *active[0][1:]]], []]
        for state in (retired, replaced):
            self.assertEqual(evidence.transition(state, "agent", command, "stale"),
                             ("Ignored", state, ["Quiet"], []))
        # Even a correct candidate with the current parent only opens a review.
        fresh = ["Propose", "new", *command[2:]]
        kind, review, *_ = evidence.transition(replaced, "agent", fresh, "ticket")
        self.assertEqual((kind, review), ("Reviewed", [facts, replaced[1], ["ticket", *command[2:]]]))
        self.assertEqual(evidence.transition(review, "owner", ["Decide", "ticket", "Replace"], "early"),
                         ("Ignored", review, ["Quiet"], []))

    def test_four_agreeing_views_cannot_change_the_second_lesson(self):
        fixture = SearchFixture()
        result = fixture.run("Search")
        for kind, index, path, value, error in (
            ("Drafted", 3, ("details", 1, 1), "genesis", "unrelated draft"),
            ("Drafted", 4, ("details", 1, 3), race.OPEN, "replacement draft"),
            ("Drafted", 5, ("details", 0), "other", "unrelated draft"),
            ("Drafted", 6, ("state", 2), [], "draft changed"),
            ("Drafted", 7, ("details", 1, 3), [["Attention", [["Due", "Now"]]]], "unexpected MM2"),
            ("Revise", 3, ("state", 2), [], "saved examples"),
            ("Complete", 1, ("details", 3, 0), race.OPEN_ANSWER, "wrong native trial"),
            ("Authorized", 1, ("state", 1), [], "authorization"),
            ("Note", -1, ("details",), race.OPEN_ANSWER, "Note"),
        ):
            trace = deepcopy(fixture.trace)
            row = [row for row in trace if receipt(row)["kind"] == kind][index]
            for view in row["raw"]["views"].values():
                target, = view["receipts"]
                for field in path[:-1]:
                    target = target[field]
                target[path[-1]] = value
            with self.subTest(kind=kind, index=index), self.assertRaisesRegex(ValueError, error):
                fixture.replay(result, trace)

    @unittest.skipUnless(os.environ.get("MORK_BIN"), "set MORK_BIN for native MM2")
    def test_all_returned_programs_in_mork(self):
        fixture = SearchFixture()
        fixture.run("Search")
        for row in fixture.trace:
            draft = receipt(row)
            if draft["kind"] == "Drafted":
                base = learn.program(draft["state"][1])
                learn_probe.check_mork(Path(os.environ["MORK_BIN"]), base + draft["details"][1][3])
