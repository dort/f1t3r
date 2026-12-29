"""Check the caller's interpretation of a release after restart, offline.

Use the two decisions from probe_incomplete_history.py --release-pair
and a positive control. The cross-target case requires a nonstandard
proposal or an inconsistent saved pair. The normal writer names one request.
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
from types import SimpleNamespace as Row
from unittest.mock import Mock, patch

from probe_held_restart import modules


U, R, A = "01", "02", "0a"


def caller(checkout):
    # Run only the saved proposal path and the owner watcher. Neither
    # needs a key. Temporary state contains just the two synthetic IDs.
    tree = ast.parse((checkout / "iter/utils.py").read_text())
    names = {"_write_pending", "stored_request", "supersede_attempt", "_owner_record_watch", "owner_release_watch"}
    tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    scope = dict(os=os, json=json, base64=base64, CHAIN_PENDING_FILE="pending", LLM_TIMEOUT=1,
                 CHAIN_OWNER_PUBLIC_KEY="owner", CHAIN_BRIDGE_PUBLIC_KEY="bridge")
    exec(compile(tree, "iter/utils.py", "exec"), scope)
    return Row(**scope)


def trial(loop, records, target, decision, rule):
    path = Path(loop.CHAIN_PENDING_FILE)
    pending = dict(start_height=1, deploy=base64.b64encode(bytes.fromhex(U)).decode(),
                   supersede=base64.b64encode(bytes.fromhex(A)).decode())
    loop._write_pending(pending)
    node = Mock()
    client = dict(node=node, records=records)

    def reader(source, signers, height):
        if source is not node or height != 1 or signers not in (["owner"], ["bridge"]):
            raise AssertionError("unexpected record scan")
        record = (records.supersede_record(target, "owner") if signers == ["owner"]
                  else records.release_record(target, A, decision, rule))
        return Row(poll=lambda: [("record", signers[0], record)])

    # Compare independent waits on the same target. A missing match should
    # time out with the pending request still present.
    with patch.object(records, "FinalizedRecords", reader), patch.object(records.time, "sleep", side_effect=TimeoutError):
        named, watch = loop.owner_release_watch(client)
        owner = watch()
        try:
            automatic = loop.supersede_attempt(client, "blocked-user-task")
        except TimeoutError:
            automatic = None
    node.send_deploy.assert_called_once()
    if node.send_deploy.call_args.args[0].sig.hex() != A or named != U or owner != (target == U):
        raise AssertionError("wrong saved proposal, request or owner match")
    remaining = json.loads(path.read_text()) if path.exists() else {}
    held = remaining.get("deploy") == pending["deploy"]
    if target != U:
        ok = not automatic and held
    elif decision == "honoured":
        ok = automatic is True and not path.exists()
    else:
        ok = automatic is False and held
    print("PASS" if ok else "FAIL", target, rule, f"{owner=} {automatic=} {held=}")
    return ok


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    checkout = parser.parse_args().if_checkout
    loop = caller(checkout)
    records, _ = modules(checkout)
    records.deploy_from_bytes = lambda data: Row(sig=data)
    records.wait_finalized = Mock()
    records.sign_record = Mock(side_effect=AssertionError("unexpected signing"))
    cases = [(U, "refused", "one-per-step"), (U, "honoured", "within-bounds"), (R, "honoured", "not-held")]
    with patch.dict(sys.modules, {"f1r3fly.client": Row(DeployAdmissionRefused=RuntimeError)}):
        failed = 0
        for case in cases:
            with TemporaryDirectory() as tmp, chdir(tmp):
                failed += not trial(loop, records, *case)
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
