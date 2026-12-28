"""Audit a fixed admission across two settled reads with missing FinishRows verdicts."""
from . import activation_race, admitted_rows, gslt, ordered_rows, row_worker
from .probe import require
from .protocol import check_receipt


def check_boundaries(order, settled, observed):
    """Check independently retained (block, height) pairs on one trusted finalized history.

    Only the ordered checkpoints belong here, never competing submissions.
    Heights alone cannot establish ancestry, finality or the absence of other writes.
    """
    require(set(order) == settled.keys(), "missing or extra settlement checkpoint")
    previous, blocks = -1, set()
    for deploy in order:
        block, height = settled[deploy]
        require(isinstance(block, str) and block and block not in blocks
                and type(height) is int and height > previous, "unordered settlement checkpoints")
        require(deploy not in observed or observed[deploy] == block, "different settlement block")
        blocks.add(block)
        previous = height


def recover(run, uri, signer, admitted, before, attempts, fresh, observations, *, settled):
    """Trust a verified admission and a separate journal of the two read IDs and intervening
    submissions. The first read settled before any attempt. The second can see zero or one
    winner for this group. Check the reads against separately supplied settlement
    records. The journal alone cannot exclude another writer. Reject any extra
    change visible in the book. Never submit or clear an attempt.
    """
    scope = ordered_rows.scope(run)
    (ticket, _, _, book, _), claims = admitted
    seen = {ticket, *(entry[0] for entry in book.values()), *(claim[0] for claim in claims.values())}
    for deploy in (before, *attempts, fresh):
        require(isinstance(deploy, str) and deploy and deploy not in seen, "missing or reused submission")
        seen.add(deploy)

    def read(progress, deploy):
        return admitted_rows.transition(progress, "runner", ["RowAdmissions"], deploy, run=run)[1]

    earlier = read(admitted, before)
    waiting = row_worker.resume(earlier, before, scope, ticket)
    require(attempts and waiting[0] == "Await", "expected an outstanding admission")
    _, _, admission, keys = waiting
    expected = ["FinishRows", ticket, admission, keys[0]]
    for signal in attempts.values():
        require(signal == expected, "submission for another group")

    term = gslt.Call(["RowAdmissions"]).term(run, uri)
    replies, blocks = {}, {}
    for raw in observations:
        deploy = raw["deploy"]
        require(deploy in (before, fresh) and deploy not in replies, "unrelated or duplicate read")
        receipt = activation_race.agreed(raw, signer, term, run, earlier_blocks=blocks.values())
        blocks[deploy] = raw["views"]["observer"]["block"]
        if deploy == before:
            check_receipt(receipt, earlier)
        replies[deploy] = receipt
    require(fresh in replies, "missing fresh read")
    check_boundaries([before, fresh], settled, blocks)
    receipt = replies[fresh]
    action = row_worker.resume(receipt, fresh, scope, ticket)
    current = receipt["details"][1][0][3]
    writer = None
    after = admitted
    if keys[0] in current:
        writer = current[keys[0]][0]
        require(writer in attempts, "unrecorded completion")
        after, _ = admitted_rows.transition(admitted, "runner", expected, writer, run=run)
    check_receipt(receipt, read(after, fresh))
    return dict(read=fresh, action=action, writer=writer, new_rows=len(current) - len(book),
                unresolved=list(attempts))
