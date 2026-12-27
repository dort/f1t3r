"""Choose the next trial from one verified Rholang receipt. This process has no signing role."""
import json
import sys


def next_trial(receipt, read, run, expected_ticket=None):
    if (receipt['run'] != run or receipt['kind'] != 'Trials' or receipt['effect'] != ['Quiet']
            or receipt['details'][0] != read):
        raise ValueError('unrelated trial observation')
    record = receipt['details'][1]
    if record == []:
        return ['Idle']
    snapshot, slots = record
    ticket, goal, _ = snapshot[2]
    modes = ('Keep', 'Augment', 'Replace')
    if not ticket or goal not in ('Open', 'Attention') or not isinstance(slots, dict) or set(slots) - set(modes):
        raise ValueError('unknown review or slot')
    if expected_ticket is not None and ticket != expected_ticket:
        return ['Changed', ticket]
    for mode in modes:
        if mode not in slots:
            return ['Trial', ticket, mode]
    return ['Ready', ticket]


if __name__ == '__main__':
    print(json.dumps(next_trial(*json.load(sys.stdin))))
