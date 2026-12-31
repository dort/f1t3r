"""Offline review of checkpoint failures and a cancelled pause in one session.

Run the reference loop in a temporary directory. Substitute a single model
answer, tool process, terminal and clock. PASS includes reproducing faults.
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


def trial(checkout, *, idle, fail):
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
                request.touch()
        Path(command[5]).write_text(json.dumps(dict(ok=True, result=value)))
        return Mock()

    def receive():
        if idle and executed and not request.exists():
            request.touch()
            return event

    real_replace = os.replace
    failures = []

    def replace(src, dst):
        if fail and request.exists() and not failures and dst == state.name:
            failures.append(dst)
            raise OSError("one failed checkpoint")
        real_replace(src, dst)

    def run(restart):
        utils = load("fixture_utils", checkout / "iter/utils.py")
        utils.create_client = Mock()
        utils.stored_request = Mock(return_value=("attempt", 1))
        tui = Mock()
        tui.terminal_ui_active.return_value = True
        tui.poll_input.side_effect = receive if not restart else lambda: None
        tui.failure.side_effect = [None, KeyboardInterrupt()]

        def answer(*args, **kwargs):
            assert not restart and not executed
            utils._write_pending({"fixture": True})
            call = dict(id="single", type="function", function=dict(name="nop", arguments="{}"))
            tool_call = SimpleNamespace(id="single", function=SimpleNamespace(**call["function"]))
            message = Mock(content=None, tool_calls=[tool_call])
            message.model_dump.return_value = dict(role="assistant", tool_calls=[call])
            return SimpleNamespace(choices=[SimpleNamespace(message=message)]), utils.MODEL

        def paused(seconds):
            assert request.exists() and json.loads(ack.read_text())["session"] == tui.header.call_args.args[1]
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
        assert tui.failure.call_count == int(fail) == len(failures)
        if fail:
            assert "one failed checkpoint" in tui.failure.call_args.args[0]
        assert ack.exists() and request.exists()
        assert not any(Path(p).exists() for p in (utils.CHAIN_PENDING_FILE, utils.TOOL_PROGRESS_FILE, "hold.txt"))

    run(False)
    saved = json.loads(state.read_text())
    request.unlink()
    messages = run(True)
    assert executed == ["nop"]
    assert [m["tool_call_id"] for m in messages if m["role"] == "tool"] == ["single"]
    if not idle:
        cue = "CONTINUE THE CURRENT USER TASK" if fail else "TASK COMPLETED"
        assert cue in messages[-1]["content"]
    return (saved["new_burst"], saved["automatic_supersedes"],
            sum(event in m["content"] for m in messages if m["role"] == "user"))


def cancelled(checkout, retry):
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
    observed = []

    def cancel(seconds):
        assert request.read_text() == "first"
        assert json.loads(ack.read_text())["session"] == tui.header.call_args.args[1]
        request.unlink()

    def unlink(path, *args, **kwargs):
        if path == utils.PAUSE_ACK_FILE:
            assert not request.exists()
            if retry:
                request.write_text("second")
                observed.append(json.loads(ack.read_text())["session"])
        return real_unlink(path, *args, **kwargs)

    def intake():
        assert not ack.exists()
        assert (request.read_text() if request.exists() else None) == ("second" if retry else None)
        raise KeyboardInterrupt

    tui.poll_input.side_effect = intake
    utils.pause_between_steps = partial(utils.pause_between_steps, sleep=cancel)
    with patch.dict(sys.modules, {"utils": utils, "tui": tui}), patch.object(sys, "argv", ["iter.py"]), \
            patch("time.sleep"), patch("os.unlink", unlink):
        load("episode", checkout / "iter/iter.py")
    tui.poll_input.assert_called_once()
    tui.stopped.assert_called_once()
    utils.chat_completion.assert_not_called()
    assert observed == ([tui.header.call_args.args[1]] if retry else [])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    checkout = parser.parse_args().if_checkout.resolve()
    for idle, fail, expected in ((False, False, (True, 0, 0)), (False, True, (False, 1, 0)),
                                 (True, False, (True, 0, 1)), (True, True, (True, 0, 0))):
        with TemporaryDirectory() as tmp, chdir(tmp), patch.dict(os.environ, {}, clear=True):
            result = trial(checkout, idle=idle, fail=fail)
        assert result == expected, (idle, fail, result)
        print("PASS", "idle" if idle else "nop", "failed save" if fail else "saved", result)
    for retry in (False, True):
        with TemporaryDirectory() as tmp, chdir(tmp), patch.dict(os.environ, {}, clear=True):
            cancelled(checkout, retry)
        print("PASS cancellation", "same-session stale ack before intake" if retry else "resumes intake")
