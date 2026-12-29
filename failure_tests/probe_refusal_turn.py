"""Compare a known model error with an unresolved outcome in the reference loop.

Run the input, checkpoint, caller and error paths only. Supply response
records directly. No node, provider, signer, tools, real delay or instance state.
"""
import argparse
import ast
import base64
from contextlib import chdir
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from probe_held_restart import load, modules


def one_turn(checkout):
    """Keep the actual exception handlers. Replace prompt assembly and stop before tool use."""
    tree = ast.parse((checkout / "iter/iter.py").read_text())
    loop, = (node for node in tree.body if isinstance(node, ast.While))
    step, = (node for node in loop.body if isinstance(node, ast.Try))
    # The first checkpoint inside the try follows intake. The second
    # follows tool use and is unreachable in these cases.
    checkpoint = next(i for i, node in enumerate(step.body)
                      if ast.unparse(node) == "history_checkpoint = len(experience)")
    call = ast.parse("utils.chat_completion(client, messages=experience + base_temporary_message)")
    step.body = step.body[:checkpoint + 1] + call.body
    loop.body = [step, ast.Break()]
    return compile(ast.fix_missing_locations(ast.Module(body=[loop], type_ignores=[])), "iter/iter.py", "exec")


def trial(turn, utils, records, status):
    node = Mock()
    node.show_blocks.return_value = [SimpleNamespace(blockNumber=1)]
    client = dict(node=node, records=records, key=None, session="fixture", next_attempt=1)
    event = dict(role="user", content="query-send")
    requests, delays = {}, []

    def prepare(node, key, request):
        writer = bytes([request["attempt"]])
        requests[writer.hex()] = request
        return SimpleNamespace(sig=writer, SerializeToString=lambda: writer)

    def response(node, bridge, writer, start, timeout):
        pending = json.loads(Path(utils.CHAIN_PENDING_FILE).read_text())
        assert base64.b64decode(pending["deploy"]).hex() == writer
        request = requests[writer]
        messages = json.loads(base64.b64decode(request["body"]))["messages"]
        assert messages.count(event) == 1
        if status is None:
            return records.response_record(writer, "fixture", request["attempt"], "unknown")
        return records.response_record(writer, "fixture", request["attempt"], "answered", status, b"fixture")

    records.sign_record = prepare
    records.wait_finalized = Mock()
    records.wait_for_response = response
    hold = Mock()
    scope = dict(utils=utils, client=client, tui=Mock(), time=SimpleNamespace(sleep=delays.append),
                 DEFAULT_DELAY=0, SLOW_STEP_DELAY=5, ERROR_RECOVERY_TIME=2, consecutive_errors=0,
                 experience=[], channel_errors=[], pending_event_append=([event], True),
                 receive=lambda *_: ([], False), wait_for_supersede=hold, save_experience=Mock(),
                 message_text=str, prefix_message=lambda item, _: item, get_current_time=lambda: "now",
                 save_loop_state=Mock())
    count = 1 if status is None else 4
    for i in range(1, count + 1):
        exec(turn, scope)
        error = scope["tui"].failure.call_args.args[0]
        assert error.startswith("UnresolvedAttempt:" if status is None else f"RuntimeError: provider returned HTTP {status}:")
        assert scope["experience"] == [event] and scope["pending_event_append"] == ([], False)
        assert Path(utils.CHAIN_PENDING_FILE).exists() == (status is None)
        assert list(requests) == [f"{n:02x}" for n in range(1, i + 1)]
    scope["save_experience"].assert_called_once_with([event])
    assert hold.call_count == int(status is None) and node.send_deploy.call_count == count
    waits = [delay for delay in delays if delay]
    assert waits == ([] if status is None else [2, 4, 5, 5])
    print("PASS", status or "unknown", "attempts", count, "waits", waits, "holds", hold.call_count)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    checkout = parser.parse_args().if_checkout
    turn = one_turn(checkout)
    records, _ = modules(checkout)
    with patch.dict(os.environ, {}, clear=True):
        utils = load("utils", checkout / "iter/utils.py")
    imports = {"openai.types.chat": SimpleNamespace(ChatCompletion=Mock()),
               "f1r3fly.client": SimpleNamespace(DeployAdmissionRefused=TypeError)}
    with patch.dict(sys.modules, imports):
        for status in (402, 429, 503, 400, None):
            with TemporaryDirectory() as tmp, chdir(tmp):
                trial(turn, utils, records, status)


if __name__ == "__main__":
    main()
