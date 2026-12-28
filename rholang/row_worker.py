"""Recover one action from a verified row read. No draft evaluation or dispatch."""
import json
import sys


def validate_groups(claims, book, order, ticket, read):
    """A group has one admission and either no completions or one common writer."""
    if not book.keys() <= claims.keys() <= set(order):
        raise ValueError("unbound row")
    used = {ticket, read}
    seen = set()
    for key, claim in claims.items():
        if key in seen:
            continue
        match claim:
            case [str() as admission, list() as keys] if admission and admission not in used:
                used.add(admission)
            case _:
                raise ValueError("missing or reused admission")
        if (len(keys) not in (1, 2) or key not in keys or not all(isinstance(k, str) for k in keys)
                or len(set(keys)) != len(keys) or any(claims.get(k) != claim for k in keys)):
            raise ValueError("split admission")
        seen.update(keys)
        writers = set()
        for member in keys:
            if member not in book:
                writers.add(None)
                continue
            match book[member]:
                case [str() as source, result] if source and source not in used:
                    writers.add(source)
                case _:
                    raise ValueError("missing or reused completion")
            match result:
                case ["Agreed"]:
                    pass
                case ["Witness", row, _, _, _, _] if row == member:
                    pass
                case _:
                    raise ValueError("wrong row result")
        if len(writers) != 1:
            raise ValueError("split completion")
        used.update(writers)


def sealed_action(ticket, read, order, book, seal):
    """One writer per key. A separate seal commits the lesson after the prefix is ready."""
    writers = {ticket, read}
    for key, entry in book.items():
        match entry:
            case [str() as writer, result] if writer and writer not in writers:
                writers.add(writer)
            case _:
                raise ValueError("missing or reused row writer")
        match result:
            case ["Agreed"]:
                pass
            case ["Witness", row, _, _, _, _] if row == key:
                pass
            case _:
                raise ValueError("wrong row result")

    for key in order:
        if key not in book:
            if seal != []:
                raise ValueError("seal before prefix")
            return ["CheckRow", ticket, key]
        source, result = book[key]
        if result != ["Agreed"]:
            if seal == []:
                return ["SealRows", ticket]
            match seal:
                case ["Teach", selected, str() as writer] if selected == key and writer and writer not in writers:
                    return ["Teach", ticket, writer, source, result]
            raise ValueError("wrong seal or witness")
    if seal == []:
        return ["SealRows", ticket]
    match seal:
        case ["Covered", str() as writer] if writer and writer not in writers:
            return ["Covered", ticket, writer]
    raise ValueError("missing coverage seal")


def slot_evidence(ticket, read, order, book, seal, claim):
    """Report the state of c and the prefix without assuming a submission journal."""
    step = sealed_action(ticket, read, order, book, seal)
    match claim:
        case ["Free"] if "c" not in book:
            slot = ["Free"]
        case ["Claim", str() as admission] if admission:
            used = {ticket, read, *(entry[0] for entry in book.values())}
            if admission in used or (seal and admission == seal[-1]):
                raise ValueError("reused admission")
            slot = ["Completed", admission, book["c"][0]] if "c" in book else ["Admitted", admission]
        case _:
            raise ValueError("missing or contradictory admission")
    # A gap or a decisive prefix describes this read only. Either command
    # from the ordinary reader might already have been submitted.
    if step[0] == "CheckRow":
        step = ["Gap", step[2]]
    elif step[0] == "SealRows":
        step = ["Ready"]
    return dict(slot=slot, prefix=step, commands=[])


def resume(receipt, read, scope, evaluation=None, strategy=None, slot=False):
    if slot and (strategy is not None or receipt.get("kind") != "SlotSnapshot"):
        raise ValueError("expected slot read")
    if strategy is not None and (strategy not in ("FirstGap", "BothWaiting") or receipt.get("kind") != "RowPlan"):
        raise ValueError("expected strategy read")
    match receipt:
        case {"kind": "RowBook", "details": [writer, core]} if evaluation is None:
            claims = None
        case {"kind": "RowAdmissions", "details": [writer, [core, dict() as claims]]} if evaluation:
            pass
        case {"kind": "RowSnapshot", "details": [writer, core]} if evaluation:
            claims = None
        case {"kind": "RowPlan", "details": [writer, mode, core, keys]} if evaluation and strategy and mode == strategy:
            claims = None
        case {"kind": "SlotSnapshot", "details": [writer, core, claim]} if evaluation and slot:
            claims = None
        case _:
            raise ValueError("no evaluation")
    match core:
        case [str() as ticket, binding, program, dict() as book, action]:
            pass
        case _:
            raise ValueError("no book")
    if (writer != read or binding != scope or not program or not ticket or not read or read == ticket
            or receipt != dict(run=scope[0], kind=receipt["kind"], effect=["Quiet"], details=receipt["details"])
            or not book.keys() <= set(scope[-1])):
        raise ValueError("wrong evaluation or observation")
    if receipt["kind"] in ("RowSnapshot", "RowPlan", "SlotSnapshot"):
        if ticket != evaluation or scope[-2] != "FirstMismatch.v1":
            raise ValueError("wrong evaluation or teaching policy")
        if slot:
            return slot_evidence(ticket, read, scope[-1], book, action, claim)
        step = sealed_action(ticket, read, scope[-1], book, action)
        if strategy is None:
            return step
        expected = step[2:] if step[0] == "CheckRow" else []
        if strategy == "BothWaiting" and expected == ["c"] and "d" not in book:
            expected.append("d")
        if keys != expected:
            raise ValueError("suggestions disagree with the prefix or strategy")
        return ["Suggest", ticket, keys] if keys else step
    if claims is not None:
        if ticket != evaluation:
            raise ValueError("different evaluation")
        validate_groups(claims, book, scope[-1], ticket, read)

    # A later counterexample cannot fill a gap. A batch may have written
    # two entries, and the writer closing the gap need not own the witness.
    prefix = set()
    for key in scope[-1]:
        if key not in book:
            if action != ["Resume", key]:
                raise ValueError("missing earlier check")
            if claims is None:
                return ["CheckRows", ticket, [key]]
            if key in claims:
                return ["Await", ticket, *claims[key]]
            return ["AdmitRows", ticket, [key]]
        source, result = book[key]
        if not source or source in (ticket, read):
            raise ValueError("missing or reused writer")
        prefix.add(source)
        if result == ["Agreed"]:
            continue
        match result, action:
            case ["Witness", row, _, _, _, _], ["Teach", chosen, closing] if row == key == chosen and closing in prefix:
                return ["Teach", ticket, closing, source, result]
        raise ValueError("wrong lesson")
    match action:
        case ["Covered", closing] if closing in prefix:
            return ["Covered", ticket, closing]
    raise ValueError("missing conclusion")


if __name__ == "__main__":
    print(json.dumps(resume(**json.load(sys.stdin))))
