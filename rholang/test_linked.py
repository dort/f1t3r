"""Private Attention scripts and synthetic receipts. No Rholang runtime or service."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import activation_race as race, activation_replay, evidence, gslt, learn, linked, trial_collection
from .test_search import RUN, URI, SearchFixture, draft_work, receipt


def run_copy(snapshot, mode, status, *, active_delivery=False):
    """Execute the actual candidate with the MM2 reference, separate from the host's oracle."""
    _, active, proposal = snapshot
    rules = active if mode == "Keep" else active + [[*proposal, mode]]
    facts = gslt.initial()
    due = active_delivery and status == "Delivered"
    first = ["Row", "B", "Active", "Now"] if due else ["Row", "B", "Waiting", "Later"]
    facts[3] = ["Past", ["Add", ["Did", "ledger", first], ["Nil"]]]
    state = [facts, rules, []]

    def issue(actor, signal):
        nonlocal state
        kind, state, effect, extra = learn.transition(state, actor, signal, "copy")
        assert kind != "Ignored" and state[1:] == [rules, []]
        return effect, extra

    issue("agent", ["Event", "linked"])
    trace = []
    for tool, result in (("Attention", ["Ids", ["B"] if due else []]), ("ledger", ["Row", "B", status, "Now"]),
                         ("Attention", ["Ids", ["B"] if status == "Waiting" else []])):
        n = issue("agent", ["Step"])[0][1]
        effect, extra = issue("helper", ["Answer", n, ["Wants", tool]])
        trace.append([effect, extra])
        if effect[0] == "RunTool":
            issue("helper", ["Result", n, tool, result])
    n = issue("agent", ["Step"])[0][1]
    issue("helper", ["Answer", n, ["Rests"]])
    return ["Passed", trace, state[0]]


class LinkedFixture(SearchFixture):
    active_delivery = False

    def linked_result(self, mode):
        parent, _, program, _ = self.state[1][0]
        return ["Linked", parent, program + self.state[2][2],
                run_copy(self.state, mode, "Waiting"),
                run_copy(self.state, mode, "Delivered", active_delivery=self.active_delivery)]

    def reply(self, request, deploy):
        if self.batch == 1:
            assert request["term"] == trial_collection.install(RUN, evidence.KEYS, search=True,
                                                               linked=True, pruned=self.pruned)
            return dict(run=RUN, kind="Installed", uri=URI, version=1)
        reply = super().reply(request, deploy)
        if reply["kind"] in ("Stored", "Complete") and self.state[2][1] == "Attention":
            _, mode, _, result = reply["details"]
            result.append(self.linked_result(mode))
        return reply


class LinkedTests(unittest.TestCase):
    def test_pruned_search_preserves_every_linked_submission_and_reply_after_installation(self):
        original, pruned = LinkedFixture(), LinkedFixture()
        pruned.pruned = True
        reference = original.run("Linked")
        result = pruned.run("Pruned")
        self.assertEqual(result, dict(reference, scenario="Pruned"))
        self.assertEqual(pruned.replay(result, pruned.trace), result)
        self.assertNotEqual(pruned.trace[0], original.trace[0])
        self.assertEqual(pruned.trace[1:], original.trace[1:])
        self.assertEqual(pruned.journal, original.journal)
        # The two histories use identical synthetic IDs. A changed scenario
        # label must still fail the check of the installation term.
        with self.assertRaisesRegex(ValueError, "signed term"):
            pruned.replay(reference, pruned.trace)

        work = {}
        for row in pruned.trace:
            draft = receipt(row)
            if draft["kind"] == "Drafted":
                _, active, progress = draft["state"]
                goal = draft["details"][1][2]
                seen = progress[1] if progress else {}
                _, programs, rows = draft_work(learn.program(active), goal, seen, pruned=True)
                work[row["batch"]] = (programs, rows)
        self.assertEqual(work, {21: (1, 1), 23: (2, 4), 25: (6, 16), 45: (1, 1),
                                47: (2, 4), 48: (2, 4), 50: (4, 10), 52: (6, 17)})

    def test_only_copy_transitions_and_no_change_to_earlier_installations(self):
        source = Path(linked.__file__).with_suffix(".rho").read_text()
        self.assertNotRegex(source, r"\b(cell|book|entry|route|govern|resume|publish|register)\b")
        term = trial_collection.install(RUN, evidence.KEYS, search=True, linked=True)
        self.assertEqual(term.count(source), 1)
        self.assertIn("linkedTrial!(start.nth(0), mode, *computed)", term)
        self.assertIn('out!("Diverged", [ticket, mode, identity, branch, discrepancy])', term)
        self.assertEqual(term.count("book!([snapshot, next])"), 1)
        self.assertEqual(term.count("contract entry("), 1)
        self.assertNotIn("walkCopy", trial_collection.install(RUN, evidence.KEYS, search=True))

    def test_two_branches_for_each_mode_then_an_unchanged_live_turn(self):
        fixture = LinkedFixture()
        result = fixture.run("Linked")
        self.assertEqual(fixture.replay(result, fixture.trace), result)
        self.assertEqual(result["observations"], 72)
        self.assertEqual(result["grants"], dict(Started=0, Authorized=2, Adopted=2, Kept=0))
        self.assertEqual(result["offers"], dict(AskModel=10, RunTool=3))
        self.assertEqual(result["lessons"][1]["answer"], ["Ids", ["A"]])
        snapshot = receipt(fixture.trace[52])["state"]
        record, slots = receipt(fixture.trace[57])["details"][1]
        self.assertEqual(snapshot, record)
        self.assertEqual(receipt(fixture.trace[58])["state"], snapshot)
        self.assertEqual(receipt(fixture.trace[63])["details"][1], [])
        for mode in learn.MODES:
            comparison = slots[mode][1][2]
            self.assertEqual(comparison, linked.expected(snapshot, mode))
            for branch, ids in zip(comparison[3:], (["B"], []), strict=True):
                _, calls, facts = branch
                self.assertEqual(facts[1], ["Turn", ["Rest"]])
                self.assertEqual(facts[3][1][2][1], ["Did", "Attention", ["Ids", ids]])
                self.assertEqual(sum(effect[0] == "RunTool" for effect, _ in calls),
                                 1 if mode == "Replace" else 3)
        self.assertEqual(trial_collection.resume(receipt(fixture.trace[57]),
                                                 fixture.trace[57]["raw"]["deploy"], RUN),
                         ["Ready", snapshot[2][0]])

    def test_rivals_ignoring_due_date_waiting_or_delivery(self):
        # Each rival changes a different prediction. Augment can still
        # reach the same final memory by taking the service's correct Result.
        for tests, branch, call in (([["Open", "Yes"]], "Waiting", 0),
                                    ([["Status", "Active"], ["Due", "Now"]], "Waiting", 2),
                                    ([["Due", "Now"]], "Delivered", 2)):
            snapshot = [gslt.initial(), [["id", "Open", race.OPEN, "Replace"]],
                        ["ticket", "Attention", [["Attention", tests]]]]
            for mode in ("Augment", "Replace"):
                with self.subTest(tests=tests, mode=mode):
                    _, trace, after = run_copy(snapshot, mode, branch)
                    _, wanted, final = linked.branch(mode, branch)
                    self.assertNotEqual(trace[call], wanted[call])
                    self.assertEqual(after == final, mode == "Augment")

    def test_four_readers_agree_on_bad_evidence(self):
        fixture = LinkedFixture()
        result = fixture.run("Linked")
        program = receipt(fixture.trace[54])["details"][3][2][2]
        for batch, path, replacement in (
            (55, [1], "another-parent"),
            (55, [2], [program[1], program[0], program[2]]),
            (55, [3, 1, 0, 0], ["Quiet"]),
            (56, [3, 1, 2, 1], ["Ids", []]),
            (56, [4, 1, 2, 1], ["Ids", ["B"]]),
            (57, [3, 1, 2, 0], ["RunTool", ["Next", ["Next", ["Zero"]]], "Attention"]),
            (57, [3, 2, 2], ["At", ["Zero"]]),
            (57, [4, 2, 3, 1, 2, 2, 2], ["Nil"]),
            (57, [4], []),
        ):
            trace = deepcopy(fixture.trace)
            for view in trace[batch-1]["raw"]["views"].values():
                value = view["receipts"][0]["details"][3][2]
                for key in path[:-1]:
                    value = value[key]
                value[path[-1]] = replacement
            with self.subTest(batch=batch, path=path), self.assertRaisesRegex(ValueError, "wrong native trial"):
                fixture.replay(result, trace)

        trace = deepcopy(fixture.trace)
        for view in trace[57]["raw"]["views"].values():
            view["receipts"][0]["details"][1][1]["Keep"][1].pop()
        with self.assertRaisesRegex(ValueError, "wrong trial record"):
            fixture.replay(result, trace)

    def test_unsettled_last_trial_cannot_be_used_as_a_completed_comparison(self):
        fixture = LinkedFixture()

        def submit(batch):
            return fixture.submit(batch, pending_queue=1 if fixture.batch == 56 else None)

        with self.assertRaisesRegex(ValueError, "PENDING"):
            race.exercise(RUN, evidence.KEYS, "Linked", submit)
        self.assertEqual(set(fixture.slots), {"Keep", "Augment"})
        with TemporaryDirectory() as tmp:
            fixture.save(Path(tmp), fixture.trace, scenario="Linked", refused="pending")
            diagnosis = activation_replay.diagnose(Path(tmp))
        self.assertEqual(diagnosis["last_complete_batch"], 56)
        for kind in ("Complete", "Compared", "Authorized", "Adopted"):
            self.assertEqual(diagnosis["prefix_receipts"][kind], 1)
