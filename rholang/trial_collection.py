"""Render the native trial collector. Check settled observations, never simulate an execution."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from textwrap import indent

from . import evidence
from .activation_race import OPEN, OPEN_ANSWER, checked_turn
from .probe import require

COUNT_EVENT = 'turn.during-review.count'


def install(run, keys, *, search=False, linked=False, pruned=False):
    # Reuse the tested signer, registry and dispatch envelope. Split before
    # taking the live cell, so a runner never has to take it to record a trial.
    require(not pruned or (search and linked), 'Pruned requires the Linked search scenario')
    source = evidence.install(run, keys)
    boundary = '  contract entry(@envelope, reply) = {'
    require(source.count(boundary) == 1 and source.endswith('}\n'), 'unexpected MM2 entry')
    prefix, entry = source[:-2].split(boundary)
    start = '              for (@actor <- role; @facts, @active, @pending <- cell) {'
    end = '\n            }\n            _ => Nil'
    require(entry.count(start) == entry.count(end) == 1, 'unexpected kernel dispatch')
    head, tail = entry.split(start)
    body, rest = tail.split(end)
    require(body.count('govern!(') == 1 and body.count('cell!(') == 1, 'unknown state owner')
    handler = 'request' if search else 'route'
    dispatch = f'              for (@actor <- role) {{ {handler}!(actor, signal, *actual.toString(), *reply) }}'
    entry = boundary + head.replace('info, role, updated', 'info, role') + dispatch + end + rest
    if search:
        from .search import contracts
        entry = contracts(run, pruned=pruned).replace('    AUTHENTICATED_ENTRY', indent(entry.rstrip(), '  '))
    native = Path(__file__).with_suffix('.rho').read_text().replace('RUN_ID', run)
    if linked:
        from .linked import extend
        native = extend(native)
    return prefix + native.replace('    AUTHENTICATED_ENTRY', indent(entry.rstrip(), '  ')) + '}\n'


def resume(receipt, read, run):
    """A new process gets only the settled trial observation, with no coordinator memory."""
    with TemporaryDirectory() as directory:
        worker = Path(__file__).with_name('trial_worker.py').resolve()
        result = subprocess.run([sys.executable, '-IBS', str(worker)], env={}, cwd=directory,
                                input=json.dumps([receipt, read, run]), capture_output=True,
                                text=True, check=True, timeout=10)
        return json.loads(result.stdout)


def require_empty(expect, message):
    reply, read = expect('runner', ['Trials'], 'Trials')
    require(reply['details'] == [read, []], message)


def trial_slot(pair, ticket, mode, number, goal='Open', answer=OPEN_ANSWER, *, comparison=None):
    """Bind the copy's proposed effect to the pre-turn counter, never a later live one."""
    reply, deploy = pair
    effect = ['Quiet'] if mode == 'Replace' else ['RunTool', number, goal]
    result = [answer, effect]
    if comparison is not None:
        result.append(comparison)
    require(reply['details'] == [ticket, mode, deploy, result], 'wrong native trial outcome')
    return [deploy, result]


def check_hear(reply, facts):
    history = ['Add', ['User', COUNT_EVENT], facts[3][1]]
    after = ['State', ['Turn', ['Think']], facts[2], ['Past', history], ['Ready']]
    require(reply['kind'] == 'Hear' and reply['state'] == [after, [], []] and reply['details'] == [],
            'Hear did not cancel the review and preserve the live history')


def interrupt(batch, expect, issue, ledger, facts, ticket, concurrent):
    """Vary only when Keep is submitted relative to the live count request."""
    trial = ('runner', ['Trial', ticket, 'Keep'])
    number = facts[2][1]
    interruption = {}

    def submit_turn(role, signal):
        if signal[0] != 'Event':
            response = issue(role, signal)
            require(response[0]['state'][1:] == [[], []], 'review reopened during live turn')
            return response

        if concurrent:
            attempt, heard = batch([trial, (role, signal)])
        else:
            attempt = expect(*trial, 'Stored')
            heard = issue(role, signal)
        reply, deploy = attempt
        if reply['kind'] == 'Stored':
            trial_slot(attempt, ticket, 'Keep', number)
        else:
            require(reply['kind'] == 'Ignored' and reply['details'] == [], 'unexpected competing trial')
        check_hear(heard[0], facts)
        if concurrent:
            require_empty(expect, 'trial record still present after Hear')
            interruption.update(ticket=ticket, trial=deploy, verdict=reply['kind'], event=heard[1])
        return heard

    # Hear cancels the pending ticket. The entire turn must then match
    # the same turn on the unmodified agent with no review in progress.
    seed, outcome = checked_turn(submit_turn, ledger, 'count', 'during-review', [facts, [], []])
    require(outcome['invoked'] and outcome['result'] == ['Count', '3'], 'wrong live count')
    late, _ = expect('runner', ['Trial', ticket, 'Replace'], 'Ignored')
    require(late['details'] == [], 'late trial returned evidence')
    require_empty(expect, 'cancelled record survived')
    return seed, interruption


def start(batch, expect, issue, ledger, seed, *, concurrent):
    """Interrupt one review with a turn, close another, then repropose identical clauses."""
    def propose(facts):
        receipt, ticket = expect('agent', ['Propose', 'genesis', 'Open', OPEN], 'Reviewed')
        require(receipt['state'] == [facts, [], [ticket, 'Open', OPEN]], 'unexpected proposal')
        return ticket

    # A control with all three processes submitted at once. Which slot fills
    # last is determined by the shard. Keep must still close a complete review.
    control = propose(seed[0])
    modes = ('Keep', 'Augment', 'Replace')
    group = batch([('runner', ['Trial', control, mode]) for mode in modes])
    require(sorted(reply['kind'] for reply, _ in group) == ['Complete', 'Stored', 'Stored'],
            'three simultaneous trials must complete once')
    record, read = expect('runner', ['Trials'], 'Trials')
    observation, (snapshot, slots) = record['details']
    require(observation == read and snapshot == [seed[0], [], [control, 'Open', OPEN]]
            and set(slots) == set(modes), 'wrong parallel control')
    for mode, pair in zip(modes, group, strict=True):
        require(slots[mode] == trial_slot(pair, control, mode, seed[0][2][1]), 'wrong parallel result')
    kept, _ = expect('owner', ['Decide', control, 'Keep'], 'Kept')
    require(kept['state'] == seed, 'closing the control changed the original')
    interrupted = propose(seed[0])
    seed, interruption = interrupt(batch, expect, issue, ledger, seed[0], interrupted, concurrent)
    old = propose(seed[0])
    partial = ('Keep', 'Augment')
    attempts = batch([('runner', ['Trial', old, mode]) for mode in partial])
    for mode, pair in zip(partial, attempts, strict=True):
        require(pair[0]['kind'] == 'Stored', 'old trials did not settle')
        trial_slot(pair, old, mode, seed[0][2][1])
    kept, _ = expect('owner', ['Decide', old, 'Keep'], 'Kept')
    require(kept['state'] == seed, 'closing the review changed the original')
    return seed, old, interruption


def finish(batch, expect, run, snapshot, old, report):
    """Race late work with two current trials, restart, then race two identical completions."""
    ticket = snapshot[2][0]
    require(ticket != old, 'proposal ID reused')
    helper, _ = expect('helper', ['Trial', ticket, 'Replace'], 'Ignored')
    require(helper['details'] == [], 'helper trial returned evidence')
    late, first, second = batch([('runner', ['Trial', old, 'Replace']),
                                ('runner', ['Trial', ticket, 'Keep']),
                                ('runner', ['Trial', ticket, 'Augment'])])
    require(late[0]['kind'] == 'Ignored' and late[0]['details'] == [], 'old result admitted')
    slots = {}
    number = snapshot[0][2][1]

    def remember(pair, mode, kind):
        require(pair[0]['kind'] == kind, 'wrong native trial outcome')
        slots[mode] = trial_slot(pair, ticket, mode, number)

    remember(first, 'Keep', 'Stored')
    remember(second, 'Augment', 'Stored')
    refused, _ = expect('runner', report, 'Ignored')
    require(refused['state'] == snapshot, 'incomplete trials permitted a report')

    def missing():
        reply, read = expect('runner', ['Trials'], 'Trials')
        require(reply['details'] == [read, [snapshot, slots]], 'wrong stored trial evidence')
        return resume(reply, read, run)

    command = missing()
    require(command == ['Trial', ticket, 'Replace'], 'replacement lost the missing trial')
    attempts = batch([('runner', command), ('runner', command)])
    complete, duplicate = sorted(attempts, key=lambda pair: pair[0]['kind'])
    require(complete[0]['kind'] == 'Complete' and duplicate[0]['kind'] == 'Ignored', 'duplicate completion')
    require(duplicate[0]['details'] == [], 'duplicate trial returned evidence')
    remember(complete, 'Replace', 'Complete')
    require(missing() == ['Ready', ticket], 'completed evidence changed')


if __name__ == '__main__':
    print(install('0' * 32, evidence.KEYS), end='')
