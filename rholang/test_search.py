"""Bounded search reference and synthetic receipts. No Rholang runtime or shard."""
from copy import deepcopy
from itertools import combinations, product
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import activation_race as race, activation_replay, evidence, gslt, learn, learn_probe, mm2
from . import recover, search, trial_collection
from .test_activation_race import RUN, URI
from .test_trial_collection import TrialFixture


def candidates(goal, *, pruned=False):
    fields = search.FIELDS + ([["Open", "Yes"]] if goal == "Attention" else [])
    options = search.field_options(goal) if pruned else {"required": fields, "either": fields}
    for test in options["required"]:
        yield [[goal, [test]]]
    for left, right in combinations(options["required"], 2):
        yield [[goal, [left, right]]]
    for left, right in combinations(options["either"], 2):
        yield [[goal, [left]], [goal, [right]]]


def draft_work(base, goal, witnesses, *, pruned=False):
    """Count programs and row derivations in the installed order, independent of map insertion."""
    rows = [recover.SEED[1:]] + [witnesses[k] for k, *_ in learn.CASES[1:] if k in witnesses]
    count = checks = 0
    for count, delta in enumerate(candidates(goal, pruned=pruned), 1):
        for status, due, want in rows:
            checks += 1
            if ((goal, "Yes") in mm2.derive(base + delta, status, due)) != (want == "Yes"):
                break
        else:
            return delta, count, checks
    return [], count, checks


class SearchFixture(TrialFixture):
    pruned = False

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
        delta, _, _ = draft_work(learn.program(active), goal, progress[1] if progress else {}, pruned=self.pruned)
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
        self.assertNotRegex(term, r"RUN_ID|AUTHENTICATED_ENTRY|WITNESS_KEYS|SEED_CASE|FIELDS|_OPTIONS")
        wrapper = search.contracts(RUN)
        self.assertIn("<<- cell", wrapper)
        self.assertNotRegex(wrapper, r"cell!|book!|govern!|admit!|rewrite!|resume!|\s<- cell")
        self.assertIn('else { route!(actor, signal, identity, *reply) }', wrapper)
        self.assertIn("checkRows!(base ++ delta, goal, rows, *checked)", wrapper)
        self.assertNotIn(json.dumps(race.OPEN), wrapper)
        for case in learn.CASES[1:]:
            self.assertNotIn(json.dumps(case), wrapper)

    def test_pruned_installer_uses_the_seed_only_for_mandatory_tests(self):
        wrapper = search.contracts(RUN, pruned=True)
        self.assertNotRegex(wrapper, r"REQUIRED_OPTIONS|EITHER_OPTIONS|FIELDS|WITNESS_KEYS|SEED_CASE")
        self.assertIn('"One", fields.get("required"), *result', wrapper)
        self.assertIn('"Both", fields.get("required"), *out', wrapper)
        self.assertIn('"Either", fields.get("either"), *out', wrapper)
        for goal, prefix in (("Open", '"genesis", "Open", []'), ("Attention", 'parent, "Attention", program')):
            extras = [["Open", "Yes"]] if goal == "Attention" else []
            options = {"required": [["Status", "Active"], ["Due", "Now"]] + extras,
                       "either": search.FIELDS + extras}
            self.assertIn(f"config!({prefix}, {json.dumps(options)})", wrapper)
        self.assertIn("checkRows!(base ++ delta, goal, rows, *checked)", wrapper)
        with self.assertRaisesRegex(ValueError, "Linked"):
            trial_collection.install(RUN, evidence.KEYS, search=True, pruned=True)

    def test_every_subset_of_counterexamples_matches_the_general_learner(self):
        for index, goal in enumerate(learn.TARGETS):
            base = race.OPEN if index else []
            self.assertEqual(len(list(candidates(goal))), (36, 49)[index])
            self.assertEqual(len(list(candidates(goal, pruned=True))), (18, 27)[index])
            maxima = (0, 0, 0, 0)
            for mask in range(1 << (len(learn.CASES) - 1)):
                seen = {row[0]: [row[1], row[2], row[3 + index]]
                        for i, row in enumerate(learn.CASES[1:]) if mask & (1 << i)}
                examples = [recover.SEED] + [[key, *row] for key, row in seen.items()]
                program = mm2.compile_program(mm2.synthesize(base, goal, examples))
                with self.subTest(goal=goal, mask=mask):
                    delta, count, rows = draft_work(base, goal, seen)
                    pruned, tried, checks = draft_work(base, goal, seen, pruned=True)
                    self.assertEqual(base + delta, program)
                    self.assertEqual(pruned, delta)
                    self.assertLessEqual(tried, count)
                    self.assertLessEqual(checks, rows)
                    maxima = tuple(map(max, maxima, (count, rows, tried, checks)))
            self.assertEqual(maxima, ((24, 39, 6, 21), (28, 44, 6, 22))[index])

    def test_pruning_preserves_the_first_solution_or_exhaustion_for_arbitrary_other_labels(self):
        # Change each non-seed label independently, including omitting it.
        # The general learner can try larger programs, so compare with the
        # original bounded search on these synthetic lessons.
        cases = learn.CASES[1:]
        for goal, base in (("Open", []), ("Attention", race.OPEN)):
            for labels in product((None, "Yes", "No"), repeat=len(cases)):
                seen = {k: [s, d, label] for (k, s, d, *_), label in zip(cases, labels, strict=True) if label}
                original, count, rows = draft_work(base, goal, seen)
                pruned, tried, checks = draft_work(base, goal, seen, pruned=True)
                self.assertEqual(pruned, original, (goal, labels))
                self.assertLessEqual(tried, count)
                self.assertLessEqual(checks, rows)

    def test_pruning_keeps_disjuncts_that_do_not_match_the_seed(self):
        # Waiting must still be available as an alternative to Active.
        seen = {"c": ["Waiting", "Now", "Yes"], "b": ["Active", "Later", "Yes"]}
        self.assertEqual(draft_work([], "Open", seen, pruned=True), (race.OPEN, 6, 16))
        self.assertEqual(draft_work([], "Open", seen), (race.OPEN, 24, 34))
        # Two diagonal positives with the other two corners marked No
        # need more than two tests. Exhaustion cannot count as a draft.
        diagonal = {"b": ["Active", "Later", "No"], "c": ["Waiting", "Now", "No"],
                    "d": ["Waiting", "Later", "Yes"]}
        for pruned in (False, True):
            self.assertEqual(draft_work([], "Open", diagonal, pruned=pruned)[0], [])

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
