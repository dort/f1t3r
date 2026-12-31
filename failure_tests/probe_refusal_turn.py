"""Compare a known model error with an unresolved outcome in the reference loop.

Run the input, checkpoint, caller, error and owner release paths only. Supply response
records directly. No node, provider, signer, tools, real delay or instance state.
"""
import argparse
import ast
import base64
from contextlib import chdir
from functools import partial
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
    before = next(node for node in loop.body if ast.unparse(node) == "history_checkpoint = len(experience)")
    loop.body = [before, step, ast.Break()]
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
                 SESSION_ID=client["session"], HOLD_FILE="hold.txt", loop_state_unsaved=False,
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
    return scope, requests


def resume(checkout, turn, scope, requests):
    """Resume at the hold after the unknown outcome. The automatic allowance is already used."""
    tree = ast.parse((checkout / "iter/iter.py").read_text())
    tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                 and node.name in ("wait_for_supersede", "_wait_for_supersede")]
    exec(compile(tree, "iter/iter.py", "exec"), scope)
    utils, client = scope["utils"], scope["client"]
    records = client["records"]
    scope.update(automatic_supersedes=1, announce_hold=Mock(), end_hold=Mock())
    targets = []

    def reader(node, signers, height):
        assert node is client["node"] and signers == ["owner"] and height == 1

        def poll():
            assert list(requests) == ["01"] and utils.stored_request(client)[0] == "01"
            # The owner closed another request first.
            target = "03" if not targets else "01"
            targets.append(target)
            return [("decision", "owner", records.supersede_record(target, "owner"))]

        return SimpleNamespace(poll=poll)

    with patch.object(records, "FinalizedRecords", reader), patch.object(utils, "CHAIN_OWNER_PUBLIC_KEY", "owner"), \
            patch.object(records, "deploy_from_bytes", lambda data: SimpleNamespace(sig=data)):
        with patch.object(scope["time"], "sleep", side_effect=AssertionError("still held after release")):
            scope["wait_for_supersede"]()
        assert targets == ["03", "01"] and not Path(utils.CHAIN_PENDING_FILE).exists()
        assert client["node"].send_deploy.call_count == 1
        # The pending file stays after a usable answer until tool progress
        # is saved. The response decoder is a stand-in. No tool runs here.
        records.wait_for_response = Mock(return_value=records.response_record(
            "02", "fixture", 2, "answered", 200, b"fixture"))
        decoder = sys.modules["openai.types.chat"].ChatCompletion.model_validate_json
        decoder.return_value = SimpleNamespace(choices=[SimpleNamespace(finish_reason="tool_calls")])
        if hasattr(utils, "pause_between_steps"):
            # The owner released 01. Pause before signing the successor,
            # then cancel and let the same pass finish.
            request, ack = Path(utils.PAUSE_REQUEST_FILE), Path(utils.PAUSE_ACK_FILE)
            request.write_text("after-release")

            def cancel(seconds):
                receipt = json.loads(ack.read_text())
                assert receipt["session"] == client["session"]
                if "request" in receipt:  # The first pause revision only named the session.
                    assert receipt["request"] == "after-release"
                assert list(requests) == ["01"] and client["node"].send_deploy.call_count == 1
                request.unlink()

            with patch.object(utils, "pause_between_steps", partial(utils.pause_between_steps, sleep=cancel)):
                exec(turn, scope)
            assert not request.exists() and not ack.exists()
            print("PASS pause after release, before successor signing")
        else:
            exec(turn, scope)
        decoder.assert_called_once_with(b"fixture")
        scope["tui"].failure.assert_called_once()  # the original unknown
        assert utils.stored_request(client)[0] == "02" and list(requests) == ["01", "02"]
        assert client["node"].send_deploy.call_count == 2
        (event,) = scope["experience"]
        for request in requests.values():
            assert json.loads(base64.b64decode(request["body"]))["messages"].count(event) == 1
    print("PASS owner skipped another request, closed 01, same input answered on 02")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    checkout = parser.parse_args().if_checkout.resolve()
    turn = one_turn(checkout)
    records, _ = modules(checkout)
    with patch.dict(os.environ, {}, clear=True):
        utils = load("utils", checkout / "iter/utils.py")
    imports = {"openai.types.chat": SimpleNamespace(ChatCompletion=Mock()),
               "f1r3fly.client": SimpleNamespace(DeployAdmissionRefused=TypeError)}
    with patch.dict(sys.modules, imports):
        for status in (402, 403, 429, 503, 400, None):
            with TemporaryDirectory() as tmp, chdir(tmp):
                scope, requests = trial(turn, utils, records, status)
                if status is None:
                    resume(checkout, turn, scope, requests)


if __name__ == "__main__":
    main()
