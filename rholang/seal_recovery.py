"""Audit a closed interval of the two row scenarios. Never submit a command."""
from . import activation_race, gslt, retired_rows, row_cells, row_worker
from .probe import require
from .protocol import check_receipt
from .row_recovery import check_boundaries


def recover(run, uri, keys, prior, attempts, reads, observations, *, settled, retirement=None, archive=None):
    """Trust the verified unsealed book and independent journal of requests.

    Check the reads against independent settlement records. The first precedes submission of
    the SealRows attempts. Only those attempts can intervene. Optional
    retirement is (owner deploy, subsequent empty read) after the live reads.
    A seal may settle between any checkpoints or after the final one. The
    observations can arrive in any order and omit any seal verdict. An
    optional RetiredRows read can replace the lost second checkpoint.
    """
    ticket, _, _, book, seal = prior
    require(not seal and attempts and reads, "need an open book and seal submissions")
    require(len(reads) >= 2 or archive is not None, "missing fresh read")
    require(archive is None or retirement is not None, "missing retirement")
    scope = row_cells.scope(run)
    snapshot = ["RowSnapshot"]
    command = ["SealRows", ticket]
    requests = {}
    used = {ticket, *(entry[0] for entry in book.values())}

    def expect(deploy, signal, role="runner"):
        require(isinstance(deploy, str) and deploy and deploy not in used, "missing or reused deployment")
        used.add(deploy)
        requests[deploy] = (keys[role], gslt.Call(signal).term(run, uri))

    for deploy in reads:
        expect(deploy, snapshot)
    for deploy, signal in attempts.items():
        require(signal == command, "submission for another evaluation")
        expect(deploy, command)
    if retirement is not None:
        retire, empty = retirement
        expect(retire, ["RetireTest", ticket], "owner")
        expect(empty, snapshot)
        if archive is not None:
            expect(archive, ["RetiredRows", ticket])

    replies, blocks = {}, {}
    for raw in observations:
        deploy = raw["deploy"]
        require(deploy in requests and deploy not in replies, "unrelated or duplicate observation")
        signer, term = requests[deploy]
        replies[deploy] = activation_race.agreed(raw, signer, term, run, earlier_blocks=blocks.values())
        blocks[deploy] = raw["views"]["observer"]["block"]
    require(requests.keys() - replies.keys() <= attempts.keys(), "missing checkpoint")

    order = [*reads, *(retirement or ())]
    if archive is not None:
        order.append(archive)
    check_boundaries(order, settled, blocks)

    def apply(state, signal, deploy, role="runner"):
        return row_cells.transition(state, role, signal, deploy, run=run)

    # There is one possible sealed book per submitted writer. Its row
    # evidence is unchanged, even if another row would also disprove the draft.
    sealed = {}
    for deploy in attempts:
        state, reply = apply(prior, command, deploy)
        require(reply["kind"] == "Sealed", "prefix still has a gap")
        sealed[deploy] = state
    choice = next(iter(sealed.values()))[-1]
    witness = book[choice[1]] if choice[0] == "Teach" else None
    winner = None

    def record(writer):
        nonlocal winner
        require(isinstance(writer, str) and writer in sealed and winner in (None, writer),
                "unknown or conflicting seal writer")
        winner = writer

    for read in reads:
        receipt = replies[read]
        action = row_worker.resume(receipt, read, scope, ticket)
        if action[0] in ("Teach", "Covered"):
            require(read != reads[0], "seal before submission")
            record(action[2])
        else:
            require(winner is None and action == command, "lost seal or changed prefix")
        check_receipt(receipt, apply(sealed.get(winner, prior), snapshot, read)[1])

    # Keep the latest live observation separate from a verdict that
    # might have settled later. Never turn an unsealed read into a retry.
    live = action if winner is not None and retirement is None else None
    if retirement is not None:
        # Retired is identical with and without the seal.
        check_receipt(replies[retire], apply(prior, ["RetireTest", ticket], retire, "owner")[1])
        check_receipt(replies[empty], apply([], snapshot, empty)[1])

    verdicts = dict.fromkeys(attempts)
    for deploy in attempts.keys() & replies.keys():
        reply = replies[deploy]
        match reply:
            case {"kind": "Sealed"}:
                record(deploy)
                source = prior
            case {"kind": "Ignored", "state": [_, _, [_, _, _, [*_, writer]]]}:
                # A duplicate before retirement carries the original seal.
                record(writer)
                source = sealed[writer]
            case {"kind": "Ignored", "state": [_, _, []]} if retirement is not None:
                source = []
            case _:
                raise ValueError("unexpected seal verdict")
        check_receipt(reply, apply(source, command, deploy)[1])
        verdicts[deploy] = reply["kind"]
    report = dict(witness=witness, live=live, verdicts=verdicts)
    if archive is not None:
        saved = retired_rows.history(replies[archive], archive, run, ticket, retire)
        if saved["seal"]:
            record(saved["seal"][-1])
        # The exact book at retirement must account even for a Sealed
        # verdict received afterwards. An unsealed archive excludes it.
        final = sealed.get(winner, prior)
        check_receipt(saved, dict(ticket=ticket, retirement=retire, program=prior[2],
                                  book=book, seal=final[-1]))
        report["at_retirement"] = saved["seal"]
    require(verdicts.get(winner) != "Ignored", "winner cannot also be ignored")
    return dict(report, seal=winner)
