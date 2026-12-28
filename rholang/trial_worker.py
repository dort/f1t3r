"""Choose the next trial from one verified Rholang receipt. This process has no signing role."""
import json
import sys


def check_slots(slots, snapshot, epoch, read):
    """Check writer identities and offers before scheduling. Only the controller can certify a copy."""
    facts, _, (ticket, goal, _) = snapshot
    seen = {ticket, epoch, read}
    for mode, (writer, result) in slots.items():
        offer = ['Quiet'] if mode == 'Replace' else ['RunTool', facts[2][1], goal]
        if (not isinstance(writer, str) or not writer or writer in seen or
                not isinstance(result, list) or len(result) != (3 if goal == 'Attention' else 2)
                or result[1] != offer):
            raise ValueError('unrelated trial slot')
        seen.add(writer)


def next_trial(receipt, read, run, expected_ticket=None, funded=False):
    if (receipt['run'] != run or receipt['kind'] != 'Trials' or receipt['effect'] != ['Quiet']
            or receipt['details'][0] != read):
        raise ValueError('unrelated trial observation')
    record = receipt['details'][1]
    if record == []:
        return ['Idle']
    if funded:
        snapshot, slots, (epoch, writer, units) = record
        if (not all(isinstance(i, str) and i and i != read for i in (epoch, writer))
                or units not in ([], ['Unit'], ['Unit', 'Unit'])):
            raise ValueError('unknown trial allowance')
    else:
        snapshot, slots = record
    ticket, goal, _ = snapshot[2]
    modes = ('Keep', 'Augment', 'Replace')
    if not ticket or goal not in ('Open', 'Attention') or not isinstance(slots, dict) or set(slots) - set(modes):
        raise ValueError('unknown review or slot')
    if expected_ticket is not None and ticket != expected_ticket:
        return ['Changed', ticket]
    if funded:
        check_slots(slots, snapshot, epoch, read)
    for mode in modes:
        if mode not in slots:
            if funded:
                return ['Trial' if units else 'Wait', ticket, mode, writer]
            return ['Trial', ticket, mode]
    return ['Ready', ticket]


if __name__ == '__main__':
    print(json.dumps(next_trial(*json.load(sys.stdin))))
