"""Offline counterexamples to inferring a safe model switch from three absent files.

Use the reference caller, saved state, and bridge reader. The shard history is
synthetic. Later finality after a lost send is a hypothesis, not a node test.
"""
import argparse
import ast
import base64
from contextlib import chdir, closing, redirect_stdout
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from probe_held_restart import load, modules
from probe_provider_restart import finalized_successor
from probe_review import complete_scan, fake_deploy


OLD = "qwen/qwen4-35b-a3b"
NEW = "deepseek/deepseek-v4-flash-0731"


class Refused(Exception):
    pass


def caller(checkout, model):
    with patch.dict(os.environ, {"LLM_MODEL": model, "MAX_TOKENS": "65536"}, clear=True):
        return load("utils", checkout / "iter/utils.py")


def empty():
    return not any(Path(name).exists() for name in ("chain_pending.json", "tool_progress.json", "hold.txt"))


def new_bridge(records, bridge, node):
    records.connect = lambda _: node
    placeholder = Path("placeholder")
    placeholder.write_text("synthetic")
    args = SimpleNamespace(state_dir=Path("bridge"), signing_key_file=placeholder, iter_public_key="iter",
                           owner_public_key="owner", provider_key_file=None, send_attempt_headers=False,
                           node_grpc_address=None, start_height=41, provider_url="https://new.invalid/")
    return bridge.Bridge(args)


def owner_first(checkout):
    """The caller can see the owner's supersede before the bridge sees it."""
    records, bridge = modules(checkout)
    utils = caller(checkout, OLD)
    tree = ast.parse((checkout / "iter/iter.py").read_text())
    tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "wait_for_supersede"]
    node = Mock()
    client = dict(node=node, records=records)
    scope = dict(utils=utils, client=client)
    exec(compile(tree, "iter/iter.py", "exec"), scope)
    utils.CHAIN_OWNER_PUBLIC_KEY = "owner"
    utils._write_pending(dict(deploy=base64.b64encode(b"\x02").decode(), start_height=60))
    records.deploy_from_bytes = lambda data: SimpleNamespace(sig=data)
    release = [("03", "owner", records.supersede_record("02", "owner"))]
    Path("bridge").mkdir()
    Path("bridge/unresolved.json").write_text('["02"]')
    instance = new_bridge(records, bridge, node)
    with closing(instance.lock), patch("urllib.request.urlopen") as post:
        with patch.object(records, "FinalizedRecords") as reader:
            reader.return_value.poll.return_value = release
            scope["wait_for_supersede"]()
            reader.assert_called_once_with(node, ["owner"], 60)
        assert empty() and instance.unresolved == {"02"}
        instance.chain = complete_scan(*release)
        instance.chain.newest_height = 62
        instance.chain.lowest_read = 41
        instance.chain.next_height = 63
        instance.serve_new_records()
        assert not instance.unresolved and "02" in instance.answered
        post.assert_not_called()


def resend(checkout, final, block):
    records, bridge = modules(checkout)
    utils = caller(checkout, OLD)
    node = Mock()
    node.show_blocks.return_value = [SimpleNamespace(blockNumber=60)]
    node.send_deploy.side_effect = [TimeoutError(), Refused()]
    state = records.DEPLOY_STATE_FINALIZED if final else records.DEPLOY_STATE_PENDING
    node.deploy_finalization_status.return_value = SimpleNamespace(state=state, latestBlockHash=block)
    records.wait_for_response = Mock(side_effect=TimeoutError())
    utils.LLM_TIMEOUT = -1  # no real wait even for a pending block
    client = dict(node=node, records=records, key=None, session="fixture", next_attempt=1)

    def prepare(data):
        deploy = fake_deploy(data)
        deploy.sig = b"\x02"
        return deploy

    records.sign_record = lambda node, key, record: prepare(record)
    records.deploy_from_bytes = lambda data: prepare(json.loads(data))
    for attempt in range(2):
        try:
            utils.chat_completion(client, messages=[dict(role="user", content="old")])
        except TimeoutError:
            assert (attempt == 0 or block) and not empty()
        except Refused:
            assert attempt == 1 and not block and empty()
        else:
            raise AssertionError("expected a timeout or refusal")
    first, second = (call.args[0].SerializeToString() for call in node.send_deploy.call_args_list)
    assert first == second and records.wait_for_response.call_count == int(final)
    if block:
        return

    # Suppose the first send subsequently finalizes. Can the replacement bridge
    # send the old model to the new endpoint before iter signs anything else?
    record = json.loads(first)
    finalized_successor(records, node, record)
    records.wait_finalized = Mock()
    node.send_deploy.side_effect = None
    reply = BytesIO(b"{}")
    reply.status = 403
    with patch("urllib.request.urlopen", return_value=reply) as post, redirect_stdout(StringIO()):
        instance = new_bridge(records, bridge, node)
        with closing(instance.lock):
            instance.serve_new_records()
    post.assert_called_once()
    request = post.call_args.args[0]
    assert empty() and request.full_url == "https://new.invalid/"
    assert request.data == base64.b64decode(record["body"]) and json.loads(request.data)["model"] == OLD


def saved_state(checkout):
    """Stop at the real release, compare with stopping after the next state save."""
    tree = ast.parse((checkout / "iter/iter.py").read_text())
    loop, = (node for node in tree.body if isinstance(node, ast.While))
    step, = (node for node in loop.body if isinstance(node, ast.Try))
    defs = [node for node in tree.body if isinstance(node, ast.FunctionDef)
            and node.name in ("save_experience", "save_loop_state", "end_hold", "prefix_message")]
    startup = tree.body[:tree.body.index(loop)]
    start = next(i for i, node in enumerate(startup) if isinstance(node, ast.Try)
                 and "experience.json" in ast.unparse(node))
    statements = [ast.unparse(node) for node in step.body]
    release = statements.index("utils.release_attempt()")
    assert statements[release - 1] == "save_experience(experience)"
    checkpoint = statements.index("save_loop_state()", release)

    def execute(nodes, scope):
        exec(compile(ast.Module(body=nodes, type_ignores=[]), "iter/iter.py", "exec"), scope)

    def restart():
        utils = caller(checkout, NEW)
        utils.create_client = Mock()
        scope = dict(json=json, os=os, Path=Path, uuid=Mock(), tui=Mock(), utils=utils, time=Mock(),
                     INIT_WAIT=0, HOLD_FILE="hold.txt", MAX_EXPERIENCE_SIZE=100, RETAIN_EXPERIENCE_SIZE=30)
        execute(defs + startup[start:], scope)
        assert empty()
        return scope

    utils = caller(checkout, OLD)
    mark = [dict(tool="nop", state="finished", failed=False, content="done")]
    history = [dict(role="user", content="old input"),
               dict(role="assistant", tool_calls=[dict(id="call", type="function",
                    function=dict(name="nop", arguments='{"reason":"done"}'))]),
               dict(role="tool", tool_call_id="call", content="done")]
    old = dict(json=json, os=os, utils=utils, user_task=True, post_task_mode=False, autonomous_steps=0,
               new_burst=False, automatic_supersedes=1, pending_event_append=([], False),
               experience=history, tool_progress=mark)
    execute(defs, old)
    old["save_loop_state"]()
    utils._write_pending({"fixture": True})
    utils.save_tool_progress("02", mark)
    execute(step.body[release - 1:release + 1], old)
    early = restart()
    assert early["experience"] == history and not early["new_burst"] and early["automatic_supersedes"] == 1
    execute(step.body[release + 1:checkpoint + 1], old)
    late = restart()
    assert late["experience"] == history and late["new_burst"] and late["automatic_supersedes"] == 0

    # Pass the reloaded experience through the new caller, stopping at sign.
    records, _ = modules(checkout)
    node = Mock()
    node.show_blocks.return_value = [SimpleNamespace(blockNumber=60)]
    client = dict(node=node, records=records, key=None, session="new", next_attempt=1)
    records.sign_record = Mock(side_effect=InterruptedError())
    try:
        late["utils"].chat_completion(client, messages=late["experience"])
    except InterruptedError:
        pass
    records.sign_record.assert_called_once()
    body = json.loads(base64.b64decode(records.sign_record.call_args.args[2]["body"]))
    assert body["model"] == NEW and body["messages"] == history
    assert body["max_tokens"] == 65536 and not node.send_deploy.called

    # Intake has a similar gap between the two files. Stop immediately after
    # saving a previously queued input, then take it from the saved queue again.
    late["pending_event_append"] = ([dict(role="user", content="queued")], True)
    late["save_loop_state"]()
    intake = next(node for node in step.body if isinstance(node, ast.If) and ast.unparse(node.test) == "event_append")
    save = [ast.unparse(node) for node in intake.body].index("save_experience(experience)")

    def append_once(scope):
        scope.update(get_current_time=lambda: "now", message_text=str)
        first = statements.index("event_append, user_task = pending_event_append")
        execute(step.body[first:step.body.index(intake)] + intake.body[:save + 1], scope)

    append_once(late)
    again = restart()
    append_once(again)
    assert again["experience"] == history + [dict(role="user", content="Step now: queued")] * 2


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    checkout = parser.parse_args().if_checkout.resolve()
    imports = {"openai.types.chat": Mock(), "f1r3fly.client": SimpleNamespace(DeployAdmissionRefused=Refused)}
    with patch.dict(sys.modules, imports):
        with TemporaryDirectory() as tmp, chdir(tmp):
            owner_first(checkout)
        print("PASS owner release read by iter while bridge still holds the request")
        for final, block in ((True, b"B"), (False, b"B"), (False, b"")):
            with TemporaryDirectory() as tmp, chdir(tmp):
                resend(checkout, final, block)
            print("PASS", "retained" if block else "conditional old POST", "final", final, "block", bool(block))
        with TemporaryDirectory() as tmp, chdir(tmp):
            saved_state(checkout)
        print("PASS saved history, new model, stale nop state and duplicated queued input")
