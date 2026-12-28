"""Choose the next trial from one verified Rholang receipt. This process has no signing role."""
import json
import sys


def check_slots(slots, snapshot, epoch, read):
    """Check writer identities and offers before scheduling. Only the controller can certify a copy."""
    facts, _, (ticket, goal, _) = snapshot
    seen = {ticket, epoch, read}
    for mode, slot in slots.items():
        if not isinstance(slot, list) or len(slot) != 2:
            return False
        writer, result = slot
        # Early Attention collectors lack the third (linked) field.
        sizes = (2,) if goal == 'Open' else (3,) if epoch else (2, 3)
        if (not isinstance(result, list) or len(result) not in sizes or
                not isinstance(result[0], list) or len(result[0]) != 2 or
                result[0][0] != 'Ids' or not isinstance(result[0][1], list)):
            return False
        if len(result) == 3:
            active, delta = snapshot[1], snapshot[2][2]
            pair = result[2]
            if (len(active) != 1 or not isinstance(pair, list) or len(pair) != 5 or
                    pair[:3] != ['Linked', active[0][0], active[0][2] + delta] or
                    any(not isinstance(p, list) or len(p) != 3 or p[0] != 'Passed' for p in pair[3:])):
                return False
        offer = ['Quiet'] if mode == 'Replace' else ['RunTool', facts[2][1], goal]
        if not isinstance(writer, str) or not writer or writer in seen or result[1] != offer:
            raise ValueError('unrelated trial slot')
        seen.add(writer)
    return True


def next_trial(receipt, read, run, expected_ticket=None, funded=False, suggested=False):
    kind = 'NextTrial' if suggested else 'Trials'
    if (receipt['run'] != run or receipt['kind'] != kind or receipt['effect'] != ['Quiet']
            or receipt['details'][0] != read or (suggested and not funded)):
        raise ValueError('unrelated trial observation')
    if suggested:
        _, record, choice = receipt['details']
    else:
        _, record = receipt['details']
    if record == []:
        if suggested and choice != []:
            raise ValueError('trial suggested on a closed review')
        return ['Idle']
    if funded:
        snapshot, slots, (epoch, writer, units) = record
        if (not all(isinstance(i, str) and i and i != read for i in (epoch, writer))
                or units not in ([], ['Unit'], ['Unit', 'Unit'])):
            raise ValueError('unknown trial allowance')
    else:
        snapshot, slots = record
        epoch = None
    ticket, goal, _ = snapshot[2]
    modes = ('Keep', 'Augment', 'Replace')
    if not ticket or goal not in ('Open', 'Attention') or not isinstance(slots, dict) or set(slots) - set(modes):
        raise ValueError('unknown review or slot')
    if expected_ticket is not None and ticket != expected_ticket:
        return ['Changed', ticket]
    if not check_slots(slots, snapshot, epoch, read):
        return ['Unverified', ticket]
    missing = [mode for mode in modes if mode not in slots]
    if not missing:
        if suggested and choice != []:
            raise ValueError('trial suggested on a complete review')
        return ['Ready', ticket]
    mode = choice if suggested else missing[0]
    if mode not in missing:
        raise ValueError('suggestion disagrees with trial slots')
    if funded:
        return ['Trial' if units else 'Wait', ticket, mode, writer]
    return ['Trial', ticket, mode]


def spend_trace(receipt, read, run, command, deploy):
    """Locate a known Refill submission in a later verified Trials read, even without its verdict."""
    tag, ticket, mode, base = command
    if (tag != 'Trial' or mode not in ('Keep', 'Augment', 'Replace') or
            not deploy or deploy in (read, base, ticket)):
        raise ValueError('unrelated trial submission')
    action = next_trial(receipt, read, run, ticket, funded=True)
    if action[0] == 'Unverified':
        raise ValueError('unverified trial slots')
    if action[0] not in ('Changed', 'Idle'):
        _, slots, (_, writer, _) = receipt['details'][1]
        for name, slot in slots.items():
            if slot[0] == deploy:
                if name != mode:
                    raise ValueError('trial wrote another mode')
                return 'Recorded'
        if writer == deploy:
            return 'Admitted'
    # A later spend, refill, cancellation or reset can erase the only
    # surviving trace of an admission. Absence never permits a retry.
    return 'Unknown'


def repropose(receipt, read, run):
    """Recover only the candidate. The controller must review it under a fresh proposal ID."""
    if (receipt['run'] != run or receipt['kind'] != 'Scripts' or receipt['effect'] != ['Quiet']
            or receipt['details'][0] != read):
        raise ValueError('unrelated script observation')
    saved = receipt['details'][1]
    if not saved:
        return ['Idle']
    ((parent, goal, _, _),), delta, modes = saved
    if goal != 'Open' or not parent or not delta or not modes:
        raise ValueError('no interrupted Attention lesson')
    return ['Propose', parent, 'Attention', delta]


if __name__ == '__main__':
    job = json.load(sys.stdin)
    print(json.dumps(repropose(**job) if isinstance(job, dict) else next_trial(*job)))
