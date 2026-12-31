"""What a matching route name alone would establish at dort/if 942f90b.

Capture real request maps before signing. Supply a proposed label and
a name-only gate to the existing bridge. All HTTP stays in memory.
"""
import argparse
import base64
from contextlib import ExitStack, chdir
from email.message import Message
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch
import urllib.request
from urllib.error import HTTPError
from urllib.response import addinfourl

from probe_cutover_boundary import Refused, caller, new_bridge
from probe_held_restart import modules

ACTIVE = "v1.east1"
SECOND = "https://other.invalid/"


class Captured(Exception):
    pass


def capture(checkout, records, *, provider="auto", raw=None, **options):
    utils = caller(checkout, "common")
    utils.PROVIDER = provider
    node = Mock()
    node.show_blocks.return_value = [SimpleNamespace(blockNumber=1)]
    records.sign_record = Mock(side_effect=Captured)
    imports = {"openai.types.chat": Mock(), "f1r3fly.client": SimpleNamespace(DeployAdmissionRefused=Refused)}
    with patch.dict(sys.modules, imports):
        try:
            if raw is None:
                client = dict(records=records, node=node, key=None, session="fixture", next_attempt=1)
                utils.chat_completion(client, messages=[], tools=[], **options)
            else:
                records.call_provider_through_chain(node, None, "bridge", "fixture", 1, raw, 1)
        except Captured:
            pass
    records.sign_record.assert_called_once()
    node.send_deploy.assert_not_called()
    request = records.sign_record.call_args.args[2]
    assert "route" not in request
    return request


class Transport(urllib.request.HTTPSHandler):
    """Use the standard redirect handler, replacing the HTTPS transport."""

    def __init__(self, status):
        super().__init__()
        self.status, self.seen = status, []

    def https_open(self, req):
        self.seen.append((req.get_method(), req.full_url, req.data))
        headers = Message()
        status = self.status if len(self.seen) == 1 else 200
        if status in (302, 307):
            headers["Location"] = SECOND
        response = addinfourl(BytesIO(b"{}"), headers, req.full_url, status)
        response.msg = "fixture"
        return response


def trial(checkout, name, *, route=ACTIVE, status=200, **options):
    records, bridge = modules(checkout)
    request = dict(capture(checkout, records, **options), route=route)
    assert bridge.well_formed(request)
    records.record_term(request)
    body = base64.b64decode(request["body"], validate=True)
    decoded = json.loads(body)
    if name == "duplicate":
        assert body == options["raw"] and body.count(b'"model"') == 2
    else:
        assert decoded["model"] == ("other" if name == "model" else "common")
        assert decoded["max_tokens"] == (65537 if name == "limit" else 65536)
        expected = {"only": ["fixed"], "allow_fallbacks": False} if name == "fixed" else None
        if name == "auto":
            expected = {"only": ["other"]}
        assert decoded.get("provider") == expected

    transport = Transport(status)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), transport)
    instance = new_bridge(records, bridge, Mock())
    with ExitStack() as stack:
        stack.callback(instance.lock.close)

        def open_mock(*args, **kwargs):
            try:
                return opener.open(*args, **kwargs)
            except HTTPError as error:
                # The bridge reads the 307 body but leaves closing it to us.
                stack.callback(error.close)
                raise

        stack.enter_context(patch("urllib.request.urlopen", open_mock))
        # The pinned bridge has no route check. This is the only added gate.
        if request["route"] == ACTIVE:
            previous = instance.allowance["sequence"]
            reply, sequence = instance.response_for("01", request)
            assert (reply["outcome"], reply["status"], sequence) == ("answered", 307 if status == 307 else 200, previous + 1)
            assert transport.seen[0] == ("POST", instance.provider_url, body)
            assert transport.seen[1:] == ([("GET", SECOND, None)] if status == 302 else [])
        else:
            assert not transport.seen and not Path("bridge/calls/fixture.1.json").exists()
    print("PASS", name, [method for method, _, _ in transport.seen])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    checkout = parser.parse_args().if_checkout.resolve()
    extra = {"provider": {"only": ["other"]}}
    for name, options in (
        ("foreign", dict(route="v1.west1")),
        ("loop", {}),
        ("model", dict(extra_body={"model": "other"})),
        ("limit", dict(extra_body={"max_tokens": 65537})),
        ("auto", dict(extra_body=extra)),
        ("fixed", dict(extra_body=extra, provider="fixed")),
        ("duplicate", dict(raw=b'{"model":"common","model":"other","max_tokens":65536}')),
        ("redirect-302", dict(status=302)),
        ("redirect-307", dict(status=307)),
    ):
        with TemporaryDirectory() as tmp, chdir(tmp):
            trial(checkout, name, **options)
