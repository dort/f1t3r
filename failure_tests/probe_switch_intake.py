"""Compare abrupt stops and acknowledged pauses around Telegram intake.

Uses the real relay inbox, Telegram channel and loop, with an in-memory HTTP
reply and a local substitute for the channel subprocess. No server, provider,
shard or deployment files. PASS includes reproducing the observed gaps.
"""
import argparse
import ast
from contextlib import chdir
from functools import partial
from io import BytesIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from probe_held_restart import load


MARKERS = ("chain_pending.json", "tool_progress.json", "hold.txt")
MESSAGE = "synthetic incoming item"


def trial(checkout, stop, *, cancel=False, legacy=False):
    relay_module = load("relay", checkout / "chat_relay/telegram_relay.py")
    relay = relay_module.Relay("https://example.invalid", "fixture")
    previously_queued = stop.startswith("ack queued")
    if not previously_queued:
        relay.inbox.append((1, MESSAGE))
    if stop.startswith("ack "):
        # Both cases follow a completed nop. Only one received the message during its wait.
        pending = [dict(role="user", content=MESSAGE)] if previously_queued else []
        before = dict(
            post_task_mode=False, new_burst=True, autonomous_steps=0,
            automatic_supersedes=0, pending_event_append=[pending, previously_queued])
        Path("loop_state.json").write_text(json.dumps(before))
    channel = load("channel", checkout / "iter/channels/telegram.py")
    Path("channels").mkdir()
    Path("channels/telegram.py").touch()
    Path("prompt.txt").write_text("test")
    paused_at = []

    def snapshot():
        assert not any(Path(name).exists() for name in MARKERS)
        history = Path("experience.json")
        return len(relay.inbox), history.exists() and MESSAGE in history.read_text()

    def receive(url, **kwargs):
        assert url == channel.RELAY + "/receive"
        return BytesIO(json.dumps(relay.take()).encode())

    def channel_process(command, **kwargs):
        assert command[2] == "--invoke" and Path(command[3]).name == "telegram.py"
        assert command[4] == "receive"
        Path(command[5]).write_text(json.dumps({"ok": True, "result": channel.receive()}))
        return Mock()

    def start(model, boundary):
        # A keyboard interrupt takes the loop's exit path without saving more
        # state. The second start always stops just before signing a request.
        tui = Mock()
        utils = load("fixture_utils", checkout / "iter/utils.py")
        utils.MODEL = model
        utils.create_client = Mock()
        utils.chat_completion = Mock(side_effect=KeyboardInterrupt)
        tui.terminal_ui_active.return_value = False
        tui.failure.side_effect = AssertionError("unexpected loop failure")
        request, ack = Path("pause_request"), Path("pause_ack")
        real_replace = os.replace
        failed = []

        def replace(src, dst):
            target = {"history": "experience.json", "state": "loop_state.json"}.get(boundary.split()[-1])
            if not failed and str(dst) == target:
                failed.append(target)
                raise OSError("simulated save failure")
            real_replace(src, dst)

        def paused(seconds):
            receipt = json.loads(ack.read_text())
            assert request.read_text() == "intake" and receipt["session"] == tui.header.call_args.args[1]
            if legacy:
                assert "request" not in receipt
            else:
                assert receipt["request"] == "intake"
            assert not paused_at
            if "failed" in boundary:
                assert json.loads(Path("loop_state.json").read_text()) == before
            paused_at.append(snapshot())
            if cancel:
                request.unlink()
                return
            raise KeyboardInterrupt

        def ask_once(text):
            assert MESSAGE in text
            if not paused_at:
                request.write_text("intake")

        if boundary == "before take":
            tui.terminal_ui_active.side_effect = KeyboardInterrupt
        elif boundary == "after take":
            tui.incoming.side_effect = KeyboardInterrupt
        elif boundary.startswith("ack "):
            utils.pause_between_steps = partial(utils.pause_between_steps, sleep=paused)
            if boundary == "ack before take":
                request.write_text("intake")
            else:
                tui.incoming.side_effect = ask_once
                tui.failure.side_effect = [None, AssertionError("unexpected retry")]
                # Positive control for a normal error after both input saves.
                if boundary.endswith("after saves"):
                    utils.chat_completion.side_effect = [RuntimeError("simulated answered failure"), KeyboardInterrupt]
        with patch.dict(sys.modules, {"tui": tui, "utils": utils}), \
                patch.dict(os.environ, {"INIT_WAIT": "0", "ERROR_RECOVERY_TIME": "0"}, clear=True), \
                patch.object(sys, "argv", ["iter.py"]), \
                patch("os.replace", replace), \
                patch("subprocess.Popen", channel_process), \
                patch("urllib.request.urlopen", receive):
            load("episode", checkout / "iter/iter.py")
        tui.stopped.assert_called_once()
        if boundary.startswith("ack "):
            assert len(paused_at) == 1
            if "failed" in boundary:
                assert len(failed) == 1 and "simulated save failure" in tui.failure.call_args.args[0]
            assert utils.chat_completion.call_count == int(boundary.endswith("after saves")) + int(cancel)
            if cancel:
                assert not ack.exists() and not request.exists()
                return utils.chat_completion.call_args.kwargs["messages"]
            assert ack.exists() and request.exists()
            request.unlink()
            return
        if boundary == "after take":
            assert MESSAGE in tui.incoming.call_args.args[0]
        if boundary == "after save":
            utils.chat_completion.assert_called_once()
            assert not ack.exists()
            return utils.chat_completion.call_args.kwargs["messages"]
        utils.chat_completion.assert_not_called()

    messages = start("qwen/qwen4-35b-a3b", stop)
    queued, saved = paused_at[0] if paused_at else snapshot()
    if not cancel:
        messages = start("deepseek/deepseek-v4-flash-0731", "after save")
    occurrences = sum(item["content"].count(MESSAGE) for item in messages if item["role"] == "user")
    last = messages[-1]["content"]
    if MESSAGE in last:
        cue = "input"
    elif "CONTINUE THE CURRENT USER TASK" in last:
        cue = "continue"
    else:
        assert "TASK COMPLETED" in last
        cue = "completed"
    return queued, saved, occurrences, cue


def idle(checkout):
    """Load just the idle wait, without executing the top-level loop."""
    source = checkout / "iter/iter.py"
    tree = ast.parse(source.read_text())
    tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "slow_wait_for_input"]
    assert len(tree.body) == 1
    utils = load("fixture_utils", checkout / "iter/utils.py")
    clock, receive = Mock(), Mock(return_value=([], False))
    scope = dict(utils=utils, os=os, tui=Mock(), time=clock, SLOW_STEP_DELAY=4, receive=receive)
    exec(compile(tree, str(source), "exec"), scope)
    wait = scope["slow_wait_for_input"]
    request = Path(utils.PAUSE_REQUEST_FILE)
    clock.sleep.side_effect = lambda seconds: request.touch()
    assert wait([], []) == ([], False)
    clock.sleep.assert_called_once_with(1)
    receive.assert_not_called()
    request.unlink()

    def message_already_taken(*args):
        request.touch()
        return [MESSAGE], True

    clock.sleep.side_effect = None
    receive.side_effect = message_already_taken
    assert wait([], []) == ([MESSAGE], True)
    receive.assert_called_once()
    assert request.exists() and not Path(utils.PAUSE_ACK_FILE).exists()
    request.unlink()
    clock.reset_mock()
    receive.reset_mock(side_effect=True)
    assert wait([], []) == ([], False)
    assert clock.sleep.call_count == receive.call_count == 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    parser.add_argument("--pause", action="store_true", help="also check restart and cancellation at the pause")
    parser.add_argument("--legacy", action="store_true", help="expect a session-only acknowledgement before cbf76d3")
    parser.add_argument("--idle", action="store_true", help="also check the idle wait at 71751d3")
    args = parser.parse_args()
    checkout = args.if_checkout.resolve()
    # Inbox and history at stop or acknowledgement, then first prompt on restart and cancellation.
    cases = [("before take", 1, False, (1, "input"), None),
             ("after take", 0, False, (0, "completed"), None),
             ("after save", 0, True, (1, "continue"), None)]
    if args.pause:
        cases.extend([("ack before take", 1, False, (1, "input"), (1, "input")),
                      ("ack fresh after saves", 0, True, (1, "continue"), (1, "continue")),
                      ("ack queued after saves", 0, True, (1, "continue"), (1, "continue")),
                      ("ack fresh failed history", 0, False, (0, "completed"), (0, "completed")),
                      ("ack queued failed history", 0, False, (1, "input"), (1, "input")),
                      ("ack fresh failed state", 0, True, (1, "completed"), (0, "continue")),
                      ("ack queued failed state", 0, True, (2, "input"), (0, "continue"))])
    for boundary, inbox, saved, restart, cancellation in cases:
        for cancel, prompt in ((False, restart), (True, cancellation)):
            if prompt is None:
                continue
            with TemporaryDirectory() as tmp, chdir(tmp), patch.dict(os.environ, {}, clear=True):
                result = trial(checkout, boundary, cancel=cancel, legacy=args.legacy)
            assert result == (inbox, saved, *prompt), (boundary, cancel, result)
            print("PASS", boundary, "cancel" if cancel else "restart", "inbox, saved, copies, cue", result)
    if args.idle:
        with TemporaryDirectory() as tmp, chdir(tmp), patch.dict(os.environ, {}, clear=True):
            idle(checkout)
        print("PASS idle wait before receive, during receive and without a pause")
