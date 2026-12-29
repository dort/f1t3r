"""Offline checks of the owner, loop and bridge changes through dort/if 8e9b77b.

No keys or network. Use the actual sibling checkout with fake deployment
serialization and finalization. Exit 1 if a listed invariant is violated.
"""
import argparse
import base64
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from probe_held_restart import load, modules


def fake_deploy(record):
    return SimpleNamespace(sig=b"test", SerializeToString=lambda: json.dumps(record).encode())


def complete_scan(*rows):
    return SimpleNamespace(complete=True, ambiguous=[], lowest_read=1, newest_height=1, next_height=2,
                           poll=lambda: list(rows))


def check(checkout, root):
    records, bridge = modules(checkout)
    with patch.dict(sys.modules, {"f1r3fly.client": Mock(), "f1r3fly.crypto": Mock(),
                                  "chain_llm": SimpleNamespace(records=records),
                                  "chain_llm.bridge": bridge}):
        owner = load("owner_record", checkout / "chain_llm/owner_record.py")
    records.sign_record_offline = lambda key, record, *args: fake_deploy(record)
    records.sign_record = lambda client, key, record: fake_deploy(record)
    records.wait_finalized = lambda *args: "block"
    # The owner command compares a saved deploy's term with the intended record's.
    records.deploy_from_bytes = lambda data: SimpleNamespace(term=records.record_term(json.loads(data)))
    # Same named call and start, opposite human input. Reuse is fine only
    # for an identical decision. A conflict should be explicit to the owner.
    words = ["tool-call", "ac" * 32, "0", "ff" * 8]
    params = {"price": 1, "limit": 1, "block_number": 10}
    original, name = owner.owner_record(words + ["ran"])
    owner.sign(None, original, name, params, root)
    owner.sign(None, original, name, params, root)
    yield "identical retry", json.loads((root / name).read_bytes()) == original
    contrary, other = owner.owner_record(words + ["did-not-run"])
    try:
        owner.sign(None, contrary, other, params, root)
    except (ValueError, SystemExit):
        refused = True
    else:
        refused = False
    yield "conflicting owner statement refused", refused

    key = root / "placeholder"
    key.write_text("test")
    records.connect = lambda _: Mock()
    args = SimpleNamespace(state_dir=root, signing_key_file=key, iter_public_key="iter", owner_public_key="owner",
                           provider_url=None, provider_key_file=None, send_attempt_headers=False,
                           node_grpc_address=None, start_height=1)
    b = bridge.Bridge(args)
    try:
        # One old provider answer, followed by a release and a re-observation
        # of the same logical request under another deploy ID. No new answer.
        body = b'{"messages":[]}'
        request = records.request_record("fixture", 1, body)
        tool = {"id": "a", "type": "function", "function": {"name": "nop", "arguments": "{}"}}
        data = json.dumps({"choices": [{"message": {"tool_calls": [tool]}}]}).encode()

        def provider(path, digest, request_id, *unused):
            call = dict(state="answered", request_sha256=digest, request_deploy_id=request_id,
                        status=200, response=base64.b64encode(data).decode())
            path.write_text(json.dumps(call))
            return call

        b.call_provider = Mock(side_effect=provider)
        b.answer("earlier", request)
        b.unresolved.add("A")
        b.chain = complete_scan(("s1", "iter", records.supersede_record("A", "blocked-user-task")))
        b.serve_new_records()
        yield "first release spent", b.allowance["step_ended"] <= b.allowance["released"]
        b.answer("replay", request)
        yield "provider called once", b.call_provider.call_count == 1
        b.unresolved.add("C")
        b.chain = complete_scan(("s2", "iter", records.supersede_record("C", "blocked-user-task")))
        b.serve_new_records()
        yield "old cached answer cannot reopen allowance", "C" in b.unresolved
        # Owner release first in the same scan. A loop that is already
        # waiting for an automatic decision still needs a terminal response.
        b.unresolved.add("D")
        b.chain = complete_scan(("o", "owner", records.supersede_record("D", "owner")),
                                ("s3", "iter", records.supersede_record("D", "blocked-user-task")))
        b.serve_new_records()
        yield "owner release clears its hold", "D" not in b.unresolved
        yield "concurrent automatic proposal receives a decision", "s3" in b.allowance["decisions"]
    finally:
        b.lock.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
        results = list(check(parser.parse_args().if_checkout, Path(tmp)))
    for label, passed in results:
        print("PASS" if passed else "FAIL", label)
    return int(not all(ok for _, ok in results))


if __name__ == "__main__":
    raise SystemExit(main())
