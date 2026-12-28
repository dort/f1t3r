"""One admission in the c slot of an isolated RowCells copy. No submission journal."""
from . import learn, ordered_rows, row_cells, row_worker, task_probe
from .probe import require


def prepare_finish(state, role, signal, deploy, *, run):
    """Keep the admission in the slot until the private result arrives."""
    core, claim = state
    match role, signal:
        case "runner", ["FinishRow", ref, "c", admission] if claim and admission == claim:
            write = row_cells.prepare_check(core, role, ["CheckRow", ref, "c"], deploy, run=run)
            if write is None:
                return None
        case _:
            return None

    def finish(current):
        live, actual = current
        if actual != claim:
            return current, dict(run=run, kind="Ignored", effect=["Quiet"], details=[])
        after, reply = write(live)
        if reply["kind"] == "Checked":
            reply["details"].insert(2, claim)
        return (after, actual), reply

    return finish


def transition(state, role, signal, deploy, *, run):
    core, claim = state
    ignored = dict(run=run, kind="Ignored", effect=["Quiet"], details=[])
    match signal:
        case ["AdmitRow", ref, key]:
            if (role == "runner" and key == "c" and core and core[0] == ref
                    and not core[4] and not claim and "c" not in core[3]):
                return (core, deploy), dict(ignored, kind="Admitted", details=[ref, key, deploy])
        case ["FinishRow", _, _, _]:
            finish = prepare_finish(state, role, signal, deploy, run=run)
            if finish:
                return finish(state)
        case ["SlotSnapshot"]:
            if role == "runner":
                status = ["Claim", claim] if claim else ["Free"]
                details = [deploy, core, status] if core else [deploy, []]
                return state, dict(ignored, kind="SlotSnapshot", details=details)
        case ["CheckRow", _, "c"]:
            pass  # No direct route to c.
        case _:
            # The original RowSnapshot route is absent. Unsupported signals
            # fall through to governance, which returns the unchanged metadata.
            command = [] if signal == ["RowSnapshot"] else signal
            live, reply = row_cells.transition(core, role, command, deploy, run=run)
            return (live, claim if live else None), reply
    return state, ignored


def observe(receipt, read, *, run, ticket, program, isolated=True):
    """Given one settled read, verify every result before replacing the worker."""
    match receipt:
        case {"kind": "SlotSnapshot", "details": [_, [_, _, draft, dict() as book, _], _]}:
            require(draft == program and learn.legal(draft, "Open"), "wrong draft")
        case _:
            raise ValueError("no live slot snapshot")
    require(isinstance(read, str) and read and book.keys() <= set(row_cells.ORDER), "bad read or row")
    for key, entry in book.items():
        require(isinstance(entry, list) and len(entry) == 2 and entry[1] == ordered_rows.verdict(program, key),
                "wrong row result")
    payload = dict(receipt=receipt, read=read, scope=row_cells.scope(run), evaluation=ticket, slot=True)
    return task_probe.isolated(row_worker, **payload) if isolated else row_worker.resume(**payload)


if __name__ == "__main__":
    from .evidence import KEYS
    print(row_cells.install("0" * 32, KEYS, "RowCells", split_c=True), end="")
