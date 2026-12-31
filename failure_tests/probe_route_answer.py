"""Compare two sources of status 421 against the unmodified dort/if 942f90b.

Supply decoded records, a saved attempt and a fake provider log. No signing,
network or actual route check. A passing probe reproduces the old behaviour.
"""
import argparse
import base64
from contextlib import chdir
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from probe_cutover_boundary import Refused, caller
from probe_held_restart import load, modules
from probe_route_hold import BODY


def current_caller(checkout, records, answer, backup):
    utils = caller(checkout, "common")
    utils._write_pending(dict(deploy=base64.b64encode(b"\x01").decode(), start_height=1))
    records.deploy_from_bytes = lambda data: SimpleNamespace(sig=data)
    records.wait_finalized = Mock()
    records.wait_for_response = Mock(return_value=answer)
    # Stop a new request at the signing boundary. chat_completion then
    # re-raises the primary error, even when it tried the backup first.
    records.sign_record = Mock(side_effect=RuntimeError("stop before signing"))
    node = Mock()
    node.show_blocks.return_value = [SimpleNamespace(blockNumber=1)]
    client = dict(records=records, node=node, session="session", next_attempt=2, key=None)
    imports = {"openai.types.chat": Mock(), "f1r3fly.client": SimpleNamespace(DeployAdmissionRefused=Refused)}
    with patch.dict(sys.modules, imports):
        try:
            utils.chat_completion(client, backup_model=backup, messages=[])
        except RuntimeError as error:
            assert "provider returned HTTP 421" in str(error)
        else:
            raise AssertionError("unexpected usable answer")
    assert records.wait_for_response.call_args.args[2] == "01"
    assert not Path(utils.CHAIN_PENDING_FILE).exists()
    node.send_deploy.assert_called_once()
    if backup:
        records.sign_record.assert_called_once()
        request = records.sign_record.call_args.args[2]
        assert request["attempt"] == 2 and "route" not in request
        assert json.loads(base64.b64decode(request["body"]))["model"] == backup
    else:
        records.sign_record.assert_not_called()


def current_audit(checkout, records, request, answer, with_call):
    imports = {name: Mock() for name in ("f1r3fly.client", "f1r3fly.par", "f1r3fly.pb.DeployServiceCommon_pb2")}
    imports["chain_llm"] = SimpleNamespace(records=records)
    with patch.dict(sys.modules, imports):
        audit = load("audit", checkout / "chain_llm/audit.py")
    observer = Mock()
    observer.status.return_value = SimpleNamespace(isReadOnly=True, isReady=True, shardId=records.SHARD_ID)
    observer.show_blocks.return_value = [SimpleNamespace(blockNumber=1)]
    audit.session_records = Mock(return_value=[("01", "iter", request), ("02", "bridge", answer)])
    log = Path("calls.jsonl")
    row = dict(session="session", attempt="1", request_deploy_id="01",
               body=request["body"], status=421, response_body="")
    log.write_text(json.dumps(row) + "\n" if with_call else "", encoding="utf-8")
    try:
        result = audit.audit_session(observer, "session", "iter", "bridge", log, expected_attempts=1)
    except audit.AuditError as error:
        assert not with_call and "missing provider call" in str(error)
    else:
        assert with_call and len(result) == 1 and "HTTP 421" in result[0]


def compare(checkout):
    records, bridge = modules(checkout)
    request = dict(records.request_record("session", 1, BODY), route="v1.east1")
    provider = records.response_record("01", "session", 1, "answered", 421)
    local = dict(provider, origin="bridge", reason="route-mismatch", active_route="v1.west1")
    assert bridge.well_formed(request)
    assert records.record_term(local) != records.record_term(provider)
    for answer in (provider, local):
        assert not bridge.holds_tool_call(answer)
        for backup in ("", "spare"):
            current_caller(checkout, records, answer, backup)
        for with_call in (False, True):
            current_audit(checkout, records, request, answer, with_call)
        print("PASS", answer.get("origin", "provider"), "421: cleared, backup attempted if set, audit required call")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    checkout = parser.parse_args().if_checkout.resolve()
    with TemporaryDirectory() as tmp, chdir(tmp):
        compare(checkout)
