"""Test the proposed route refusal against dort/if 942f90b, offline.

Supply synthetic complete scans and intercept every provider call. Inject
candidate refusal records at the bridge's response boundary only. Keep
the actual hold, allowance, saved reply, restart and pending-file logic.
A PASS includes reproducing the counterexamples described in the review.
"""
import argparse
import base64
from contextlib import chdir, closing, redirect_stderr, redirect_stdout
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from probe_cutover_boundary import Refused, caller, new_bridge
from probe_held_restart import modules
from probe_provider_restart import Interrupted
from probe_review import complete_scan, fake_deploy

OLD, NEW = "old:common", "new:common"
BODY = b'{"model":"common","messages":[]}'
ROOT = Path("bridge")
REPLY = ROOT / "replies/02"
CALL = ROOT / "calls/session.2.json"


def scan(instance, *rows):
    instance.chain = complete_scan(*rows)
    instance.serve_new_records()


def response(outcome):
    # 'route-refused' is a proposed new outcome. Construct the raw map
    # because the current writer accepts only three existing outcomes.
    return dict(kind="response", request="02", session="session", attempt=2,
                outcome=outcome, status=0, body="")


def pending(checkout, records, row):
    """Feed the published record to the unmodified caller with B still saved."""
    utils = caller(checkout, "common")
    saved = dict(deploy=base64.b64encode(b"\x02").decode(), start_height=1)
    utils._write_pending(saved)
    records.wait_for_response = Mock(return_value=row)
    client = dict(node=Mock(), records=records)
    imports = {"openai.types.chat": Mock(), "f1r3fly.client": SimpleNamespace(DeployAdmissionRefused=Refused)}
    with patch.dict(sys.modules, imports), patch.object(records, "deploy_from_bytes", lambda b: SimpleNamespace(sig=b)):
        try:
            utils._chain_completion(client)
        except utils.UnresolvedAttempt:
            assert row["outcome"] != "answered" and utils.stored_request(client) == ("02", 1)
        except RuntimeError as error:
            assert row["outcome"] == "answered" and "HTTP 0" in str(error)
            assert not Path(utils.CHAIN_PENDING_FILE).exists()
        else:
            raise AssertionError("unexpected completion")
        assert records.wait_for_response.call_args.args[2] == "02"


def trial(checkout, case, post):
    records, bridge = modules(checkout)
    node = Mock()
    bridge.DeployAdmissionRefused = Refused
    records.sign_record = lambda node, key, data: fake_deploy(data)
    records.deploy_from_bytes = lambda data: fake_deploy(json.loads(data))
    records.wait_finalized = Mock()
    assert "route-refused" not in records.OUTCOMES
    b = records.request_record("session", 2, BODY)
    if case != "legacy":
        b["route"] = OLD
    c = dict(records.request_record("session", 3, BODY), route=NEW)
    assert bridge.well_formed(b) and b["body"] == c["body"]
    assert records.record_term(b) != records.record_term(dict(b, route=NEW))
    requests = (("02", "iter", b), ("03", "iter", c))
    owner = ("04", "owner", records.supersede_record("01", "owner"))
    automatic = ("05", "iter", records.supersede_record("01", "blocked-user-task"))
    second = ("06", "iter", records.supersede_record("02", "blocked-user-task"))

    def restart():
        return new_bridge(records, bridge, node)

    def inject(instance, outcome):
        original = instance.response_for

        def candidate(writer, request):
            if writer == "02":
                assert request == b and not CALL.exists()
                return response(outcome), 0
            return original(writer, request)

        instance.response_for = Mock(side_effect=candidate)

    ROOT.mkdir()
    holds = ROOT / "unresolved.json"
    holds.write_text('["01"]')
    old = restart()
    with closing(old.lock):
        scan(old, *requests)
        assert old.held == {"02", "03"} and old.unresolved == {"01"}
        assert not REPLY.exists() and not CALL.exists()
        post.assert_not_called()

    instance = restart()
    with closing(instance.lock):
        if case == "early-rejection":
            # Model moving B ahead of the hold check, using today's rejection.
            inject(instance, "rejected")
            instance.answer("02", b)
            assert instance.unresolved == {"01", "02"}
            scan(instance, *requests, second)
            assert instance.unresolved == {"01"} and instance.held == {"03"}
            scan(instance, automatic)
            decisions = instance.allowance["decisions"]
            assert [decisions[key]["rule"] for key in ("06", "05")] == ["within-bounds", "one-per-step"]
            assert instance.unresolved == {"01"} and not CALL.exists()
            post.assert_not_called()
            return
        if case in ("legacy", "foreign"):
            # An old binary ignores the extra signed field, even at the new endpoint.
            scan(instance, *requests, owner)
            assert not instance.unresolved and post.call_count == 2
            assert all(call.args[0].full_url == "https://new.invalid/" and call.args[0].data == BODY
                       for call in post.call_args_list)
            assert json.loads(CALL.read_text())["request_deploy_id"] == "02"
            return
        if case in ("saved", "saved-proposal"):
            # A saved signed refusal can already be published through A's hold.
            REPLY.write_bytes(fake_deploy(response("route-refused")).SerializeToString())
            scan(instance, *requests)
            node.send_deploy.assert_called_once()
            assert json.loads(node.send_deploy.call_args.args[0].SerializeToString()) == response("route-refused")
            assert instance.unresolved == {"01"} and instance.answered == {"02"}
            assert instance.held == {"03"} and instance.allowance["sequence"] == 1
            post.assert_not_called()
            if case == "saved-proposal":
                # The old caller still waits on B. Supply a proposal
                # for B, then one for A. Only A can use a bridge release.
                pending(checkout, records, response("route-refused"))
                scan(instance, second)
                decisions = instance.allowance["decisions"]
                assert (decisions["06"]["decision"], decisions["06"]["rule"]) == ("honoured", "not-held")
                assert instance.unresolved == {"01"} and instance.allowance["released"] == 0
                post.assert_not_called()
                scan(instance, automatic)
                assert decisions["05"]["rule"] == "within-bounds"
            else:
                scan(instance, owner)
            post.assert_called_once()
            assert not instance.unresolved and not CALL.exists()
            return
        if case in ("sent", "answered-before"):
            # The original route claims B. Stop at POST or before signing the response.
            instance.provider_url = "https://old.invalid/"
            scan(instance, owner)
            if case == "sent":
                post.side_effect = Interrupted()
            with patch.object(records, "sign_record", side_effect=Interrupted):
                try:
                    scan(instance, requests[0])
                except Interrupted:
                    pass
                else:
                    raise AssertionError("expected lost publication")
            assert json.loads(CALL.read_text())["state"] == ("sent" if case == "sent" else "answered")
            assert not REPLY.exists() and not instance.unresolved
            post.side_effect = denied
        elif case in ("discarded", "timeout"):
            # Isolate loss of the only local copy of a synthetic terminal
            # refusal. Start with a saved signed response and no call claim.
            REPLY.write_bytes(fake_deploy(response("route-refused")).SerializeToString())
            node.send_deploy.side_effect = Refused() if case == "discarded" else TimeoutError()
            try:
                scan(instance, requests[0], owner)
            except TimeoutError:
                assert case == "timeout"
            else:
                assert case == "discarded"
            assert REPLY.exists() == (case == "timeout")
            assert not CALL.exists() and not instance.unresolved
            post.assert_not_called()
            node.send_deploy.side_effect = None
        else:
            inject(instance, case)
            scan(instance, *requests)
            instance.response_for.assert_not_called()
            scan(instance, automatic)
            row = json.loads(REPLY.read_bytes())
            assert row == response(case) and not CALL.exists()
            assert instance.allowance["decisions"]["05"]["rule"] == "within-bounds"
            assert instance.allowance["step_ended"] < instance.allowance["released"]
            pending(checkout, records, row)
            if case == "answered":
                assert not instance.unresolved and not instance.requests
                post.assert_called_once()
                return
            assert instance.unresolved == {"02"} and set(instance.requests) == {"03"}
            post.assert_not_called()

    resumed = restart()
    with closing(resumed.lock):
        if case in ("sent", "answered-before"):
            scan(resumed, requests[0])
            row = json.loads(REPLY.read_bytes())
            assert (row["outcome"], row["status"]) == (("unknown", 0) if case == "sent" else ("answered", 403))
            assert resumed.unresolved == ({"02"} if case == "sent" else set())
            # Equal body under a different route and deploy ID still hits
            # the old (session, attempt) cache on this revision.
            alias, _ = resumed.response_for("another", dict(b, route=NEW))
            assert alias == dict(row, request="another")
            post.assert_called_once()
        elif case in ("discarded", "timeout"):
            resumed.provider_url = "https://old.invalid/"
            scan(resumed, requests[0])
            assert "02" in resumed.answered
            if case == "discarded":
                post.assert_called_once()
                assert post.call_args.args[0].full_url == resumed.provider_url
                assert json.loads(CALL.read_text())["request_deploy_id"] == "02"
            else:
                post.assert_not_called()
                assert json.loads(REPLY.read_bytes()) == response("route-refused")
        else:
            scan(resumed, requests[1], second)
            decision = resumed.allowance["decisions"]["06"]
            assert (decision["decision"], decision["rule"]) == ("refused", "one-per-step")
            assert resumed.unresolved == {"02"} and json.loads(holds.read_text()) == ["02"]
            post.assert_not_called()
            scan(resumed, ("07", "owner", records.supersede_record("02", "owner")))
            assert not resumed.unresolved and not resumed.requests and not CALL.exists()
            post.assert_called_once()


def denied(*args, **kwargs):
    result = BytesIO(b"{}")
    result.status = 403
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    checkout = parser.parse_args().if_checkout.resolve()
    for case in ("legacy", "foreign", "rejected", "route-refused", "answered", "early-rejection",
                 "saved", "saved-proposal", "sent", "answered-before", "timeout", "discarded"):
        with TemporaryDirectory() as tmp, chdir(tmp), redirect_stdout(StringIO()), redirect_stderr(StringIO()), \
                patch("urllib.request.urlopen", side_effect=denied) as post:
            trial(checkout, case, post)
        print("PASS", case, "mock POSTs", post.call_count)
