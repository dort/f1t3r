"""Offline review of checkpoint failures and a cancelled pause in one session.

Run the reference loop in a temporary directory. Substitute a single model
answer, tool process, terminal and clock. Use --legacy to reproduce the
pre-repair faults at 8dc5e88 and 71751d3.
"""
import argparse
from contextlib import chdir
from functools import partial
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from probe_held_restart import load


def trial(checkout, *, idle, failures, legacy):
    request, ack = Path("pause_request"), Path("pause_ack")
    state = Path("loop_state.json")
    state.write_text(json.dumps(dict(post_task_mode=False, autonomous_steps=0, new_burst=False,
                                     pending_event_append=[[], False], automatic_supersedes=1)))
    Path("tools").mkdir()
    Path("tools/nop.py").touch()
    Path("prompt.txt").write_text("fixture")
    event = "item from the idle wait"
    executed = []

    def tool(command, **kwargs):
        assert command[2] == "--invoke" and Path(command[3]).name == "nop.py"
        if command[4] == "__tool_metadata__":
            value = dict(description="fixture", parameters=[])
        else:
            assert command[4] == "run"
            executed.append("nop")
            value = "done"
            if not idle:
                request.write_text("after-nop")
        Path(command[5]).write_text(json.dumps(dict(ok=True, result=value)))
        return Mock()

    def receive():
        if idle and executed and not request.exists():
            request.write_text("during-idle")
            return event

    real_replace = os.replace
    writes = []

    def replace(src, dst):
        if request.exists() and dst == state.name:
            assert not ack.exists()
            writes.append(Path(src).read_bytes())
            if len(writes) <= failures:
                raise OSError("failed checkpoint")
        real_replace(src, dst)

    def run(restart):
        utils = load("fixture_utils", checkout / "iter/utils.py")
        utils.create_client = Mock()
        utils.stored_request = Mock(return_value=("attempt", 1))
        tui = Mock()
        tui.terminal_ui_active.return_value = True
        tui.poll_input.side_effect = receive if not restart else lambda: None
        tui.failure.side_effect = [None] * failures + [AssertionError("unexpected loop failure")]

        def answer(*args, **kwargs):
            assert not restart and not executed
            utils._write_pending({"fixture": True})
            call = dict(id="single", type="function", function=dict(name="nop", arguments="{}"))
            tool_call = SimpleNamespace(id="single", function=SimpleNamespace(**call["function"]))
            message = Mock(content=None, tool_calls=[tool_call])
            message.model_dump.return_value = dict(role="assistant", tool_calls=[call])
            return SimpleNamespace(choices=[SimpleNamespace(message=message)]), utils.MODEL

        def paused(seconds):
            receipt = json.loads(ack.read_text())
            assert receipt["session"] == tui.header.call_args.args[1]
            if not legacy:
                assert receipt["request"] == request.read_text()
                # An uninterrupted nop also saves the empty result of the idle wait.
                assert len(writes) == failures + 1 + int(not idle and not failures)
                assert all(w == state.read_bytes() for w in writes)
                assert tui.poll_input.call_count == (3 if idle else 1)
            raise KeyboardInterrupt

        utils.chat_completion = Mock(side_effect=KeyboardInterrupt if restart else answer)
        utils.pause_between_steps = partial(utils.pause_between_steps, sleep=paused)
        with patch.dict(sys.modules, {"utils": utils, "tui": tui}), patch.object(sys, "argv", ["iter.py"]), \
                patch("subprocess.Popen", tool), patch("time.sleep"), patch("os.replace", replace):
            load("episode", checkout / "iter/iter.py")
        tui.stopped.assert_called_once()
        utils.chat_completion.assert_called_once()
        if restart:
            tui.failure.assert_not_called()
            assert not ack.exists()
            return utils.chat_completion.call_args.kwargs["messages"]
        assert tui.failure.call_count == failures
        assert all("failed checkpoint" in call.args[0] for call in tui.failure.call_args_list)
        assert ack.exists() and request.exists()
        assert not any(Path(p).exists() for p in (utils.CHAIN_PENDING_FILE, utils.TOOL_PROGRESS_FILE, "hold.txt"))

    run(False)
    saved = json.loads(state.read_text())
    if not legacy:
        pending, user_task = saved["pending_event_append"]
        assert user_task is idle
        assert [item["content"] for item in pending] == (["[terminal] " + event] if idle else [])
    request.unlink()
    messages = run(True)
    assert executed == ["nop"]
    assert [m["tool_call_id"] for m in messages if m["role"] == "tool"] == ["single"]
    if not idle:
        cue = "CONTINUE THE CURRENT USER TASK" if legacy and failures else "TASK COMPLETED"
        assert cue in messages[-1]["content"]
    return (saved["new_burst"], saved["automatic_supersedes"],
            sum(m["content"].count(event) for m in messages if m["role"] == "user"))


def cancelled(checkout, retry, legacy):
    """Interleave a second request after the loop observes withdrawal but before it removes the ack."""
    utils = load("fixture_utils", checkout / "iter/utils.py")
    utils.create_client = Mock()
    utils.chat_completion = Mock(side_effect=AssertionError("unexpected request"))
    request, ack = Path(utils.PAUSE_REQUEST_FILE), Path(utils.PAUSE_ACK_FILE)
    request.write_text("first")
    tui = Mock()
    tui.terminal_ui_active.return_value = True
    tui.failure.side_effect = AssertionError("unexpected loop failure")
    real_unlink = os.unlink
    observed, answered = [], []

    def cancel(seconds):
        receipt = json.loads(ack.read_text())
        assert receipt["session"] == tui.header.call_args.args[1]
        if not legacy:
            assert receipt["request"] == request.read_text()
        answered.append(request.read_text())
        request.unlink()

    def unlink(path, *args, **kwargs):
        if path == utils.PAUSE_ACK_FILE:
            assert not request.exists()
            if retry and not observed:
                request.write_text("second")
                receipt = json.loads(ack.read_text())
                assert receipt["session"] == tui.header.call_args.args[1]
                observed.append(receipt.get("request"))
        return real_unlink(path, *args, **kwargs)

    def intake():
        assert not ack.exists()
        assert (request.read_text() if request.exists() else None) == ("second" if retry and legacy else None)
        assert answered == (["first", "second"] if retry and not legacy else ["first"])
        raise KeyboardInterrupt

    tui.poll_input.side_effect = intake
    utils.pause_between_steps = partial(utils.pause_between_steps, sleep=cancel)
    with patch.dict(sys.modules, {"utils": utils, "tui": tui}), patch.object(sys, "argv", ["iter.py"]), \
            patch("time.sleep"), patch("os.unlink", unlink):
        load("episode", checkout / "iter/iter.py")
    tui.poll_input.assert_called_once()
    tui.stopped.assert_called_once()
    utils.chat_completion.assert_not_called()
    assert observed == ([None if legacy else "first"] if retry else [])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    parser.add_argument("--legacy", action="store_true", help="expect the faults before cbf76d3")
    args = parser.parse_args()
    checkout = args.if_checkout.resolve()
    for idle in (False, True):
        for failures in ((0, 1) if args.legacy else (0, 1, 3)):
            expected = (True, 0, int(idle))
            if args.legacy and failures:
                expected = (True, 0, 0) if idle else (False, 1, 0)
            with TemporaryDirectory() as tmp, chdir(tmp), patch.dict(os.environ, {}, clear=True):
                result = trial(checkout, idle=idle, failures=failures, legacy=args.legacy)
            assert result == expected, (idle, failures, result)
            print("PASS", "idle" if idle else "nop", "failed saves", failures, result)
    for retry in (False, True):
        with TemporaryDirectory() as tmp, chdir(tmp), patch.dict(os.environ, {}, clear=True):
            cancelled(checkout, retry, args.legacy)
        result = "stale ack before intake" if args.legacy else "both requests answered before intake"
        print("PASS cancellation", result if retry else "resumes intake")
