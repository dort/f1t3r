"""Generate shallow MM2 Note, page and Step fixtures from the same verified rollback."""
import argparse
import json
from pathlib import Path

from . import direct_batch, evidence, flat_batch, index_cost
from .batch_cost import entries, size
from .batch_worker import PAGE_WIDTH
from .probe import require


def depth(value):
    """Maximum nested lists on a path. No estimate of protobuf message depth."""
    if isinstance(value, dict):
        return max((depth(v) for v in value.values()), default=0)
    if isinstance(value, list):
        return 1 + max((depth(v) for v in value), default=0)
    return 0


def branch(directory, turns, run):
    seed, _, command, _ = index_cost.fixture(directory, turns)
    kind, after, effect, details = direct_batch.transition(seed[:5], "runner", command, "note", run=run)
    require(kind == "Note" and effect == ["Quiet"], "expected completing Note")
    note = dict(run=run, kind=kind, state=after[:3], effect=effect, details=details)
    return seed[:5], command, note


def note_fixture(directory, turns, run, keys):
    """Return the flat installation, runner signal and expected public Note receipt."""
    before, command, note = branch(directory, turns, run)
    return installation(before, run, keys), command, flat_batch.encode(note)


def installation(before, run, keys):
    """Seed the rendered cell with the flat projection of the linked reference."""
    source = flat_batch.install(run, keys)

    def cell(state):
        return "  cell!(" + ", ".join(map(json.dumps, flat_batch.encode(state))) + ") |"

    original = cell(direct_batch.initial())
    require(source.count(original) == 1, "unexpected flat initial cell")
    return source.replace(original, cell(before))


def following(directory, turns, run, writer, *, observations=("first", "last")):
    """Given the completing Note ID, expect two runner reads and the next agent Step.

    Substitute each read's own observation ID in details before comparing receipts.
    """
    before, command, _ = branch(directory, turns, run)
    _, state, _, _ = direct_batch.transition(before, "runner", command, writer, run=run)
    count = entries(state[0][3][1]) - 2
    last = str((count - 1) // PAGE_WIDTH)
    signals = (["LastBatch"], ["BatchPage", writer, last])
    for signal, read in zip(signals, observations, strict=True):
        page, _ = direct_batch.read(state, signal)
        require(page[:2] == ["Slice", writer], "unavailable page")
        yield "runner", signal, dict(run=run, kind=signal[0], details=[read, flat_batch.encode(page)], effect=["Quiet"])
    kind, after, effect, details = direct_batch.transition(state, "agent", ["Step"], "step", run=run)
    require(kind == "Ask", "Step failed")
    yield "agent", ["Step"], flat_batch.encode(dict(run=run, kind=kind, state=after[:3], effect=effect, details=details))


def measure(directory, turns):
    run = "0" * 32
    before, _, note = branch(directory, turns, run)
    history = note["state"][0][3]
    shallow = flat_batch.encode(note)
    lists_only = flat_batch.encode(note, counters=False)
    return dict(prior_entries=entries(before[0][3][1]), completed_entries=entries(history[1]),
                counter=shallow["state"][0][2][1], original_depth=depth(note), list_only_depth=depth(lists_only),
                flat_depth=depth(shallow), original_bytes=size(note), flat_bytes=size(shallow))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="verified paged-batch Replace trace")
    parser.add_argument("--terms", type=Path, help="write synthetic fixtures in a new directory")
    args = parser.parse_args()
    if args.terms:
        args.terms.mkdir(exist_ok=False)
    for turns in (0, 1, 10, 100):
        print(json.dumps(measure(args.directory, turns)))
        if args.terms:
            run = "0" * 32
            term, signal, receipt = note_fixture(args.directory, turns, run, evidence.KEYS)
            (args.terms / f"flat-{turns}.rho").write_text(term)
            steps = [("runner", signal, receipt), *following(args.directory, turns, run, "note")]
            (args.terms / f"flat-{turns}.json").write_text(json.dumps(steps))
