"""Read-only review of the published fixtures, using temporary synthetic state.

Run from the repo root with python3 -B experiments/gslt/probe_ledger_replay.py.
Print observations for comparison between revisions. No tool is dispatched
outside the model, and no live ledger, model, relay or shard is used.
"""
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from . import joint_case
    from .ledger_fixture import run_fixture
else:
    import joint_case
    from ledger_fixture import run_fixture


def fresh_worker(root):
    # Load the published code anew, retaining the previous worker's files.
    worker = run_fixture.load()
    worker.LEDGER = root / "ledger.md"
    worker.ARCHIVE = root / "archive.md"
    worker.BUDGET = run_fixture.BUDGET
    return worker


def replay():
    fixture = run_fixture.HERE
    expected_archive = (fixture / "expected_archive.md").read_bytes()
    expected_prompt = "BASE SYSTEM PROMPT" + (fixture / "expected_prompt_block.txt").read_text()
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copyfile(fixture / "fixture_ledger.md", root / "ledger.md")
        for cycle in range(1, 4):
            worker = fresh_worker(root)
            messages = [{"role": "system", "content": "BASE SYSTEM PROMPT"},
                        {"role": "user", "content": "hello"}]
            output, _ = worker.transform(messages, [])
            prompt = output[0]["content"]
            archive = worker.ARCHIVE.read_bytes() if worker.ARCHIVE.exists() else b""
            print(f"cycle {cycle}: prompt matches={prompt == expected_prompt}, "
                  f"archive matches={archive == expected_archive}, "
                  f"archive bytes={len(archive)}, copies of expected entry={archive.count(expected_archive)}")


def capture():
    # Keep the sentence identical. Only the location of the text changes.
    sentence = "I will finish the fixture before the next pull."
    send = {"id": "call-1", "type": "function", "function": {
        "name": "send", "arguments": json.dumps({"channel": "telegram", "content": sentence})}}
    for label, history in (
        ("assistant text", [{"role": "assistant", "content": sentence}]),
        ("successful send in history", [
            {"role": "assistant", "content": None, "tool_calls": [send]},
            {"role": "tool", "tool_call_id": "call-1", "content": "SUCCESS"}]),
    ):
        with TemporaryDirectory() as tmp:
            worker = fresh_worker(Path(tmp))
            worker.LEDGER.write_text("# Synthetic ledger\n", encoding="utf-8")
            worker.transform([{"role": "system", "content": "BASE"}] + history, [])
            ledger = worker.LEDGER.read_text(encoding="utf-8")
            print(f"{label}: candidate captured={sentence in ledger and '[AUTO-CAPTURED' in ledger}")


def archive_boundaries():
    # An exact occurrence of the bytes need not be a whole archive entry.
    short = "## Entry 1\nThe rule is retained.\n"
    other = "## Entry 2\nKeep this resident.\n"
    for label, prior in (("equal", short), ("different", "## Entry 1\nDifferent.\n"),
                         ("longer", short + "Except on restart.\n")):
        with TemporaryDirectory() as tmp:
            worker = fresh_worker(Path(tmp))
            worker.BUDGET = len(other)
            worker.ARCHIVE.write_text(prior)
            worker.LEDGER.write_text(short + other)
            worker._rollover()
            expected = prior if prior == short else prior + short
            print(f"{label} prior entry: archive matches={worker.ARCHIVE.read_text() == expected}, "
                  f"short entry removed from ledger={worker.LEDGER.read_text() == other}")


def deliveries():
    # In every case position zero is next. Only the first result belongs there.
    expected = joint_case.action_id(0)
    for label, dispatch, incoming in (
        ("matching dispatch", True, expected),
        ("other step", True, ("other-step", *expected[1:])),
        ("other attempt", True, (joint_case.S, "other-attempt", *expected[2:])),
        ("other revision", True, (*expected[:3], "other-revision")),
        ("no dispatch", False, expected),
    ):
        controller = joint_case.Controller()
        if dispatch:
            controller.dispatch(0)
        result = controller.deliver(incoming, "result-0")
        print(f"{label}: {result}, cursor={controller.cursor}, saved={len(controller.saved)}")
        wanted = int(label == "matching dispatch")
        if (controller.cursor, len(controller.saved), len(controller.effects)) != (wanted,) * 3:
            raise AssertionError(label)


if __name__ == "__main__":
    replay()
    capture()
    archive_boundaries()
    deliveries()
