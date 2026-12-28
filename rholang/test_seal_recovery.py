"""What a runner can recover when a seal reply arrives after the next read or retirement."""
from copy import deepcopy
from itertools import permutations, product
from unittest import TestCase

from . import activation_race, evidence, gslt, retired_rows, row_cells, row_race, seal_recovery
from .deploy import digest
from .test_activation_race import FINAL, RUN, URI
from .test_row_cells import RowFixture, command
from .test_trial_check import receipt, row
from .test_retired_rows import ready, step, RETIRE, SEAL


def observed(state, deploy, signal=None):
    signal = signal or ["RowSnapshot"]
    _, reply = command(state, signal, deploy)
    return observation(signal, deploy, reply)


def observation(signal, deploy, reply, role="runner"):
    block = f"{int(deploy, 16):064x}" if len(deploy) == 128 else "block-" + deploy
    record = dict(deploy=deploy, state=FINAL, block=block, signer=evidence.KEYS[role],
                  term_sha256=digest(gslt.Call(signal).term(RUN, URI)), receipts=[reply])
    return dict(deploy=deploy, views={node: deepcopy(record) for node in activation_race.READERS})


class SealRecoveryTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.traces = []
        for layout in row_cells.SCENARIOS:
            host = RowFixture(layout)
            host.run(layout)
            cls.traces.append(host.trace)

    def setUp(self):
        self.before, self.sealed, self.fresh, self.retire = [row(self.traces[0], n) for n in range(19, 23)]
        self.prior = receipt(self.traces[0], 19)["details"][1]
        self.done = receipt(self.traces[0], 21)["details"][1]
        self.writer = self.sealed["deploy"]
        self.seal = ["SealRows", self.prior[0]]
        self.attempts = {self.writer: self.seal}
        self.reads = [self.before["deploy"], self.fresh["deploy"]]
        self.empty = observed([], "empty")

    def audit(self, *observations, retired=False, archive=None, change=None):
        retirement = (self.retire["deploy"], "empty") if retired else None
        # Pin the original synthetic checkpoint blocks independently of
        # the observations under test. Each numbered batch was serial here.
        blocks = {row(trace, n)["deploy"]: row(trace, n)["views"]["observer"]["block"]
                  for trace in self.traces for n in (19, 21, 22, 28, 30)}
        order = [*self.reads, *(retirement or ()), *([archive] if archive else [])]
        settled = {dep: (blocks.get(dep, "block-" + dep), i) for i, dep in enumerate(order)}
        if change:
            settled.update(change)
        return seal_recovery.recover(RUN, URI, evidence.KEYS, self.prior, self.attempts,
                                     self.reads, observations, settled=settled, retirement=retirement, archive=archive)

    def test_refuse_conflicting_settlement_record_even_if_all_readers_agree(self):
        block = self.fresh["views"]["observer"]["block"]
        for checkpoint in (("unrelated", 1), (block, 0), (block, True)):
            with self.assertRaisesRegex(ValueError, "settlement"):
                self.audit(self.before, self.fresh, change={self.reads[1]: checkpoint})

    def test_two_layouts_keep_the_witness_without_inferring_a_verdict_or_retry(self):
        for trace in self.traces:
            before, sealed, fresh, retire = [row(trace, n) for n in range(19, 23)]
            witness = [row(trace, 15)["deploy"], ["Witness", "d", "Waiting", "Later", "Yes", "No"]]
            teach = ["Teach", self.prior[0], self.writer, *witness]
            for current, state, winner, action in (
                (fresh, self.done, self.writer, teach),
                (observed(self.prior, fresh["deploy"]), self.prior, None, None),
            ):
                # The journal knows which read is the later one.
                self.reads = [before["deploy"], current["deploy"]]
                expected = dict(witness=witness, seal=winner, live=action, verdicts={self.writer: None})
                self.assertEqual(self.audit(current, before), expected)
                second = observed(state, "second")
                self.reads.append("second")
                for replies in permutations([before, current, second]):
                    self.assertEqual(self.audit(*replies), expected)
                _, retired = command(state, ["RetireTest", self.prior[0]], retire["deploy"], "owner")
                self.assertEqual(retired, receipt(trace, 22))
                history = [self.empty, retire, current, before, second]
                closed = dict(expected, live=None)
                self.assertEqual(self.audit(*history, retired=True), closed)
                # Even after an unsealed read, the seal could have settled
                # before retirement. The late verdict cannot revive the job.
                delayed = dict(closed, seal=self.writer, verdicts={self.writer: "Sealed"})
                self.assertEqual(self.audit(*history, sealed, retired=True), delayed)
                late = observed([], self.writer, self.seal)
                if winner:
                    with self.assertRaises(ValueError):
                        self.audit(*history, late, retired=True)
                else:
                    self.assertEqual(self.audit(*history, late, retired=True),
                                     dict(closed, verdicts={self.writer: "Ignored"}))

    def test_seal_between_reads_and_each_copy_has_its_own_verdict(self):
        self.reads.append("second")
        first = observed(self.prior, self.reads[1])
        self.attempts["copy"] = self.seal
        for winner, other in permutations(self.attempts):
            after, _ = command(self.prior, self.seal, winner)
            history = [observed(after, "second"), first, self.before]
            accepted = observed(self.prior, winner, self.seal)
            ignored = observed(after, other, self.seal)
            for include, verdicts in (([], (None, None)), ([accepted], ("Sealed", None)),
                                      ([ignored], (None, "Ignored")), ([ignored, accepted], ("Sealed", "Ignored"))):
                report = self.audit(*history, *include)
                self.assertEqual(report["live"][2], winner)
                self.assertEqual(report["verdicts"], {winner: verdicts[0], other: verdicts[1]})
            with self.assertRaises(ValueError):
                self.audit(*history, observed(self.prior, other, self.seal))
            with self.assertRaises(ValueError):
                self.audit(*history, observed(after, winner, self.seal))
            with self.assertRaises(ValueError):
                self.audit(self.before, self.fresh, observed(self.prior, "second"))

    def test_different_or_missing_evidence_fails_even_with_unanimous_readers(self):
        for batch in ((self.fresh,), (self.before,), (self.fresh, self.before, self.fresh),
                      (self.before, self.fresh, self.retire), (self.before, self.fresh, self.empty),
                      (self.before, self.fresh, observed([], self.writer, self.seal))):
            with self.assertRaises(ValueError):
                self.audit(*batch)
        with self.assertRaises(ValueError):
            self.audit(self.before, self.fresh, self.retire, retired=True)
        with self.assertRaises(ValueError):
            self.audit(self.before, self.fresh, self.retire, observed(self.done, "empty"), retired=True)
        for index, field, value in (
            (1, "signer", evidence.KEYS["helper"]), (2, "signer", evidence.KEYS["runner"]),
            (1, "block", self.before["views"]["observer"]["block"]), (0, "term_sha256", "other"),
            (3, "state", "DEPLOY_STATE_PENDING"), (4, "term_sha256", "other"),
        ):
            history = deepcopy([self.before, self.fresh, self.retire, self.empty, self.sealed])
            for record in history[index]["views"].values():
                record[field] = value
            with self.assertRaises(ValueError):
                self.audit(*history, retired=True)
        for path, value in (((0,), "other"), ((1, 4), "FirstMismatch"), ((2,), self.prior[2][:1]),
                            ((3, "d", 0), "other"), ((3, "d", 1, 5), "Yes"), ((4, 2), "other")):
            altered = deepcopy(self.done)
            part = altered
            for key in path[:-1]:
                part = part[key]
            part[path[-1]] = value
            with self.assertRaises(ValueError):
                self.audit(self.before, observed(altered, self.fresh["deploy"]))
        for attempts in ({}, {self.writer: ["SealRows", "other"]}, {self.reads[1]: self.seal},
                         {self.prior[3]["d"][0]: self.seal}):
            self.attempts = attempts
            with self.assertRaises(ValueError):
                self.audit(self.before, self.fresh)

    def test_archive_replaces_lost_second_read_and_checks_the_late_verdict(self):
        self.reads = self.reads[:1]
        ticket = self.prior[0]
        signal = ["RetiredRows", ticket]

        def archive(live):
            state, _ = retired_rows.transition((live, []), "owner", ["RetireTest", ticket],
                                               self.retire["deploy"], run=RUN)
            _, reply = retired_rows.transition(state, "runner", signal, "archive", run=RUN)
            return observation(signal, "archive", reply)

        def audit(state, *extra):
            return self.audit(self.before, self.retire, self.empty, archive(state), *extra,
                              retired=True, archive="archive")

        with self.assertRaisesRegex(ValueError, "missing fresh"):
            self.audit(self.before, self.retire, self.empty, retired=True)
        for state in (self.prior, self.done):
            report = audit(state)
            self.assertEqual(report["witness"], self.prior[3]["d"])
            self.assertEqual(report["seal"], self.writer if state == self.done else None)
            self.assertEqual(report["at_retirement"], state[-1])
            self.assertIsNone(report["live"])
            self.assertEqual(report["verdicts"], {self.writer: None})
        ignored = observed([], self.writer, self.seal)
        self.assertEqual(audit(self.done, self.sealed)["verdicts"][self.writer], "Sealed")
        self.assertEqual(audit(self.prior, ignored)["verdicts"][self.writer], "Ignored")
        for state, impossible in ((self.prior, self.sealed), (self.done, ignored)):
            with self.assertRaises(ValueError):
                audit(state, impossible)
        other = deepcopy(self.done)
        other[3]["d"][0] = "substituted"
        with self.assertRaises(ValueError):
            audit(other)
        self.reads.append(self.fresh["deploy"])
        with self.assertRaises(ValueError):
            audit(self.prior, self.fresh)

    def test_a_sealed_pass_has_no_witness(self):
        trace = self.traces[0]
        self.prior = receipt(trace, 28)["details"][1]
        before, sealed, fresh = [row(trace, n) for n in (28, 29, 30)]
        self.attempts = {sealed["deploy"]: ["SealRows", self.prior[0]]}
        self.reads = [before["deploy"], fresh["deploy"]]
        report = self.audit(fresh, before)
        self.assertIsNone(report["witness"])
        self.assertEqual(report["live"], ["Covered", self.prior[0], sealed["deploy"]])
        self.assertEqual(report["verdicts"], {sealed["deploy"]: None})


class SettlementOrders(TestCase):
    def test_only_observations_consistent_with_a_serial_order_pass(self):
        for program in (row_race.ACTIVE, row_race.ACTIVE + row_race.NOW, row_race.CORRECT):
            initial = ready(program, "abdc" if program != row_race.CORRECT else "abcdefgh")
            snapshot = ["RowSnapshot"]
            signals = dict(before=snapshot, first=snapshot, second=snapshot, owner=RETIRE,
                           empty=snapshot, archive=["RetiredRows", "draft"], left=SEAL, right=SEAL)
            # Number each distinct reply at each position. None means
            # missing evidence, distinct from a read of an empty slot.
            variants = {key: [] for key in signals}
            for key in ("left", "right", "archive"):
                variants[key].append(None)
            possible = set()
            for order in permutations(("first", "second", "owner", "left", "right")):
                if not order.index("first") < order.index("second") < order.index("owner"):
                    continue
                state = initial
                results = {}
                for key in ("before", *order, "empty", "archive"):
                    role = "owner" if key == "owner" else "runner"
                    state, reply = step(state, signals[key], key, role)
                    raw = observation(signals[key], key, reply, role)
                    if raw not in variants[key]:
                        variants[key].append(raw)
                    results[key] = variants[key].index(raw)
                choices = [(0, results[k]) if k in ("left", "right", "archive") else (results[k],)
                           for k in signals]
                possible.update(product(*choices))
            self.assertEqual(len(possible), 76)

            # Mix the replies across histories, including pairs that
            # disagree about the winner or contradict the retained book.
            reads, retirement = ["before", "first", "second"], ["owner", "empty"]
            accepted = set()
            total = 0
            for indices in product(*(range(len(items)) for items in variants.values())):
                total += 1
                picked = {k: variants[k][i] for k, i in zip(signals, indices, strict=True)}
                archive = "archive" if picked["archive"] else None
                order = [*reads, *retirement] + ([archive] if archive else [])
                settled = {d: ("block-" + d, i) for i, d in enumerate(order)}
                observed = [raw for raw in reversed(picked.values()) if raw]
                try:
                    report = seal_recovery.recover(RUN, URI, evidence.KEYS, initial[0], dict(left=SEAL, right=SEAL),
                                                   reads, observed, settled=settled, retirement=retirement, archive=archive)
                except ValueError:
                    continue
                accepted.add(indices)
                self.assertIsNone(report["live"])
                for key in ("left", "right"):
                    raw = picked[key]
                    kind = raw["views"]["observer"]["receipts"][0]["kind"] if raw else None
                    self.assertEqual(report["verdicts"][key], kind)
            self.assertEqual(total, 576)
            self.assertEqual(accepted, possible)
