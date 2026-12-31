"""Replay a provider switch with the rollout bridge and iter, offline.

Use the reader's real saved height and a synthetic chain for the held attempt.
The node, signing, serialization and both HTTP endpoints are local doubles.
"""
import argparse
import base64
from contextlib import ExitStack, chdir, closing, redirect_stdout
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from probe_held_restart import load, modules
from probe_review import fake_deploy


class Interrupted(Exception):
    """Stop after the claim, before the reply is saved."""


def finalized_successor(records, node, request):
    """Supply blocks for the whole overlap, including the successor at the new tip."""
    deploy = SimpleNamespace(sig="02", deployer="iter", errored=False, term=records.record_term(request))

    def block(height):
        info = SimpleNamespace(blockNumber=height, blockHash=f"{height:064x}",
                               parentsHashList=[f"{height - 1:064x}"])
        return SimpleNamespace(blockInfo=info, deploys=[deploy] if height == 61 else [])

    node.last_finalized_block.return_value = block(61)
    node.show_block.side_effect = lambda name: block(int(name, 16))
    node.deploy_finalization_status.return_value = SimpleNamespace(
        state=records.DEPLOY_STATE_FINALIZED, latestBlockHash=bytes.fromhex(f"{61:064x}"))
    node.get_data_at_deploy_id.return_value = SimpleNamespace(par=[request])


def check(checkout, root, interrupt):
    records, bridge = modules(checkout)
    with patch.dict(os.environ, {"MAX_TOKENS": "65536"}, clear=True):
        utils = load("utils", checkout / "iter/utils.py")
    node = Mock()
    node.show_blocks.return_value = [SimpleNamespace(blockNumber=60)]
    client = dict(node=node, records=records, key=None, session="fixture", next_attempt=1)
    records.connect = lambda _: node
    records.wait_finalized = Mock()
    records.deploy_from_bytes = lambda data: fake_deploy(json.loads(data))
    requests, posts = {}, []

    def prepare(node, key, record):
        deploy = fake_deploy(record)
        if record["kind"] == "request":
            deploy.sig = bytes([record["attempt"]])
            requests[deploy.sig.hex()] = record
        return deploy

    def provider(request, timeout):
        posts.append((request.full_url, request.data))
        if interrupt:
            raise Interrupted()
        status = 402 if len(posts) == 1 else 403
        raise responses.enter_context(HTTPError(request.full_url, status, "fixture", {}, BytesIO(b"answer")))

    records.sign_record = prepare
    placeholder = root / "placeholder"
    placeholder.write_text("synthetic")
    args = SimpleNamespace(state_dir=root, signing_key_file=placeholder, iter_public_key="iter",
                           owner_public_key="owner", provider_key_file=None, send_attempt_headers=False,
                           node_grpc_address=None, start_height=10, provider_url="https://first.invalid/")
    replies = root / "replies"

    def answer(node, signer, writer, start, timeout):
        instance.answer(writer, requests[writer])
        return json.loads((replies / writer).read_bytes())

    def ask(status):
        try:
            utils.chat_completion(client, messages=[{"role": "user", "content": "test"}],
                                  tools=[{"type": "function", "function": {"name": "nop"}}])
        except RuntimeError as error:
            assert str(error) == f"provider returned HTTP {status}: answer"
        else:
            raise AssertionError("unexpected success")
        assert not Path(utils.CHAIN_PENDING_FILE).exists()

    records.wait_for_response = answer
    imports = {"openai.types.chat": Mock(), "f1r3fly.client": SimpleNamespace(DeployAdmissionRefused=TypeError)}
    with ExitStack() as responses, patch.dict(sys.modules, imports), patch("urllib.request.urlopen", provider):
        instance = bridge.Bridge(args)
        with closing(instance.lock):
            (root / "next_height").write_text("61")
            try:
                ask(402)
            except Interrupted:
                assert interrupt and Path(utils.CHAIN_PENDING_FILE).exists()
            assert len(posts) == 1 and posts[0][0] == args.provider_url
            body = posts[0][1]
            assert body == base64.b64decode(requests["01"]["body"])
            data = json.loads(body)
            assert data["model"] == "qwen/qwen4-35b-a3b" and data["tools"]
            assert data["tool_choice"] == "required" and data["enable_thinking"] is True
            assert data["max_tokens"] == 65536 and data["stream"] is False and "provider" not in data
            before = json.loads((root / "allowance.json").read_text())
            assert before["sequence"] == 2 and before["step_ended"] == 1

        args.provider_url = "https://second.invalid/"
        instance = bridge.Bridge(args)
        with closing(instance.lock):
            assert (instance.chain.from_height, instance.chain.next_height) == (41, 61)
            assert instance.allowance == before
            instance.answer("01", requests["01"])
            replay = json.loads((replies / "01").read_bytes())
            assert len(posts) == 1 and instance.allowance == before
            if interrupt:
                assert replay["outcome"] == "unknown" and instance.unresolved == {"01"}
                finalized_successor(records, node, records.request_record("fixture", 2, body))
                instance.serve_new_records()
                assert "02" in instance.held and len(posts) == 1
                assert (instance.chain.lowest_read, instance.chain.next_height) == (41, 62)
                assert (root / "next_height").read_text() == "61"
                return
            assert replay["status"] == 402 and replay["outcome"] == "answered"
            # Another deploy for the same attempt must also use the saved call.
            assert instance.response_for("copy", requests["01"])[0]["status"] == 402
            ask(403)
            assert list(requests) == ["01", "02"] and len(posts) == 2
            assert posts[1] == (args.provider_url, body) and not instance.unresolved
            assert instance.allowance == dict(before, sequence=3)


def model_change(checkout, old, new):
    """Resume an old signed request in a new session, then issue a fresh one."""
    records, _ = modules(checkout)
    node = Mock()
    node.show_blocks.return_value = [SimpleNamespace(blockNumber=60)]
    records.wait_finalized = Mock()
    sent = []

    def start(session, model):
        with patch.dict(os.environ, {"LLM_MODEL": model}, clear=True):
            utils = load("utils", checkout / "iter/utils.py")
        return utils, dict(node=node, records=records, key=None, session=session, next_attempt=1)

    def restore(data):
        record = json.loads(data)
        return SimpleNamespace(sig=record["session"].encode(), SerializeToString=lambda: data)

    def send(deploy):
        record = json.loads(deploy.SerializeToString())
        body = json.loads(base64.b64decode(record["body"]))
        sent.append((record["session"], record["attempt"], body["model"], body["messages"]))

    records.sign_record = Mock(side_effect=lambda node, key, record: restore(json.dumps(record).encode()))
    records.deploy_from_bytes = restore
    node.send_deploy.side_effect = send
    records.wait_for_response = Mock(side_effect=[
        TimeoutError(),
        records.response_record(b"A".hex(), "A", 1, "answered", 200, b"saved"),
        records.response_record(b"B".hex(), "B", 1, "answered", 403, b"refused"),
    ])
    chat = Mock()
    chat.ChatCompletion.model_validate_json.return_value = SimpleNamespace(
        model=old, choices=[SimpleNamespace(finish_reason="tool_calls")])
    imports = {"openai.types.chat": chat, "f1r3fly.client": SimpleNamespace(DeployAdmissionRefused=TypeError)}
    with patch.dict(sys.modules, imports):
        original = [{"role": "user", "content": "first"}]
        later = [{"role": "user", "content": "later"}]
        utils, client = start("A", old)
        try:
            utils.chat_completion(client, messages=original)
        except TimeoutError:
            pass
        else:
            raise AssertionError("expected timeout")
        pending = Path(utils.CHAIN_PENDING_FILE).read_bytes()
        utils, client = start("B", new)
        answer, label = utils.chat_completion(client, messages=later)
        assert (answer.model, label) == (old, new)
        assert utils.stored_request(client) == (b"A".hex(), 60)
        assert Path(utils.CHAIN_PENDING_FILE).read_bytes() == pending
        assert records.sign_record.call_count == 1 and client["next_attempt"] == 1
        mark = [{"state": "finished", "tool": "nop", "content": "done"}]
        utils.save_tool_progress(utils.stored_request(client)[0], mark)
        assert utils.load_tool_progress(b"A".hex()) == mark and not utils.load_tool_progress(b"B".hex())
        utils.release_attempt()  # stand in for completion of the recovered step
        try:
            utils.chat_completion(client, messages=later)
        except RuntimeError as error:
            assert str(error) == "provider returned HTTP 403: refused"
        else:
            raise AssertionError("expected refusal")
        assert sent == [("A", 1, old, original)] * 2 + [("B", 1, new, later)]
        assert records.sign_record.call_count == 2 and not Path(utils.CHAIN_PENDING_FILE).exists()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    checkout = parser.parse_args().if_checkout.resolve()
    for interrupt in (False, True):
        with TemporaryDirectory() as tmp, chdir(tmp), redirect_stdout(StringIO()):
            check(checkout, Path(tmp), interrupt)
        print("PASS", "interrupted call held successor" if interrupt else "saved 402 replayed, fresh attempt got 403")
    shared, other = "qwen/qwen4-35b-a3b", "qwen/qwen3.8-27b"
    for old, new in ((shared, shared), (shared, other), (other, shared)):
        with TemporaryDirectory() as tmp, chdir(tmp):
            model_change(checkout, old, new)
        print("PASS", old, "replayed before fresh", new)
