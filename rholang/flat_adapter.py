"""Offline flat task transitions. Keep the linked controller as a separate replay oracle."""
import re

from . import direct_batch, last_batch, paged_batch
from .batch_worker import PAGE_WIDTH
from .bound import invoke
from .flat_batch import encode
from .probe import require
from .protocol import check_receipt, run_id


def validate(signal):
    """The flat task grammar also has ground integer literals, including inside held offers."""
    def check(value):
        if isinstance(value, list):
            for item in value:
                check(item)
        elif type(value) is int:
            require(0 <= value < 2**63, "invalid task number")
        else:
            require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9. _-]{1,192}", value),
                    "invalid task literal")

    require(isinstance(signal, list) and signal, "expected a task signal")
    check(signal)


def term(signal, run, uri):
    validate(signal)
    return invoke(uri, [run_id(run), signal])


def read(state, signal):
    facts, store, job, _, saved = state
    _, turn, counter, (_, past), pending = facts
    if signal == ["LastBatch"] and job[:1] in (["Batch"], ["NextCall"]):
        if (turn != ["NoTurn"] or len(pending) != 3 or pending[0] != "Tool"
                or type(pending[1]) is not int or counter != ["At", pending[1] + 1]
                or len(job) < 2 or job[1] != store[1]):
            return ["Incomplete"]
        match job, pending[2], past:
            case ["Batch", _, testing], "propose", _:
                return ["Check", pending[1], store, past, testing, []]
            case (["NextCall", _, _, _, _], "open_tasks",
                  [["Did", "propose", [_, _, _, _, _, _] as first], *prior]):
                if last_batch.matches_check(job, first):
                    return ["Continue", pending[1], store, prior, first, []]
        return ["Incomplete"]

    if not saved:
        return []
    if len(saved) != 5:
        return ["Incomplete"]
    number, offered, ticket, check, writer = saved
    _, requested, key = signal if paged_batch.is_page(signal) else ["BatchPage", writer, "0"]
    if requested != writer:
        return ["Displaced", requested, key, writer]
    for i in range(len(past) - 1):
        match past[i:i+2]:
            case [["Did", "open_tasks", value], ["Did", "propose", [_, ref, tested, _, _, _] as first]]:
                if (ref, tested) != (ticket, check):
                    break
                start = i + 2
                for page, offset in enumerate(range(start, len(past), PAGE_WIDTH)):
                    if str(page) == key:
                        header = [number, offered, first, [writer, value]] if page == 0 else []
                        limit = offset + PAGE_WIDTH
                        flag = "More" if limit < len(past) else "End"
                        return ["Slice", writer, key, flag, header, past[offset:limit]]
                break
    return ["Incomplete"]


def transition(state, actor, signal, deploy, *, run):
    validate(signal)
    if signal == ["LastBatch"] or paged_batch.is_page(signal):
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        return signal[0], state, ["Quiet"], [deploy, read(state, signal)]

    # The six rules bind the old number and history as opaque variables.
    # Each live command builds at most one outer Next or Add. Interpret
    # that constructor immediately, leaving all prior flat entries alone.
    kind, after, effect, details = last_batch.transition(state, actor, signal, deploy, run=run)
    (tag, turn, (at, number), (memory, past), pending), *rest = after
    if kind == "Ask":
        require(number == ["Next", state[0][2][1]], "wrong question successor")
        number = number[1] + 1
    if kind in ("Hear", "Note", "Pause", "Recorded", "Revise", "Compared"):
        require(past[0] == "Add" and past[2] == state[0][3][1], "wrong history successor")
        past = [past[1], *past[2]]
    return kind, [[tag, turn, [at, number], [memory, past], pending], *rest], effect, details


def paired(state, flat, actor, signal, deploy, run, *, command=None):
    """Compare every field, including the two private slots and integer types."""
    if command is None:
        command = encode(signal)
    else:
        check_receipt(dict(signal=command), dict(signal=encode(signal)))
    kind, after, effect, details = direct_batch.transition(state, actor, signal, deploy, run=run)
    actual, current, output, data = transition(flat, actor, command, deploy, run=run)
    check_receipt(dict(kind=actual, cell=current, effect=output, details=data),
                  encode(dict(kind=kind, cell=after, effect=effect, details=details)))
    receipt = dict(run=run, kind=actual, effect=output, details=data)
    if signal != ["Refresh"] and not direct_batch.lookup(signal):
        receipt["state"] = current[:3]
    return after, current, receipt
