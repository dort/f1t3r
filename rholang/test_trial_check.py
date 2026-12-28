"""Synthetic settled and interrupted runs for the TrialCheck receipt protocol."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import activation_race as race, activation_replay, evidence, gslt, trial_collection, trial_worker
from .test_activation_race import RUN, URI
from .test_trial_collection import ORIGINAL_COLLECTORS, TrialFixture


class CheckedFixture(TrialFixture):
    def reply(self, request, deploy):
        if self.batch == 1:
            assert request['term'] == trial_collection.install(RUN, evidence.KEYS, checked=True)
            return dict(run=RUN, kind='Installed', uri=URI, version=1)
        (_, signal), _ = json.JSONDecoder().raw_decode(request['term'].split('entry!(', 1)[1])
        before, slots = self.review_snapshot(), self.slots
        review = before[2] if before else []
        reply = super().reply(request, deploy)
        if reply['kind'] == 'Hear' and before:
            reply['details'] = ['Cleared', [before, slots]]
        if signal[0] == 'Trial' and request['role'] == 'runner':
            _, ticket, mode = signal
            result = []
            if reply['kind'] in ('Stored', 'Complete'):
                check = ['Matched', review[0]]
                result = reply['details'][-1]
            elif not review:
                check = ['Closed']
            elif review[0] != ticket:
                check = ['Other', review[0]]
            elif mode in slots:
                check = ['Duplicate', review[0], slots[mode][0]]
            else:
                check = ['Unsupported', review[0]]
            reply['details'] = [ticket, mode, deploy, check, result]
        return reply


def row(trace, batch, queue=1):
    return next(r['raw'] for r in trace if r['batch'] == batch and r['queue'] == queue)


def receipt(trace, batch, queue=1):
    return row(trace, batch, queue)['views']['observer']['receipts'][0]


def replace_details(trace, batch, queue, details):
    altered = deepcopy(trace)
    for view in row(altered, batch, queue)['views'].values():
        view['receipts'][0]['details'] = details
    return altered


class TrialCheckTests(unittest.TestCase):
    def test_three_mode_names_cannot_make_a_corrupt_book_ready(self):
        f = CheckedFixture()
        f.run('TrialCheck')
        observed = receipt(f.trace, 44)
        read, (snapshot, _) = observed['details']
        for slot in (None, ['writer', ['garbage']], ['writer', [['Witness'], ['Quiet']]]):
            broken = deepcopy(observed)
            broken['details'][1][1]['Replace'] = slot
            self.assertEqual(trial_collection.resume(broken, read, RUN), ['Unverified', snapshot[2][0]])

    def test_book_survives_comparison_and_authorization_then_resets_on_stale(self):
        f = CheckedFixture()
        f.run('TrialCheck')
        snapshot, slots = receipt(f.trace, 44)['details'][1]
        ticket = snapshot[2][0]

        def send(role, signal, deploy):
            return f.reply(dict(role=role, term=gslt.Call(signal).term(RUN, URI)), deploy)

        for batch in (45, 46):
            f.state, f.slots = receipt(f.trace, batch)['state'], deepcopy(slots)
            read = send('runner', ['Trials'], 'read')
            self.assertEqual(read['details'][1], [snapshot, slots])
            self.assertEqual(trial_worker.next_trial(read, 'read', RUN), ['Ready', ticket])
            self.assertEqual(send('helper', ['Trials'], 'wrong')['kind'], 'Ignored')
            late = send('runner', ['Trial', ticket, 'Keep'], 'late')
            self.assertEqual(late['details'][3], ['Duplicate', ticket, slots['Keep'][0]])
            self.assertEqual(send('agent', ['Event', 'count'], 'turn')['details'],
                             ['Cleared', [snapshot, slots]])
            self.assertEqual(send('runner', ['Trials'], 'closed')['details'][1], [])

        f.state, f.slots = receipt(f.trace, 46)['state'], deepcopy(slots)
        approval = f.state[2][4][0]
        self.assertEqual(send('runner', ['Activate', approval, evidence.BUILD, []], 'reset')['kind'], 'Stale')
        read = send('runner', ['Trials'], 'after')
        self.assertEqual(read['details'][1], [snapshot, {}])
        self.assertEqual(trial_worker.next_trial(read, 'after', RUN), ['Trial', ticket, 'Keep'])
        report = ['Report', snapshot, receipt(f.trace, 45)['state'][2][3]]
        self.assertEqual(send('runner', report, 'early')['kind'], 'Ignored')
        self.assertEqual(send('runner', ['Trial', ticket, 'Keep'], 'first')['kind'], 'Stored')
        self.assertEqual(read['details'][1][1], {})

    def test_distinct_installation_preserves_roles_and_report_gate(self):
        old = trial_collection.install(RUN, evidence.KEYS)
        new = trial_collection.install(RUN, evidence.KEYS, checked=True)
        self.assertNotIn('slotCheck', old)
        self.assertEqual(new.count('contract slotCheck('), 1)
        for call in ('slotCheck!(start,', 'slotCheck!(current,', 'ready!(["Cleared", removed])'):
            self.assertEqual(new.count(call), 1)

        def gates(source):
            return (source.split('contract inspectBook(')[1].split('contract route(')[0],
                    source.split('contract entry(')[1])

        self.assertEqual(gates(new), gates(old))
        with self.assertRaises(ValueError):
            trial_collection.install(RUN, evidence.KEYS, checked=True, search=True)

    def test_trial_and_cancellation_agree_in_both_orders(self):
        for turn_first in (False, True):
            fixture = CheckedFixture(reverse=turn_first)
            result = fixture.run('TrialCheck')
            trace = fixture.trace
            ticket = row(trace, 24)['deploy']
            trial = row(trace, 25)['deploy']
            verdict = ['Closed'] if turn_first else ['Matched', ticket]
            self.assertEqual(result['interruption']['check'], verdict)
            self.assertEqual(result['observations'], 67)
            self.assertEqual(result['grants'], dict(Started=0, Authorized=1, Kept=2, Adopted=1))
            self.assertEqual(receipt(trace, 25)['details'][:4], [ticket, 'Keep', trial, verdict])
            cleared = receipt(trace, 25, 2)['details']
            slots = {} if turn_first else {'Keep': [trial, receipt(trace, 25)['details'][4]]}
            self.assertEqual(cleared, ['Cleared', [receipt(trace, 24)['state'], slots]])
            self.assertEqual(receipt(trace, 26)['details'][1], [])
            self.assertEqual(receipt(trace, 32)['details'][3], ['Closed'])
            self.assertEqual(receipt(trace, 39)['details'], [])  # helper
            self.assertEqual(receipt(trace, 40)['details'][3], ['Other', result['ticket']])
            winner = 2 if turn_first else 1
            self.assertEqual(receipt(trace, 43, 3 - winner)['details'][3],
                             ['Duplicate', result['ticket'], row(trace, 43, winner)['deploy']])
            self.assertEqual(fixture.replay(result, trace), result)

    def test_original_collector_cannot_mix_cancellations_with_identical_later_reads(self):
        # The reported order had Hear first at 25 and queue 2 completing at 43.
        # Change only the order at 25. Both histories use the same synthetic IDs.
        runs = []
        for order in ((1, 0), (0, 1)):
            fixture = CheckedFixture(orders={25: order, 43: (1, 0)})
            result = fixture.run('TrialCheck')
            for view in row(fixture.trace, 1)['views'].values():
                view['term_sha256'] = ORIGINAL_COLLECTORS[('checked',)]
            self.assertEqual(fixture.replay(result, fixture.trace), result)
            runs.append((fixture, result))

        first, second = (fixture.trace for fixture, _ in runs)
        self.assertEqual(receipt(first, 24), receipt(second, 24))
        self.assertEqual([r for r in first if r['batch'] > 25], [r for r in second if r['batch'] > 25])
        for (fixture, result), other in zip(runs, (second, first), strict=True):
            mixed = replace_details(fixture.trace, 25, 2, receipt(other, 25, 2)['details'])
            with self.assertRaisesRegex(ValueError, 'Hear did not cancel'):
                fixture.replay(result, mixed)

    def test_worker_bound_to_a_proposal_stops_at_closure_or_reproposal(self):
        fixture = CheckedFixture()
        fixture.run('TrialCheck')
        trace = fixture.trace
        cancelled, old, current = (row(trace, n)['deploy'] for n in (24, 34, 37))
        self.assertEqual(receipt(trace, 34)['state'][2][1:], receipt(trace, 37)['state'][2][1:])
        for batch, ticket, answer in [(26, cancelled, ['Idle']), (42, old, ['Changed', current]),
                                      (42, current, ['Trial', current, 'Replace']),
                                      (44, old, ['Changed', current]), (44, current, ['Ready', current])]:
            self.assertEqual(trial_collection.resume(receipt(trace, batch), row(trace, batch)['deploy'],
                                                     RUN, ticket), answer)

    def test_agreement_cannot_hide_a_wrong_check_or_wrong_cleared_record(self):
        fixture = CheckedFixture()
        result = fixture.run('TrialCheck')
        trace = fixture.trace
        for batch, queue, path, replacement in [
            (21, 2, [3, 1], 'other'), (25, 1, [3], ['Closed']), (25, 1, [2], 'another writer'),
            (25, 2, [1, 0, 2, 0], 'other'), (25, 2, [1, 1], {}),
            (25, 2, [1, 1, 'Keep', 0], 'other'), (25, 2, [1, 1, 'Keep', 1, 0], ['Ids', ['C']]),
            (32, 1, [0], result['ticket']), (32, 1, [3], ['Other', result['ticket']]),
            (32, 1, [4], ['fake result']), (40, 1, [3], ['Closed']), (40, 1, [3, 1], 'old'),
            (43, 2, [3, 2], row(trace, 43, 2)['deploy']), (43, 2, [], []),
        ]:
            details = deepcopy(receipt(trace, batch, queue)['details'])
            target = details
            for field in path[:-1]:
                target = target[field]
            if path:
                target[path[-1]] = replacement
            else:
                details = replacement
            with self.subTest(batch=batch, path=path), self.assertRaises(ValueError):
                fixture.replay(result, replace_details(trace, batch, queue, details))
        with self.assertRaisesRegex(ValueError, 'signed term'):
            fixture.replay(dict(result, scenario='TrialTurn'), trace)

    def test_partial_batch_checks_the_other_deploy_without_awarding_a_verdict(self):
        for batch, pending, sibling, field in [(25, 1, 2, [1, 1, 'Keep', 0]), (25, 2, 1, [3]),
                                                (40, 2, 1, [3, 1]), (43, 1, 2, [3, 2])]:
            # Poll the winner before finality, but see its effect in the other receipt.
            fixture = CheckedFixture(orders={25: (1, 0) if pending == 2 else (0, 1)})
            fixture.run('TrialCheck')
            fixture.trace = [r for r in fixture.trace if r['batch'] <= batch]
            fixture.journal = [r for r in fixture.journal if r['batch'] <= batch]
            raw = row(fixture.trace, batch, pending)
            raw['views'] = {node: dict(deploy=raw['deploy'], state='DEPLOY_STATE_PENDING')
                            for node in race.READERS}
            with self.subTest(batch=batch, pending=pending), TemporaryDirectory() as tmp:
                path = Path(tmp)

                def diagnose(trace):
                    fixture.save(path, trace, scenario='TrialCheck', refused='pending')
                    return activation_replay.diagnose(path)

                partial = diagnose(fixture.trace)
                self.assertEqual(partial['last_complete_batch'], batch - 1)
                self.assertNotIn('receipt_kind', partial['queues'][pending - 1])
                settled = partial['queues'][sibling - 1]
                if batch == 25 and pending == 1:
                    self.assertEqual(settled['removed'], ['Keep'])
                else:
                    self.assertEqual(settled['check'], receipt(fixture.trace, batch, sibling)['details'][3])
                details = deepcopy(receipt(fixture.trace, batch, sibling)['details'])
                target = details
                for key in field[:-1]:
                    target = target[key]
                target[field[-1]] = 'unrelated'
                with self.assertRaises(ValueError):
                    diagnose(replace_details(fixture.trace, batch, sibling, details))
                for view in raw['views'].values():
                    view['state'] = 'DEPLOY_STATE_EXPIRED'
                if batch == 40:
                    self.assertEqual(diagnose(fixture.trace)['last_complete_batch'], 39)
                else:
                    with self.assertRaises(ValueError):
                        diagnose(fixture.trace)
