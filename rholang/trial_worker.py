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


def unmatched_debits(debits, slots, modes, read, ticket, epoch, writer, units):
    """Compare the latest admission with the first successful writer of each mode."""
    if not isinstance(debits, dict) or set(debits) - set(modes) or set(slots) - set(debits):
        raise ValueError('unknown or missing trial debit')
    owners = {slot[0]: mode for mode, slot in slots.items()}
    unmatched = []
    for mode in modes:
        if mode not in debits:
            continue
        trial = debits[mode]
        if (not isinstance(trial, str) or not trial or trial in (read, ticket, epoch)
                or owners.get(trial, mode) != mode):
            raise ValueError('unrelated trial debit')
        owners[trial] = mode
        recorded = slots[mode][0] if mode in slots else []
        if recorded != trial:
            unmatched.append([mode, trial, recorded])
    if writer == epoch:
        valid = not units and not debits
    elif writer in debits.values():
        valid = len(units) < 2
    else:
        # A grant supplies at least one unit and cannot be a trial.
        valid = bool(units) and writer != ticket and writer not in owners
    if not valid:
        raise ValueError('inconsistent debit and allowance')
    return unmatched


def sample_action(snapshot, slots, allowance, read):
    """Read only the dedicated Samples reservation or spend. One deploy writes all three slots."""
    ticket, goal, _ = snapshot[2]
    epoch, writer, units, debits = allowance
    modes = ['Keep', 'Augment', 'Replace']
    if (goal != 'Attention' or not isinstance(slots, dict)
            or not all(isinstance(i, str) and i and i != read for i in (ticket, epoch, writer))
            or writer in (ticket, epoch)):
        raise ValueError('unrelated sample observation')
    if units == modes and slots == {} and debits == {}:
        return ['Samples', ticket, writer]
    if (units != [] or not isinstance(debits, dict) or set(debits) != {'Samples'}
            or not isinstance(debits['Samples'], list) or len(debits['Samples']) != 2):
        raise ValueError('missing sample debit')
    grant, spend = debits['Samples']
    if spend != writer or not isinstance(grant, str) or not grant or grant in (ticket, epoch, writer, read):
        raise ValueError('unrelated sample debit')
    if not slots:
        return ['Check', ticket, epoch, [['Samples', writer, []]]]
    if set(slots) != set(modes):
        raise ValueError('partial sample write')
    for mode, slot in slots.items():
        if not check_slots({mode: slot}, snapshot, epoch, read) or slot[0] != writer:
            raise ValueError('unrelated sample slot')
    return ['Ready', ticket]


def next_trial(receipt, read, run, expected_ticket=None, funded=False, suggested=False, tracked=False,
               grouped=False):
    kind = 'NextTrial' if suggested else 'Trials'
    if (receipt['run'] != run or receipt['kind'] != kind or receipt['effect'] != ['Quiet']
            or receipt['details'][0] != read or ((suggested or tracked) and not funded)
            or (grouped and not tracked)):
        raise ValueError('unrelated trial observation')
    if suggested:
        _, record, choice = receipt['details']
    else:
        _, record = receipt['details']
        choice = None
    return book_action(record, read, expected_ticket, funded=funded, suggested=suggested,
                       choice=choice, tracked=tracked, grouped=grouped)


def book_action(record, read, expected_ticket=None, *, funded, tracked, grouped, suggested=False, choice=None):
    """Check the private book shared by Trials, NextTrial and Review."""
    if record == []:
        if suggested and choice != []:
            raise ValueError('trial suggested on a closed review')
        return ['Idle']
    if funded:
        snapshot, slots, allowance = record
        if tracked:
            epoch, writer, units, debits = allowance
            if grouped and (units == ['Keep', 'Augment', 'Replace']
                            or isinstance(debits, dict) and 'Samples' in debits):
                action = sample_action(snapshot, slots, allowance, read)
                if expected_ticket is not None and snapshot[2][0] != expected_ticket:
                    return ['Changed', snapshot[2][0]]
                if suggested and choice != ('Samples' if action[0] == 'Samples' else []):
                    raise ValueError('suggestion disagrees with sample reservation')
                return action
        else:
            epoch, writer, units = allowance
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
    if suggested and ((missing and choice not in missing) or (not missing and choice != [])):
        raise ValueError('suggestion disagrees with trial slots')
    if tracked:
        unmatched = unmatched_debits(debits, slots, modes, read, ticket, epoch, writer, units)
        if unmatched:
            # A missing result could still arrive. Return evidence only.
            return ['Check', ticket, epoch, unmatched]
    if not missing:
        return ['Ready', ticket]
    mode = choice if suggested else missing[0]
    if funded:
        return ['Trial' if units else 'Wait', ticket, mode, writer]
    return ['Trial', ticket, mode]


def spend_trace(receipt, read, run, command, deploy, *, tracked=False):
    """Locate a known submission in a later verified Trials read, even without its verdict."""
    match command:
        case ['Samples', ticket, base] if tracked:
            mode = 'Samples'
        case ['Trial', ticket, mode, base] if mode in ('Keep', 'Augment', 'Replace'):
            pass
        case _:
            raise ValueError('unrelated trial submission')
    if (not all(isinstance(i, str) and i for i in (ticket, base, deploy))
            or deploy in (read, base, ticket)):
        raise ValueError('unrelated trial submission')
    action = next_trial(receipt, read, run, ticket, funded=True, tracked=tracked, grouped=mode == 'Samples')
    if action[0] == 'Unverified':
        raise ValueError('unverified trial slots')
    if action[0] not in ('Changed', 'Idle'):
        _, slots, allowance = receipt['details'][1]
        if mode == 'Samples':
            # Only a matching debit attributes these three slots to this submission.
            # next_trial has checked that either all three name the spender or none exist.
            debit = allowance[3].get('Samples')
            if debit is None or debit[1] != deploy:
                return 'Unknown'
            if debit[0] != base:
                raise ValueError('sample spent another grant')
            return 'Recorded' if slots else 'Admitted'
        for name, slot in slots.items():
            if slot[0] == deploy:
                if name != mode:
                    raise ValueError('trial wrote another mode')
                return 'Recorded'
        if tracked:
            for name, debit in allowance[3].items():
                if debit == deploy:
                    if name != mode:
                        raise ValueError('trial spent for another mode')
                    return 'Admitted'
        elif allowance[1] == deploy:
            return 'Admitted'
    # A later admission for this mode, cancellation or reset can erase
    # even a tracked debit. Absence never permits a retry.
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
