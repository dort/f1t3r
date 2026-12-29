"""Check the importance proposal's freshness rule against the sibling if bridge.

Use the actual provider call files, allowance records and release decision.
Stub only HTTP, signing, the node and the clock. No services or real keys.
Use --if-checkout ../if at c739d1a or later. Reviewed for deployment at 9e00fff.
"""
import argparse
from contextlib import redirect_stdout
from io import BytesIO, StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from probe_held_restart import modules
from probe_review import fake_deploy


def check(checkout, root):
    records, bridge = modules(checkout)
    records.connect = lambda _: Mock()
    records.sign_record = lambda client, key, record: fake_deploy(record)
    records.wait_finalized = lambda *args: "block"
    key = root / "placeholder"
    key.write_text("synthetic")
    args = SimpleNamespace(state_dir=root, signing_key_file=key, iter_public_key="iter", owner_public_key="owner",
                           provider_url="http://fixture.invalid", provider_key_file=None, send_attempt_headers=False,
                           node_grpc_address=None, start_height=1)
    b = bridge.Bridge(args)

    def restart():
        nonlocal b
        b.lock.close()
        b = bridge.Bridge(args)

    def answer(deploy, attempt, tool, cached=False):
        message = {"content": "text"}
        if tool:
            message["tool_calls"] = [{"id": "one", "type": "function",
                                      "function": {"name": "nop", "arguments": "{}"}}]
        reply = BytesIO(json.dumps({"choices": [{"message": message}]}).encode())
        reply.status = 200
        with reply, patch.object(bridge.urllib.request, "urlopen", return_value=reply) as http:
            b.answer(deploy, records.request_record("session", attempt, b"{}"))
            if http.call_count != int(not cached):
                raise AssertionError(f"unexpected HTTP call count for {deploy}")

    def release(proposal, request, now):
        with patch.object(bridge.time, "time", return_value=now):
            b.chain = SimpleNamespace(complete=True, lowest_read=1, next_height=2, poll=lambda: [
                (proposal, "iter", records.supersede_record(request, "blocked-user-task"))])
            b.serve_new_records()
        decision = b.allowance["decisions"].get(proposal)
        if decision is None:
            raise AssertionError(f"no durable decision for proposal {proposal!r} "
                                 "(check the if revision, expected c739d1a or later)")
        if (request in b.unresolved) != (decision["decision"] == "refused"):
            raise AssertionError("hold and published decision disagree")
        return decision["rule"]

    def held(proposal, now):
        b.unresolved.add(proposal)
        bridge.write_durably(b.unresolved_file, json.dumps(sorted(b.unresolved)).encode())
        return release("release-" + proposal, proposal, now)

    try:
        now = 1_000_000
        yield "no earlier automatic release", held("first", now) == "within-bounds"
        yield "owner already released, no charge", release("late", "other", now) == "not-held"
        answer("fresh", 1, True)
        restart()
        yield "new tool answer survives restart", held("second", now + 1) == "within-bounds"
        restart()
        answer("different-deploy", 1, True, cached=True)
        yield "cached answer across restart", held("third", now + 2) == "one-per-step"
        # Explicit owner decisions clear the outstanding refused requests.
        def owner(request):
            b.chain = SimpleNamespace(complete=True, lowest_read=1, next_height=2, poll=lambda: [
                ("owner-" + request, "owner", records.supersede_record(request, "owner"))])
            b.serve_new_records()
        owner("third")
        answer("text", 2, False)
        yield "new answer without tools", held("fourth", now + 3) == "one-per-step"
        owner("fourth")
        for attempt in (3, 4, 5):
            answer("answer-" + str(attempt), attempt, True)
            yield f"automatic release {attempt}", held(str(attempt), now + attempt) == "within-bounds"
        restart()
        answer("answer-6", 6, True)
        yield "just inside 24 hours", held("sixth", now + 86399) == "five-per-day"
        restart()
        yield "same refusal after expiry", release("release-sixth", "sixth", now + 86400) == "five-per-day"
        yield "new proposal at 24 hours", release("new", "sixth", now + 86400) == "within-bounds"
    finally:
        b.lock.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    checkout = parser.parse_args().if_checkout
    try:
        with TemporaryDirectory() as temp, redirect_stdout(StringIO()):
            results = list(check(checkout, Path(temp)))
    except AssertionError as error:
        print("FAIL", error)
        return 1
    for label, ok in results:
        print("PASS" if ok else "FAIL", label)
    return int(not all(passed for _, passed in results))


if __name__ == "__main__":
    raise SystemExit(main())
