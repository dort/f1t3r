"""Transport and evidence checks for Trials. Only a shard run can test the Rholang."""
from copy import deepcopy
from itertools import permutations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import activation_race as race, activation_replay, evidence, gslt, learn, mm2, recover_probe
from . import trial_collection, trial_worker
from .deploy import digest
from .test_activation_race import FINAL, RUN, URI, Fixture


class TrialFixture:
    """Supply synthetic receipts for the adapter, varying delivery order inside each batch."""

    keys = evidence.KEYS

    def __init__(self, order=(0, 1, 2), reverse=False, *, orders=None):
        self.order = order
        self.reverse = reverse
        self.orders = orders or {}
        self.state = [gslt.initial(), [], []]
        self.slots = {}
        self.trace = []
        self.journal = []
        self.batch = 0

    def review_snapshot(self):
        # Compared and Authorized change the cell but leave the original
        # Reviewed snapshot in the book until cancellation or reset.
        facts, active, progress = self.state
        review = progress[1] if progress[:1] == ['Compared'] else progress
        return [facts, active, review] if len(review) == 3 else []

    def reply(self, request, deploy):
        if self.batch == 1:
            assert request['term'] == trial_collection.install(RUN, evidence.KEYS)
            return dict(run=RUN, kind='Installed', uri=URI, version=1)

        (run, signal), _ = json.JSONDecoder().raw_decode(request['term'].split('entry!(', 1)[1])
        assert run == RUN and request['term'] == gslt.Call(signal).term(RUN, URI)
        snapshot = self.review_snapshot()
        receipt = dict(run=RUN, kind='Ignored', effect=['Quiet'], details=[])
        if signal[0] in ('Trial', 'Trials') and request['role'] != 'runner':
            return receipt
        if signal == ['Trials']:
            record = deepcopy([snapshot, self.slots]) if snapshot else []
            return dict(receipt, kind='Trials', details=[deploy, record])
        if signal[0] == 'Trial':
            _, ticket, mode = signal
            if not snapshot or ticket != snapshot[2][0] or mode in self.slots or mode not in learn.MODES:
                return receipt
            facts, active, (_, goal, delta) = snapshot
            effect = ['Quiet'] if mode == 'Replace' else ['RunTool', facts[2][1], goal]
            result = [learn.query(facts, learn.program(active) + delta, goal), effect]
            self.slots[mode] = [deploy, result]
            return dict(receipt, kind='Complete' if len(self.slots) == 3 else 'Stored',
                        details=[ticket, mode, deploy, result])
        if signal[0] == 'Report' and len(self.slots) != 3:
            return dict(receipt, state=self.state)

        response = Fixture.execute(self.state, request, deploy)
        self.state = response['state']
        if response['kind'] in ('Reviewed', 'Stale', 'Hear', 'Kept', 'Adopted', 'Retired'):
            self.slots = {}
        return response

    def deploy_id(self, number):
        return f'{number:0128x}'

    def submit(self, batch, *, pending_queue=None):
        self.batch += 1
        count = len(batch)
        replies = [None] * count
        start = len(self.trace)
        order = self.order if count == 3 else range(count)
        if count == 2 and self.reverse:
            order = reversed(range(count))
        for index in self.orders.get(self.batch, order):
            request = batch[index]
            queue, role = request['queue'], request['role']
            deploy = self.deploy_id(start + index + 1)
            if queue == pending_queue:
                view = dict(state='DEPLOY_STATE_PENDING', deploy=deploy)
            else:
                receipt = self.reply(request, deploy)
                view = dict(state=FINAL, block=f'{start+index+1:064x}', deploy=deploy,
                            term_sha256=digest(request['term']), signer=self.keys[role], receipts=[receipt])
            replies[index] = dict(queue=queue, deploy=deploy,
                                  views={node: deepcopy(view) for node in race.READERS})
            for stage in ('prepared', 'accepted'):
                self.journal.append(dict(batch=self.batch, queue=queue, stage=stage, role=role, deploy=deploy))
        for req, reply in zip(batch, replies, strict=True):
            self.trace.append(dict(batch=self.batch, batch_size=count, role=req['role'], queue=req['queue'], raw=reply))
        return replies

    def run(self, scenario='Trials'):
        return race.exercise(RUN, self.keys, scenario, self.submit)

    def save(self, path, trace, **outcome):
        outcome['lifecycle'] = {row['raw']['deploy']: {} for row in self.trace}
        (path/'result.json').write_text(json.dumps(outcome))
        (path/'sent.jsonl').write_text(''.join(json.dumps(row)+'\n' for row in self.journal))
        (path/'trace.jsonl').write_text(''.join(json.dumps(row)+'\n' for row in trace))

    def replay(self, result, trace):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            self.save(path, trace, scenario=result['scenario'], result=result)
            return activation_replay.verify(path)


# Rendered at 40b754a with RUN and evidence.KEYS. Trials and TrialTurn
# share one installation. Every other scenario has its own signed term.
ORIGINAL_COLLECTORS = {
    (): 'f067cc16a582c20815d4065b3904c66186c66fdd048f68a7a8cd752ebb34cf14',
    ('checked',): '942f1df4bab927336a34d5b1c361692daff8d6ae99323a9af1b8f598f6f3f1d7',
    ('search',): '3ee7591a9928fb21921605bd7619e18fb56b28d216ba226cf63b26ea5eceb856',
    ('search', 'linked'): '7fa8b72f7efd274f47dd1d78e7267c404b9465d75eb1110d3716d58858b6625a',
    ('search', 'linked', 'pruned'): '862b9d89e6cef0cd6a0ae72b67d2cfb32480329053bf34d3e6e4f37bf049bfba',
}


class CollectorInstallationTests(unittest.TestCase):
    def test_only_a_computed_result_can_start_waiting_for_the_book(self):
        for options, original in ORIGINAL_COLLECTORS.items():
            with self.subTest(options=options):
                term = trial_collection.install(RUN, evidence.KEYS, **dict.fromkeys(options, True))
                copy = term.split('match a.nth(2) {')[1].split('\n              }')[0]
                self.assertIn('["AskModel", n, _] =>', copy)
                self.assertTrue(copy.endswith('_ => out!([])'))
                self.assertEqual(term.count('for (@result <- computed) { for (@current <- book) {'), 1)
                previous = trial_collection.replay_installation(term, original)
                self.assertEqual(digest(previous), original)
                self.assertIn('for (@result <- computed; @current <- book)', previous)
                # Both spellings wait on computed alone. Only & would join the book.
                for source in (previous, term):
                    self.assertNotRegex(source, r'for \([^)]*(?:&[^)]*<- book|<- book[^)]*&)')
                # Neither partial edit is a known installation.
                no_default = term.replace('                _ => out!([])\n', '')
                with_default = previous.replace(copy.rsplit('\n', 1)[0], copy)
                joined = previous.replace('computed; @current', 'computed & @current')
                for mixed in (no_default, with_default, joined):
                    with self.assertRaisesRegex(ValueError, 'signed term'):
                        trial_collection.replay_installation(term, digest(mixed))

    def test_replay_still_requires_one_installation_across_all_readers(self):
        fixture = TrialFixture()
        result = fixture.run()
        views = fixture.trace[0]['raw']['views']
        views['observer']['term_sha256'] = ORIGINAL_COLLECTORS[()]
        with self.assertRaisesRegex(ValueError, 'signed term'):
            fixture.replay(result, fixture.trace)
        for view in views.values():
            view['term_sha256'] = ORIGINAL_COLLECTORS[()]
        self.assertEqual(fixture.replay(result, fixture.trace), result)
        for view in views.values():
            view['term_sha256'] = ORIGINAL_COLLECTORS[('checked',)]
        with self.assertRaisesRegex(ValueError, 'signed term'):
            fixture.replay(result, fixture.trace)


class StoppedTrialTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)

    def stop(self, scenario='Trials', number=35, queue=1):
        fixture = TrialFixture(order=(1, 2, 0), reverse=True)

        def submit(batch):
            return fixture.submit(batch, pending_queue=queue if fixture.batch + 1 == number else None)

        with self.assertRaisesRegex(ValueError, 'DEPLOY_STATE_PENDING') as failed:
            race.exercise(RUN, evidence.KEYS, scenario, submit)
        self.assertEqual(fixture.batch, number)
        fixture.save(self.path, fixture.trace, scenario=scenario, refused=str(failed.exception))
        return fixture

    def test_earlier_collector_can_still_be_diagnosed_at_a_pending_trial(self):
        fixture = self.stop()
        for view in fixture.trace[0]['raw']['views'].values():
            view['term_sha256'] = ORIGINAL_COLLECTORS[()]
        fixture.save(self.path, fixture.trace, scenario='Trials', refused='pending')
        report = activation_replay.diagnose(self.path)
        self.assertEqual(report['last_complete_batch'], 34)
        self.assertNotIn('receipt_kind', report['queues'][0])
        self.assertEqual(report['queues'][1]['receipt_kind'], 'Stored')

    def test_first_shard_stop_keeps_the_other_queues_evidence(self):
        fixture = self.stop()
        self.assertEqual((len(fixture.trace), len(fixture.journal)), (38, 76))
        with self.assertRaisesRegex(ValueError, 'need a completed run'):
            activation_replay.verify(self.path)
        report = activation_replay.diagnose(self.path)
        self.assertEqual(report['status'], 'incomplete')
        self.assertEqual((report['last_complete_batch'], report['checked_deploys']), (34, 36))
        self.assertEqual(report['prefix_receipts']['Complete'], 1)
        self.assertEqual(report['prefix_receipts']['Kept'], 1)
        self.assertNotIn('Adopted', report['prefix_receipts'])
        self.assertEqual(report['queues'], [dict(queue=1, state='DEPLOY_STATE_PENDING'),
                                            dict(queue=2, state=FINAL, receipt_kind='Stored', mode='Augment')])
        # Hypothetical later observation. The worker can name an empty slot
        # but cannot tell whether an outstanding request will fill it.
        receipt = dict(run=RUN, kind='Trials', effect=['Quiet'],
                       details=['read', [fixture.state, fixture.slots]])
        self.assertEqual(set(fixture.slots), {'Augment'})
        self.assertEqual(trial_collection.resume(receipt, 'read', RUN),
                         ['Trial', fixture.state[2][0], 'Keep'])

    def test_partial_live_pair_does_not_prove_cancellation(self):
        for queue, other, kind in ((1, 2, 'Hear'), (2, 1, 'Stored')):
            self.stop('TrialTurn', 25, queue)
            report = activation_replay.diagnose(self.path)
            self.assertEqual(report['last_complete_batch'], 24)
            self.assertEqual(report['queues'][other - 1]['receipt_kind'], kind)
            self.assertEqual(report['queues'][queue - 1]['state'], 'DEPLOY_STATE_PENDING')

    def test_concurrent_deploys_can_share_a_block_but_not_one_from_the_prefix(self):
        fixture = self.stop(number=21)
        # Queue 1 is pending. Both settled siblings can share a verdict block.
        for view in fixture.trace[-1]['raw']['views'].values():
            view['block'] = fixture.trace[-2]['raw']['views']['observer']['block']
        fixture.save(self.path, fixture.trace, scenario='Trials', refused='pending')
        self.assertEqual(activation_replay.diagnose(self.path)['last_complete_batch'], 20)
        for view in fixture.trace[-1]['raw']['views'].values():
            view['block'] = fixture.trace[-4]['raw']['views']['observer']['block']
        fixture.save(self.path, fixture.trace, scenario='Trials', refused='pending')
        with self.assertRaisesRegex(ValueError, 'earlier batch'):
            activation_replay.diagnose(self.path)

    def test_expired_trial_has_no_receipt_and_count_stays_separate(self):
        fixture = self.stop(number=21)
        for view in fixture.trace[-3]['raw']['views'].values():
            view['state'] = 'DEPLOY_STATE_EXPIRED'
        fixture.save(self.path, fixture.trace, scenario='Trials', refused='expired')
        report = activation_replay.diagnose(self.path)
        self.assertEqual(report['last_complete_batch'], 20)
        self.assertEqual(report['queues'][0], dict(queue=1, state='DEPLOY_STATE_EXPIRED'))
        self.assertEqual([q['receipt_kind'] for q in report['queues'][1:]], ['Stored', 'Stored'])
        self.assertNotIn('Stored', report['prefix_receipts'])

    def test_partial_verdicts_must_match_the_open_review(self):
        for batch, missing, sibling, changes in [
            (35, 1, 2, [dict(kind='Complete'), dict(kind='Ignored', details=[]),
                        dict(kind='Act', effect=['RunTool', ['Zero'], 'Open'])]),
            (25, 1, 2, [dict(kind='Ignored'), dict(state=[gslt.initial(), [], []]),
                        dict(effect=['AskModel'])]),
            (40, 2, 1, [dict(kind='Stored'), dict(details=['old evidence'])]),
            (43, 1, 2, [dict(kind='Stored')]),
        ]:
            fixture = self.stop('TrialTurn', batch, missing)
            self.assertEqual(activation_replay.diagnose(self.path)['stopped_batch'], batch)
            for change in changes:
                trace = deepcopy(fixture.trace)
                row, = [r for r in trace if r['batch'] == batch and r['queue'] == sibling]
                for view in row['raw']['views'].values():
                    view['receipts'][0].update(change)
                fixture.save(self.path, trace, scenario='TrialTurn', refused='stopped')
                with self.subTest(batch=batch, change=change), self.assertRaises(ValueError):
                    activation_replay.diagnose(self.path)

    def test_expired_keep_and_settled_augment_at_batch_35(self):
        fixture = self.stop()
        for view in fixture.trace[-2]['raw']['views'].values():
            view['state'] = 'DEPLOY_STATE_EXPIRED'
        fixture.save(self.path, fixture.trace, scenario='Trials', refused='expired')
        report = activation_replay.diagnose(self.path)
        self.assertEqual((report['last_complete_batch'], report['checked_deploys']), (34, 36))
        self.assertEqual(report['queues'], [dict(queue=1, state='DEPLOY_STATE_EXPIRED'),
                                            dict(queue=2, state=FINAL, receipt_kind='Stored', mode='Augment')])
        for result in ([['Ids', ['C']], ['Quiet']], [['Ids', ['B', 'A']], ['Quiet']],
                       [['Ids', ['B', 'A']], ['RunTool', ['Zero'], 'Open']]):
            for view in fixture.trace[-1]['raw']['views'].values():
                view['receipts'][0]['details'][3] = result
            fixture.save(self.path, fixture.trace, scenario='Trials', refused='expired')
            with self.subTest(result=result), self.assertRaisesRegex(ValueError, 'wrong native trial'):
                activation_replay.diagnose(self.path)

    def test_a_pending_last_writer_might_have_won_but_an_expired_one_cannot(self):
        fixture = self.stop(number=43)
        # Both queues requested the missing Replace. The first poll can
        # precede the other queue's verdict, even if it eventually wins.
        for view in fixture.trace[-1]['raw']['views'].values():
            view['receipts'][0].update(kind='Ignored', details=[])
        fixture.save(self.path, fixture.trace, scenario='Trials', refused='stopped')
        report = activation_replay.diagnose(self.path)
        self.assertEqual(report['queues'][1]['receipt_kind'], 'Ignored')
        self.assertEqual(report['prefix_receipts']['Complete'], 1)
        for view in fixture.trace[-2]['raw']['views'].values():
            view['state'] = 'DEPLOY_STATE_EXPIRED'
        fixture.save(self.path, fixture.trace, scenario='Trials', refused='expired')
        with self.assertRaises(ValueError):
            activation_replay.diagnose(self.path)

    def test_pending_slot_can_explain_one_completion_only(self):
        fixture = self.stop(number=21)
        for view in fixture.trace[-1]['raw']['views'].values():
            view['receipts'][0]['kind'] = 'Complete'
        fixture.save(self.path, fixture.trace, scenario='Trials', refused='stopped')
        report = activation_replay.diagnose(self.path)
        self.assertEqual(report['queues'][-1]['receipt_kind'], 'Complete')
        self.assertNotIn('Complete', report['prefix_receipts'])
        for view in fixture.trace[-2]['raw']['views'].values():
            view['receipts'][0]['kind'] = 'Complete'
        fixture.save(self.path, fixture.trace, scenario='Trials', refused='stopped')
        with self.assertRaisesRegex(ValueError, 'duplicate completion'):
            activation_replay.diagnose(self.path)
        for view in fixture.trace[-3]['raw']['views'].values():
            view['state'] = 'DEPLOY_STATE_EXPIRED'
        for view in fixture.trace[-2]['raw']['views'].values():
            view['receipts'][0]['kind'] = 'Stored'
        fixture.save(self.path, fixture.trace, scenario='Trials', refused='expired')
        with self.assertRaisesRegex(ValueError, 'missing mode'):
            activation_replay.diagnose(self.path)

    def test_diagnostic_requires_a_refusal_and_missing_verdict(self):
        fixture = TrialFixture()
        result = fixture.run()
        fixture.save(self.path, fixture.trace, scenario='Trials', result=result)
        with self.assertRaisesRegex(ValueError, 'need a refused run'):
            activation_replay.diagnose(self.path)
        fixture.save(self.path, fixture.trace, scenario='Trials', refused='other failure')
        with self.assertRaisesRegex(ValueError, 'expected a missing verdict'):
            activation_replay.diagnose(self.path)

    def test_incomplete_evidence_is_still_checked(self):
        fixture = self.stop()
        for fault, message in [('prefix', 'wrong native trial'), ('reader', 'contradictory'),
                               ('sibling', 'unrelated trial'), ('term', 'signed term'),
                               ('journal', 'journal mismatch')]:
            trace = deepcopy(fixture.trace)
            if fault == 'prefix':
                row = next(r for r in trace if r['batch'] == 21)
                for view in row['raw']['views'].values():
                    view['receipts'][0]['details'][0] = 'another'
            elif fault == 'reader':
                trace[-2]['raw']['views']['validator1']['state'] = 'DEPLOY_STATE_EXPIRED'
            elif fault == 'sibling':
                for view in trace[-1]['raw']['views'].values():
                    view['receipts'][0]['details'][1] = 'Keep'
            elif fault == 'term':
                trace[-1]['raw']['views']['validator3']['term_sha256'] = 'wrong'
            fixture.save(self.path, trace, scenario='Trials', refused='stopped')
            if fault == 'journal':
                journal = self.path/'sent.jsonl'
                journal.write_text(''.join(journal.read_text().splitlines(keepends=True)[:-1]))
            with self.subTest(fault=fault), self.assertRaisesRegex(ValueError, message):
                activation_replay.diagnose(self.path)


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
                    self.assertEqual(result['observations'], 66)
                    self.assertNotIn('interruption', result)
                    self.assertEqual(result['answer'], ['Ids', ['B', 'A']])
                    self.assertEqual(result['next_lesson'], 'Attention')
                    self.assertEqual(result['grants'], dict(Started=0, Authorized=1, Kept=2, Adopted=1))

    def test_live_turn_and_trial_share_a_batch_in_either_order(self):
        for reverse, verdict in ((False, 'Stored'), (True, 'Ignored')):
            with self.subTest(verdict=verdict):
                fixture = TrialFixture(reverse=reverse)
                result = fixture.run('TrialTurn')
                self.assertEqual((result['observations'], len(fixture.journal)), (67, 134))
                self.assertEqual(result['grants'], dict(Started=0, Authorized=1, Kept=2, Adopted=1))
                self.assertEqual(result['offers'], dict(AskModel=10, RunTool=4))
                self.assertEqual(result['next_lesson'], 'Attention')
                event, = [i for i, row in enumerate(fixture.trace)
                          if row['batch_size'] == 2 and row['role'] == 'agent']
                proposal, trial, turn, check = fixture.trace[event-2:event+2]
                self.assertEqual((trial['batch'], trial['role'], trial['queue']), (turn['batch'], 'runner', 1))
                self.assertEqual(turn['queue'], 2)
                self.assertEqual(result['interruption'], dict(ticket=proposal['raw']['deploy'],
                                 trial=trial['raw']['deploy'], event=turn['raw']['deploy'], verdict=verdict))
                self.assertEqual(check['raw']['views']['observer']['receipts'][0]['details'],
                                 [check['raw']['deploy'], []])
                self.assertEqual(fixture.replay(result, fixture.trace), result)

    def test_trialturn_with_different_winners_in_the_paired_batches(self):
        # One serialization consistent with Claude's 17:31 run. Here queue 2
        # beats queue 1 at Hear, but queue 1 wins the duplicate Replace.
        fixture = TrialFixture(orders={21: (0, 2, 1), 25: (1, 0), 35: (1, 0),
                                       40: (0, 2, 1), 43: (0, 1)})
        result = fixture.run('TrialTurn')
        self.assertEqual((fixture.batch, len(fixture.trace), len(fixture.journal)), (60, 67, 134))
        self.assertEqual(result['interruption']['verdict'], 'Ignored')
        batches = {}
        for row in fixture.trace:
            receipt, = row['raw']['views']['observer']['receipts']
            batches.setdefault(row['batch'], []).append(receipt)
        self.assertEqual({n: [r['kind'] for r in group] for n, group in batches.items() if len(group) > 1},
                         {21: ['Stored', 'Complete', 'Stored'], 25: ['Ignored', 'Hear'],
                          35: ['Stored', 'Stored'], 40: ['Ignored', 'Stored', 'Stored'],
                          43: ['Complete', 'Ignored']})
        self.assertEqual([(n, r['details'][1]) for n, group in batches.items()
                          for r in group if r['kind'] == 'Complete'], [(21, 'Augment'), (43, 'Replace')])
        for n in (26, 33, 49):
            self.assertEqual(batches[n][0]['details'][1], [])
        self.assertEqual(batches[56][0]['details'], ['Ids', ['B', 'A']])
        self.assertEqual(batches[60][0]['state'][2], ['Learning', {'b': ['Active', 'Later', 'No']}])
        self.assertEqual(fixture.replay(result, fixture.trace), result)

    def test_open_must_preserve_the_count_through_the_next_lesson(self):
        for scenario in ('Trials', 'TrialTurn'):
            fixture = TrialFixture(reverse=True)
            result = fixture.run(scenario)
            # Pause, Inspect and Revise all agree on the same damaged history.
            # The Open answer, rule, witness and summary are still correct.
            for row in fixture.trace[-3:]:
                for view in row['raw']['views'].values():
                    history = view['receipts'][0]['state'][0][3][1]
                    previous_rest = history[2][2][2]
                    self.assertEqual(previous_rest[2][1], ['Did', 'count', ['Count', '3']])
                    previous_rest[2] = previous_rest[2][2]
            with self.subTest(scenario=scenario), self.assertRaisesRegex(ValueError, 'Pause'):
                fixture.replay(result, fixture.trace)

    def test_fresh_learner_uses_the_saved_attention_example(self):
        fixture = TrialFixture(reverse=True)
        result = fixture.run('TrialTurn')
        facts, active, learning = fixture.state
        # A hypothetical Inspect after the last batch. Only the worker
        # that sees b should get past the first failed Attention draft.
        for progress, witness in ((learning, 'e'), ([], 'b')):
            kind, state, effect, details = evidence.transition(
                [facts, active, progress], 'agent', ['Inspect'], 'fresh')
            command = recover_probe.disposable(dict(run=RUN, kind=kind, state=state, effect=effect, details=details))
            self.assertEqual(command[:3], ['Propose', result['ticket'], 'Attention'])
            program = mm2.compile_program(command[3])
            self.assertEqual(program[:len(race.OPEN)], race.OPEN)
            self.assertEqual(learn.example(program, 'Attention')[:2], ['Witness', witness])

    def test_live_turn_receipts_must_connect_even_if_the_last_read_is_correct(self):
        fixture = TrialFixture()
        result = fixture.run('TrialTurn')
        for batch, path, value, message in [
            (3, ('effect', 2), ['Nil'], 'Ask'),
            (27, ('state', 0, 4), ['Ready'], 'Ask'),
            (30, ('state', 0, 3), ['Past', ['Nil']], 'Ask'),
            (37, ('details',), ['Witness', 'b', 'Active', 'Later', 'No', 'Yes'], 'Reviewed'),
            (41, ('details',), ['Ids', ['B', 'A']], 'Ignored'),
            (54, ('state', 2), [], 'Hear'),
            (55, ('effect', 2), ['Nil'], 'Ask'),
            (56, ('state', 1), [], 'Note'),
            (56, ('state', 2), ['Practice', 'Open'], 'Note'),
            (58, ('state', 0, 2), ['At', ['Zero']], 'Pause'),
        ]:
            trace = deepcopy(fixture.trace)
            row, = [row for row in trace if row['batch'] == batch]
            for view in row['raw']['views'].values():
                target, = view['receipts']
                for field in path[:-1]:
                    target = target[field]
                target[path[-1]] = value
            with self.subTest(batch=batch, path=path), self.assertRaisesRegex(ValueError, message):
                fixture.replay(result, trace)

    def test_missing_verdict_of_either_competitor_stops_before_the_next_batch(self):
        for index in (0, 1):
            for state in ('DEPLOY_STATE_PENDING', 'DEPLOY_STATE_EXPIRED'):
                fixture = TrialFixture()

                def submit(batch):
                    results = fixture.submit(batch)
                    if [r['role'] for r in batch] == ['runner', 'agent']:
                        results[index]['views']['observer']['state'] = state
                    return results

                with self.subTest(index=index, state=state), self.assertRaisesRegex(ValueError, state):
                    race.exercise(RUN, evidence.KEYS, 'TrialTurn', submit)
                self.assertEqual([r['role'] for r in fixture.trace[-2:]], ['runner', 'agent'])

    def test_replay_rejects_broken_cancellation_even_if_next_lesson_succeeded(self):
        # Each mutation is shared by all four readers. The evidence can agree and still be wrong.
        for reverse in (False, True):
            fixture = TrialFixture(reverse=reverse)
            result = fixture.run('TrialTurn')
            event = next(i for i, row in enumerate(fixture.trace)
                         if row['raw']['deploy'] == result['interruption']['event'])
            faults = [
                (-1, dict(kind='Complete'), 'unexpected competing trial'),
                (-1, dict(details=['other']), 'unexpected competing trial' if reverse else 'wrong native trial'),
                (0, dict(kind='Ignored'), 'Hear did not cancel'),
                (0, dict(state=gslt.initial()), 'Hear did not cancel'),
                (1, dict(details=['different read', []]), 'still present'),
                (1, dict(details=[fixture.trace[event+1]['raw']['deploy'], ['stale']]), 'still present'),
                (2, dict(state=[gslt.initial(), [], ['old']]), 'reopened'),
                (6, dict(state=[gslt.initial(), [], []]), 'Pause'),
                (7, dict(kind='Stored'), 'expected Ignored'),
                (8, dict(details=[fixture.trace[event+8]['raw']['deploy'], ['stale']]), 'cancelled record'),
            ]
            for offset, change, message in faults:
                trace = deepcopy(fixture.trace)
                for view in trace[event+offset]['raw']['views'].values():
                    view['receipts'][0].update(change)
                with self.subTest(reverse=reverse, offset=offset, change=change):
                    with self.assertRaisesRegex(ValueError, message):
                        fixture.replay(result, trace)

    def test_replay_rejects_reports_from_different_reviews_and_extra_completion(self):
        fixture = TrialFixture()
        result = fixture.run()
        self.assertEqual(fixture.replay(result, fixture.trace), result)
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
                fixture.replay(result, trace)

    def test_next_attention_draft_must_save_the_counterexample(self):
        for scenario in ('Trials', 'TrialTurn'):
            fixture = TrialFixture()
            result = fixture.run(scenario)
            view = fixture.trace[-1]['raw']['views']['observer']['receipts'][0]
            self.assertEqual(view['details'], ['Witness', 'b', 'Active', 'Later', 'No', 'Yes'])
            self.assertEqual(view['state'][2], ['Learning', {'b': ['Active', 'Later', 'No']}])
            for index, change, message in [
                (-2, dict(details=[fixture.trace[-2]['raw']['deploy'], 'Attention',
                                   ['other', 'Active', 'Now', 'Yes']]), 'observation'),
                (-1, dict(kind='Reviewed'), 'next lesson'),
                (-1, dict(details=['Witness', 'b', 'Active', 'Later', 'Yes', 'No']), 'next lesson'),
                (-1, dict(state=[*view['state'][:2], []]), 'next lesson'),
                (-1, dict(state=[*view['state'][:2], ['Learning', {'c': ['Waiting', 'Now', 'Yes']}]]),
                 'next lesson'),
            ]:
                trace = deepcopy(fixture.trace)
                for reader in trace[index]['raw']['views'].values():
                    reader['receipts'][0].update(change)
                with self.subTest(scenario=scenario, change=change), self.assertRaisesRegex(ValueError, message):
                    fixture.replay(result, trace)

    def test_ignored_trials_never_contribute_evidence(self):
        fixture = TrialFixture()
        result = fixture.run('TrialTurn')
        for batch, message in [(39, 'helper trial'), (40, 'old result'), (43, 'duplicate trial')]:
            trace = deepcopy(fixture.trace)
            row, = [r for r in trace if r['batch'] == batch
                    and r['raw']['views']['observer']['receipts'][0]['kind'] == 'Ignored']
            for view in row['raw']['views'].values():
                view['receipts'][0]['details'] = ['stale evidence']
            with self.subTest(batch=batch), self.assertRaisesRegex(ValueError, message):
                fixture.replay(result, trace)

    def test_worker_requires_related_observation(self):
        receipt = dict(run=RUN, kind='Trials', effect=['Quiet'], details=['read', []])
        self.assertEqual(trial_worker.next_trial(receipt, 'read', RUN), ['Idle'])
        with self.assertRaises(ValueError):
            trial_worker.next_trial(receipt, 'other', RUN)
        with self.assertRaises(ValueError):
            trial_worker.next_trial(receipt, 'read', 'other')
