"""Transport and evidence checks for Trials. Only a shard run can test the Rholang."""
from copy import deepcopy
from itertools import permutations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import activation_race as race, activation_replay, evidence, gslt, trial_collection, trial_worker
from .deploy import digest
from .test_activation_race import FINAL, RUN, URI, Fixture


class TrialFixture:
    """Supply synthetic receipts for the adapter, varying delivery order inside each batch."""

    def __init__(self, order=(0, 1, 2), reverse=False):
        self.order = order
        self.reverse = reverse
        self.state = [gslt.initial(), [], []]
        self.slots = {}
        self.trace = []
        self.journal = []
        self.batch = 0

    def reply(self, request, deploy):
        if self.batch == 1:
            assert request['term'] == trial_collection.install(RUN, evidence.KEYS)
            return dict(run=RUN, kind='Installed', uri=URI, version=1)

        (run, signal), _ = json.JSONDecoder().raw_decode(request['term'].split('entry!(', 1)[1])
        assert run == RUN and request['term'] == gslt.Call(signal).term(RUN, URI)
        facts, _, review = self.state
        receipt = dict(run=RUN, kind='Ignored', effect=['Quiet'], details=[])
        if signal == ['Trials']:
            record = [self.state, self.slots] if len(review) == 3 else []
            return dict(receipt, kind='Trials', details=[deploy, record])
        if signal[0] == 'Trial':
            _, ticket, mode = signal
            if request['role'] != 'runner' or not review or ticket != review[0] or mode in self.slots:
                return receipt
            effect = ['Quiet'] if mode == 'Replace' else ['RunTool', facts[2][1], 'Open']
            result = [['Ids', ['B', 'A']], effect]
            self.slots[mode] = [deploy, result]
            return dict(receipt, kind='Complete' if len(self.slots) == 3 else 'Stored',
                        details=[ticket, mode, deploy, result])
        if signal[0] == 'Report' and len(self.slots) != 3:
            return dict(receipt, state=self.state)

        response = Fixture.execute(self.state, request, deploy)
        self.state = response['state']
        if response['kind'] in ('Hear', 'Kept', 'Adopted'):
            self.slots = {}
        return response

    def submit(self, batch):
        self.batch += 1
        count = len(batch)
        replies = [None] * count
        start = len(self.trace)
        order = self.order if count == 3 else range(count)
        if count == 2 and self.reverse:
            order = reversed(range(count))
        for index in order:
            request = batch[index]
            queue, role = request['queue'], request['role']
            deploy = f'{start+index+1:0128x}'
            receipt = self.reply(request, deploy)
            view = dict(state=FINAL, block=f'{start+index+1:064x}', deploy=deploy,
                        term_sha256=digest(request['term']), signer=evidence.KEYS[role], receipts=[receipt])
            replies[index] = dict(queue=queue, deploy=deploy,
                                  views={node: deepcopy(view) for node in race.READERS})
            for stage in ('prepared', 'accepted'):
                self.journal.append(dict(batch=self.batch, queue=queue, stage=stage, role=role, deploy=deploy))
        for req, reply in zip(batch, replies, strict=True):
            self.trace.append(dict(batch=self.batch, batch_size=count, role=req['role'], queue=req['queue'], raw=reply))
        return replies

    def run(self):
        return race.exercise(RUN, evidence.KEYS, 'Trials', self.submit)


class TrialTests(unittest.TestCase):
    def test_render_keeps_authentication_and_all_admission_checks(self):
        term = trial_collection.install(RUN, evidence.KEYS)
        previous = evidence.install(RUN, evidence.KEYS)
        self.assertTrue(term.startswith(previous.partition('  contract entry(')[0]))
        self.assertEqual(term.count('contract entry('), 1)
        self.assertEqual(term.count('contract govern('), 1)
        self.assertEqual(term.count('for (@facts, @active, @progress <- cell)'), 1)
        self.assertNotIn('RUN_ID', term)
        self.assertNotIn('AUTHENTICATED_ENTRY', term)
        for role, key in evidence.KEYS.items():
            self.assertIn(f'"{key}" => role!("{role}")', term)
        with self.assertRaises(ValueError):
            trial_collection.install(RUN, dict(evidence.KEYS, runner=evidence.KEYS['agent']))

    def test_mixed_batches_and_duplicate_completions(self):
        for order in permutations(range(3)):
            for reverse in (False, True):
                with self.subTest(order=order, reverse=reverse):
                    result = TrialFixture(order, reverse).run()
                    self.assertEqual(result['answer'], ['Ids', ['B', 'A']])
                    self.assertEqual(result['next_lesson'], 'Attention')
                    self.assertEqual(result['grants'], dict(Started=0, Authorized=1, Kept=2, Adopted=1))

    def test_replay_rejects_reports_from_different_reviews_and_extra_completion(self):
        fixture = TrialFixture()
        result = fixture.run()
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            lifecycle = {row['raw']['deploy']: {} for row in fixture.trace}
            (path/'result.json').write_text(json.dumps(dict(scenario='Trials', result=result, lifecycle=lifecycle)))
            (path/'sent.jsonl').write_text(''.join(json.dumps(row)+'\n' for row in fixture.journal))

            def replay(trace):
                (path/'trace.jsonl').write_text(''.join(json.dumps(row)+'\n' for row in trace))
                return activation_replay.verify(path)

            self.assertEqual(replay(fixture.trace), result)
            for fault, message in [('slot', 'wrong stored'), ('duplicate', 'duplicate completion'),
                                   ('early', 'expected Ignored'), ('effect', 'unexpected effect')]:
                trace = deepcopy(fixture.trace)
                for row in trace:
                    views = row['raw']['views']
                    receipt, = views['observer']['receipts']
                    kind = receipt['kind']
                    if fault == 'slot' and kind == 'Trials' and receipt['details'][1] and len(receipt['details'][1][1]) == 2:
                        for view in views.values():
                            view['receipts'][0]['details'][1][1]['Keep'][0] = 'other'
                    elif fault == 'duplicate' and row['batch_size'] == 2 and kind == 'Ignored':
                        for view in views.values():
                            view['receipts'][0]['kind'] = 'Complete'
                    elif fault == 'early' and kind == 'Ignored' and 'state' in receipt:
                        for view in views.values():
                            view['receipts'][0]['kind'] = 'Compared'
                    elif fault == 'effect' and kind == 'Stored':
                        for view in views.values():
                            view['receipts'][0]['effect'] = ['RunTool', 'x', 'Open']
                    else:
                        continue
                    break
                else:
                    self.fail(f'fixture has no target for {fault}')
                with self.subTest(fault=fault), self.assertRaisesRegex(ValueError, message):
                    replay(trace)

    def test_worker_requires_related_observation(self):
        receipt = dict(run=RUN, kind='Trials', effect=['Quiet'], details=['read', []])
        self.assertEqual(trial_worker.next_trial(receipt, 'read', RUN), ['Idle'])
        with self.assertRaises(ValueError):
            trial_worker.next_trial(receipt, 'other', RUN)
        with self.assertRaises(ValueError):
            trial_worker.next_trial(receipt, 'read', 'other')
