"""Compare abrupt stops and acknowledged pauses around Telegram intake.

Uses the real relay inbox, Telegram channel and loop, with an in-memory HTTP
reply and a local substitute for the channel subprocess. No server, provider,
shard or deployment files. PASS includes reproducing gaps on abrupt stops.
Use --before-intake-retry for cbf76d3 or --legacy for the earlier pauses.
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
STATE = Path("loop_state.json")
HISTORY = Path("experience.json")


def check_checkpoint(before, writes, *, history_failed, failures, before_retry, previously_queued):
    """Compare both files with the attempted writes before a pause is released."""
    if history_failed:
        assert not HISTORY.exists()
        content = MESSAGE if previously_queued else "[telegram] " + MESSAGE
        expected = dict(before, pending_event_append=[[dict(role="user", content=content)], True])
        # The first failure was the history write. Subsequent attempts save the queue.
        state_writes = failures
    else:
        assert writes[0][1] == HISTORY.read_bytes()
        row, = json.loads(HISTORY.read_text())
        assert row["role"] == "user" and row["content"].count(MESSAGE) == 1
        expected = dict(before, new_burst=False, pending_event_append=[[], False])
        state_writes = failures + 1
    if before_retry and failures:
        expected = before
        state_writes -= 1  # The final successful replacement never happened.
    else:
        assert all(data == STATE.read_bytes() for _, data in writes[1:])
    assert [name for name, _ in writes] == [HISTORY.name] + [STATE.name] * state_writes
    assert json.loads(STATE.read_text()) == expected


def trial(checkout, stop, *, cancel=False, legacy=False, before_retry=False, failures=0):
    relay_module = load("relay", checkout / "chat_relay/telegram_relay.py")
    relay = relay_module.Relay("https://example.invalid", "fixture")
    previously_queued = "queued" in stop
    if not previously_queued:
        relay.inbox.append((1, MESSAGE))
    if stop.startswith(("ack ", "cut ")):
        # Both cases follow a completed nop. Only one received the message during its wait.
        pending = [dict(role="user", content=MESSAGE)] if previously_queued else []
        before = dict(
            post_task_mode=False, new_burst=True, autonomous_steps=0,
            automatic_supersedes=0, pending_event_append=[pending, previously_queued])
        STATE.write_text(json.dumps(before))
    channel = load("channel", checkout / "iter/channels/telegram.py")
    Path("channels").mkdir()
    Path("channels/telegram.py").touch()
    Path("prompt.txt").write_text("test")
    paused_at = []

    def snapshot():
        assert not any(Path(name).exists() for name in MARKERS)
        return len(relay.inbox), HISTORY.exists() and MESSAGE in HISTORY.read_text()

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
        writes = []

        def replace(src, dst):
            if boundary.startswith("cut ") and dst == STATE.name:
                # C4/C5. Lose the process after history replacement, before state replacement.
                assert HISTORY.exists() and not ack.exists()
                raise KeyboardInterrupt
            if boundary.startswith("ack ") and not paused_at and dst in (HISTORY.name, STATE.name):
                assert not ack.exists()
                writes.append((dst, Path(src).read_bytes()))
                # A failed history write is followed by saving the queue. Fail that
                # recovery write too in the three-failure trials.
                offset = int(boundary.endswith("failed state"))
                if offset < len(writes) <= offset + failures:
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
            took_input = boundary != "ack before take"
            assert poll.call_count == int(took_input and not previously_queued)
            assert tui.incoming.call_count == int(took_input)
            attempts = int(boundary.endswith("after saves"))
            assert tui.llm_start.call_count == utils.chat_completion.call_count == attempts
            if took_input:
                check_checkpoint(before, writes, history_failed=boundary.endswith("failed history"),
                                 failures=failures, before_retry=before_retry, previously_queued=previously_queued)
            else:
                assert not writes and json.loads(STATE.read_text()) == before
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
                tui.failure.side_effect = [None] * (failures or 1) + [AssertionError("unexpected retry")]
                # Positive control for a normal error after both input saves.
                if boundary.endswith("after saves"):
                    utils.chat_completion.side_effect = [RuntimeError("simulated answered failure"), KeyboardInterrupt]
        with patch.dict(sys.modules, {"tui": tui, "utils": utils}), \
                patch.dict(os.environ, {"INIT_WAIT": "0", "ERROR_RECOVERY_TIME": "0"}, clear=True), \
                patch.object(sys, "argv", ["iter.py"]), \
                patch("os.replace", replace), \
                patch("subprocess.Popen", channel_process), \
                patch("urllib.request.urlopen", side_effect=receive) as poll:
            load("episode", checkout / "iter/iter.py")
        tui.stopped.assert_called_once()
        if boundary.startswith("ack "):
            assert len(paused_at) == 1
            if failures:
                assert tui.failure.call_count == failures
                assert all("simulated save failure" in call.args[0] for call in tui.failure.call_args_list)
            assert utils.chat_completion.call_count == int(boundary.endswith("after saves")) + int(cancel)
            if cancel:
                assert not ack.exists() and not request.exists()
                return utils.chat_completion.call_args.kwargs["messages"]
            assert ack.exists() and request.exists()
            request.unlink()
            return
        if boundary == "after take":
            assert MESSAGE in tui.incoming.call_args.args[0]
        if boundary.startswith("cut "):
            assert not ack.exists() and json.loads(STATE.read_text()) == before
        if boundary == "after save":
            utils.chat_completion.assert_called_once()
            assert not ack.exists()
            return utils.chat_completion.call_args.kwargs["messages"]
        utils.chat_completion.assert_not_called()

    messages = start("qwen/qwen4-35b-a3b", stop)
    queued, saved = paused_at[0] if paused_at else snapshot()
    if not cancel:
        messages = start("deepseek/deepseek-v4-flash-0731", "after save")
    if paused_at and not before_retry:
        assert json.loads(STATE.read_text()) == dict(before, new_burst=False, pending_event_append=[[], False])
        row, = json.loads(HISTORY.read_text())
        assert row["role"] == "user" and row["content"].count(MESSAGE) == 1
        assert messages.count(row) == 1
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
    earlier = parser.add_mutually_exclusive_group()
    earlier.add_argument("--legacy", action="store_true", help="expect a session-only acknowledgement before cbf76d3")
    earlier.add_argument("--before-intake-retry", action="store_true", help="reproduce the intake faults at cbf76d3")
    parser.add_argument("--idle", action="store_true", help="also check the idle wait at 71751d3")
    args = parser.parse_args()
    checkout = args.if_checkout.resolve()
    before_retry = args.legacy or args.before_intake_retry
    # Inbox and history at stop or acknowledgement, then first prompt on restart and cancellation.
    cases = [("before take", 1, False, (1, "input"), None),
             ("after take", 0, False, (0, "completed"), None),
             ("after save", 0, True, (1, "continue"), None),
             ("cut fresh between saves", 0, True, (1, "completed"), None),
             ("cut queued between saves", 0, True, (2, "input"), None)]
    if args.pause:
        cases.extend([("ack before take", 1, False, (1, "input"), (1, "input")),
                      ("ack fresh after saves", 0, True, (1, "continue"), (1, "continue")),
                      ("ack queued after saves", 0, True, (1, "continue"), (1, "continue"))])
        if before_retry:
            cases.extend([("ack fresh failed history", 0, False, (0, "completed"), (0, "completed")),
                          ("ack queued failed history", 0, False, (1, "input"), (1, "input")),
                          ("ack fresh failed state", 0, True, (1, "completed"), (0, "continue")),
                          ("ack queued failed state", 0, True, (2, "input"), (0, "continue"))])
        else:
            for source in ("fresh", "queued"):
                cases.extend([(f"ack {source} failed history", 0, False, (1, "input"), (1, "input")),
                              (f"ack {source} failed state", 0, True, (1, "continue"), (1, "continue"))])
    for boundary, inbox, saved, restart, cancellation in cases:
        for cancel, prompt in ((False, restart), (True, cancellation)):
            if prompt is None:
                continue
            counts = (1,) if before_retry else (1, 3)
            for failures in (counts if "failed" in boundary else (0,)):
                with TemporaryDirectory() as tmp, chdir(tmp), patch.dict(os.environ, {}, clear=True):
                    result = trial(checkout, boundary, cancel=cancel, legacy=args.legacy,
                                   before_retry=before_retry, failures=failures)
                assert result == (inbox, saved, *prompt), (boundary, failures, cancel, result)
                print("PASS", boundary, "cancel" if cancel else "restart", "failures", failures,
                      "inbox, saved, copies, cue", result)
    if args.idle:
        with TemporaryDirectory() as tmp, chdir(tmp), patch.dict(os.environ, {}, clear=True):
            idle(checkout)
        print("PASS idle wait before receive, during receive and without a pause")
